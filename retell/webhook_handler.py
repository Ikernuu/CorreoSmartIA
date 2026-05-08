import hashlib
import hmac
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Request, HTTPException, BackgroundTasks

from analysis.analyzer import analyze_call_async
from database.db import AsyncSessionLocal
from database.models import Call
from sqlalchemy import select
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


def _verify_retell_signature(payload: bytes, signature: str) -> bool:
    """Verifica que el webhook viene realmente de Retell."""
    if not settings.retell_webhook_secret:
        return True  # Sin secret configurado, se acepta todo (solo para desarrollo)
    expected = hmac.new(
        settings.retell_webhook_secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/webhook/retell")
async def retell_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Recibe eventos del ciclo de vida de las llamadas desde Retell:
    - call_started
    - call_ended
    - call_analyzed
    """
    payload = await request.body()
    signature = request.headers.get("x-retell-signature", "")

    if not _verify_retell_signature(payload, signature):
        logger.warning("Firma de webhook Retell inválida")
        raise HTTPException(status_code=401, detail="Firma inválida")

    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="JSON inválido")

    event = data.get("event", "")
    call_data = data.get("call", {})
    call_id = call_data.get("call_id", "")

    logger.info("Webhook Retell recibido: event=%s call_id=%s", event, call_id)

    if event == "call_started":
        await _handle_call_started(call_id, call_data)

    elif event == "call_ended":
        transcript = _extract_transcript(call_data)
        duration = call_data.get("duration_ms", 0) // 1000
        reason = call_data.get("disconnection_reason", "")
        await _handle_call_ended(call_id, transcript, duration, reason)
        # Analiza la llamada en segundo plano sin bloquear la respuesta
        background_tasks.add_task(analyze_call_async, call_id, transcript)

    elif event == "call_analyzed":
        logger.info("Retell finalizó el análisis de call_id=%s", call_id)

    return {"status": "ok"}


async def _handle_call_started(call_id: str, call_data: dict):
    caller = call_data.get("from_number", "")
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Call).where(Call.call_id == call_id))
            existing = result.scalar_one_or_none()
            if not existing:
                session.add(Call(
                    call_id=call_id,
                    caller_number=caller,
                    started_at=datetime.utcnow(),
                ))
                await session.commit()
    except Exception as e:
        logger.error("Error guardando call_started para %s: %s", call_id, e)


async def _handle_call_ended(call_id: str, transcript: str, duration: int, reason: str):
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Call).where(Call.call_id == call_id))
            call = result.scalar_one_or_none()
            if call:
                call.ended_at = datetime.utcnow()
                call.transcript = transcript
                call.duration_seconds = duration
                call.call_ended_reason = reason
                await session.commit()
            else:
                session.add(Call(
                    call_id=call_id,
                    ended_at=datetime.utcnow(),
                    transcript=transcript,
                    duration_seconds=duration,
                    call_ended_reason=reason,
                ))
                await session.commit()
    except Exception as e:
        logger.error("Error guardando call_ended para %s: %s", call_id, e)


def _extract_transcript(call_data: dict) -> str:
    """Convierte el transcript de Retell a texto plano legible."""
    transcript_list = call_data.get("transcript_object", [])
    if not transcript_list:
        return call_data.get("transcript", "")

    lines = []
    for turn in transcript_list:
        role = "Cliente" if turn.get("role") == "user" else "Agente"
        content = turn.get("content", "")
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines)
