from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MT5TerminalCreate(BaseModel):
    trading_account_id: UUID
    terminal_name: str = Field(min_length=1, max_length=100)
    broker_name: str | None = Field(default=None, max_length=150)
    broker_account_id: str | None = Field(default=None, max_length=100)


class MT5TerminalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trading_account_id: UUID
    terminal_name: str
    broker_name: str | None
    broker_account_id: str | None
    is_active: bool
    is_revoked: bool
    last_seen_at: datetime | None
    created_at: datetime


class MT5TerminalCreated(MT5TerminalResponse):
    access_token: str
    token_type: str = "bearer"


class MT5TerminalStatusReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_status: Literal["connected", "disconnected"]
    account_trade_mode: Literal["demo"]

    broker_server: str | None = Field(default=None, min_length=1, max_length=150)
    account_currency: str = Field(pattern=r"^[A-Z]{3}$")

    account_balance: Decimal = Field(ge=0, le=1000000000000)
    account_equity: Decimal = Field(ge=0, le=1000000000000)
    account_margin: Decimal = Field(ge=0, le=1000000000000)
    account_free_margin: Decimal = Field(ge=0, le=1000000000000)

    terminal_version: str = Field(min_length=1, max_length=50)


class MT5TerminalMonitoringResponse(BaseModel):
    id: UUID
    trading_account_id: UUID
    terminal_name: str
    broker_name: str | None
    broker_account_id: str | None

    monitoring_status: Literal[
        "connected",
        "disconnected",
        "never_connected",
        "revoked",
    ]

    last_seen_at: datetime | None
    connection_status: str | None
    status_reported_at: datetime | None

    account_trade_mode: str | None
    broker_server: str | None
    account_currency: str | None
    account_balance: Decimal | None
    account_equity: Decimal | None
    account_margin: Decimal | None
    account_free_margin: Decimal | None
    terminal_version: str | None

    execution_enabled: Literal[False] = False
