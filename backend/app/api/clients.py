"""Client routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field, field_validator

from app.api.deps import api_error, get_account_id, get_db
from app.services.clients import ClientsService

router = APIRouter(prefix="/clients", tags=["clients"])


def normalize_phone(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    if not value.startswith("+") or not value[1:].isdigit():
        raise ValueError("Phone must use E.164 format")
    return value


def normalize_telegram(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    normalized = value[1:] if value.startswith("@") else value
    if not normalized.replace("_", "").isalnum():
        raise ValueError("Telegram must be a username or numeric id")
    return normalized


class ClientCreateBody(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=32)
    telegram: str | None = Field(default=None, max_length=64)

    _validate_phone = field_validator("phone")(normalize_phone)
    _validate_telegram = field_validator("telegram")(normalize_telegram)


class ClientUpdateBody(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=32)
    telegram: str | None = Field(default=None, max_length=64)

    _validate_phone = field_validator("phone")(normalize_phone)
    _validate_telegram = field_validator("telegram")(normalize_telegram)


def _service(db=Depends(get_db)) -> ClientsService:
    return ClientsService(db)


def _raise_service_error(exc: ValueError) -> None:
    code, message, status = exc.args[0]
    raise api_error(status, code, message) from exc


@router.get("")
def list_clients(
    account_id: str = Depends(get_account_id),
    service: ClientsService = Depends(_service),
    q: str | None = Query(default=None),
    query: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    search_query = query if query is not None else q
    return service.list_clients(account_id, search_query, limit, offset)


@router.get("/{client_id}")
def get_client(
    client_id: str,
    account_id: str = Depends(get_account_id),
    service: ClientsService = Depends(_service),
):
    try:
        return service.get_client(account_id, client_id)
    except ValueError as exc:
        _raise_service_error(exc)


@router.post("", status_code=201)
def create_client(
    body: ClientCreateBody,
    account_id: str = Depends(get_account_id),
    service: ClientsService = Depends(_service),
):
    try:
        return service.create_client(account_id, body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.patch("/{client_id}")
def update_client(
    client_id: str,
    body: ClientUpdateBody,
    account_id: str = Depends(get_account_id),
    service: ClientsService = Depends(_service),
):
    try:
        return service.update_client(account_id, client_id, body)
    except ValueError as exc:
        _raise_service_error(exc)


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(
    client_id: str,
    account_id: str = Depends(get_account_id),
    service: ClientsService = Depends(_service),
):
    try:
        service.delete_client(account_id, client_id)
    except ValueError as exc:
        _raise_service_error(exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{client_id}/history")
def client_history(
    client_id: str,
    account_id: str = Depends(get_account_id),
    service: ClientsService = Depends(_service),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    try:
        return service.client_history(account_id, client_id, limit, offset)
    except ValueError as exc:
        _raise_service_error(exc)
