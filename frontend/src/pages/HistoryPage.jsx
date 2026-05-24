import { useState } from "react";
import BeforeAfterCanvas from "../components/BeforeAfterCanvas";

function HistoryIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M3.3 9a5.7 5.7 0 1 0 1.7-4.1M3.3 3.8v2.9h2.9M9 5.4V9l2.2 1.6" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.3" />
    </svg>
  );
}

function EyeIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M2.7 9s2.1-3.8 6.3-3.8S15.3 9 15.3 9s-2.1 3.8-6.3 3.8S2.7 9 2.7 9Z" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.35" />
      <path d="M9 10.9A1.9 1.9 0 1 0 9 7.1a1.9 1.9 0 0 0 0 3.8Z" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.35" />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M9 3.5v7M5.9 7.9 9 11l3.1-3.1M3.8 14.2h10.4" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.35" />
    </svg>
  );
}

function ShareIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 18 18">
      <path d="M11.8 5.3 6.6 8.1M6.6 9.9l5.2 2.8" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="1.35" />
      <path d="M4.8 10.8a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6ZM13.2 6.1a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6ZM13.2 15.5a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6Z" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.35" />
    </svg>
  );
}

function resolveHistoryModeLabel(item) {
  if (item?.modeLabel) {
    return item.modeLabel;
  }

  const labels = {
    film: "Плёнка / цвет",
    rims: "Покраска дисков",
    parts: "Замена деталей",
    wheels: "Замена колёс",
    tint: "Тонировка",
    blackout: "Антихром",
    interior: "Салон",
    reangle: "Ракурс / свет",
    enhance: "Качество",
  };

  return labels[item?.modeId || item?.mode_id || item?.params?.modeId || item?.params?.mode_id] || "Результат";
}

