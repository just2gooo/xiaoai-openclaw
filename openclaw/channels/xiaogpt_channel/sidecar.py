#!/usr/bin/env python3
"""
OpenClaw xiaogpt sidecar — JSON-lines IPC over stdin/stdout.

stdout → OpenClaw: {"type":"ready"|"message"|"error"|"log", ...}
stdin  ← OpenClaw: {"type":"tts","text":"..."} | {"type":"ping"}
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from openclaw.channels.xiaogpt_channel.adapter import XiaoGPTAdapter, XiaoGPTAdapterError
from openclaw.channels.xiaogpt_channel.config import XiaoGPTChannelConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("xiaogpt-sidecar")


def emit(event: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
    sys.stdout.flush()


async def _read_stdin(adapter: XiaoGPTAdapter) -> None:
    while True:
        line = await asyncio.to_thread(sys.stdin.readline)
        if not line:
            return
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            emit({"type": "error", "message": f"invalid json: {line[:80]}"})
            continue
        msg_type = msg.get("type")
        if msg_type == "ping":
            emit({"type": "pong"})
        elif msg_type == "tts":
            text = (msg.get("text") or "").strip()
            if text:
                await adapter.send_tts(text)
                emit({"type": "tts_done", "text": text[:80]})
        else:
            emit({"type": "error", "message": f"unknown message type: {msg_type}"})


async def main() -> None:
    config = XiaoGPTChannelConfig.from_env()
    adapter = XiaoGPTAdapter(config)
    stdin_task: asyncio.Task | None = None
    try:
        await adapter.start()
        emit(
            {
                "type": "ready",
                "device_id": adapter.device_id,
                "mi_did": adapter.mi_did,
                "hardware": config.hardware,
            }
        )
        stdin_task = asyncio.create_task(_read_stdin(adapter))

        async def on_message(text: str, metadata: dict[str, Any]) -> None:
            emit(
                {
                    "type": "message",
                    "text": text,
                    "from": f"xiaogpt:{metadata.get('device_id') or adapter.device_id}",
                    "metadata": metadata,
                }
            )

        await adapter.listen_loop(on_message)
    except XiaoGPTAdapterError as exc:
        emit({"type": "error", "message": str(exc)})
        raise SystemExit(1) from exc
    except KeyboardInterrupt:
        pass
    finally:
        if stdin_task and not stdin_task.done():
            stdin_task.cancel()
        await adapter.stop()
        emit({"type": "stopped"})


if __name__ == "__main__":
    asyncio.run(main())
