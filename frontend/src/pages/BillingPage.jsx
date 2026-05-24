import { useEffect, useMemo, useState } from "react";
import { connectablePlanCatalog, formatRub } from "../constants/plans";

function BackIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M9.8 3.2 5 8l4.8 4.8" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.3" />
    </svg>
  );
}

export default function BillingPage({ billingCheckoutBusy, billingCheckoutError, onBack, onCheckoutPlan, plans, session }) {
  const availablePlans = useMemo(
    () =>
      (plans?.length ? plans : connectablePlanCatalog).filter(
        (plan) => plan.monthlyPrice > 0 && plan.code !== "trial" && plan.code !== "free"
      ),
    [plans]
  );
  const [selectedPlanId, setSelectedPlanId] = useState(session?.plan || availablePlans[0]?.name || "");

  const selectedPlan = useMemo(
    () => availablePlans.find((plan) => plan.name === selectedPlanId) || availablePlans[0] || null,
    [availablePlans, selectedPlanId]
  );

  useEffect(() => {
    if (!selectedPlan && availablePlans[0]) {
      setSelectedPlanId(availablePlans[0].name);
    }
  }, [availablePlans, selectedPlan]);

  const activeCheckoutPlanCode = billingCheckoutBusy?.planCode || "";

  return (
    <main className="billing-layout">
      <div className="ambient ambient-left"></div>
      <div className="ambient ambient-right"></div>

      <section className="billing-shell glass-card">
        <div className="billing-stage">
          <div className="billing-main-column billing-main-column-full">
            <header className="billing-header">
              <button className="settings-row billing-back-button" onClick={onBack} type="button">
                <BackIcon />
                <span>Назад в рабочую зону</span>
              </button>

              <div className="billing-header-row">
                <div className="billing-copy">
                  <p className="eyebrow">Подключение тарифа</p>
                  <h1>Выберите тариф под темп студии</h1>
                  <p>
                    Все планы собраны в одном экране: сравните лимит, стоимость и додеп,
                    затем подключите нужный тариф прямо с карточки.
                  </p>
                </div>

                <aside className="billing-status-card">
                  <article className="billing-status-item">
                    <span>Текущий тариф</span>
                    <strong>{session?.plan || "Trial"}</strong>
                  </article>
                  <article className="billing-status-item">
                    <span>Осталось генераций</span>
                    <strong>{session?.remainingGenerations ?? 0}</strong>
                  </article>
                </aside>
              </div>
            </header>

            <section className="billing-plan-grid">
              {availablePlans.map((plan) => {
                const isCurrent = session?.plan === plan.name;
                const isSelected = selectedPlanId === plan.name;
                const isBusy = activeCheckoutPlanCode === plan.code;

                return (
                  <article
                    className={`billing-plan-card ${isSelected ? "selected" : ""} ${isCurrent ? "current" : ""}`}
                    key={plan.id}
                  >
                    <div className="billing-plan-head">
                      <div>
                        <h3>{plan.name}</h3>
                        <p>{plan.generations} генераций в месяц</p>
                      </div>
                      {isCurrent && <span className="plan-badge">Текущий</span>}
                    </div>

                    <strong>{formatRub(plan.monthlyPrice)}</strong>
                    <span>додеп генерации: {formatRub(plan.extraPrice)}</span>

                    <ul className="billing-plan-list">
                      <li>Премиальный лимит под реальный поток задач</li>
                      <li>Управление клиентами и рабочими сценариями в одном контуре</li>
                      <li>Прозрачная стоимость дополнительной генерации</li>
                    </ul>

                    <button
                      className={`primary-button billing-select-button ${isSelected ? "active" : ""}`}
                      disabled={isCurrent || Boolean(activeCheckoutPlanCode)}
                      onClick={() => {
                        setSelectedPlanId(plan.name);
                        onCheckoutPlan?.(plan);
                      }}
                      type="button"
                    >
                      {isCurrent ? "Текущий тариф" : isBusy ? "Переходим к оплате..." : "Подключить тариф"}
                    </button>
                  </article>
                );
              })}
            </section>

            {billingCheckoutError && (
              <div className="billing-checkout-error">
                {billingCheckoutError}
              </div>
            )}
          </div>
        </div>
      </section>
    </main>
  );
}
