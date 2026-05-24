/* ============================================================
   Restyle AI v3 — app.js
   ============================================================ */

const API = '';

const state = {
  mode:           null,
  carFile:        null,
  carObjectUrl:   null,
  workingFile:    null,
  resultUrl:      null,
  selectedColor:  null,
  selectedColorHex: null,
  selectedColorDesc: '',
  useCustomColor: false,
  selectedFinish: 'Gloss',
  blackoutTarget: 'all',
  rimColor:       null,
  reangleView:    'front',
  lightingMode:   '',
  sideVlt:        5,
  windVlt:        70,
  partsText:      '',
  refFile:        null,
  refObjectUrl:   null,
  editCount:      0,
  usePattern:     false,
  patternFile:    null,
  customMirrors:  '0',   // '0'=original, '1'=body, '2'=custom hex
  customRockers:  '0',
  mirrorHex:      '#000000',
  rockerHex:      '#000000',
  // Wheels
  wheelFinish:    'GLOSS',
  wheelSize:      'MEDIUM',
  wheelFitment:   'stock',
  wheelRefFile:   null,
  // Interior
  interiorEl:        'all',
  interiorMat:       'leather',
  interiorStitch:    'original',
  interiorRefFile:   null,
  interiorWheel:     '0',   // '0'=original, '1'=repaint
  interiorDash:      '0',
  interiorShifter:   '0',
  // Door sub-zones
  doorSoftMat: 'original', doorSoftColor: '#1a1a1a', doorSoftStitch: 'original',
  doorHardMat: 'original', doorHardColor: '#1a1a1a',
  // Seat sub-zones
  seatCenterMat: 'original',  seatCenterColor: '#1a1a1a',  seatCenterStitch: 'original',
  seatBolsterMat: 'original', seatBolsterColor: '#1a1a1a', seatBolsterStitch: 'original',
};

const $ = id => document.getElementById(id);

const MODE_LABELS = {
  wrap: 'Виниловая оклейка', blackout: 'Затемнение', rims: 'Покраска дисков',
  tint: 'Тонировка стёкол', reangle: 'Смена ракурса', parts: 'Замена деталей',
  wheels: 'Замена дисков', custom: 'Свой запрос',
  interior: 'Салон',
};

// ── Экраны ────────────────────────────────────────────────
function showScreen(id) {
  document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
  $(id).classList.add('active');
}

// ── Выбор режима на стартовом экране ─────────────────────
document.querySelectorAll('.mode-card').forEach(card => {
  card.addEventListener('click', () => {
    state.mode = card.dataset.mode;
    activateMode(state.mode);
    showScreen('screen-editor');
  });
});

function activateMode(mode) {
  // скрываем все панели настроек
  document.querySelectorAll('.settings-panel').forEach(p => p.style.display = 'none');
  $(`settings-${mode}`).style.display = 'flex';
  $('sidebarModeLabel').textContent = MODE_LABELS[mode] || mode;
}

$('btnBack').addEventListener('click', () => {
  showScreen('screen-start');
});

// ── Загрузка файла ────────────────────────────────────────
(function initUpload() {
  const area  = $('dzCar');
  const input = $('fileInput');

  const handle = file => {
    if (!file || !file.type.startsWith('image/')) return;
    if (state.carObjectUrl) URL.revokeObjectURL(state.carObjectUrl);
    state.carFile      = file;
    state.workingFile  = file;
    state.carObjectUrl = URL.createObjectURL(file);
    state.editCount    = 0;
    // Сбрасываем историю и добавляем оригинал
    _history.length    = 0;
    _activeHistIdx     = -1;
    $('historyStrip').style.display = 'none';
    historyAdd(state.carObjectUrl, file, 'Оригинал', true);
    updateLayerBadge();
    $('thumbImg').src  = state.carObjectUrl;
    $('uploadEmpty').style.display = 'none';
    $('uploadThumb').style.display = 'block';
    // показываем placeholder в viewer
    $('viewerPlaceholder').style.display = 'none';
    $('compareWrap').style.display = 'none';
    $('viewerLoading').style.display = 'none';
    $('resultBar').style.display = 'none';
    updateBtns();
  };

  area.addEventListener('click', e => {
    if (e.target === $('thumbReplace') || e.target.closest('#thumbReplace')) return;
    input.click();
  });
  $('thumbReplace').addEventListener('click', e => { e.stopPropagation(); input.click(); });
  input.addEventListener('change', () => handle(input.files[0]));
  area.addEventListener('dragover',  e => { e.preventDefault(); area.classList.add('dragover'); });
  area.addEventListener('dragleave', () => area.classList.remove('dragover'));
  area.addEventListener('drop', e => {
    e.preventDefault(); area.classList.remove('dragover');
    handle(e.dataTransfer.files[0]);
  });
})();

// ── Finish chips (wrap) ───────────────────────────────────
$('finishChips').querySelectorAll('.fchip').forEach(btn => {
  btn.addEventListener('click', () => {
    $('finishChips').querySelectorAll('.fchip').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.selectedFinish = btn.dataset.val;
    // Перерендерим свотчи с новым финишем и сбросим выбор
    state.selectedColor = null;
    $('selPill').style.display = 'none';
    rerenderSwatches();
    updateBtns();
  });
});

// ── Color tabs ────────────────────────────────────────────
document.querySelectorAll('.ctab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.ctab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.ctab-pane').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    $(`ct-${btn.dataset.ct}`).classList.add('active');
    state.useCustomColor = btn.dataset.ct === 'custom';
    state.usePattern     = btn.dataset.ct === 'pattern';
    $('btnWrap').style.display    = state.usePattern ? 'none'  : 'block';
    $('btnPattern').style.display = state.usePattern ? 'block' : 'none';
    updateBtns();
  });
});

// ── Custom color picker ───────────────────────────────────
const colorPicker = $('customColorPicker');
const syncPicker = () => {
  const hex = colorPicker.value;
  $('pickerPreview').style.background = hex;
  $('pickerHex').textContent = hex;
  state.selectedColor     = `Custom ${hex}`;
  state.selectedColorHex  = hex;
  state.selectedColorDesc = `Custom hex color ${hex}, apply this exact color`;
  state.useCustomColor    = true;
  showSelPill(hex, `Свой: ${hex}`, hex);
  updateBtns();
};
colorPicker.addEventListener('input',  syncPicker);
colorPicker.addEventListener('change', syncPicker);

// ── Swatches ──────────────────────────────────────────────
async function loadWrapColors() {
  try {
    const data = await (await fetch(`${API}/api/wrap/colors`)).json();
    renderSwatches(data.colors);
  } catch(e) { console.error('wrap colors', e); }
}

// Глобальный список цветов — нужен для перерендера при смене финиша
let _allColors = [];

// Убирает оригинальный finish-префикс из названия цвета
function stripFinishPrefix(name) {
  return name.replace(/^(Gloss|Matte|Satin|Vibrant Gloss)\s+/i, '').trim();
}

// Возвращает название с текущим выбранным финишем
function applyFinish(name) {
  const base = stripFinishPrefix(name);
  return `${state.selectedFinish} ${base}`;
}

function renderSwatches(colors) {
  _allColors = colors;
  const grid = $('swatchGrid');
  const search = $('colorSearch');

  const render = q => {
    const finish = state.selectedFinish;
    const list = colors.filter(c => {
      const display = applyFinish(c.name);
      return display.toLowerCase().includes(q.toLowerCase());
    });
    grid.innerHTML = list.map(c => {
      const displayName = applyFinish(c.name);
      const bg = guessColor(c.name);
      return `<div class="swatch" title="${displayName}"
                   data-name="${c.name}" data-desc="${c.description}"
                   style="background:${bg}"></div>`;
    }).join('');
    grid.querySelectorAll('.swatch').forEach(sw => {
      sw.addEventListener('click', () => {
        grid.querySelectorAll('.swatch').forEach(s => s.classList.remove('active'));
        sw.classList.add('active');
        // Сохраняем оригинальное название — main.py сам подставит нужный finish
        state.selectedColor     = sw.dataset.name;
        state.selectedColorHex  = null;
        state.selectedColorDesc = sw.dataset.desc;
        state.useCustomColor    = false;
        const displayName = applyFinish(sw.dataset.name);
        showSelPill(sw.style.background, displayName, sw.style.background);
        updateBtns();
      });
    });
  };

  search.addEventListener('input', () => render(search.value));
  render('');
}

function rerenderSwatches() {
  if (!_allColors.length) return;
  const q = $('colorSearch').value || '';
  const finish = state.selectedFinish;
  const grid = $('swatchGrid');
  const list = _allColors.filter(c =>
    applyFinish(c.name).toLowerCase().includes(q.toLowerCase())
  );
  grid.innerHTML = list.map(c => {
    const displayName = applyFinish(c.name);
    const bg = guessColor(c.name);
    return `<div class="swatch" title="${displayName}"
                 data-name="${c.name}" data-desc="${c.description}"
                 style="background:${bg}"></div>`;
  }).join('');
  grid.querySelectorAll('.swatch').forEach(sw => {
    sw.addEventListener('click', () => {
      grid.querySelectorAll('.swatch').forEach(s => s.classList.remove('active'));
      sw.classList.add('active');
      state.selectedColor     = sw.dataset.name;
      state.selectedColorHex  = null;
      state.selectedColorDesc = sw.dataset.desc;
      state.useCustomColor    = false;
      showSelPill(sw.style.background, applyFinish(sw.dataset.name), sw.style.background);
      updateBtns();
    });
  });
}

