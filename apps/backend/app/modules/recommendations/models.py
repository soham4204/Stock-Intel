import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, BigInteger, Numeric, ForeignKey, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from app.core.database import Base

class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    instrument_id: Mapped[int] = mapped_column(Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, index=True)
    strategy: Mapped[str] = mapped_column(String(50), default="MTM-01")
    horizon_days: Mapped[int] = mapped_column(Integer, default=10)
    signal: Mapped[str] = mapped_column(String(20), nullable=False) # BUY, WATCH, REJECT
    setup_score: Mapped[float] = mapped_column(Numeric(6, 2), nullable=False)
    quality_score: Mapped[float] = mapped_column(Numeric(6, 2), default=0.0)
    entry_low: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    entry_high: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    stop_loss: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    target_1: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    target_2: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    risk_reward: Mapped[float] = mapped_column(Numeric(6, 2), default=2.0)
    confidence: Mapped[float] = mapped_column(Numeric(4, 2), default=0.7)
    data_quality: Mapped[str] = mapped_column(String(20), default="VALID")
    model_version: Mapped[str] = mapped_column(String(50), default="rule_mtm_01")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    instrument = relationship("Instrument", back_populates="recommendations", lazy="raise")

