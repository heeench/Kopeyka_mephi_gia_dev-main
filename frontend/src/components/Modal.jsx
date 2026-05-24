import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

function CloseIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path
        d="M4 4l8 8M12 4l-8 8"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.4"
      />
    </svg>
  );
}

export default function Modal({
  children,
  closeButtonOutside = false,
  onClose,
  title,
  variant = "default",
}) {
  const [portalTarget, setPortalTarget] = useState(null);

  useEffect(() => {
    const handleEsc = (event) => {
      if (event.key === "Escape") {
        onClose();
      }
    };

    setPortalTarget(document.body);
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [onClose]);

  if (!portalTarget) {
    return null;
  }

  const variantClass =
    variant === "default" ? "" : `modal-card-${variant}`;

  return createPortal(
    <div className="modal-overlay" onClick={onClose} role="presentation">
      <div
        aria-modal="true"
        className={`modal-card glass-card ${variantClass} ${
          closeButtonOutside ? "modal-card-close-outside" : ""
        }`}
        onClick={(event) => event.stopPropagation()}
        role="dialog"
        aria-label={title}
      >
        <button
          aria-label="Закрыть окно"
          className={`modal-close-button ${closeButtonOutside ? "outside" : ""}`}
          onClick={onClose}
          type="button"
        >
          <CloseIcon />
        </button>
        {children}
      </div>
    </div>,
    portalTarget
  );
}
