import { apiRequest, createApiError } from "./apiClient";
import { toClientShape, toHistoryShape } from "./normalizers";

function validateClientPayload(payload) {
  if (!payload.name?.trim()) {
    throw createApiError("Введите имя клиента.", 422, "CLIENT_NAME_REQUIRED");
  }

  if (!payload.lastName?.trim()) {
    throw createApiError("Введите фамилию клиента.", 422, "CLIENT_LAST_NAME_REQUIRED");
  }

}

export async function getClients() {
  const response = await apiRequest("/clients");
  return (response?.items || []).map(toClientShape);
}

export async function createClient(payload) {
  validateClientPayload(payload);

  const response = await apiRequest("/clients", {
    method: "POST",
    body: {
      first_name: payload.name?.trim(),
      last_name: payload.lastName?.trim() || "",
      phone: payload.phone?.trim() || "",
      telegram: payload.telegram?.trim().replace(/^@/, "") || "",
    },
  });

  return toClientShape(response?.client || response);
}

export async function updateClient(clientId, payload) {
  validateClientPayload(payload);

  const response = await apiRequest(`/clients/${clientId}`, {
    method: "PATCH",
    body: {
      first_name: payload.name?.trim(),
      last_name: payload.lastName?.trim() || "",
      phone: payload.phone?.trim() || "",
      telegram: payload.telegram?.trim().replace(/^@/, "") || "",
    },
  });

  return toClientShape(response?.client || response);
}

export async function deleteClient(clientId) {
  await apiRequest(`/clients/${clientId}`, { method: "DELETE" });
  return { ok: true };
}

export async function getClientHistory(clientId, limit = 20, offset = 0) {
  const response = await apiRequest(`/clients/${clientId}/history?limit=${limit}&offset=${offset}`);
  const payload =
    response?.data?.items ||
    response?.data?.history ||
    response?.data?.generations ||
    response?.data?.results ||
    response?.data ||
    response;
  const rawItems = Array.isArray(payload)
    ? payload
    : payload?.items || payload?.history || payload?.generations || payload?.results || [];

  return {
    items: rawItems.map(toHistoryShape),
    total: response?.total || response?.data?.total || payload?.total || rawItems.length || 0,
    limit: response?.limit || response?.data?.limit || payload?.limit || limit,
    offset: response?.offset || response?.data?.offset || payload?.offset || offset,
  };
}
