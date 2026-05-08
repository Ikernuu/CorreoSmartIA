"""
Retell Custom LLM WebSocket handler.
Retell connects here and sends/receives messages in real time during a call.

Protocol: https://docs.retellai.com/api-references/llm-websocket
"""
import json
import logging
from fastapi import WebSocket, WebSocketDisconnect

from agent.llm import chat

logger = logging.getLogger(__name__)


async def handle_websocket(websocket: WebSocket) -> None:
    await websocket.accept()
    call_id: str = ""
    conversation: list[dict] = []  # running message history (without system)

    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            event = data.get("interaction_type")

            # ----------------------------------------------------------------
            # call_details — sent once at the start, contains call metadata
            # ----------------------------------------------------------------
            if event == "call_details":
                call_id = data.get("call", {}).get("call_id", "")
                logger.info(f"[{call_id}] Call started via WebSocket")
                continue

            # ----------------------------------------------------------------
            # response_required — Retell wants the next agent utterance
            # ----------------------------------------------------------------
            if event in ("response_required", "reminder_required"):
                transcript = data.get("transcript", [])

                # Convert Retell transcript format → OpenAI messages format
                conversation = _transcript_to_messages(transcript)

                response_text, conversation = await chat(conversation)

                payload = {
                    "response_id": data.get("response_id"),
                    "content": response_text,
                    "content_complete": True,
                    "end_call": False,
                }
                await websocket.send_text(json.dumps(payload))
                logger.info(f"[{call_id}] Sent response: {response_text[:80]}...")

    except WebSocketDisconnect:
        logger.info(f"[{call_id}] WebSocket disconnected")
    except Exception as e:
        logger.error(f"[{call_id}] WebSocket error: {e}", exc_info=True)
        try:
            await websocket.close(code=1011)
        except Exception:
            pass


def _transcript_to_messages(transcript: list[dict]) -> list[dict]:
    """Maps Retell transcript objects to OpenAI chat message format."""
    messages = []
    for turn in transcript:
        role = turn.get("role", "")
        content = turn.get("content", "")
        if role == "agent":
            messages.append({"role": "assistant", "content": content})
        elif role == "user":
            messages.append({"role": "user", "content": content})
    return messages
