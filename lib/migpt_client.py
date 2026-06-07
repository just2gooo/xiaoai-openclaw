"""Wrapper around xiaogpt.MiGPT for device connection and TTS."""

from __future__ import annotations

import logging
from miservice import MiAccount, MiIOService, MiNAService
from xiaogpt.config import Config
from xiaogpt.xiaogpt import MiGPT

from lib.env import XiaomiEnv
from lib.mi_login import prime_mi_logins
from lib.mi_tts import needs_command_tts, send_tts_message
from lib.token_auth import ensure_mi_token, has_pass_token_auth

logger = logging.getLogger("xiaoai-openclaw")


async def _resolve_mina_device_id(migpt: MiGPT) -> str:
    hardware_data = await migpt.mina_service.device_list()
    for h in hardware_data:
        if migpt.config.mi_did and h.get("miotDID") == str(migpt.config.mi_did):
            return h.get("deviceID")
        if h.get("hardware") == migpt.config.hardware:
            return h.get("deviceID")
    raise RuntimeError(
        f"未找到 hardware={migpt.config.hardware} 的音箱，请检查 MI_DID / MI_HARDWARE"
    )


def build_config(
    env: XiaomiEnv,
    *,
    mute_xiaoai: bool = True,
    verbose: int = 0,
    keyword: tuple[str, ...] = (),
    openai_key: str = "unused",
) -> Config:
    # xiaogpt Config 默认 bot=chatgptapi 且要求 openai_key 非空；
    # 监听/TTS 脚本不调用 LLM，用占位 key 绕过校验。
    return Config(
        hardware=env.hardware,
        account=env.mi_user,
        password=env.mi_pass or "unused",
        mi_did=env.mi_did or "",
        mute_xiaoai=mute_xiaoai,
        verbose=verbose,
        keyword=keyword,
        openai_key=openai_key,
        stream=False,
        use_command=env.use_command,
        cookie=env.cookie or "",
    )


async def create_migpt(env: XiaomiEnv, **config_kwargs) -> MiGPT:
    migpt = MiGPT(build_config(env, **config_kwargs))
    logger.info("正在登录小米账号并连接音箱 (hardware=%s)...", env.hardware)
    if has_pass_token_auth():
        token_path = ensure_mi_token()
        account = MiAccount(
            migpt.mi_session,
            env.mi_user,
            env.mi_pass or "unused",
            str(token_path),
        )
        await prime_mi_logins(account, need_miio=False)
        migpt.mina_service = MiNAService(account)
        migpt.miio_service = MiIOService(account)
        migpt.device_id = await _resolve_mina_device_id(migpt)
        if not migpt.config.mi_did:
            for h in await migpt.mina_service.device_list():
                if h.get("deviceID") == migpt.device_id:
                    migpt.config.mi_did = str(h.get("miotDID", ""))
                    break
        if needs_command_tts(env.hardware, env.use_command):
            logger.info(
                "硬件 %s 使用 command TTS（xiaomiio 独立会话）",
                env.hardware,
            )
        migpt.mi_session.cookie_jar.update_cookies(migpt.get_cookie())
        migpt.cookie_jar = migpt.mi_session.cookie_jar
        _ = migpt.tts
    else:
        await migpt.init_all_data()
    logger.info(
        "连接成功: device_id=%s mi_did=%s",
        migpt.device_id,
        migpt.config.mi_did,
    )
    return migpt


async def list_speaker_devices(env: XiaomiEnv) -> dict:
    """Login and return mina (+ miio when available) device entries."""
    migpt = await create_migpt(env, verbose=0)
    try:
        mina_devices = await migpt.mina_service.device_list()
        miio_devices: list = []
        if not has_pass_token_auth():
            miio_devices = await migpt.miio_service.device_list()
        return {
            "mina": mina_devices,
            "miio": miio_devices,
            "selected_device_id": migpt.device_id,
            "selected_mi_did": migpt.config.mi_did,
        }
    finally:
        await migpt.close()


async def send_tts(env: XiaomiEnv, text: str) -> None:
    migpt = await create_migpt(env)
    try:
        logger.info("播报: %s", text)
        await send_tts_message(env, migpt.mina_service, migpt.device_id, text)
        await migpt.wait_for_tts_finish()
        logger.info("播报完成")
    finally:
        await migpt.close()
