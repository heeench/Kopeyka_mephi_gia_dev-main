import { useEffect, useMemo, useState } from "react";
import FloatingNotice from "./FloatingNotice";

function formatTimer(ms) {
  const totalSeconds = Math.max(0, Math.ceil(ms / 1000));
  const minutes = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const seconds = String(totalSeconds % 60).padStart(2, "0");
  return `${minutes}:${seconds}`;
}

export default function EmailVerificationModal({
  email,
  expiresInSeconds = 900,
  isOpen,
  onClose,
  onConfirm,
  onResend,
}) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [expiresAt, setExpiresAt] = useState(null);
  const [timeLeft, setTimeLeft] = useState(0);

  useEffect(() => {
    if (!isOpen) {
      return;
    }

    const ttlMs = Math.max(0, expiresInSeconds) * 1000;
    setCode("");
    setError("");
    setNotice("");
    setExpiresAt(Date.now() + ttlMs);
    setTimeLeft(ttlMs);
  }, [expiresInSeconds, isOpen, email]);

  useEffect(() => {
    if (!expiresAt || !isOpen) {
      return undefined;
    }

    const timerId = window.setInterval(() => {
      setTimeLeft(Math.max(0, expiresAt - Date.now()));
    }, 1000);

    return () => window.clearInterval(timerId);
  }, [expiresAt, isOpen]);

  const canResend = useMemo(() => timeLeft <= 0 && !busy, [busy, timeLeft]);

  if (!isOpen) {
    return null;
  }

  async function handleResend() {
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const response = await onResend?.(email);
      const ttlMs = (response.expiresInSeconds || 900) * 1000;
      setExpiresAt(Date.now() + ttlMs);
      setTimeLeft(ttlMs);
      setNotice("Новый код отправлен на email.");
      setCode("");
    } catch (requestError) {
      setError(requestError.message || "Не удалось отправить код повторно.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");

    try {
      await onConfirm?.({ email, code });
    } catch (confirmError) {
      setError(
        confirmError.message ||
          "Не удалось подтвердить email. Запросите новый код и повторите попытку."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="email-verification-title">
      <section className="modal-card glass-card verification-modal">
        <FloatingNotice
          autoCloseMs={3000}
          message={error}
          onClose={() => setError("")}
          title="Подтверждение email"
        />

        <div className="verification-head">
          <p className="eyebrow">Подтверждение регистрации</p>
          <h2 id="email-verification-title">Подтвердите email</h2>
          <p>
            Мы отправили код на <strong>{email}</strong>. После подтверждения откроется рабочее пространство.
          </p>
        </div>

        <div className="verification-status-row">
          <span className="verification-status-chip">Verification pending</span>
          <span className="verification-timer">Код активен: {formatTimer(timeLeft)}</span>
        </div>

        <form className="auth-form verification-form" onSubmit={handleSubmit}>
          <label>
            <span>Email</span>
            <input disabled type="email" value={email} />
          </label>

          <label>
            <span>Код подтверждения</span>
            <input
              inputMode="numeric"
              maxLength="6"
              onChange={(event) => setCode(event.target.value)}
              placeholder="Введите код из письма"
              required
              type="text"
              value={code}
            />
          </label>

          {notice && <p className="form-success">{notice}</p>}

          <div className="verification-actions">
            <button className="secondary-button" onClick={onClose} type="button">
              Позже
            </button>
            <button className="primary-button" disabled={busy} type="submit">
              {busy ? "Проверяем..." : "Подтвердить email"}
            </button>
          </div>
        </form>

        <div className="verification-footer">
          <button
            className="inline-button"
            disabled={!canResend}
            onClick={handleResend}
            type="button"
          >
            Отправить код снова
          </button>
          <span>Старый код автоматически перестает работать.</span>
        </div>
      </section>
    </div>
  );
}
