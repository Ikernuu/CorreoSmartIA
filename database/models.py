from datetime import datetime
from sqlalchemy import String, Text, DateTime, Float, Boolean, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database.db import Base


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    caller_number: Mapped[str | None] = mapped_column(String(30))
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    transcript: Mapped[str | None] = mapped_column(Text)
    appointment_created: Mapped[bool] = mapped_column(Boolean, default=False)
    appointment_id: Mapped[str | None] = mapped_column(String(200))
    call_ended_reason: Mapped[str | None] = mapped_column(String(100))

    analysis: Mapped["CallAnalysis | None"] = relationship(back_populates="call", uselist=False)


class CallAnalysis(Base):
    __tablename__ = "call_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(String(100), ForeignKey("calls.call_id"), unique=True)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    goal_achieved: Mapped[bool | None] = mapped_column(Boolean)
    sentiment: Mapped[str | None] = mapped_column(String(20))  # positive / neutral / negative
    confusion_points: Mapped[str | None] = mapped_column(Text)  # JSON list
    agent_errors: Mapped[str | None] = mapped_column(Text)      # JSON list
    improvement_suggestions: Mapped[str | None] = mapped_column(Text)  # JSON list
    summary: Mapped[str | None] = mapped_column(Text)
    score: Mapped[float | None] = mapped_column(Float)  # 0.0 - 10.0

    call: Mapped["Call"] = relationship(back_populates="analysis")
