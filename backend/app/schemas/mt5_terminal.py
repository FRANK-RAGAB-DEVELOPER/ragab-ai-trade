from datetime import datetime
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
