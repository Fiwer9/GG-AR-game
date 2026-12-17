# Импорт всех моделей необходим, чтобы SQLAlchemy зарегистрировал таблицы
# в Base.metadata, а Alembic увидел их при autogenerate.

from app.infrastructure.database.base import Base
from app.models.department import Department
from app.models.office import Office
from app.models.user import User
from app.models.user_department_history import UserDepartmentHistory
from app.models.game_point import GamePoint
from app.models.web_session import WebSession
from app.models.activity_event import ActivityEvent
from app.models.office_visit import OfficeVisit
from app.models.employee_workday import EmployeeWorkday
from app.models.task import Task
from app.models.question import Question
from app.models.question_option import QuestionOption
from app.models.task_assignment import TaskAssignment
from app.models.task_completion import TaskCompletion
from app.models.point_task_pool import PointTaskPool
from app.models.content_repeat_rule import ContentRepeatRule
from app.models.wallet import Wallet
from app.models.coin_transaction import CoinTransaction
from app.models.participation_milestone import ParticipationMilestone
from app.models.user_milestone_reward import UserMilestoneReward
from app.models.shop_item import ShopItem
from app.models.shop_purchase import ShopPurchase
from app.models.user_inventory import UserInventory
from app.models.daily_activity import DailyActivity

__all__ = [
    "Base", "Department", "Office", "User", "UserDepartmentHistory",
    "GamePoint", "WebSession", "ActivityEvent", "OfficeVisit",
    "EmployeeWorkday", "Task", "Question", "QuestionOption",
    "TaskAssignment", "TaskCompletion", "PointTaskPool",
    "AttendanceWeek", "QrDevice", "Reminder", "PushSubscription",
    "ContentRepeatRule", "Wallet", "CoinTransaction",
    "ParticipationMilestone", "UserMilestoneReward", "ShopItem",
    "ShopPurchase", "UserInventory", "DailyActivity",
]

from app.models.mvp import AttendanceWeek, QrDevice, Reminder, PushSubscription
