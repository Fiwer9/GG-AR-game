from datetime import date
from dataclasses import dataclass

from app.schemas.attendance import (
    AbsenceReason,
    AttendanceCheckRequest,
    AttendanceCheckResponse,
    AttendanceStatus,
)


@dataclass(frozen=True)
class MockAttendanceRecord:
    status: AttendanceStatus
    reason: AbsenceReason | None = None


# Тестовые данные.
MOCK_RECORDS: dict[
    tuple[int, date],
    MockAttendanceRecord,
] = {
    (42, date(2026, 10, 18)): MockAttendanceRecord(
        status=AttendanceStatus.EXCUSED,
        reason=AbsenceReason.VACATION,
    ),
    (43, date(2026, 10, 18)): MockAttendanceRecord(
        status=AttendanceStatus.EXCUSED,
        reason=AbsenceReason.SICK_LEAVE,
    ),
    (44, date(2026, 10, 18)): MockAttendanceRecord(
        status=AttendanceStatus.EXCUSED,
        reason=AbsenceReason.BUSINESS_TRIP,
    ),
    (45, date(2026, 10, 18)): MockAttendanceRecord(
        status=AttendanceStatus.EXCUSED,
        reason=AbsenceReason.PERSONAL_LEAVE,
    ),
    (99, date(2026, 10, 18)): MockAttendanceRecord(
        status=AttendanceStatus.UNKNOWN,
    ),
}


def check_attendance(
    request: AttendanceCheckRequest,
) -> AttendanceCheckResponse:
    """
    Проверяет наличие уважительной причины отсутствия.

    Сейчас используется тестовый набор данных.
    Позже здесь можно подключить существующую функцию.
    """

    record = MOCK_RECORDS.get((request.user_id, request.date))

    # В тестовой заглушке отсутствие записи означает,
    # что уважительная причина не зарегистрирована.
    if record is None:
        return AttendanceCheckResponse(
            user_id=request.user_id,
            date=request.date,
            is_excused=False,
            reason=None,
            status=AttendanceStatus.AVAILABLE,
        )

    if record.status == AttendanceStatus.UNKNOWN:
        return AttendanceCheckResponse(
            user_id=request.user_id,
            date=request.date,
            is_excused=None,
            reason=None,
            status=AttendanceStatus.UNKNOWN,
        )

    return AttendanceCheckResponse(
        user_id=request.user_id,
        date=request.date,
        is_excused=True,
        reason=record.reason,
        status=record.status,
    )