function guessColor(n) {
  n = n.toLowerCase();
  if (n.includes('black'))  return '#111';
  if (n.includes('white'))  return '#f2f2f2';
  if (n.includes('red'))    return '#c0392b';
  if (n.includes('orange')) return '#e67e22';
  if (n.includes('yellow')) return '#f1c40f';
  if (n.includes('green'))  return '#27ae60';
  if (n.includes('teal') || n.includes('cyan')) return '#16a085';
  if (n.includes('blue'))   return '#2980b9';
  if (n.includes('purple') || n.includes('fuchsia')) return '#8e44ad';
  if (n.includes('copper') || n.includes('bronze'))  return '#cd7f32';
  if (n.includes('gold'))   return '#b8860b';
  if (n.includes('silver') || n.includes('alumin'))  return '#bdc3c7';
  if (n.includes('grey') || n.includes('gray'))       return '#666';
  if (n.includes('pearl'))  return '#f5f0e8';
  if (n.includes('flip') || n.includes('chameleon')) return 'linear-gradient(135deg,#f00,#0f0,#00f)';
  return '#777';
}

function showSelPill(bg, name, dot) {
  const pill = $('selPill');
  pill.style.display = 'inline-flex';
  $('selDot').style.background = dot || bg;
  $('selName').textContent = name;
}
$('selClear').addEventListener('click', () => {
  state.selectedColor = null; state.selectedColorHex = null;
  $('selPill').style.display = 'none';
  $('swatchGrid').querySelectorAll('.swatch').forEach(s => s.classList.remove('active'));
  updateBtns();
});

// ── Rim colors ────────────────────────────────────────────
async function loadRimColors() {
  try {
    const data = await (await fetch(`${API}/api/rims/colors`)).json();
    const grid = $('rimGrid');
    grid.innerHTML = data.colors.map(c =>
      `<button class="rim-btn" data-name="${c.name}">
         <span class="rim-dot" style="background:${c.value}"></span>
         <span>${c.name}</span>
       </button>`
    ).join('');
    grid.querySelectorAll('.rim-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        grid.querySelectorAll('.rim-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.rimColor = btn.dataset.name;
        updateBtns();
      });
    });
  } catch(e) { console.error('rim colors', e); }
}

// ── Blackout options ──────────────────────────────────────
$('blackoutList').querySelectorAll('.opt-row').forEach(btn => {
  btn.addEventListener('click', () => {
    $('blackoutList').querySelectorAll('.opt-row').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.blackoutTarget = btn.dataset.val;
  });
});

