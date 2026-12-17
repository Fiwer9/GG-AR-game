from fastapi import APIRouter, Request, status

from app.core.dependencies import CurrentUser, DbSession
from app.core.rate_limit import check_rate_limit, client_ip
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, request: Request, db: DbSession) -> TokenResponse:
    check_rate_limit(f"register:{client_ip(request)}", limit=10, window_seconds=600)
    return auth_service.register(db, data)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, request: Request, db: DbSession) -> TokenResponse:
    check_rate_limit(f"login:{client_ip(request)}:{data.email.lower()}", limit=10, window_seconds=60)
    return auth_service.login(db, data)


@router.post("/refresh", response_model=TokenResponse)
def refresh(user: CurrentUser) -> TokenResponse:
    """Выдаёт новый access-токен по действующему (MVP без отдельного refresh-токена)."""
    return auth_service.refresh(user)
