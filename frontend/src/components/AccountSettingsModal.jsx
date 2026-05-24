import { useEffect, useMemo, useState } from "react";
import Modal from "./Modal";
import { formatRub, connectablePlanCatalog, planCatalog } from "../constants/plans";
import {
  changePassword,
} from "../services/authService";

const tabs = [
  { id: "plan", label: "Тарифный план", hint: "подписка и лимиты" },
  { id: "account", label: "Аккаунт", hint: "профиль студии" },
  { id: "security", label: "Безопасность", hint: "доступ и пароль" },
];

export default function AccountSettingsModal({
  initialTab = "plan",
  isOpen,
  onClose,
  onLogout,
  onOpenBilling,
  plans = planCatalog,
  session,
}) {
  const [activeTab, setActiveTab] = useState(initialTab);
  const [passwordState, setPasswordState] = useState({
    currentPassword: "",
    newPassword: "",
    confirmPassword: "",
  });
  const [passwordBusy, setPasswordBusy] = useState(false);
  const [passwordError, setPasswordError] = useState("");
  const [passwordNotice, setPasswordNotice] = useState("");

  useEffect(() => {
    if (isOpen) {
      setActiveTab(initialTab);
    }
  }, [initialTab, isOpen]);

  function handlePasswordChange(event) {
    const { name, value } = event.target;
    setPasswordState((current) => ({ ...current, [name]: value }));
  }

  async function handlePasswordSubmit(event) {
    event.preventDefault();
    setPasswordError("");
    setPasswordNotice("");

    if (!passwordState.currentPassword.trim()) {
      setPasswordError("Введите текущий пароль.");
      return;
    }

    if (passwordState.newPassword.trim().length < 8) {
      setPasswordError("Новый пароль должен быть не короче 8 символов.");
      return;
    }

    if (passwordState.newPassword !== passwordState.confirmPassword) {
      setPasswordError("Подтверждение пароля не совпадает.");
      return;
    }

    setPasswordBusy(true);

    try {
      await changePassword({
        currentPassword: passwordState.currentPassword,
        newPassword: passwordState.newPassword,
        newPasswordConfirmation: passwordState.confirmPassword,
      });
      setPasswordNotice("Пароль обновлен. Используйте его при следующем входе.");
      setPasswordState({ currentPassword: "", newPassword: "", confirmPassword: "" });
    } catch (error) {
      setPasswordError(error?.message || "Не удалось обновить пароль.");
    } finally {
      setPasswordBusy(false);
    }
  }

  const currentPlanName = session?.plan || "Trial";
  const availablePlans = useMemo(
    () =>
      (plans?.length ? plans : connectablePlanCatalog).filter(
        (plan) => plan.monthlyPrice > 0 && plan.code !== "trial" && plan.code !== "free"
      ),
    [plans]
  );

  if (!isOpen) {
    return null;
  }

  return (
    <Modal closeButtonOutside onClose={onClose} title="Настройки аккаунта" variant="settings">
      <div className="settings-modal">
        <aside className="settings-tabs">
          <div className="settings-tabs-head">
            <p className="eyebrow">Настройки</p>
            <h3>CarRestyle AI</h3>
            <p>Управляйте профилем студии, безопасностью и тарифом в одном месте.</p>
          </div>

          {tabs.map((tab) => (
            <button
              className={`settings-tab ${activeTab === tab.id ? "active" : ""}`}
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              type="button"
            >
              <span>{tab.label}</span>
              <small>{tab.hint}</small>
            </button>
          ))}
        </aside>

        <section className="settings-content">
          {activeTab === "plan" && (
            <div className="settings-panel">
              <div className="settings-hero-card">
                <p className="eyebrow">Подписка</p>
                <h3>{currentPlanName}</h3>
                <p>
                  Следите за доступным лимитом генераций и вовремя переключайтесь
                  на тариф, который поддерживает ваш поток клиентов.
                </p>
              </div>

              <div className="settings-info-card">
                <strong>Лимиты и последующие генерации</strong>
                <p>
                  Когда месячный лимит закончится, стоимость последующих генераций
                  будет рассчитываться по условиям выбранного тарифа.
                </p>
              </div>

              <div className="settings-stat-grid settings-stat-grid-compact">
                <article className="settings-stat-card">
                  <span>Текущий тариф</span>
                  <strong>{currentPlanName}</strong>
                </article>
                <article className="settings-stat-card">
                  <span>Осталось генераций</span>
                  <strong>{session?.remainingGenerations ?? 0}</strong>
                </article>
              </div>

              <div className="plan-grid">
                {availablePlans.map((plan) => {
                  const isCurrent = session?.plan === plan.name;
                  return (
                    <article className={`plan-card ${isCurrent ? "active" : ""}`} key={plan.id}>
                      <div className="plan-card-head">
                        <h4>{plan.name}</h4>
                        {isCurrent && <span className="plan-badge">Текущий</span>}
                      </div>
                      <p>{plan.generations} генераций в месяц</p>
                      <strong>{formatRub(plan.monthlyPrice)}/мес</strong>
                      <span>Последующая генерация: {formatRub(plan.extraPrice)}</span>
                    </article>
                  );
                })}
              </div>

              <button className="primary-button" onClick={onOpenBilling} type="button">
                Подключить платный тариф
              </button>
            </div>
          )}

          {activeTab === "account" && (
            <div className="settings-panel">
              <div className="settings-hero-card">
                <p className="eyebrow">Аккаунт</p>
                <h3>{session?.displayName || `@${session?.username || "carrestyle_user"}`}</h3>
                <p>
                  Управляйте основными данными студии и используйте этот аккаунт
                  как центральную точку входа в рабочее пространство.
                </p>
              </div>

              <div className="settings-stat-grid">
                <article className="settings-stat-card">
                  <span>Email</span>
                  <strong>{session?.email || "Не указан"}</strong>
                </article>
                <article className="settings-stat-card">
                  <span>Компания</span>
                  <strong>{session?.company || "Detailing Studio"}</strong>
                </article>
                <article className="settings-stat-card">
                  <span>Текущий тариф</span>
                  <strong>{currentPlanName}</strong>
                </article>
                <article className="settings-stat-card">
                  <span>Осталось генераций</span>
                  <strong>{session?.remainingGenerations ?? 0}</strong>
                </article>
              </div>

              <div className="settings-info-card">
                <strong>Профиль студии</strong>
                <p>
                  Здесь собраны основные данные аккаунта, с которым студия
                  работает с клиентами, генерациями и доступами.
                </p>
              </div>
            </div>
          )}

          {activeTab === "security" && (
            <div className="settings-panel">
              <div className="settings-hero-card">
                <p className="eyebrow">Безопасность</p>
                <h3>Контроль доступа</h3>
                <p>
                  Поддерживайте доступ к студийному аккаунту под контролем:
                  используйте надежный пароль и обновляйте его регулярно.
                </p>
              </div>

              <div className="settings-inline-grid">
                <article className="settings-info-card compact">
                  <strong>Статус сессии</strong>
                  <p>Текущая сессия активна и используется для доступа к рабочей зоне.</p>
                </article>
                <article className="settings-info-card compact">
                  <strong>Рекомендация</strong>
                  <p>Смените пароль, если доступ к аккаунту использовался на чужом устройстве.</p>
                </article>
              </div>

              <form className="security-form" onSubmit={handlePasswordSubmit}>
                <label>
                  <span>Текущий пароль</span>
                  <input
                    name="currentPassword"
                    onChange={handlePasswordChange}
                    type="password"
                    value={passwordState.currentPassword}
                  />
                </label>
                <label>
                  <span>Новый пароль</span>
                  <input
                    name="newPassword"
                    onChange={handlePasswordChange}
                    type="password"
                    value={passwordState.newPassword}
                  />
                </label>
                <label>
                  <span>Подтвердите новый пароль</span>
                  <input
                    name="confirmPassword"
                    onChange={handlePasswordChange}
                    type="password"
                    value={passwordState.confirmPassword}
                  />
                </label>
                {passwordError && <p className="form-error">{passwordError}</p>}
                {passwordNotice && <p className="form-success">{passwordNotice}</p>}
                <button className="primary-button security-submit" disabled={passwordBusy} type="submit">
                  {passwordBusy ? "Сохраняем..." : "Сохранить новый пароль"}
                </button>
              </form>

              <button className="settings-row danger-row" onClick={onLogout} type="button">
                Выйти из аккаунта
              </button>
            </div>
          )}
        </section>
      </div>
    </Modal>
  );
}
