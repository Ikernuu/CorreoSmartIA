import json
import logging
from openai import AsyncOpenAI
from agent.prompt import build_system_prompt
from agent.tools import TOOLS, execute_tool
from config import settings

logger = logging.getLogger(__name__)
client = AsyncOpenAI(api_key=settings.openai_api_key)

# Máximo de rondas de tool calling para evitar bucles infinitos
MAX_TOOL_ROUNDS = 5


async def get_agent_response(
    transcript: list[dict],
    call_id: str = "",
) -> tuple[str, bool]:
    """
    Procesa el transcript de la conversación y devuelve la respuesta del agente.

    Returns:
        (response_text, end_call) — end_call=True si el agente debe colgar.
    """
    messages = [{"role": "system", "content": build_system_prompt()}]

    for turn in transcript:
        role = turn.get("role", "")
        content = turn.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    for round_num in range(MAX_TOOL_ROUNDS):
        try:
            response = await client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.4,
                max_tokens=300,
            )
        except Exception as e:
            logger.error("Error llamando a OpenAI (call_id=%s): %s", call_id, e)
            return "Disculpe, tuve un problema técnico. ¿Podría repetir lo que dijo?", False

        choice = response.choices[0]
        message = choice.message

        # Sin tool calls — respuesta final de texto
        if not message.tool_calls:
            text = message.content or ""
            end_call = _should_end_call(text)
            return text.strip(), end_call

        # Hay tool calls — ejecutarlas y continuar
        messages.append(message)  # añade el mensaje del asistente con tool_calls

        for tool_call in message.tool_calls:
            tool_name = tool_call.function.name
            try:
                tool_args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                logger.error("JSON inválido en tool arguments: %s", tool_call.function.arguments)
                tool_args = {}

            tool_result = execute_tool(tool_name, tool_args)
            logger.info("Tool %s resultado: %s", tool_name, tool_result)

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": tool_result,
            })

    # Si llega aquí se agotaron las rondas
    logger.warning("Se agotaron las rondas de tool calling (call_id=%s)", call_id)
    return "Disculpe, tardé demasiado en procesar su solicitud. ¿Puede repetirla?", False


def _should_end_call(text: str) -> bool:
    """Detecta si el agente quiere terminar la llamada."""
    end_phrases = ["hasta pronto", "hasta luego", "que tenga", "adiós", "adios", "buenas noches", "buen día"]
    lower = text.lower()
    return any(phrase in lower for phrase in end_phrases)
