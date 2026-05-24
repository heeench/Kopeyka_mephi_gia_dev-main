import ManagerList from "./ManagerList";

function PlusIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path
        d="M8 3.2v9.6M3.2 8h9.6"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.4"
      />
    </svg>
  );
}

function ChevronIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path
        d="m6 3.8 4.1 4.2L6 12.2"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.3"
      />
    </svg>
  );
}

export default function Sidebar({
  compactSidebar = false,
  filteredManagers,
  managersBusy,
  managerSearch,
  onAddManager,
  onClose,
  onDeleteManager,
  onEditManager,
  onOpenHistory,
  onOpenSettings,
  onManagerSearchChange,
  onSelectClient,
  selectedClientId,
  session,
}) {
  function handleOpenSettings(event) {
    event.preventDefault();
    event.stopPropagation();
    onOpenSettings("plan");
  }

  return (
    <aside className={`sidebar glass-card ${compactSidebar ? "compact-sidebar" : ""}`}>
      <div className="sidebar-top">
        <div>
          <p className="eyebrow">Рабочая зона</p>
          <h2 className="sidebar-brand-mark">CarRestyle AI</h2>
        </div>
        <button className="icon-button close-sidebar" onClick={onClose} type="button">
          <span></span>
          <span></span>
        </button>
      </div>

      <section className="sidebar-section clients-section">
        <div className="section-heading">
          <h3>Клиенты</h3>
          <button
            aria-label="Добавить клиента"
            className="text-button icon-action-button"
            onClick={onAddManager}
            type="button"
          >
            <PlusIcon />
          </button>
        </div>

        {!compactSidebar && (
          <div className="search-box">
          <input
            autoComplete="off"
            onChange={(event) => onManagerSearchChange(event.target.value)}
            placeholder="Поиск по имени, телефону или Telegram"
            type="search"
            value={managerSearch}
          />
          </div>
        )}

        <ManagerList
          compact={compactSidebar}
          managers={filteredManagers}
          onDeleteManager={onDeleteManager}
          onEditManager={onEditManager}
          onOpenHistory={onOpenHistory}
          onSelectClient={onSelectClient}
          selectedClientId={selectedClientId}
        />

        {managersBusy && <p className="sidebar-hint">Загружаем список клиентов...</p>}
      </section>

      <section className="sidebar-section compact-links" aria-label="Аккаунт">
        <button
          className="account-trigger"
          onClick={handleOpenSettings}
          type="button"
        >
          <span className="account-trigger-head">
            <span className="account-trigger-label">Аккаунт</span>
            <span className="account-trigger-arrow">
              <ChevronIcon />
            </span>
          </span>
          <span className="account-login-row">
            {session?.displayName || `@${session?.username || "carrestyle_user"}`}
          </span>
        </button>
      </section>
    </aside>
  );
}
