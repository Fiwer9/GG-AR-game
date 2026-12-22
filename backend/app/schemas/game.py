from datetime import date, datetime


from pydantic import BaseModel, Field


class ScanRequest(BaseModel):
    qr_code: str = Field(min_length=1, max_length=255)


class AnswerItem(BaseModel):
    question_id: int
    option_id: int


class CompleteRequest(BaseModel):
    answers: list[AnswerItem] = Field(default_factory=list, max_length=20)


class GamePointBrief(BaseModel):
    id: int
    name: str
    office_id: int
    zone_name: str | None = None
    floor: str | None = None


class DailyPointView(GamePointBrief):
    assignment_id: int | None
    status: str
    available: bool
    location: str


class OptionView(BaseModel):
    id: int
    text: str


class QuestionView(BaseModel):
    id: int
    text: str
    question_type: str
    options: list[OptionView]
    attempts_remaining: int = 2
    selected_option_id: int | None = None
    is_correct: bool | None = None
    correct_option_id: int | None = None


class RoutePointView(BaseModel):
    id: int
    name: str | None = None
    office_id: int | None = None
    zone_name: str | None = None
    floor: str | None = None
    completed: bool


class RouteView(BaseModel):
    total_steps: int
    completed_steps: int
    next_point: GamePointBrief | None
    points: list[RoutePointView]


class ResultView(BaseModel):
    status: str
    score: int
    coins_awarded: int
    bonus_awarded: int
    completed_at: datetime | None


class TaskBrief(BaseModel):
    presentation: dict | None = None
    id: int
    title: str
    description: str | None
    type: str


class AssignmentView(BaseModel):
    id: int
    status: str
    assigned_at: datetime
    expires_at: datetime | None
    game_point: GamePointBrief | None
    task: TaskBrief
    questions: list[QuestionView] | None
    route: RouteView | None
    result: ResultView | None


class RouteStepResult(BaseModel):
    point_id: int
    step: int | None = None
    accepted: bool
    already_completed: bool
    coins_awarded: int
    bonus_awarded: int
    route_completed: bool


class ScanResponse(BaseModel):
    status: str  # assigned | existing | no_task_available
    assignment: AssignmentView | None
    route_step: RouteStepResult | None


class RouteScanResponse(BaseModel):
    route_step: RouteStepResult
    assignment: AssignmentView


class SubmitAnswerRequest(BaseModel):
    question_id: int
    option_id: int


class SubmitAnswerResponse(BaseModel):
    assignment_id: int
    question_id: int
    is_correct: bool
    correct_option_id: int | None
    selected_option_id: int | None
    attempts_remaining: int
    coins_awarded: int
    bonus_awarded: int
    daily_limit_reached: bool = False
    already_submitted: bool = False
    current_question_index: int
    total_questions: int
    completed: bool
    next_question: QuestionView | None = None
    balance: int
    assignment: AssignmentView


class CompleteResponse(BaseModel):
    assignment_id: int
    status: str
    score: int
    total_questions: int
    reward_requested: int
    coins_awarded: int
    bonus_awarded: int
    daily_limit_reached: bool
    balance: int
    assignment: AssignmentView


class GameTodayResponse(BaseModel):
    attendance_percent: float | None = None
    date: date
    resets_at: datetime
    requires_check_in: bool
    missing_slots: int
    assignments: list[AssignmentView]
    game_coins_earned_today: int
    daily_limit: int
    daily_limit_remaining: int
    first_action_bonus_received: bool
    balance: int


class GameActivityItem(BaseModel):
    assignment_id: int
    task_id: int
    task_title: str
    task_type: str
    game_point_id: int | None
    status: str
    result_status: str
    score: int
    coins_awarded: int
    assigned_at: datetime
    completed_at: datetime | None
