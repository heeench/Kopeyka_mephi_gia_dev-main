import { useEffect, useMemo, useRef, useState } from "react";
import {
  Armchair,
  BadgeCheck,
  Blend,
  Box,
  Brush,
  Car,
  CarFront,
  CircleGauge,
  CloudRain,
  Contrast,
  DoorOpen,
  Droplets,
  Eclipse,
  Gauge,
  Grid3X3,
  Hammer,
  Layers,
  Leaf,
  Moon,
  Paintbrush,
  Palette,
  PanelTop,
  Rotate3D,
  ScanLine,
  Shield,
  SlidersHorizontal,
  Sofa,
  Sparkles,
  Sun,
  Sunrise,
  SwatchBook,
  Umbrella,
  Wrench,
} from "lucide-react";
import BeforeAfterCanvas from "./BeforeAfterCanvas";
import Modal from "./Modal";

const workflowModes = [
  {
    id: "wrap",
    action: "direct",
    icon: "wrap",
    label: "Плёнка",
    summary: "HEX-цвет, покрытие или плёнка по референсу.",
    cta: "Применить плёнку",
  },
  {
    id: "parts",
    action: "direct",
    icon: "parts",
    label: "Замена деталей",
    summary: "Бамперы, капот, спойлер и кузовные элементы.",
    cta: "Заменить детали",
  },
  {
    id: "tint",
    action: "direct",
    icon: "tint",
    label: "Тонировка",
    summary: "Боковые и лобовое стекло с настройкой VLT.",
    cta: "Применить тонировку",
  },
  {
    id: "blackout",
    action: "direct",
    icon: "blackout",
    label: "Антихром",
    summary: "Затемнение хрома и внешних декоративных элементов.",
    cta: "Сделать антихром",
  },
  {
    id: "interior",
    action: "direct",
    icon: "interior",
    label: "Салон",
    summary: "Материалы, цвет и элементы интерьера.",
    cta: "Изменить салон",
  },
  {
    id: "reangle",
    action: "direct",
    icon: "reangle",
    label: "Ракурс / свет",
    summary: "Смена ракурса или светового сценария.",
    cta: "Изменить ракурс",
  },
];
const palette = [
  { hex: "#f4f7f8", label: "Белый" },
  { hex: "#b8bec6", label: "Серебро" },
  { hex: "#4c5968", label: "Графит" },
  { hex: "#111820", label: "Черный" },
  { hex: "#2549a8", label: "Синий" },
  { hex: "#0f7a73", label: "Тиффани" },
  { hex: "#6f2dbd", label: "Фиолетовый" },
  { hex: "#9f1f29", label: "Красный" },
  { hex: "#d68a1f", label: "Янтарь" },
];
const defaultFilmColor = "#111820";
const SEGMENTATION_CANVAS_SCALE = 1;
const wrapFinishes = [
  { id: "gloss", label: "Глянцевый", icon: "sparkle" },
  { id: "matte", label: "Матовый", icon: "matte" },
  { id: "satin", label: "Сатин", icon: "satin" },
];
const sideTintOptions = [
  { value: 5, label: "5% лимузин" },
  { value: 20, label: "20% темная" },
  { value: 35, label: "35% средняя" },
  { value: 50, label: "50% легкая" },
];
const windshieldTintOptions = [
  { value: 70, label: "70% легкая" },
  { value: 50, label: "50% средняя" },
  { value: 35, label: "35% темная" },
];
const reangleViewOptions = [
  { id: "front", label: "Спереди", icon: "front" },
  { id: "front_3q", label: "3/4 перед", icon: "front3q" },
  { id: "side", label: "Сбоку", icon: "side" },
  { id: "rear_3q", label: "3/4 зад", icon: "rear3q" },
  { id: "rear", label: "Сзади", icon: "rear" },
];
const reangleLightOptions = [
  { id: "auto", label: "Авто", icon: "auto" },
  { id: "noon", label: "Полдень", icon: "sun" },
  { id: "sunrise", label: "Рассвет", icon: "sunrise" },
  { id: "shade", label: "Тень", icon: "shade" },
  { id: "rain", label: "Дождь", icon: "rain" },
  { id: "night", label: "Ночь", icon: "moon" },
];
const blackoutTargetOptions = [
  { id: "all", label: "Все сразу", icon: "blackout" },
  { id: "moldings", label: "Молдинги и окантовки", icon: "trim" },
  { id: "grille", label: "Решетка радиатора", icon: "grille" },
  { id: "front_bumper", label: "Передний бампер", icon: "bumper" },
  { id: "trunk", label: "Крышка багажника", icon: "trunk" },
  { id: "roof", label: "Черная крыша", icon: "roof" },
  { id: "mirrors", label: "Зеркала", icon: "mirror" },
];
const interiorElementOptions = [
  { id: "all", label: "Весь салон", icon: "interior" },
  { id: "seats", label: "Сиденья", icon: "seat" },
  { id: "wheel", label: "Руль", icon: "steering" },
  { id: "doors", label: "Дверные карты", icon: "door" },
  { id: "ceiling", label: "Потолок", icon: "ceiling" },
  { id: "dash", label: "Торпедо", icon: "dashboard" },
  { id: "console", label: "Центральная консоль", icon: "console" },
  { id: "shifter", label: "Ручка КПП", icon: "shifter" },
  { id: "trim", label: "Декоративные вставки", icon: "trim" },
];
const interiorMaterialOptions = [
  { id: "original", label: "Оригинал", icon: "sparkle" },
  { id: "leather", label: "Кожа", icon: "leather" },
  { id: "alcantara", label: "Алькантара", icon: "fabric" },
  { id: "eco_leather", label: "Экокожа", icon: "eco" },
  { id: "carbon", label: "Карбон", icon: "carbon" },
  { id: "wood", label: "Дерево", icon: "wood" },
  { id: "metal", label: "Металл", icon: "metal" },
];
const interiorStitchColorOptions = [
  { id: "original", label: "Оригинал", color: "#555555" },
  { id: "gold", label: "Золото", color: "#c8a96e" },
  { id: "white", label: "Белая", color: "#f0f0f0" },
  { id: "black", label: "Черная", color: "#2c2c2c" },
  { id: "red", label: "Красная", color: "#c0392b" },
  { id: "blue", label: "Синяя", color: "#2980b9" },
  { id: "gray", label: "Серая", color: "#7f8c8d" },
];
const interiorExtraPartOptions = [
  { id: "includeWheel", label: "Руль" },
  { id: "includeDash", label: "Торпедо / приборная панель" },
  { id: "includeShifter", label: "Ручка КПП" },
];

