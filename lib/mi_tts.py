"""TTS helpers with passToken dual-session (micoapi listen / xiaomiio command)."""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
from pathlib import Path

from aiohttp import ClientSession
from miservice import MiAccount, MiIOService, MiNAService, miio_command
from xiaogpt.config import HARDWARE_COMMAND_DICT, DEFAULT_COMMAND

from lib.env import XiaomiEnv
from lib.mi_login import login_sid
from lib.token_auth import ensure_mi_token, has_pass_token_auth

logger = logging.getLogger("xiaoai-openclaw")

XIAOMIIO_TOKEN_PATH = Path.home() / ".mi.token.xiaomiio"


def _prepare_xiaomiio_token(base_token: Path) -> Path:
    """Copy passToken credentials to an isolated file for xiaomiio login."""
    if not base_token.is_file():
        raise RuntimeError(f"缺少 token 文件: {base_token}")
    data = json.loads(base_token.read_text())
    minimal = {
        k: data[k]
        for k in ("deviceId", "userId", "passToken")
        if k in data
    }
    XIAOMIIO_TOKEN_PATH.write_text(json.dumps(minimal, indent=2))
    return XIAOMIIO_TOKEN_PATH

# xiaogpt 文档：这些型号 mina TTS 可能无声，需 command 模式
COMMAND_TTS_HARDWARE = frozenset({"LX04", "X10A", "L05B", "L05C", "L05b", "L05c"})


def needs_command_tts(hardware: str, use_command: bool) -> bool:
    return use_command or hardware.upper() in {h.upper() for h in COMMAND_TTS_HARDWARE}


def tts_command_for(hardware: str) -> str:
    return HARDWARE_COMMAND_DICT.get(hardware, DEFAULT_COMMAND)[0]


async def send_mina_tts(
    mina: MiNAService, device_id: str, text: str
) -> dict:
    result = await mina.text_to_speech(device_id, text)
    code = result.get("code")
    inner = (result.get("data") or {}).get("code")
    if code != 0 or inner not in (0, None):
        raise RuntimeError(f"mina TTS 失败: {result}")
    return result


class CommandTtsSession:
    """Persistent xiaomiio session for command TTS (avoids token conflicts with micoapi)."""

    def __init__(self) -> None:
        self._session: ClientSession | None = None
        self._miio: MiIOService | None = None

    async def open(self, env: XiaomiEnv) -> None:
        if self._miio:
            return
        xiaomiio_token = _prepare_xiaomiio_token(ensure_mi_token())
        self._session = ClientSession()
        account = MiAccount(
            self._session,
            env.mi_user,
            env.mi_pass or "unused",
            str(xiaomiio_token),
        )
        await login_sid(account, "xiaomiio")
        self._miio = MiIOService(account)

    async def close(self) -> None:
        if self._session:
            await self._session.close()
        self._session = None
        self._miio = None

    @property
    def miio(self) -> MiIOService:
        if not self._miio:
            raise RuntimeError("CommandTtsSession 未 open")
        return self._miio


_TRANSIENT_TTS_CODES = frozenset({-704220025})


def _check_command_result(result: object) -> None:
    if isinstance(result, dict) and result.get("code", 0) != 0:
        raise RuntimeError(f"command TTS 失败: {result}")
    if isinstance(result, int) and result != 0:
        raise RuntimeError(f"command TTS 失败: code={result}")


def _is_transient_tts_error(exc: Exception) -> bool:
    msg = str(exc)
    return any(str(code) in msg for code in _TRANSIENT_TTS_CODES)


async def send_command_tts(
    env: XiaomiEnv,
    text: str,
    *,
    command_session: CommandTtsSession | None = None,
) -> None:
    if not env.mi_did:
        raise RuntimeError("command TTS 需要 MI_DID（音箱 miotDID）")

    cmd = f"{tts_command_for(env.hardware)} {text}"
    action_cmd = (
        f'action {{"did":"{env.mi_did}","siid":5,"aiid":3,"in":[{json.dumps(text)}]}}'
    )
    logger.info("command TTS: %s (did=%s)", cmd[:80], env.mi_did)

    async def _run(miio: MiIOService) -> None:
        result = await miio_command(miio, env.mi_did, cmd)
        try:
            _check_command_result(result)
            return
        except Exception as primary_err:
            if not _is_transient_tts_error(primary_err):
                raise
            logger.warning("5-x 指令失败，尝试 miot action: %s", primary_err)
            action_result = await miio_command(miio, env.mi_did, action_cmd)
            _check_command_result(action_result)

    last_error: Exception | None = None
    for attempt in range(3):
        try:
            if command_session:
                await _run(command_session.miio)
            else:
                base_token = ensure_mi_token()
                xiaomiio_token = _prepare_xiaomiio_token(base_token)
                async with ClientSession() as session:
                    account = MiAccount(
                        session,
                        env.mi_user,
                        env.mi_pass or "unused",
                        str(xiaomiio_token),
                    )
                    await login_sid(account, "xiaomiio")
                    miio = MiIOService(account)
                    await _run(miio)
            return
        except Exception as exc:
            last_error = exc
            if attempt < 2 and _is_transient_tts_error(exc):
                wait = 1.5 * (attempt + 1)
                logger.warning("command TTS 繁忙，%ss 后重试 (%d/3)", wait, attempt + 2)
                await asyncio.sleep(wait)
                continue
            raise
    if last_error:
        raise last_error


async def send_tts_message(
    env: XiaomiEnv,
    mina: MiNAService,
    device_id: str,
    text: str,
    *,
    command_session: CommandTtsSession | None = None,
) -> None:
    if needs_command_tts(env.hardware, env.use_command):
        await send_command_tts(env, text, command_session=command_session)
        return
    await send_mina_tts(mina, device_id, text)
