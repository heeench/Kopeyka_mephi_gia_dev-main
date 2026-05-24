"""Plans and billing routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.deps import api_error, get_account_id, get_db, get_settings, rate_limit, require_billing_token
from app.services.billing import BillingService

router = APIRouter(tags=["billing"])


class TopUpBody(BaseModel):
    amount: int = Field(ge=1)
    reason: str = Field(default="manual_top_up", min_length=1, max_length=100)
    meta: dict = Field(default_factory=dict)


class CheckoutBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    plan_code: str | None = Field(default=None, min_length=1, max_length=64)
    amount: int | None = Field(default=None, ge=1)
    generations: int | None = Field(default=None, ge=1)
    return_url: str | None = Field(default=None, max_length=2000)
    description: str | None = Field(default=None, min_length=1, max_length=255)
    reason: str = Field(default="plan_checkout", min_length=1, max_length=100)
    meta: dict = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def normalize_aliases(cls, data):
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "plan_code" not in normalized and "planCode" in normalized:
            normalized["plan_code"] = normalized["planCode"]
        if "return_url" not in normalized and "returnUrl" in normalized:
            normalized["return_url"] = normalized["returnUrl"]
        return normalized

    @model_validator(mode="after")
    def validate_payload(self):
        if self.plan_code:
            return self
        if self.amount and self.generations:
            return self
        if self.amount:
            return self
        raise ValueError("Provide either plan_code or amount with generations")


def _service(db=Depends(get_db), settings=Depends(get_settings)) -> BillingService:
    return BillingService(db, settings=settings)


def _raise_service_error(exc: ValueError) -> None:
    code, message, status = exc.args[0]
    raise api_error(status, code, message) from exc


@router.get("/plans")
def get_plans(service: BillingService = Depends(_service)):
    return service.get_plans()


@router.post("/billing/top-up")
def billing_top_up(
    body: TopUpBody,
    _: None = Depends(require_billing_token),
    account_id: str = Depends(get_account_id),
    service: BillingService = Depends(_service),
):
    try:
        return service.top_up(account_id, body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/billing/checkout")
def billing_checkout(
    body: CheckoutBody,
    account_id: str = Depends(get_account_id),
    _: None = Depends(rate_limit("billing_checkout", "billing_checkout_limit", "billing_checkout_window_seconds")),
    service: BillingService = Depends(_service),
):
    try:
        return service.create_checkout(account_id, body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.get("/billing/payments/{payment_id}")
def billing_payment_status(
    payment_id: str,
    account_id: str = Depends(get_account_id),
    service: BillingService = Depends(_service),
):
    try:
        return service.get_payment(account_id, payment_id)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/billing/webhooks/yookassa")
async def billing_yookassa_webhook(request: Request, service: BillingService = Depends(_service)):
    payload = await request.json()
    try:
        return service.handle_yookassa_webhook(payload)
    except ValueError as exc:
        _raise_service_error(exc)
