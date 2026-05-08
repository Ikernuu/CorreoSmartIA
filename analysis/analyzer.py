import json
import logging
from datetime import datetime

from openai import AsyncOpenAI
from sqlalchemy import select

from config import settings
from database.db import AsyncSessionLocal
from database.models import Call, CallAnalysis

logger = logging.getLogger(__name__)
client = AsyncOpenAI(api_key=settings.openai_api_key)

ANALYSIS_PROMPT = """Eres un analista de calidad de llamadas para una empresa de reformas de cocinas, baños y armarios.

Analiza la siguiente transcripción de una llamada entre el agente de voz IA y un cliente potencial.

Devuelve ÚNICAMENTE un JSON válido con esta estructura exacta:
{
  "goal_achieved": true/false,
  "sentiment": "positive" | "neutral" | "negative",
  "confusion_points": ["punto 1", "punto 2"],
  "agent_errors": ["error 1", "error 2"],
  "improvement_suggestions": ["sugerencia 1", "sugerencia 2"],
  "summary": "Resumen breve de la llamada en 2-3 frases",
  "score": 8.5
}

Criterios:
- goal_achieved: ¿Se consiguió agendar, cancelar o modificar una cita con éxito?
- sentiment: ¿Cómo terminó el cliente? ¿Satisfecho, neutral o frustrado?
- confusion_points: Momentos donde el cliente tuvo que repetir o el agente no entendió
- agent_errors: Respuestas incorrectas, información falsa, respuestas fuera de lugar
- improvement_suggestions: Frases o cambios concretos en el prompt para mejorar
- score: Puntuación del 0 al 10 de la calidad de la llamada

Si la transcripción está vacía o es muy corta, devuelve score: null y goal_achieved: false.

TRANSCRIPCIÓN:
"""


async def analyze_call_async(call_id: str, transcript: str):
    """Analiza una llamada terminada y guarda el resultado en la base de datos."""
    if not transcript or len(transcript) < 50:
        logger.info("Transcripción demasiado corta para analizar (call_id=%s)", call_id)
        return

    logger.info("Iniciando análisis de call_id=%s", call_id)

    try:
        response = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "user", "content": ANALYSIS_PROMPT + transcript}
            ],
            temperature=0.2,
            max_tokens=600,
            response_format={"type": "json_object"},
        )

        raw = response.choices[0].message.content or "{}"
        analysis_data = json.loads(raw)

    except json.JSONDecodeError as e:
        logger.error("JSON inválido en análisis de call_id=%s: %s", call_id, e)
        return
    except Exception as e:
        logger.error("Error analizando call_id=%s: %s", call_id, e)
        return

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(CallAnalysis).where(CallAnalysis.call_id == call_id)
            )
            existing = result.scalar_one_or_none()
            if existing:
                logger.info("Análisis ya existe para call_id=%s, omitiendo", call_id)
                return

            analysis = CallAnalysis(
                call_id=call_id,
                analyzed_at=datetime.utcnow(),
                goal_achieved=analysis_data.get("goal_achieved"),
                sentiment=analysis_data.get("sentiment"),
                confusion_points=json.dumps(analysis_data.get("confusion_points", []), ensure_ascii=False),
                agent_errors=json.dumps(analysis_data.get("agent_errors", []), ensure_ascii=False),
                improvement_suggestions=json.dumps(analysis_data.get("improvement_suggestions", []), ensure_ascii=False),
                summary=analysis_data.get("summary"),
                score=analysis_data.get("score"),
            )

            # Marca la cita como creada si el objetivo se cumplió
            if analysis_data.get("goal_achieved"):
                call_result = await session.execute(select(Call).where(Call.call_id == call_id))
                call = call_result.scalar_one_or_none()
                if call and not call.appointment_created:
                    call.appointment_created = True

            session.add(analysis)
            await session.commit()
            logger.info(
                "Análisis guardado para call_id=%s — score=%.1f goal=%s",
                call_id,
                analysis_data.get("score") or 0,
                analysis_data.get("goal_achieved"),
            )

    except Exception as e:
        logger.error("Error guardando análisis para call_id=%s: %s", call_id, e)


async def get_weekly_report() -> dict:
    """Genera un resumen semanal de métricas para revisar el rendimiento del agente."""
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(CallAnalysis))
            analyses = result.scalars().all()

        if not analyses:
            return {"message": "Sin datos suficientes para el reporte"}

        scores = [a.score for a in analyses if a.score is not None]
        goals = [a for a in analyses if a.goal_achieved]
        positives = [a for a in analyses if a.sentiment == "positive"]
        negatives = [a for a in analyses if a.sentiment == "negative"]

        all_suggestions: list[str] = []
        all_errors: list[str] = []
        for a in analyses:
            if a.improvement_suggestions:
                all_suggestions.extend(json.loads(a.improvement_suggestions))
            if a.agent_errors:
                all_errors.extend(json.loads(a.agent_errors))

        return {
            "total_calls": len(analyses),
            "avg_score": round(sum(scores) / len(scores), 2) if scores else None,
            "goal_achieved_rate": f"{round(len(goals) / len(analyses) * 100)}%",
            "positive_sentiment_rate": f"{round(len(positives) / len(analyses) * 100)}%",
            "negative_sentiment_rate": f"{round(len(negatives) / len(analyses) * 100)}%",
            "top_errors": list(set(all_errors))[:5],
            "top_suggestions": list(set(all_suggestions))[:5],
        }

    except Exception as e:
        logger.error("Error generando reporte semanal: %s", e)
        return {"error": "No se pudo generar el reporte"}
