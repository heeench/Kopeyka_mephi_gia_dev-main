import { useEffect, useMemo, useRef, useState } from "react";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import {
  confirmEmailVerification,
  restoreSession,
  requestEmailVerification,
  signIn,
  signOut,
  signUp,
} from "./services/authService";
import { getAccountSummary, getPlans } from "./services/accountService";
import {
  createClient,
  deleteClient,
  getClientHistory,
  getClients,
  updateClient,
} from "./services/clientService";
import { createBillingCheckout, getBillingPaymentStatus } from "./services/billingService";
import { runDirectGeneration } from "./services/directGenerationService";
import {
  createMediaPresign,
  resolveUploadContentType,
  uploadFileToStorage,
} from "./services/mediaService";
import { toHistoryShape } from "./services/normalizers";
import { planCatalog } from "./constants/plans";
import sampleResultImage from "./assets/sampleResult.jpg";
import AuthPage from "./pages/AuthPage";
import BillingPage from "./pages/BillingPage";
import DashboardPage from "./pages/DashboardPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import HistoryPage from "./pages/HistoryPage";

const ONBOARDING_KEY = "carrestyle_workspace_onboarding_v2";
const BILLING_PAYMENT_KEY = "carrestyle_pending_payment_v1";
const SEGMENTATION_CACHE_KEY = "carrestyle_segmentation_cache_v1";
const CLIENT_HISTORY_CACHE_KEY = "carrestyle_client_history_v1";
const GENERATION_STALE_TIMEOUT_MS = 2 * 60 * 1000;
const BILLING_POLL_INTERVAL_MS = 3_000;
const WORKING_MODE_KEY = "__working";
const DIRECT_PART_MAP = {
  front_bumper: "front_bumper",
  front_bumper_free: "front_bumper_free",
  rear_bumper: "diffuser",
  back_bumper: "diffuser",
  hood: "hood",
  trunk: "spoiler",
  tailgate: "spoiler",
  grille: "grille",
  spoiler: "spoiler",
  splitter: "splitter",
  diffuser: "diffuser",
  side_skirt: "side_skirts",
  side_skirts: "side_skirts",
  wheel: "rims",
  wheels: "rims",
  rims: "rims",
};
const DIRECT_PART_FALLBACK = "front_bumper_free";
const INTERIOR_ELEMENT_LABELS = {
  all: "Весь салон",
  seats: "Сиденья",
  wheel: "Руль",
  doors: "Дверные карты",
  ceiling: "Потолок",
  dash: "Торпедо",
  console: "Центральная консоль",
  shifter: "Ручка КПП",
  trim: "Декоративные вставки",
};
const INTERIOR_MATERIAL_LABELS = {
  original: "Оригинал",
  leather: "Кожа",
  alcantara: "Алькантара",
  eco_leather: "Экокожа",
  carbon: "Карбон",
  wood: "Дерево",
  metal: "Металл",
};
const INTERIOR_REF_LABELS = {
  all: "Референс салона",
  seats: "Референс сидений",
  wheel: "Референс руля",
  doors: "Референс дверных карт",
  ceiling: "Референс потолка",
  dash: "Референс торпедо",
  console: "Референс консоли",
  shifter: "Референс ручки КПП",
  trim: "Референс вставок",
};
const DEFAULT_INTERIOR_SETTINGS = {
  element: "seats",
  material: "original",
  colorHex: "#1a1a1a",
  stitchColor: "original",
  includeWheel: false,
  includeDash: false,
  includeShifter: false,
};
const INTERIOR_TOP_LEVEL_ELEMENTS = new Set([
  "wheel",
  "dash",
  "console",
  "shifter",
  "trim",
  "ceiling",
  "all",
]);
const INTERIOR_SOFT_MATERIALS = new Set(["leather", "alcantara", "eco_leather", "eco"]);
const INTERIOR_DIRECT_MATERIALS = {
  eco_leather: "eco",
};

function readAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("Не удалось прочитать файл."));
    reader.readAsDataURL(file);
  });
}

function isClientMatch(client, query) {
  const haystack = [
    client.name,
    client.lastName,
    client.phone,
    client.telegram,
    client.login,
  ]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();

  return haystack.includes(query);
}

function isGenerationStale(item) {
  if (!item?.status || !["pending", "processing"].includes(item.status)) {
    return false;
  }

  const createdAt = item.createdAt || item.created_at;
  const createdAtTs = createdAt ? new Date(createdAt).getTime() : NaN;

  if (!Number.isFinite(createdAtTs)) {
    return false;
  }

  return Date.now() - createdAtTs > GENERATION_STALE_TIMEOUT_MS;
}

function toFailedGeneration(item, message = "Генерация слишком долго находится в ожидании.") {
  return {
    ...item,
    status: "failed",
    errorMessage: item?.errorMessage || message,
    error_code: item?.error_code || "GENERATION_TIMEOUT",
    errorCode: item?.errorCode || "GENERATION_TIMEOUT",
  };
}

function withDefaultGenerationAssets(item) {
  if (!item) {
    return item;
  }

  return {
    ...item,
    thumbnailUrl: item.thumbnailUrl || item.resultUrl || sampleResultImage,
    resultUrl: item.resultUrl || item.thumbnailUrl || sampleResultImage,
  };
}

