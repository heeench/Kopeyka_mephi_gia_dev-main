"""Application settings."""
from functools import lru_cache
from pathlib import Path
import os
import re

from pydantic import BaseModel, Field
from dotenv import load_dotenv


class AppSettings(BaseModel):
    app_name: str = "Restyle AI"
    base_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    db_host: str = Field(default_factory=lambda: os.getenv("POSTGRES_HOST", "localhost"))
    db_port: int = Field(default_factory=lambda: int(os.getenv("POSTGRES_PORT", "5432")))
    db_name: str = Field(default_factory=lambda: os.getenv("POSTGRES_DB", "carrestyle_ai"))
    db_user: str = Field(default_factory=lambda: os.getenv("POSTGRES_USER", "postgres"))
    db_password: str = Field(default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "postgres"))
    db_schema: str = Field(default_factory=lambda: os.getenv("POSTGRES_SCHEMA", "public"))
    jwt_secret: str = Field(default_factory=lambda: os.getenv("RESTYLE_JWT_SECRET", "restyle-dev-secret"))
    jwt_expiration_seconds: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_JWT_EXP_SECONDS", "86400")))
    reset_code_ttl_minutes: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_RESET_TTL_MINUTES", "15")))
    reset_code_max_attempts: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_RESET_MAX_ATTEMPTS", "5")))
    email_verification_ttl_minutes: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_EMAIL_VERIFY_TTL_MINUTES", "15"))
    )
    debug: bool = Field(default_factory=lambda: os.getenv("RESTYLE_DEBUG", "false").lower() == "true")
    enable_docs: bool = Field(default_factory=lambda: os.getenv("RESTYLE_ENABLE_DOCS", "false").lower() == "true")
    secure_headers_enabled: bool = Field(
        default_factory=lambda: os.getenv("RESTYLE_SECURE_HEADERS_ENABLED", "true").lower() == "true"
    )
    force_https: bool = Field(default_factory=lambda: os.getenv("RESTYLE_FORCE_HTTPS", "false").lower() == "true")
    trusted_hosts_raw: str = Field(
        default_factory=lambda: os.getenv(
            "RESTYLE_TRUSTED_HOSTS",
            "localhost,127.0.0.1,testserver",
        )
    )
    rate_limit_enabled: bool = Field(default_factory=lambda: os.getenv("RESTYLE_RATE_LIMIT_ENABLED", "true").lower() == "true")
    auth_login_limit: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_AUTH_LOGIN_LIMIT", "10")))
    auth_login_window_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_AUTH_LOGIN_WINDOW_SECONDS", "60"))
    )
    auth_register_limit: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_AUTH_REGISTER_LIMIT", "10")))
    auth_register_window_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_AUTH_REGISTER_WINDOW_SECONDS", "300"))
    )
    reset_request_limit: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_RESET_REQUEST_LIMIT", "5")))
    reset_request_window_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_RESET_REQUEST_WINDOW_SECONDS", "900"))
    )
    reset_verify_limit: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_RESET_VERIFY_LIMIT", "10")))
    reset_verify_window_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_RESET_VERIFY_WINDOW_SECONDS", "300"))
    )
    email_verify_request_limit: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_EMAIL_VERIFY_REQUEST_LIMIT", "5"))
    )
    email_verify_request_window_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_EMAIL_VERIFY_REQUEST_WINDOW_SECONDS", "900"))
    )
    billing_checkout_limit: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_BILLING_CHECKOUT_LIMIT", "15")))
    billing_checkout_window_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_BILLING_CHECKOUT_WINDOW_SECONDS", "300"))
    )
    free_generations_on_signup: int = Field(default_factory=lambda: int(os.getenv("RESTYLE_FREE_GENERATIONS", "5")))
    worker_token: str = Field(default_factory=lambda: os.getenv("RESTYLE_WORKER_TOKEN", "worker-dev-token"))
    billing_token: str = Field(default_factory=lambda: os.getenv("RESTYLE_BILLING_TOKEN", "billing-dev-token"))
    segmenter_backend: str = Field(default_factory=lambda: os.getenv("RESTYLE_SEGMENTER", "yolo"))
    flux_weights_path: str = Field(
        default_factory=lambda: os.getenv("FLUX_WEIGHTS_PATH", "./models/flux2-dev")
    )
    flux_device: str = Field(default_factory=lambda: os.getenv("FLUX_DEVICE", "cuda:0"))
    flux_dtype: str = Field(default_factory=lambda: os.getenv("FLUX_DTYPE", "fp16"))
    flux_guidance: float = Field(default_factory=lambda: float(os.getenv("FLUX_GUIDANCE", "3.5")))
    flux_steps: int = Field(default_factory=lambda: int(os.getenv("FLUX_STEPS", "28")))
    flux_image_size: int = Field(default_factory=lambda: int(os.getenv("FLUX_IMAGE_SIZE", "1024")))
    yolo_weights_path: str = Field(
        default_factory=lambda: os.getenv("YOLO_WEIGHTS_PATH", "./models/yolo11n-seg-carparts.pt")
    )
    yolo_device: str = Field(default_factory=lambda: os.getenv("YOLO_DEVICE", "cuda:0"))
    yolo_conf: float = Field(default_factory=lambda: float(os.getenv("YOLO_CONF", "0.10")))
    generation_timeout_seconds: int = Field(
        default_factory=lambda: int(os.getenv("RESTYLE_GENERATION_TIMEOUT_SECONDS", "180"))
    )
    payment_provider: str = Field(default_factory=lambda: os.getenv("PAYMENT_PROVIDER", "disabled"))
    billing_return_url: str = Field(
        default_factory=lambda: os.getenv("RESTYLE_BILLING_RETURN_URL", "http://localhost:5173/app")
    )
    yookassa_shop_id: str | None = Field(default_factory=lambda: os.getenv("YOOKASSA_SHOP_ID"))
    yookassa_api_key: str | None = Field(default_factory=lambda: os.getenv("YOOKASSA_API_KEY"))
    yookassa_api_base_url: str = Field(
        default_factory=lambda: os.getenv("YOOKASSA_API_BASE_URL", "https://api.yookassa.ru/v3")
    )
    yookassa_verify_ssl: bool = Field(default_factory=lambda: os.getenv("YOOKASSA_VERIFY_SSL", "true").lower() == "true")
    smtp_enabled: bool = Field(default_factory=lambda: os.getenv("SMTP_ENABLED", "false").lower() == "true")
    smtp_host: str | None = Field(default_factory=lambda: os.getenv("SMTP_HOST"))
    smtp_port: int | None = Field(default_factory=lambda: int(os.getenv("SMTP_PORT", "0")) or None)
    smtp_username: str | None = Field(default_factory=lambda: os.getenv("SMTP_USERNAME"))
    smtp_password: str | None = Field(default_factory=lambda: os.getenv("SMTP_PASSWORD"))
    smtp_from_email: str | None = Field(default_factory=lambda: os.getenv("SMTP_FROM_EMAIL"))
    smtp_use_tls: bool = Field(default_factory=lambda: os.getenv("SMTP_USE_TLS", "true").lower() == "true")
    smtp_use_ssl: bool = Field(default_factory=lambda: os.getenv("SMTP_USE_SSL", "false").lower() == "true")
    storage_provider: str = Field(default_factory=lambda: os.getenv("STORAGE_PROVIDER", "local_debug"))
    storage_endpoint: str | None = Field(default_factory=lambda: os.getenv("S3_ENDPOINT"))
    storage_presign_endpoint: str | None = Field(default_factory=lambda: os.getenv("S3_PRESIGN_ENDPOINT"))
    storage_region: str = Field(default_factory=lambda: os.getenv("S3_REGION", "us-east-1"))
    storage_access_key: str | None = Field(default_factory=lambda: os.getenv("S3_ACCESS_KEY"))
    storage_secret_key: str | None = Field(default_factory=lambda: os.getenv("S3_SECRET_KEY"))
    storage_bucket_source: str = Field(default_factory=lambda: os.getenv("S3_BUCKET_SOURCE", "carrestyle-source"))
    storage_bucket_results: str = Field(default_factory=lambda: os.getenv("S3_BUCKET_RESULTS", "carrestyle-results"))
    storage_public_base_url: str | None = Field(default_factory=lambda: os.getenv("S3_PUBLIC_BASE_URL"))
    storage_force_path_style: bool = Field(
        default_factory=lambda: os.getenv("S3_FORCE_PATH_STYLE", "false").lower() == "true"
    )
    storage_presigned_ttl_seconds: int = Field(
        default_factory=lambda: int(os.getenv("S3_PRESIGNED_TTL_SECONDS", "900"))
    )
    storage_max_file_size_bytes: int = Field(
        default_factory=lambda: int(os.getenv("STORAGE_MAX_FILE_SIZE_BYTES", str(10 * 1024 * 1024)))
    )
    postgres_dsn_env: str | None = Field(default_factory=lambda: os.getenv("POSTGRES_DSN"))
    cors_origins_raw: str = Field(
        default_factory=lambda: os.getenv(
            "RESTYLE_CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
    )

    @property
    def app_dir(self) -> Path:
        return self.base_dir / "app"

    @property
    def static_dir(self) -> Path:
        return self.app_dir / "static"

    @property
    def upload_dir(self) -> Path:
        return self.app_dir / "uploads"

    @property
    def app_base_url(self) -> str:
        return os.getenv("RESTYLE_APP_BASE_URL", "http://127.0.0.1:8000")

    @property
    def postgres_dsn(self) -> str:
        if self.postgres_dsn_env:
            return self.postgres_dsn_env
        return (
            f"dbname={self.db_name} "
            f"user={self.db_user} "
            f"password={self.db_password} "
            f"host={self.db_host} "
            f"port={self.db_port}"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins_raw.split(",") if item.strip()]

    @property
    def trusted_hosts(self) -> list[str]:
        return [item.strip() for item in self.trusted_hosts_raw.split(",") if item.strip()]

    @property
    def migrations_dir(self) -> Path:
        return self.app_dir / "db" / "migrations"

    @property
    def validated_db_schema(self) -> str:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", self.db_schema):
            raise ValueError("POSTGRES_SCHEMA contains invalid characters")
        return self.db_schema

    def validate_production_security(self) -> None:
        if self.debug:
            return

        insecure_values = {
            "jwt_secret": {
                "change-me",
                "change-me-in-production",
                "replace-with-a-long-random-secret",
                "replace-with-strong-random-secret",
                "restyle-dev-secret",
            },
            "worker_token": {"replace-with-strong-worker-token", "worker-dev-token"},
            "billing_token": {"billing-dev-token", "replace-with-strong-billing-token"},
        }
        for field_name, forbidden in insecure_values.items():
            value = getattr(self, field_name, "")
            if value in forbidden:
                raise ValueError(f"{field_name} uses an insecure default value")
            if len(value) < 32:
                raise ValueError(f"{field_name} must be at least 32 characters in production")


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    base_dir = Path(__file__).resolve().parents[2]
    load_dotenv(base_dir / ".env")
    return AppSettings()
