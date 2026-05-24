import { API_BASE_URL, apiRequest, createApiError, getStoredToken } from "./apiClient";

const CONTENT_TYPE_ALIASES = {
  "image/jpg": "image/jpeg",
  "image/pjpeg": "image/jpeg",
  "image/x-png": "image/png",
};

const EXTENSION_CONTENT_TYPES = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
};

function inferContentTypeFromFilename(filename) {
  const match = String(filename || "")
    .trim()
    .toLowerCase()
    .match(/\.([a-z0-9]+)$/);

  if (!match) {
    return "";
  }

  return EXTENSION_CONTENT_TYPES[match[1]] || "";
}

function normalizeContentType(value) {
  const normalized = String(value || "application/octet-stream").trim().toLowerCase();
  return CONTENT_TYPE_ALIASES[normalized] || normalized;
}

export function resolveUploadContentType(file) {
  const explicitType = normalizeContentType(file?.type || "");

  if (explicitType && explicitType !== "application/octet-stream") {
    return explicitType;
  }

  const inferredType = inferContentTypeFromFilename(file?.name);

  if (inferredType) {
    return inferredType;
  }

  return "application/octet-stream";
}

function extractPresignUrl(response, keys) {
  for (const key of keys) {
    if (response?.[key]) {
      return response[key];
    }
  }

  return "";
}

export async function createMediaPresign(file) {
  if (!file) {
    throw createApiError("Файл для загрузки не найден.", 422, "FILE_REQUIRED");
  }

  const normalizedContentType = resolveUploadContentType(file);

  const jsonPayload = {
    filename: file.name,
    file_name: file.name,
    content_type: normalizedContentType,
    contentType: normalizedContentType,
    size_bytes: file.size,
    sizeBytes: file.size,
    workspace: "workflow",
    workspace_id: "workflow",
    workspaceId: "workflow",
    purpose: "generation_input",
  };

  let response;

  try {
    response = await apiRequest("/media/presign", {
      method: "POST",
      body: jsonPayload,
    });
  } catch (error) {
    if (error?.status !== 422) {
      throw error;
    }

    const formData = new FormData();
    Object.entries(jsonPayload).forEach(([key, value]) => {
      formData.append(key, value);
    });

    let fallbackResponse;

    try {
      fallbackResponse = await fetch(`${API_BASE_URL}/media/presign`, {
        method: "POST",
        headers: getStoredToken()
          ? {
              Authorization: `Bearer ${getStoredToken()}`,
            }
          : undefined,
        body: formData,
      });
    } catch {
      throw error;
    }

    let fallbackData = null;

    try {
      fallbackData = await fallbackResponse.json();
    } catch {
      fallbackData = null;
    }

    if (!fallbackResponse.ok) {
      const errorPayload = fallbackData?.error;
      throw createApiError(
        errorPayload?.message || error.message || "Не удалось подготовить загрузку файла.",
        fallbackResponse.status,
        errorPayload?.code || error.code
      );
    }

    response = fallbackData;
  }

  return {
    uploadUrl: extractPresignUrl(response, ["upload_url", "uploadUrl", "url"]),
    fileUrl: extractPresignUrl(response, ["file_url", "fileUrl", "public_url", "publicUrl"]),
    method: response?.method || "PUT",
    headers: response?.headers || {},
    fields: response?.fields || null,
  };
}

export async function uploadFileToStorage(file, presign) {
  if (!presign?.uploadUrl) {
    throw createApiError("Backend не вернул URL для загрузки файла.", 500, "MEDIA_PRESIGN_INVALID");
  }

  let response;
  let responseText = "";

  try {
    if (presign.fields && Object.keys(presign.fields).length) {
      const formData = new FormData();
      Object.entries(presign.fields).forEach(([key, value]) => {
        formData.append(key, value);
      });
      formData.append("file", file);

      response = await fetch(presign.uploadUrl, {
        method: presign.method || "POST",
        body: formData,
      });
    } else {
      const signedHeaders = { ...(presign.headers || {}) };
      const signedContentTypeEntry = Object.entries(signedHeaders).find(
        ([headerName]) => headerName.toLowerCase() === "content-type"
      );
      const signedContentType = signedContentTypeEntry?.[1]
        ? normalizeContentType(signedContentTypeEntry[1])
        : "";

      const uploadHeaders = {};

      if (signedContentTypeEntry?.[0] && signedContentType) {
        uploadHeaders[signedContentTypeEntry[0]] = signedContentType;
      } else {
        uploadHeaders["Content-Type"] = resolveUploadContentType(file);
      }

      const uploadBody = signedContentType
        ? file.slice(0, file.size, signedContentType)
        : file;

      response = await fetch(presign.uploadUrl, {
        method: presign.method || "PUT",
        headers: uploadHeaders,
        body: uploadBody,
      });
    }
  } catch {
    throw createApiError("Не удалось загрузить файл в storage.", 500, "MEDIA_UPLOAD_FAILED");
  }

  if (!response.ok) {
    try {
      responseText = await response.text();
    } catch {
      responseText = "";
    }

    throw createApiError(
      responseText || "Storage не принял файл. Проверьте presign и попробуйте снова.",
      response.status,
      "MEDIA_UPLOAD_FAILED"
    );
  }

  return {
    fileUrl: presign.fileUrl,
  };
}
