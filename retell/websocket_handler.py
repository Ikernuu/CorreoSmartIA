import json
import logging
from datetime import datetime

from fastapi import WebSocket, WebSocketDisconnect

from agent.llm import get_agent_response
from database.db import AsyncSessionLocal
from database.models import Call

logger = logging.getLogger(__name__)


async def handle_retell_websocket(websocket: WebSocket):
    """
    Maneja la conexión WebSocket de Retell Custom LLM.
    Retell se conecta aquí para cada llamada y envía el transcript en tiempo real.
    """
    await websocket.accept()
    call_id = ""
    caller_number = ""
    logger.info("Nueva conexión WebSocket de Retell aceptada")

    try:
        async for raw_message in websocket.iter_text():
            try:
                message = json.loads(raw_message)
            except json.JSONDecodeError:
                logger.warning("Mensaje WebSocket no válido recibido: %s", raw_message[:200])
                continue

            interaction_type = message.get("interaction_type", "")

            # Ping-pong para mantener la conexión viva
            if interaction_type == "ping_pong":
                await websocket.send_text(json.dumps({
                    "response_type": "ping_pong",
                    "timestamp": message.get("timestamp"),
                }))
                continue

            # Detalles iniciales de la llamada
            if interaction_type == "call_details":
                call_data = message.get("call", {})
                call_id = call_data.get("call_id", "")
                caller_number = call_data.get("from_number", "")
                logger.info("Llamada iniciada: call_id=%s from=%s", call_id, caller_number)
                await _save_call_start(call_id, caller_number)
                continue

            # Actualización de transcript sin necesidad de responder
            if interaction_type == "update_only":
                continue

            # El agente debe responder
            if interaction_type in ("response_required", "reminder_required"):
                turn_id = message.get("turn_id", 0)
                transcript = message.get("transcript", [])

                response_text, end_call = await get_agent_response(
                    transcript=transcript,
                    call_id=call_id,
                )

                await websocket.send_text(json.dumps({
                    "response_type": "response",
                    "response_id": turn_id,
                    "content": response_text,
                    "content_complete": True,
                    "end_call": end_call,
                }, ensure_ascii=False))

                logger.info("Respuesta enviada (call_id=%s, turn=%s): %s", call_id, turn_id, response_text[:80])
                continue

            logger.debug("Tipo de interacción desconocido: %s", interaction_type)

    except WebSocketDisconnect:
        logger.info("WebSocket desconectado (call_id=%s)", call_id)
    except Exception as e:
        logger.exception("Error inesperado en WebSocket (call_id=%s): %s", call_id, e)
        try:
            await websocket.send_text(json.dumps({
                "response_type": "response",
                "response_id": 0,
                "content": "Lo siento, tuve un problema técnico. Por favor vuelva a llamar.",
                "content_complete": True,
                "end_call": True,
            }))
        except Exception:
            pass


async def _save_call_start(call_id: str, caller_number: str):
    if not call_id:
        return
    try:
        async with AsyncSessionLocal() as session:
            call = Call(
                call_id=call_id,
                caller_number=caller_number,
                started_at=datetime.utcnow(),
            )
            session.add(call)
            await session.commit()
    except Exception as e:
        logger.error("No se pudo guardar el inicio de llamada: %s", e)
