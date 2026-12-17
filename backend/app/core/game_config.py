"""Значения по умолчанию для игровой экономики MVP.

Награды, лимит, периоды неповтора и параметры колеса администратор меняет
через /api/v1/admin/settings (app/services/settings_service.py); здесь — только
исходные значения и неизменяемые константы.

Все числовые правила собраны в одном месте, а не разбросаны по коду
(требование ТЗ, раздел 9). Значения — предварительные из ТЗ v2 и могут быть
изменены без правки бизнес-логики.
"""
# --- Награды за задания (раздел 6/7.3) ---
QUESTION_CORRECT_REWARD = 10          # обычный вопрос: +10 за правильный ответ
BLITZ_PER_CORRECT_REWARD = 5          # блиц: +5 за каждый правильный
BLITZ_ALL_CORRECT_BONUS = 5           # блиц: +5 за все правильные
BLITZ_QUESTIONS_COUNT = 3
ROUTE_STEP_REWARD = 10                # маршрут: +10 за каждую точку
ROUTE_COMPLETION_BONUS = 15           # маршрут: +15 за завершение
DAILY_FIRST_ACTION_BONUS = 5          # +5 за первое успешное игровое действие дня

# --- Дневной лимит игровых начислений (раздел 7.1) ---
DAILY_GAME_COIN_LIMIT = 60
# Политика MVP при превышении лимита: начисляется остаток лимита (частичное начисление).

# --- Повторы контента (раздел 6.1), если для задания нет ContentRepeatRule ---
DEFAULT_COOLDOWN_DAYS = {
    "question": 30,
    "blitz": 30,
    "route": 7,
    "other": 30,
}

# --- Юбилейные бонусы (раздел 7.2): используются сид-скриптом ---
MILESTONE_DAYS = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 120, 140, 160, 180, 200]
MILESTONE_REWARD = 5

# --- Слоты персонализации (раздел 8) = ShopItem.category ---
PERSONALIZATION_SLOTS = [
    "profile_badge",
    "profile_background",
    "avatar_frame",
    "avatar_accessory",
    "profile_title",
    "effect_2d",
]

# --- Типы источников транзакций ---
SOURCE_TASK = "task_assignment"
SOURCE_ROUTE_STEP = "route_step"
SOURCE_FIRST_ACTION = "daily_first_action"
SOURCE_MILESTONE = "participation_milestone"
SOURCE_SHOP = "shop_item"
SOURCE_WHEEL_SPIN = "fortune_wheel_spin"
SOURCE_WHEEL_PRIZE = "fortune_wheel_prize"
SOURCE_ADMIN_ADJUSTMENT = "admin_adjustment"

# Источники, которые входят в дневной лимит 60 коинов
LIMITED_GAME_SOURCES = (SOURCE_TASK, SOURCE_ROUTE_STEP, SOURCE_FIRST_ACTION)
