import { useMemo } from "react";
import AuthForm from "../components/AuthForm";
import AuthCarShowcase from "../components/AuthCarShowcase";
import EmailVerificationModal from "../components/EmailVerificationModal";

const featureCards = [
  {
    id: "01",
    title: "Наглядный результат",
    description: "Клиент видит будущий образ автомобиля еще до начала работ.",
  },
  {
    id: "02",
    title: "Быстрее к записи",
    description: "Обсуждение становится конкретнее и быстрее приводит к решению.",
  },
  {
    id: "03",
    title: "Одна рабочая среда",
    description: "Сценарии, клиенты и визуализация собраны в одном аккуратном интерфейсе.",
  },
];

export default function AuthPage({
  authBusy,
  authError,
  emailVerificationState,
  mode,
  onDismissError,
  onEmailVerificationClose,
  onEmailVerificationConfirm,
  onEmailVerificationResend,
  onForgotPassword,
  onModeChange,
  onSubmit,
}) {
  const backgroundDots = useMemo(
    () =>
      Array.from({ length: 6 }, (_, index) => {
        const size = 24 + Math.round(Math.random() * 18);
        const top = 6 + Math.round(Math.random() * 82);
        const left = 4 + Math.round(Math.random() * 92);
        const delay = `${(-1 * Math.random() * 5).toFixed(2)}s`;
        const duration = `${(5.2 + Math.random() * 2.4).toFixed(2)}s`;

        return {
          id: `dot-${index}`,
          style: {
            width: `${size}px`,
            height: `${size}px`,
            top: `${top}%`,
            left: `${left}%`,
            animationDelay: delay,
            animationDuration: duration,
          },
        };
      }),
    []
  );

  return (
    <main className="auth-layout">
      <div className="auth-grid"></div>
      <div className="auth-dot-field" aria-hidden="true">
        {backgroundDots.map((dot) => (
          <span className="auth-dot" key={dot.id} style={dot.style}></span>
        ))}
      </div>
      <div className="ambient ambient-left"></div>
      <div className="ambient ambient-right"></div>

      <section className="auth-brand-column">
        <section className="brand-panel glass-card">
          <div className="brand-panel-top">
            <div className="brand-caption">
              <span className="brand-badge-dot"></span>
              <span>AI Detailing Platform</span>
            </div>
          </div>

          <div className="brand-copy">
            <p className="product-mark">CarRestyle AI</p>
            <h1>
              Инструмент, позволяющий <span className="no-wrap">заглянуть в будущее.</span>
            </h1>
            <p className="lead">
              Помогайте клиенту быстрее выбрать направление и переходить к решению увереннее.
            </p>
          </div>

          <div className="brand-panel-bottom">
            <div className="feature-grid auth-feature-grid">
              {featureCards.map((card) => (
                <article className="feature-card" key={card.id}>
                  <span>{card.id}</span>
                  <h2>{card.title}</h2>
                  <p>{card.description}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="brand-showcase-panel glass-card">
          <AuthCarShowcase />
        </section>
      </section>

      <AuthForm
        authBusy={authBusy}
        authError={authError}
        mode={mode}
        onDismissError={onDismissError}
        onForgotPassword={onForgotPassword}
        onModeChange={onModeChange}
        onSubmit={onSubmit}
      />

      <EmailVerificationModal
        email={emailVerificationState?.email}
        expiresInSeconds={emailVerificationState?.expiresInSeconds}
        isOpen={emailVerificationState?.isOpen}
        onClose={onEmailVerificationClose}
        onConfirm={onEmailVerificationConfirm}
        onResend={onEmailVerificationResend}
      />
    </main>
  );
}
