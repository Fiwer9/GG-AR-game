from fastapi import APIRouter

from app.core.dependencies import CurrentUser, DbSession, Limit, Offset

from app.schemas.common import Page
from app.schemas.wallet import CoinTransactionResponse, WalletResponse
from app.services import coin_service

router = APIRouter(prefix="/me", tags=["Wallet"])


@router.get("/wallet", response_model=WalletResponse)
def get_wallet(user: CurrentUser, db: DbSession) -> WalletResponse:
    wallet = coin_service.get_or_create_wallet(db, user.id)
    earned = coin_service.limited_earned_today(db, wallet.id)
    limit = coin_service.daily_limit(db)
    db.commit()
    return WalletResponse(
        balance=wallet.balance,
        daily_game_limit=limit,
        game_coins_earned_today=earned,
        daily_limit_remaining=max(0, limit - earned),
    )


@router.get("/coin-transactions", response_model=Page[CoinTransactionResponse])
def list_coin_transactions(user: CurrentUser, db: DbSession, limit: Limit = 20, offset: Offset = 0) -> dict:
    items, total = coin_service.list_transactions(db, user.id, limit, offset)
    db.commit()
    return {"items": items, "total": total, "limit": limit, "offset": offset}
