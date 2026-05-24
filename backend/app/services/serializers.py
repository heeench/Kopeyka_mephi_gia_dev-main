"""Serialization helpers for API responses."""
from __future__ import annotations


def serialize_account(account: dict) -> dict:
    display_name = f"{account['first_name']} {account['last_name']}".strip()
    return {
        "id": account["id"],
        "email": account["email"],
        "first_name": account["first_name"],
        "last_name": account["last_name"],
        "display_name": display_name,
        "company_name": account.get("company_name") or display_name,
        "plan_code": account.get("plan_code", "trial"),
        "role": account.get("role", "owner"),
        "phone": account.get("phone"),
        "email_verified": bool(account.get("email_verified_at")),
        "remaining_generations": account["balance_generations"],
        "is_active": bool(account.get("is_active", True)),
        "created_at": account["created_at"].isoformat() if account.get("created_at") else None,
        "updated_at": account["updated_at"].isoformat() if account.get("updated_at") else None,
    }


def serialize_session(account: dict) -> dict:
    display_name = f"{account['first_name']} {account['last_name']}".strip()
    return {
        "userId": account["id"],
        "id": account["id"],
        "email": account["email"],
        "displayName": display_name,
        "company": account.get("company_name") or display_name,
        "plan": account.get("plan_code", "trial"),
        "emailVerified": bool(account.get("email_verified_at")),
        "remainingGenerations": account["balance_generations"],
    }


def serialize_client(client: dict) -> dict:
    return {
        "id": client["id"],
        "first_name": client["first_name"],
        "last_name": client["last_name"],
        "phone": client["phone"],
        "telegram": client["telegram"],
        "created_at": client["created_at"].isoformat(),
        "updated_at": client["updated_at"].isoformat(),
    }


def serialize_generation(generation: dict) -> dict:
    photo_urls = generation.get("photo_urls") or []
    params = generation.get("params") or {}
    options = params.get("options") if isinstance(params, dict) else {}
    intent = options.get("frontend_intent") if isinstance(options, dict) else {}
    action_code = intent.get("action_code") if isinstance(intent, dict) else None
    action = _generation_action(action_code)
    created_at = generation["created_at"].isoformat()
    updated_at = generation["updated_at"].isoformat()
    completed_at = generation["completed_at"].isoformat() if generation.get("completed_at") else None
    source_url = photo_urls[0] if photo_urls else None
    reference_url = photo_urls[1] if len(photo_urls) > 1 else None
    result_url = generation.get("result_url")
    thumbnail_url = generation.get("thumbnail_url") or result_url or source_url
    images = _generation_images(source_url=source_url, result_url=result_url, reference_url=reference_url)
    prompt = generation.get("prompt") or params.get("prompt", "")
    return {
        "id": generation["id"],
        "account_id": generation["account_id"],
        "client_id": generation["client_id"],
        "action": action,
        "generation_mode": action,
        "action_code": action_code,
        "status": generation["status"],
        "prompt": prompt,
        "params": params,
        "photo_urls": photo_urls,
        "source_url": source_url,
        "reference_url": reference_url,
        "result_url": result_url,
        "thumbnail_url": thumbnail_url,
        "images": images,
        "error_code": generation.get("error_code"),
        "error_message": generation.get("error_message"),
        "retry_of": generation.get("retry_of"),
        "attempts": generation.get("attempts", 1),
        "created_at": created_at,
        "updated_at": updated_at,
        "completed_at": completed_at,
        "generated_at": completed_at or created_at,
    }


def _generation_action(action_code: str | None) -> str | None:
    if action_code in {"change_color_reference", "change_color_palette"}:
        return "paint"
    if action_code == "replace_part":
        return "replace"
    if action_code == "tint_windows":
        return "tint"
    if action_code == "blackout":
        return "blackout"
    if action_code == "interior_edit":
        return "interior"
    if action_code == "enhance":
        return "enhance"
    return None


def _generation_images(*, source_url: str | None, result_url: str | None, reference_url: str | None) -> list[dict]:
    images = []
    if source_url:
        images.append({"role": "source", "url": source_url})
    if result_url:
        images.append({"role": "result", "url": result_url})
    if reference_url:
        images.append({"role": "reference", "url": reference_url})
    return images


def serialize_billing_payment(payment: dict) -> dict:
    return {
        "id": payment["id"],
        "provider": payment["provider"],
        "provider_payment_id": payment.get("provider_payment_id"),
        "status": payment["status"],
        "amount_rub": payment["amount_rub"],
        "currency": payment.get("currency", "RUB"),
        "generations": payment["generations"],
        "plan_code": payment.get("plan_code"),
        "description": payment.get("description"),
        "confirmation_url": payment.get("confirmation_url"),
        "return_url": payment.get("return_url"),
        "paid_at": payment["paid_at"].isoformat() if payment.get("paid_at") else None,
        "applied_at": payment["applied_at"].isoformat() if payment.get("applied_at") else None,
        "created_at": payment["created_at"].isoformat() if payment.get("created_at") else None,
        "updated_at": payment["updated_at"].isoformat() if payment.get("updated_at") else None,
    }
