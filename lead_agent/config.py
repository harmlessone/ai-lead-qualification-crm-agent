from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    environment: str = "development"
    database_path: str = "data/lead_agent.db"
    company_name: str = "Optimus Demo Services"
    api_key: str = ""
    webhook_secret: str = ""
    identity_key: str = "development-identity-key"
    max_request_bytes: int = 65_536
    rate_limit_per_minute: int = 60
    max_follow_ups: int = 3
    follow_up_interval_days: int = 3

    def __post_init__(self) -> None:
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("ENVIRONMENT must be development, test or production")
        if self.max_request_bytes < 1_024:
            raise ValueError("MAX_REQUEST_BYTES must be at least 1024")
        if min(self.rate_limit_per_minute, self.max_follow_ups, self.follow_up_interval_days) <= 0:
            raise ValueError("rate and follow-up settings must be positive")
        if self.environment == "production":
            for name, value in (
                ("API_KEY", self.api_key),
                ("WEBHOOK_SECRET", self.webhook_secret),
                ("IDENTITY_KEY", self.identity_key),
            ):
                if len(value) < 32:
                    raise ValueError(f"{name} must contain at least 32 characters in production")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


def load_settings(values: Mapping[str, str] | None = None) -> Settings:
    source = os.environ if values is None else values

    def integer(name: str, default: int) -> int:
        try:
            return int(source.get(name, str(default)))
        except ValueError as exc:
            raise ValueError(f"{name} must be an integer") from exc

    return Settings(
        environment=source.get("ENVIRONMENT", "development"),
        database_path=source.get("DATABASE_PATH", "data/lead_agent.db"),
        company_name=source.get("COMPANY_NAME", "Optimus Demo Services"),
        api_key=source.get("API_KEY", ""),
        webhook_secret=source.get("WEBHOOK_SECRET", ""),
        identity_key=source.get("IDENTITY_KEY", "development-identity-key"),
        max_request_bytes=integer("MAX_REQUEST_BYTES", 65_536),
        rate_limit_per_minute=integer("RATE_LIMIT_PER_MINUTE", 60),
        max_follow_ups=integer("MAX_FOLLOW_UPS", 3),
        follow_up_interval_days=integer("FOLLOW_UP_INTERVAL_DAYS", 3),
    )
