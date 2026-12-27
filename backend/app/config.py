"""Environment-based application configuration."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "KALAM KAVALAN")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(PROJECT_ROOT / 'database' / 'kalam_kavalan.db').as_posix()}",
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "")

    SECRET_KEY: str = os.getenv(
        "SECRET_KEY",
        "dev-only-kalam-kavalan-secret-key-change-in-production-2026",
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    RATE_LIMIT_PER_MIN: int = int(os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "240"))
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "15"))
    DATA_RETENTION_DAYS: int = int(os.getenv("DATA_RETENTION_DAYS", "180"))

    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost:8080",
        ).split(",")
        if o.strip()
    ]

    UPLOAD_DIR: Path = PROJECT_ROOT / "uploads"
    REPORT_DIR: Path = PROJECT_ROOT / "generated_reports"
    DATASET_DIR: Path = PROJECT_ROOT / "datasets"
    DEFAULT_CHECK_BUDGET: int = int(os.getenv("DEFAULT_CHECK_BUDGET", "120"))


settings = Settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.REPORT_DIR.mkdir(parents=True, exist_ok=True)
(PROJECT_ROOT / "database").mkdir(parents=True, exist_ok=True)
