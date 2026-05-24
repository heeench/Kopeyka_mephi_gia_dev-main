import { useEffect, useState } from "react";
import Modal from "./Modal";

export default function WorkspaceOnboardingModal({ isOpen, onClose }) {
  const [dontShowAgain, setDontShowAgain] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setDontShowAgain(false);
    }
  }, [isOpen]);

  if (!isOpen) {
    return null;
  }

  return (
    <Modal onClose={() => onClose(dontShowAgain)} title="Онбординг workflow" variant="wide">
      <div className="workspace-onboarding-modal">
        <div className="modal-head workspace-onboarding-head">
          <p className="eyebrow">CarRestyle Flow</p>
          <h3>Как устроен workflow</h3>
          <p className="modal-note">
            Загрузите исходник и референс, перейдите к разметке деталей и подготовьте визуальный сценарий для клиента.
          </p>
        </div>

        <div className="workspace-onboarding-grid">
          <article className="workspace-onboarding-card glass-card">
            <span className="workspace-onboarding-step">01</span>
            <strong>Фото и референс</strong>
            <p>Добавьте исходное фото автомобиля и при необходимости референс по стилю или детали.</p>
          </article>

          <article className="workspace-onboarding-card glass-card">
            <span className="workspace-onboarding-step">02</span>
            <strong>Разметка деталей</strong>
            <p>Получите сегментацию, выберите зоны автомобиля и задайте действие для изменения.</p>
          </article>

          <article className="workspace-onboarding-card glass-card">
            <span className="workspace-onboarding-step">03</span>
            <strong>Результат для клиента</strong>
            <p>Соберите наглядный сценарий и быстрее переведите обсуждение в конкретное решение.</p>
          </article>
        </div>

        <label className="workspace-onboarding-check">
          <input
            checked={dontShowAgain}
            onChange={(event) => setDontShowAgain(event.target.checked)}
            type="checkbox"
          />
          <span>Не показывать больше</span>
        </label>

        <div className="workspace-onboarding-actions">
          <button className="settings-row workspace-onboarding-close" onClick={() => onClose(dontShowAgain)} type="button">
            Закрыть
          </button>
        </div>
      </div>
    </Modal>
  );
}
