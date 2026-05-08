"""
Retell webhook handler — receives lifecycle events for each call.
Events: call_started, call_ended, call_analyzed
"""
import hmac
import hashlib
import logging
from datetime import datetime

from fastapi import Request, HTTPException
from sqlalchemy.orm import Session

from config import RETELL_API_KEY
from database.models import Call
from analysis.analyzer import analyze_call

logger = logging.getLogger(__name__)


def verify_signature(body: bytes, signature: str | None) -> bool:
    if not RETELL_API_KEY:
        return True  # skip in dev without key
    if not signature:
        return False
    expected = hmac.new(RETELL_API_KEY.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


async def handle_webhook(request: Request, db: Session) -> dict:
    body = await request.body()
    signature = request.headers.get("x-retell-signature")

    if not verify_signature(body, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    event: str = payload.get("event", "")
    call_data: dict = payload.get("data", {})
    call_id: str = call_data.get("call_id", "")

    logger.info(f"Retell event: {event} | call_id: {call_id}")

    if event == "call_started":
        _upsert_call(db, call_data, status="in_progress")

    elif event == "call_ended":
        _upsert_call(db, call_data, status="completed")
        # Fire-and-forget analysis
        transcript = call_data.get("transcript", "")
        if transcript:
            try:
                await analyze_call(call_id=call_id, transcript=transcript, db=db)
            except Exception as e:
                logger.error(f"Analysis failed for {call_id}: {e}")

    elif event == "call_analyzed":
        # Retell's own analysis result (optional, we do our own in analyzer.py)
        logger.info(f"Retell analysis received for {call_id}")

    return {"received": True}


def _upsert_call(db: Session, data: dict, status: str) -> None:
    call_id = data.get("call_id", "")
    existing = db.query(Call).filter(Call.id == call_id).first()

    if existing:
        existing.status = status
        if status == "completed":
            existing.ended_at = datetime.utcnow()
            existing.transcript = data.get("transcript")
            duration = data.get("duration_ms")
            if duration:
                existing.duration_seconds = duration // 1000
    else:
        call = Call(
            id=call_id,
            agent_id=data.get("agent_id", ""),
            from_number=data.get("from_number", ""),
            to_number=data.get("to_number", ""),
            status=status,
        )
        db.add(call)

    db.commit()