export default function HistoryPage({
  onBack,
  onDownloadHistoryItem,
  onShareHistoryItem,
  selectedClient,
  selectedClientHistory,
}) {
  const [previewItem, setPreviewItem] = useState(null);
  const [comparePosition, setComparePosition] = useState(50);
  const previewUrl = previewItem?.resultUrl || previewItem?.thumbnailUrl || "";
  const beforePreviewUrl =
    previewItem?.beforePreview ||
    previewItem?.sourcePhotoUrl ||
    previewItem?.source_photo_url ||
    previewItem?.photoUrls?.[0] ||
    "";
  const previewReferenceUrl =
    previewItem?.referenceUrl ||
    previewItem?.reference_url ||
    previewItem?.params?.referenceUrl ||
    previewItem?.params?.reference_url ||
    "";
  const canComparePreview = Boolean(beforePreviewUrl && previewUrl && beforePreviewUrl !== previewUrl);

  return (
    <main className="history-page">
      <div className="history-page-topbar">
        <button className="workflow-topbar-back" onClick={onBack} type="button">
          <span>Назад в workflow</span>
        </button>
        <div className="history-page-brand">
          <HistoryIcon />
          <h1>История генераций</h1>
        </div>
        <div className="history-page-client">
          {selectedClient ? `${selectedClient.name || ""} ${selectedClient.lastName || ""}`.trim() : "Клиент не выбран"}
        </div>
      </div>

      {!selectedClientHistory.length && (
        <section className="history-page-empty glass-card">
          <h3>История пока пуста</h3>
          <p>После первой успешной генерации здесь появятся результаты и быстрые действия.</p>
        </section>
      )}

      {!!selectedClientHistory.length && (
        <section className="history-page-grid">
          {selectedClientHistory.map((item, index) => {
            const previewUrl = item.resultUrl || item.thumbnailUrl || "";
            const itemBeforeUrl =
              item.beforePreview ||
              item.sourcePhotoUrl ||
              item.source_photo_url ||
              item.photoUrls?.[0] ||
              "";
            const canCompareItem = Boolean(itemBeforeUrl && previewUrl && itemBeforeUrl !== previewUrl);
            const modeLabel = resolveHistoryModeLabel(item);
            const referenceUrl =
              item.referenceUrl ||
              item.reference_url ||
              item.params?.referenceUrl ||
              item.params?.reference_url ||
              "";
            const referenceLabel =
              item.referenceLabel ||
              item.reference_label ||
              item.params?.referenceLabel ||
              item.params?.reference_label ||
              "Референс";
            return (
              <article className="history-page-card glass-card" key={item.id}>
                <div className="history-page-card-media">
                  {canCompareItem ? (
                    <BeforeAfterCanvas
                      beforeUrl={itemBeforeUrl}
                      afterUrl={previewUrl}
                      position={50}
                      onPositionChange={() => {}}
                    />
                  ) : previewUrl ? (
                    <img alt="История генерации" src={previewUrl} />
                  ) : (
                    <div className="history-preview-empty">Нет превью</div>
                  )}
                  {referenceUrl && (
                    <div className="history-reference-thumb" aria-label={referenceLabel}>
                      <img alt={referenceLabel} src={referenceUrl} />
                      <span>REF</span>
                    </div>
                  )}
                </div>
                <div className="history-page-card-copy">
                  <div className="history-page-card-meta">
                    <span className="history-page-card-index">{String(index + 1).padStart(2, "0")}</span>
                    <span className={`history-status-badge ${item.status}`}>{item.status}</span>
                  </div>
                  <strong className="history-page-card-mode">{modeLabel}</strong>
                  <p>{item.createdAt ? new Date(item.createdAt).toLocaleString("ru-RU") : "Дата не указана"}</p>
                </div>
                <div className="history-page-card-actions">
                  <button className="history-action-button" onClick={() => setPreviewItem(item)} type="button">
                    <EyeIcon />
                    <span>Просмотр</span>
                  </button>
                  <button className="history-action-button" onClick={() => onDownloadHistoryItem(item)} type="button">
                    <DownloadIcon />
                    <span>Скачать</span>
                  </button>
                  <button className="history-action-button primary" onClick={() => onShareHistoryItem(item)} type="button">
                    <ShareIcon />
                    <span>Поделиться</span>
                  </button>
                </div>
              </article>
            );
          })}
        </section>
      )}

      {previewItem && (
        <div className="history-preview-modal" role="dialog" aria-modal="true" aria-label="Просмотр результата">
          <button className="history-preview-backdrop" onClick={() => setPreviewItem(null)} type="button"></button>
          <section className="history-preview-dialog glass-card">
            <div className="history-preview-dialog-head">
              <strong>{resolveHistoryModeLabel(previewItem)}</strong>
              <button className="workflow-link-button" onClick={() => setPreviewItem(null)} type="button">
                Закрыть
              </button>
            </div>
            <div className="history-preview-dialog-media">
              {canComparePreview ? (
                <BeforeAfterCanvas
                  beforeUrl={beforePreviewUrl}
                  afterUrl={previewUrl}
                  position={comparePosition}
                  onPositionChange={setComparePosition}
                />
              ) : previewUrl ? (
                <img alt="Результат генерации" src={previewUrl} />
              ) : (
                <div className="history-preview-empty">Нет превью</div>
              )}
              {previewReferenceUrl && (
                <div className="history-reference-thumb history-reference-thumb-large">
                  <img alt={previewItem.referenceLabel || previewItem.params?.referenceLabel || "Референс"} src={previewReferenceUrl} />
                  <span>REF</span>
                </div>
              )}
            </div>
            <div className="history-page-card-actions">
              <button className="history-action-button" onClick={() => onDownloadHistoryItem(previewItem)} type="button">
                <DownloadIcon />
                <span>Скачать</span>
              </button>
              <button className="history-action-button primary" onClick={() => onShareHistoryItem(previewItem)} type="button">
                <ShareIcon />
                <span>Поделиться</span>
              </button>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}
