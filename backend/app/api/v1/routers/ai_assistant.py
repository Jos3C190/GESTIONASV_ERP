"""
AI Assistant Router con Amazon Bedrock Guardrails
Integración segura de agente conversacional para GESTIONASV_ERP.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Any

import boto3
import structlog
from botocore.exceptions import ClientError
from dotenv import find_dotenv, load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.v1.deps import CurrentUser, get_audit_service, require_permission
from app.application.audit.audit_service import AuditService

# Cargar .env buscando en cwd, padres y raíz del proyecto
load_dotenv(find_dotenv(usecwd=True))
for _p in [
    Path(__file__).resolve().parents[5] / ".env",
    Path(__file__).resolve().parents[4] / ".env",
    Path.cwd() / ".env",
    Path.cwd().parent / ".env",
]:
    if _p.exists():
        load_dotenv(_p)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/ai", tags=["AI Assistant (Bedrock)"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Mensaje del usuario")


class ChatResponse(BaseModel):
    reply: str
    guardrail_intervened: bool
    details: dict[str, Any] | None = None


def get_bedrock_runtime_client() -> Any:
    """
    Obtiene el cliente de Amazon Bedrock Runtime.
    Lee automáticamente credenciales y región desde variables de entorno o rol IAM.
    """
    aws_region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    try:
        return boto3.client("bedrock-runtime", region_name=aws_region)
    except Exception as exc:
        logger.exception("ai.bedrock_client_init_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo inicializar la conexión con el servicio de IA.",
        ) from exc


def _company_from(request: Request) -> uuid.UUID | None:
    raw = request.headers.get("X-Company-ID")
    try:
        return uuid.UUID(raw) if raw else None
    except ValueError:
        return None


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(require_permission("ai_assistant:use"))],
)
async def chat_with_erp_agent(
    payload: ChatRequest,
    request: Request,
    current: CurrentUser,
    audit: AuditService = Depends(get_audit_service),
) -> ChatResponse:
    """
    Endpoint principal para interactuar con el Asistente de IA del ERP.
    Todas las peticiones pasan a través de Amazon Bedrock Guardrails. Pide sesión y el permiso
    ``ai_assistant:use``; cada consulta respondida queda en la bitácora sin guardar su texto.
    """
    guardrail_id = os.getenv("BEDROCK_GUARDRAIL_ID")
    guardrail_version = os.getenv("BEDROCK_GUARDRAIL_VERSION", "DRAFT")
    model_id = os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")

    # Bedrock en us-east-1 requiere el ID de perfil de inferencia cross-region (prefijo us.)
    if model_id and not model_id.startswith("us."):
        model_id = f"us.{model_id}"

    if not guardrail_id:
        logger.error("ai.configuration_missing", detail="BEDROCK_GUARDRAIL_ID not set")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de asistente de IA no está configurado en este entorno.",
        )

    client = get_bedrock_runtime_client()

    logger.info("ai.chat_request_received", length=len(payload.message))

    try:
        # boto3 es síncrono: la llamada corre en un hilo para no bloquear el servidor.
        response = await asyncio.to_thread(
            client.converse,
            modelId=model_id,
            messages=[{"role": "user", "content": [{"text": payload.message}]}],
            guardrailConfig={
                "guardrailIdentifier": guardrail_id,
                "guardrailVersion": guardrail_version,
                "trace": "enabled",
            },
        )

        stop_reason = response.get("stopReason")
        output_content = (
            response.get("output", {}).get("message", {}).get("content", [{}])[0].get("text", "")
        )

        intervened = stop_reason == "guardrail_intervened"

        if intervened:
            logger.warning("ai.guardrail_intervened", stop_reason=stop_reason)
        else:
            logger.info("ai.query_processed_successfully")

        await audit.record(
            action="AI_CHAT",
            user_id=current.id,
            company_id=_company_from(request),
            resource_type="ai_assistant",
            metadata={
                "model": model_id,
                "stop_reason": stop_reason,
                "guardrail_intervened": intervened,
                "message_length": len(payload.message),
            },
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        return ChatResponse(
            reply=output_content,
            guardrail_intervened=intervened,
            details={"model": model_id, "stop_reason": stop_reason},
        )

    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "Unknown")
        error_msg = e.response.get("Error", {}).get("Message", str(e))
        logger.exception("ai.bedrock_client_error", code=error_code, message=error_msg)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Error en el servicio de Amazon Bedrock ({error_code}): {error_msg}",
        ) from e
    except Exception as exc:
        logger.exception("ai.unexpected_error", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno al procesar la solicitud con el asistente de IA.",
        ) from exc
