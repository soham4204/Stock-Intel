from datetime import datetime, date
from typing import Optional

from sqlalchemy import String, Date, DateTime, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class MLPrediction(Base):
    """One swing forecast, scored after 10 later daily sessions exist."""

    __tablename__ = "ml_predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(30), nullable=False)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    close: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    predicted_return_10d: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)
    win_probability: Mapped[float] = mapped_column(Numeric(8, 4), nullable=False)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    realized_return_10d: Mapped[Optional[float]] = mapped_column(Numeric(10, 4), nullable=True)
    direction_hit: Mapped[Optional[bool]] = mapped_column(nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("symbol", "as_of", name="uq_ml_prediction_symbol_day"),
    )
