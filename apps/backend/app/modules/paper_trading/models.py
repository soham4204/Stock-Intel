import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, BigInteger, Numeric, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base

class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(100), default="Primary Paper Portfolio")
    initial_cash: Mapped[float] = mapped_column(Numeric(18, 2), default=100000.0)
    current_cash: Mapped[float] = mapped_column(Numeric(18, 2), default=100000.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    orders = relationship("PaperOrder", back_populates="portfolio", cascade="all, delete-orphan", lazy="raise")
    positions = relationship("Position", back_populates="portfolio", cascade="all, delete-orphan", lazy="raise")

class PaperOrder(Base):
    __tablename__ = "paper_orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(String(36), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False)
    recommendation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    instrument_id: Mapped[int] = mapped_column(Integer, ForeignKey("instruments.id"), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # BUY, SELL
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    order_type: Mapped[str] = mapped_column(String(20), default="LIMIT") # MARKET, LIMIT
    limit_price: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    target_price: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    fill_price: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="CREATED") # CREATED, PENDING, FILLED, REJECTED, CANCELLED
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    portfolio = relationship("Portfolio", back_populates="orders", lazy="raise")

class Position(Base):
    __tablename__ = "positions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(String(36), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False)
    instrument_id: Mapped[int] = mapped_column(Integer, ForeignKey("instruments.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    average_price: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    stop_loss: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    target_price: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    style: Mapped[str] = mapped_column(String(20), default="swing")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    portfolio = relationship("Portfolio", back_populates="positions", lazy="raise")

