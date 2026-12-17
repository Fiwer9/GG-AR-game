from datetime import datetime

from pydantic import BaseModel, ConfigDict


class WalletResponse(BaseModel):
    balance: int
    currency: str = "alpha_coin"
    daily_game_limit: int
    game_coins_earned_today: int
    daily_limit_remaining: int


class CoinTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: int
    transaction_type: str
    reason: str
    source_type: str | None
    source_id: int | None
    created_at: datetime
