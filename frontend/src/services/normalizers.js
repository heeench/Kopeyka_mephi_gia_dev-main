import { getPlanDisplayName } from "../constants/plans";
import { API_BASE_URL } from "./apiClient";

function extractRemainingGenerations(payload) {
  const value =
    payload.remainingGenerations ??
    payload.remaining_generations ??
    payload.balanceGenerations ??
    payload.balance_generations;

  if (value === undefined || value === null || value === "") {
    return undefined;
  }

  const normalized = Number(value);
  return Number.isFinite(normalized) ? normalized : undefined;
}

function toAbsoluteAssetUrl(value) {
  if (!value || typeof value !== "string") {
    return "";
  }

  if (/^(https?:)?\/\//i.test(value) || value.startsWith("data:")) {
    return value;
  }

  return `${API_BASE_URL}${value.startsWith("/") ? value : `/${value}`}`;
}

function pickFirstString(...values) {
  for (const value of values) {
    if (typeof value === "string" && value.trim()) {
      return value.trim();
    }
  }

  return "";
}

function extractAssetCandidates(payload) {
  const params = parseParams(payload?.params);
  const nestedResults = [
    payload?.result,
    payload?.results,
    payload?.output,
    payload?.outputs,
    payload?.artifacts,
    payload?.images,
    payload?.media,
  ].flatMap((value) => (Array.isArray(value) ? value : value ? [value] : []));

  const candidates = [
    payload?.resultUrl,
    payload?.result_url,
    payload?.imageUrl,
    payload?.image_url,
    payload?.outputUrl,
    payload?.output_url,
    payload?.generatedImageUrl,
    payload?.generated_image_url,
    payload?.finalImageUrl,
    payload?.final_image_url,
    payload?.url,
    payload?.fileUrl,
    payload?.file_url,
    payload?.output,
    payload?.assetUrl,
    payload?.asset_url,
    params?.resultUrl,
    params?.result_url,
    params?.imageUrl,
    params?.image_url,
    params?.outputUrl,
    params?.output_url,
    payload?.thumbnailUrl,
    payload?.thumbnail_url,
    ...(payload?.photoUrls || []),
    ...(payload?.photo_urls || []),
  ];

  nestedResults.forEach((entry) => {
    candidates.push(
      entry?.resultUrl,
      entry?.result_url,
      entry?.imageUrl,
      entry?.image_url,
      entry?.outputUrl,
      entry?.output_url,
      entry?.url,
      entry?.fileUrl,
      entry?.file_url,
      entry?.thumbnailUrl,
      entry?.thumbnail_url
    );
  });

  return candidates.map(toAbsoluteAssetUrl).filter(Boolean);
}

function resolveHistoryAssets(item) {
  const params = parseParams(item?.params);
  const images = Array.isArray(item?.images) ? item.images : [];
  const imageByRole = images.reduce((acc, image) => {
    const role = String(image?.role || "").toLowerCase();
    const url = toAbsoluteAssetUrl(image?.url);

    if (role && url) {
      acc[role] = url;
    }

    return acc;
  }, {});
  const assetCandidates = extractAssetCandidates(item);
  const resultUrl = pickFirstString(
    imageByRole.result,
    toAbsoluteAssetUrl(item?.resultUrl),
    toAbsoluteAssetUrl(item?.result_url),
    assetCandidates[0]
  );
  const thumbnailUrl = pickFirstString(
    toAbsoluteAssetUrl(item?.thumbnailUrl),
    toAbsoluteAssetUrl(item?.thumbnail_url),
    resultUrl,
    assetCandidates[0]
  );
  const photoUrls = [
    ...(Array.isArray(item?.photoUrls) ? item.photoUrls : []),
    ...(Array.isArray(item?.photo_urls) ? item.photo_urls : []),
  ]
    .map(toAbsoluteAssetUrl)
    .filter(Boolean);

  return {
    resultUrl,
    thumbnailUrl,
    sourceUrl: pickFirstString(
      imageByRole.source,
      toAbsoluteAssetUrl(item?.sourceUrl),
      toAbsoluteAssetUrl(item?.source_url),
      toAbsoluteAssetUrl(item?.sourcePhotoUrl),
      toAbsoluteAssetUrl(item?.source_photo_url),
      toAbsoluteAssetUrl(params.sourceUrl),
      toAbsoluteAssetUrl(params.source_url),
      toAbsoluteAssetUrl(params.sourcePhotoUrl),
      toAbsoluteAssetUrl(params.source_photo_url),
      photoUrls[0]
    ),
    photoUrls: [imageByRole.source, imageByRole.reference, imageByRole.result]
      .filter(Boolean)
      .concat(photoUrls)
      .concat(assetCandidates)
      .filter((url, index, list) => url && list.indexOf(url) === index)
      .slice(0, 3),
    referenceUrl: pickFirstString(
      imageByRole.reference,
      toAbsoluteAssetUrl(item?.referenceUrl),
      toAbsoluteAssetUrl(item?.reference_url),
      toAbsoluteAssetUrl(item?.referencePhotoUrl),
      toAbsoluteAssetUrl(item?.reference_photo_url),
      toAbsoluteAssetUrl(params.referenceUrl),
      toAbsoluteAssetUrl(params.reference_url),
      toAbsoluteAssetUrl(params.referencePhotoUrl),
      toAbsoluteAssetUrl(params.reference_photo_url),
      toAbsoluteAssetUrl(params.refUrl),
      toAbsoluteAssetUrl(params.ref_url),
      toAbsoluteAssetUrl(params.refFileUrl),
      toAbsoluteAssetUrl(params.ref_file_url),
      photoUrls[1] && photoUrls[1] !== resultUrl ? photoUrls[1] : ""
    ),
    referenceLabel: pickFirstString(
      item?.referenceLabel,
      item?.reference_label,
      params.referenceLabel,
      params.reference_label
    ),
  };
}