// ── Reangle ───────────────────────────────────────────────
$('viewGrid').querySelectorAll('.vbtn').forEach(btn => {
  btn.addEventListener('click', () => {
    $('viewGrid').querySelectorAll('.vbtn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.reangleView = btn.dataset.val;
    updateBtns();
  });
});
$('lightGrid').querySelectorAll('.lbtn').forEach(btn => {
  btn.addEventListener('click', () => {
    $('lightGrid').querySelectorAll('.lbtn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.lightingMode = btn.dataset.val;
    updateBtns();
  });
});

// ── VLT presets ───────────────────────────────────────────
$('sidePresets').querySelectorAll('.tpreset').forEach(btn => {
  btn.addEventListener('click', () => {
    $('sidePresets').querySelectorAll('.tpreset').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.sideVlt = parseInt(btn.dataset.vlt);
  });
});
$('windPresets').querySelectorAll('.tpreset').forEach(btn => {
  btn.addEventListener('click', () => {
    $('windPresets').querySelectorAll('.tpreset').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.windVlt = parseInt(btn.dataset.vlt);
  });
});

$('windCheck').addEventListener('change', () => {
  const on = $('windCheck').checked;
  $('windGroup').classList.toggle('disabled', !on);
});

// ── Parts ─────────────────────────────────────────────────
$('partsList').querySelectorAll('.opt-row').forEach(btn => {
  btn.addEventListener('click', () => {
    $('partsList').querySelectorAll('.opt-row').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.partsText = btn.dataset.text;
    updateBtns();
  });
});
$('partsCustomText').addEventListener('input', () => {
  const v = $('partsCustomText').value.trim();
  if (v) state.partsText = v;
  else {
    // restore from selected preset
    const active = $('partsList').querySelector('.opt-row.active');
    if (active) state.partsText = active.dataset.text;
  }
  updateBtns();
});
// init default parts selection
state.partsText = $('partsList').querySelector('.opt-row.active').dataset.text;

// ── Pattern upload (wrap mode) ────────────────────────────
(function initPatternUpload() {
  const area  = $('patternUploadArea');
  const input = $('patternInput');

  const handle = file => {
    if (!file || !file.type.startsWith('image/')) return;
    state.patternFile = file;
    $('patternImg').src = URL.createObjectURL(file);
    $('patternEmpty').style.display = 'none';
    $('patternThumb').style.display = 'flex';
    updateBtns();
  };

  area.addEventListener('click', e => {
    if (e.target === $('patternClear') || e.target.closest('#patternClear')) return;
    input.click();
  });
  input.addEventListener('change', () => handle(input.files[0]));
  area.addEventListener('dragover',  e => { e.preventDefault(); area.classList.add('dragover'); });
  area.addEventListener('dragleave', () => area.classList.remove('dragover'));
  area.addEventListener('drop', e => {
    e.preventDefault(); area.classList.remove('dragover');
    handle(e.dataTransfer.files[0]);
  });

  $('patternClear').addEventListener('click', e => {
    e.stopPropagation();
    state.patternFile = null;
    $('patternImg').src = '';
    $('patternEmpty').style.display = 'flex';
    $('patternThumb').style.display = 'none';
    input.value = '';
    updateBtns();
  });
})();

// Mirrors / Rockers option buttons
$('mirrorsOpts').addEventListener('click', e => {
  const btn = e.target.closest('.popt'); if (!btn) return;
  $('mirrorsOpts').querySelectorAll('.popt').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  state.customMirrors = btn.dataset.val;
  $('mirrorPick').classList.toggle('visible', btn.dataset.val === '2');
});
$('rockersOpts').addEventListener('click', e => {
  const btn = e.target.closest('.popt'); if (!btn) return;
  $('rockersOpts').querySelectorAll('.popt').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  state.customRockers = btn.dataset.val;
  $('rockerPick').classList.toggle('visible', btn.dataset.val === '2');
});
$('mirrorHexInput').addEventListener('input', e => {
  state.mirrorHex = e.target.value;
  $('mirrorHexLabel').textContent = e.target.value;
});
$('rockerHexInput').addEventListener('input', e => {
  state.rockerHex = e.target.value;
  $('rockerHexLabel').textContent = e.target.value;
});

// Pattern color toggle

$('patternColorToggle').addEventListener('change', e => {
  $('patternColorRow').style.display = e.target.checked ? 'block' : 'none';
  $('patternColorTrack').classList.toggle('on', e.target.checked);
});
$('patternColorPick').addEventListener('input', () => {
  if (!$('patternColorText').value.trim())
    $('patternColorText').placeholder = $('patternColorPick').value;
});

$('btnPattern').addEventListener('click', () => {
  if (!state.patternFile) return;
  const desc       = $('patternDesc').value.trim();
  const useColor   = $('patternColorToggle').checked;
  const patternCol = useColor ? ($('patternColorText').value.trim() || $('patternColorPick').value) : '';
  run('/api/pattern', fd => {
    fd.append('pattern_file', state.patternFile);
    fd.append('finish_name',  state.selectedFinish);
    if (desc)       fd.append('description',   desc);
    if (patternCol) fd.append('pattern_color', patternCol);
  }, `Паттерн ${state.selectedFinish}${desc ? ' — ' + desc : ''}`);
});

// ── Reference image upload (parts mode) ──────────────────
(function initRefUpload() {
  const area  = $('refUploadArea');
  const input = $('refInput');

  const handle = file => {
    if (!file || !file.type.startsWith('image/')) return;
    if (state.refObjectUrl) URL.revokeObjectURL(state.refObjectUrl);
    state.refFile      = file;
    state.refObjectUrl = URL.createObjectURL(file);
    $('refImg').src    = state.refObjectUrl;
    $('refEmpty').style.display = 'none';
    $('refThumb').style.display = 'flex';
  };

  area.addEventListener('click', e => {
    if (e.target === $('refClear') || e.target.closest('#refClear')) return;
    input.click();
  });
  input.addEventListener('change', () => handle(input.files[0]));
  area.addEventListener('dragover',  e => { e.preventDefault(); area.classList.add('dragover'); });
  area.addEventListener('dragleave', () => area.classList.remove('dragover'));
  area.addEventListener('drop', e => {
    e.preventDefault(); area.classList.remove('dragover');
    handle(e.dataTransfer.files[0]);
  });

  $('refClear').addEventListener('click', e => {
    e.stopPropagation();
    if (state.refObjectUrl) URL.revokeObjectURL(state.refObjectUrl);
    state.refFile = null; state.refObjectUrl = null;
    $('refImg').src = '';
    $('refEmpty').style.display = 'flex';
    $('refThumb').style.display = 'none';
    input.value = '';
  });
})();

// ── Custom prompt ─────────────────────────────────────────
$('customPrompt').addEventListener('input', () => {
  let v = $('customPrompt').value;
  if (v.length > 500) v = $('customPrompt').value = v.slice(0, 500);
  $('charCount').textContent = v.length;
  updateBtns();
});
document.querySelectorAll('.ex-pill').forEach(p => {
  p.addEventListener('click', () => {
    $('customPrompt').value = p.dataset.text;
    $('charCount').textContent = p.dataset.text.length;
    updateBtns();
  });
});

// ── Button states ─────────────────────────────────────────
function updateBtns() {
  const f = !!state.carFile;
  const color = state.selectedColor || state.useCustomColor;
  $('btnWrap').disabled     = !(f && color);
  $('btnPattern').disabled  = !(f && state.patternFile);
  $('btnBlackout').disabled = !f;
  $('btnRims').disabled     = !(f && state.rimColor);
  $('btnTint').disabled     = !f;
  $('btnReangle').disabled  = !(f && (state.reangleView || state.lightingMode));
  const activePartEl = $('partsList').querySelector('.opt-row.active');
  const activePartKey = activePartEl ? activePartEl.dataset.part : '';
  const refRequired = ['wheels_free', 'front_bumper_free', 'front_bumper'].includes(activePartKey);
  const partsReady = refRequired
    ? (f && !!state.refFile)
    : (f && state.partsText);
  $('btnParts').disabled = !partsReady;
  $('btnWheels').disabled   = !f;
  $('btnCustom').disabled   = !(f && $('customPrompt').value.trim());
  $('btnInterior').disabled = !f;
}

// ── History strip ─────────────────────────────────────────
const _history = []; // [{url, file, label, isOriginal}]
let _activeHistIdx = -1;

function historyAdd(url, file, label, isOriginal) {
  _history.push({ url, file, label, isOriginal: !!isOriginal });
  _activeHistIdx = _history.length - 1;
  renderHistory();
  $('historyStrip').style.display = 'block';
}

function renderHistory() {
  const scroll = $('historyScroll');
  scroll.innerHTML = _history.map((h, i) => `
    <div class="hist-item${i === _activeHistIdx ? ' active' : ''}${h.isOriginal ? ' is-original' : ''}" data-idx="${i}">
      <img src="${h.url}" alt="" />
      <div class="hist-label">${h.label}</div>
    </div>
  `).join('');
  scroll.querySelectorAll('.hist-item').forEach(el => {
    el.addEventListener('click', () => selectHistory(+el.dataset.idx));
  });
  // Скроллим к последнему
  setTimeout(() => scroll.scrollLeft = scroll.scrollWidth, 50);
}

function selectHistory(idx) {
  const h = _history[idx];
  if (!h) return;
  _activeHistIdx = idx;
  state.workingFile = h.file;
  state.resultUrl   = h.url;
  renderHistory();
  // "До" — предыдущий элемент истории (или самый первый оригинал)
  const beforeUrl = idx > 0 ? _history[idx - 1].url : state.carObjectUrl;
  $('imgOriginal').src = beforeUrl;
  $('imgResult').src   = h.url;
  $('compareWrap').style.display = 'flex';
  $('resultBar').style.display   = 'flex';
  $('resultLabel').textContent   = h.label;
  $('paintPanel').style.display  = 'none';
  updateLayerBadge();
  initCompare();
}

// ── Layer badge ───────────────────────────────────────────
function updateLayerBadge() {
  const badge = $('layerBadge');
  const resetBtn = $('btnReset');
  if (state.editCount > 0) {
    badge.textContent = `${state.editCount} правк${state.editCount === 1 ? 'а' : state.editCount < 5 ? 'и' : ''}`;
    badge.style.display = 'inline-flex';
    resetBtn.style.display = 'flex';
  } else {
    badge.style.display = 'none';
    resetBtn.style.display = 'none';
  }
}

$('btnReset').addEventListener('click', () => {
  state.workingFile = state.carFile;
  state.editCount   = 0;
  _activeHistIdx    = 0;
  renderHistory();
  updateLayerBadge();
  $('compareWrap').style.display  = 'none';
  $('resultBar').style.display    = 'none';
  $('paintPanel').style.display   = 'none';
  $('viewerPlaceholder').style.display = 'none';
  $('imgOriginal').src = state.carObjectUrl;
  $('imgResult').src   = state.carObjectUrl;
  $('compareWrap').style.display = 'flex';
  $('resultBar').style.display   = 'flex';
  $('resultLabel').textContent   = 'Оригинал восстановлен';
  setStatus('готов', 'ready');
});

// ── Status ────────────────────────────────────────────────
function setStatus(label, mode) {
  $('statusText').textContent = label;
  $('statusDot').className = 'sdot' + (mode === 'ready' ? ' ready' : mode === 'busy' ? ' busy' : '');
}

// ── Loading ───────────────────────────────────────────────
const STAGES = [
  [8,  'Загрузка фото...'],
  [28, 'Финальная обработка...'],
  [54, 'Генерация изображения...'],
  [80, 'Получение результата...'],
  [94, 'Почти готово...'],
];
let _stageTimer;

function showLoading() {
  $('viewerPlaceholder').style.display = 'none';
  $('compareWrap').style.display       = 'none';
  $('viewerLoading').style.display     = 'flex';
  $('resultBar').style.display         = 'none';
  // Show blurred original as stage-photo background
  const bg = $('stagePhotoBg');
  if (state.workingFile) {
    const url = _history[_activeHistIdx]?.url || state.carObjectUrl;
    if (url) bg.style.backgroundImage = `url(${url})`;
  }
  let si = 0;
  const ring = $('loaderRing');
  const next = () => {
    if (si >= STAGES.length) return;
    const [pct, lbl] = STAGES[si++];
    ring.style.setProperty('--p', pct + '%');
    $('loadingTitle').textContent = lbl;
    $('loadingFill').textContent  = pct + '%';
    _stageTimer = setTimeout(next, 2200 + Math.random() * 1500);
  };
  next();
}

function hideLoading(ok) {
  clearTimeout(_stageTimer);
  const ring = $('loaderRing');
  ring.style.setProperty('--p', ok ? '100%' : '0%');
  $('loadingFill').textContent = ok ? '100%' : '';
  setTimeout(() => {
    $('viewerLoading').style.display = 'none';
    if (ok) {
      $('compareWrap').style.display = 'flex';
      $('resultBar').style.display   = 'flex';
    } else {
      if (state.carFile) { /* stay with placeholder hidden */ }
      $('viewerPlaceholder').style.display = 'flex';
    }
  }, 450);
}

// ── Show result ───────────────────────────────────────────
function showResult(url, label, showPaintPanel, beforeUrl) {
  state.resultUrl = url;
  $('imgOriginal').src = beforeUrl || state.carObjectUrl;
  $('imgResult').src   = url;
  $('resultLabel').textContent = label || 'Готово';
  $('paintPanel').style.display = showPaintPanel ? 'block' : 'none';
  initCompare();
}

// ── Paint panel ───────────────────────────────────────────
let _paintColor = 'keep'; // 'keep' = не перекрашивать

$('paintColors').querySelectorAll('.pcol').forEach(btn => {
  if (btn.classList.contains('pcol-picker')) return;
  btn.addEventListener('click', () => {
    $('paintColors').querySelectorAll('.pcol').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    _paintColor = btn.dataset.color;
    $('btnPaintPart').disabled = (_paintColor === 'keep');
  });
});

$('paintColorPicker').addEventListener('input', e => {
  $('paintColors').querySelectorAll('.pcol').forEach(b => b.classList.remove('active'));
  e.target.closest('.pcol-picker').classList.add('active');
  _paintColor = e.target.value; // hex
  $('btnPaintPart').disabled = false;
});

$('btnPaintPart').addEventListener('click', async () => {
  if (!state.resultUrl || _paintColor === 'keep') return;
  // Берём результат как blob → File
  setStatus('обработка...', 'busy');
  showLoading();
  try {
    const blob = await (await fetch(state.resultUrl)).blob();
    const resultFile = new File([blob], 'result.jpg', { type: 'image/jpeg' });
    const activePart = $('partsList').querySelector('.opt-row.active');
    const partKey    = activePart ? activePart.dataset.part : 'front_bumper';
    const partLabel  = activePart ? activePart.querySelector('b').textContent : partKey;
    const colorName  = _paintColor.startsWith('#')
      ? `custom hex color ${_paintColor}`
      : _paintColor;

    const fd = new FormData();
    fd.append('file', resultFile);
    fd.append('part', partKey);
    fd.append('custom_text', `Paint the replaced part in ${colorName} color.`);

    const res = await fetch(`${API}/api/parts`, { method: 'POST', body: fd });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || `HTTP ${res.status}`);
    const data = await res.json();
    const paintResultUrl = `${API}${data.result_url}`;
    const paintBlob = await (await fetch(paintResultUrl)).blob();
    state.workingFile = new File([paintBlob], 'working.jpg', { type: 'image/jpeg' });
    state.editCount++;
    const paintLabel = `${partLabel} → ${colorName}`;
    historyAdd(paintResultUrl, state.workingFile, paintLabel);
    updateLayerBadge();
    hideLoading(true);
    setStatus('готово', 'ready');
    showResult(paintResultUrl, paintLabel, true);
  } catch(e) {
    hideLoading(false);
    setStatus('ошибка', 'idle');
    alert('Ошибка: ' + e.message);
  }
});

// ── Compare ───────────────────────────────────────────────
function initCompare() {
  const divider = $('compareDivider');
  const rWrap   = $('imgResultWrap');
  const wrap    = $('compareWrap');
  let drag = false;
  const setPos = pct => {
    pct = Math.max(2, Math.min(98, pct));
    divider.style.left = pct + '%';
    rWrap.style.clipPath = `inset(0 0 0 ${pct}%)`;
  };
  setPos(50);
  divider.addEventListener('mousedown',  e => { drag = true; e.preventDefault(); });
  divider.addEventListener('touchstart', () => drag = true, { passive: true });
  document.addEventListener('mouseup',  () => drag = false);
  document.addEventListener('touchend', () => drag = false);
  document.addEventListener('mousemove', e => {
    if (!drag) return;
    const r = wrap.getBoundingClientRect();
    setPos((e.clientX - r.left) / r.width * 100);
  });
  document.addEventListener('touchmove', e => {
    if (!drag) return;
    const r = wrap.getBoundingClientRect();
    setPos((e.touches[0].clientX - r.left) / r.width * 100);
  }, { passive: true });
}

function peShowCompare() {
  document.getElementById('peSingleViewWrap').style.display = 'none';
  document.getElementById('peCompareWrap').style.display = 'flex';
  const badge = document.getElementById('peBotCompareBadge');
  if (badge) badge.classList.add('visible');
}

let _peCompareInited = false;
function peInitCompare() {
  if (_peCompareInited) return;
  _peCompareInited = true;
  const divider = document.getElementById('peCompareDivider');
  const rWrap   = document.getElementById('peImgResultWrap');
  const wrap    = document.getElementById('peCompareWrap');
  if (!divider || !rWrap || !wrap) return;
  let drag = false;
  const setPos = pct => {
    pct = Math.max(2, Math.min(98, pct));
    divider.style.left = pct + '%';
    rWrap.style.clipPath = `inset(0 0 0 ${pct}%)`;
  };
  setPos(50);
  divider.addEventListener('mousedown',  e => { drag = true; e.preventDefault(); });
  divider.addEventListener('touchstart', () => drag = true, { passive: true });
  document.addEventListener('mouseup',  () => drag = false);
  document.addEventListener('touchend', () => drag = false);
  document.addEventListener('mousemove', e => {
    if (!drag) return;
    const r = wrap.getBoundingClientRect();
    setPos((e.clientX - r.left) / r.width * 100);
  });
  document.addEventListener('touchmove', e => {
    if (!drag) return;
    const r = wrap.getBoundingClientRect();
    setPos((e.touches[0].clientX - r.left) / r.width * 100);
  }, { passive: true });
}

// ── Run ───────────────────────────────────────────────────
async function run(endpoint, buildFd, label, showPaint) {
  if (!state.workingFile) return;
  // Запоминаем URL текущего рабочего изображения (то, что было ДО генерации)
  const beforeUrl = _history[_activeHistIdx]?.url || state.carObjectUrl;
  setStatus('обработка...', 'busy');
  showLoading();
  try {
    const fd = new FormData();
    fd.append('file', state.workingFile);  // всегда рабочий файл, не оригинал
    buildFd(fd);
    const res = await fetch(`${API}${endpoint}`, { method: 'POST', body: fd });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    const data = await res.json();
    const resultUrl = `${API}${data.result_url}`;

    // Скачиваем результат и делаем его новым рабочим файлом
    const blob = await (await fetch(resultUrl)).blob();
    state.workingFile = new File([blob], 'working.jpg', { type: 'image/jpeg' });
    state.editCount++;
    historyAdd(resultUrl, state.workingFile, label);
    updateLayerBadge();

    hideLoading(true);
    setStatus('готово', 'ready');
    showResult(resultUrl, label, showPaint, beforeUrl);
  } catch(e) {
    hideLoading(false);
    setStatus('ошибка', 'idle');
    alert('Ошибка: ' + e.message);
    console.error(e);
  }
}

// ── Кнопки запуска ────────────────────────────────────────
$('btnWrap').addEventListener('click', () => {
  if (state.useCustomColor) {
    const mLabel = state.customMirrors === '1' ? 'зеркала' : state.customMirrors === '2' ? `зеркала ${state.mirrorHex}` : null;
    const rLabel = state.customRockers === '1' ? 'пороги' : state.customRockers === '2' ? `пороги ${state.rockerHex}` : null;
    const extras = [mLabel, rLabel].filter(Boolean).join(' + ');
    const extrasLabel = extras ? ` + ${extras}` : '';
    run('/api/wrap/custom', fd => {
      fd.append('color_hex',       state.selectedColorHex);
      fd.append('finish_name',     state.selectedFinish);
      fd.append('include_mirrors', state.customMirrors);
      fd.append('include_rockers', state.customRockers);
      fd.append('mirror_hex',      state.mirrorHex);
      fd.append('rocker_hex',      state.rockerHex);
    }, `Wrap — ${state.selectedFinish} ${state.selectedColorHex}${extrasLabel}`);
  } else {
    const name = state.selectedColor;
    const desc = state.selectedColorDesc;
    run('/api/wrap', fd => {
      fd.append('color_name',        name);
      fd.append('color_description', desc);
      fd.append('finish_name',       state.selectedFinish);
    }, `Wrap — ${state.selectedFinish} ${stripFinishPrefix(name)}`);
  }
});

$('btnBlackout').addEventListener('click', () => {
  run('/api/blackout', fd => fd.append('target', state.blackoutTarget),
    `Blackout — ${state.blackoutTarget}`);
});

$('btnRims').addEventListener('click', () => {
  run('/api/rims', fd => fd.append('color_name', state.rimColor),
    `Диски — ${state.rimColor}`);
});

$('btnTint').addEventListener('click', () => {
  run('/api/tint', fd => {
    fd.append('side_vlt', state.sideVlt);
    if ($('windCheck').checked) fd.append('windshield_vlt', state.windVlt);
  }, `Тонировка ${state.sideVlt}% VLT`);
});

$('btnParts').addEventListener('click', () => {
  const activePart = $('partsList').querySelector('.opt-row.active');
  const partKey = activePart ? activePart.dataset.part : 'front_bumper';
  // Сброс paint panel при новом запросе
  _paintColor = 'keep';
  $('paintColors').querySelectorAll('.pcol').forEach((b,i) => b.classList.toggle('active', i===0));
  $('btnPaintPart').disabled = true;
  run('/api/parts', fd => {
    fd.append('part', partKey);
    fd.append('custom_text', $('partsCustomText').value.trim());
    if (state.refFile) fd.append('ref_file', state.refFile);
  }, `Замена: ${activePart ? activePart.querySelector('b').textContent : partKey}`, true);
});

$('btnReangle').addEventListener('click', () => {
  if (state.lightingMode) {
    run('/api/reangle', fd => fd.append('lighting', state.lightingMode), `Освещение — ${state.lightingMode}`);
  } else {
    run('/api/reangle', fd => fd.append('view', state.reangleView), `Ракурс — ${state.reangleView}`);
  }
});

// ── Wheels ────────────────────────────────────────────────

// Финиш
document.querySelectorAll('#wheelFinishList .opt-row').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#wheelFinishList .opt-row').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.wheelFinish = btn.dataset.val;
  });
});

