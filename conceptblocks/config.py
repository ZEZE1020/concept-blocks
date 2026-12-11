from dataclasses import dataclass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    environment: str
    database_url: str
    public_base_url: str
    allowed_hosts: tuple[str, ...]
    smtp_host: str | None
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    email_from: str | None

    @property
    def production(self) -> bool:
        return self.environment == "production"


def get_settings() -> Settings:
    environment = os.getenv("APP_ENV", "development").strip().lower()
    hosts = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
    settings = Settings(
        environment=environment,
        database_url=os.getenv("DATABASE_URL", "sqlite:///data/accounts.sqlite3"),
        public_base_url=os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
        allowed_hosts=tuple(host.strip() for host in hosts if host.strip()),
        smtp_host=os.getenv("SMTP_HOST") or None,
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_username=os.getenv("SMTP_USERNAME") or None,
        smtp_password=os.getenv("SMTP_PASSWORD") or None,
        email_from=os.getenv("EMAIL_FROM") or None,
    )
    if settings.production:
        if not settings.allowed_hosts or "*" in settings.allowed_hosts:
            raise RuntimeError("Set ALLOWED_HOSTS before running in production.")
        if not all(
            (settings.smtp_host, settings.smtp_username, settings.smtp_password, settings.email_from)
        ):
            raise RuntimeError(
                "Production requires SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, and EMAIL_FROM."
            )
        if not settings.public_base_url.startswith("https://"):
            raise RuntimeError("PUBLIC_BASE_URL must use HTTPS in production.")
    return settings
