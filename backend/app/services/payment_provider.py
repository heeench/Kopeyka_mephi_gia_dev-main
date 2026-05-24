"""External payment provider integrations."""
from __future__ import annotations

from base64 import b64encode
from dataclasses import dataclass
from decimal import Decimal
import json
import ssl
from urllib import error, request


@dataclass(slots=True)
class PaymentCreateResult:
    provider_payment_id: str
    status: str
    confirmation_url: str | None
    raw_payload: dict


class YooKassaPaymentProvider:
    def __init__(self, settings) -> None:
        self.settings = settings
        if not settings.yookassa_shop_id or not settings.yookassa_api_key:
            raise RuntimeError("YooKassa credentials are not configured")
        self.base_url = settings.yookassa_api_base_url.rstrip("/")
        token = f"{settings.yookassa_shop_id}:{settings.yookassa_api_key}".encode("utf-8")
        self.authorization = f"Basic {b64encode(token).decode('ascii')}"

    def create_payment(
        self,
        *,
        amount_rub: int,
        description: str,
        return_url: str,
        idempotence_key: str,
        metadata: dict,
    ) -> PaymentCreateResult:
        payload = {
            "amount": {
                "value": f"{Decimal(amount_rub):.2f}",
                "currency": "RUB",
            },
            "capture": True,
            "confirmation": {
                "type": "redirect",
                "return_url": return_url,
            },
            "description": description,
            "metadata": metadata,
        }
        response = self._request("POST", "/payments", payload, idempotence_key=idempotence_key)
        return PaymentCreateResult(
            provider_payment_id=response["id"],
            status=response["status"],
            confirmation_url=(response.get("confirmation") or {}).get("confirmation_url"),
            raw_payload=response,
        )

    def get_payment(self, provider_payment_id: str) -> dict:
        return self._request("GET", f"/payments/{provider_payment_id}")

    def _request(self, method: str, path: str, payload: dict | None = None, idempotence_key: str | None = None) -> dict:
        data = None
        headers = {
            "Authorization": self.authorization,
            "Content-Type": "application/json",
        }
        if idempotence_key:
            headers["Idempotence-Key"] = idempotence_key
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")

        req = request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        ssl_context = None
        if not self.settings.yookassa_verify_ssl:
            ssl_context = ssl._create_unverified_context()

        try:
            with request.urlopen(req, timeout=20, context=ssl_context) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"YooKassa API error: {exc.code} {details}".strip()) from exc
        except error.URLError as exc:
            raise RuntimeError(f"YooKassa API is unreachable: {exc.reason}") from exc


def build_payment_provider(settings):
    provider = (settings.payment_provider or "disabled").strip().lower()
    if provider in {"", "disabled", "none"}:
        return None
    if provider == "yookassa":
        return YooKassaPaymentProvider(settings)
    raise RuntimeError(f"Unsupported payment provider: {settings.payment_provider}")