// Размер
document.querySelectorAll('#wheelSizeChips .fchip').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#wheelSizeChips .fchip').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.wheelSize = btn.dataset.val;
  });
});

// Fitment
document.querySelectorAll('#wheelFitmentList .opt-row').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#wheelFitmentList .opt-row').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.wheelFitment = btn.dataset.val;
  });
});

// Caliper color
$('caliperColorPick').addEventListener('input', e => {
  $('caliperPreview').style.background = e.target.value;
  $('caliperHex').textContent = e.target.value;
});

// Референс диска
$('wheelRefArea').addEventListener('click', () => $('wheelRefInput').click());
$('wheelRefInput').addEventListener('change', e => {
  const f = e.target.files[0]; if (!f) return;
  state.wheelRefFile = f;
  const url = URL.createObjectURL(f);
  $('wheelRefImg').src = url;
  $('wheelRefEmpty').style.display = 'none';
  $('wheelRefThumb').style.display = 'flex';
  updateBtns();
});
$('wheelRefClear').addEventListener('click', e => {
  e.stopPropagation();
  state.wheelRefFile = null;
  $('wheelRefInput').value = '';
  $('wheelRefEmpty').style.display = 'flex';
  $('wheelRefThumb').style.display = 'none';
  updateBtns();
});

$('btnWheels').addEventListener('click', () => {
  const label = `Диски — ${state.wheelFinish} / ${state.wheelSize} / ${state.wheelFitment}`;
  run('/api/wheels', fd => {
    fd.append('finish',       state.wheelFinish);
    fd.append('wheel_size',   state.wheelSize);
    fd.append('fitment',      state.wheelFitment);
    fd.append('caliper_color', $('caliperColorPick').value);
    fd.append('custom_prompt', $('wheelCustomText').value.trim());
    if (state.wheelRefFile) fd.append('ref_file', state.wheelRefFile);
  }, label);
});


