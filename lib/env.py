"""Load Xiaomi / xiaogpt environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from lib.token_auth import ensure_mi_token, has_pass_token_auth


@dataclass(frozen=True)
class XiaomiEnv:
    mi_user: str
    mi_pass: str
    mi_did: str | None
    hardware: str
    use_command: bool
    cookie: str | None

    @classmethod
    def from_env(cls) -> XiaomiEnv:
        mi_user = os.getenv("MI_USER", "").strip()
        mi_pass = os.getenv("MI_PASS", "").strip()
        mi_did = os.getenv("MI_DID", "").strip() or None
        hardware = os.getenv("MI_HARDWARE", "LX06").strip() or "LX06"
        use_command = os.getenv("MI_USE_COMMAND", "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        cookie = os.getenv("MI_COOKIE", "").strip() or None
        return cls(
            mi_user=mi_user,
            mi_pass=mi_pass,
            mi_did=mi_did,
            hardware=hardware,
            use_command=use_command,
            cookie=cookie,
        )

    def validate(self) -> None:
        if self.cookie:
            return
        if has_pass_token_auth():
            if not self.mi_user:
                raise SystemExit("passToken 模式仍需填写 MI_USER（任意占位或真实账号均可）")
            ensure_mi_token()
            return
        missing = []
        if not self.mi_user:
            missing.append("MI_USER")
        if not self.mi_pass:
            missing.append("MI_PASS")
        if missing:
            raise SystemExit(
                f"缺少必填环境变量: {', '.join(missing)}\n"
                "可选方案:\n"
                "  1. 填写 MI_USER + MI_PASS\n"
                "  2. 填写 MI_PASS_TOKEN + MI_USER_ID + MI_DEVICE_ID（passToken 登录）\n"
                "  3. 填写 MI_COOKIE（抓包 cookie）"
            )


def load_dotenv_if_present() -> None:
    """Load .env from project root when python-dotenv is available."""
    root = Path(__file__).resolve().parent.parent
    env_file = root / ".env"
    if not env_file.exists():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_file, override=False)
    except ImportError:
        pass


def require_xiaomi_env() -> XiaomiEnv:
    load_dotenv_if_present()
    env = XiaomiEnv.from_env()
    env.validate()
    return env
