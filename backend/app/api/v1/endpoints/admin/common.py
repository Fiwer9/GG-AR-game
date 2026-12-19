from datetime import date
from typing import Annotated, Literal

import segno
from fastapi import Query, Response

from app.services import report_service

Fmt = Annotated[Literal["json", "csv"], Query(description="json или csv (выгрузка для Excel)")]
DateFrom = Annotated[date, Query(description="Начало периода (включительно)")]
DateTo = Annotated[date, Query(description="Конец периода (включительно)")]


def csv_response(rows: list[dict], columns: list[tuple[str, str]], filename: str) -> Response:
    return Response(
        content=report_service.to_csv(rows, columns),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def qr_response(data: str, fmt: str, filename: str) -> Response:
    qr = segno.make(data, error="m")
    if fmt == "png":
        import io
        buf = io.BytesIO()
        qr.save(buf, kind="png", scale=10, border=4)
        return Response(buf.getvalue(), media_type="image/png",
                        headers={"Content-Disposition": f'attachment; filename="{filename}.png"'})
    import io
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=10, border=4)
    return Response(buf.getvalue(), media_type="image/svg+xml",
                    headers={"Content-Disposition": f'attachment; filename="{filename}.svg"'})


VISIT_COLUMNS = [
    ("visit_id", "ID визита"), ("user_id", "ID сотрудника"), ("full_name", "Сотрудник"), ("email", "Email"),
    ("department", "Отдел"), ("office", "Офис"), ("check_in_at", "Вход"), ("check_out_at", "Выход"),
    ("duration_seconds", "Длительность, сек"), ("status", "Статус"), ("record_status", "Статус записи"),
    ("detection_method", "Способ регистрации"),
]
SUMMARY_COLUMNS = [
    ("user_id", "ID сотрудника"), ("full_name", "Сотрудник"), ("email", "Email"), ("department", "Отдел"),
    ("visits_count", "Посещений"), ("participation_days", "Дней участия"),
    ("office_time_seconds", "Время в офисе, сек"), ("open_visits", "Незакрытых визитов"),
    ("attendance_percent", "Посещаемость, %"), ("attended_days", "Посещённые рабочие дни"),
    ("eligible_days", "Плановые рабочие дни"),
    ("missing_exits", "Без выхода"), ("penalty_coins", "Штрафы"), ("refunded_coins", "Возвраты"),
    ("weeks_without_visit", "Недель без посещений"), ("weeks_without_visit_excused", "Недель без посещений (уваж.)"),
    ("coins_earned", "Получено коинов"), ("coins_spent", "Потрачено коинов"),
    ("tasks_completed", "Выполнено заданий"), ("fortune_wheel_spins", "Прокруток колеса"),
]
ACTIVITY_COLUMNS = [
    ("date", "Дата"), ("dau", "DAU"), ("office_visits", "Посещений"), ("tasks_assigned", "Выдано заданий"),
    ("tasks_completed", "Выполнено заданий"), ("coins_earned", "Начислено коинов"),
    ("coins_spent", "Списано коинов"), ("fortune_wheel_spins", "Прокруток колеса"),
]
SPIN_COLUMNS = [
    ("spin_id", "ID"), ("full_name", "Сотрудник"), ("email", "Email"), ("spun_at", "Время"),
    ("spin_number", "Попытка за день"), ("price_paid", "Стоимость"), ("prize_label", "Приз"),
    ("prize_type", "Тип приза"), ("prize_value", "Коинов"), ("delivery_status", "Статус выдачи"),
]
