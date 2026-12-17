"""Synthetic practice content for the four demo points, never bank policy."""
from sqlalchemy import select

from app.models import Task


def populate(db, points, add_question_task, link, get_or_create):
    for n in range(1, 30):
        price = 100 + n * 10
        discount = (n % 4 + 1) * 10
        saving = price * discount // 100
        count = 3 + n % 6
        correct = price - saving
        questions = [
            (f"Сколько стоит товар за {price} ₽ после скидки {discount}%?",
             [str(correct), str(correct + 10), str(correct - 10)], 0),
            (f"В коробке {count} наборов по {n + 2} наклейки. Сколько наклеек всего?",
             [str(count * (n + 2) + 1), str(count * (n + 2)), str(count * (n + 2) - 1)], 1),
            (f"Из {price} баллов потрачено {n + 5}. Какой остаток?",
             [str(price - n), str(price + n + 5), str(price - n - 5)], 2),
        ]
        blitz = add_question_task(db, f"Быстрый счёт №{n}", "blitz", questions)
        link(db, points[n % len(points)], blitz)
        if n <= 28:
            minutes = 15 * (n % 4 + 1)
            start = 8 + n // 4
            end = start * 60 + minutes
            options = [f"{t // 60:02}:{t % 60:02}" for t in (end, end + 15, end - 15)]
            task = add_question_task(db, f"Планирование №{n}", "question", [
                (f"Встреча начинается в {start:02}:00 и длится {minutes} мин. Когда она закончится?",
                 options, 0)])
            link(db, points[(n + 1) % len(points)], task)

    for number, path in enumerate(((0, 2, 3), (1, 2, 0), (1, 3, 2), (2, 0, 3), (2, 3, 1), (3, 1, 0)), 1):
        title = f"Офисный маршрут №{number}"
        if db.scalar(select(Task.id).where(Task.title == title)):
            continue
        stages = [{"hint": f"{points[i].zone_name}, этаж {points[i].floor}",
                   "instruction": f"Найдите точку «{points[i].name}» и отсканируйте её код."} for i in path]
        route = get_or_create(db, Task, {"task_type": "route", "presentation": {
            "theme": "Офис", "object_id": "marker", "effect": "confetti",
            "show_avatar": True, "stages": stages}}, title=title)
        for i in path:
            link(db, points[i], route)
