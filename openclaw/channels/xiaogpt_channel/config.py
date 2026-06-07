"""XiaoGPT channel configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

from lib.env import XiaomiEnv, load_dotenv_if_present
def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _pick(*keys: str, default: str = "") -> str:
    for key in keys:
        if val := os.getenv(key, "").strip():
            return val
    return default


def _parse_keyword_env() -> tuple[str, ...]:
    raw = os.getenv("XIAOGPT_KEYWORD", "").strip()
    if not raw:
        return ("小龙虾",)
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return tuple(parts) if parts else ("小龙虾",)


@dataclass
class XiaoGPTChannelConfig:
    enabled: bool = False
    mi_user: str = ""
    mi_pass: str = ""
    mi_did: str | None = None
    hardware: str = "LX06"
    mute_xiaoai: bool = True
    stream: bool = True
    max_tts_chars: int = 500
    agent: str = "main"
    system_prompt: str = "你是运行在小爱音箱上的 OpenClaw 助手，请简洁回答。"
    use_command: bool = False
    cookie: str | None = None
    mi_pass_token: str | None = None
    mi_user_id: str | None = None
    mi_device_id: str | None = None
    keyword: tuple[str, ...] = ("小龙虾",)
    sidecar_cwd: str | None = None
    python_path: str | None = None

    def validate(self) -> None:
        if self.cookie:
            return
        if self.mi_pass_token and self.mi_user_id:
            if not self.mi_user:
                raise ValueError("passToken 模式需要 mi_user（或 XIAOGPT_MI_USER / MI_USER）")
            return
        if not self.mi_user or not self.mi_pass:
            raise ValueError(
                "需要小米账号：填写 mi_user/mi_pass，或 mi_pass_token/mi_user_id，或 cookie"
            )

    def truncate_for_tts(self, text: str) -> str:
        text = (text or "").strip()
        if not text:
            return ""
        if len(text) <= self.max_tts_chars:
            return text
        return text[: self.max_tts_chars] + "内容较长，后续部分已省略。"

    def apply_to_process_env(self) -> None:
        """Sync config into os.environ for miservice / lib helpers."""
        mapping = {
            "MI_USER": self.mi_user,
            "MI_PASS": self.mi_pass,
            "MI_DID": self.mi_did or "",
            "MI_HARDWARE": self.hardware,
            "MI_USE_COMMAND": "true" if self.use_command else "false",
            "MI_COOKIE": self.cookie or "",
            "MI_PASS_TOKEN": self.mi_pass_token or "",
            "MI_USER_ID": self.mi_user_id or "",
            "MI_DEVICE_ID": self.mi_device_id or "",
        }
        for key, value in mapping.items():
            if value:
                os.environ[key] = value

    def to_xiaomi_env(self) -> XiaomiEnv:
        self.apply_to_process_env()
        return XiaomiEnv(
            mi_user=self.mi_user,
            mi_pass=self.mi_pass,
            mi_did=self.mi_did,
            hardware=self.hardware,
            use_command=self.use_command,
            cookie=self.cookie,
        )

    @classmethod
    def from_env(cls) -> XiaoGPTChannelConfig:
        load_dotenv_if_present()
        return cls(
            enabled=_env_bool("XIAOGPT_ENABLED", False),
            mi_user=_pick("XIAOGPT_MI_USER", "MI_USER"),
            mi_pass=_pick("XIAOGPT_MI_PASS", "MI_PASS"),
            mi_did=_pick("XIAOGPT_MI_DID", "MI_DID") or None,
            hardware=_pick("XIAOGPT_HARDWARE", "MI_HARDWARE", default="LX06"),
            mute_xiaoai=_env_bool("XIAOGPT_MUTE_XIAOAI", True),
            stream=_env_bool("XIAOGPT_STREAM", True),
            max_tts_chars=_env_int("XIAOGPT_MAX_TTS_CHARS", 500),
            agent=_pick("XIAOGPT_AGENT", default="main"),
            system_prompt=os.getenv(
                "XIAOGPT_SYSTEM_PROMPT",
                "你是运行在小爱音箱上的 OpenClaw 助手，请简洁回答。",
            ).strip(),
            use_command=_env_bool("XIAOGPT_USE_COMMAND", _env_bool("MI_USE_COMMAND", False)),
            cookie=_pick("XIAOGPT_COOKIE", "MI_COOKIE") or None,
            mi_pass_token=_pick("XIAOGPT_MI_PASS_TOKEN", "MI_PASS_TOKEN") or None,
            mi_user_id=_pick("XIAOGPT_MI_USER_ID", "MI_USER_ID") or None,
            mi_device_id=_pick("XIAOGPT_MI_DEVICE_ID", "MI_DEVICE_ID") or None,
            sidecar_cwd=_pick("XIAOGPT_SIDECAR_CWD") or None,
            python_path=_pick("XIAOGPT_PYTHON_PATH") or None,
            keyword=_parse_keyword_env(),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> XiaoGPTChannelConfig:
        keyword = data.get("keyword", ("小龙虾",))
        if isinstance(keyword, list):
            keyword = tuple(keyword)
        return cls(
            enabled=bool(data.get("enabled", False)),
            mi_user=str(data.get("mi_user", "")),
            mi_pass=str(data.get("mi_pass", "")),
            mi_did=data.get("mi_did"),
            hardware=str(data.get("hardware", "LX06")),
            mute_xiaoai=bool(data.get("mute_xiaoai", True)),
            stream=bool(data.get("stream", True)),
            max_tts_chars=int(data.get("max_tts_chars", 500)),
            agent=str(data.get("agent", "main")),
            system_prompt=str(
                data.get(
                    "system_prompt",
                    "你是运行在小爱音箱上的 OpenClaw 助手，请简洁回答。",
                )
            ),
            use_command=bool(data.get("use_command", False)),
            cookie=data.get("cookie"),
            mi_pass_token=data.get("mi_pass_token"),
            mi_user_id=data.get("mi_user_id"),
            mi_device_id=data.get("mi_device_id"),
            keyword=keyword,
        )

    def auth_mode(self) -> str:
        if self.cookie:
            return "cookie"
        if self.mi_pass_token and self.mi_user_id:
            return "passToken"
        return "password"
