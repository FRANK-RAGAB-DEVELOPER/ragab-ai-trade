from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class MT5Terminal(Base):
    __tablename__ = "mt5_terminals"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    trading_account_id: Mapped[UUID] = mapped_column(
        ForeignKey("trading_accounts.id", ondelete="CASCADE"),
        index=True,
    )
    terminal_name: Mapped[str] = mapped_column(String(100))
    broker_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    broker_account_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False)

    last_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    # MT5 connection and account status
    connection_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )
    account_trade_mode: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )
    broker_server: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )
    account_currency: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )
    account_balance: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 8),
        nullable=True,
    )
    account_equity: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 8),
        nullable=True,
    )
    account_margin: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 8),
        nullable=True,
    )
    account_free_margin: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 8),
        nullable=True,
    )
    terminal_version: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    status_reported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
