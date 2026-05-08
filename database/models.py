from datetime import datetime
from sqlalchemy import Column, String, DateTime, Text, Integer, Float
from .db import Base


class Call(Base):
    __tablename__ = "calls"

    id = Column(String, primary_key=True)          # call_id de Retell
    agent_id = Column(String, nullable=False)
    from_number = Column(String)
    to_number = Column(String)
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    transcript = Column(Text, nullable=True)
    status = Column(String, default="in_progress")  # in_progress | completed | failed


class CallAnalysis(Base):
    __tablename__ = "call_analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    call_id = Column(String, nullable=False, index=True)
    sentiment = Column(String, nullable=True)       # positive | neutral | negative
    intent = Column(String, nullable=True)          # reserva | consulta | cancelacion | otro
    appointment_booked = Column(String, nullable=True)  # "si" | "no"
    summary = Column(Text, nullable=True)
    follow_up = Column(Text, nullable=True)
    analyzed_at = Column(DateTime, default=datetime.utcnow)
    model_used = Column(String, nullable=True)
    tokens_used = Column(Integer, nullable=True)
