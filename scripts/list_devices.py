#!/usr/bin/env python3
"""列出当前小米账号下的小爱音箱设备。"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lib.env import require_xiaomi_env
from lib.migpt_client import list_speaker_devices


def print_devices(data: dict) -> None:
    print("\n=== Mina 音箱列表 ===")
    for i, dev in enumerate(data.get("mina", []), 1):
        print(
            f"  [{i}] name={dev.get('name')} "
            f"hardware={dev.get('hardware')} "
            f"deviceID={dev.get('deviceID')} "
            f"miotDID={dev.get('miotDID')}"
        )

    print("\n=== MiIO 设备列表 ===")
    for i, dev in enumerate(data.get("miio", []), 1):
        print(
            f"  [{i}] name={dev.get('name')} "
            f"model={dev.get('model')} "
            f"did={dev.get('did')}"
        )

    print("\n=== 当前选中设备 ===")
    print(f"  deviceID: {data.get('selected_device_id')}")
    print(f"  MI_DID:   {data.get('selected_mi_did')}")
    print("\n建议写入 .env:")
    print("  MI_HARDWARE=<hardware>")
    print("  MI_DID=<miotDID>")


async def main() -> None:
    env = require_xiaomi_env()
    data = await list_speaker_devices(env)
    print_devices(data)
    print("\n原始 JSON:")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
