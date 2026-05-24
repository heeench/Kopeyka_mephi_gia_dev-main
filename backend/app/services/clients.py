"""Clients service."""
from __future__ import annotations

from uuid import uuid4

from app.repositories.clients import ClientRepository
from app.repositories.generations import GenerationRepository
from app.services.serializers import serialize_client, serialize_generation


class ClientsService:
    def __init__(self, db) -> None:
        self.db = db

    def list_clients(self, account_id: str, search_query: str | None, limit: int, offset: int) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                repo = ClientRepository(cur)
                items = [serialize_client(item) for item in repo.list(account_id, search_query, limit, offset)]
                total = repo.count(account_id, search_query)
                return {"items": items, "total": total, "limit": limit, "offset": offset}

    def get_client(self, account_id: str, client_id: str) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                client = ClientRepository(cur).get(client_id, account_id)
                if not client:
                    raise ValueError(("CLIENT_NOT_FOUND", "Client not found", 404))
                return {"client": serialize_client(client)}

    def create_client(self, account_id: str, body) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                client = ClientRepository(cur).create(
                    {
                        "id": uuid4().hex,
                        "account_id": account_id,
                        "first_name": body.first_name.strip(),
                        "last_name": body.last_name.strip() if body.last_name else None,
                        "phone": body.phone,
                        "telegram": body.telegram,
                    }
                )
                return {"client": serialize_client(client)}

    def update_client(self, account_id: str, client_id: str, body) -> dict:
        updates = body.model_dump(exclude_unset=True)
        if "first_name" in updates and updates["first_name"] is not None:
            updates["first_name"] = updates["first_name"].strip()
        if "last_name" in updates and updates["last_name"] is not None:
            updates["last_name"] = updates["last_name"].strip()
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                client = ClientRepository(cur).update(client_id, account_id, updates)
                if not client:
                    raise ValueError(("CLIENT_NOT_FOUND", "Client not found", 404))
                return {"client": serialize_client(client)}

    def delete_client(self, account_id: str, client_id: str) -> None:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                deleted = ClientRepository(cur).delete(client_id, account_id)
                if deleted == 0:
                    raise ValueError(("CLIENT_NOT_FOUND", "Client not found", 404))

    def client_history(self, account_id: str, client_id: str, limit: int, offset: int) -> dict:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                clients = ClientRepository(cur)
                generations = GenerationRepository(cur)
                if not clients.get(client_id, account_id):
                    raise ValueError(("CLIENT_NOT_FOUND", "Client not found", 404))
                rows = generations.list_history(account_id, client_id, limit, offset)
                total = generations.count_history(account_id, client_id)
                items = [serialize_generation(row) for row in rows]
                return {"items": items, "total": total, "limit": limit, "offset": offset}
