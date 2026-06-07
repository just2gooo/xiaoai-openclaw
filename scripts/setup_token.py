#!/usr/bin/env python3
"""用 passToken 初始化 ~/.mi.token，并测试登录。"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.env import require_xiaomi_env
from lib.token_auth import ensure_mi_token, has_pass_token_auth


async def test_login() -> None:
    from aiohttp import ClientSession
    from miservice import MiAccount, MiNAService

    from lib.mi_login import prime_mi_logins

    env = require_xiaomi_env()
    if not has_pass_token_auth():
        raise SystemExit(
            "请先在 .env 填写:\n"
            "  MI_PASS_TOKEN=...\n"
            "  MI_USER_ID=...\n"
            "  MI_DEVICE_ID=...   # 可选"
        )

    token_path = ensure_mi_token()
    print(f"token 文件: {token_path}")

    async with ClientSession() as session:
        account = MiAccount(
            session,
            env.mi_user,
            env.mi_pass or "unused",
            str(token_path),
        )
        await prime_mi_logins(account)
        print("passToken 登录成功")
        mina = MiNAService(account)
        devices = await mina.device_list()
        print(f"发现 {len(devices)} 台音箱")
        for dev in devices:
            print(
                f"  - {dev.get('name')} hardware={dev.get('hardware')} "
                f"miotDID={dev.get('miotDID')}"
            )


if __name__ == "__main__":
    asyncio.run(test_login())
