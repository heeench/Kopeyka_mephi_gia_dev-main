const tokenKey = 'restyle_admin_token';
const state = { token: localStorage.getItem(tokenKey) || '', activeTab: 'accounts', selectedAccount: null };
const $ = id => document.getElementById(id);

function fmtDate(value) {
  if (!value) return '-';
  return new Date(value).toLocaleString('ru-RU');
}

function money(value) {
  return `${Number(value || 0).toLocaleString('ru-RU')} ₽`;
}

function toast(message) {
  const node = $('toast');
  node.textContent = message;
  node.classList.add('show');
  setTimeout(() => node.classList.remove('show'), 2400);
}

async function api(path, options = {}) {
  if (!state.token) throw new Error('Нужен admin token');
  const res = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${state.token}`,
      ...(options.headers || {}),
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = data.error || data.detail?.error || data.detail || {};
    throw new Error(err.message || err.code || `HTTP ${res.status}`);
  }
  return data;
}

function initToken() {
  $('tokenInput').value = state.token;
  $('saveToken').addEventListener('click', () => {
    state.token = $('tokenInput').value.trim().replace(/^Bearer\s+/i, '');
    localStorage.setItem(tokenKey, state.token);
    refreshAll().catch(err => toast(err.message));
  });
}

function initTabs() {
  document.querySelectorAll('.tab').forEach(btn => {
    btn.addEventListener('click', () => {
      state.activeTab = btn.dataset.tab;
      document.querySelectorAll('.tab').forEach(item => item.classList.toggle('active', item === btn));
      ['accounts', 'payments', 'generations', 'balance'].forEach(name => {
        $(`${name}Panel`).classList.toggle('hidden', name !== state.activeTab);
      });
    });
  });
}

async function loadSummary() {
  const data = await api('/admin/summary');
  const cards = [
    ['Пользователи', `${data.accounts.total_accounts} всего / ${data.accounts.blocked_accounts} блок`],
    ['Генерации', `${data.generations.total_generations} всего / ${data.generations.generations_24h} за 24ч`],
    ['Выручка', money(data.payments.revenue_rub)],
    ['Баланс генераций', data.accounts.total_balance],
  ];
  $('stats').innerHTML = cards.map(([label, value]) => `<div class="stat"><span>${label}</span><strong>${value}</strong></div>`).join('');
}

async function loadAccounts() {
  const params = new URLSearchParams({
    query: $('accountSearch').value.trim(),
    status: $('accountStatus').value,
    limit: '100',
  });
  const data = await api(`/admin/accounts?${params}`);
  $('accountsRows').innerHTML = data.items.map(account => `
    <tr>
      <td><strong>${account.email}</strong><div class="muted">${account.first_name} ${account.last_name}<br>${account.company_name || ''}</div></td>
      <td>${account.plan_code}<div class="muted">${account.role}</div></td>
      <td>${account.remaining_generations}</td>
      <td>${account.clients_count}</td>
      <td>${account.generations_count}<div class="muted">${fmtDate(account.last_generation_at)}</div></td>
      <td>${money(account.revenue_rub)}</td>
      <td><span class="badge ${account.is_active ? 'ok' : 'danger'}">${account.is_active ? 'active' : 'blocked'}</span></td>
      <td class="row-actions">
        <button class="secondary" data-open="${account.id}">Открыть</button>
        <button class="${account.is_active ? 'danger' : ''}" data-toggle="${account.id}" data-active="${account.is_active}">${account.is_active ? 'Блок' : 'Разблок'}</button>
      </td>
    </tr>
  `).join('');
  document.querySelectorAll('[data-open]').forEach(btn => btn.addEventListener('click', () => openAccount(btn.dataset.open)));
  document.querySelectorAll('[data-toggle]').forEach(btn => btn.addEventListener('click', () => toggleAccount(btn.dataset.toggle, btn.dataset.active === 'true')));
}

async function toggleAccount(id, isActive) {
  await api(`/admin/accounts/${id}/${isActive ? 'block' : 'unblock'}`, { method: 'POST', body: '{}' });
  toast(isActive ? 'Пользователь заблокирован' : 'Пользователь разблокирован');
  await refreshAll();
}

async function openAccount(id) {
  const data = await api(`/admin/accounts/${id}`);
  state.selectedAccount = data.account;
  $('dialogTitle').textContent = data.account.email;
  $('dialogSubtitle').textContent = `${data.account.first_name} ${data.account.last_name} · ${data.account.id}`;
  $('editRole').value = data.account.role;
  $('editPlan').value = data.account.plan_code;
  $('editBalance').value = data.account.remaining_generations;
  $('editActive').value = String(data.account.is_active);
  $('detailPayments').innerHTML = data.payments.map(p => `<div class="mini-row"><strong>${p.status}</strong> ${money(p.amount_rub)}<br><span class="muted">${fmtDate(p.created_at)} · ${p.id}</span></div>`).join('') || '<p>Нет платежей</p>';
  $('detailGenerations').innerHTML = data.generations.map(g => `<div class="mini-row"><strong>${g.generation_mode || g.action_code || '-'}</strong> ${g.status}<br><span class="muted">${fmtDate(g.created_at)} · ${g.id}</span></div>`).join('') || '<p>Нет генераций</p>';
  $('accountDialog').showModal();
}

async function saveAccount() {
  if (!state.selectedAccount) return;
  await api(`/admin/accounts/${state.selectedAccount.id}`, {
    method: 'PATCH',
    body: JSON.stringify({
      role: $('editRole').value,
      plan_code: $('editPlan').value.trim(),
      balance_generations: Number($('editBalance').value),
      is_active: $('editActive').value === 'true',
    }),
  });
  toast('Аккаунт обновлен');
  $('accountDialog').close();
  await refreshAll();
}

async function loadPayments() {
  const params = new URLSearchParams({ status: $('paymentStatus').value, limit: '100' });
  const data = await api(`/admin/payments?${params}`);
  $('paymentsRows').innerHTML = data.items.map(p => `
    <tr><td>${fmtDate(p.created_at)}</td><td>${p.account_email}<div class="muted">${p.account_company || ''}</div></td><td><span class="badge">${p.status}</span></td><td>${money(p.amount_rub)}</td><td>${p.generations}</td><td>${p.provider}</td><td>${p.id}<div class="muted">${p.provider_payment_id || '-'}</div></td></tr>
  `).join('');
}

async function loadGenerations() {
  const params = new URLSearchParams({ status: $('generationStatus').value, limit: '100' });
  const data = await api(`/admin/generations?${params}`);
  $('generationsRows').innerHTML = data.items.map(g => `
    <tr><td>${fmtDate(g.created_at)}</td><td>${g.account_email}</td><td>${g.client_name || '-'}</td><td>${g.generation_mode || g.action_code || '-'}</td><td><span class="badge">${g.status}</span></td><td>${g.attempts}</td><td>${g.result_url ? `<a href="${g.result_url}" target="_blank">open</a>` : '-'}</td></tr>
  `).join('');
}

async function loadBalance() {
  const data = await api('/admin/balance-log?limit=100');
  $('balanceRows').innerHTML = data.items.map(row => `
    <tr><td>${fmtDate(row.created_at)}</td><td>${row.account_email}</td><td>${row.reason}</td><td>${row.delta}</td><td>${row.balance_before ?? '-'}</td><td>${row.balance_after ?? '-'}</td><td>${row.type}</td></tr>
  `).join('');
}

async function refreshAll() {
  await loadSummary();
  await Promise.all([loadAccounts(), loadPayments(), loadGenerations(), loadBalance()]);
}

initToken();
initTabs();
$('refreshAccounts').addEventListener('click', () => loadAccounts().catch(err => toast(err.message)));
$('refreshPayments').addEventListener('click', () => loadPayments().catch(err => toast(err.message)));
$('refreshGenerations').addEventListener('click', () => loadGenerations().catch(err => toast(err.message)));
$('refreshBalance').addEventListener('click', () => loadBalance().catch(err => toast(err.message)));
$('saveAccount').addEventListener('click', () => saveAccount().catch(err => toast(err.message)));
$('accountSearch').addEventListener('keydown', event => {
  if (event.key === 'Enter') loadAccounts().catch(err => toast(err.message));
});

if (state.token) refreshAll().catch(err => toast(err.message));
