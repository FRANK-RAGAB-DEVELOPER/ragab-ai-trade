from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_mt5_terminal_token
from app.db.session import get_db
from app.models.mt5_terminal import MT5Terminal
from app.models.trading_account import TradingAccount
from app.models.user import User


mt5_bearer = HTTPBearer(auto_error=False)


async def get_authenticated_mt5_terminal(
    credentials: HTTPAuthorizationCredentials | None = Depends(mt5_bearer),
    db: AsyncSession = Depends(get_db),
) -> MT5Terminal:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or revoked MT5 terminal credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    token_hash = hash_mt5_terminal_token(credentials.credentials)

    result = await db.execute(
        select(MT5Terminal)
        .join(
            TradingAccount,
            MT5Terminal.trading_account_id == TradingAccount.id,
        )
        .join(User, MT5Terminal.user_id == User.id)
        .where(
            MT5Terminal.token_hash == token_hash,
            MT5Terminal.is_active.is_(True),
            MT5Terminal.is_revoked.is_(False),
            TradingAccount.is_active.is_(True),
            User.is_active.is_(True),
            TradingAccount.user_id == MT5Terminal.user_id,
        )
    )

    terminal = result.scalar_one_or_none()

    if terminal is None:
        raise unauthorized

    terminal.last_seen_at = datetime.now(timezone.utc)
    await db.commit()

    return terminal