const workflowIconMap = {
  wrap: Paintbrush,
  parts: Wrench,
  tint: Droplets,
  blackout: Contrast,
  interior: Armchair,
  reangle: Rotate3D,
  sparkle: Sparkles,
  matte: Grid3X3,
  satin: Blend,
  front: CarFront,
  front3q: Car,
  side: ScanLine,
  rear3q: Car,
  rear: CarFront,
  auto: SlidersHorizontal,
  sun: Sun,
  sunrise: Sunrise,
  shade: Umbrella,
  rain: CloudRain,
  moon: Moon,
  trim: Layers,
  grille: Grid3X3,
  bumper: Shield,
  trunk: Box,
  roof: PanelTop,
  mirror: Eclipse,
  seat: Sofa,
  steering: CircleGauge,
  door: DoorOpen,
  ceiling: PanelTop,
  dashboard: Gauge,
  console: SlidersHorizontal,
  shifter: Hammer,
  leather: SwatchBook,
  fabric: Grid3X3,
  eco: Leaf,
  carbon: ScanLine,
  wood: Brush,
  metal: BadgeCheck,
};

function WorkflowIcon({ name, className = "workflow-svg-icon" }) {
  const Icon = workflowIconMap[name] || Paintbrush;
  return <Icon aria-hidden="true" className={className} strokeWidth={1.9} />;
}
function UploadIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M9 12.8V4.5M5.8 7.7 9 4.5l3.2 3.2M3 13.7h12" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.4" />
    </svg>
  );
}

function HistoryIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M3.3 9a5.7 5.7 0 1 0 1.7-4.1M3.3 3.8v2.9h2.9M9 5.4V9l2.2 1.6" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.3" />
    </svg>
  );
}

function SegmentationIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <rect x="2.6" y="3" width="12.8" height="12" rx="2.2" fill="none" stroke="currentColor" strokeWidth="1.2" />
      <path d="M2.8 8.9h12.4M8.9 3.2v11.6" fill="none" stroke="currentColor" strokeDasharray="2.2 2.2" strokeWidth="1.2" />
    </svg>
  );
}

function WandIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="m4.1 13.9 8.7-8.7M10.7 3.4l.5-1.5.5 1.5 1.5.5-1.5.5-.5 1.5-.5-1.5-1.5-.5 1.5-.5ZM13.7 8l.4-1.2.4 1.2 1.2.4-1.2.4-.4 1.2-.4-1.2-1.2-.4 1.2-.4Z" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.3" />
    </svg>
  );
}

function ResultIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M3.4 9.2 7 12.8l7.6-7.6" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.4" />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path
        d="M9 3.6v6.6M6.2 7.9 9 10.7l2.8-2.8M4 13.4h10"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.35"
      />
    </svg>
  );
}

function ShareIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path
        d="M11.6 5.1 6.7 7.8M11.6 12.9 6.7 10.2M12.6 4.3a1.7 1.7 0 1 0 0-.1ZM5.3 9a1.7 1.7 0 1 0 0-.1Zm7.3 5a1.7 1.7 0 1 0 0-.1Z"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.25"
      />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M4 4l8 8M12 4 4 12" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="1.2" />
    </svg>
  );
}

function ResetIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path
        d="M14.7 8.8A5.7 5.7 0 1 1 9 3.3c1.5 0 2.8.5 3.9 1.5M14.4 3.8v3.2h-3.2"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.35"
      />
    </svg>
  );
}

function PaletteIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M9 2.7a6.3 6.3 0 0 0 0 12.6h1.1a1.2 1.2 0 0 0 .7-2.1.9.9 0 0 1 .6-1.6h1A2.9 2.9 0 0 0 15.3 8.7 6 6 0 0 0 9 2.7Z" fill="none" stroke="currentColor" strokeWidth="1.25" />
      <circle cx="6.2" cy="7" r=".8" fill="currentColor" />
      <circle cx="8.8" cy="5.7" r=".8" fill="currentColor" />
      <circle cx="11.4" cy="7" r=".8" fill="currentColor" />
      <circle cx="7.4" cy="9.8" r=".8" fill="currentColor" />
    </svg>
  );
}

function buildClientName(client) {
  return [client?.name, client?.lastName].filter(Boolean).join(" ") || "Клиент не выбран";
}

