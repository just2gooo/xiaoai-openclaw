#!/usr/bin/env python3
"""让小爱音箱播报一段测试文本，用于验证连接。"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.env import require_xiaomi_env
from lib.migpt_client import send_tts

DEFAULT_TEXT = "xiaoai-openclaw 连接测试成功。"


async def main() -> None:
    parser = argparse.ArgumentParser(description="小爱音箱 TTS 测试")
    parser.add_argument("--text", default=DEFAULT_TEXT, help="播报内容")
    args = parser.parse_args()

    env = require_xiaomi_env()
    await send_tts(env, args.text)
    print("TTS 测试完成。")


if __name__ == "__main__":
    asyncio.run(main())
