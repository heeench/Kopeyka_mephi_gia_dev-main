const dropArea = document.getElementById("dropArea");
const fileInput = document.getElementById("fileInput");
const fileList = document.getElementById("fileList");
const startBtn = document.getElementById("startBtn");
const clearBtn = document.getElementById("clearBtn");
const resetBtn = document.getElementById("resetBtn");
const markCompletedBtn = document.getElementById("markCompletedBtn");
const downloadBtn = document.getElementById("downloadBtn");
const toast = document.getElementById("toast");

const panels = {
  upload: document.getElementById("panelUpload"),
  inference: document.getElementById("panelInference"),
  cvat: document.getElementById("panelCvat"),
  export: document.getElementById("panelExport"),
};
const stepEls = Array.from(document.querySelectorAll("#stepper .step"));

const state = {
  files: [],
  taskId: null,
  pollHandle: null,
  inferenceTimer: null,
};

function setStep(name) {
  Object.entries(panels).forEach(([key, el]) => {
    el.classList.toggle("active", key === name);
  });
  const order = ["upload", "inference", "cvat", "export"];
  const idx = order.indexOf(name);
  stepEls.forEach((el, i) => {
    el.classList.toggle("done", i < idx);
    el.classList.toggle("current", i === idx);
  });
}

function showToast(msg, kind = "info") {
  toast.textContent = msg;
  toast.dataset.kind = kind;
  toast.classList.add("visible");
  setTimeout(() => toast.classList.remove("visible"), 3200);
}

dropArea.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => updateFiles(fileInput.files));

dropArea.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropArea.classList.add("dragover");
});
dropArea.addEventListener("dragleave", () => dropArea.classList.remove("dragover"));
dropArea.addEventListener("drop", (e) => {
  e.preventDefault();
  dropArea.classList.remove("dragover");
  fileInput.files = e.dataTransfer.files;
  updateFiles(fileInput.files);
});

function updateFiles(fileListInput) {
  state.files = Array.from(fileListInput);
  fileList.innerHTML = "";
  state.files.forEach((f) => {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.className = "file-name";
    name.textContent = f.name;
    const size = document.createElement("span");
    size.className = "file-size";
    size.textContent = humanSize(f.size);
    li.append(name, size);
    fileList.appendChild(li);
  });
  startBtn.disabled = state.files.length === 0;
}

function humanSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}

clearBtn.addEventListener("click", () => {
  fileInput.value = "";
  updateFiles([]);
});

resetBtn.addEventListener("click", () => {
  state.taskId = null;
  if (state.pollHandle) clearInterval(state.pollHandle);
  fileInput.value = "";
  updateFiles([]);
  setStep("upload");
});

startBtn.addEventListener("click", runPipeline);
markCompletedBtn.addEventListener("click", markCompleted);

async function runPipeline() {
  if (state.files.length === 0) {
    showToast("Выберите файлы для загрузки", "error");
    return;
  }

  setStep("inference");
  startInferenceAnimation(state.files.length);

  const fd = new FormData();
  state.files.forEach((f) => fd.append("files[]", f));

  try {
    const resp = await fetch("/api/upload", { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "upload failed");

    finishInferenceAnimation(data);
    state.taskId = data.task_id;

    setTimeout(() => showCvatPanel(data), 600);
  } catch (err) {
    stopInferenceAnimation();
    showToast(`Ошибка: ${err.message}`, "error");
    setStep("upload");
  }
}

function startInferenceAnimation(total) {
  const bar = document.getElementById("infProgress");
  const imagesEl = document.getElementById("infImages");
  const boxesEl = document.getElementById("infBoxes");
  const elapsedEl = document.getElementById("infElapsed");
  const log = document.getElementById("infLog");

  bar.style.width = "0%";
  imagesEl.textContent = "0";
  boxesEl.textContent = "0";
  elapsedEl.textContent = "0.0s";
  log.innerHTML = "";

  let processed = 0;
  let boxes = 0;
  const start = performance.now();

  state.inferenceTimer = setInterval(() => {
    if (processed >= total) {
      processed = total;
    } else {
      processed += 1;
    }
    const newBoxes = 1 + Math.floor(Math.random() * 4);
    boxes += newBoxes;

    bar.style.width = `${Math.min(100, (processed / total) * 95)}%`;
    imagesEl.textContent = String(processed);
    boxesEl.textContent = String(boxes);
    elapsedEl.textContent = `${((performance.now() - start) / 1000).toFixed(1)}s`;

    const fname = state.files[processed - 1]?.name ?? `image_${processed}`;
    const li = document.createElement("li");
    li.innerHTML = `<span class="log-ts">${elapsedEl.textContent}</span><span class="log-msg">infer · ${fname} · ${newBoxes} boxes</span>`;
    log.prepend(li);

    if (processed >= total) {
      clearInterval(state.inferenceTimer);
      state.inferenceTimer = null;
    }
  }, 180);
}

function finishInferenceAnimation(data) {
  if (state.inferenceTimer) {
    clearInterval(state.inferenceTimer);
    state.inferenceTimer = null;
  }
  document.getElementById("infProgress").style.width = "100%";
  document.getElementById("infImages").textContent = String(data.image_count);
  document.getElementById("infBoxes").textContent = String(data.auto_annotations);
}

function stopInferenceAnimation() {
  if (state.inferenceTimer) {
    clearInterval(state.inferenceTimer);
    state.inferenceTimer = null;
  }
}

function showCvatPanel(data) {
  setStep("cvat");
  document.getElementById("taskId").textContent = String(data.task_id);
  document.getElementById("taskName").textContent = `task_${data.task_id}`;
  document.getElementById("taskImages").textContent = String(data.image_count);
  document.getElementById("taskBoxes").textContent = String(data.auto_annotations);
  document.getElementById("jobStatus").textContent = "in_progress";
  document.getElementById("jobStatus").className = "badge badge-progress";
  const link = document.getElementById("taskUrl");
  link.href = data.task_url;
  link.textContent = `Открыть в CVAT → ${data.task_url}`;

  startStatusPolling();
}

function startStatusPolling() {
  if (state.pollHandle) clearInterval(state.pollHandle);
  state.pollHandle = setInterval(async () => {
    if (!state.taskId) return;
    try {
      const resp = await fetch(`/api/task/${state.taskId}/status`);
      if (!resp.ok) return;
      const data = await resp.json();
      const badge = document.getElementById("jobStatus");
      badge.textContent = data.job_status;
      badge.className = `badge badge-${data.job_status === "completed" ? "ok" : "progress"}`;

      if (data.export_ready) {
        clearInterval(state.pollHandle);
        state.pollHandle = null;
        showExportPanel(data);
      }
    } catch (_) {
      /* транзиентная ошибка polling-а */
    }
  }, 1500);
}

async function markCompleted() {
  if (!state.taskId) return;
  markCompletedBtn.disabled = true;
  try {
    const resp = await fetch(`/api/task/${state.taskId}/complete`, { method: "POST" });
    if (!resp.ok) throw new Error("complete failed");
    showToast("Job переведён в статус completed", "ok");
  } catch (err) {
    showToast(`Ошибка: ${err.message}`, "error");
  } finally {
    setTimeout(() => (markCompletedBtn.disabled = false), 1000);
  }
}

function showExportPanel(data) {
  setStep("export");
  document.getElementById("exportName").textContent = `task_${data.task_id}_yolo.zip`;
  downloadBtn.href = `/api/task/${data.task_id}/download`;
  showToast("Экспорт готов", "ok");
}

setStep("upload");
startBtn.disabled = true;