export default function VisualWorkbench({
  actionMode,
  canApplyEdit,
  generationStatus,
  filteredManagers = [],
  onActionModeChange,
  onAddManager,
  onApplyEdit,
  onDownloadHistoryItem,
  onDownloadResult,
  onRemoveUploadedFile,
  onResetActionChoice,
  onSelectAllSegments,
  onSelectClient,
  onShareResult,
  onShowWorkflowToast,
  onGenerationOptionsChange,
  onInteriorSettingsChange,
  onTintSettingsChange,
  onToggleSegment,
  onUploadFiles,
  onOpenHistoryPage,
  onOpenModesPage,
  resultPreview,
  interiorSettings = {
    element: "seats",
    material: "original",
    colorHex: "#1a1a1a",
    stitchColor: "original",
    includeWheel: false,
    includeDash: false,
    includeShifter: false,
  },
  selectedClient,
  selectedColor,
  selectedFinish,
  selectedSegmentIds,
  segmentationAssets,
  segmentationSegments,
  segmentationReady,
  setSelectedColor,
  setSelectedFinish,
  uploadedFiles,
  remainingGenerations,
  sidebarOpen,
  onSidebarOpen,
}) {
  const fileInputRef = useRef(null);
  const uploadTargetSlotRef = useRef("");
  const segmentationWrapperRef = useRef(null);
  const segmentationMainCanvasRef = useRef(null);
  const segmentationOverlayCanvasRef = useRef(null);
  const [activeView, setActiveView] = useState("photos");
  const [isPaintAssistOpen, setIsPaintAssistOpen] = useState(false);
  const [isPaletteModalOpen, setIsPaletteModalOpen] = useState(false);
  const [isModesModalOpen, setIsModesModalOpen] = useState(false);
  const [selectedWorkflowMode, setSelectedWorkflowMode] = useState("");
  const [sideTint, setSideTint] = useState(35);
  const [windshieldTint, setWindshieldTint] = useState(null);
  const [reangleView, setReangleView] = useState("front_3q");
  const [reangleLight, setReangleLight] = useState("auto");
  const [blackoutTarget, setBlackoutTarget] = useState("all");
  const [canvasScene, setCanvasScene] = useState(null);
  const [canvasSceneError, setCanvasSceneError] = useState(false);
  const [hoveredSegmentId, setHoveredSegmentId] = useState(null);
  const [dragOverSlot, setDragOverSlot] = useState("");
  const [comparePosition, setComparePosition] = useState(50);

  const overlaySegments = segmentationSegments || [];
  const selectedSegments = useMemo(
    () => overlaySegments.filter((segment) => selectedSegmentIds.includes(segment.id)),
    [overlaySegments, selectedSegmentIds]
  );
  const visibleSelectedSegments = selectedSegments.slice(0, 3);
  const hiddenSelectedSegmentsCount = Math.max(0, selectedSegments.length - visibleSelectedSegments.length);
  const isFilmMode = selectedWorkflowMode === "wrap";
  const isTintMode = selectedWorkflowMode === "tint";
  const isReplacementMode = ["parts", "interior", "reangle"].includes(selectedWorkflowMode);

  const sourcePhoto = uploadedFiles[0] || null;
  const referencePhoto = uploadedFiles[1] || null;
  const secondaryFileLabel =
    selectedWorkflowMode === "wrap"
  ? "Плёнка / референс"
      : isReplacementMode
        ? "Деталь"
        : selectedWorkflowMode === "tint"
          ? "Тонировка"
          : "Материал";
  const secondaryEmptyTitle = `Нет ${secondaryFileLabel.toLowerCase()}`;
  const secondaryEmptyNote =
    selectedWorkflowMode === "wrap"
      ? "Пример покрытия или фактуры"
      : isReplacementMode
        ? "Фото детали или ориентира"
        : selectedWorkflowMode === "tint"
          ? "Ориентир по затемнению"
          : "Дополнительный материал";
  const workflowFileSlots = [
    {
      key: "source",
      label: "Исходник",
      file: sourcePhoto,
      title: sourcePhoto ? "Исходное фото" : "Загрузите исходник",
      note: "Основное фото автомобиля",
    },
    {
      key: "reference",
      label: "Референс",
      file: referencePhoto,
      title: referencePhoto ? "Референс" : "Загрузите референс",
      note: selectedWorkflowMode === "wrap"
        ? "Пример плёнки или фактуры"
        : isReplacementMode
          ? "Фото детали или ориентира"
          : selectedWorkflowMode === "tint"
            ? "Ориентир по затемнению"
            : "Дополнительный ориентир",
    },
  ];
  const hasCanvasSegmentation = Boolean(
    segmentationAssets?.originalUrl && segmentationAssets?.maskMapUrl
  );
  const workspaceViews = [
    { id: "photos", label: "Фото", icon: <UploadIcon /> },
    { id: "segmentation", label: "Разметка", icon: <SegmentationIcon /> },
    { id: "result", label: "Результат", icon: <ResultIcon /> },
  ];
  const hasWorkflowError = generationStatus.phase === "failed";
  const currentWorkflowMode = useMemo(
    () =>
      workflowModes.find((mode) => mode.id === selectedWorkflowMode) ||
      workflowModes.find((mode) => mode.action === actionMode) ||
      null,
    [actionMode, selectedWorkflowMode]
  );
  const currentModeLabel = currentWorkflowMode?.label || "Режим не выбран";
  const actionCode = useMemo(() => {
    if (selectedWorkflowMode === "wrap") {
      return referencePhoto ? "change_color_reference" : "change_color_palette";
    }
  
    if (selectedWorkflowMode === "parts") {
      return "parts";
    }
  
    if (selectedWorkflowMode === "tint") {
      return "tint";
    }
  
    if (selectedWorkflowMode === "blackout") {
      return "blackout";
    }
  
    if (selectedWorkflowMode === "interior") {
      return "interior";
    }
  
    if (selectedWorkflowMode === "reangle") {
      return "reangle";
    }
  
    return "";
  }, [referencePhoto, selectedWorkflowMode]);
  const modeStartTitle = currentWorkflowMode
    ? currentWorkflowMode.label
    : "Выберите режим";
  const stepItems = [
    { id: "photos", label: "Фото", state: activeView === "photos" ? "current" : sourcePhoto ? "complete" : "upcoming" },
    ...(!isTintMode
      ? [
          {
            id: "segmentation",
            label: "Разметка",
            state: hasWorkflowError ? "failed" : sourcePhoto ? "complete" : "upcoming",
          },
        ]
      : []),
    {
      id: "result",
      label: "Результат",
      state: hasWorkflowError ? "failed" : resultPreview ? "complete" : "upcoming",
    },
  ];

  function resetLocalWorkflowState() {
    setIsModesModalOpen(false);
    setIsPaintAssistOpen(false);
    setIsPaletteModalOpen(false);
    setSelectedWorkflowMode("");
    setSideTint(35);
    setWindshieldTint(null);
    setReangleView("front_3q");
    setReangleLight("auto");
    setBlackoutTarget("all");
    setActiveView("photos");
    setComparePosition(50);
  }

  useEffect(() => {
    setActiveView("photos");
  }, [selectedClient?.id]);

  useEffect(() => {
    if (referencePhoto) {
      setIsPaletteModalOpen(false);
      setIsPaintAssistOpen(false);
    }
  }, [referencePhoto]);

  useEffect(() => {
    if (resultPreview?.preview) {
      setActiveView("result");
    }
  }, [resultPreview?.preview]);

  useEffect(() => {
    onTintSettingsChange?.((current) => {
      if (
        current?.sideVlt === sideTint &&
        current?.windshieldVlt === windshieldTint
      ) {
        return current;
      }
  
      return {
        sideVlt: sideTint,
        windshieldVlt: windshieldTint,
      };
    });
  }, [sideTint, windshieldTint]);

  useEffect(() => {
  onGenerationOptionsChange?.((current) => {
    const settings = {
      ...(selectedWorkflowMode === "reangle" ? { view: reangleView, lighting: reangleLight } : {}),
      ...(selectedWorkflowMode === "blackout" ? { target: blackoutTarget } : {}),
    };

    if (
      current?.actionCode === actionCode &&
      current?.modeId === selectedWorkflowMode &&
      JSON.stringify(current?.settings || {}) === JSON.stringify(settings)
    ) {
      return current;
    }

    return {
      actionCode,
      modeId: selectedWorkflowMode,
      settings,
    };
  });
}, [actionCode, blackoutTarget, reangleLight, reangleView, selectedWorkflowMode]);

  useEffect(() => {
    if (actionMode) {
      setIsModesModalOpen(false);
      if (!currentWorkflowMode) {
        setSelectedWorkflowMode(workflowModes.find((mode) => mode.action === actionMode)?.id || "");
      }
    }
  }, [actionMode, currentWorkflowMode]);

  useEffect(() => {
    if (!actionMode) {
      resetLocalWorkflowState();
    }
  }, [actionMode]);

  useEffect(() => {
    let cancelled = false;

    async function prepareCanvasScene() {
      if (!segmentationReady || !hasCanvasSegmentation) {
        setCanvasScene(null);
        setCanvasSceneError(false);
        setHoveredSegmentId(null);
        return;
      }

      try {
        const baseImage = await loadImage(segmentationAssets.originalUrl);
        const [overlayImage, maskMapImage] = await Promise.all([
          segmentationAssets.overlayUrl ? loadImage(segmentationAssets.overlayUrl) : Promise.resolve(null),
          loadImage(segmentationAssets.maskMapUrl),
        ]);

        if (cancelled) {
          return;
        }

        const tempCanvas = document.createElement("canvas");
        tempCanvas.width = maskMapImage.width;
        tempCanvas.height = maskMapImage.height;
        const tempContext = tempCanvas.getContext("2d");
        tempContext.drawImage(maskMapImage, 0, 0);

        setCanvasScene({
          baseImage,
          overlayImage,
          maskMapData: tempContext.getImageData(0, 0, maskMapImage.width, maskMapImage.height),
          imgWidth: baseImage.width,
          imgHeight: baseImage.height,
        });
        setCanvasSceneError(false);
      } catch {
        if (!cancelled) {
          setCanvasScene(null);
          setCanvasSceneError(true);
        }
      }
    }

    prepareCanvasScene();

    return () => {
      cancelled = true;
    };
  }, [
    hasCanvasSegmentation,
    segmentationAssets.maskMapUrl,
    segmentationAssets.originalUrl,
    segmentationAssets.overlayUrl,
    segmentationReady,
  ]);

  useEffect(() => {
    if (!canvasScene || !segmentationWrapperRef.current || !segmentationMainCanvasRef.current || !segmentationOverlayCanvasRef.current) {
      return undefined;
    }

    const drawCanvas = () => {
      const wrapper = segmentationWrapperRef.current;
      const mainCanvas = segmentationMainCanvasRef.current;
      const overlayCanvas = segmentationOverlayCanvasRef.current;

      if (!wrapper || !mainCanvas || !overlayCanvas) {
        return;
      }

      const canvasWidth = Math.max(Math.round(canvasScene.imgWidth * SEGMENTATION_CANVAS_SCALE), 1);
      const canvasHeight = Math.max(Math.round(canvasScene.imgHeight * SEGMENTATION_CANVAS_SCALE), 1);

      [mainCanvas, overlayCanvas].forEach((canvas) => {
        canvas.width = canvasWidth;
        canvas.height = canvasHeight;
      });

      const mainContext = mainCanvas.getContext("2d");
      const overlayContext = overlayCanvas.getContext("2d");

      mainContext.clearRect(0, 0, canvasWidth, canvasHeight);
      overlayContext.clearRect(0, 0, canvasWidth, canvasHeight);
      mainContext.drawImage(canvasScene.baseImage, 0, 0, canvasWidth, canvasHeight);

      if (canvasScene.overlayImage) {
        overlayContext.globalAlpha = 0.46;
        overlayContext.drawImage(canvasScene.overlayImage, 0, 0, canvasWidth, canvasHeight);
        overlayContext.globalAlpha = 1;
      }

      const highlightSegment = (segmentId, alpha = 108) => {
        const tempCanvas = document.createElement("canvas");
        tempCanvas.width = canvasScene.maskMapData.width;
        tempCanvas.height = canvasScene.maskMapData.height;
        const tempContext = tempCanvas.getContext("2d");
        const imageData = tempContext.createImageData(canvasScene.maskMapData.width, canvasScene.maskMapData.height);
        const sourceData = canvasScene.maskMapData.data;
        const matchId = Number(segmentId);

        for (let index = 0; index < sourceData.length; index += 4) {
          if (sourceData[index] === matchId) {
            imageData.data[index] = 141;
            imageData.data[index + 1] = 215;
            imageData.data[index + 2] = 255;
            imageData.data[index + 3] = alpha;
          }
        }

        tempContext.putImageData(imageData, 0, 0);
        overlayContext.drawImage(tempCanvas, 0, 0, canvasWidth, canvasHeight);
      };

      if (hoveredSegmentId) {
        highlightSegment(hoveredSegmentId, 88);
      }

      selectedSegmentIds.forEach((segmentId) => {
        highlightSegment(segmentId, 138);
      });
    };

    drawCanvas();

    const resizeObserver = new ResizeObserver(() => {
      drawCanvas();
    });

    resizeObserver.observe(segmentationWrapperRef.current);
    return () => resizeObserver.disconnect();
  }, [canvasScene, hoveredSegmentId, selectedSegmentIds]);

  function getCanvasMaskIdAtPoint(clientX, clientY) {
    if (!canvasScene?.maskMapData || !segmentationOverlayCanvasRef.current) {
      return null;
    }

    const rect = segmentationOverlayCanvasRef.current.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;
    const imgX = Math.round((x / rect.width) * canvasScene.maskMapData.width);
    const imgY = Math.round((y / rect.height) * canvasScene.maskMapData.height);

    if (
      imgX < 0 ||
      imgX >= canvasScene.maskMapData.width ||
      imgY < 0 ||
      imgY >= canvasScene.maskMapData.height
    ) {
      return null;
    }

    const index = (imgY * canvasScene.maskMapData.width + imgX) * 4;
    const value = canvasScene.maskMapData.data[index];
    return value > 0 ? String(value) : null;
  }

  function handleWorkflowModeSelect(mode) {
    const nextAction = mode.action;

    if (actionMode && actionMode !== nextAction) {
      onShowWorkflowToast?.(
        "Можно выполнить только один backend action за раз. Сбросьте текущий сценарий, чтобы перейти к режиму другого типа.",
        { title: "Сценарий уже выбран", tone: "warning" }
      );
      return;
    }

    if (nextAction === "direct" && isPaletteModalOpen) {
      return;
    }

    setSelectedWorkflowMode(mode.id);

    if (mode.id === "wrap" && !selectedColor) {
      setSelectedColor(defaultFilmColor);
    }

    setIsPaletteModalOpen(false);
    setActiveView("photos");
    onActionModeChange(nextAction);
  }

  function handleUsePalette() {
    setSelectedWorkflowMode((current) => current || "wrap");
    setActiveView("photos");
    onActionModeChange("direct");
    setIsPaintAssistOpen(false);
    setIsPaletteModalOpen(true);
  }

  function handleAddReference() {
    setIsPaintAssistOpen(false);
    fileInputRef.current?.click();
  }

  function handleResetAction() {
    const hasActiveWorkflow =
      Boolean(selectedWorkflowMode) ||
      Boolean(actionMode) ||
      Boolean(resultPreview) ||
      Boolean(selectedColor) ||
      selectedFinish !== "gloss" ||
      sideTint !== 35 ||
      windshieldTint !== null ||
      reangleView !== "front_3q" ||
      reangleLight !== "auto" ||
      blackoutTarget !== "all";

    if (!hasActiveWorkflow) {
      onShowWorkflowToast?.("В текущем режиме пока нет настроек для сброса.", {
        title: "Сбрасывать нечего",
        tone: "info",
      });
      return;
    }

    resetLocalWorkflowState();
    onResetActionChoice?.();
  }

  function handleReturnToModes() {
    resetLocalWorkflowState();
    onResetActionChoice?.();
  }

  function handleGenerateClick() {
    onApplyEdit?.();
  }

  function handleModeChoice(mode) {
    setIsModesModalOpen(false);
    handleWorkflowModeSelect(mode);
  }

  function openSlotUploader(slotKey = "") {
    uploadTargetSlotRef.current = slotKey;
    fileInputRef.current?.click();
  }

  function handlePhotoDragOver(event, slotKey) {
    event.preventDefault();
    setDragOverSlot(slotKey);
  }

  function handlePhotoDragLeave(event, slotKey) {
    if (!event.currentTarget.contains(event.relatedTarget)) {
      setDragOverSlot((current) => (current === slotKey ? "" : current));
    }
  }

  function handlePhotoDrop(event, slotKey) {
    event.preventDefault();
    setDragOverSlot("");
    onUploadFiles(event.dataTransfer.files, slotKey);
  }

  return (
    <section className="workspace-body">
      {isPaintAssistOpen && (
        <Modal
          onClose={() => setIsPaintAssistOpen(false)}
          title="Требуется референс или палитра"
        >
          <div className="paint-assist-modal">
            <div className="modal-head">
              <p className="eyebrow">CarRestyle Flow</p>
              <h3>Вы не добавили референс</h3>
            </div>
            <p className="modal-note">
              Добавьте референс, чтобы точнее задать покрытие и оттенок, либо используйте встроенную палитру.
            </p>
            <div className="paint-assist-actions">
              <button className="settings-row" onClick={handleAddReference} type="button">
                Добавить референс
              </button>
              <button className="primary-button" onClick={handleUsePalette} type="button">
                Использовать палитру
              </button>
            </div>
          </div>
        </Modal>
      )}

      {isPaletteModalOpen && (
        <Modal onClose={() => setIsPaletteModalOpen(false)} title="Палитра покрытия">
          <div className="palette-modal">
            <div className="modal-head">
              <p className="eyebrow">CarRestyle Flow</p>
              <h3>Настройте цвет и покрытие</h3>
            </div>
            <p className="modal-note">
              Выберите оттенок и тип пленки для сценария перекраски. Это окно можно спокойно закрыть после выбора.
            </p>
            <div className="tool-palette tool-palette-expanded palette-modal-panel">
              <span>Палитра цвета</span>
              <div className="tool-palette-row">
                {palette.map((color) => (
                  <button
                    aria-label={`Выбрать цвет ${color.label}`}
                    className={`tool-color-swatch ${selectedColor === color.hex ? "active" : ""}`}
                    key={color.hex}
                    onClick={() => setSelectedColor(color.hex)}
                    style={{ "--swatch": color.hex }}
                    type="button"
                    title={color.label}
                  >
                    <span>{color.label}</span>
                  </button>
                ))}
              </div>
              <label className="tool-color-field">
                <span>Любой цвет</span>
                <div className="tool-color-field-control">
                  <input
                    aria-label="Выбрать любой цвет"
                    className="tool-color-input"
                    onChange={(event) => setSelectedColor(event.target.value)}
                    type="color"
                    value={selectedColor || "#7dcfff"}
                  />
                  <code>{selectedColor || "#7dcfff"}</code>
                </div>
              </label>
              <div className="tool-finish-panel">
                <span>Покрытие</span>
                <div className="tool-finish-row">
                  {wrapFinishes.map((finish) => (
                    <button
                      className={`tool-finish-chip ${selectedFinish === finish.id ? "active" : ""}`}
                      key={finish.id}
                      onClick={() => setSelectedFinish(finish.id)}
                      type="button"
                    >
                      {finish.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
            <div className="palette-modal-actions">
              <button className="primary-button" onClick={() => setIsPaletteModalOpen(false)} type="button">
                Готово
              </button>
            </div>
          </div>
        </Modal>
      )}

      <div className="tool-workbench ultra-simple-workbench">
        <div className="workflow-shell">
          <header className="workflow-topbar-shell">
            <div className="workflow-topbar-group workflow-topbar-group-left">
              {!sidebarOpen && (
                <button className="icon-button menu-button tool-workflow-menu" onClick={onSidebarOpen} type="button">
                  <span></span>
                  <span></span>
                  <span></span>
                </button>
              )}
              <button className="workflow-topbar-back" onClick={handleReturnToModes} type="button">
                <span>Режимы</span>
              </button>
              <div className="workflow-current-mode">
                <span>{actionMode ? currentModeLabel : "Старт"}</span>
              </div>
            </div>

            <div className="workflow-topbar-brand">
              <strong>CarRestyle AI</strong>
            </div>

            <div className="workflow-topbar-group workflow-topbar-group-right">
              <label className="workflow-client-picker">
                <span>Клиент</span>
                <select
                  onChange={(event) => onSelectClient?.(event.target.value)}
                  value={selectedClient?.id || ""}
                >
                  <option value="">Клиент не выбран</option>
                  {filteredManagers.map((manager) => (
                    <option key={manager.id} value={manager.id}>
                      {buildClientName(manager)}
                    </option>
                  ))}
                </select>
              </label>
              <button className="workflow-client-add" onClick={onAddManager} type="button">
                +
              </button>
              <div className={`metric-pill ${remainingGenerations === 0 ? "danger" : remainingGenerations <= 5 ? "warning" : ""}`}>
                <span>Генерации</span>
                <strong>{remainingGenerations}</strong>
              </div>
              <span className={`tool-state-chip ${generationStatus.isRunning ? "processing" : ""}`}>
                {generationStatus.label}
              </span>
            </div>
          </header>

          <div className={`workflow-editor-shell ${!actionMode ? "mode-start" : ""}`}>
            {!!actionMode && (
            <aside className="workflow-left-rail">
              <section className="workflow-rail-panel workflow-context-panel">
                <div className="workflow-context-section">
                  <p className="eyebrow">Клиент</p>
                  <div className="workflow-client-row">
                    <h3>{buildClientName(selectedClient)}</h3>
                    <button className="workflow-link-button workflow-open-history" onClick={onOpenHistoryPage} type="button">
                      <HistoryIcon />
                      <span>История</span>
                    </button>
                  </div>
                </div>

                <div className="workflow-context-section">
                  <div className="workflow-panel-head">
                    <h3>Файлы сценария</h3>
                  </div>
                  <div className="workflow-asset-list workflow-asset-list-compact">
                  {workflowFileSlots.map((slot) => (
                    <article className={`workflow-asset-card ${slot.file ? "has-file" : ""}`} key={slot.key}>
                      <div className="workflow-asset-meta">
                        <span>{slot.label}</span>
                        <strong>{slot.file ? slot.file.name : "Не загружен"}</strong>
                      </div>
                      {slot.file && (
                        <button
                          aria-label={`Удалить ${slot.file.name}`}
                          className="workflow-asset-remove"
                          onClick={() => onRemoveUploadedFile(slot.file.id)}
                          type="button"
                        >
                          <CloseIcon />
                        </button>
                      )}
                    </article>
                  ))}
                  </div>
                </div>
              </section>

              <section className="workflow-rail-panel">
                <div className="workflow-panel-head">
                  <h3>{currentModeLabel}</h3>
                  {!!actionMode && (
                    <button
                      aria-label="Сбросить выбранное действие"
                      className="icon-button workflow-reset-button"
                      onClick={handleResetAction}
                      type="button"
                    >
                      <ResetIcon />
                    </button>
                  )}
                </div>

                  <button className="workflow-link-button" onClick={handleReturnToModes} type="button">
                  Сменить режим
                </button>

                {selectedWorkflowMode === "parts" && (
                  <button className="workflow-link-button" onClick={onSelectAllSegments} type="button">
                    Выбрать все детали
                  </button>
                )}

                {isFilmMode && (
                  <div className="workflow-settings-summary workflow-mode-settings">
                    <div className="workflow-settings-head">
                      <span className="workflow-settings-label">Плёнка</span>
                      <button
                        aria-label="Расширенная палитра"
                        className="workflow-icon-button"
                        onClick={() => setIsPaletteModalOpen(true)}
                        type="button"
                      >
                        <PaletteIcon />
                      </button>
                    </div>
                    <div className="tool-palette-row workflow-palette-row">
                      {palette.map((color) => (
                        <button
                          aria-label={`Выбрать цвет ${color.label}`}
                          className={`tool-color-swatch ${selectedColor === color.hex ? "active" : ""}`}
                          key={color.hex}
                          onClick={() => setSelectedColor(color.hex)}
                          style={{ "--swatch": color.hex }}
                          type="button"
                          title={color.label}
                        >
                          <span>{color.label}</span>
                        </button>
                      ))}
                    </div>
                    <div className="workflow-settings-row">
                      <span className="workflow-settings-chip">
                        <span aria-hidden="true" className="tool-action-summary-swatch" style={{ "--swatch": selectedColor || defaultFilmColor }}></span>
                        <strong>{selectedColor || defaultFilmColor}</strong>
                      </span>
                    </div>
                    <div className="workflow-option-grid finish-option-grid">
                      {wrapFinishes.map((finish) => (
                        <button
                          className={`workflow-option-tile finish-option-tile ${selectedFinish === finish.id ? "active" : ""}`}
                          key={finish.id}
                          onClick={() => setSelectedFinish(finish.id)}
                          type="button"
                        >
                          <span className="workflow-option-icon">
                            <WorkflowIcon name={finish.icon} />
                          </span>
                          <strong>{finish.label}</strong>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {isTintMode && (
                  <div className="workflow-settings-summary workflow-mode-settings">
                    <span className="workflow-settings-label">Тонировка</span>
                    <div className="workflow-option-group">
                      <span className="workflow-option-title">Боковые стекла</span>
                      <div className="workflow-option-grid tint-option-grid">
                        {sideTintOptions.map((option) => (
                          <button
                            className={`workflow-option-tile tint-option-tile ${sideTint === option.value ? "active" : ""}`}
                            key={option.value}
                            onClick={() => setSideTint(option.value)}
                            type="button"
                          >
                            <span className="tint-preview" style={{ "--tint-alpha": `${1 - option.value / 100}` }}></span>
                            <strong>{option.label}</strong>
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="workflow-option-group">
                      <span className="workflow-option-title">Лобовое стекло</span>
                      <div className="workflow-option-grid tint-option-grid">
                        {windshieldTintOptions.map((option) => (
                          <button
                            className={`workflow-option-tile tint-option-tile ${windshieldTint === option.value ? "active" : ""}`}
                            key={option.value}
                            onClick={() => setWindshieldTint(option.value)}
                            type="button"
                          >
                            <span className="tint-preview" style={{ "--tint-alpha": `${1 - option.value / 100}` }}></span>
                            <strong>{option.label}</strong>
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {selectedWorkflowMode === "reangle" && (
                  <div className="workflow-settings-summary workflow-mode-settings">
                    <span className="workflow-settings-label">Ракурс / свет</span>
                    <div className="workflow-option-group">
                      <span className="workflow-option-title">Смена ракурса</span>
                      <div className="workflow-option-grid reangle-option-grid">
                        {reangleViewOptions.map((option) => (
                          <button className={`workflow-option-tile ${reangleView === option.id ? "active" : ""}`} key={option.id} onClick={() => setReangleView(option.id)} type="button">
                            <span className="workflow-option-icon">
                              <WorkflowIcon name={option.icon} />
                            </span>
                            <strong>{option.label}</strong>
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="workflow-option-group">
                      <span className="workflow-option-title">Освещение</span>
                      <div className="workflow-option-grid reangle-option-grid">
                        {reangleLightOptions.map((option) => (
                          <button className={`workflow-option-tile ${reangleLight === option.id ? "active" : ""}`} key={option.id} onClick={() => setReangleLight(option.id)} type="button">
                            <span className="workflow-option-icon">
                              <WorkflowIcon name={option.icon} />
                            </span>
                            <strong>{option.label}</strong>
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {selectedWorkflowMode === "blackout" && (
                  <div className="workflow-settings-summary workflow-mode-settings">
                    <span className="workflow-settings-label">Антихром</span>
                    <div className="workflow-option-grid">
                      {blackoutTargetOptions.map((option) => (
                        <button className={`workflow-option-tile ${blackoutTarget === option.id ? "active" : ""}`} key={option.id} onClick={() => setBlackoutTarget(option.id)} type="button">
                          <span className="workflow-option-icon">
                            <WorkflowIcon name={option.icon} />
                          </span>
                          <strong>{option.label}</strong>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {selectedWorkflowMode === "interior" && (
                  <div className="workflow-settings-summary workflow-mode-settings">
                    <span className="workflow-settings-label">Салон</span>
                    <div className="workflow-option-group">
                      <span className="workflow-option-title">Элемент</span>
                      <div className="workflow-option-grid">
                        {interiorElementOptions.map((option) => (
                          <button className={`workflow-option-tile ${interiorSettings.element === option.id ? "active" : ""}`} key={option.id} onClick={() => onInteriorSettingsChange?.((current) => ({ ...current, element: option.id }))} type="button">
                            <span className="workflow-option-icon">
                              <WorkflowIcon name={option.icon} />
                            </span>
                            <strong>{option.label}</strong>
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="workflow-option-group">
                      <span className="workflow-option-title">Материал</span>
                      <div className="workflow-option-grid">
                        {interiorMaterialOptions.map((option) => (
                          <button className={`workflow-option-tile ${interiorSettings.material === option.id ? "active" : ""}`} key={option.id} onClick={() => onInteriorSettingsChange?.((current) => ({ ...current, material: option.id }))} type="button">
                            <span className="workflow-option-icon">
                              <WorkflowIcon name={option.icon} />
                            </span>
                            <strong>{option.label}</strong>
                          </button>
                        ))}
                      </div>
                    </div>
                    <label className="workflow-color-control">
                      <span>Цвет</span>
                      <input onChange={(event) => onInteriorSettingsChange?.((current) => ({ ...current, colorHex: event.target.value }))} type="color" value={interiorSettings.colorHex} />
                      <strong>{interiorSettings.colorHex}</strong>
                    </label>
                    <div className="workflow-option-group">
                      <span className="workflow-option-title">Цвет строчки</span>
                      <div className="workflow-stitch-grid">
                        {interiorStitchColorOptions.map((option) => (
                          <button
                            className={`workflow-stitch-chip ${interiorSettings.stitchColor === option.id ? "active" : ""}`}
                            key={option.id}
                            onClick={() => onInteriorSettingsChange?.((current) => ({ ...current, stitchColor: option.id }))}
                            type="button"
                          >
                            <span style={{ "--stitch-color": option.color }}></span>
                            <strong>{option.label}</strong>
                          </button>
                        ))}
                      </div>
                    </div>
                    {interiorSettings.element === "all" && (
                      <div className="workflow-option-group">
                        <span className="workflow-option-title">Дополнительно перекрасить</span>
                        <div className="workflow-extra-parts">
                          {interiorExtraPartOptions.map((option) => (
                            <button
                              className={`workflow-extra-toggle ${interiorSettings[option.id] ? "active" : ""}`}
                              key={option.id}
                              onClick={() => onInteriorSettingsChange?.((current) => ({ ...current, [option.id]: !current?.[option.id] }))}
                              type="button"
                            >
                              <span className="workflow-extra-track">
                                <span className="workflow-extra-thumb"></span>
                              </span>
                              <strong>{option.label}</strong>
                              <em>{interiorSettings[option.id] ? "Перекрасить" : "Оригинал"}</em>
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {selectedWorkflowMode === "parts" && !!selectedSegments.length && (
                  <details className="workflow-selected-block" open>
                    <summary className="workflow-selected-summary">
                      <span className="workflow-settings-label">{`Выбрано ${selectedSegments.length} дет.`}</span>
                      <span className="workflow-selected-summary-icon">⌄</span>
                    </summary>
                    <div className="selected-segments-list selected-segments-inline">
                      {visibleSelectedSegments.map((segment) => (
                        <article className="selected-segment-chip" key={segment.id}>
                          <strong>{segment.label}</strong>
                        </article>
                      ))}
                      {!!hiddenSelectedSegmentsCount && (
                        <article className="selected-segment-chip selected-segment-chip-muted">
                          <strong>+{hiddenSelectedSegmentsCount}</strong>
                        </article>
                      )}
                    </div>
                  </details>
                )}

                {activeView === "result" && resultPreview && (
                  <div className="workflow-result-actions">
                    <button className="workflow-action-button" onClick={onDownloadResult} type="button">
                      <DownloadIcon />
                      <span>Скачать</span>
                    </button>
                    <button className="workflow-action-button" onClick={onShareResult} type="button">
                      <ShareIcon />
                      <span>Поделиться</span>
                    </button>
                  </div>
                )}

                <button
                  className="workflow-action-button workflow-action-button-primary"
                  disabled={!canApplyEdit || generationStatus.isRunning}
                  onClick={handleGenerateClick}
                  type="button"
                >
                  {generationStatus.isRunning ? "Генерируем..." : currentWorkflowMode?.cta || "Запустить генерацию"}
                </button>
              </section>

              {activeView === "segmentation" && (
                <section className="workflow-rail-panel">
                  <h3>Обнаруженные детали</h3>
                  <div className="workflow-segments-list">
                    {overlaySegments.length ? (
                      overlaySegments.map((segment, index) => {
                        const isSelected = selectedSegmentIds.includes(segment.id);
                        return (
                          <button
                            className={`workflow-segment-item ${isSelected ? "selected" : ""}`}
                            key={segment.id}
                            onClick={() => onToggleSegment(segment.id)}
                            type="button"
                          >
                            <span
                              className="workflow-segment-dot"
                              style={{ "--segment-color": `hsl(${(index * 41) % 360} 75% 55%)` }}
                            ></span>
                            <span className="workflow-segment-label">{segment.label}</span>
                            <span className="workflow-segment-area">{segment.area ? `${Math.round(segment.area / 1000)}K` : "—"}</span>
                          </button>
                        );
                      })
                    ) : (
                      <div className="workflow-panel-empty">После сегментации здесь появятся детали автомобиля.</div>
                    )}
                  </div>
                </section>
              )}
            </aside>
            )}

            <div className={`workflow-center-column ${!actionMode ? "mode-start" : ""}`}>
              <section className="workflow-stage-panel">
                {!actionMode && (
                  <section className="workflow-mode-start workflow-stage-screen">
                    <div className="workflow-mode-start-head">
                      <h1>{modeStartTitle}</h1>
                      <p>Выберите задачу, добавьте фото и запустите сценарий без лишних шагов.</p>
                    </div>
                    <div className="workflow-mode-start-grid">
                      {workflowModes.map((mode, index) => (
                        <button
                          className={`workflow-mode-start-card ${selectedWorkflowMode === mode.id ? "active" : ""}`}
                          key={mode.id}
                          onClick={() => handleWorkflowModeSelect(mode)}
                          type="button"
                        >
                          <span className="workflow-mode-start-meta">
                            <span className="workflow-mode-start-icon">
                              <WorkflowIcon name={mode.icon} />
                            </span>
                            <span className="workflow-mode-start-index">{String(index + 1).padStart(2, "0")}</span>
                          </span>
                          <strong>{mode.label}</strong>
                          <small>{mode.summary}</small>
                        </button>
                      ))}
                    </div>
                  </section>
                )}

                {!!actionMode && activeView === "photos" && (
                  <section className="workflow-upload-shell workflow-stage-screen">
                    <div className="workflow-upload-grid">
                      {workflowFileSlots.map((slot) => (
                        <button
                          className={`workflow-upload-card workflow-upload-drop-card ${slot.file ? "filled" : "empty"} ${dragOverSlot === slot.key ? "dragover" : ""}`}
                          key={`${slot.key}-preview`}
                          onClick={() => openSlotUploader(slot.key)}
                          onDragLeave={(event) => handlePhotoDragLeave(event, slot.key)}
                          onDragOver={(event) => handlePhotoDragOver(event, slot.key)}
                          onDrop={(event) => handlePhotoDrop(event, slot.key)}
                          type="button"
                        >
                          {slot.file ? (
                            <div className="workflow-upload-media">
                              <img alt={slot.file.name} src={slot.file.preview} />
                              <span className="workflow-upload-badge">{slot.label}</span>
                              <span className="workflow-upload-change">
                                <UploadIcon />
                              </span>
                            </div>
                          ) : (
                            <div className="workflow-upload-empty">
                              <span className="workflow-upload-empty-icon">
                                <UploadIcon />
                              </span>
                              <strong>{slot.title}</strong>
                              <span>{slot.note}</span>
                            </div>
                          )}
                        </button>
                      ))}
                    </div>
                  </section>
                )}

                {!!actionMode && activeView === "segmentation" && (
                  <div className={`segmentation-stage workflow-segmentation-stage workflow-stage-screen ${segmentationReady ? "ready" : ""}`}>
                    {sourcePhoto ? (
                      hasCanvasSegmentation && segmentationReady && canvasScene ? (
                        <div className="segmentation-canvas-shell" ref={segmentationWrapperRef}>
                          <canvas className="segmentation-canvas-layer" ref={segmentationMainCanvasRef}></canvas>
                          <canvas
                            className="segmentation-canvas-layer segmentation-canvas-overlay"
                            onClick={(event) => {
                              const maskId = getCanvasMaskIdAtPoint(event.clientX, event.clientY);
                              if (maskId) {
                                onToggleSegment(maskId);
                              }
                            }}
                            onMouseLeave={() => setHoveredSegmentId(null)}
                            onMouseMove={(event) => {
                              const maskId = getCanvasMaskIdAtPoint(event.clientX, event.clientY);
                              setHoveredSegmentId(maskId);
                            }}
                            ref={segmentationOverlayCanvasRef}
                          ></canvas>
                        </div>
                      ) : hasCanvasSegmentation && segmentationReady && canvasSceneError ? (
                        <div className="segmentation-placeholder">
                          <SegmentationIcon />
                          <strong>Не удалось загрузить данные сегментации</strong>
                          <p>Проверьте original_url, overlay_url и mask_map_url, которые вернул backend.</p>
                        </div>
                      ) : hasCanvasSegmentation && segmentationReady ? (
                        <div className="segmentation-placeholder">
                          <SegmentationIcon />
                          <strong>Подготавливаем интерактивную разметку</strong>
                          <p>Загружаем original, overlay и mask map от backend.</p>
                        </div>
                      ) : (
                        <img alt={sourcePhoto.name} className="segmentation-image" src={sourcePhoto.preview} />
                      )
                    ) : (
                      <div className="segmentation-placeholder">
                        <UploadIcon />
                        <strong>Сначала добавьте фото автомобиля</strong>
                        <p>После загрузки исходника здесь появится холст для разметки.</p>
                      </div>
                    )}

                    {sourcePhoto && segmentationReady && !hasCanvasSegmentation && (
                      <div className="segmentation-placeholder">
                        <SegmentationIcon />
                        <strong>Сервер не вернул данные для интерактивной разметки</strong>
                        <p>Для выбора деталей backend должен вернуть original_url, overlay_url и mask_map_url.</p>
                      </div>
                    )}

                    {sourcePhoto && !segmentationReady && (
                      <div className="segmentation-placeholder">
                        <SegmentationIcon />
                        <strong>Холст готов к разметке</strong>
                        <p>Отправьте фото на сегментацию, чтобы получить кликабельные детали автомобиля.</p>
                      </div>
                    )}
                  </div>
                )}

                {!!actionMode && activeView === "result" && (
                  resultPreview ? (
                    <div className="workflow-result-shell workflow-stage-screen">
                      <BeforeAfterCanvas
                        beforeUrl={resultPreview.beforePreview || sourcePhoto?.preview || resultPreview.preview}
                        afterUrl={resultPreview.preview}
                        position={comparePosition}
                        onPositionChange={setComparePosition}
                      />
                    </div>
                  ) : (
                    <div className="panel-empty-state compact-empty workflow-stage-screen">
                      <h3>Результат пока не сформирован</h3>
                      <p>После отправки запроса здесь появится актуальный результат по выбранному клиенту.</p>
                    </div>
                  )
                )}

                {generationStatus.isRunning && (
                  <div className="workflow-processing-overlay" aria-live="polite">
                    <div className="workflow-processing-card">
                      <span className="workflow-processing-ring" style={{ "--progress": `${generationStatus.progress || 64}%` }}></span>
                      <strong>{generationStatus.label || "AI в обработке"}</strong>
                      <span>{currentModeLabel} · ожидаем ответ backend</span>
                    </div>
                  </div>
                )}

                {!!actionMode && (
                  <div className="workflow-stage-status" aria-label="Статусы workflow">
                    {stepItems.map((step) => (
                      <span className={`workflow-status-step ${step.state}`} key={step.id}>
                        <span className="workflow-header-step-dot" aria-hidden="true"></span>
                        <strong>{step.label}</strong>
                      </span>
                    ))}
                  </div>
                )}

              </section>
            </div>
          </div>

          <input
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            hidden
            multiple
            onChange={(event) => {
              onUploadFiles(event.target.files, uploadTargetSlotRef.current);
              uploadTargetSlotRef.current = "";
              event.target.value = "";
            }}
            ref={fileInputRef}
            type="file"
          />
        </div>
      </div>
    </section>
  );
}
