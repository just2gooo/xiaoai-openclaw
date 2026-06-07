"""Polling helpers — mute Xiao AI as early as possible on new utterances."""

from __future__ import annotations

import asyncio
import logging
import time

from aiohttp import ClientSession
from xiaogpt.xiaogpt import MiGPT

logger = logging.getLogger("xiaoai-openclaw")

POLL_INTERVAL_SEC = 0.3


async def mute_xiaoai_playback(migpt: MiGPT) -> None:
    """Force-stop speaker playback (best-effort)."""
    try:
        await migpt.mina_service.player_pause(migpt.device_id)
    except Exception:
        pass
    await migpt.stop_if_xiaoai_is_playing()


async def poll_latest_ask_mute_all(migpt: MiGPT) -> None:
    """
    Like xiaogpt poll_latest_ask, but pauses native Xiao AI on every new utterance.

    Must run before consume loop processes last_record, so mute happens in the poll
    thread as soon as the conversation API returns a new query.
    """
    async with ClientSession() as session:
        session._cookie_jar = migpt.cookie_jar
        while True:
            new_record = await migpt.get_latest_ask_from_xiaoai(session)
            start = time.perf_counter()
            await migpt.polling_event.wait()
            if new_record and migpt.config.mute_xiaoai:
                await mute_xiaoai_playback(migpt)
                logger.debug(
                    "已尝试打断小爱原生回答: %s",
                    (new_record.get("query") or "")[:40],
                )
            elapsed = time.perf_counter() - start
            if elapsed < POLL_INTERVAL_SEC:
                await asyncio.sleep(POLL_INTERVAL_SEC - elapsed)
