function EditIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path
        d="M3.2 11.8 4 9.1 9.8 3.3a1.3 1.3 0 0 1 1.9 0l1 1a1.3 1.3 0 0 1 0 1.9L7 12l-2.8.8Z"
        fill="none"
        stroke="currentColor"
        strokeLinejoin="round"
        strokeWidth="1.2"
      />
      <path
        d="M8.9 4.2 11.8 7.1"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.2"
      />
    </svg>
  );
}

function DeleteIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path
        d="M4.2 5.1h7.6M6.2 3.6h3.6M6.1 6.5v4M9.9 6.5v4M4.9 5.1l.5 6.4h5.2l.5-6.4"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.2"
      />
    </svg>
  );
}

function HistoryIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M3 8a5 5 0 1 0 1.5-3.6M3 3.4v2.8h2.8M8 5.3V8l1.8 1.2" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.2" />
    </svg>
  );
}

function buildFullName(manager) {
  return [manager.name, manager.lastName].filter(Boolean).join(" ");
}

function getInitials(manager) {
  return [manager.name?.[0], manager.lastName?.[0]].filter(Boolean).join("").toUpperCase() || "?";
}

export default function ManagerList({
  compact = false,
  managers,
  onDeleteManager,
  onEditManager,
  onOpenHistory,
  onSelectClient,
  selectedClientId,
}) {
  if (!managers.length) {
    return (
      <div className="manager-list">
        <article className="manager-card">
          <div>
            <p className="manager-name">Клиенты не найдены</p>
            <span className="manager-login">
              Попробуйте изменить запрос или добавьте нового клиента.
            </span>
          </div>
        </article>
      </div>
    );
  }

  return (
    <div className="manager-list">
      {managers.map((manager) => (
        <article
          className={`manager-card ${selectedClientId === manager.id ? "selected" : ""}`}
          key={manager.id}
          onClick={() => onSelectClient(manager.id)}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              onSelectClient(manager.id);
            }
          }}
          role="button"
          tabIndex={0}
        >
          {compact && <div className="manager-initials">{getInitials(manager)}</div>}
          <div className="manager-copy">
            <p className="manager-name">{buildFullName(manager)}</p>
            <span className="manager-login">{manager.phone || "Телефон не указан"}</span>
            {manager.telegram && <span className="manager-subline">@{manager.telegram}</span>}
          </div>

          <div className="manager-actions">
            <button
              aria-label={`История клиента ${buildFullName(manager)}`}
              className="text-button icon-action-button manager-history-link"
              onClick={(event) => {
                event.stopPropagation();
                onOpenHistory?.(manager);
              }}
              type="button"
            >
              <HistoryIcon />
            </button>
            <button
              aria-label={`Редактировать клиента ${buildFullName(manager)}`}
              className="text-button icon-action-button"
              onClick={(event) => {
                event.stopPropagation();
                onEditManager(manager);
              }}
              type="button"
            >
              <EditIcon />
            </button>
            <button
              aria-label={`Удалить клиента ${buildFullName(manager)}`}
              className="text-button icon-action-button danger-icon-button"
              onClick={(event) => {
                event.stopPropagation();
                onDeleteManager(manager);
              }}
              type="button"
            >
              <DeleteIcon />
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}
