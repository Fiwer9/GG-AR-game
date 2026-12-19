from datetime import date
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str

    # JWT
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Секрет подписи входных QR-кодов офисов. Если не задан — используется jwt_secret_key.
    qr_secret_key: str | None = None

    # Часовой пояс для дневных игровых/экономических правил
    # (лимит 60 коинов, срок задания, бонус первого действия).
    # День участия (посещение офиса) считается по часовому поясу офиса.
    business_timezone: str = "Europe/Moscow"

    # Значение по умолчанию для самостоятельной регистрации (ТЗ v4: пользователей
    # добавляет администратор). Администратор может переключить в /admin/settings.
    self_registration_enabled: bool = False

    # Разрешённые домены email при регистрации, через запятую. Пусто — любой домен.
    allowed_email_domains: str = ""

    # Простое in-memory ограничение частоты запросов (на процесс).
    rate_limit_enabled: bool = True

    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_sender: str = ""
    smtp_starttls: bool = True
    legacy_visit_api: bool = True
    global_admin_enabled: bool = False
    leaderboard_enabled: bool = False
    leaderboard_participant_ids: list[int] = []
    game_requires_visit: bool = True
    jobs_enabled: bool = True
    penalties_start: date | None = None
    cors_origins: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def allowed_domains(self) -> list[str]:
        return [d.strip().lower() for d in self.allowed_email_domains.split(",") if d.strip()]

    @property
    def qr_secret(self) -> str:
        return self.qr_secret_key or self.jwt_secret_key


settings = Settings()
