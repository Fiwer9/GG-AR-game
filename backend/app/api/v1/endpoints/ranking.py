from calendar import monthrange
from datetime import date
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import exists, func, select

from app.core.config import settings
from app.core.dependencies import CurrentUser, DbSession
from app.core.errors import AppError
from app.models import CoinTransaction, EmployeeWorkday, TaskAssignment, TaskCompletion, User, Wallet
from app.services import attendance_metrics
from app.utils.time import day_bounds

router = APIRouter(tags=["Leaderboard"])


class Entry(BaseModel):
    rank: int
    name: str
    attendance_percent: float
    coins_earned: int
    tasks_completed: int
    is_me: bool


class Leaderboard(BaseModel):
    items: list[Entry]


def three_year_start(today: date) -> date:
    year = today.year - 3
    return today.replace(year=year, day=min(today.day, monthrange(year, today.month)[1]))


@router.get("/leaderboard")
def leaderboard(user: CurrentUser, db: DbSession, response: Response,
                period: Literal["week", "month", "three_years"] = "week") -> Leaderboard:
    if not settings.leaderboard_enabled:
        raise AppError(403, "LEADERBOARD_DISABLED", "Рейтинг пока недоступен")
    if not user.office_id:
        raise AppError(409, "OFFICE_REQUIRED", "Назначьте основной офис для просмотра рейтинга")
    response.headers["Cache-Control"] = "private, no-store"
    start, end, timezone = attendance_metrics.period(db, user, period)
    if period == "three_years":
        start = three_year_start(end)
    allowed_ids = settings.leaderboard_participant_ids
    users = list(db.scalars(select(User).where(
        User.office_id == user.office_id, User.is_active, User.id.in_(allowed_ids),
        (User.role == "employee") | ((User.role == "manager") & exists(
            select(EmployeeWorkday.id).where(EmployeeWorkday.user_id == User.id)
        )),
    )))
    attendance = attendance_metrics.attendance_batch(db, users, start, end, timezone)
    eligible = [u for u in users if attendance[u.id]["eligible_days"]]
    if not eligible:
        return Leaderboard(items=[])
    ids = [u.id for u in eligible]
    lower, upper = day_bounds(start, timezone)[0], day_bounds(end, timezone)[1]
    earned = dict(db.execute(select(Wallet.user_id, func.sum(CoinTransaction.amount)).join(
        CoinTransaction, CoinTransaction.wallet_id == Wallet.id).where(
        Wallet.user_id.in_(ids), CoinTransaction.amount > 0,
        CoinTransaction.created_at >= lower, CoinTransaction.created_at < upper,
    ).group_by(Wallet.user_id)).all())
    tasks = dict(db.execute(select(TaskAssignment.user_id, func.count(TaskCompletion.id)).join(
        TaskCompletion, TaskCompletion.assignment_id == TaskAssignment.id).where(
        TaskAssignment.user_id.in_(ids), TaskCompletion.status == "completed",
        TaskCompletion.completed_at >= lower, TaskCompletion.completed_at < upper,
    ).group_by(TaskAssignment.user_id)).all())

    def name(person):
        initial = person.first_name.strip()[:1]
        return f"{initial}. {person.last_name}" if initial else person.last_name

    eligible.sort(key=lambda u: (-attendance[u.id]["attendance_percent"], name(u).casefold(), u.id))
    previous, rank, items = None, 0, []
    for index, person in enumerate(eligible, 1):
        percent = attendance[person.id]["attendance_percent"]
        if percent != previous:
            rank, previous = index, percent
        items.append(Entry(rank=rank, name=name(person), attendance_percent=percent,
                           coins_earned=earned.get(person.id, 0), tasks_completed=tasks.get(person.id, 0),
                           is_me=person.id == user.id))
    return Leaderboard(items=items)