function readClientHistoryCache() {
  try {
    const parsed = JSON.parse(localStorage.getItem(CLIENT_HISTORY_CACHE_KEY) || "{}");
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function writeClientHistoryCache(historyById) {
  try {
    localStorage.setItem(CLIENT_HISTORY_CACHE_KEY, JSON.stringify(historyById || {}));
  } catch {
    // Local history is only a frontend fallback for direct generation endpoints.
  }
}

function mergeHistoryItems(...groups) {
  const seen = new Set();
  return groups
    .flat()
    .filter(Boolean)
    .filter((item) => {
      const key =
        item.resultUrl ||
        item.thumbnailUrl ||
        item.id ||
        `${item.createdAt || ""}:${item.sourcePhotoUrl || item.beforePreview || ""}`;
      if (seen.has(key)) {
        return false;
      }
      seen.add(key);
      return true;
    });
}

function toResultPreviewFromHistoryItem(item, clientId) {
  return {
    clientId,
    historyId: item.id,
    title: "Последний результат",
    summary: "Результат генерации готов.",
    preview: item.resultUrl || item.thumbnailUrl || sampleResultImage,
  };
}

function mapFinishForDirect(finish) {
  if (finish === "matte") {
    return "Matte";
  }
  if (finish === "satin") {
    return "Satin";
  }
  return "Gloss";
}

function resolveDirectPart(selectedSegments) {
  const segment = selectedSegments[0];
  const rawPart = String(segment?.partCode || segment?.part_code || segment?.code || "")
    .trim()
    .toLowerCase();

  return DIRECT_PART_MAP[rawPart] || DIRECT_PART_FALLBACK;
}

function readSegmentationCache() {
  try {
    const raw = sessionStorage.getItem(SEGMENTATION_CACHE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function writeSegmentationCache(cache) {
  try {
    sessionStorage.setItem(SEGMENTATION_CACHE_KEY, JSON.stringify(cache));
  } catch {}
}

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();
  const workflowRef = useRef(null);
  const billingPollRef = useRef(null);

  const getViewportMode = () => {
    if (window.innerWidth <= 720) {
      return "mobile";
    }
    if (window.innerWidth <= 1080) {
      return "tablet";
    }
    return "desktop";
  };

  const [session, setSession] = useState(null);
  const [isSessionReady, setIsSessionReady] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState("");
  const [emailVerificationState, setEmailVerificationState] = useState({
    isOpen: false,
    email: "",
    expiresInSeconds: 900,
  });
  const [viewportMode, setViewportMode] = useState(getViewportMode);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [uploadedFilesByMode, setUploadedFilesByMode] = useState({});
  const [managerSearch, setManagerSearch] = useState("");
  const [managers, setManagers] = useState([]);
  const [selectedClientId, setSelectedClientId] = useState(null);
  const [historyClientId, setHistoryClientId] = useState(null);
  const [managersBusy, setManagersBusy] = useState(false);
  const [dashboardNotice, setDashboardNotice] = useState("");
  const [modalState, setModalState] = useState({ type: null, manager: null });
  const [managerActionBusy, setManagerActionBusy] = useState(false);
  const [managerModalError, setManagerModalError] = useState("");
  const [isSettingsModalOpen, setIsSettingsModalOpen] = useState(false);
  const [settingsInitialTab, setSettingsInitialTab] = useState("plan");
  const [showOnboarding, setShowOnboarding] = useState(() => {
    const stored = localStorage.getItem(ONBOARDING_KEY);
    return stored === null ? true : stored === "true";
  });
  const [isOnboardingModalOpen, setIsOnboardingModalOpen] = useState(false);
  const [balanceModalOpen, setBalanceModalOpen] = useState(false);
  const [billingCheckoutBusy, setBillingCheckoutBusy] = useState({ planCode: "", isLoading: false });
  const [billingCheckoutError, setBillingCheckoutError] = useState("");
  const [toast, setToast] = useState(null);
  const [plans, setPlans] = useState(planCatalog);
  const [clientHistoryById, setClientHistoryById] = useState(readClientHistoryCache);
  const [segmentationReady, setSegmentationReady] = useState(false);
  const [segmentationSegments, setSegmentationSegments] = useState([]);
  const [segmentationAssets, setSegmentationAssets] = useState({
    originalUrl: "",
    overlayUrl: "",
    maskMapUrl: "",
  });
  const [selectedSegmentIds, setSelectedSegmentIds] = useState([]);
  const [actionMode, setActionMode] = useState("");
  const [selectedColor, setSelectedColor] = useState("");
  const [selectedFinish, setSelectedFinish] = useState("gloss");
  const [tintSettings, setTintSettings] = useState({ sideVlt: 35, windshieldVlt: null });
  const [interiorSettings, setInteriorSettings] = useState(DEFAULT_INTERIOR_SETTINGS);
  const [generationOptions, setGenerationOptions] = useState({ actionCode: "", modeId: "" });
  const [resultPreviewByMode, setResultPreviewByMode] = useState({});
  const [generationStatus, setGenerationStatus] = useState({
    isRunning: false,
    phase: "idle",
    label: "AI готов",
    progress: 0,
  });

  const filteredManagers = useMemo(() => {
    const query = managerSearch.trim().toLowerCase();
    if (!query) {
      return managers;
    }
    return managers.filter((client) => isClientMatch(client, query));
  }, [managerSearch, managers]);

  const selectedClient =
    managers.find((manager) => manager.id === selectedClientId) || filteredManagers[0] || null;
  const historyClient =
    managers.find((manager) => manager.id === historyClientId) || selectedClient || null;
  const activeHistoryClientId =
    location.pathname === "/app/history" ? historyClient?.id || null : selectedClient?.id || null;
  const modalHistoryClientId = modalState.manager?.id || activeHistoryClientId;
  const modalHistoryItems = modalHistoryClientId ? clientHistoryById[modalHistoryClientId] || [] : [];
  const selectedClientHistory = activeHistoryClientId ? clientHistoryById[activeHistoryClientId] || [] : [];
  const activeModeId = generationOptions.modeId || "";
  const workingFiles = uploadedFilesByMode[WORKING_MODE_KEY] || [];
  const activeModeFiles = activeModeId ? uploadedFilesByMode[activeModeId] || [] : [];
  const uploadedFiles = activeModeId
    ? [activeModeFiles[0] || workingFiles[0] || null, activeModeFiles[1] || null]
    : [];
  const resultPreview = activeModeId ? resultPreviewByMode[activeModeId] || null : null;
  const hasGeneratedResult = Object.values(resultPreviewByMode).some(Boolean);
  const remainingGenerations = Math.max(session?.remainingGenerations ?? 0, 0);
  const segmentationCacheEntryKey =
    selectedClient?.id && uploadedFiles[0]?.remoteUrl
      ? `${selectedClient.id}:${uploadedFiles[0].remoteUrl}`
      : "";
  const canApplyEdit =
    Boolean(selectedClient) &&
    ["wrap", "parts", "tint", "blackout", "interior", "reangle"].includes(generationOptions.modeId) &&
    Boolean(uploadedFiles[0]?.file) &&
    actionMode === "direct" &&
    remainingGenerations > 0 &&
    !generationStatus.isRunning;
  const showServerUnavailable = (message, options = {}) => {
    if (options.scope === "auth") {
      setAuthError(message);
      return;
    }

    if (options.scope === "modal") {
      setManagerModalError(message);
    }

    if (options.scope === "inline") {
      setDashboardNotice(message);
    }

    setToast({
      title: "Сервер недоступен",
      message,
      tone: "error",
    });
  };

  const handleApiError = (error, options = {}) => {
    const status = error?.status;
    const message = error?.message || "Ошибка сервера, попробуйте позже.";

    if (error?.code === "NETWORK_ERROR" || status >= 500) {
      showServerUnavailable(message, options);
      return;
    }

    if (status === 401) {
      if (options.scope === "auth") {
        setAuthError(message);
        return;
      }
      setSession(null);
      navigate("/login", { replace: true });
      return;
    }

    if (status === 402) {
      setBalanceModalOpen(true);
      return;
    }

    if (status === 404 || status === 422) {
      if (options.scope === "inline") {
        setDashboardNotice(message);
      } else if (options.scope === "modal") {
        setManagerModalError(message);
      } else if (options.scope === "auth") {
        setAuthError(message);
      } else {
        setDashboardNotice(message);
      }
      return;
    }

    setToast({
      title: "Ошибка сервера",
      message,
      tone: "error",
    });
  };

  const handleCloseOnboardingModal = (dontShowAgain = false) => {
    if (dontShowAgain) {
      setShowOnboarding(false);
    }
    setIsOnboardingModalOpen(false);
  };

  const syncClientHistory = async (clientId) => {
    if (!clientId) {
      return [];
    }

    const response = await getClientHistory(clientId, 20, 0);
    const nextItems = response.items.map((item) =>
      withDefaultGenerationAssets(isGenerationStale(item) ? toFailedGeneration(item) : item)
    );
    const cachedItems = readClientHistoryCache()[clientId] || [];
    let mergedItems = mergeHistoryItems(nextItems, cachedItems);

    setClientHistoryById((current) => {
      mergedItems = mergeHistoryItems(nextItems, cachedItems, current[clientId] || []);
      const nextHistory = {
        ...current,
        [clientId]: mergedItems,
      };
      writeClientHistoryCache(nextHistory);
      return nextHistory;
    });

    return mergedItems;
  };

  const syncSessionSummary = async () => {
    if (!session?.userId) {
      return null;
    }

    const summary = await getAccountSummary();
    setSession((current) => ({
      ...current,
      ...summary,
      remainingGenerations:
        summary?.remainingGenerations ?? current?.remainingGenerations ?? 0,
    }));
    return summary;
  };

  useEffect(() => {
    let isMounted = true;

    async function initSession() {
      try {
        const restored = await restoreSession();
        if (!isMounted) {
          return;
        }
        setSession(restored);
      } catch (error) {
        if (!isMounted) {
          return;
        }
        setSession(null);
        showServerUnavailable(
          error?.message || "Сервер временно недоступен. Проверьте подключение и попробуйте снова.",
          { scope: "auth" }
        );
      } finally {
        if (isMounted) {
          setIsSessionReady(true);
        }
      }
    }

    initSession();

    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    const handleResize = () => {
      const nextMode = getViewportMode();
      setViewportMode(nextMode);
      setSidebarOpen(false);
    };

    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  useEffect(() => {
    localStorage.setItem(ONBOARDING_KEY, String(showOnboarding));
  }, [showOnboarding]);

  useEffect(() => {
    if (location.pathname === "/app" && session && showOnboarding) {
      setIsOnboardingModalOpen(true);
      return;
    }

    if (location.pathname !== "/app") {
      setIsOnboardingModalOpen(false);
    }
  }, [location.pathname, session, showOnboarding]);

  useEffect(() => {
    if (!dashboardNotice) {
      return undefined;
    }

    setToast({
      title: "Рабочая зона",
      message: dashboardNotice,
      tone: "info",
    });
    setDashboardNotice("");
    return undefined;
  }, [dashboardNotice]);

  useEffect(() => {
    let isMounted = true;

    async function loadClients() {
      if (!session?.userId) {
        setManagers([]);
        setSelectedClientId(null);
        return;
      }

      setManagersBusy(true);
      try {
        const data = await getClients();
        if (!isMounted) {
          return;
        }
        setManagers(data);
        setSelectedClientId((current) => {
          if (!data.length) {
            return null;
          }
          return data.some((client) => client.id === current) ? current : data[0].id;
        });
      } catch (error) {
        if (isMounted) {
          handleApiError(error, { scope: "inline" });
        }
      } finally {
        if (isMounted) {
          setManagersBusy(false);
        }
      }
    }

    loadClients();

    return () => {
      isMounted = false;
    };
  }, [session?.userId]);

  useEffect(() => {
    if (billingPollRef.current) {
      clearTimeout(billingPollRef.current);
      billingPollRef.current = null;
    }

    if (location.pathname !== "/app" || !session?.userId) {
      return undefined;
    }

    const paymentIdFromQuery = new URLSearchParams(location.search).get("payment_id");
    const savedPaymentRaw = sessionStorage.getItem(BILLING_PAYMENT_KEY);

    if (!paymentIdFromQuery && !savedPaymentRaw) {
      return undefined;
    }

    let cancelled = false;
    let pendingPayment = null;

    if (savedPaymentRaw) {
      try {
        pendingPayment = JSON.parse(savedPaymentRaw);
      } catch {
        pendingPayment = null;
      }
    }

    const paymentId = paymentIdFromQuery || pendingPayment?.paymentId;
    if (!paymentId) {
      sessionStorage.removeItem(BILLING_PAYMENT_KEY);
      return undefined;
    }

    if (!pendingPayment || pendingPayment.paymentId !== paymentId) {
      pendingPayment = { paymentId };
      sessionStorage.setItem(BILLING_PAYMENT_KEY, JSON.stringify(pendingPayment));
    }

    async function checkPaymentStatus() {
      try {
        const response = await getBillingPaymentStatus(paymentId);
        if (cancelled) {
          return;
        }

        const status = response?.payment?.status || "pending";

        if (status === "succeeded") {
          sessionStorage.removeItem(BILLING_PAYMENT_KEY);
          await syncSessionSummary();
          if (cancelled) {
            return;
          }
          if (paymentIdFromQuery) {
            navigate("/app", { replace: true });
          }
          setToast({
            title: "Оплата прошла успешно",
            message: "Тариф подключен, лимиты и генерации обновлены.",
            tone: "success",
          });
          return;
        }

        if (status === "failed" || status === "canceled") {
          sessionStorage.removeItem(BILLING_PAYMENT_KEY);
          if (paymentIdFromQuery) {
            navigate("/app", { replace: true });
          }
          setToast({
            title: "Оплата не завершена",
            message: "Платёж не был подтверждён. Попробуйте ещё раз или выберите другой тариф.",
            tone: "warning",
          });
          return;
        }

        billingPollRef.current = window.setTimeout(checkPaymentStatus, BILLING_POLL_INTERVAL_MS);
      } catch (error) {
        if (!cancelled) {
          handleApiError(error, { scope: "inline" });
        }
      }
    }

    checkPaymentStatus();

    return () => {
      cancelled = true;
      if (billingPollRef.current) {
        clearTimeout(billingPollRef.current);
        billingPollRef.current = null;
      }
    };
  }, [location.pathname, location.search, navigate, session?.userId]);

  useEffect(() => {
    let isMounted = true;

    async function loadSessionSummary() {
      if (!session?.userId) {
        return;
      }

      try {
        await syncSessionSummary();
      } catch (error) {
        if (isMounted) {
          handleApiError(error, { scope: "inline" });
        }
      }
    }

    loadSessionSummary();

    return () => {
      isMounted = false;
    };
  }, [session?.userId]);

  useEffect(() => {
    let isMounted = true;

    async function loadAvailablePlans() {
      try {
        const nextPlans = await getPlans();
        if (isMounted && nextPlans.length) {
          setPlans(nextPlans);
        }
      } catch {
        // Keep static plan catalog as a fallback when the plans API is unavailable.
      }
    }

    loadAvailablePlans();

    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    writeClientHistoryCache(clientHistoryById);
  }, [clientHistoryById]);

  useEffect(() => {
    let isMounted = true;

    async function loadHistory(clientId) {
      if (!clientId || !session?.userId) {
        return;
      }

      try {
        const nextItems = await syncClientHistory(clientId);
        if (!isMounted) {
          return;
        }
        return nextItems;
      } catch (error) {
        if (isMounted) {
          handleApiError(error, { scope: "inline" });
        }
      }
    }

    loadHistory(modalHistoryClientId);

    return () => {
      isMounted = false;
    };
  }, [modalHistoryClientId, session?.userId]);

  useEffect(() => {
    setSegmentationReady(false);
    setSegmentationSegments([]);
    setSegmentationAssets({ originalUrl: "", overlayUrl: "", maskMapUrl: "" });
    setSelectedSegmentIds([]);
  }, [activeModeId]);

  const sourceRemoteUrl = uploadedFiles[0]?.remoteUrl || "";

  useEffect(() => {
    if (!segmentationCacheEntryKey) {
      return;
    }

    const cachedEntry = readSegmentationCache()[segmentationCacheEntryKey];

    if (!cachedEntry) {
      setSegmentationReady(false);
      setSegmentationSegments([]);
      setSegmentationAssets({ originalUrl: "", overlayUrl: "", maskMapUrl: "" });
      setSelectedSegmentIds([]);
      return;
    }

    setSegmentationReady(Boolean(cachedEntry.segmentationReady));
    setSegmentationSegments(Array.isArray(cachedEntry.segments) ? cachedEntry.segments : []);
    setSegmentationAssets({
      originalUrl: cachedEntry.assets?.originalUrl || uploadedFiles[0]?.remoteUrl || "",
      overlayUrl: cachedEntry.assets?.overlayUrl || "",
      maskMapUrl: cachedEntry.assets?.maskMapUrl || "",
    });
    setSelectedSegmentIds(
      Array.isArray(cachedEntry.selectedSegmentIds) ? cachedEntry.selectedSegmentIds : []
    );
    setActionMode((current) =>
      current === (cachedEntry.actionMode || "") ? current : (cachedEntry.actionMode || "")
    );
    
    setSelectedColor((current) =>
      current === (cachedEntry.selectedColor || "") ? current : (cachedEntry.selectedColor || "")
    );
    
    setSelectedFinish((current) =>
      current === (cachedEntry.selectedFinish || "gloss") ? current : (cachedEntry.selectedFinish || "gloss")
    );
  }, [segmentationCacheEntryKey, sourceRemoteUrl]);

  useEffect(() => {
    if (!segmentationCacheEntryKey || !segmentationReady || !segmentationSegments.length) {
      return;
    }

    const cache = readSegmentationCache();
    cache[segmentationCacheEntryKey] = {
      segmentationReady,
      segments: segmentationSegments,
      assets: segmentationAssets,
      selectedSegmentIds,
      actionMode,
      selectedColor,
      selectedFinish,
      updatedAt: new Date().toISOString(),
    };
    writeSegmentationCache(cache);
  }, [
    actionMode,
    segmentationAssets,
    segmentationCacheEntryKey,
    segmentationReady,
    segmentationSegments,
    selectedColor,
    selectedFinish,
    selectedSegmentIds,
  ]);

  useEffect(() => {
    setUploadedFilesByMode({});
    setSegmentationReady(false);
    setSegmentationSegments([]);
    setSegmentationAssets({ originalUrl: "", overlayUrl: "", maskMapUrl: "" });
    setSelectedSegmentIds([]);
    setActionMode("");
    setSelectedColor("");
    setTintSettings({ sideVlt: 35, windshieldVlt: null });
    setGenerationOptions({ actionCode: "", modeId: "" });
    setResultPreviewByMode({});
  }, [selectedClientId]);

  useEffect(
    () => () => {
      if (workflowRef.current) {
        clearTimeout(workflowRef.current);
      }
      if (billingPollRef.current) {
        clearTimeout(billingPollRef.current);
      }
    },
    []
  );

  const handleAuthSubmit = async (mode, formPayload) => {
    setAuthBusy(true);
    setAuthError("");
    try {
      const response = mode === "signup" ? await signUp(formPayload) : await signIn(formPayload);

      if (mode === "signup" && response?.verificationRequired) {
        setEmailVerificationState({
          isOpen: true,
          email: response.email || formPayload.email?.trim().toLowerCase() || "",
          expiresInSeconds: response.expiresInSeconds || 900,
        });
        setAuthError("");
        return;
      }

      const nextSession = response;
      if (!nextSession?.userId) {
        throw new Error("Не удалось получить сессию после авторизации.");
      }
      setSession(nextSession);
      setDashboardNotice("");
      if (window.innerWidth <= 1080) {
        setSidebarOpen(false);
      }
      navigate("/app", { replace: true });
    } catch (error) {
      if (error?.status === 403 && error?.code === "EMAIL_NOT_VERIFIED") {
        setEmailVerificationState({
          isOpen: true,
          email: formPayload.email?.trim().toLowerCase() || "",
          expiresInSeconds: 900,
        });
        setAuthError("");
        return;
      }
      handleApiError(error, { scope: "auth" });
    } finally {
      setAuthBusy(false);
    }
  };

  const handleEmailVerificationClose = () => {
    setEmailVerificationState((current) => ({ ...current, isOpen: false }));
  };

  const handleEmailVerificationResend = async (email) => {
    const response = await requestEmailVerification({ email });
    setEmailVerificationState({
      isOpen: true,
      email,
      expiresInSeconds: response.expiresInSeconds || 900,
    });
    return response;
  };

  const handleEmailVerificationConfirm = async ({ email, code }) => {
    const response = await confirmEmailVerification({ email, code });
    const nextSession = response.session;

    if (!nextSession?.userId) {
      throw new Error("Не удалось получить сессию после подтверждения email.");
    }

    setEmailVerificationState((current) => ({ ...current, isOpen: false }));
    setSession(nextSession);
    setDashboardNotice("");
    if (window.innerWidth <= 1080) {
      setSidebarOpen(false);
    }
    navigate("/app", { replace: true });
    return response;
  };

  const handleLogout = async () => {
    await signOut();
    setSession(null);
    setToolNotes("");
    setUploadedFilesByMode({});
    setSegmentationReady(false);
    setSegmentationSegments([]);
    setSegmentationAssets({ originalUrl: "", overlayUrl: "", maskMapUrl: "" });
    setSelectedSegmentIds([]);
    setActionMode("");
    setSelectedColor("");
    setTintSettings({ sideVlt: 35, windshieldVlt: null });
    setGenerationOptions({ actionCode: "", modeId: "" });
    setResultPreviewByMode({});
    setManagerSearch("");
    setIsSettingsModalOpen(false);
    setGenerationStatus({ isRunning: false, phase: "idle", label: "AI готов", progress: 0 });
    navigate("/sign-in", { replace: true });
  };

  const openAddManagerModal = () => {
    setManagerModalError("");
    setModalState({ type: "add", manager: null });
  };

  const openEditManagerModal = (manager) => {
    setManagerModalError("");
    setModalState({ type: "edit", manager });
  };

  const openDeleteManagerModal = (manager) => {
    setManagerModalError("");
    setModalState({ type: "delete", manager });
  };

  const closeManagerModal = () => {
    if (managerActionBusy) {
      return;
    }
    setModalState({ type: null, manager: null });
    setManagerModalError("");
  };

  const handleManagerModalSubmit = async (payload) => {
    if (!session?.userId) {
      return;
    }

    setManagerActionBusy(true);
    setManagerModalError("");

    try {
      if (modalState.type === "add") {
        const nextClient = await createClient(payload);
        setManagers((current) => [nextClient, ...current]);
        setSelectedClientId(nextClient.id);
        setDashboardNotice("Клиент добавлен и выбран активным.");
      } else if (modalState.type === "edit") {
        const updatedClient = await updateClient(modalState.manager.id, payload);
        setManagers((current) =>
          current.map((client) => (client.id === updatedClient.id ? updatedClient : client))
        );
        setDashboardNotice("Данные клиента обновлены.");
      } else if (modalState.type === "delete") {
        await deleteClient(modalState.manager.id);
        const deletedClientId = modalState.manager.id;
        const fallbackClientId =
          managers.find((client) => client.id !== deletedClientId)?.id || null;

        setManagers((current) => current.filter((client) => client.id !== deletedClientId));
        setSelectedClientId((current) => (current === deletedClientId ? fallbackClientId : current));
        setDashboardNotice("Клиент удален. Открытые сценарии для него заблокированы.");
      }

      setModalState({ type: null, manager: null });
    } catch (error) {
      handleApiError(error, { scope: "modal" });
    } finally {
      setManagerActionBusy(false);
    }
  };

  const handleUploadFiles = async (fileList, targetSlot = "") => {
    const nextFiles = Array.from(fileList || []);
    if (!nextFiles.length) {
      return;
    }

    try {
      const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
      const modeKey = generationOptions.modeId || actionMode || "default";
      const workingFiles = uploadedFilesByMode[WORKING_MODE_KEY] || [];
      const currentModeFiles = uploadedFilesByMode[modeKey] || [];
      const combined = [currentModeFiles[0] || workingFiles[0] || null, currentModeFiles[1] || null];
      const slotIndex = targetSlot === "source" ? 0 : targetSlot === "reference" ? 1 : -1;

      for (const file of nextFiles) {
        const resolvedContentType = resolveUploadContentType(file);

        if (!allowedTypes.includes(resolvedContentType)) {
          setDashboardNotice("Допустимы только JPG, PNG и WEBP.");
          continue;
        }

        if (file.size > 10 * 1024 * 1024) {
          setDashboardNotice(`Файл ${file.name} превышает 10 МБ.`);
          continue;
        }

        const targetIndex =
          slotIndex >= 0
            ? slotIndex
            : combined.findIndex((existingFile) => !existingFile);

        if (targetIndex < 0) {
          setDashboardNotice("Можно загрузить не более 2 фото.");
          break;
        }

        const preview = await readAsDataUrl(file);
        const uploadLabel = targetIndex === 0 ? "исходник" : "референс";

        setDashboardNotice(`Загружаем ${uploadLabel} в storage...`);

        const presign = await createMediaPresign(file);
        const uploadedMedia = await uploadFileToStorage(file, presign);

        if (!uploadedMedia.fileUrl) {
          throw new Error("Backend не вернул file_url после presign.");
        }

        combined[targetIndex] = {
          id: `${Date.now()}_${file.name}_${combined.length}`,
          name: file.name,
          size: file.size,
          type: resolvedContentType,
          file,
          preview,
          remoteUrl: uploadedMedia.fileUrl,
        };

        if (slotIndex >= 0) {
          break;
        }
      }

      setUploadedFilesByMode((current) => {
        const next = {
          ...current,
          [modeKey]: combined.some(Boolean) ? combined : [],
        };

        if (combined[0]) {
          next[WORKING_MODE_KEY] = [combined[0]];
        }

        return next;
      });
      setDashboardNotice("Файлы загружены. Можно переходить к следующему шагу.");
    } catch (error) {
      handleApiError(error, { scope: "inline" });
    }
  };

  const handleRemoveUploadedFile = (fileId) => {
    const modeKey = generationOptions.modeId || actionMode || "default";
    setUploadedFilesByMode((current) => {
      const workingFiles = current[WORKING_MODE_KEY] || [];
      const currentModeFiles = current[modeKey] || [];
      const nextFiles = [currentModeFiles[0] || null, currentModeFiles[1] || null].map((file) =>
        file?.id === fileId ? null : file
      );
      const nextWorkingFiles =
        workingFiles[0]?.id === fileId ? [] : workingFiles;

      return {
        ...current,
        [WORKING_MODE_KEY]: nextWorkingFiles,
        [modeKey]: nextFiles.some(Boolean) ? nextFiles : [],
      };
    });
  };

  const handleToggleSegment = (segmentId) => {
    if (!segmentationReady) {
      return;
    }

    setSelectedSegmentIds((current) =>
      current.includes(segmentId)
        ? current.filter((id) => id !== segmentId)
        : [...current, segmentId]
    );
  };

  const handleSelectAllSegments = () => {
    if (!segmentationReady || !segmentationSegments.length) {
      return;
    }

    setSelectedSegmentIds((current) =>
      current.length === segmentationSegments.length
        ? []
        : segmentationSegments.map((segment) => segment.id)
    );
  };

  const resetWorkflowState = ({ clearResult = hasGeneratedResult } = {}) => {
    if (workflowRef.current) {
      clearTimeout(workflowRef.current);
      workflowRef.current = null;
    }

    setActionMode("");
    setSelectedColor("");
    setSelectedFinish("gloss");
    setTintSettings({ sideVlt: 35, windshieldVlt: null });
    setInteriorSettings(DEFAULT_INTERIOR_SETTINGS);
    setGenerationOptions({ actionCode: "", modeId: "" });
    setSegmentationReady(false);
    setSegmentationSegments([]);
    setSegmentationAssets({ originalUrl: "", overlayUrl: "", maskMapUrl: "" });
    setSelectedSegmentIds([]);
    setGenerationStatus({ isRunning: false, phase: "idle", label: "AI готов", progress: 0 });
    setDashboardNotice("");

    if (clearResult) {
      setUploadedFilesByMode({});
      setResultPreviewByMode({});
    }
  };

  const handleResetActionChoice = () => {
    resetWorkflowState();
  };

  const showWorkflowToast = (
    message,
    { title = "Действие недоступно", tone = "warning" } = {}
  ) => {
    setToast({
      title,
      message,
      tone,
    });
  };

  const openHistoryForClient = async (clientId) => {
    resetWorkflowState();
    setHistoryClientId(clientId || null);

    if (clientId) {
      setSelectedClientId(clientId);
      try {
        await syncClientHistory(clientId);
      } catch (error) {
        handleApiError(error, { scope: "inline" });
      }
    }

    navigate("/app/history");
  };

  const handleOpenClientHistory = (client) => {
    openHistoryForClient(client?.id || selectedClient?.id || null);
  };

  const handleOpenHistoryPage = () => {
    openHistoryForClient(selectedClient?.id || null);
  };

  const handleOpenModesPage = () => {
    resetWorkflowState();
    navigate("/app");
  };

  const handleApplyEdit = async () => {
    if (!selectedClient) {
      setDashboardNotice("Выберите клиента перед отправкой запроса.");
      return;
    }

    if (remainingGenerations <= 0) {
      setBalanceModalOpen(true);
      return;
    }

    const modeId = generationOptions.modeId;

    if (!actionMode) {
      setDashboardNotice("Выберите режим редактирования.");
      return;
    }

    if (!uploadedFiles[0]?.file) {
      setDashboardNotice("Добавьте исходное фото автомобиля.");
      return;
    }

    if (modeId === "wrap" && !uploadedFiles[1] && !selectedColor) {
      setDashboardNotice("Добавьте референс пленки или выберите цвет из палитры.");
      return;
    }

    if (modeId === "tint" && tintSettings.sideVlt === null) {
      setDashboardNotice("Выберите тонировку для боковых стекол или лобового стекла.");
      return;
    }

    if (workflowRef.current) {
      clearTimeout(workflowRef.current);
    }

    setGenerationStatus({
      isRunning: true,
      phase: "processing",
      label: "AI в обработке",
      progress: 64,
    });
    setDashboardNotice("Отправляем фото в direct endpoint.");

    try {
      const formData = new FormData();
      formData.append("file", uploadedFiles[0].file);

      let endpoint = "/api/wrap/custom";
      let label = "Плёнка";

      if (modeId === "wrap" && uploadedFiles[1]?.file) {
        endpoint = "/api/pattern";
        label = "Плёнка по референсу";
        formData.append("pattern_file", uploadedFiles[1].file);
        formData.append("description", "vehicle wrap reference");
        formData.append("finish_name", mapFinishForDirect(selectedFinish));
      } else if (modeId === "wrap") {
        endpoint = "/api/wrap/custom";
        formData.append("color_hex", selectedColor || "#111820");
        formData.append("finish_name", mapFinishForDirect(selectedFinish));
        formData.append("include_mirrors", "0");
        formData.append("include_rockers", "0");
      } else if (modeId === "tint") {
        endpoint = "/api/tint";
        label = "Тонировка";
        formData.append("side_vlt", String(tintSettings.sideVlt));
        if (tintSettings.windshieldVlt !== null && tintSettings.windshieldVlt !== undefined) {
          formData.append("windshield_vlt", String(tintSettings.windshieldVlt));
        }
      } else if (modeId === "reangle") {
        endpoint = "/api/reangle";
        label = "Ракурс / свет";
        formData.append("view", generationOptions.settings?.view || "front_3q");
        formData.append("lighting", generationOptions.settings?.lighting || "auto");
      } else if (modeId === "blackout") {
        endpoint = "/api/blackout";
        label = "Антихром";
        formData.append("target", generationOptions.settings?.target || "all");
      } else if (modeId === "interior") {
        endpoint = "/api/interior";
        const interiorElementLabel = INTERIOR_ELEMENT_LABELS[interiorSettings.element] || "Салон";
        const interiorMaterialLabel = INTERIOR_MATERIAL_LABELS[interiorSettings.material] || "Материал";
        const canSendTopLevelInterior = INTERIOR_TOP_LEVEL_ELEMENTS.has(interiorSettings.element);
        const directInteriorMaterial = INTERIOR_DIRECT_MATERIALS[interiorSettings.material] || interiorSettings.material;
        const hasChangedMaterial =
          Boolean(directInteriorMaterial) &&
          directInteriorMaterial !== DEFAULT_INTERIOR_SETTINGS.material &&
          canSendTopLevelInterior;
        const hasChangedInteriorColor =
          canSendTopLevelInterior &&
          Boolean(interiorSettings.colorHex) &&
          interiorSettings.colorHex !== DEFAULT_INTERIOR_SETTINGS.colorHex;
        const hasChangedInteriorZoneColor =
          Boolean(interiorSettings.colorHex) &&
          interiorSettings.colorHex !== DEFAULT_INTERIOR_SETTINGS.colorHex;
        const hasChangedInteriorStitch =
          interiorSettings.stitchColor &&
          interiorSettings.stitchColor !== DEFAULT_INTERIOR_SETTINGS.stitchColor &&
          INTERIOR_SOFT_MATERIALS.has(interiorSettings.material);
        label = `Салон: ${interiorElementLabel}`;
        formData.append("element", interiorSettings.element);
        if (hasChangedMaterial) {
          formData.append("material", directInteriorMaterial);
        }
        if (hasChangedInteriorColor) {
          formData.append("color_hex", interiorSettings.colorHex);
        }
        if (canSendTopLevelInterior && hasChangedInteriorStitch) {
          formData.append("stitch_color", interiorSettings.stitchColor);
        }
        if (interiorSettings.element === "doors") {
          formData.append("door_soft_mat", directInteriorMaterial || DEFAULT_INTERIOR_SETTINGS.material);
          formData.append("door_hard_mat", "original");
          if (hasChangedInteriorZoneColor) {
            formData.append("door_soft_color", interiorSettings.colorHex);
            formData.append("door_hard_color", interiorSettings.colorHex);
          }
          if (hasChangedInteriorStitch) {
            formData.append("door_soft_stitch", interiorSettings.stitchColor);
          }
        }
        if (interiorSettings.element === "seats") {
          formData.append("seat_center_mat", directInteriorMaterial || DEFAULT_INTERIOR_SETTINGS.material);
          formData.append("seat_bolster_mat", directInteriorMaterial || DEFAULT_INTERIOR_SETTINGS.material);
          if (hasChangedInteriorZoneColor) {
            formData.append("seat_center_color", interiorSettings.colorHex);
            formData.append("seat_bolster_color", interiorSettings.colorHex);
          }
          if (hasChangedInteriorStitch) {
            formData.append("seat_center_stitch", interiorSettings.stitchColor);
            formData.append("seat_bolster_stitch", interiorSettings.stitchColor);
          }
        }
        if (interiorSettings.element === "all") {
          if (interiorSettings.includeWheel) {
            formData.append("include_wheel", "1");
          }
          if (interiorSettings.includeDash) {
            formData.append("include_dash", "1");
          }
          if (interiorSettings.includeShifter) {
            formData.append("include_shifter", "1");
          }
        }
        const interiorPromptParts = [
          `element: ${interiorElementLabel}`,
          hasChangedMaterial
            ? `material: ${interiorMaterialLabel}`
            : "",
          hasChangedInteriorColor
            ? `color: ${interiorSettings.colorHex}`
            : "",
          hasChangedInteriorStitch ? `stitching: ${interiorSettings.stitchColor}` : "",
          interiorSettings.element === "all" && interiorSettings.includeWheel ? "extra: repaint steering wheel" : "",
          interiorSettings.element === "all" && interiorSettings.includeDash ? "extra: repaint dashboard/instrument panel" : "",
          interiorSettings.element === "all" && interiorSettings.includeShifter ? "extra: repaint gear shifter" : "",
        ].filter(Boolean);
        if (interiorPromptParts.length > 1) {
          formData.append("custom_text", interiorPromptParts.join("; "));
        }
        if (uploadedFiles[1]?.file) {
          formData.append("ref_file", uploadedFiles[1].file);
        }
      } else {
        endpoint = "/api/parts";
        label = "Замена детали";
        const selectedSegments = segmentationSegments.filter((segment) =>
          selectedSegmentIds.includes(segment.id)
        );
        formData.append("part", resolveDirectPart(selectedSegments));
        formData.append("custom_text", "");
        if (uploadedFiles[1]?.file) {
          formData.append("ref_file", uploadedFiles[1].file);
        }
      }

      const result = await runDirectGeneration(endpoint, formData, label, { clientId: selectedClient.id });
      const nextPreview = URL.createObjectURL(result.file);
      const nextSourceFile = {
        id: `${Date.now()}_working.jpg_0`,
        name: result.file.name,
        size: result.file.size,
        type: result.file.type || "image/jpeg",
        file: result.file,
        preview: nextPreview,
        remoteUrl: result.resultUrl,
      };

      setUploadedFilesByMode((current) => ({
        ...current,
        [WORKING_MODE_KEY]: [nextSourceFile],
        [modeId]: [nextSourceFile, (current[modeId] || [])[1] || null],
      }));
      setSegmentationReady(true);
      setSegmentationSegments([]);
      setSegmentationAssets({ originalUrl: "", overlayUrl: "", maskMapUrl: "" });
      setSelectedSegmentIds([]);
      const referenceUrl = uploadedFiles[1]?.remoteUrl || uploadedFiles[1]?.preview || "";
      const referenceLabel =
        modeId === "interior"
          ? INTERIOR_REF_LABELS[interiorSettings.element] || "Референс салона"
          : referenceUrl
            ? "Референс"
            : "";
      const serverHistoryItem = result.generation ? toHistoryShape(result.generation) : null;
      const nextResultPreview = {
        clientId: selectedClient.id,
        historyId: serverHistoryItem?.id || `direct-${Date.now()}`,
        modeId,
        modeLabel: result.label,
        title: result.label,
        summary: "Результат генерации готов.",
        beforePreview: uploadedFiles[0].preview,
        preview: result.resultUrl,
      };
      const nextHistoryItem = withDefaultGenerationAssets(
        serverHistoryItem
          ? {
              ...serverHistoryItem,
              modeId: serverHistoryItem.modeId || modeId,
              modeLabel: serverHistoryItem.modeLabel || result.label,
              beforePreview: uploadedFiles[0].preview,
              sourcePhotoUrl: serverHistoryItem.sourcePhotoUrl || uploadedFiles[0].remoteUrl || uploadedFiles[0].preview,
              referenceUrl: serverHistoryItem.referenceUrl || referenceUrl,
              referenceLabel: serverHistoryItem.referenceLabel || referenceLabel,
            }
          : {
              id: nextResultPreview.historyId,
              status: "success",
              modeId,
              modeLabel: result.label,
              createdAt: new Date().toISOString(),
              beforePreview: uploadedFiles[0].preview,
              sourcePhotoUrl: uploadedFiles[0].remoteUrl || uploadedFiles[0].preview,
              thumbnailUrl: result.resultUrl,
              resultUrl: result.resultUrl,
              referenceUrl,
              referenceLabel,
              params: {
                modeId,
                modeLabel: result.label,
                referenceUrl,
                referenceLabel,
                interiorSettings: modeId === "interior" ? interiorSettings : undefined,
              },
              photoUrls: [
                uploadedFiles[0].remoteUrl || uploadedFiles[0].preview,
                referenceUrl,
                result.resultUrl,
              ].filter(Boolean),
            }
      );
      setResultPreviewByMode((current) => ({
        ...current,
        [modeId]: nextResultPreview,
      }));
      setClientHistoryById((current) => {
        const nextHistory = {
          ...current,
          [selectedClient.id]: mergeHistoryItems([nextHistoryItem], current[selectedClient.id] || []),
        };
        writeClientHistoryCache(nextHistory);
        return nextHistory;
      });
      setGenerationStatus({
        isRunning: false,
        phase: "success",
        label: "AI готов",
        progress: 100,
      });
      setDashboardNotice("Результат готов. Следующая операция будет применена уже к нему.");
    } catch (error) {
      setGenerationStatus({
        isRunning: false,
        phase: "failed",
        label: "AI ошибка",
        progress: 0,
      });
      handleApiError(error, { scope: "inline" });
    }
  };

  const triggerDownload = (assetUrl, filename) => {
    if (!assetUrl) {
      return;
    }

    const link = document.createElement("a");
    link.href = assetUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const triggerShare = async ({ url, title, text }) => {
    if (!url) {
      return;
    }

    try {
      if (navigator.share) {
        await navigator.share({
          title,
          text,
          url,
        });
        return;
      }

      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url);
        setToast({
          title: "Ссылка скопирована",
          message: "Ссылка на результат добавлена в буфер обмена.",
          tone: "success",
        });
      }
    } catch (error) {
      if (error?.name !== "AbortError") {
        setToast({
          title: "Не удалось поделиться",
          message: "Попробуйте скачать результат или повторить действие позже.",
          tone: "warning",
        });
      }
    }
  };

  const handleDownloadResult = () => {
    if (!resultPreview?.preview) {
      return;
    }

    triggerDownload(resultPreview.preview, `carrestyle-result-${Date.now()}.jpg`);
  };

  const handleShareResult = async () => {
    if (!resultPreview?.preview) {
      return;
    }

    await triggerShare({
      title: resultPreview.title || "CarRestyle result",
      text: resultPreview.summary || "Результат генерации готов.",
      url: resultPreview.preview,
    });
  };

  const handleDownloadHistoryItem = (item) => {
    const assetUrl = item?.resultUrl || item?.thumbnailUrl || sampleResultImage;
    triggerDownload(assetUrl, `carrestyle-history-${item?.id || Date.now()}.jpg`);
  };

  const handleShareHistoryItem = async (item) => {
    const assetUrl = item?.resultUrl || item?.thumbnailUrl || sampleResultImage;
    await triggerShare({
      title: "CarRestyle result",
      text: "Результат генерации готов.",
      url: assetUrl,
    });
  };

  const handleCheckoutPlan = async (plan) => {
    if (!plan?.code) {
      return;
    }

    setBillingCheckoutError("");
    setBillingCheckoutBusy({ planCode: plan.code, isLoading: true });

    try {
      const response = await createBillingCheckout({
        planCode: plan.code,
        returnUrl: `${window.location.origin}/app`,
      });
      const checkout = response?.checkout || {};

      if (!checkout.id || !checkout.confirmation_url) {
        throw new Error("Backend не вернул ссылку на оплату. Попробуйте ещё раз.");
      }

      sessionStorage.setItem(
        BILLING_PAYMENT_KEY,
        JSON.stringify({
          paymentId: checkout.id,
          planCode: checkout.plan_code || plan.code,
        })
      );

      window.location.href = checkout.confirmation_url;
    } catch (error) {
      setBillingCheckoutError(error?.message || "Не удалось создать checkout для выбранного тарифа.");
      setBillingCheckoutBusy({ planCode: "", isLoading: false });
    }
  };

  if (!isSessionReady) {
    return (
      <main className="loading-screen">
        <div className="glass-card loading-card">
          <p className="eyebrow">CarRestyle AI</p>
          <h2>Загрузка рабочего пространства...</h2>
        </div>
      </main>
    );
  }

  const navigateAuthMode = (mode) => {
    setAuthError("");
    navigate(mode === "signup" ? "/sign-up" : "/sign-in");
  };

  const authPage = (mode) => (
    <AuthPage
      authBusy={authBusy}
      authError={authError}
      emailVerificationState={emailVerificationState}
      mode={mode}
      onDismissError={() => setAuthError("")}
      onEmailVerificationClose={handleEmailVerificationClose}
      onEmailVerificationConfirm={handleEmailVerificationConfirm}
      onEmailVerificationResend={handleEmailVerificationResend}
      onForgotPassword={() => navigate("/forgot-password")}
      onModeChange={navigateAuthMode}
      onSubmit={handleAuthSubmit}
    />
  );

  return (
    <Routes>
      <Route
        element={session ? <Navigate replace to="/app" /> : authPage("signin")}
        path="/sign-in"
      />
      <Route
        element={session ? <Navigate replace to="/app" /> : authPage("signup")}
        path="/sign-up"
      />
      <Route
        element={
          session ? (
            <Navigate replace to="/app" />
          ) : (
            <ForgotPasswordPage onBackToSignIn={() => navigate("/sign-in")} />
          )
        }
        path="/forgot-password"
      />
      <Route
        element={
          session ? (
            <DashboardPage
              balanceModalOpen={balanceModalOpen}
              canApplyEdit={canApplyEdit}
              filteredManagers={filteredManagers}
              generationStatus={generationStatus}
              isSettingsModalOpen={isSettingsModalOpen}
              isTabletSidebar={viewportMode === "tablet"}
              managerModalBusy={managerActionBusy}
              managerModalError={managerModalError}
              managerModalHistory={modalHistoryItems}
              managerModalState={modalState}
              managerSearch={managerSearch}
              managersBusy={managersBusy}
              onAddManager={openAddManagerModal}
              onCloseBalanceModal={() => setBalanceModalOpen(false)}
              onCloseManagerModal={closeManagerModal}
              onCloseSettingsModal={() => setIsSettingsModalOpen(false)}
              onCloseToast={() => setToast(null)}
              onDeleteManager={openDeleteManagerModal}
              onDownloadHistoryItem={handleDownloadHistoryItem}
              onDownloadResult={handleDownloadResult}
              onEditManager={openEditManagerModal}
              onGenerationOptionsChange={setGenerationOptions}
              onInteriorSettingsChange={setInteriorSettings}
              onActionModeChange={setActionMode}
              onApplyEdit={handleApplyEdit}
              onManagerModalSubmit={handleManagerModalSubmit}
              onManagerSearchChange={setManagerSearch}
              onOpenBillingPage={() => {
                setIsSettingsModalOpen(false);
                navigate("/billing");
              }}
              onOpenHistoryPage={handleOpenHistoryPage}
              onOpenClientHistory={handleOpenClientHistory}
              onOpenModesPage={handleOpenModesPage}
              onOpenSettingsModal={(tab = "plan") => {
                setSettingsInitialTab(tab);
                setIsSettingsModalOpen(true);
              }}
              onLogout={handleLogout}
              onRemoveUploadedFile={handleRemoveUploadedFile}
              onResetActionChoice={handleResetActionChoice}
              onSelectAllSegments={handleSelectAllSegments}
              onSelectClient={setSelectedClientId}
              onShareHistoryItem={handleShareHistoryItem}
              onShareResult={handleShareResult}
              onShowWorkflowToast={showWorkflowToast}
              onSidebarClose={() => setSidebarOpen(false)}
              onSidebarOpen={() => setSidebarOpen(true)}
              onTintSettingsChange={setTintSettings}
              onToggleSegment={handleToggleSegment}
              onUploadFiles={handleUploadFiles}
              actionMode={actionMode}
              remainingGenerations={remainingGenerations}
              resultPreview={resultPreview}
              interiorSettings={interiorSettings}
              selectedClient={selectedClient}
              selectedFinish={selectedFinish}
              selectedClientId={selectedClient?.id || null}
              selectedColor={selectedColor}
              selectedSegmentIds={selectedSegmentIds}
              segmentationAssets={segmentationAssets}
              segmentationSegments={segmentationSegments}
              segmentationReady={segmentationReady}
              session={session}
              setSelectedColor={setSelectedColor}
              setSelectedFinish={setSelectedFinish}
              settingsInitialTab={settingsInitialTab}
              sidebarOpen={sidebarOpen}
              plans={plans}
              viewportMode={viewportMode}
              uploadedFiles={uploadedFiles}
              toast={toast}
              isOnboardingModalOpen={isOnboardingModalOpen}
              onCloseOnboardingModal={handleCloseOnboardingModal}
            />
          ) : (
            <Navigate replace to="/sign-in" />
          )
        }
        path="/app"
      />
      <Route
        element={
          session ? (
            <HistoryPage
              onBack={handleOpenModesPage}
              onDownloadHistoryItem={handleDownloadHistoryItem}
              onShareHistoryItem={handleShareHistoryItem}
              selectedClient={historyClient}
              selectedClientHistory={selectedClientHistory}
            />
          ) : (
            <Navigate replace to="/sign-in" />
          )
        }
        path="/app/history"
      />
      <Route
        element={
          session ? (
            <BillingPage
              billingCheckoutBusy={billingCheckoutBusy}
              billingCheckoutError={billingCheckoutError}
              onBack={() => navigate("/app")}
              onCheckoutPlan={handleCheckoutPlan}
              plans={plans}
              session={session}
            />
          ) : (
            <Navigate replace to="/sign-in" />
          )
        }
        path="/billing"
      />
      <Route
        element={<Navigate replace to="/sign-in" />}
        path="/login"
      />
      <Route
        element={<Navigate replace to={session ? "/app" : "/sign-in"} />}
        path="*"
      />
    </Routes>
  );
}
