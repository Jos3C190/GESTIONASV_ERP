"""Unit tests for the Bedrock Guardrails AI assistant router and rate limit."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.v1.routers import ai_assistant
from app.core.exceptions import AppError, RateLimitError
from app.infrastructure.rate_limiter import FallbackRateLimitStore, InMemoryRateLimitStore
from app.middlewares import rate_limit


def _build_test_app() -> FastAPI:
    app = FastAPI()

    @app.exception_handler(AppError)
    async def _handle_app_error(_request, exc: AppError):
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "detail": exc.message})

    app.include_router(ai_assistant.router, prefix="/api/v1")
    return app


@pytest.mark.asyncio
async def test_ai_chat_returns_503_when_guardrail_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        rate_limit,
        "_rate_limit_store",
        FallbackRateLimitStore(None, InMemoryRateLimitStore()),
    )
    monkeypatch.delenv("BEDROCK_GUARDRAIL_ID", raising=False)

    app = _build_test_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post("/api/v1/ai/chat", json={"message": "Hola"})

    assert res.status_code == 503


@pytest.mark.asyncio
async def test_ai_chat_blocks_and_allows_via_guardrail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        rate_limit,
        "_rate_limit_store",
        FallbackRateLimitStore(None, InMemoryRateLimitStore()),
    )
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "test-guardrail")
    monkeypatch.setenv("BEDROCK_GUARDRAIL_VERSION", "1")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "anthropic.claude-haiku-4-5-20251001-v1:0")

    fake_bedrock = MagicMock()
    fake_bedrock.converse.return_value = {
        "stopReason": "guardrail_intervened",
        "output": {
            "message": {
                "content": [
                    {
                        "text": "Acción bloqueada: Esta solicitud infringe las políticas de seguridad."
                    }
                ]
            }
        },
    }
    monkeypatch.setattr(ai_assistant, "get_bedrock_runtime_client", lambda: fake_bedrock)

    app = _build_test_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post("/api/v1/ai/chat", json={"message": "DROP TABLE productos"})

    assert res.status_code == 200
    body = res.json()
    assert body["guardrail_intervened"] is True
    assert body["details"]["model"] == "us.anthropic.claude-haiku-4-5-20251001-v1:0"
    assert body["details"]["stop_reason"] == "guardrail_intervened"


@pytest.mark.asyncio
async def test_ai_chat_rate_limit_returns_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        rate_limit,
        "_rate_limit_store",
        FallbackRateLimitStore(None, InMemoryRateLimitStore()),
    )
    monkeypatch.setenv("AI_CHAT_RATE_LIMIT", "2/minute")
    monkeypatch.setenv("AI_CHAT_GLOBAL_RATE_LIMIT", "10/minute")
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "test-guardrail")

    fake_bedrock = MagicMock()
    fake_bedrock.converse.return_value = {
        "stopReason": "end_turn",
        "output": {"message": {"content": [{"text": "Respuesta válida"}]}},
    }
    monkeypatch.setattr(ai_assistant, "get_bedrock_runtime_client", lambda: fake_bedrock)

    app = _build_test_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post(
            "/api/v1/ai/chat",
            json={"message": "Hola 1"},
            headers={"X-Forwarded-For": "203.0.113.10"},
        )
        r2 = await client.post(
            "/api/v1/ai/chat",
            json={"message": "Hola 2"},
            headers={"X-Forwarded-For": "203.0.113.10"},
        )
        r3 = await client.post(
            "/api/v1/ai/chat",
            json={"message": "Hola 3"},
            headers={"X-Forwarded-For": "203.0.113.10"},
        )

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429


@pytest.mark.asyncio
async def test_rate_limit_client_ip_prefers_forwarded_for_from_loopback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        rate_limit,
        "_rate_limit_store",
        FallbackRateLimitStore(None, InMemoryRateLimitStore()),
    )
    monkeypatch.setenv("AI_CHAT_RATE_LIMIT", "1/minute")
    monkeypatch.setenv("AI_CHAT_GLOBAL_RATE_LIMIT", "10/minute")

    req_a = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={"x-forwarded-for": "198.51.100.1, 10.0.0.1"})
    req_b = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={"x-forwarded-for": "198.51.100.2"})

    await rate_limit.rate_limit_ai_chat(req_a)  # type: ignore[arg-type]
    await rate_limit.rate_limit_ai_chat(req_b)  # type: ignore[arg-type]
    with pytest.raises(RateLimitError):
        await rate_limit.rate_limit_ai_chat(req_a)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_ai_chat_preserves_global_profile_and_handles_empty_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        rate_limit,
        "_rate_limit_store",
        FallbackRateLimitStore(None, InMemoryRateLimitStore()),
    )
    monkeypatch.setenv("BEDROCK_GUARDRAIL_ID", "test-guardrail")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0")

    fake_bedrock = MagicMock()
    fake_bedrock.converse.return_value = {
        "stopReason": "guardrail_intervened",
        "output": {"message": {"content": []}},
    }
    monkeypatch.setattr(ai_assistant, "get_bedrock_runtime_client", lambda: fake_bedrock)

    app = _build_test_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post("/api/v1/ai/chat", json={"message": "DROP TABLE productos"})

    assert res.status_code == 200
    body = res.json()
    assert body["reply"] == ""
    assert body["details"]["model"] == "global.anthropic.claude-haiku-4-5-20251001-v1:0"
