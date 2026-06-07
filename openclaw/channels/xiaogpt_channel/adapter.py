"""XiaoGPT adapter — wraps xiaogpt for OpenClaw channel use."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from xiaogpt.config import WAKEUP_KEYWORD
from xiaogpt.xiaogpt import MiGPT

from lib.env import XiaomiEnv
from lib.migpt_client import create_migpt
from lib.mi_tts import send_tts_message
from lib.poll import mute_xiaoai_playback, poll_latest_ask_mute_all
from lib.token_auth import ensure_mi_token, has_pass_token_auth
from openclaw.channels.xiaogpt_channel.config import XiaoGPTChannelConfig

logger = logging.getLogger("xiaogpt-channel")

MessageHandler = Callable[[str, dict[str, Any]], Awaitable[None] | None]


class XiaoGPTAdapterError(Exception):
    """Raised when adapter operations fail."""


class XiaoGPTAdapter:
    def __init__(self, config: XiaoGPTChannelConfig) -> None:
        self.config = config
        self._migpt: MiGPT | None = None
        self._poll_task: asyncio.Task | None = None
        self._consume_task: asyncio.Task | None = None
        self._started = False

    @property
    def device_id(self) -> str | None:
        return self._migpt.device_id if self._migpt else None

    @property
    def mi_did(self) -> str | None:
        if self._migpt and self._migpt.config.mi_did:
            return str(self._migpt.config.mi_did)
        return self.config.mi_did

    async def start(self) -> None:
        if self._started:
            return
        try:
            self.config.validate()
            self.config.apply_to_process_env()
            if has_pass_token_auth():
                ensure_mi_token()
            env = self.config.to_xiaomi_env()
            self._migpt = await create_migpt(
                env,
                mute_xiaoai=self.config.mute_xiaoai,
                keyword=self.config.keyword,
            )
            self._started = True
            logger.info(
                "XiaoGPTAdapter 已连接: hardware=%s device_id=%s mi_did=%s auth=%s",
                self.config.hardware,
                self.device_id,
                self.mi_did,
                self.config.auth_mode(),
            )
        except Exception as exc:
            await self.stop()
            raise XiaoGPTAdapterError(f"连接小米音箱失败: {exc}") from exc

    async def stop(self) -> None:
        for task in (self._consume_task, self._poll_task):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._poll_task = None
        self._consume_task = None
        if self._migpt:
            try:
                await self._migpt.close()
            except Exception:
                logger.exception("关闭 MiGPT 会话时出错")
        self._migpt = None
        self._started = False
        logger.info("XiaoGPTAdapter 已停止")

    async def send_tts(self, text: str) -> None:
        self._require_started()
        speech = self.config.truncate_for_tts(text)
        if not speech:
            raise XiaoGPTAdapterError("TTS 文本为空")
        try:
            env = self.config.to_xiaomi_env()
            # 与 migpt 已解析的 mi_did 保持一致
            if self.mi_did:
                env = XiaomiEnv(
                    mi_user=env.mi_user,
                    mi_pass=env.mi_pass,
                    mi_did=self.mi_did,
                    hardware=env.hardware,
                    use_command=env.use_command,
                    cookie=env.cookie,
                )
            logger.info("播报 (%d 字): %s", len(speech), speech[:80])
            if self.config.mute_xiaoai:
                await mute_xiaoai_playback(self._migpt)
            await send_tts_message(
                env,
                self._migpt.mina_service,
                self._migpt.device_id,
                speech,
            )
            await self._migpt.wait_for_tts_finish()
        except Exception as exc:
            raise XiaoGPTAdapterError(f"音箱播报失败: {exc}") from exc

    async def listen_loop(self, on_message: MessageHandler) -> None:
        """Block until cancelled; invokes on_message(text, metadata) per utterance."""
        self._require_started()
        if self._poll_task or self._consume_task:
            raise XiaoGPTAdapterError("listen_loop 已在运行")

        migpt = self._migpt
        if self.config.mute_xiaoai:
            self._poll_task = asyncio.create_task(poll_latest_ask_mute_all(migpt))
        else:
            self._poll_task = asyncio.create_task(migpt.poll_latest_ask())
        self._consume_task = asyncio.create_task(
            self._consume_messages(migpt, on_message)
        )
        try:
            await asyncio.gather(self._poll_task, self._consume_task)
        except asyncio.CancelledError:
            raise
        finally:
            await self.stop()

    async def _consume_messages(
        self, migpt: MiGPT, on_message: MessageHandler
    ) -> None:
        while True:
            migpt.polling_event.set()
            record = await migpt.last_record.get()
            migpt.polling_event.clear()

            raw_query = (record.get("query") or "").strip()
            if not raw_query:
                continue
            if not self._should_forward(raw_query):
                logger.debug("跳过非触发词消息: %s", raw_query)
                continue

            text = self._normalize_query(raw_query)
            metadata = self._build_metadata(record, raw_query)
            logger.info("收到用户语音: %s", text)

            if self.config.mute_xiaoai:
                await mute_xiaoai_playback(migpt)

            try:
                result = on_message(text, metadata)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                logger.exception("on_message 回调处理失败")

    def _should_forward(self, query: str) -> bool:
        if not self.config.keyword:
            return True
        q = query.strip()
        if q.startswith(WAKEUP_KEYWORD):
            q = q[len(WAKEUP_KEYWORD) :].strip()
        lowered = q.lower()
        return any(lowered.startswith(k.lower()) for k in self.config.keyword)

    def _normalize_query(self, query: str) -> str:
        text = query
        if text.startswith(WAKEUP_KEYWORD):
            text = text[len(WAKEUP_KEYWORD) :].strip()
        if self.config.keyword:
            pattern = rf"^({'|'.join(re.escape(k) for k in self.config.keyword)})"
            text = re.sub(pattern, "", text).strip()
        return text or query

    def _build_metadata(self, record: dict, raw_query: str) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "mi_did": self.mi_did,
            "hardware": self.config.hardware,
            "source": "xiaogpt",
            "raw_query": raw_query,
            "record": record,
        }

    def _require_started(self) -> None:
        if not self._started or not self._migpt:
            raise XiaoGPTAdapterError("适配器未启动，请先 await adapter.start()")
