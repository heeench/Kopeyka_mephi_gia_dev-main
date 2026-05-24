"""Shared API dependencies."""
from __future__ import annotations

from fastapi import Header, HTTPException, Request
import secrets

from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import decode_access_token
from app.repositories.accounts import AccountRepository
from app.repositories.auth_tokens import AuthTokenRepository


def api_error(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> HTTPException:
    return HTTPException(status_code=status, detail={"error": {"code": code, "message": message}}, headers=headers)


def get_db(request: Request):
    return request.app.state.database


def get_settings(request: Request):
    return request.app.state.settings


def get_rate_limiter(request: Request) -> InMemoryRateLimiter:
    return request.app.state.rate_limiter


def get_client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(bucket: str, limit_setting: str, window_setting: str):
    def dependency(request: Request) -> None:
        settings = get_settings(request)
        if not settings.rate_limit_enabled:
            return

        limit = int(getattr(settings, limit_setting))
        window_seconds = int(getattr(settings, window_setting))
        retry_after = get_rate_limiter(request).check(bucket, get_client_ip(request), limit, window_seconds)
        if retry_after is not None:
            raise api_error(
                429,
                "RATE_LIMITED",
                "Too many requests, please try again later",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency


def require_worker_token(request: Request, x_worker_token: str | None = Header(default=None)) -> None:
    expected = request.app.state.settings.worker_token
    if not x_worker_token or not secrets.compare_digest(x_worker_token, expected):
        raise api_error(401, "WORKER_UNAUTHORIZED", "Invalid worker token")


def require_billing_token(request: Request, x_billing_token: str | None = Header(default=None)) -> None:
    expected = request.app.state.settings.billing_token
    if not x_billing_token or not secrets.compare_digest(x_billing_token, expected):
        raise api_error(401, "BILLING_UNAUTHORIZED", "Invalid billing token")


def get_account_id(request: Request, authorization: str | None = Header(default=None)) -> str:
    return get_auth_payload(request, authorization)["sub"]


def get_auth_payload(request: Request, authorization: str | None = Header(default=None)) -> dict:
    if not authorization:
        raise api_error(401, "UNAUTHORIZED", "Authentication required")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise api_error(401, "INVALID_AUTH_HEADER", "Bearer token is required")

    try:
        payload = decode_access_token(token, secret=request.app.state.settings.jwt_secret)
    except ValueError as exc:
        raise api_error(401, "INVALID_TOKEN", str(exc)) from exc
    account_id = payload.get("sub")
    jti = payload.get("jti")
    token_version = payload.get("tv")
    if not account_id or not jti or token_version is None:
        raise api_error(401, "INVALID_TOKEN", "Invalid token payload")
    with request.app.state.database.connection() as conn:
        with conn.cursor() as cur:
            accounts = AccountRepository(cur)
            auth_tokens = AuthTokenRepository(cur)
            account = accounts.get_by_id(account_id)
            if not account or not account.get("is_active", True):
                raise api_error(401, "ACCOUNT_INACTIVE", "Account is not available")
            if auth_tokens.is_access_token_revoked(jti):
                raise api_error(401, "TOKEN_REVOKED", "Token has been revoked")
            if int(account.get("token_version", 0)) != int(token_version):
                raise api_error(401, "TOKEN_STALE", "Token is no longer valid")
    return payload


def get_logout_payload(request: Request, authorization: str | None = Header(default=None)) -> dict | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    try:
        payload = decode_access_token(token, secret=request.app.state.settings.jwt_secret)
    except ValueError:
        return None
    if not payload.get("sub") or not payload.get("jti") or payload.get("exp") is None:
        return None
    return payload
