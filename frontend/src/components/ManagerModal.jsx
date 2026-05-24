import Modal from "./Modal";

function buildFullName(manager) {
  return [manager?.name, manager?.lastName].filter(Boolean).join(" ");
}

export default function ManagerModal({
  busy,
  error,
  manager,
  mode,
  onClose,
  onSubmit,
}) {
  const isEdit = mode === "edit";
  const isDelete = mode === "delete";
  const title = isDelete
    ? "Удаление клиента"
    : isEdit
      ? "Карточка клиента"
      : "Добавить клиента";
  const modalVariant = isDelete ? "default" : "client";

  if (!mode) {
    return null;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (isDelete) {
      await onSubmit({});
      return;
    }

    const formData = new FormData(event.currentTarget);
    await onSubmit({
      name: formData.get("name"),
      lastName: formData.get("lastName"),
      phone: formData.get("phone"),
      telegram: formData.get("telegram"),
    });
  }

  return (
    <Modal onClose={onClose} title={title} variant={modalVariant}>
      <div className="modal-head">
        <p className="eyebrow">Клиенты</p>
        <h3>{title}</h3>
        {!isDelete && (
          <p className="modal-note client-modal-intro">
            {isEdit
              ? "Обновите карточку клиента и поддерживайте его данные в аккуратном виде."
              : "Заполните карточку клиента, чтобы сразу использовать ее в рабочем процессе."}
          </p>
        )}
      </div>

      {isDelete ? (
        <form className="modal-form client-delete-panel" onSubmit={handleSubmit}>
          <div className="client-delete-copy">
            <p className="eyebrow">Подтверждение</p>
            <p className="modal-note">
              Вы уверены, что хотите удалить клиента <strong>{buildFullName(manager)}</strong>?
              Это действие необратимо.
            </p>
          </div>
          {error && <p className="form-error">{error}</p>}
          <div className="modal-actions client-modal-actions">
            <button className="primary-button danger-submit" disabled={busy} type="submit">
              {busy ? "Удаляем..." : "Удалить"}
            </button>
          </div>
        </form>
      ) : (
        <>
          <form className="modal-form client-form-shell client-form-grid" onSubmit={handleSubmit}>
            <label className="client-form-field">
              <span>Имя</span>
              <input
                defaultValue={isEdit && manager ? manager.name : ""}
                name="name"
                placeholder="Например, Иван"
                required
                type="text"
              />
            </label>
            <label className="client-form-field">
              <span>Фамилия</span>
              <input
                defaultValue={isEdit && manager ? manager.lastName : ""}
                name="lastName"
                placeholder="Например, Иванов"
                required
                type="text"
              />
            </label>
            <label className="client-form-field">
              <span>Телефон</span>
              <input
                defaultValue={isEdit && manager ? manager.phone : ""}
                name="phone"
                placeholder="+79991234567"
                type="tel"
              />
            </label>
            <label className="client-form-field">
              <span>Telegram</span>
              <input
                defaultValue={isEdit && manager ? manager.telegram : ""}
                name="telegram"
                placeholder="@detailing_client"
                type="text"
              />
            </label>

            <div className="client-form-footnote">
              Имя и фамилия обязательны. Телефон указывайте в международном формате, Telegram можно оставить пустым.
            </div>

            {error && <p className="form-error client-form-error">{error}</p>}

            <div className="modal-actions client-modal-actions">
              <button className="primary-button" disabled={busy} type="submit">
                {busy ? "Сохраняем..." : isEdit ? "Сохранить" : "Создать клиента"}
              </button>
            </div>
          </form>
        </>
      )}
    </Modal>
  );
}
