"""add mt5 terminal account status

Revision ID: 37ac24100e4c
Revises: 5c04d636149f
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "37ac24100e4c"
down_revision: Union[str, Sequence[str], None] = "5c04d636149f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("mt5_terminals", sa.Column("connection_status", sa.String(20), nullable=True))
    op.add_column("mt5_terminals", sa.Column("account_trade_mode", sa.String(20), nullable=True))
    op.add_column("mt5_terminals", sa.Column("broker_server", sa.String(150), nullable=True))
    op.add_column("mt5_terminals", sa.Column("account_currency", sa.String(10), nullable=True))
    op.add_column("mt5_terminals", sa.Column("account_balance", sa.Numeric(20, 8), nullable=True))
    op.add_column("mt5_terminals", sa.Column("account_equity", sa.Numeric(20, 8), nullable=True))
    op.add_column("mt5_terminals", sa.Column("account_margin", sa.Numeric(20, 8), nullable=True))
    op.add_column("mt5_terminals", sa.Column("account_free_margin", sa.Numeric(20, 8), nullable=True))
    op.add_column("mt5_terminals", sa.Column("terminal_version", sa.String(50), nullable=True))
    op.add_column("mt5_terminals", sa.Column("status_reported_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("mt5_terminals", "status_reported_at")
    op.drop_column("mt5_terminals", "terminal_version")
    op.drop_column("mt5_terminals", "account_free_margin")
    op.drop_column("mt5_terminals", "account_margin")
    op.drop_column("mt5_terminals", "account_equity")
    op.drop_column("mt5_terminals", "account_balance")
    op.drop_column("mt5_terminals", "account_currency")
    op.drop_column("mt5_terminals", "broker_server")
    op.drop_column("mt5_terminals", "account_trade_mode")
    op.drop_column("mt5_terminals", "connection_status")
