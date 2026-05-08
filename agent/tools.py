"""
Tool definitions in OpenAI function-calling format.
These are sent to the LLM so it knows when and how to call each action.
"""

TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "reservar_cita",
            "description": "Reserva una cita nueva en el calendario. Úsala solo cuando el usuario haya confirmado todos los datos.",
            "parameters": {
                "type": "object",
                "properties": {
                    "nombre": {
                        "type": "string",
                        "description": "Nombre completo del cliente.",
                    },
                    "telefono": {
                        "type": "string",
                        "description": "Número de teléfono del cliente (con o sin prefijo internacional).",
                    },
                    "fecha": {
                        "type": "string",
                        "description": "Fecha de la cita en formato DD/MM/YYYY.",
                    },
                    "hora": {
                        "type": "string",
                        "description": "Hora de la cita en formato HH:MM (24h).",
                    },
                    "motivo": {
                        "type": "string",
                        "description": "Motivo o descripción opcional de la cita.",
                    },
                },
                "required": ["nombre", "telefono", "fecha", "hora"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "consultar_cita",
            "description": "Consulta las citas activas (futuras) de un cliente por su número de teléfono.",
            "parameters": {
                "type": "object",
                "properties": {
                    "telefono": {
                        "type": "string",
                        "description": "Número de teléfono del cliente.",
                    },
                },
                "required": ["telefono"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancelar_cita",
            "description": "Cancela una cita existente de un cliente.",
            "parameters": {
                "type": "object",
                "properties": {
                    "telefono": {
                        "type": "string",
                        "description": "Número de teléfono del cliente.",
                    },
                    "fecha": {
                        "type": "string",
                        "description": "Fecha de la cita a cancelar en formato DD/MM/YYYY. Opcional: si no se indica, se cancela la próxima.",
                    },
                },
                "required": ["telefono"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ver_disponibilidad",
            "description": "Devuelve los horarios libres disponibles para un día concreto.",
            "parameters": {
                "type": "object",
                "properties": {
                    "fecha": {
                        "type": "string",
                        "description": "Fecha a consultar en formato DD/MM/YYYY.",
                    },
                },
                "required": ["fecha"],
            },
        },
    },
]
