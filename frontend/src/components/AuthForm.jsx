import { useState } from "react";
import FloatingNotice from "./FloatingNotice";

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

const authCopy = {
  signin: {
    eyebrow: "Вход в систему",
    title: "Вернитесь к клиентам и визуальным сценариям",
    description: "Продолжите работу в едином пространстве студии.",
    submitLabel: "Войти",
    hint: "Новый аккаунт?",
    switchLabel: "Создать профиль",
  },
  signup: {
    eyebrow: "Регистрация",
    title: "Создайте аккаунт студии",
    description: "Запустите рабочее пространство для клиентов и визуализаций.",
    submitLabel: "Создать аккаунт",
    hint: "Уже зарегистрированы?",
    switchLabel: "Войти",
  },
};

const authHighlights = [
  "Сценарий визуализации можно подготовить примерно за 1 минуту.",
  "Удобная работа с клиентами и быстрый возврат в активные задачи.",
  "Для каждого клиента сохранится история сценариев, запросов и результатов.",
];

export default function AuthForm({
  authBusy,
  authError,
  mode,
  onDismissError,
  onForgotPassword,
  onModeChange,
  onSubmit,
}) {
  const copy = authCopy[mode];
  const [showPassword, setShowPassword] = useState(false);
  const [phoneDigits, setPhoneDigits] = useState("");

  function handlePhoneChange(event) {
    const digits = event.target.value.replace(/\D/g, "");
    setPhoneDigits(digits.startsWith("7") ? digits.slice(1, 11) : digits.slice(0, 10));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);

    await onSubmit(mode, {
      email: formData.get("email"),
      password: formData.get("password"),
      firstName: formData.get("firstName"),
      lastName: formData.get("lastName"),
      companyName: formData.get("companyName"),
      phone: mode === "signup" ? `+7${phoneDigits}` : formData.get("phone"),
    });
  }

  return (
    <section className={`auth-panel glass-card ${mode === "signin" ? "signin-panel" : ""}`}>
      <FloatingNotice
        autoCloseMs={3000}
        message={authError}
        onClose={onDismissError}
        title={mode === "signin" ? "Ошибка входа" : "Ошибка регистрации"}
      />

      <div className="auth-panel-top">
        <div className="tabs" aria-label="Переключение режима авторизации">
          <button
            className={`tab-button ${mode === "signin" ? "active" : ""}`}
            disabled={authBusy}
            onClick={() => onModeChange("signin")}
            type="button"
          >
            Вход
          </button>
          <button
            className={`tab-button ${mode === "signup" ? "active" : ""}`}
            disabled={authBusy}
            onClick={() => onModeChange("signup")}
            type="button"
          >
            Регистрация
          </button>
        </div>

        <div className="auth-status-chip" aria-hidden="true">
          <span className="brand-badge-dot"></span>
          <span>Защищенная сессия</span>
        </div>
      </div>

      <div className="auth-copy">
        <p className="eyebrow">{copy.eyebrow}</p>
        <h2>{copy.title}</h2>
        <p>{copy.description}</p>
      </div>

      <form className="auth-form" onSubmit={handleSubmit}>
        <label>
          <span>Email</span>
          <input name="email" placeholder="studio@carrestyle.ai" required type="email" />
        </label>

        {mode === "signup" && (
          <label>
            <span>Компания</span>
            <input name="companyName" placeholder="Detailing Lab" required type="text" />
          </label>
        )}

        {mode === "signup" && (
          <label>
            <span>Фамилия</span>
            <input name="lastName" placeholder="Иванов" required type="text" />
          </label>
        )}

        {mode === "signup" && (
          <label>
            <span>Имя</span>
            <input name="firstName" placeholder="Иван" required type="text" />
          </label>
        )}

        <label>
          <span>Пароль</span>
          <div className="password-field">
            <input
              name="password"
              placeholder="••••••••"
              required
              type={showPassword ? "text" : "password"}
            />
            <button
              aria-label={showPassword ? "Скрыть пароль" : "Показать пароль"}
              className="password-toggle"
              onClick={() => setShowPassword((current) => !current)}
              type="button"
            >
              <EyeIcon open={showPassword} />
            </button>
          </div>
        </label>

        {mode === "signup" && (
          <label>
            <span>Телефон</span>
            <div className="phone-prefix-field">
              <span aria-hidden="true">+7</span>
              <input
                inputMode="numeric"
                maxLength={10}
                name="phone"
                onChange={handlePhoneChange}
                pattern="[0-9]{10}"
                placeholder="9991234567"
                required
                type="tel"
                value={phoneDigits}
              />
            </div>
          </label>
        )}

        <button className="primary-button" disabled={authBusy} type="submit">
          {authBusy ? "Проверяем..." : copy.submitLabel}
        </button>
      </form>

      {mode === "signin" && (
        <button className="inline-button auth-forgot-link" onClick={onForgotPassword} type="button">
          Забыли пароль?
        </button>
      )}

      <div className="auth-footer">
        <span>{copy.hint}</span>
        <button
          className="inline-button"
          disabled={authBusy}
          onClick={() => onModeChange(mode === "signin" ? "signup" : "signin")}
          type="button"
        >
          {copy.switchLabel}
        </button>
      </div>

      <div className="auth-support-card" aria-label="Возможности платформы">
        <p className="auth-support-title">Что будет доступно после входа</p>
        <div className="auth-support-list">
          {authHighlights.map((item) => (
            <p key={item}>{item}</p>
          ))}
        </div>
        <div className="auth-support-strip" aria-label="Рабочий режим платформы">
          <span className="auth-support-strip-label">CarRestyle Flow</span>
          <strong>Спокойный hi-tech интерфейс, в котором идея быстро превращается в визуальный аргумент для клиента.</strong>
        </div>
      </div>
    </section>
  );
}
