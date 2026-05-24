"""Auth and account routes."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.api.deps import api_error, get_account_id, get_db, get_logout_payload, get_settings, rate_limit
from app.services.auth import AuthService

router = APIRouter(tags=["auth"])


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise ValueError("Invalid email address")
    return email


def normalize_phone(value: str) -> str:
    phone = value.strip()
    if not phone.startswith("+") or not phone[1:].isdigit():
        raise ValueError("Phone must use E.164 format")
    return phone


class RegisterBody(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    company_name: str = Field(min_length=1, max_length=150)
    email: str
    phone: str = Field(min_length=5, max_length=32)
    password: str = Field(min_length=8, max_length=128)

    _validate_email = field_validator("email")(normalize_email)
    _validate_phone = field_validator("phone")(normalize_phone)


class LoginBody(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=128)

    _validate_email = field_validator("email")(normalize_email)


class ResetRequestBody(BaseModel):
    email: str

    _validate_email = field_validator("email")(normalize_email)


class ResetVerifyBody(BaseModel):
    email: str
    code: str = Field(min_length=4, max_length=12)

    _validate_email = field_validator("email")(normalize_email)


class ResetConfirmBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    email: str | None = None
    code: str | None = Field(default=None, min_length=4, max_length=12)
    reset_token: str | None = Field(default=None, min_length=8, max_length=128)
    password: str = Field(min_length=8, max_length=128)
    password_confirmation: str = Field(min_length=8, max_length=128)

    @model_validator(mode="before")
    @classmethod
    def normalize_frontend_aliases(cls, data):
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "reset_token" not in normalized and "resetToken" in normalized:
            normalized["reset_token"] = normalized["resetToken"]
        if "password" not in normalized:
            if "new_password" in normalized:
                normalized["password"] = normalized["new_password"]
            elif "newPassword" in normalized:
                normalized["password"] = normalized["newPassword"]
        if "password_confirmation" not in normalized:
            for key in (
                "new_password_confirmation",
                "newPasswordConfirmation",
                "passwordConfirmation",
                "confirm_password",
                "confirmPassword",
                "confirmation_password",
                "confirmationPassword",
            ):
                if key in normalized:
                    normalized["password_confirmation"] = normalized[key]
                    break
        return normalized

    @field_validator("email")
    @classmethod
    def validate_optional_email(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return normalize_email(value)

    @field_validator("password_confirmation")
    @classmethod
    def passwords_match(cls, value: str, info):
        if info.data.get("password") != value:
            raise ValueError("Passwords do not match")
        return value

    @field_validator("reset_token")
    @classmethod
    def validate_reset_mode(cls, value: str | None, info):
        email = info.data.get("email")
        code = info.data.get("code")
        if value:
            return value
        if not email or not code:
            raise ValueError("Either reset_token or email with code is required")
        return value


class EmailVerifyRequestBody(BaseModel):
    email: str

    _validate_email = field_validator("email")(normalize_email)


class EmailVerifyConfirmBody(BaseModel):
    email: str
    code: str = Field(min_length=4, max_length=12)

    _validate_email = field_validator("email")(normalize_email)


class ChangePasswordBody(BaseModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    new_password_confirmation: str = Field(min_length=8, max_length=128)

    @field_validator("new_password_confirmation")
    @classmethod
    def passwords_match(cls, value: str, info):
        if info.data.get("new_password") != value:
            raise ValueError("Passwords do not match")
        return value


def _service(db=Depends(get_db), settings=Depends(get_settings)) -> AuthService:
    return AuthService(db, settings)


def _raise_service_error(exc: ValueError) -> None:
    code, message, status = exc.args[0]
    raise api_error(status, code, message) from exc


@router.post("/auth/register", status_code=201)
def register(
    body: RegisterBody,
    _: None = Depends(rate_limit("auth_register", "auth_register_limit", "auth_register_window_seconds")),
    service: AuthService = Depends(_service),
):
    try:
        return service.register(body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/login")
def login(
    body: LoginBody,
    _: None = Depends(rate_limit("auth_login", "auth_login_limit", "auth_login_window_seconds")),
    service: AuthService = Depends(_service),
):
    try:
        return service.login(body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/logout")
def logout(auth_payload: dict | None = Depends(get_logout_payload), service: AuthService = Depends(_service)):
    try:
        return service.logout(auth_payload)
    except ValueError as exc:
        _raise_service_error(exc)


@router.get("/auth/session")
def session(account_id: str = Depends(get_account_id), service: AuthService = Depends(_service)):
    try:
        return service.session(account_id)
    except ValueError as exc:
        _raise_service_error(exc)


@router.get("/account/summary")
def account_summary(account_id: str = Depends(get_account_id), service: AuthService = Depends(_service)):
    try:
        return service.account_summary(account_id)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/password/reset/request")
def reset_request(
    body: ResetRequestBody,
    background_tasks: BackgroundTasks,
    _: None = Depends(rate_limit("reset_request", "reset_request_limit", "reset_request_window_seconds")),
    service: AuthService = Depends(_service),
):
    try:
        return service.create_reset_code(body, background_tasks)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/password/reset/verify")
def reset_verify(
    body: ResetVerifyBody,
    _: None = Depends(rate_limit("reset_verify", "reset_verify_limit", "reset_verify_window_seconds")),
    service: AuthService = Depends(_service),
):
    try:
        return service.verify_reset_code(body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/password/reset/confirm")
def reset_confirm(body: ResetConfirmBody, service: AuthService = Depends(_service)):
    try:
        return service.confirm_reset(body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/email/verify/request")
def email_verify_request(
    body: EmailVerifyRequestBody,
    background_tasks: BackgroundTasks,
    _: None = Depends(
        rate_limit("email_verify_request", "email_verify_request_limit", "email_verify_request_window_seconds")
    ),
    service: AuthService = Depends(_service),
):
    try:
        return service.request_email_verification(body, background_tasks)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/email/verify/confirm")
def email_verify_confirm(body: EmailVerifyConfirmBody, service: AuthService = Depends(_service)):
    try:
        return service.confirm_email_verification(body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/auth/password/change")
def change_password(
    body: ChangePasswordBody,
    account_id: str = Depends(get_account_id),
    service: AuthService = Depends(_service),
):
    try:
        return service.change_password(account_id, body)
    except ValueError as exc:
        _raise_service_error(exc)
