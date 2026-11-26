"""
auth.py - Authentication router using bcrypt + JWT and shared DATABASE_PATH.
"""
from __future__ import annotations

import logging
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, Field

from app.config import DATABASE_PATH

logger = logging.getLogger("auth")

# Require env var in production; generate ephemeral runtime key in dev instead of a static literal
_env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
if _env_secret:
    SECRET_KEY = _env_secret
else:
    SECRET_KEY = secrets.token_urlsafe(32)
    logger.warning("JWT_SECRET_KEY is not set; using ephemeral per-process secret (dev only).")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _get_db() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_users_table() -> None:
    """Create the users table if it does not exist."""
    conn = _get_db()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'farmer',
                organization TEXT,
                region TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "organization" not in existing_cols:
            conn.execute("ALTER TABLE users ADD COLUMN organization TEXT")
        if "region" not in existing_cols:
            conn.execute("ALTER TABLE users ADD COLUMN region TEXT")
        conn.commit()
    finally:
        conn.close()


def get_user_by_email(email: str) -> Optional[dict]:
    initialize_users_table()
    conn = _get_db()
    try:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email.lower().strip(),)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def create_user(email: str, password: str, name: str, role: str = "farmer") -> dict:
    initialize_users_table()
    hashed = _hash_password(password)
    clean_email = email.lower().strip()
    conn = _get_db()
    try:
        conn.execute(
            "INSERT INTO users (email, password_hash, name, role) VALUES (?, ?, ?, ?)",
            (clean_email, hashed, name.strip(), role),
        )
        conn.commit()
        return get_user_by_email(clean_email)  # type: ignore[return-value]
    finally:
        conn.close()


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
    email: str = Field(..., min_length=3, description="User email")
    password: str = Field(..., min_length=6, description="Password (min 6 chars)")
    name: str = Field(..., min_length=1, description="Display name")
    role: str = Field("farmer", description="User role: farmer | researcher | admin")


class LoginJsonRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6)


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    organization: Optional[str] = Field(None, max_length=180)
    region: Optional[str] = Field(None, max_length=120)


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
    return get_user_by_email(email)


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
        "name": user["name"],
        "role": user["role"],
        "organization": user.get("organization"),
        "region": user.get("region"),
        "created_at": user["created_at"],
    }


@router.post("/register", response_model=LoginResponse)
async def register(body: RegisterRequest):
    if get_user_by_email(body.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    allowed_roles = {"farmer", "researcher", "admin"}
    role = body.role if body.role in allowed_roles else "farmer"
    user = create_user(body.email, body.password, body.name, role)
    token = create_access_token({"sub": user["email"], "role": user["role"]})
    return {"access_token": token, "user": _public_user(user)}


@router.post("/login", response_model=LoginResponse)
async def login(form: OAuth2PasswordRequestForm = Depends()):
    user = get_user_by_email(form.username)
    if not user or not _verify_password(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token({"sub": user["email"], "role": user["role"]})
    return {"access_token": token, "user": _public_user(user)}


@router.post("/login-json", response_model=LoginResponse)
async def login_json(body: LoginJsonRequest):
    """JSON login for browser fetch clients."""
    user = get_user_by_email(body.email)
    if not user or not _verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token({"sub": user["email"], "role": user["role"]})
    return {"access_token": token, "user": _public_user(user)}


@router.post("/change-password")
async def change_password(body: ChangePasswordRequest, user: dict = Depends(require_current_user)):
    if not _verify_password(body.current_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    conn = _get_db()
    try:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (_hash_password(body.new_password), user["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return {"status": "ok", "message": "Password updated"}


@router.get("/me")
async def me(user: dict = Depends(require_current_user)):
    return _public_user(user)


@router.patch("/profile")
async def update_profile(body: ProfileUpdateRequest, user: dict = Depends(require_current_user)):
    conn = _get_db()
    try:
        new_name = body.name.strip() if body.name is not None else user["name"]
        new_org = body.organization.strip() if body.organization is not None else user.get("organization")
        new_region = body.region.strip() if body.region is not None else user.get("region")
        conn.execute(
            "UPDATE users SET name = ?, organization = ?, region = ? WHERE id = ?",
            (new_name, new_org, new_region, user["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    updated = get_user_by_email(user["email"])
    return {"status": "ok", "user": _public_user(updated)}  # type: ignore[arg-type]
