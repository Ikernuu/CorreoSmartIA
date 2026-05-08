"""
GPT-4o mini with function calling.
Handles the full conversation loop: send messages → execute tool calls → return response.
"""
import json
import logging
from typing import AsyncGenerator

from openai import AsyncOpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL
from agent.prompt import build_system_prompt
from agent.tools import TOOLS
from calendar_service.google_calendar import (
    book_appointment,
    check_appointments,
    cancel_appointment,
    get_available_slots,
)

logger = logging.getLogger(__name__)
client = AsyncOpenAI(api_key=OPENAI_API_KEY)


async def _execute_tool(name: str, arguments: dict) -> str:
    try:
        if name == "reservar_cita":
            result = book_appointment(
                nombre=arguments["nombre"],
                telefono=arguments["telefono"],
                fecha=arguments["fecha"],
                hora=arguments["hora"],
                motivo=arguments.get("motivo", ""),
            )
            if result["success"]:
                return f"Cita reservada correctamente. ID de evento: {result['event_id']}"
            return "No se pudo reservar la cita. Intenta con otra fecha u hora."

        elif name == "consultar_cita":
            citas = check_appointments(telefono=arguments["telefono"])
            if not citas:
                return "No se encontraron citas activas para este número."
            lines = [f"- {c['fecha']} a las {c['hora']}: {c['summary']}" for c in citas]
            return "Citas encontradas:\n" + "\n".join(lines)

        elif name == "cancelar_cita":
            result = cancel_appointment(
                telefono=arguments["telefono"],
                fecha=arguments.get("fecha", ""),
            )
            if result["success"]:
                cancelled = result["cancelled"]
                return f"Cita del {cancelled['fecha']} a las {cancelled['hora']} cancelada."
            return f"No se encontró la cita para cancelar. Razón: {result.get('reason', 'desconocida')}"

        elif name == "ver_disponibilidad":
            slots = get_available_slots(fecha=arguments["fecha"])
            if not slots:
                return f"No hay horarios disponibles el {arguments['fecha']}."
            return f"Horarios disponibles el {arguments['fecha']}: {', '.join(slots)}"

        return f"Herramienta desconocida: {name}"

    except Exception as e:
        logger.error(f"Error ejecutando herramienta {name}: {e}")
        return f"Error al ejecutar la acción: {str(e)}"


async def chat(
    messages: list[dict],
    max_tool_rounds: int = 5,
) -> tuple[str, list[dict]]:
    """
    Sends messages to GPT-4o mini and resolves all tool calls.
    Returns (final_text_response, updated_messages).
    """
    system = {"role": "system", "content": build_system_prompt()}
    full_messages = [system] + messages

    for _ in range(max_tool_rounds):
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=full_messages,
            tools=TOOLS,
            tool_choice="auto",
        )

        message = response.choices[0].message
        full_messages.append(message.model_dump(exclude_none=True))

        if not message.tool_calls:
            return message.content or "", full_messages[1:]  # strip system from history

        # Execute all tool calls in this round
        for tool_call in message.tool_calls:
            fn_name = tool_call.function.name
            fn_args = json.loads(tool_call.function.arguments)
            logger.info(f"Tool call: {fn_name}({fn_args})")

            tool_result = await _execute_tool(fn_name, fn_args)
            full_messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": tool_result,
            })

    # Fallback if max rounds reached
    return "Lo siento, no pude completar la acción. Por favor, inténtalo de nuevo.", full_messages[1:]
