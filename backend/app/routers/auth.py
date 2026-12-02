"""
auth.py - Persistent Authentication router using bcrypt + JWT and unified SQLAlchemy storage
(PostgreSQL via DATABASE_URL in production, WAL-enabled SQLite in local dev).
Never uses in-memory fallbacks or swallows database write errors.
"""
from __future__ import annotations

import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, Field

from app.config import DATABASE_PATH
from app.db.database import SessionLocal, init_db
from app.db.models import User

logger = logging.getLogger("auth")


def _resolve_jwt_secret() -> str:
    env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret
    # Persist a local installation secret next to the canonical database file
    secret_file = DATABASE_PATH.parent / ".jwt_secret"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_urlsafe(32)
    secret_file.write_text(generated, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    logger.warning("JWT_SECRET_KEY unset; generated persistent local secret at %s.", secret_file)
    return generated


SECRET_KEY = _resolve_jwt_secret()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 30

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _user_to_dict(u: User) -> dict:
    active_flag = bool(getattr(u, "is_active", True) if getattr(u, "is_active", True) is not None else True)
    raw_status = getattr(u, "status", None) or ("active" if active_flag else "suspended")
    return {
        "id": u.id,
        "email": u.email,
        "phone": getattr(u, "phone", None),
        "password_hash": u.password_hash,
        "name": u.name,
        "role": u.role,
        "organization": u.organization,
        "region": u.region,
        "preferred_crop": getattr(u, "preferred_crop", None),
        "is_active": active_flag and raw_status != "suspended",
        "status": "active" if (active_flag and raw_status != "suspended") else "suspended",
        "created_at": u.created_at,
        "updated_at": getattr(u, "updated_at", None) or u.created_at,
    }


def initialize_users_table() -> None:
    """Ensure unified SQLAlchemy tables and dialect-safe migrations exist."""
    init_db()


def seed_admin_if_missing() -> None:
    """
    Idempotent admin seed: enforces strictly one platform administrator account
    from ADMIN_EMAIL / ADMIN_PASSWORD without overwriting existing farmers.
    """
    initialize_users_table()
    admin_email = os.getenv("ADMIN_EMAIL", "admin@agribiochar.local").strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "Admin@12345").strip()
    if not admin_email or not admin_password:
        return
    with SessionLocal() as db:
        extra_admins = db.query(User).filter(User.role == "admin", User.email != admin_email).all()
        for extra in extra_admins:
            extra.role = "farmer"
            extra.updated_at = _utcnow_iso()

        existing = db.query(User).filter(User.email == admin_email).first()
        if existing:
            changed = False
            if existing.role != "admin":
                existing.role = "admin"
                changed = True
            if not existing.is_active or existing.status != "active":
                existing.is_active = True
                existing.status = "active"
                changed = True
            if changed or extra_admins:
                existing.updated_at = _utcnow_iso()
                db.commit()
            elif extra_admins:
                db.commit()
            return

        now_iso = _utcnow_iso()
        db.add(
            User(
                email=admin_email,
                password_hash=_hash_password(admin_password),
                name="Platform Administrator",
                role="admin",
                organization="AgriBiochar Operations",
                is_active=True,
                status="active",
                created_at=now_iso,
                updated_at=now_iso,
            )
        )
        db.commit()


# Keep alias for existing callers/tests
ensure_admin_seed = seed_admin_if_missing


def get_user_by_email(email: str) -> Optional[dict]:
    initialize_users_table()
    clean_email = email.strip().lower()
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == clean_email).first()
        return _user_to_dict(u) if u else None


def create_user(
    email: str,
    password: str,
    name: str,
    role: str = "farmer",
    region: Optional[str] = None,
    phone: Optional[str] = None,
) -> dict:
    initialize_users_table()
    clean_email = email.strip().lower()
    if role == "admin":
        with SessionLocal() as db:
            existing_admin = db.query(User).filter(User.role == "admin").first()
            if existing_admin and existing_admin.email != clean_email:
                raise HTTPException(
                    status_code=403,
                    detail="Only a single administrator account is permitted for this platform.",
                )

    hashed = _hash_password(password)
    clean_region = region.strip() if region and region.strip() else None
    clean_phone = phone.strip() if phone and phone.strip() else None
    now_iso = _utcnow_iso()

    with SessionLocal() as db:
        if db.query(User).filter(User.email == clean_email).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists. Please log in.",
            )
        u = User(
            email=clean_email,
            phone=clean_phone,
            password_hash=hashed,
            name=name.strip(),
            role=role,
            region=clean_region,
            is_active=True,
            status="active",
            created_at=now_iso,
            updated_at=now_iso,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        if not u.id or u.id <= 0:
            raise HTTPException(status_code=500, detail="Database write verification failed for user record.")
        return _user_to_dict(u)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255, description="User email")
    password: str = Field(..., min_length=6, max_length=128, description="Password (min 6 chars)")
    name: str = Field(..., min_length=1, max_length=120, description="Display name")
    phone: Optional[str] = Field(None, max_length=32, description="Optional farmer phone number")
    region: Optional[str] = Field(None, max_length=120, description="Farmer region or state")
    role: str = Field("farmer", description="Registration role (enforced as farmer)")


class LoginJsonRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6)


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    phone: Optional[str] = Field(None, max_length=32)
    organization: Optional[str] = Field(None, max_length=180)
    region: Optional[str] = Field(None, max_length=120)
    preferred_crop: Optional[str] = Field(None, max_length=64)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


async def get_current_user(token: Optional[str] = Depends(oauth2_scheme)) -> Optional[dict]:
    if not token:
        return None
    payload = verify_token(token)
    if not payload:
        return None
    email = payload.get("sub")
    if not email:
        return None
    user = get_user_by_email(email)
    if not user or not user.get("is_active", True):
        return None
    return user


async def require_current_user(token: Optional[str] = Depends(oauth2_scheme)) -> dict:
    user = await get_current_user(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def _public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "email": user["email"],
        "phone": user.get("phone"),
        "name": user["name"],
        "role": user["role"],
        "organization": user.get("organization"),
        "region": user.get("region"),
        "preferred_crop": user.get("preferred_crop"),
        "is_active": bool(user.get("is_active", True)),
        "status": user.get("status", "active" if user.get("is_active", True) else "suspended"),
        "created_at": user["created_at"],
        "updated_at": user.get("updated_at") or user["created_at"],
    }


@router.post("/register", response_model=LoginResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest):
    clean_email = body.email.strip().lower()
    if get_user_by_email(clean_email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please log in.",
        )
    # Public registration is strictly restricted to Farmers
    user = create_user(
        clean_email,
        body.password,
        body.name,
        role="farmer",
        region=body.region,
        phone=body.phone,
    )
    token = create_access_token({"sub": user["email"], "role": user["role"], "uid": user["id"]})
    return {"access_token": token, "user": _public_user(user)}


@router.post("/login", response_model=LoginResponse)
async def login(form: OAuth2PasswordRequestForm = Depends()):
    user = get_user_by_email(form.username)
    if not user or not _verify_password(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="This account has been deactivated by an administrator.")
    token = create_access_token({"sub": user["email"], "role": user["role"], "uid": user["id"]})
    return {"access_token": token, "user": _public_user(user)}


@router.post("/login-json", response_model=LoginResponse)
async def login_json(body: LoginJsonRequest):
    """JSON login for browser fetch clients."""
    user = get_user_by_email(body.email)
    if not user or not _verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="This account has been deactivated by an administrator.")
    token = create_access_token({"sub": user["email"], "role": user["role"], "uid": user["id"]})
    return {"access_token": token, "user": _public_user(user)}


@router.post("/change-password")
async def change_password(body: ChangePasswordRequest, user: dict = Depends(require_current_user)):
    if not _verify_password(body.current_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    with SessionLocal() as db:
        u = db.query(User).filter(User.id == user["id"]).first()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")
        u.password_hash = _hash_password(body.new_password)
        u.updated_at = _utcnow_iso()
        db.commit()
    return {"status": "ok", "message": "Password updated"}


@router.get("/me")
async def me(user: dict = Depends(require_current_user)):
    return _public_user(user)


@router.patch("/profile")
async def update_profile(body: ProfileUpdateRequest, user: dict = Depends(require_current_user)):
    with SessionLocal() as db:
        u = db.query(User).filter(User.id == user["id"]).first()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")
        if body.name is not None:
            u.name = body.name.strip()
        if body.phone is not None:
            u.phone = body.phone.strip() or None
        if body.organization is not None:
            u.organization = body.organization.strip() or None
        if body.region is not None:
            u.region = body.region.strip() or None
        if body.preferred_crop is not None:
            u.preferred_crop = body.preferred_crop.strip() or None
        u.updated_at = _utcnow_iso()
        db.commit()
        db.refresh(u)
        return {"status": "ok", "user": _public_user(_user_to_dict(u))}