$('btnCustom').addEventListener('click', () => {
  run('/api/custom', fd => fd.append('instruction', $('customPrompt').value.trim()), 'Custom');
});

// ── Interior ──────────────────────────────────────────────

const INT_REF_LABELS = {
  all:     'Загрузить референс интерьера',
  seats:   'Загрузить референс сидений',
  wheel:   'Загрузить референс руля',
  doors:   'Загрузить референс дверных карт',
  ceiling: 'Загрузить референс потолка',
  dash:    'Загрузить референс торпедо',
  console: 'Загрузить референс консоли',
  shifter: 'Загрузить референс ручки КПП',
  trim:    'Загрузить референс вставок',
};

// Показ/скрытие блоков в зависимости от выбранного элемента
function _updateInteriorSections() {
  const el = state.interiorEl;
  const isDoors = el === 'doors';
  const isSeats = el === 'seats';
  const isAll   = el === 'all';
  const showTopLevel = !isDoors && !isSeats;
  $('interiorMatSection').style.display    = showTopLevel ? '' : 'none';
  $('interiorStitchSection').style.display = showTopLevel ? '' : 'none';
  $('interiorColorSection').style.display  = showTopLevel ? '' : 'none';
  $('interiorDoorsZones').style.display = (isDoors || isAll) ? '' : 'none';
  $('interiorSeatsZones').style.display = (isSeats || isAll) ? '' : 'none';
  $('intAllToggles').style.display      = isAll ? '' : 'none';
}

// Конфигурация подзон
const SUBZONE_CONFIG = {
  doorSoft:    { matKey:'doorSoftMat',    colorKey:'doorSoftColor',    stitchKey:'doorSoftStitch',    hasStitch:true  },
  doorHard:    { matKey:'doorHardMat',    colorKey:'doorHardColor',    stitchKey:null,                hasStitch:false },
  seatCenter:  { matKey:'seatCenterMat',  colorKey:'seatCenterColor',  stitchKey:'seatCenterStitch',  hasStitch:true  },
  seatBolster: { matKey:'seatBolsterMat', colorKey:'seatBolsterColor', stitchKey:'seatBolsterStitch', hasStitch:true  },
};

function _updateSubzoneSections(zoneKey) {
  const cfg  = SUBZONE_CONFIG[zoneKey];
  const mat  = state[cfg.matKey];
  const isHard = mat === 'carbon' || mat === 'wood' || mat === 'metal';
  const isOrig = mat === 'original';
  if (cfg.hasStitch) {
    $(`${zoneKey}StitchSection`).style.display = (!isOrig && !isHard) ? '' : 'none';
  }
  $(`${zoneKey}ColorSection`).style.display = isHard ? 'none' : '';
}

function initSubzoneMat(zoneKey) {
  const cfg = SUBZONE_CONFIG[zoneKey];
  $(`${zoneKey}MatList`).querySelectorAll('.opt-row').forEach(btn => {
    btn.addEventListener('click', () => {
      $(`${zoneKey}MatList`).querySelectorAll('.opt-row').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      state[cfg.matKey] = btn.dataset.mat;
      _updateSubzoneSections(zoneKey);
    });
  });
  if (cfg.hasStitch) {
    $(`${zoneKey}StitchChips`)?.querySelectorAll('.fchip').forEach(btn => {
      btn.addEventListener('click', () => {
        $(`${zoneKey}StitchChips`).querySelectorAll('.fchip').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state[cfg.stitchKey] = btn.dataset.val;
      });
    });
  }
  $(`${zoneKey}ColorPick`)?.addEventListener('input', e => { state[cfg.colorKey] = e.target.value; });
}

// Выбор элемента
$('interiorElList').querySelectorAll('.opt-row').forEach(btn => {
  btn.addEventListener('click', () => {
    $('interiorElList').querySelectorAll('.opt-row').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.interiorEl = btn.dataset.el;
    $('intRefLabel').textContent = INT_REF_LABELS[state.interiorEl] || 'Загрузить референс';
    _updateInteriorSections();
  });
});

// Тоглы руля и торпедо
$('intWheelOpts').addEventListener('click', e => {
  const btn = e.target.closest('.popt'); if (!btn) return;
  $('intWheelOpts').querySelectorAll('.popt').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  state.interiorWheel = btn.dataset.val;
});
$('intDashOpts').addEventListener('click', e => {
  const btn = e.target.closest('.popt'); if (!btn) return;
  $('intDashOpts').querySelectorAll('.popt').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  state.interiorDash = btn.dataset.val;
});
$('intShifterOpts').addEventListener('click', e => {
  const btn = e.target.closest('.popt'); if (!btn) return;
  $('intShifterOpts').querySelectorAll('.popt').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  state.interiorShifter = btn.dataset.val;
});

// Выбор материала — обновляет видимость строчки и color picker
function _updateIntMatSections() {
  const mat    = state.interiorMat;
  const isOrig = mat === 'original';
  const isHard = mat === 'carbon' || mat === 'wood' || mat === 'metal';
  // Строчка — только мягкие не-оригинальные материалы
  $('interiorStitchSection').style.display = (!isOrig && !isHard) ? '' : 'none';
  // Color picker — всегда кроме карбон/дерево/металл (для Оригинал тоже показываем)
  $('interiorColorSection').style.display  = isHard ? 'none' : '';
}

$('interiorMatList').querySelectorAll('.opt-row').forEach(btn => {
  btn.addEventListener('click', () => {
    $('interiorMatList').querySelectorAll('.opt-row').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.interiorMat = btn.dataset.mat;
    _updateIntMatSections();
  });
});

// Color picker
$('intColorPick').addEventListener('input', e => {
  $('intColorPreview').style.background = e.target.value;
  $('intColorHex').textContent = e.target.value;
});

// Строчка
$('interiorStitchChips').querySelectorAll('.fchip').forEach(btn => {
  btn.addEventListener('click', () => {
    $('interiorStitchChips').querySelectorAll('.fchip').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.interiorStitch = btn.dataset.val;
  });
});

// Референс интерьера
(function initIntRefUpload() {
  const area  = $('intRefArea');
  const input = $('intRefInput');

  const handle = file => {
    if (!file || !file.type.startsWith('image/')) return;
    state.interiorRefFile = file;
    $('intRefImg').src = URL.createObjectURL(file);
    $('intRefEmpty').style.display = 'none';
    $('intRefThumb').style.display = 'flex';
  };

  area.addEventListener('click', e => {
    if (e.target === $('intRefClear') || e.target.closest('#intRefClear')) return;
    input.click();
  });
  input.addEventListener('change', () => handle(input.files[0]));
  area.addEventListener('dragover',  e => { e.preventDefault(); area.classList.add('dragover'); });
  area.addEventListener('dragleave', () => area.classList.remove('dragover'));
  area.addEventListener('drop', e => {
    e.preventDefault(); area.classList.remove('dragover');
    handle(e.dataTransfer.files[0]);
  });

  $('intRefClear').addEventListener('click', e => {
    e.stopPropagation();
    state.interiorRefFile = null;
    $('intRefImg').src = '';
    input.value = '';
    $('intRefEmpty').style.display = 'flex';
    $('intRefThumb').style.display = 'none';
  });
})();

// Инициализируем видимость секций по дефолтному материалу/элементу
_updateIntMatSections();
_updateInteriorSections();
['doorSoft', 'doorHard', 'seatCenter', 'seatBolster'].forEach(initSubzoneMat);
['doorSoft', 'doorHard', 'seatCenter', 'seatBolster'].forEach(_updateSubzoneSections);

$('btnInterior').addEventListener('click', () => {
  const mat      = state.interiorMat;
  const isHard   = mat === 'carbon' || mat === 'wood' || mat === 'metal';
  const colorHex = !isHard && $('intColorPick').value !== '#1a1a1a' ? $('intColorPick').value : '';
  const label  = `Салон — ${state.interiorEl} / ${mat}`;
  run('/api/interior', fd => {
    fd.append('element',        state.interiorEl);
    fd.append('material',       mat);
    fd.append('stitch_color',   (isHard || mat === 'original' || state.interiorStitch === 'original') ? '' : state.interiorStitch);
    fd.append('color_hex',      colorHex);
    fd.append('include_wheel',   state.interiorWheel);
    fd.append('include_dash',    state.interiorDash);
    fd.append('include_shifter', state.interiorShifter);
    if (state.interiorEl === 'doors' || state.interiorEl === 'all') {
      fd.append('door_soft_mat',    state.doorSoftMat);
      fd.append('door_soft_color',  state.doorSoftColor !== '#1a1a1a' ? state.doorSoftColor : '');
      fd.append('door_soft_stitch', state.doorSoftStitch === 'original' ? '' : state.doorSoftStitch);
      fd.append('door_hard_mat',    state.doorHardMat);
      fd.append('door_hard_color',  state.doorHardColor !== '#1a1a1a' ? state.doorHardColor : '');
    }
    if (state.interiorEl === 'seats' || state.interiorEl === 'all') {
      fd.append('seat_center_mat',     state.seatCenterMat);
      fd.append('seat_center_color',   state.seatCenterColor !== '#1a1a1a' ? state.seatCenterColor : '');
      fd.append('seat_center_stitch',  state.seatCenterStitch === 'original' ? '' : state.seatCenterStitch);
      fd.append('seat_bolster_mat',    state.seatBolsterMat);
      fd.append('seat_bolster_color',  state.seatBolsterColor !== '#1a1a1a' ? state.seatBolsterColor : '');
      fd.append('seat_bolster_stitch', state.seatBolsterStitch === 'original' ? '' : state.seatBolsterStitch);
    }
    fd.append('custom_text',    $('interiorCustomText').value.trim());
    if (state.interiorRefFile) fd.append('ref_file', state.interiorRefFile);
  }, label);
});

