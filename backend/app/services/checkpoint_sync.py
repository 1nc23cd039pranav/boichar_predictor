"""
checkpoint_sync.py - Optional startup bootstrapper for cloud deployments (Render/Railway/Fly).
When CHECKPOINT_BASE_URL (or per-model URL overrides) is set and local checkpoint binaries
were excluded from git, downloads missing weights atomically on boot.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

import httpx

import app.config as cfg

logger = logging.getLogger("biochar.checkpoints")

CORE_CHECKPOINTS: tuple[tuple[str, str], ...] = (
    ("seg_resnet50.pt", "SEG_MODEL_URL"),
    ("residue_classifier.pt", "CLS_MODEL_URL"),
    ("spectral_gan.pt", "SPEC_MODEL_URL"),
    ("biochar_yield_xgb.joblib", "XGB_MODEL_URL"),
)


def ensure_checkpoints_available() -> dict[str, bool]:
    """Download missing checkpoint files if URL env vars are configured."""
    base_url = (getattr(cfg, "CHECKPOINT_BASE_URL", "") or os.getenv("CHECKPOINT_BASE_URL", "")).strip().rstrip("/")
    ckpt_dir: Path = cfg.CHECKPOINT_DIR
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    status: dict[str, bool] = {}
    for filename, url_env in CORE_CHECKPOINTS:
        dest = ckpt_dir / filename
        if dest.exists() and dest.stat().st_size > 1024:
            status[filename] = True
            continue

        direct_url = os.getenv(url_env, "").strip()
        src_url = direct_url or (f"{base_url}/{filename}" if base_url else "")
        if not src_url:
            status[filename] = False
            continue

        tmp_path = ckpt_dir / f".{filename}.download"
        try:
            logger.info("Fetching missing checkpoint %s from %s ...", filename, src_url)
            with httpx.stream("GET", src_url, follow_redirects=True, timeout=120.0) as resp:
                resp.raise_for_status()
                with tmp_path.open("wb") as fh:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                        fh.write(chunk)
            if tmp_path.exists() and tmp_path.stat().st_size > 1024:
                tmp_path.replace(dest)
                status[filename] = True
                logger.info("Downloaded checkpoint %s (%d bytes)", filename, dest.stat().st_size)
            else:
                tmp_path.unlink(missing_ok=True)
                status[filename] = False
        except Exception as exc:
            tmp_path.unlink(missing_ok=True)
            status[filename] = False
            logger.warning("Checkpoint download failed for %s: %s", filename, exc)
    return status
