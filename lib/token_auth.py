"""Bootstrap ~/.mi.token from passToken (skip password login)."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger("xiaoai-openclaw")

DEFAULT_TOKEN_PATH = Path.home() / ".mi.token"
DEVICE_ID_CACHE = Path(__file__).resolve().parent.parent / ".cache" / "mi_device_id"


def has_pass_token_auth() -> bool:
    return bool(
        os.getenv("MI_PASS_TOKEN", "").strip()
        and os.getenv("MI_USER_ID", "").strip()
    )


def _env_identity() -> tuple[str, str]:
    return (
        os.getenv("MI_USER_ID", "").strip(),
        os.getenv("MI_PASS_TOKEN", "").strip(),
    )


def _resolve_device_id(token_path: Path) -> str:
    device_id = os.getenv("MI_DEVICE_ID", "").strip()
    if device_id:
        return device_id

    user_id, pass_token = _env_identity()
    if token_path.is_file():
        try:
            existing = json.loads(token_path.read_text())
            if (
                existing.get("userId") == user_id
                and existing.get("passToken") == pass_token
                and (cached := existing.get("deviceId"))
            ):
                return cached
        except Exception:
            pass

    if DEVICE_ID_CACHE.is_file():
        cached = DEVICE_ID_CACHE.read_text().strip()
        if cached:
            return cached

    from miservice.miaccount import get_random

    generated = get_random(16).upper()
    DEVICE_ID_CACHE.parent.mkdir(parents=True, exist_ok=True)
    DEVICE_ID_CACHE.write_text(generated)
    logger.warning(
        "未设置 MI_DEVICE_ID，已生成并缓存 %s；若登录失败，请从浏览器 Cookie 填写 MI_DEVICE_ID",
        generated,
    )
    return generated


def build_token_from_env(token_path: Path) -> dict:
    return {
        "deviceId": _resolve_device_id(token_path),
        "userId": os.getenv("MI_USER_ID", "").strip(),
        "passToken": os.getenv("MI_PASS_TOKEN", "").strip(),
    }


def ensure_mi_token(token_path: Path | None = None) -> Path:
    """
    If MI_PASS_TOKEN + MI_USER_ID are set, write ~/.mi.token.

    miservice will use passToken on serviceLogin and skip password auth.
    """
    if not has_pass_token_auth():
        return token_path or DEFAULT_TOKEN_PATH

    path = token_path or DEFAULT_TOKEN_PATH
    new_partial = build_token_from_env(path)

    if path.is_file():
        try:
            existing = json.loads(path.read_text())
            if (
                existing.get("userId") == new_partial["userId"]
                and existing.get("passToken") == new_partial["passToken"]
            ):
                # 保持 deviceId 与已缓存的 serviceToken
                new_partial["deviceId"] = existing.get("deviceId") or new_partial["deviceId"]
                for sid in ("micoapi", "xiaomiio"):
                    if sid in existing:
                        new_partial[sid] = existing[sid]
                if new_partial == existing:
                    logger.info("复用已有 ~/.mi.token")
                    return path
        except Exception:
            pass

    path.write_text(json.dumps(new_partial, indent=2, ensure_ascii=False))
    logger.info("已用 passToken 写入 %s", path)
    return path
