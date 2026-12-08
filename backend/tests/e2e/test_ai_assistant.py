"""El asistente de IA pide sesión y permiso, y deja cada consulta en la bitácora."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from app.api.v1.routers import ai_assistant
from app.infrastructure.db.session import async_session_factory
from app.infrastructure.models.audit import AuditLog
from httpx import AsyncClient
from sqlalchemy import select

from tests.e2e.test_sales_discounts import _login

pytestmark = pytest.mark.e2e

CHAT = "/api/v1/ai/chat"


class _FakeBedrock:
    def __init__(self, stop_reason: str = "end_turn") -> None:
        self.stop_reason = stop_reason
        self.calls: list[dict[str, Any]] = []

    def converse(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(kwargs)
        return {
            "stopReason": self.stop_reason,
            "output": {"message": {"content": [{"text": "Respuesta de prueba"}]}},
        }


@pytest.fixture
def bedrock(monkeypatch: pytest.MonkeyPatch) -> _FakeBedrock:
    fake = _FakeBedrock()
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "guardrail-test")
    monkeypatch.setattr(ai_assistant, "get_bedrock_runtime_client", lambda: fake)
    return fake


async def test_chat_requires_a_session(e2e_client: AsyncClient, bedrock: _FakeBedrock) -> None:
    response = await e2e_client.post(CHAT, json={"message": "Hola"})
    assert response.status_code == 401, response.text
    assert bedrock.calls == []


async def test_chat_requires_the_permission(e2e_client: AsyncClient, bedrock: _FakeBedrock) -> None:
    _, headers = await _login(e2e_client, superuser=False, permissions=("sales:read",))
    response = await e2e_client.post(CHAT, json={"message": "Hola"}, headers=headers)
    assert response.status_code == 403, response.text
    assert bedrock.calls == []


async def test_chat_answers_and_records_the_query_without_its_text(
    e2e_client: AsyncClient, bedrock: _FakeBedrock
) -> None:
    user_id, headers = await _login(e2e_client, superuser=False, permissions=("ai_assistant:use",))
    message = "¿Cuánto vendimos ayer?"
    response = await e2e_client.post(CHAT, json={"message": message}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["reply"] == "Respuesta de prueba"
    assert body["guardrail_intervened"] is False
    assert len(bedrock.calls) == 1
    assert bedrock.calls[0]["guardrailConfig"]["guardrailIdentifier"] == "guardrail-test"

    async with async_session_factory() as session:
        entry = await session.scalar(
            select(AuditLog)
            .where(AuditLog.user_id == uuid.UUID(user_id), AuditLog.action == "AI_CHAT")
            .order_by(AuditLog.created_at.desc())
        )
    assert entry is not None
    assert entry.resource_type == "ai_assistant"
    assert str(entry.company_id) == headers["X-Company-ID"]
    assert entry.metadata_["message_length"] == len(message)
    assert entry.metadata_["guardrail_intervened"] is False
    assert message not in str(entry.metadata_)
