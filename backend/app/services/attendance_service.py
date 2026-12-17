"""Посещаемость офисов: check-in по входному QR, check-out, дни участия, юбилейные бонусы.

Решения MVP по открытым вопросам ТЗ:
- День участия — локальная дата check-in по часовому поясу офиса.
- Открытый визит в тот же день в том же офисе -> 409 OFFICE_VISIT_ALREADY_OPEN.
- Открытый визит в тот же день в другом офисе -> закрывается автоматически, открывается новый.
- Открытый визит за прошлый день -> помечается missing_exit без расчёта времени.
- Check-out: POST /office-visits/check-out — сканирование QR выхода офиса
  (основной вариант ТЗ v4) либо, если qr_code не передан, действие пользователя.
  Администратор может закрыть/исправить визит с указанием причины (статус corrected).
"""
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.errors import INVALID_QR_CODE, OFFICE_VISIT_ALREADY_OPEN, AppError
from app.models import (
    Office, User,
    OfficeVisit,
    ParticipationMilestone,
    UserMilestoneReward,
)
from app.services import coin_service, daily_activity_service, qr_service
from app.services.locks import lock_user
from app.utils.time import local_date, utcnow


@dataclass
class MilestoneAward:
    milestone_id: int
    name: str
    required_days: int
    reward_coins: int


@dataclass
class CheckInResult:
    visit: OfficeVisit
    office: Office
    is_new_participation_day: bool
    participation_days: int
    closed_visit_ids: list[int] = field(default_factory=list)
    milestone_rewards: list[MilestoneAward] = field(default_factory=list)


def _local_visit_date_expr():
    home = (select(Office.timezone).join(User, User.office_id == Office.id)
            .where(User.id == OfficeVisit.user_id).correlate(OfficeVisit).scalar_subquery())
    return cast(func.timezone(func.coalesce(home, Office.timezone), OfficeVisit.check_in_at), Date)


def participation_days(db: Session, user_id: int) -> int:
    stmt = (
        select(func.count(func.distinct(_local_visit_date_expr())))
        .select_from(OfficeVisit)
        .join(Office, Office.id == OfficeVisit.office_id)
        .where(OfficeVisit.user_id == user_id)
    )
    return int(db.execute(stmt).scalar_one())


def _has_participation_on(db: Session, user_id: int, day: date, exclude_visit_id: int) -> bool:
    stmt = (
        select(OfficeVisit.id)
        .join(Office, Office.id == OfficeVisit.office_id)
        .where(
            OfficeVisit.user_id == user_id,
            OfficeVisit.id != exclude_visit_id,
            _local_visit_date_expr() == day,
        )
        .limit(1)
    )
    return db.execute(stmt).first() is not None


def _close_visit(visit: OfficeVisit, at: datetime) -> None:
    visit.check_out_at = max(at, visit.check_in_at)
    visit.status = "closed"


def award_milestones(db: Session, user_id: int, days: int) -> list[MilestoneAward]:
    awarded_ids = select(UserMilestoneReward.milestone_id).where(UserMilestoneReward.user_id == user_id)
    milestones = db.execute(
        select(ParticipationMilestone)
        .where(
            ParticipationMilestone.is_active.is_(True),
            ParticipationMilestone.required_days <= days,
            ParticipationMilestone.id.not_in(awarded_ids),
        )
        .order_by(ParticipationMilestone.required_days)
    ).scalars().all()

    result: list[MilestoneAward] = []
    for m in milestones:
        tx = None
        if m.reward_coins > 0:
            # Юбилейные бонусы не входят в дневной лимит 60.
            tx = coin_service.credit(
                db,
                user_id,
                m.reward_coins,
                reason=f"Юбилейный бонус: {m.required_days} дней участия",
                source_type=gc.SOURCE_MILESTONE,
                source_id=m.id,
                idempotency_key=f"milestone:{user_id}:{m.id}",
            ).transaction
        db.add(UserMilestoneReward(user_id=user_id, milestone_id=m.id, transaction_id=tx.id if tx else None))
        result.append(MilestoneAward(m.id, m.name, m.required_days, m.reward_coins))
    db.flush()
    return result


