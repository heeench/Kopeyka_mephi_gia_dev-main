import { useEffect } from "react";

function ErrorIcon() {
  return (
    <svg aria-hidden="true" className="floating-notice-icon" viewBox="0 0 20 20">
      <path
        d="M10 3.2 17 15.8H3L10 3.2Z"
        fill="none"
        stroke="currentColor"
        strokeLinejoin="round"
        strokeWidth="1.4"
      />
      <path
        d="M10 7.4v4.6M10 14.8h.01"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.4"
      />
    </svg>
  );
}

function getToneMeta(tone) {
  if (tone === "info") {
    return {
      label: "Инфо",
      icon: (
        <svg aria-hidden="true" className="floating-notice-icon" viewBox="0 0 20 20">
          <circle cx="10" cy="10" r="6.8" fill="none" stroke="currentColor" strokeWidth="1.4" />
          <path d="M10 8.6v4.2M10 6.1h.01" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="1.5" />
        </svg>
      ),
    };
  }

  if (tone === "success") {
    return {
      label: "Успешно",
      icon: (
        <svg aria-hidden="true" className="floating-notice-icon" viewBox="0 0 20 20">
          <path
            d="M4.4 10.4 8 14l7.6-8"
            fill="none"
            stroke="currentColor"
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth="1.6"
          />
        </svg>
      ),
    };
  }

  if (tone === "warning") {
    return {
      label: "Внимание",
      icon: <ErrorIcon />,
    };
  }

  return {
    label: "Ошибка",
    icon: <ErrorIcon />,
  };
}

export default function FloatingNotice({
  autoCloseMs = 3000,
  message,
  onClose,
  title = "Ошибка",
  tone = "error",
}) {
  useEffect(() => {
    if (!message || !onClose || !autoCloseMs) {
      return undefined;
    }

    const timeoutId = window.setTimeout(onClose, autoCloseMs);
    return () => window.clearTimeout(timeoutId);
  }, [autoCloseMs, message, onClose]);

  if (!message) {
    return null;
  }

  const toneMeta = getToneMeta(tone);

  return (
    <div className={`floating-notice ${tone}`} role="alert" style={{ "--notice-duration": `${autoCloseMs}ms` }}>
      <div className="floating-notice-mark">
        {toneMeta.icon}
      </div>
      <div className="floating-notice-copy">
        <span className="floating-notice-label">{toneMeta.label}</span>
        <strong>{title}</strong>
        <p>{message}</p>
      </div>
      <button
        aria-label="Закрыть уведомление"
        className="floating-notice-close"
        onClick={onClose}
        type="button"
      >
        <span></span>
        <span></span>
      </button>
      <span className="floating-notice-bar"></span>
    </div>
  );
}
