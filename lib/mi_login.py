"""Workaround for miservice login when passToken is omitted on 2nd sid."""

from __future__ import annotations

import logging

from miservice import MiAccount

logger = logging.getLogger("xiaoai-openclaw")


async def login_sid(account: MiAccount, sid: str) -> bool:
    """Login one Xiaomi service id using passToken-aware flow."""
    from miservice.miaccount import get_random

    if not account.token:
        account.token = {"deviceId": get_random(16).upper()}
    if account.token and sid in account.token:
        return True

    try:
        resp = await account._serviceLogin(f"serviceLogin?sid={sid}&_json=true")
        if resp["code"] != 0:
            logger.error("%s login step1 failed: %s", sid, resp.get("desc"))
            return False

        if "userId" in resp:
            account.token["userId"] = resp["userId"]
        if "passToken" in resp:
            account.token["passToken"] = resp["passToken"]

        service_token = await account._securityTokenService(
            resp["location"], resp["nonce"], resp["ssecurity"]
        )
        account.token[sid] = (resp["ssecurity"], service_token)
        if account.token_store:
            account.token_store.save_token(account.token)
        return True
    except Exception as exc:
        account.token = None
        if account.token_store:
            account.token_store.save_token()
        logger.exception("login %s failed: %s", sid, exc)
        return False


async def prime_mi_logins(account: MiAccount, *, need_miio: bool = False) -> None:
    """
    passToken 模式下 micoapi / xiaomiio 无法在同一 session 连续登录。
    默认只登录 micoapi（音箱列表、mina TTS、语音监听）。
    need_miio=True 时改为只登录 xiaomiio（command TTS）。
    """
    if need_miio:
        ok = await login_sid(account, "xiaomiio")
        if not ok:
            raise RuntimeError("小米 xiaomiio 登录失败，请检查 passToken 是否过期")
        return

    ok = await login_sid(account, "micoapi")
    if not ok:
        raise RuntimeError("小米 micoapi 登录失败，请检查 passToken 是否过期")