def check_in(db: Session, user_id: int, qr_code: str) -> CheckInResult:
    office_id = qr_service.parse_office_entry_code(qr_code)
    office = db.get(Office, office_id) if office_id is not None else None
    if office is None or not office.is_active:
        raise AppError(400, INVALID_QR_CODE, "QR-код входа неизвестен или отключён")

    lock_user(db, user_id)
    now = utcnow()
    home_id = db.get(User, user_id).office_id
    today_local = local_date(now, db.get(Office, home_id).timezone if home_id else office.timezone)

    closed: list[int] = []
    open_visit = db.execute(
        select(OfficeVisit).where(
            OfficeVisit.user_id == user_id,
            OfficeVisit.status == "open",
            OfficeVisit.check_out_at.is_(None),
        )
    ).scalar_one_or_none()
    if open_visit is not None:
        open_office = db.get(Office, open_visit.office_id)
        open_day = local_date(open_visit.check_in_at, open_office.timezone)
        if open_day < local_date(now, open_office.timezone):
            open_visit.status = "missing_exit"
            closed.append(open_visit.id)
        elif open_visit.office_id == office.id:
            raise AppError(
                409,
                OFFICE_VISIT_ALREADY_OPEN,
                "У вас уже есть открытый визит в этот офис",
                {"visit_id": open_visit.id, "office_id": office.id, "check_in_at": open_visit.check_in_at},
            )
        else:
            # Переход в другой офис в тот же день.
            _close_visit(open_visit, now)
            closed.append(open_visit.id)
        db.flush()

    visit = OfficeVisit(
        user_id=user_id,
        office_id=office.id,
        check_in_at=now,
        detection_method="qr",
        status="open",
    )
    db.add(visit)
    db.flush()

    is_new_day = not _has_participation_on(db, user_id, today_local, visit.id)
    daily_activity_service.bump(db, user_id, today_local, office_visits_count=1)

    days = participation_days(db, user_id)
    rewards = award_milestones(db, user_id, days) if is_new_day else []

    db.commit()
    db.refresh(visit)
    return CheckInResult(visit, office, is_new_day, days, closed, rewards)


def check_out(db: Session, user_id: int, qr_code: str | None = None) -> OfficeVisit:
    lock_user(db, user_id)
    visit = db.execute(
        select(OfficeVisit).where(
            OfficeVisit.user_id == user_id,
            OfficeVisit.status == "open",
            OfficeVisit.check_out_at.is_(None),
        )
    ).scalar_one_or_none()
    if visit is None:
        raise AppError(409, "NO_OPEN_VISIT", "Нет открытого визита")
    if qr_code is not None:
        exit_office = qr_service.parse_office_exit_code(qr_code)
        if exit_office is None:
            raise AppError(400, INVALID_QR_CODE, "QR-код выхода неизвестен")
        if exit_office != visit.office_id:
            raise AppError(400, INVALID_QR_CODE, "QR-код выхода относится к другому офису",
                           {"visit_office_id": visit.office_id})
    now = utcnow()
    office = db.get(Office, visit.office_id)
    if local_date(visit.check_in_at, office.timezone) < local_date(now, office.timezone):
        visit.status = "missing_exit"
    else:
        _close_visit(visit, now)
    db.commit()
    db.refresh(visit)
    return visit


def list_visits(db: Session, user_id: int, limit: int, offset: int) -> tuple[list[tuple[OfficeVisit, Office]], int]:
    total = db.execute(select(func.count(OfficeVisit.id)).where(OfficeVisit.user_id == user_id)).scalar_one()
    rows = db.execute(
        select(OfficeVisit, Office)
        .join(Office, Office.id == OfficeVisit.office_id)
        .where(OfficeVisit.user_id == user_id)
        .order_by(OfficeVisit.check_in_at.desc(), OfficeVisit.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [(v, o) for v, o in rows], int(total)
