import { API_BASE_URL, createApiError, getStoredToken } from "./apiClient";

function toAbsoluteResultUrl(value) {
  if (!value || typeof value !== "string") {
    return "";
  }

  if (value.startsWith("http")) {
    return value;
  }

  return `${API_BASE_URL}${value.startsWith("/") ? value : `/${value}`}`;
}

export async function runDirectGeneration(endpoint, formData, label, { clientId = "" } = {}) {
  let response;

  try {
    const token = getStoredToken();
    const headers = {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(clientId ? { "X-Client-Id": clientId } : {}),
    };
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      method: "POST",
      headers: Object.keys(headers).length ? headers : undefined,
      body: formData,
    });
  } catch {
    throw createApiError(
      `Не удается подключиться к backend по адресу ${API_BASE_URL}. Проверьте, что сервер запущен и доступен.`,
      500,
      "NETWORK_ERROR"
    );
  }

  if (!response.ok) {
    const errorPayload = await response.json().catch(() => ({}));
    throw createApiError(
      errorPayload.detail || errorPayload.error?.message || `HTTP ${response.status}`,
      response.status,
      errorPayload.error?.code || "HTTP_ERROR"
    );
  }

  const data = await response.json();

  if (!data.result_url) {
    throw createApiError("Backend did not return result_url", 500, "RESULT_URL_REQUIRED");
  }

  const resultUrl = toAbsoluteResultUrl(data.result_url);
  const blobResponse = await fetch(resultUrl);

  if (!blobResponse.ok) {
    throw createApiError(
      `Cannot load result image: HTTP ${blobResponse.status}`,
      blobResponse.status,
      "RESULT_IMAGE_LOAD_FAILED"
    );
  }

  const blob = await blobResponse.blob();
  const file = new File([blob], "working.jpg", {
    type: blob.type || "image/jpeg",
  });

  return {
    resultUrl,
    file,
    label,
    generation: data.generation || null,
  };
}