$('btnEnhance').addEventListener('click', () => {
  if (!state.workingFile) return;
  run('/api/enhance', fd => {}, 'Улучшение качества');
});

$('btnDownload').addEventListener('click', () => {
  if (!state.resultUrl) return;
  const a = document.createElement('a');
  a.href = state.resultUrl; a.download = `restyle_${Date.now()}.jpg`; a.click();
});

$('btnAgain').addEventListener('click', () => {
  $('compareWrap').style.display  = 'none';
  $('resultBar').style.display    = 'none';
  $('paintPanel').style.display   = 'none';
  if (state.carFile) {
    $('viewerPlaceholder').style.display = 'none';
  } else {
    $('viewerPlaceholder').style.display = 'flex';
  }
  setStatus('готов', 'ready');
});

// ── Init ──────────────────────────────────────────────────
loadWrapColors();
loadRimColors();
setStatus('готов', 'ready');

/* ============================================================
   EYEDROPPER — pick color from uploaded photo
   Works for any input[type=color] inside .picker-row
   ============================================================ */
(function initEyedropper() {
  let targetInput = null;   // the color input that triggered the modal
  let pickedColor = '#000000';

  const modal    = $('eyedropperModal');
  const canvas   = $('eyedropCanvas');
  const ctx      = canvas.getContext('2d');
  const wrap     = $('eyedropCanvasWrap');
  const upload   = $('eyedropUpload');
  const fileInput = $('eyedropFileInput');
  const cursor   = $('eyedropCursor');
  const footer   = $('eyedropFooter');
  const swatch   = $('eyedropSwatch');
  const hexEl    = $('eyedropHex');

  // Add eyedropper + reset buttons to every .picker-row that has input[type=color]
  document.querySelectorAll('.picker-row, .subzone-body .picker-row').forEach(row => {
    if (row.querySelector('.eyedrop-btn')) return; // already processed
    const colorInput = row.querySelector('input[type="color"]');
    if (!colorInput) return;
    const defaultVal = colorInput.defaultValue || colorInput.value;

    // Reset button
    const resetBtn = document.createElement('button');
    resetBtn.className = 'eyedrop-btn color-reset-btn';
    resetBtn.title = 'Сбросить цвет';
    resetBtn.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
      <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
      <path d="M3 3v5h5"/>
    </svg>`;
    resetBtn.addEventListener('click', () => {
      colorInput.value = defaultVal;
      colorInput.dispatchEvent(new Event('input', { bubbles: true }));
    });
    row.appendChild(resetBtn);

    // Eyedropper button
    const eyeBtn = document.createElement('button');
    eyeBtn.className = 'eyedrop-btn';
    eyeBtn.title = 'Взять цвет из фото';
    eyeBtn.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
      <path d="M2 22l4-4M15.5 3.5l5 5-9 9-5-5 9-9z"/>
      <path d="M3 21l3-3 2 2-3 3-2-2z"/>
    </svg>`;
    eyeBtn.addEventListener('click', () => openModal(colorInput));
    row.appendChild(eyeBtn);
  });

  function openModal(inputEl) {
    targetInput = inputEl;
    // Reset state
    wrap.style.display = 'none';
    upload.style.display = 'flex';
    footer.style.display = 'none';
    fileInput.value = '';
    modal.style.display = 'flex';
  }

  function closeModal() {
    modal.style.display = 'none';
    targetInput = null;
  }

  $('eyedropClose').addEventListener('click', closeModal);
  modal.addEventListener('click', e => { if (e.target === modal) closeModal(); });

  // Upload area click
  upload.addEventListener('click', () => fileInput.click());
  upload.addEventListener('dragover', e => { e.preventDefault(); upload.style.background = 'rgb(255 255 255 / 0.07)'; });
  upload.addEventListener('dragleave', () => { upload.style.background = ''; });
  upload.addEventListener('drop', e => {
    e.preventDefault(); upload.style.background = '';
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('image/')) loadImage(file);
  });
  fileInput.addEventListener('change', () => {
    if (fileInput.files[0]) loadImage(fileInput.files[0]);
  });

  function loadImage(file) {
    const img = new Image();
    img.onload = () => {
      canvas.width  = img.naturalWidth;
      canvas.height = img.naturalHeight;
      ctx.drawImage(img, 0, 0);
      upload.style.display = 'none';
      wrap.style.display = 'block';
    };
    img.src = URL.createObjectURL(file);
  }

  // Pick color on canvas click
  canvas.addEventListener('click', e => {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width  / rect.width;
    const scaleY = canvas.height / rect.height;
    const x = Math.round((e.clientX - rect.left)  * scaleX);
    const y = Math.round((e.clientY - rect.top)   * scaleY);
    const [r, g, b] = ctx.getImageData(x, y, 1, 1).data;
    pickedColor = '#' + [r, g, b].map(v => v.toString(16).padStart(2, '0')).join('');
    swatch.style.background = pickedColor;
    hexEl.textContent = pickedColor;
    footer.style.display = 'flex';
  });

  // Move cursor dot
  canvas.addEventListener('mousemove', e => {
    const rect = canvas.getBoundingClientRect();
    cursor.style.display = 'block';
    cursor.style.left = (e.clientX - rect.left) + 'px';
    cursor.style.top  = (e.clientY - rect.top)  + 'px';
  });
  canvas.addEventListener('mouseleave', () => { cursor.style.display = 'none'; });

  // Apply picked color to target input
  $('eyedropApply').addEventListener('click', () => {
    if (!targetInput) return;
    targetInput.value = pickedColor;
    targetInput.dispatchEvent(new Event('input', { bubbles: true }));
    closeModal();
  });
})();

/* ============================================================
   PHOTO EDITOR (local, no AI)
   ============================================================ */
