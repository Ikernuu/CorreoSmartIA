"""
Post-call analysis using GPT-4o mini.
Runs automatically after every call ends and saves results to the database.
"""
import json
import logging
from datetime import datetime

from openai import AsyncOpenAI
from sqlalchemy.orm import Session

from config import OPENAI_API_KEY, OPENAI_MODEL
from database.models import CallAnalysis

logger = logging.getLogger(__name__)
client = AsyncOpenAI(api_key=OPENAI_API_KEY)

ANALYSIS_PROMPT = """Analiza la siguiente transcripción de una llamada telefónica de gestión de citas.

Devuelve SOLO un JSON válido con esta estructura exacta:
{
  "sentiment": "positive" | "neutral" | "negative",
  "intent": "reserva" | "consulta" | "cancelacion" | "otro",
  "appointment_booked": "si" | "no",
  "summary": "Resumen breve de la llamada en 1-2 frases.",
  "follow_up": "Acción de seguimiento recomendada, si aplica. Si no aplica, deja vacío."
}

Transcripción:
"""


async def analyze_call(call_id: str, transcript: str, db: Session) -> CallAnalysis | None:
    if not transcript.strip():
        return None

    try:
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "user", "content": ANALYSIS_PROMPT + transcript},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )

        content = response.choices[0].message.content or "{}"
        result = json.loads(content)
        tokens = response.usage.total_tokens if response.usage else None

        analysis = CallAnalysis(
            call_id=call_id,
            sentiment=result.get("sentiment"),
            intent=result.get("intent"),
            appointment_booked=result.get("appointment_booked"),
            summary=result.get("summary"),
            follow_up=result.get("follow_up"),
            analyzed_at=datetime.utcnow(),
            model_used=OPENAI_MODEL,
            tokens_used=tokens,
        )
        db.add(analysis)
        db.commit()
        logger.info(f"Analysis saved for call {call_id}: {result.get('intent')} / {result.get('sentiment')}")
        return analysis

    except Exception as e:
        logger.error(f"Failed to analyze call {call_id}: {e}")
        return None
