from fastapi import APIRouter, Depends, Header


from app.core.dependencies import CurrentUser, DbSession, Limit, Offset, rate_limited
from app.schemas.common import Page
from app.schemas.game import (
    AssignmentView,
    CompleteRequest,
    CompleteResponse,
    DailyPointView,
    GameActivityItem,
    GameTodayResponse,
    RouteScanResponse,
    ScanRequest,
    ScanResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services import game_service

router = APIRouter(tags=["Game"])


def require_visit(db, user):
    from app.core.config import settings
    from app.core.errors import AppError
    from app.services.game_calendar import has_open_visit
    from app.services.locks import lock_user
    lock_user(db, user.id)
    if settings.game_requires_visit and not has_open_visit(db, user.id):
        raise AppError(409, "OFFICE_PRESENCE_REQUIRED", "Сначала зарегистрируйте вход в офис")


@router.get("/game/today", response_model=GameTodayResponse)
def game_today(user: CurrentUser, db: DbSession) -> dict:
    from app.services import attendance_metrics
    start, end, timezone = attendance_metrics.period(db, user, "week")
    return game_service.today(db, user.id) | {
        "attendance_percent": attendance_metrics.attendance(db, user, start, end, timezone)["attendance_percent"]
    }


@router.post(
    "/game-points/scan",
    response_model=ScanResponse,
    dependencies=[Depends(rate_limited("qr_scan", 30))],
)
def scan_game_point(data: ScanRequest, user: CurrentUser, db: DbSession) -> dict:
    require_visit(db, user)
    return game_service.scan_game_point(db, user.id, data.qr_code)


@router.get("/game/assignments/{assignment_id}", response_model=AssignmentView)
def get_assignment(assignment_id: int, user: CurrentUser, db: DbSession) -> dict:
    return game_service.get_assignment(db, user.id, assignment_id)


@router.post(
    "/game/assignments/{assignment_id}/answers",
    response_model=SubmitAnswerResponse,
    dependencies=[Depends(rate_limited("complete", 30))],
)
def submit_assignment_answer(
    assignment_id: int, data: SubmitAnswerRequest, user: CurrentUser, db: DbSession,
    idempotency_key: str | None = Header(None, min_length=1, max_length=100),
) -> dict:
    """Две попытки на вопрос. Повторите Idempotency-Key при сетевом повторе."""
    require_visit(db, user)
    return game_service.submit_assignment_answer(
        db, user.id, assignment_id, data.question_id, data.option_id, idempotency_key
    )


@router.post(
    "/game/assignments/{assignment_id}/complete",
    response_model=CompleteResponse,
    dependencies=[Depends(rate_limited("complete", 20))],
)
def complete_assignment(assignment_id: int, data: CompleteRequest, user: CurrentUser, db: DbSession) -> dict:
    require_visit(db, user)
    answers = [a.model_dump() for a in data.answers]
    return game_service.complete_assignment(db, user.id, assignment_id, answers)


@router.post(
    "/game-routes/{assignment_id}/scan",
    response_model=RouteScanResponse,
    dependencies=[Depends(rate_limited("qr_scan", 30))],
)
def scan_route_step(assignment_id: int, data: ScanRequest, user: CurrentUser, db: DbSession) -> dict:
    require_visit(db, user)
    return game_service.scan_route_step(db, user.id, assignment_id, data.qr_code)


@router.get("/me/game-activity", response_model=Page[GameActivityItem])
def game_activity(user: CurrentUser, db: DbSession, limit: Limit = 20, offset: Offset = 0) -> dict:
    items, total = game_service.activity(db, user.id, limit, offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/game-points", response_model=list[DailyPointView])
def points(user: CurrentUser, db: DbSession, office_id: int | None = None) -> list[dict]:
    return game_service.point_list(db, user, office_id)