(function initPhotoEditor() {

  // ── State ──────────────────────────────────────────
  const pe = {
    sourceImg:   null,
    rotation:    0,
    flipH:       false,
    flipV:       false,
    brightness:  0,
    contrast:    0,
    saturation:  0,
    exposure:    0,
    shadows:     0,
    sharpness:   0,
    warmth:      0,
    tint:        0,
    cropping:    false,
    cropStart:   null,
    cropRect:    null,
    cropAspect:  'free',
    hasImage:    false,
  };

  const canvas      = document.getElementById('peCanvas');
  const cropOverlay = document.getElementById('peCropOverlay');
  const ctx         = canvas.getContext('2d');
  const cropCtx     = cropOverlay.getContext('2d');

  // ── Navigation ─────────────────────────────────────
  document.getElementById('btnOpenPhotoEditor').addEventListener('click', () => {
    showScreen('screen-photo-editor');
  });
  document.getElementById('btnPhotoEditorBack').addEventListener('click', () => {
    showScreen('screen-start');
  });

  // ── Upload ─────────────────────────────────────────
  const uploadArea  = document.getElementById('peUploadArea');
  const fileInput   = document.getElementById('peFileInput');
  const uploadEmpty = document.getElementById('peUploadEmpty');
  const uploadThumb = document.getElementById('peUploadThumb');
  const thumbImg    = document.getElementById('peThumbImg');

  const loadImage = file => {
    if (!file || !file.type.startsWith('image/')) return;
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      pe.sourceImg   = img;
      pe.originalImg = img;  // всегда оригинал с диска
      pe.rotation  = 0;
      pe.flipH     = false;
      pe.flipV     = false;
      resetColorSliders();
      pe.cropRect  = null;
      pe.hasImage  = true;
      pe.isDirty   = false;
      thumbImg.src = url;
      uploadEmpty.style.display = 'none';
      uploadThumb.style.display = 'block';
      document.getElementById('pePlaceholder').style.display = 'none';
      document.getElementById('peCompareWrap').style.display = 'none';
      document.getElementById('peSingleView').src = url;
      document.getElementById('peSingleViewWrap').style.display = 'block';
      document.getElementById('peImgOriginal').src = url;
      document.getElementById('btnPeSave').disabled = false;
      document.getElementById('btnPeReset').disabled = false;
      document.getElementById('btnPeEnhance').disabled = false;
      renderCanvas();
      peInitCompare();
    };
    img.src = url;
  };

  uploadArea.addEventListener('click', e => {
    if (e.target === document.getElementById('peThumbReplace') ||
        e.target.closest('#peThumbReplace')) return;
    fileInput.click();
  });
  document.getElementById('peThumbReplace').addEventListener('click', e => {
    e.stopPropagation(); fileInput.click();
  });
  fileInput.addEventListener('change', () => loadImage(fileInput.files[0]));
  uploadArea.addEventListener('dragover', e => { e.preventDefault(); uploadArea.classList.add('dragover'); });
  uploadArea.addEventListener('dragleave', () => uploadArea.classList.remove('dragover'));
  uploadArea.addEventListener('drop', e => {
    e.preventDefault(); uploadArea.classList.remove('dragover');
    loadImage(e.dataTransfer.files[0]);
  });

  // ── Render ─────────────────────────────────────────
  function renderCanvas() {
    if (!pe.sourceImg) return;
    const img = pe.sourceImg;
    const rotated = pe.rotation % 180 !== 0;
    const srcW = img.naturalWidth;
    const srcH = img.naturalHeight;
    const outW = rotated ? srcH : srcW;
    const outH = rotated ? srcW : srcH;

    canvas.width  = outW;
    canvas.height = outH;

    ctx.save();
    ctx.translate(outW / 2, outH / 2);
    ctx.rotate(pe.rotation * Math.PI / 180);
    ctx.scale(pe.flipH ? -1 : 1, pe.flipV ? -1 : 1);
    ctx.drawImage(img, -srcW / 2, -srcH / 2, srcW, srcH);
    ctx.restore();

    applyFilters();
    drawCropOverlay();
  }

  // ── Filters ────────────────────────────────────────
  function applyFilters() {
    const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const d = imgData.data;

    const brightness  = pe.brightness / 100;
    const contrast    = pe.contrast   / 100;
    const saturation  = pe.saturation / 100;
    const exposure    = pe.exposure   / 100;
    const shadows     = pe.shadows    / 100;
    const warmth      = pe.warmth     / 100;
    const tint        = pe.tint       / 100;

    const contrastFactor = contrast >= 0 ? 1 + contrast * 2 : 1 + contrast;
    const expMult = Math.pow(2, exposure * 2);

    for (let i = 0; i < d.length; i += 4) {
      let r = d[i] / 255;
      let g = d[i+1] / 255;
      let b = d[i+2] / 255;

      r *= expMult; g *= expMult; b *= expMult;
      r += brightness; g += brightness; b += brightness;

      if (shadows > 0) {
        r += (1 - r) * shadows * 0.4 * (1 - r);
        g += (1 - g) * shadows * 0.4 * (1 - g);
        b += (1 - b) * shadows * 0.4 * (1 - b);
      } else if (shadows < 0) {
        r += r * shadows * 0.6;
        g += g * shadows * 0.6;
        b += b * shadows * 0.6;
      }

      r = (r - 0.5) * contrastFactor + 0.5;
      g = (g - 0.5) * contrastFactor + 0.5;
      b = (b - 0.5) * contrastFactor + 0.5;

      r += warmth * 0.15; b -= warmth * 0.15;
      g += tint * 0.10; r -= tint * 0.05; b -= tint * 0.05;

      const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
      r = lum + (r - lum) * (1 + saturation);
      g = lum + (g - lum) * (1 + saturation);
      b = lum + (b - lum) * (1 + saturation);

      d[i]   = Math.max(0, Math.min(255, r * 255 + 0.5));
      d[i+1] = Math.max(0, Math.min(255, g * 255 + 0.5));
      d[i+2] = Math.max(0, Math.min(255, b * 255 + 0.5));
    }

    ctx.putImageData(imgData, 0, 0);

    if (pe.sharpness > 0) applySharpness(pe.sharpness / 100);
    else {
      document.getElementById('peImgResult').src = canvas.toDataURL('image/jpeg', 0.95);
      if (pe.isDirty) peShowCompare();
    }
  }

  function applySharpness(amount) {
    const w = canvas.width, h = canvas.height;
    const src = ctx.getImageData(0, 0, w, h);
    const dst = ctx.createImageData(w, h);
    const s = src.data, d2 = dst.data;
    const k = amount * 1.2;
    for (let y = 1; y < h - 1; y++) {
      for (let x = 1; x < w - 1; x++) {
        const i = (y * w + x) * 4;
        for (let c = 0; c < 3; c++) {
          const v = s[i+c]*(1+4*k) - s[i-4+c]*k - s[i+4+c]*k
                    - s[i-w*4+c]*k - s[i+w*4+c]*k;
          d2[i+c] = Math.max(0, Math.min(255, v));
        }
        d2[i+3] = s[i+3];
      }
    }
    ctx.putImageData(dst, 0, 0);
    document.getElementById('peImgResult').src = canvas.toDataURL('image/jpeg', 0.95);
    if (pe.isDirty) peShowCompare();
  }

  // ── Crop overlay ───────────────────────────────────
  function syncOverlaySize() {
    cropOverlay.width  = canvas.width;
    cropOverlay.height = canvas.height;
    const rect = canvas.getBoundingClientRect();
    cropOverlay.style.width  = rect.width  + 'px';
    cropOverlay.style.height = rect.height + 'px';
    cropOverlay.style.top    = canvas.offsetTop  + 'px';
    cropOverlay.style.left   = canvas.offsetLeft + 'px';
  }

  function normalizeRect(r) {
    return { x: Math.min(r.x, r.x+r.w), y: Math.min(r.y, r.y+r.h),
             w: Math.abs(r.w), h: Math.abs(r.h) };
  }

  function drawCropOverlay() {
    syncOverlaySize();
    cropCtx.clearRect(0, 0, cropOverlay.width, cropOverlay.height);
    if (!pe.cropRect) return;
    const { x, y, w, h } = normalizeRect(pe.cropRect);
    cropCtx.fillStyle = 'rgba(0,0,0,0.55)';
    cropCtx.fillRect(0, 0, cropOverlay.width, cropOverlay.height);
    cropCtx.clearRect(x, y, w, h);
    cropCtx.strokeStyle = 'rgba(255,255,255,0.85)';
    cropCtx.lineWidth = 1.5;
    cropCtx.strokeRect(x, y, w, h);
    cropCtx.strokeStyle = 'rgba(255,255,255,0.2)';
    cropCtx.lineWidth = 0.5;
    for (let i = 1; i <= 2; i++) {
      cropCtx.beginPath(); cropCtx.moveTo(x + w*i/3, y); cropCtx.lineTo(x + w*i/3, y+h); cropCtx.stroke();
      cropCtx.beginPath(); cropCtx.moveTo(x, y + h*i/3); cropCtx.lineTo(x+w, y + h*i/3); cropCtx.stroke();
    }
    cropCtx.fillStyle = '#fff';
    [[x,y],[x+w,y],[x,y+h],[x+w,y+h]].forEach(([cx,cy]) => cropCtx.fillRect(cx-4, cy-4, 8, 8));
  }

  function mouseToCanvas(e) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: (e.clientX - rect.left) * canvas.width  / rect.width,
      y: (e.clientY - rect.top)  * canvas.height / rect.height,
    };
  }

  cropOverlay.addEventListener('mousedown', e => {
    if (!pe.hasImage) return;
    pe.cropping  = true;
    pe.cropStart = mouseToCanvas(e);
    pe.cropRect  = { x: pe.cropStart.x, y: pe.cropStart.y, w: 0, h: 0 };
  });
  document.addEventListener('mousemove', e => {
    if (!pe.cropping) return;
    const cur = mouseToCanvas(e);
    let w = cur.x - pe.cropStart.x;
    let h = cur.y - pe.cropStart.y;
    if (pe.cropAspect !== 'free') {
      const [aw, ah] = pe.cropAspect.split(':').map(Number);
      const ratio = aw / ah;
      if (Math.abs(w) / (Math.abs(h) || 0.001) > ratio) h = (h<0?-1:1)*Math.abs(w)/ratio;
      else w = (w<0?-1:1)*Math.abs(h)*ratio;
    }
    pe.cropRect = { x: pe.cropStart.x, y: pe.cropStart.y, w, h };
    drawCropOverlay();
  });
  document.addEventListener('mouseup', () => { pe.cropping = false; });

  // ── Aspect chips ───────────────────────────────────
  document.getElementById('peAspectChips').querySelectorAll('.fchip').forEach(btn => {
    btn.addEventListener('click', () => {
      document.getElementById('peAspectChips').querySelectorAll('.fchip').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      pe.cropAspect = btn.dataset.aspect;
      pe.cropRect   = null;
      drawCropOverlay();
    });
  });

  // ── Apply crop ─────────────────────────────────────
  document.getElementById('btnCropApply').addEventListener('click', () => {
    if (!pe.cropRect || !pe.hasImage) return;
    const { x, y, w, h } = normalizeRect(pe.cropRect);
    if (w < 4 || h < 4) return;
    const tmp = document.createElement('canvas');
    tmp.width = w; tmp.height = h;
    tmp.getContext('2d').drawImage(canvas, x, y, w, h, 0, 0, w, h);
    const newImg = new Image();
    newImg.onload = () => {
      pe.sourceImg = newImg;
      pe.rotation = 0; pe.flipH = false; pe.flipV = false;
      pe.cropRect = null;
      renderCanvas();
    };
    newImg.src = tmp.toDataURL('image/png');
  });

  document.getElementById('btnCropReset').addEventListener('click', () => {
    pe.cropRect = null; drawCropOverlay();
  });

  // ── Transform ──────────────────────────────────────
  document.getElementById('btnRotateCCW').addEventListener('click', () => { pe.isDirty=true; pe.rotation=(pe.rotation-90+360)%360; renderCanvas(); });
  document.getElementById('btnRotateCW').addEventListener('click',  () => { pe.isDirty=true; pe.rotation=(pe.rotation+90)%360; renderCanvas(); });
  document.getElementById('btnFlipH').addEventListener('click', () => { pe.isDirty=true; pe.flipH=!pe.flipH; renderCanvas(); });
  document.getElementById('btnFlipV').addEventListener('click', () => { pe.isDirty=true; pe.flipV=!pe.flipV; renderCanvas(); });

  // ── Sliders ────────────────────────────────────────
  const sliders = [
    ['sliderBrightness','valBrightness','brightness'],
    ['sliderContrast',  'valContrast',  'contrast'],
    ['sliderSaturation','valSaturation','saturation'],
    ['sliderExposure',  'valExposure',  'exposure'],
    ['sliderShadows',   'valShadows',   'shadows'],
    ['sliderSharpness', 'valSharpness', 'sharpness'],
    ['sliderWarmth',    'valWarmth',    'warmth'],
    ['sliderTint',      'valTint',      'tint'],
  ];

  sliders.forEach(([sid, vid, key]) => {
    document.getElementById(sid).addEventListener('input', e => {
      const v = parseInt(e.target.value);
      pe[key] = v;
      document.getElementById(vid).textContent = v > 0 ? '+'+v : v;
      pe.isDirty = true;
      renderCanvas();
    });
  });

  function resetColorSliders() {
    sliders.forEach(([sid, vid, key]) => {
      pe[key] = 0;
      document.getElementById(sid).value = 0;
      document.getElementById(vid).textContent = '0';
    });
  }

  document.getElementById('btnResetColor').addEventListener('click', () => { resetColorSliders(); renderCanvas(); });

  // ── Reset all ──────────────────────────────────────
  document.getElementById('btnPeReset').addEventListener('click', () => {
    if (!pe.hasImage) return;
    pe.rotation=0; pe.flipH=false; pe.flipV=false; pe.cropRect=null;
    pe.isDirty = false;
    resetColorSliders();
    // restore original source if enhance was applied
    const orig = document.getElementById('peImgOriginal').src;
    if (orig) {
      const img2 = new Image();
      img2.onload = () => { pe.sourceImg = img2; renderCanvas(); };
      img2.src = orig;
    } else {
      renderCanvas();
    }
    document.getElementById('peCompareWrap').style.display = 'none';
    document.getElementById('peSingleViewWrap').style.display = 'block';
  });

  // ── Enhance ────────────────────────────────────────
  document.getElementById('btnPeEnhance').addEventListener('click', async () => {
    if (!pe.hasImage) return;
    const btn = document.getElementById('btnPeEnhance');
    btn.disabled = true;
    document.getElementById('peSingleViewWrap').style.display = 'none';
    document.getElementById('peCompareWrap').style.display = 'none';
    // Блюр фон в загрузчике — текущий кадр
    document.getElementById('peStageBg').style.backgroundImage =
      `url(${canvas.toDataURL('image/jpeg', 0.7)})`;
    document.getElementById('peLoading').style.display = 'flex';

    // Прогресс-кольцо
    const peRing = document.getElementById('peLoaderRing');
    const PE_STAGES = [[8,'Анализ изображения'],[22,'Обработка деталей'],[45,'Улучшение качества'],[68,'Финальная обработка'],[85,'Почти готово']];
    let _peSi = 0, _peTimer = null;
    peRing.style.setProperty('--p', '0%');
    const peProgressNext = () => {
      if (_peSi >= PE_STAGES.length) return;
      const [pct, lbl] = PE_STAGES[_peSi++];
      peRing.style.setProperty('--p', pct + '%');
      document.getElementById('peLoadingFill').textContent = pct + '%';
      _peTimer = setTimeout(peProgressNext, 2000 + Math.random() * 1200);
    };
    peProgressNext();
    try {
      // Отправляем оригинальное фото без каких-либо правок
      const srcImg = pe.originalImg || pe.sourceImg;
      const origCanvas = document.createElement('canvas');
      origCanvas.width  = srcImg.naturalWidth  || srcImg.width;
      origCanvas.height = srcImg.naturalHeight || srcImg.height;
      origCanvas.getContext('2d').drawImage(srcImg, 0, 0);
      const origBlob = await new Promise(res => origCanvas.toBlob(res, 'image/jpeg', 0.95));
      const fd = new FormData();
      fd.append('file', new File([origBlob], 'photo.jpg', { type: 'image/jpeg' }));
      const resp = await fetch('/api/enhance', { method: 'POST', body: fd });
      if (!resp.ok) throw new Error(await resp.text());
      const data = await resp.json();
      const img = new Image();
      img.onload = () => {
        clearTimeout(_peTimer);
        setTimeout(() => {
          pe.sourceImg = img;
          pe.isDirty = true;
          document.getElementById('peLoading').style.display = 'none';
          renderCanvas();
          peShowCompare();
          btn.disabled = false;
        }, 350);
      };
      img.src = data.result_url;
    } catch (e) {
      clearTimeout(_peTimer);
      peRing.style.setProperty('--p', '0%');
      document.getElementById('peLoading').style.display = 'none';
      if (pe.isDirty) peShowCompare();
      else document.getElementById('peSingleViewWrap').style.display = 'block';
      btn.disabled = false;
      alert('Ошибка: ' + e.message);
    }
  });

  // ── Format chips ───────────────────────────────────
  let peExportFmt = 'jpeg';
  document.querySelectorAll('.pe-fmt-chips .fchip').forEach(chip => {
    chip.addEventListener('click', () => {
      document.querySelectorAll('.pe-fmt-chips .fchip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      peExportFmt = chip.dataset.fmt;
    });
  });

  // ── Save ───────────────────────────────────────────
  document.getElementById('btnPeSave').addEventListener('click', () => {
    if (!pe.hasImage) return;
    const mime = peExportFmt === 'png' ? 'image/png' : peExportFmt === 'webp' ? 'image/webp' : 'image/jpeg';
    const ext  = peExportFmt === 'png' ? 'png'       : peExportFmt === 'webp' ? 'webp'       : 'jpg';
    canvas.toBlob(blob => {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `photo_edit_${Date.now()}.${ext}`; a.click();
      URL.revokeObjectURL(url);
    }, mime, 0.95);
  });

  if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(() => { if (pe.hasImage) drawCropOverlay(); }).observe(canvas);
  }

  // ── Zoom + Pan (фотоедитор) ────────────────────────
  initZoomPan({
    stageInner: document.getElementById('peStageInner'),
    zoomLayer:  document.getElementById('peZoomLayer'),
    zoomVal:    document.getElementById('peZoomVal'),
    btnIn:      document.getElementById('peZoomIn'),
    btnOut:     document.getElementById('peZoomOut'),
    btnReset:   document.getElementById('peZoomReset'),
  });

})();