export function toSessionShape(payload) {
  if (!payload) {
    return null;
  }

  const sessionSource = payload.session || payload;
  const accountSource = payload.account || payload;
  const email = sessionSource.email || accountSource.email || "";
  const displayName =
    sessionSource.displayName ||
    sessionSource.display_name ||
    accountSource.display_name ||
    email;
  const company =
    sessionSource.company ||
    accountSource.companyName ||
    accountSource.company_name ||
    displayName;
  const username = sessionSource.username || email.split("@")[0] || "carrestyle_user";
  const planCode =
    sessionSource.planCode ||
    sessionSource.plan_code ||
    payload.planCode ||
    payload.plan_code ||
    payload.plan?.code ||
    payload.plan ||
    accountSource.planCode ||
    accountSource.plan_code ||
    "trial";
  const remainingGenerations =
    extractRemainingGenerations(sessionSource) ??
    extractRemainingGenerations(payload) ??
    extractRemainingGenerations(accountSource);

  return {
    userId:
      sessionSource.userId ||
      sessionSource.user_id ||
      sessionSource.id ||
      payload.userId ||
      payload.user_id ||
      payload.id ||
      accountSource.id,
    email,
    username,
    displayName,
    company,
    plan: getPlanDisplayName(planCode),
    planCode,
    emailVerified:
      sessionSource.emailVerified ??
      sessionSource.email_verified ??
      payload.emailVerified ??
      payload.email_verified ??
      accountSource.emailVerified ??
      accountSource.email_verified ??
      false,
    remainingGenerations,
  };
}

export function toClientShape(client) {
  return {
    id: client.id,
    name: client.name || client.firstName || client.first_name || "",
    lastName: client.lastName || client.last_name || "",
    phone: client.phone || "",
    telegram: client.telegram || "",
    createdAt: client.createdAt || client.created_at || "",
    updatedAt: client.updatedAt || client.updated_at || "",
  };
}

function parseParams(value) {
  if (!value) {
    return {};
  }

  if (typeof value === "object") {
    return value;
  }

  try {
    return JSON.parse(value);
  } catch {
    return {};
  }
}

