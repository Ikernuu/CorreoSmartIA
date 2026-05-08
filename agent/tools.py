import json
import logging
from calendar_service.google_calendar import (
    check_availability,
    create_appointment,
    cancel_appointment,
    modify_appointment,
)

logger = logging.getLogger(__name__)

# Definición de tools para OpenAI function calling
TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "Comprueba los horarios disponibles para una fecha concreta. Úsala siempre antes de ofrecer o confirmar un horario al cliente.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Fecha a consultar en formato YYYY-MM-DD. Ejemplo: 2025-03-15",
                    }
                },
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_appointment",
            "description": "Crea una cita de visita en el calendario. Úsala solo después de confirmar todos los datos con el cliente.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Fecha de la cita en formato YYYY-MM-DD",
                    },
                    "time": {
                        "type": "string",
                        "description": "Hora de la cita en formato HH:MM. Ejemplo: 10:00",
                    },
                    "client_name": {
                        "type": "string",
                        "description": "Nombre completo del cliente",
                    },
                    "client_phone": {
                        "type": "string",
                        "description": "Número de teléfono del cliente",
                    },
                    "service_description": {
                        "type": "string",
                        "description": "Tipo de reforma o servicio que interesa al cliente (cocina, baño, armario, etc.)",
                    },
                },
                "required": ["date", "time", "client_name", "client_phone", "service_description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_appointment",
            "description": "Cancela una cita existente usando su ID de evento.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {
                        "type": "string",
                        "description": "ID del evento de Google Calendar a cancelar",
                    }
                },
                "required": ["event_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "modify_appointment",
            "description": "Cambia la fecha u hora de una cita existente.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {
                        "type": "string",
                        "description": "ID del evento de Google Calendar a modificar",
                    },
                    "new_date": {
                        "type": "string",
                        "description": "Nueva fecha en formato YYYY-MM-DD",
                    },
                    "new_time": {
                        "type": "string",
                        "description": "Nueva hora en formato HH:MM",
                    },
                },
                "required": ["event_id", "new_date", "new_time"],
            },
        },
    },
]


def execute_tool(tool_name: str, tool_args: dict) -> str:
    """Ejecuta la tool solicitada y devuelve el resultado como string JSON."""
    logger.info("Ejecutando tool: %s con args: %s", tool_name, tool_args)

    try:
        if tool_name == "check_availability":
            result = check_availability(tool_args["date"])

        elif tool_name == "create_appointment":
            result = create_appointment(
                date_str=tool_args["date"],
                time_str=tool_args["time"],
                client_name=tool_args["client_name"],
                client_phone=tool_args["client_phone"],
                service_description=tool_args["service_description"],
            )

        elif tool_name == "cancel_appointment":
            result = cancel_appointment(tool_args["event_id"])

        elif tool_name == "modify_appointment":
            result = modify_appointment(
                event_id=tool_args["event_id"],
                new_date_str=tool_args["new_date"],
                new_time_str=tool_args["new_time"],
            )

        else:
            result = {"error": f"Tool desconocida: {tool_name}"}

    except KeyError as e:
        logger.error("Argumento faltante en tool %s: %s", tool_name, e)
        result = {"error": f"Falta el argumento: {e}"}
    except Exception as e:
        logger.exception("Error inesperado ejecutando tool %s", tool_name)
        result = {"error": "Error interno al ejecutar la acción"}

    return json.dumps(result, ensure_ascii=False)