// ── Универсальный Zoom + Pan ──────────────────────────────────────────────────
function initZoomPan({ stageInner, zoomLayer, zoomVal, btnIn, btnOut, btnReset }) {
  const ZOOM_STEPS = [25, 33, 50, 67, 75, 100, 125, 150, 200, 300];
  let zoom = 100, panX = 0, panY = 0;

  function apply() {
    const s = zoom / 100;
    if (s <= 1) { panX = 0; panY = 0; }
    zoomLayer.style.transform = `translate(${panX}px, ${panY}px) scale(${s})`;
    if (zoomVal) zoomVal.textContent = zoom + '%';
    stageInner.style.cursor = s > 1 ? 'grab' : 'default';
  }

  if (btnIn)    btnIn.addEventListener('click',  () => { const n = ZOOM_STEPS.find(z => z > zoom);               if (n) { zoom = n; apply(); } });
  if (btnOut)   btnOut.addEventListener('click', () => { const p = [...ZOOM_STEPS].reverse().find(z => z < zoom); if (p) { zoom = p; apply(); } });
  if (btnReset) btnReset.addEventListener('click', () => { zoom = 100; panX = 0; panY = 0; apply(); });

  stageInner.addEventListener('wheel', e => {
    e.preventDefault();
    if (e.deltaY < 0) { const n = ZOOM_STEPS.find(z => z > zoom);               if (n) { zoom = n; apply(); } }
    else              { const p = [...ZOOM_STEPS].reverse().find(z => z < zoom); if (p) { zoom = p; apply(); } }
  }, { passive: false });

  let drag = false, sx = 0, sy = 0, ox = 0, oy = 0;
  stageInner.addEventListener('mousedown', e => {
    if (zoom <= 100) return;
    drag = true; sx = e.clientX; sy = e.clientY; ox = panX; oy = panY;
    zoomLayer.style.transition = 'none';
    stageInner.style.cursor = 'grabbing';
    e.preventDefault();
  });
  window.addEventListener('mousemove', e => {
    if (!drag) return;
    panX = ox + (e.clientX - sx);
    panY = oy + (e.clientY - sy);
    zoomLayer.style.transform = `translate(${panX}px, ${panY}px) scale(${zoom / 100})`;
  });
  window.addEventListener('mouseup', () => {
    if (!drag) return;
    drag = false;
    zoomLayer.style.transition = '';
    stageInner.style.cursor = zoom > 100 ? 'grab' : 'default';
  });
}

// ── Zoom + Pan для основного редактора ────────────────────────────────────────
initZoomPan({
  stageInner: document.getElementById('stageInner'),
  zoomLayer:  document.getElementById('zoomLayer'),
  zoomVal:    document.getElementById('zoomVal'),
  btnIn:      document.getElementById('btnZoomIn'),
  btnOut:     document.getElementById('btnZoomOut'),
  btnReset:   null,
});
