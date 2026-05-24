"""Authentication and account service."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
import logging
import smtplib
from uuid import uuid4

from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    generate_reset_code,
    hash_password,
    hash_reset_code,
    verify_password,
)
from app.repositories.accounts import AccountRepository
from app.repositories.auth_tokens import AuthTokenRepository
from app.repositories.billing import BillingRepository
from app.repositories.email_verifications import EmailVerificationRepository
from app.repositories.mail_delivery import MailDeliveryRepository
from app.repositories.password_resets import PasswordResetRepository
from app.services.mailer import MailerService
from app.services.serializers import serialize_account, serialize_session

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, db, settings) -> None:
        self.db = db
        self.settings = settings

    def register(self, body) -> dict:
        now = datetime.now(UTC)
        expires_in_seconds = self.settings.email_verification_ttl_minutes * 60
        verification_code = generate_reset_code()
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                billing = BillingRepository(cur)
                verifications = EmailVerificationRepository(cur)
                if accounts.get_by_email(body.email):
                    raise ValueError(("EMAIL_ALREADY_EXISTS", "Email is already registered", 422))
                if accounts.get_by_phone(body.phone):
                    raise ValueError(("PHONE_ALREADY_EXISTS", "Phone is already registered", 422))

                account = {
                    "id": uuid4().hex,
                    "first_name": body.first_name.strip(),
                    "last_name": body.last_name.strip(),
                    "email": body.email,
                    "phone": body.phone.strip(),
                    "password_hash": hash_password(body.password),
                    "role": "owner",
                    "company_name": body.company_name.strip(),
                    "plan_code": "trial",
                    "email_verified_at": None,
                    "balance_generations": self.settings.free_generations_on_signup,
                    "is_active": True,
                    "created_at": now,
                    "updated_at": now,
                }
                accounts.create(account)
                verifications.create(
                    {
                        "id": uuid4().hex,
                        "account_id": account["id"],
                        "token_hash": hash_reset_code(verification_code),
                        "expires_at": now + timedelta(minutes=self.settings.email_verification_ttl_minutes),
                        "used_at": None,
                        "failed_attempts": 0,
                        "created_at": now,
                    }
                )
                billing.insert_balance_log(
                    {
                        "id": uuid4().hex,
                        "account_id": account["id"],
                        "type": "trial_credit",
                        "amount": self.settings.free_generations_on_signup,
                        "balance_before": 0,
                        "balance_after": self.settings.free_generations_on_signup,
                        "meta": json.dumps({}),
                        "delta": self.settings.free_generations_on_signup,
                        "reason": "signup_bonus",
                        "created_at": now,
                    }
                )
                response = {
                    "message": "Registration successful. Please verify your email.",
                    "email_verification_required": True,
                    "expires_in_seconds": expires_in_seconds,
                    "account": serialize_account(account),
                }
                if self.settings.debug:
                    response["debug_code"] = verification_code
        mailer = MailerService(self.settings)
        if mailer.is_configured():
            self._send_email_verification_code(
                account_id=account["id"],
                email=account["email"],
                code=verification_code,
                expires_in_minutes=self.settings.email_verification_ttl_minutes,
            )
        else:
            self._safe_log_mail_delivery(
                account_id=account["id"],
                email=account["email"],
                status="skipped",
                provider="smtp",
                message_type="email_verification_code",
                error_message="SMTP is not configured",
            )
        return response

    def login(self, body) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                account = accounts.get_by_email(body.email)
                stored_hash = account["password_hash"] if account else DUMMY_PASSWORD_HASH
                password_ok = verify_password(body.password, stored_hash)
                if not account or not password_ok:
                    raise ValueError(("INVALID_CREDENTIALS", "Invalid email or password", 401))
                if not account.get("email_verified_at"):
                    raise ValueError(("EMAIL_NOT_VERIFIED", "Email is not verified", 403))
                access_token = self._issue_token(account["id"], account["email"])
                return {
                    "account": serialize_account(account),
                    "session": serialize_session(account),
                    "access_token": access_token,
                    "accessToken": access_token,
                    "token_type": "bearer",
                }

    def logout(self, auth_payload: dict | None) -> dict:
        if not auth_payload:
            return {"ok": True}
        now = datetime.now(UTC)
        expires_at = datetime.fromtimestamp(int(auth_payload["exp"]), UTC)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                AuthTokenRepository(cur).revoke_access_token(
                    {
                        "jti": auth_payload["jti"],
                        "account_id": auth_payload["sub"],
                        "expires_at": expires_at,
                        "created_at": now,
                    }
                )
                return {"ok": True}

    def session(self, account_id: str) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                account = AccountRepository(cur).get_by_id(account_id)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                return {"account": serialize_account(account), "session": serialize_session(account)}

    def account_summary(self, account_id: str) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                billing = BillingRepository(cur)
                account = accounts.get_by_id(account_id)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                plan = billing.get_plan(account["plan_code"])
                return {
                    "account": {
                        "id": account["id"],
                        "company_name": account.get("company_name"),
                        "email": account["email"],
                    },
                    "plan": plan,
                    "remaining_generations": account["balance_generations"],
                }

    def create_reset_code(self, body, background_tasks=None) -> dict:
        expires_in_seconds = self.settings.reset_code_ttl_minutes * 60
        now = datetime.now(UTC)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                resets = PasswordResetRepository(cur)
                account = accounts.get_by_email(body.email)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                code = generate_reset_code()
                resets.invalidate_active(account["id"])
                resets.create(
                    {
                        "id": uuid4().hex,
                        "account_id": account["id"],
                        "token_hash": hash_reset_code(code),
                        "expires_at": now + timedelta(minutes=self.settings.reset_code_ttl_minutes),
                        "used_at": None,
                        "created_at": now,
                    }
                )
                response = {"message": "Reset code sent", "expires_in_seconds": expires_in_seconds}
                mailer = MailerService(self.settings)
                if mailer.is_configured():
                    if background_tasks is not None:
                        background_tasks.add_task(
                            self._send_reset_code_email,
                            account["id"],
                            account["email"],
                            code,
                            self.settings.reset_code_ttl_minutes,
                        )
                    else:
                        self._send_reset_code_email(
                            account["id"],
                            account["email"],
                            code,
                            self.settings.reset_code_ttl_minutes,
                        )
                else:
                    self._safe_log_mail_delivery(
                        account_id=account["id"],
                        email=account["email"],
                        status="skipped",
                        provider="smtp",
                        message_type="password_reset_code",
                        error_message="SMTP is not configured",
                    )
                if self.settings.debug:
                    response["debug_code"] = code
                return response

    def request_email_verification(self, body, background_tasks=None) -> dict:
        expires_in_seconds = self.settings.email_verification_ttl_minutes * 60
        now = datetime.now(UTC)
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                verifications = EmailVerificationRepository(cur)
                account = accounts.get_by_email(body.email)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                if account.get("email_verified_at"):
                    return {"message": "Email already verified", "verified": True}

                code = generate_reset_code()
                verifications.invalidate_active(account["id"])
                verifications.create(
                    {
                        "id": uuid4().hex,
                        "account_id": account["id"],
                        "token_hash": hash_reset_code(code),
                        "expires_at": now + timedelta(minutes=self.settings.email_verification_ttl_minutes),
                        "used_at": None,
                        "failed_attempts": 0,
                        "created_at": now,
                    }
                )
                mailer = MailerService(self.settings)
                if mailer.is_configured():
                    if background_tasks is not None:
                        background_tasks.add_task(
                            self._send_email_verification_code,
                            account["id"],
                            account["email"],
                            code,
                            self.settings.email_verification_ttl_minutes,
                        )
                    else:
                        self._send_email_verification_code(
                            account["id"],
                            account["email"],
                            code,
                            self.settings.email_verification_ttl_minutes,
                        )
                else:
                    self._safe_log_mail_delivery(
                        account_id=account["id"],
                        email=account["email"],
                        status="skipped",
                        provider="smtp",
                        message_type="email_verification_code",
                        error_message="SMTP is not configured",
                    )
                response = {
                    "message": "Verification code sent",
                    "email_verification_required": True,
                    "expires_in_seconds": expires_in_seconds,
                }
                if self.settings.debug:
                    response["debug_code"] = code
                return response

    def confirm_email_verification(self, body) -> dict:
        invalid_code = False
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                verifications = EmailVerificationRepository(cur)
                account = accounts.get_by_email(body.email)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                if account.get("email_verified_at"):
                    access_token = self._issue_token(account["id"], account["email"])
                    return {
                        "message": "Email verified",
                        "account": serialize_account(account),
                        "session": serialize_session(account),
                        "access_token": access_token,
                        "accessToken": access_token,
                        "token_type": "bearer",
                    }

                token = verifications.get_latest_active(account["id"])
                if not token:
                    raise ValueError(("EMAIL_VERIFICATION_INVALID", "Verification code is invalid or expired", 422))
                if token["token_hash"] != hash_reset_code(body.code):
                    failed_attempts = verifications.increment_failed_attempts(token["id"])
                    if failed_attempts >= self.settings.reset_code_max_attempts:
                        verifications.mark_used(token["id"])
                    invalid_code = True
                else:
                    verifications.mark_used(token["id"])
                    accounts.verify_email(account["id"])
                    verified_account = accounts.get_by_id(account["id"])
                    access_token = self._issue_token(verified_account["id"], verified_account["email"])
                    return {
                        "message": "Email verified",
                        "account": serialize_account(verified_account),
                        "session": serialize_session(verified_account),
                        "access_token": access_token,
                        "accessToken": access_token,
                        "token_type": "bearer",
                    }
        if invalid_code:
            raise ValueError(("EMAIL_VERIFICATION_INVALID", "Verification code is invalid or expired", 422))

    def verify_reset_code(self, body) -> dict:
        expires_in_seconds = self.settings.reset_code_ttl_minutes * 60
        invalid_code = False
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                auth_tokens = AuthTokenRepository(cur)
                resets = PasswordResetRepository(cur)
                account = accounts.get_by_email(body.email)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                token = resets.get_latest_active(account["id"])
                if not token:
                    raise ValueError(("RESET_CODE_INVALID", "Reset code is invalid or expired", 422))
                if token["token_hash"] != hash_reset_code(body.code):
                    failed_attempts = resets.increment_failed_attempts(token["id"])
                    if failed_attempts >= self.settings.reset_code_max_attempts:
                        resets.mark_used(token["id"])
                    invalid_code = True
                else:
                    reset_token = uuid4().hex
                    auth_tokens.create_reset_session(
                        {
                            "id": uuid4().hex,
                            "account_id": account["id"],
                            "token_hash": hash_reset_code(reset_token),
                            "expires_at": datetime.now(UTC) + timedelta(seconds=expires_in_seconds),
                            "used_at": None,
                            "created_at": datetime.now(UTC),
                        }
                    )
                    resets.mark_used(token["id"])
                    return {
                        "message": "Code verified",
                        "reset_token": reset_token,
                        "resetToken": reset_token,
                        "expires_in_seconds": expires_in_seconds,
                        "expiresInSeconds": expires_in_seconds,
                    }
        if invalid_code:
            raise ValueError(("RESET_CODE_INVALID", "Reset code is invalid or expired", 422))

    def confirm_reset(self, body) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                auth_tokens = AuthTokenRepository(cur)
                resets = PasswordResetRepository(cur)
                if getattr(body, "reset_token", None):
                    session = auth_tokens.get_active_reset_session(hash_reset_code(body.reset_token))
                    if not session:
                        raise ValueError(("RESET_TOKEN_INVALID", "Reset token is invalid or expired", 422))
                    accounts.update_password(session["account_id"], hash_password(body.password))
                    accounts.bump_token_version(session["account_id"])
                    auth_tokens.mark_reset_session_used(session["id"])
                else:
                    account = accounts.get_by_email(body.email)
                    if not account:
                        raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                    token = resets.get_active(account["id"], hash_reset_code(body.code))
                    if not token:
                        raise ValueError(("RESET_CODE_INVALID", "Reset code is invalid or expired", 422))
                    accounts.update_password(account["id"], hash_password(body.password))
                    accounts.bump_token_version(account["id"])
                    resets.mark_used(token["id"])
                return {"message": "Password updated"}

    def change_password(self, account_id: str, body) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                accounts = AccountRepository(cur)
                account = accounts.get_by_id(account_id)
                if not account:
                    raise ValueError(("ACCOUNT_NOT_FOUND", "Account not found", 404))
                if not verify_password(body.current_password, account["password_hash"]):
                    raise ValueError(("INVALID_CREDENTIALS", "Current password is incorrect", 401))
                accounts.update_password(account_id, hash_password(body.new_password))
                accounts.bump_token_version(account_id)
                return {"ok": True}

    def _issue_token(self, account_id: str, email: str) -> str:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                account = AccountRepository(cur).get_by_id(account_id)
        return create_access_token(
            {"sub": account_id, "email": email, "tv": int(account.get("token_version", 0)) if account else 0},
            secret=self.settings.jwt_secret,
            expires_in_seconds=self.settings.jwt_expiration_seconds,
        )

    def _send_reset_code_email(self, account_id: str, email: str, code: str, expires_in_minutes: int) -> None:
        try:
            MailerService(self.settings).send_reset_code(
                to_email=email,
                code=code,
                expires_in_minutes=expires_in_minutes,
            )
            self._safe_log_mail_delivery(
                account_id=account_id,
                email=email,
                status="success",
                provider="smtp",
                message_type="password_reset_code",
                delivered_at=datetime.now(UTC),
            )
        except (OSError, smtplib.SMTPException) as exc:
            self._safe_log_mail_delivery(
                account_id=account_id,
                email=email,
                status="failed",
                provider="smtp",
                message_type="password_reset_code",
                error_message=str(exc),
            )
            logger.exception("Failed to send reset code email to %s: %s", email, exc)

    def _safe_log_mail_delivery(self, **kwargs) -> None:
        try:
            self._log_mail_delivery(**kwargs)
        except Exception as exc:  # pragma: no cover - defensive safety in background task
            logger.exception("Failed to persist mail delivery log: %s", exc)

    def _send_email_verification_code(
        self, account_id: str, email: str, code: str, expires_in_minutes: int
    ) -> None:
        try:
            MailerService(self.settings).send_email_verification_code(
                to_email=email,
                code=code,
                expires_in_minutes=expires_in_minutes,
            )
            self._safe_log_mail_delivery(
                account_id=account_id,
                email=email,
                status="success",
                provider="smtp",
                message_type="email_verification_code",
                delivered_at=datetime.now(UTC),
            )
        except (OSError, smtplib.SMTPException) as exc:
            self._safe_log_mail_delivery(
                account_id=account_id,
                email=email,
                status="failed",
                provider="smtp",
                message_type="email_verification_code",
                error_message=str(exc),
            )
            logger.exception("Failed to send verification email to %s: %s", email, exc)

    def _log_mail_delivery(
        self,
        *,
        account_id: str | None,
        email: str,
        status: str,
        provider: str,
        message_type: str,
        error_message: str | None = None,
        delivered_at=None,
    ) -> None:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                resolved_account_id = account_id
                if resolved_account_id and not AccountRepository(cur).get_by_id(resolved_account_id):
                    resolved_account_id = None
                MailDeliveryRepository(cur).create(
                    {
                        "id": uuid4().hex,
                        "account_id": resolved_account_id,
                        "email": email,
                        "message_type": message_type,
                        "status": status,
                        "provider": provider,
                        "error_message": error_message,
                        "created_at": datetime.now(UTC),
                        "delivered_at": delivered_at,
                    }
                )
