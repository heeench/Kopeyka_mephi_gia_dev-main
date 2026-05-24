import { useEffect, useRef } from "react";

const quickScenarios = ["Примерить диски", "Примерить цвет", "Поставить новую деталь"];

function ClientIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <circle cx="8" cy="5.2" r="2.6" fill="currentColor" />
      <path
        d="M3.2 12.8c.6-2.1 2.4-3.2 4.8-3.2s4.2 1.1 4.8 3.2"
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.3"
      />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M8 2.8v6.2M5.7 7.2 8 9.5l2.3-2.3M3 12.2h10" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.2" />
    </svg>
  );
}

function ShareIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M10.8 4.1a2 2 0 1 0 0-.1ZM5.2 8.1l5.2-2.6M5.2 7.9l5.2 2.6M5.2 12.7a2 2 0 1 0 0-.1ZM5.2 3.3a2 2 0 1 0 0-.1Z" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.2" />
    </svg>
  );
}

function RetryIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M12.3 4.9V2.8H10.2M12.2 4.8A5 5 0 1 0 13 9.7" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.2" />
    </svg>
  );
}

function buildClientName(client) {
  return [client?.name, client?.lastName].filter(Boolean).join(" ") || "Клиент не выбран";
}

export default function WorkspaceHero({
  generationStatus,
  onRetryGeneration,
  onSuggestionClick,
  selectedClient,
  selectedClientChat,
  showOnboarding,
}) {
  const chatMessagesRef = useRef(null);

  useEffect(() => {
    const node = chatMessagesRef.current;
    if (!node) {
      return;
    }
    node.scrollTop = node.scrollHeight;
  }, [generationStatus, selectedClientChat]);

  return (
    <section className="workspace-body">
      <div className="workspace-pane">
        <div className="chat-layout">
          {showOnboarding && !selectedClientChat.length && (
            <div className="workspace-onboarding">
              <div className="mini-onboarding" aria-label="Онбординг">
                <article className="mini-onboarding-card glass-card">
                  <h3>Примерка изменений</h3>
                  <p>Покажите клиенту возможный результат еще до старта работ.</p>
                </article>
                <article className="mini-onboarding-card glass-card">
                  <h3>Тестовый доступ</h3>
                  <p>Работайте с клиентами, тарифом и балансом в одной панели.</p>
                </article>
                <article className="mini-onboarding-card glass-card">
                  <h3>Hi-tech workflow</h3>
                  <p>Фото, промпт и результат объединены в одном диалоговом потоке.</p>
                </article>
              </div>

              <div className="chat-suggestions onboarding-suggestions">
                {quickScenarios.map((suggestion) => (
                  <button
                    className="prompt-chip"
                    key={suggestion}
                    onClick={() => onSuggestionClick(suggestion)}
                    type="button"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="chat-shell glass-card">
            <div className="chat-shell-head">
              <div className="chat-client-pill">
                <ClientIcon />
                <span>{buildClientName(selectedClient)}</span>
              </div>
              <div className={`chat-status ${generationStatus.isRunning ? "processing" : ""}`}>
                {generationStatus.isRunning
                  ? `Статус: ${generationStatus.phase}`
                  : "Статус: готов к генерации"}
              </div>
            </div>

            <div className="chat-messages" ref={chatMessagesRef}>
              {!selectedClientChat.length && (
                <div className="chat-empty-state">
                  <h3>Чат готов к генерации</h3>
                  <p>Выберите клиента, добавьте фото и опишите желаемую визуализацию.</p>
                </div>
              )}

              {selectedClientChat.map((message) => (
                <article className={`chat-message ${message.role}`} key={message.id}>
                  <div className="chat-avatar">{message.role === "user" ? "Вы" : "AI"}</div>
                  <div className={`chat-card ${message.type || "text"}`}>
                    {message.type === "text" && (
                      <>
                        <p>{message.text}</p>
                        {!!message.photos?.length && (
                          <div className="chat-photo-strip">
                            {message.photos.map((photo) => (
                              <img alt={photo.name} key={photo.id} src={photo.preview} />
                            ))}
                          </div>
                        )}
                      </>
                    )}

                    {message.type === "status" && (
                      <div className="chat-status-card">
                        {message.status === "pending" && (
                          <>
                            <div className="inline-spinner"></div>
                            <p>{message.text}</p>
                          </>
                        )}

                        {message.status === "processing" && (
                          <>
                            <div className="progress-bar-track">
                              <span style={{ width: `${message.progress || 0}%` }}></span>
                            </div>
                            <p>{message.text}</p>
                          </>
                        )}
                      </div>
                    )}

                    {message.type === "result" && (
                      <div className="chat-result">
                        <p>{message.text}</p>
                        <div className="chat-result-actions">
                          <a
                            className="settings-row"
                            download={`carrestyle-result-${message.resultId}.txt`}
                            href={`data:text/plain;charset=utf-8,${encodeURIComponent(message.text)}`}
                          >
                            <DownloadIcon />
                            <span>Скачать</span>
                          </a>
                          <a
                            className="settings-row"
                            href={`https://wa.me/?text=${encodeURIComponent(message.shareText)}`}
                            rel="noreferrer"
                            target="_blank"
                          >
                            <ShareIcon />
                            <span>WhatsApp</span>
                          </a>
                          <a
                            className="settings-row"
                            href={`https://t.me/share/url?url=https://carrestyle.ai&text=${encodeURIComponent(message.shareText)}`}
                            rel="noreferrer"
                            target="_blank"
                          >
                            <ShareIcon />
                            <span>Telegram</span>
                          </a>
                        </div>
                      </div>
                    )}

                    {message.type === "error" && (
                      <div className="chat-error-card">
                        <p>{message.text}</p>
                        <button
                          className="settings-row"
                          onClick={() => onRetryGeneration(message.retryPayload)}
                          type="button"
                        >
                          <RetryIcon />
                          <span>Попробовать снова</span>
                        </button>
                      </div>
                    )}
                  </div>
                </article>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