function resolveHistoryModeLabel(item) {
  const params = parseParams(item.params);
  const modeId =
    item.modeId ||
    item.mode_id ||
    item.generationMode ||
    item.generation_mode ||
    params.modeId ||
    params.mode_id ||
    params.generationMode ||
    params.generation_mode ||
    "";
  const actionCode = item.actionCode || item.action_code || params.actionCode || params.action_code || "";
  const action = item.action || params.action || "";
  const part = params.part || params.target || "";

  if (item.modeLabel || item.mode_label || params.modeLabel || params.mode_label) {
    return item.modeLabel || item.mode_label || params.modeLabel || params.mode_label;
  }

  if (modeId === "film" || modeId === "wrap" || modeId === "paint") return "Плёнка";
  if (modeId === "rims") return "Покраска дисков";
  if (modeId === "parts" || modeId === "replace") return "Замена деталей";
  if (modeId === "wheels") return "Замена колёс";
  if (modeId === "tint") return "Тонировка";
  if (modeId === "reangle") return "Ракурс / свет";
  if (modeId === "blackout") return "Антихром";
  if (modeId === "interior") {
    const interiorSettings = params.interiorSettings || params.interior_settings || {};
    const interiorElement = interiorSettings.element || params.element || "";
    const labels = {
      seats: "Сиденья",
      wheel: "Руль",
      doors: "Дверные карты",
      ceiling: "Потолок",
      dash: "Торпедо",
      console: "Центральная консоль",
      shifter: "Ручка КПП",
      trim: "Декоративные вставки",
    };
    return interiorElement && labels[interiorElement] ? `Салон: ${labels[interiorElement]}` : "Салон";
  }
  if (modeId === "enhance") return "Качество";

  if (actionCode === "change_color_reference") return "Плёнка по референсу";
  if (actionCode === "change_color_palette") return "Плёнка";
  if (actionCode === "tint_windows") return "Тонировка";
  if (actionCode === "blackout") return "Антихром";
  if (actionCode === "interior") return "Салон";
  if (actionCode === "replace_part") {
    if (["rims", "wheels", "wheels_free"].includes(part)) return "Замена колёс";
    return "Замена деталей";
  }

  if (["tint", "toning", "window_tint"].includes(action)) return "Тонировка";
  if (action === "paint") return "Плёнка";
  if (action === "replace") {
    if (["rims", "wheels", "wheels_free"].includes(part)) return "Замена колёс";
    return "Замена деталей";
  }

  return "Генерация";
}

export function toHistoryShape(item) {
  const assets = resolveHistoryAssets(item);
  const params = parseParams(item.params);
  const id =
    item.id ||
    item.generationId ||
    item.generation_id ||
    item.jobId ||
    item.job_id ||
    item.requestId ||
    item.request_id ||
    `${item.createdAt || item.created_at || item.updatedAt || item.updated_at || Date.now()}-${assets.resultUrl || assets.thumbnailUrl || assets.sourceUrl || "history"}`;

  return {
    id,
    status: item.status || item.state || item.phase || "success",
    action: item.action || params.action || "",
    actionCode: item.actionCode || item.action_code || params.actionCode || params.action_code || "",
    modeId:
      item.modeId ||
      item.mode_id ||
      item.generationMode ||
      item.generation_mode ||
      params.modeId ||
      params.mode_id ||
      params.generationMode ||
      params.generation_mode ||
      "",
    modeLabel: resolveHistoryModeLabel(item),
    createdAt:
      item.generatedAt ||
      item.generated_at ||
      item.completedAt ||
      item.completed_at ||
      item.createdAt ||
      item.created_at ||
      "",
    sourcePhotoUrl:
      assets.sourceUrl ||
      toAbsoluteAssetUrl(item.sourcePhotoUrl || item.source_photo_url) ||
      toAbsoluteAssetUrl(params.sourcePhotoUrl || params.source_photo_url),
    referenceUrl: assets.referenceUrl,
    referenceLabel: assets.referenceLabel,
    thumbnailUrl: assets.thumbnailUrl,
    photoUrls: assets.photoUrls,
    resultUrl: assets.resultUrl,
  };
}

export function toSegmentShape(segment) {
  return {
    id: String(segment.id || ""),
    code: segment.code || "",
    partCode: segment.partCode || segment.part_code || "",
    label: segment.label || "",
    bounds: segment.bounds || null,
    area: Number(segment.area || 0),
  };
}

export function toGenerationShape(item) {
  if (!item) {
    return null;
  }

  const assets = resolveHistoryAssets(item);

  return {
    id: item.id,
    accountId: item.accountId || item.account_id || "",
    clientId: item.clientId || item.client_id || "",
    status: item.status || "pending",
    prompt: item.prompt || "",
    params: item.params || {},
    photoUrls: assets.photoUrls,
    thumbnailUrl: assets.thumbnailUrl,
    resultUrl: assets.resultUrl,
    errorCode: item.errorCode || item.error_code || "",
    errorMessage: item.errorMessage || item.error_message || "",
    retryOf: item.retryOf || item.retry_of || null,
    attempts: Number(item.attempts || 1),
    createdAt: item.createdAt || item.created_at || "",
    updatedAt: item.updatedAt || item.updated_at || "",
    completedAt: item.completedAt || item.completed_at || "",
  };
}
