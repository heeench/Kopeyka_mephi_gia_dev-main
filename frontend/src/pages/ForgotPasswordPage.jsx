import { useEffect, useMemo, useState } from "react";
import FloatingNotice from "../components/FloatingNotice";
import {
  completePasswordReset,
  requestPasswordReset,
  verifyPasswordResetCode,
} from "../services/authService";

function formatTimer(ms) {
  const totalSeconds = Math.max(0, Math.ceil(ms / 1000));
  const minutes = String(Math.floor(totalSeconds / 60)).padStart(2, "0");
  const seconds = String(totalSeconds % 60).padStart(2, "0");
  return `${minutes}:${seconds}`;
}

function EyeIcon({ open }) {
  return (
    <svg aria-hidden="true" className="password-eye-icon" viewBox="0 0 16 16">
      <path
        d="M1.8 8s2.2-3.6 6.2-3.6S14.2 8 14.2 8s-2.2 3.6-6.2 3.6S1.8 8 1.8 8Z"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.2"
      />
      <circle cx="8" cy="8" r="1.9" fill="none" stroke="currentColor" strokeWidth="1.2" />
      {!open && <path d="M3 13 13 3" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="1.2" />}
    </svg>
  );
}

export default function ForgotPasswordPage({ onBackToSignIn }) {
  const [step, setStep] = useState(1);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [passwords, setPasswords] = useState({ password: "", confirmPassword: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [demoCode, setDemoCode] = useState("");
  const [expiresAt, setExpiresAt] = useState(null);
  const [timeLeft, setTimeLeft] = useState(0);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  useEffect(() => {
    if (!expiresAt) {
      return undefined;
    }

    const intervalId = window.setInterval(() => {
      setTimeLeft(Math.max(0, expiresAt - Date.now()));
    }, 1000);

    return () => window.clearInterval(intervalId);
  }, [expiresAt]);

  const canResend = useMemo(() => timeLeft <= 0 && step >= 2, [step, timeLeft]);

  async function handleRequestCode(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const response = await requestPasswordReset({ email });
      const ttlMs = (response.expiresInSeconds || 0) * 1000;
      setDemoCode(response.debugCode || "");
      setExpiresAt(Date.now() + ttlMs);
      setTimeLeft(ttlMs);
      setStep(2);
      setNotice(
        response.debugCode
          ? "Код отправлен на email. В debug-режиме код показан ниже."
          : "Код отправлен на email."
      );
    } catch (requestError) {
      setError(requestError.message || "Не удалось отправить код.");
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyCode(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const response = await verifyPasswordResetCode({ email, code });
      setResetToken(response.resetToken || "");
      setStep(3);
      setNotice("Код подтвержден. Задайте новый пароль.");
    } catch (verifyError) {
      setError(
        verifyError.message ||
          "Не удалось подтвердить код. Запросите новый код и повторите попытку."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleSavePassword(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");

    if (passwords.password !== passwords.confirmPassword) {
      setBusy(false);
      setError("Подтверждение пароля не совпадает.");
      return;
    }

    try {
      await completePasswordReset({
        resetToken,
        newPassword: passwords.password,
        newPasswordConfirmation: passwords.confirmPassword,
      });
      setNotice("Пароль сохранен. Теперь вы можете войти в аккаунт.");
      setStep(1);
      setCode("");
      setResetToken("");
      setPasswords({ password: "", confirmPassword: "" });
      setDemoCode("");
      setExpiresAt(null);
      setTimeLeft(0);
    } catch (saveError) {
      setError(
        saveError.message ||
          "Код недействителен. Запросите новый код и повторите восстановление."
      );
      setStep(2);
      setResetToken("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="forgot-layout">
      <section className="forgot-panel glass-card">
        <FloatingNotice
          autoCloseMs={3000}
          message={error}
          onClose={() => setError("")}
          title="Ошибка восстановления"
        />

        <div className="forgot-head">
          <p className="eyebrow">Восстановление пароля</p>
          <h1>Забыли пароль?</h1>
          <p>Восстановите доступ в 3 шага: код на email, подтверждение и новый пароль.</p>
        </div>

        <div className="forgot-steps" aria-label="Шаги восстановления">
          <span className={step >= 1 ? "active" : ""}>1. Email</span>
          <span className={step >= 2 ? "active" : ""}>2. Код</span>
          <span className={step >= 3 ? "active" : ""}>3. Новый пароль</span>
        </div>

        {step === 1 && (
          <form className="auth-form" onSubmit={handleRequestCode}>
            <label>
              <span>Email</span>
              <input
                name="email"
                onChange={(event) => setEmail(event.target.value)}
                placeholder="studio@carrestyle.ai"
                required
                type="email"
                value={email}
              />
            </label>
            {notice && <p className="form-success">{notice}</p>}
            <button className="primary-button" disabled={busy} type="submit">
              {busy ? "Отправляем..." : "Отправить код"}
            </button>
          </form>
        )}

        {step === 2 && (
          <form className="auth-form" onSubmit={handleVerifyCode}>
            <label>
              <span>Код из письма</span>
              <input
                inputMode="numeric"
                maxLength="6"
                onChange={(event) => setCode(event.target.value)}
                placeholder="6-значный код"
                required
                type="text"
                value={code}
              />
            </label>
            <div className="reset-timer-row">
              <span>TTL кода: {formatTimer(timeLeft)}</span>
              <button
                className="inline-button"
                disabled={!canResend || busy}
                onClick={handleRequestCode}
                type="button"
              >
                Отправить код повторно
              </button>
            </div>
            {demoCode && <p className="modal-note">Демо-код: {demoCode}</p>}
            {notice && <p className="form-success">{notice}</p>}
            <button className="primary-button" disabled={busy} type="submit">
              {busy ? "Проверяем..." : "Подтвердить код"}
            </button>
          </form>
        )}

        {step === 3 && (
          <form className="auth-form" onSubmit={handleSavePassword}>
            <label>
              <span>Новый пароль</span>
              <div className="password-field">
                <input
                  onChange={(event) =>
                    setPasswords((current) => ({ ...current, password: event.target.value }))
                  }
                  placeholder="Минимум 8 символов"
                  required
                  type={showNewPassword ? "text" : "password"}
                  value={passwords.password}
                />
                <button
                  className="password-toggle"
                  onClick={() => setShowNewPassword((current) => !current)}
                  type="button"
                >
                  <EyeIcon open={showNewPassword} />
                </button>
              </div>
            </label>
            <label>
              <span>Подтвердить пароль</span>
              <div className="password-field">
                <input
                  onChange={(event) =>
                    setPasswords((current) => ({
                      ...current,
                      confirmPassword: event.target.value,
                    }))
                  }
                  required
                  type={showConfirmPassword ? "text" : "password"}
                  value={passwords.confirmPassword}
                />
                <button
                  className="password-toggle"
                  onClick={() => setShowConfirmPassword((current) => !current)}
                  type="button"
                >
                  <EyeIcon open={showConfirmPassword} />
                </button>
              </div>
            </label>
            {notice && <p className="form-success">{notice}</p>}
            <button className="primary-button" disabled={busy} type="submit">
              {busy ? "Сохраняем..." : "Сохранить"}
            </button>
          </form>
        )}

        <button className="inline-button" onClick={onBackToSignIn} type="button">
          Вернуться ко входу
        </button>
      </section>
    </main>
  );
}
