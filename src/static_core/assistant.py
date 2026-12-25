"""Explicit orchestration boundary joining chat with opt-in conversation persistence."""

from __future__ import annotations

from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from static_core.memory import ConversationSave, SQLiteMemoryStore
from static_core.providers.base import ChatMessage


class AssistantError(RuntimeError):
    """A safe assistant orchestration failure."""


class AssistantResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    content: str
    model: str
    provider: str
    session_id: str | None = None
    saved: bool = False


class AssistantService:
    def __init__(self, coordinator, memory_store: SQLiteMemoryStore | None = None) -> None:
        self.coordinator = coordinator
        self.memory_store = memory_store

    async def respond(
        self,
        messages: list[ChatMessage],
        *,
        session_id: str | None = None,
        persist: bool = False,
    ) -> AssistantResult:
        if persist and self.memory_store is None:
            raise AssistantError("Memory is disabled; enable it before saving conversations.")
        result = await self.coordinator.chat(messages)
        saved_session = session_id
        if persist:
            saved_session = session_id or uuid4().hex
            first_user = next(message.content for message in messages if message.role == "user")
            self.memory_store.save_conversation(
                ConversationSave(
                    session_id=saved_session,
                    title=first_user[:160],
                    messages=[message.model_dump() for message in messages],
                )
            )
        return AssistantResult(
            content=result.content,
            model=result.model,
            provider=result.provider,
            session_id=saved_session,
            saved=persist,
        )
