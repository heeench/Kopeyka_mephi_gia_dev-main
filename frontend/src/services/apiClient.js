export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const ACCESS_TOKEN_KEY = "carrestyle_access_token_v1";

export function createApiError(message, status, code) {
  const error = new Error(message);
  error.status = status;
  error.code = code;
  return error;
}

export function getStoredToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY) || "";
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(ACCESS_TOKEN_KEY, token);
    return;
  }

  localStorage.removeItem(ACCESS_TOKEN_KEY);
}

function buildHeaders(extraHeaders = {}, requiresAuth = true) {
  const headers = { ...extraHeaders };
  const token = getStoredToken();

  if (requiresAuth && token) {
    headers.Authorization = `Bearer ${token}`;
  }

  return headers;
}

export async function apiRequest(path, options = {}) {
  const {
    body,
    headers,
    method = "GET",
    requiresAuth = true,
  } = options;

  let response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: buildHeaders(
        body ? { "Content-Type": "application/json", ...headers } : headers,
        requiresAuth
      ),
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw createApiError(
      `Не удается подключиться к backend по адресу ${API_BASE_URL}. Проверьте, что сервер запущен и доступен.`,
      500,
      "NETWORK_ERROR"
    );
  }

  if (response.status === 204) {
    return null;
  }

  let data = null;

  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const errorPayload = data?.error;
    throw createApiError(
      errorPayload?.message || "Ошибка сервера, попробуйте позже.",
      response.status,
      errorPayload?.code
    );
  }

  return data;
}