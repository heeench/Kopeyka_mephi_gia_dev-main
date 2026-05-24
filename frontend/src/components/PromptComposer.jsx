import { useEffect, useRef } from "react";

function PhotoIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <rect x="2.2" y="3.2" width="11.6" height="9.6" rx="2" fill="none" stroke="currentColor" strokeWidth="1.2" />
      <circle cx="5.4" cy="6.2" r="1.1" fill="currentColor" />
      <path d="M4 11l2.4-2.2 1.8 1.7 2.6-3 1.2 1.3" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.2" />
    </svg>
  );
}

function SendIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M2.4 7.6 13 3l-3.7 10-1.8-4-5.1-1.4Z" fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg aria-hidden="true" className="inline-icon" viewBox="0 0 16 16">
      <path d="M4 4l8 8M12 4 4 12" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="1.2" />
    </svg>
  );
}

export default function PromptComposer({
  canGenerate,
  isGenerating,
  onGenerate,
  onPromptChange,
  onRemoveUploadedFile,
  onUploadFiles,
  prompt,
  uploadedFiles,
}) {
  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    const element = textareaRef.current;
    if (!element) {
      return;
    }

    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 132)}px`;
  }, [prompt]);

  return (
    <footer className="prompt-dock glass-card">
      <input
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        hidden
        multiple
        onChange={(event) => {
          onUploadFiles(event.target.files);
          event.target.value = "";
        }}
        ref={fileInputRef}
        type="file"
      />

      <button
        aria-label="Добавить фото"
        className="upload-button composer-icon-button"
        onClick={() => fileInputRef.current?.click()}
        type="button"
      >
        <PhotoIcon />
      </button>

      <label className="prompt-input">
        <textarea
          disabled={isGenerating}
          onChange={(event) => onPromptChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              if (canGenerate) {
                onGenerate();
              }
            }
          }}
          placeholder="Опишите желаемую визуализацию..."
          ref={textareaRef}
          rows="1"
          value={prompt}
        />

        <div className="upload-preview-list">
          {!uploadedFiles.length && <span className="prompt-file-label">Фото еще не добавлены</span>}
          {uploadedFiles.map((file) => (
            <article className="upload-preview-card" key={file.id}>
              <img alt={file.name} src={file.preview} />
              <div className="upload-preview-copy">
                <strong>{file.name}</strong>
                <span>{Math.round(file.size / 1024 / 1024 * 10) / 10} МБ</span>
              </div>
              <button
                aria-label={`Удалить ${file.name}`}
                className="text-button upload-remove-button"
                onClick={() => onRemoveUploadedFile(file.id)}
                type="button"
              >
                <CloseIcon />
              </button>
            </article>
          ))}
        </div>
      </label>

      <button
        aria-label={isGenerating ? "Идет рендер" : "Сгенерировать"}
        className="primary-button send-button composer-icon-button"
        disabled={!canGenerate}
        onClick={onGenerate}
        type="button"
      >
        <SendIcon />
      </button>
    </footer>
  );
}
