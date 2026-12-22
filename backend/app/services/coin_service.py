"""Единая логика экономики: все начисления и списания проходят только здесь.

- Баланс меняется атомарно вместе с записью CoinTransaction (одна транзакция БД).
- Строка кошелька блокируется SELECT ... FOR UPDATE.
- idempotency_key (уникален в БД) защищает от повторного начисления/списания.
- Дневной лимит 60 коинов применяется к игровым источникам (LIMITED_GAME_SOURCES).
"""
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.errors import INSUFFICIENT_BALANCE, AppError
from app.models import CoinTransaction, Wallet
from app.services import daily_activity_service, game_calendar, settings_service
from app.utils.time import business_day_bounds, business_today


def get_or_create_wallet(db: Session, user_id: int, *, for_update: bool = False) -> Wallet:
    stmt = select(Wallet).where(Wallet.user_id == user_id)
    if for_update:
        stmt = stmt.with_for_update()
    wallet = db.execute(stmt).scalar_one_or_none()
    if wallet is None:
        wallet = Wallet(user_id=user_id, balance=0)
        db.add(wallet)
        db.flush()
        if for_update:
            db.execute(select(Wallet).where(Wallet.id == wallet.id).with_for_update())
    return wallet


def find_by_key(db: Session, idempotency_key: str) -> CoinTransaction | None:
    return db.execute(
        select(CoinTransaction).where(CoinTransaction.idempotency_key == idempotency_key)
    ).scalar_one_or_none()


def limited_earned_today(db: Session, wallet_id: int, *, bounds=None) -> int:
    if bounds is None:
        user_id = db.scalar(select(Wallet.user_id).where(Wallet.id == wallet_id))
        bounds = game_calendar.game_day(db, user_id)[2] if user_id is not None else business_day_bounds()
    start, end = bounds
    total = db.execute(
        select(func.coalesce(func.sum(CoinTransaction.amount), 0)).where(
            CoinTransaction.wallet_id == wallet_id,
            CoinTransaction.transaction_type == "earn",
            CoinTransaction.source_type.in_(gc.LIMITED_GAME_SOURCES),
            CoinTransaction.created_at >= start,
            CoinTransaction.created_at < end,
        )
    ).scalar_one()
    return int(total)


def daily_limit(db: Session) -> int:
    return settings_service.get(db).daily_game_coin_limit


def remaining_daily_limit(db: Session, wallet_id: int) -> int:
    return max(0, daily_limit(db) - limited_earned_today(db, wallet_id))


@dataclass
class CreditResult:
    requested: int
    credited: int
    transaction: CoinTransaction | None

    @property
    def limit_reached(self) -> bool:
        return self.credited < self.requested


def credit(
    db: Session,
    user_id: int,
    amount: int,
    *,
    reason: str,
    source_type: str,
    source_id: int | None = None,
    idempotency_key: str | None = None,
    apply_daily_limit: bool = False,
) -> CreditResult:
    """Начисление. При apply_daily_limit сумма обрезается до остатка лимита."""
    if amount <= 0:
        return CreditResult(amount, 0, None)
    if idempotency_key:
        existing = find_by_key(db, idempotency_key)
        if existing is not None:
            return CreditResult(amount, int(existing.amount), existing)

    wallet = get_or_create_wallet(db, user_id, for_update=True)
    to_credit = amount
    if apply_daily_limit:
        to_credit = min(amount, remaining_daily_limit(db, wallet.id))
    if to_credit <= 0:
        return CreditResult(amount, 0, None)

    tx = CoinTransaction(
        wallet_id=wallet.id,
        amount=to_credit,
        transaction_type="earn",
        reason=reason,
        source_type=source_type,
        source_id=source_id,
        idempotency_key=idempotency_key,
    )
    wallet.balance += to_credit
    db.add(tx)
    db.flush()
    daily_activity_service.bump(db, user_id, business_today(), coins_earned=to_credit)
    return CreditResult(amount, to_credit, tx)


def debit(
    db: Session,
    user_id: int,
    amount: int,
    *,
    reason: str,
    source_type: str,
    source_id: int | None = None,
    idempotency_key: str | None = None,
) -> CoinTransaction:
    """Списание. При недостатке средств — 409 INSUFFICIENT_BALANCE, баланс не меняется."""
    if amount <= 0:
        raise ValueError("Debit amount must be positive")
    if idempotency_key:
        existing = find_by_key(db, idempotency_key)
        if existing is not None:
            return existing

    wallet = get_or_create_wallet(db, user_id, for_update=True)
    if wallet.balance < amount:
        raise AppError(
            409,
            INSUFFICIENT_BALANCE,
            "Недостаточно Альфа-коинов",
            {"required": amount, "available": int(wallet.balance)},
        )
    tx = CoinTransaction(
        wallet_id=wallet.id,
        amount=-amount,
        transaction_type="spend",
        reason=reason,
        source_type=source_type,
        source_id=source_id,
        idempotency_key=idempotency_key,
    )
    wallet.balance -= amount
    db.add(tx)
    db.flush()
    daily_activity_service.bump(db, user_id, business_today(), coins_spent=amount)
    return tx


def adjust(db: Session, user_id: int, amount: int, *, reason: str, admin_id: int, idempotency_key: str | None = None) -> CoinTransaction:
    """Ручная корректировка администратором (transaction_type='adjustment').

    Положительная сумма — начисление, отрицательная — списание; баланс не может
    стать отрицательным (409 INSUFFICIENT_BALANCE). В дневной лимит не входит.
    """
    if amount == 0:
        raise AppError(400, "INVALID_AMOUNT", "Сумма корректировки не может быть 0")
    wallet = get_or_create_wallet(db, user_id, for_update=True)
    if wallet.balance + amount < 0:
        raise AppError(409, INSUFFICIENT_BALANCE, "Недостаточно Альфа-коинов для списания",
                       {"required": -amount, "available": int(wallet.balance)})
    tx = CoinTransaction(
        wallet_id=wallet.id,
        amount=amount,
        transaction_type="adjustment",
        reason=reason,
        source_type=gc.SOURCE_ADMIN_ADJUSTMENT,
        source_id=admin_id,
        idempotency_key=idempotency_key,
    )
    wallet.balance += amount
    db.add(tx)
    db.flush()
    if amount > 0:
        daily_activity_service.bump(db, user_id, business_today(), coins_earned=amount)
    else:
        daily_activity_service.bump(db, user_id, business_today(), coins_spent=-amount)
    return tx


def list_transactions(db: Session, user_id: int, limit: int, offset: int) -> tuple[list[CoinTransaction], int]:
    wallet = get_or_create_wallet(db, user_id)
    base = select(CoinTransaction).where(CoinTransaction.wallet_id == wallet.id)
    total = db.execute(select(func.count()).select_from(base.subquery())).scalar_one()
    items = db.execute(
        base.order_by(CoinTransaction.created_at.desc(), CoinTransaction.id.desc()).limit(limit).offset(offset)
    ).scalars().all()
    return list(items), int(total)
