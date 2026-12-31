"""add mt5 terminal registration

Revision ID: 5c04d636149f
Revises: fdd38fbbdf6f
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "5c04d636149f"
down_revision: Union[str, Sequence[str], None] = "fdd38fbbdf6f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mt5_terminals",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("trading_account_id", sa.UUID(), nullable=False),
        sa.Column("terminal_name", sa.String(100), nullable=False),
        sa.Column("broker_name", sa.String(150), nullable=True),
        sa.Column("broker_account_id", sa.String(100), nullable=True),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_revoked", sa.Boolean(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["trading_account_id"],
            ["trading_accounts.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )

    op.create_index(
        "ix_mt5_terminals_trading_account_id",
        "mt5_terminals",
        ["trading_account_id"],
    )
    op.create_index(
        "ix_mt5_terminals_user_id",
        "mt5_terminals",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_mt5_terminals_user_id",
        table_name="mt5_terminals",
    )
    op.drop_index(
        "ix_mt5_terminals_trading_account_id",
        table_name="mt5_terminals",
    )
    op.drop_table("mt5_terminals")
