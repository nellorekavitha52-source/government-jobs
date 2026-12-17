/* Brain Master AI - front-end application (vanilla JavaScript, no external libraries) */
'use strict';

(() => {
  /* ------------------------------------------------------------------ state & helpers */
  const state = {
    user: null,
    meta: null,
    test: null,          // active test (questions, answers, timer)
    timerId: null,
    chat: [],            // assistant conversation (kept while the page stays open)
    chatSuggestions: [],
    aptCount: 10,
    historyFilter: 'all',
    assistantPrefill: '',
    routeToken: 0,
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const clamp = (n, a, b) => Math.max(a, Math.min(b, n));

  function on(root, type, selector, fn) {
    root.addEventListener(type, (e) => {
      const target = e.target.closest(selector);
      if (target && root.contains(target)) fn(e, target);
    });
  }

  const ICONS = {
    home: '<path d="M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    calendar: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M3 9h18M8 2v4M16 2v4"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h12v15H6a2 2 0 0 0-2 2z"/><path d="M4 20a2 2 0 0 0 2 1h12v-3"/>',
    clipboard: '<rect x="6" y="4" width="12" height="17" rx="2"/><path d="M9 4h6v3H9zM9 12h6M9 16h4"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 17.5h7M17.5 14v7"/>',
    sparkles: '<path d="M12 3l1.8 4.7 4.7 1.8-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2.2 2.2.8-2.2.8L19 21l-.8-2.2-2.2-.8 2.2-.8z"/>',
    chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z"/>',
    flag: '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
    check: '<path d="M20 6L9 17l-5-5"/>',
    x: '<path d="M18 6L6 18M6 6l12 12"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6"/>',
    flame: '<path d="M12 2c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    trophy: '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM7 6H4v1a3 3 0 0 0 3 3M17 6h3v1a3 3 0 0 1-3 3"/>',
    send: '<path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/>',
    eye: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8S1 12 1 12z"/><circle cx="12" cy="12" r="3"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  };
  const icon = (name, size = 20) =>
    `<svg class="ic" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;

  const NAV = [
    { route: 'home', label: 'Dashboard', icon: 'home', title: 'Dashboard' },
    { route: 'daily', label: 'Daily Quiz', icon: 'calendar', title: 'Daily GK Quiz' },
    { route: 'subjects', label: 'Subject Quizzes', icon: 'book', title: 'Subject-wise Quizzes' },
    { route: 'mock', label: 'Mock Tests', icon: 'clipboard', title: 'Competitive Exam Mock Tests' },
    { route: 'aptitude', label: 'Aptitude & Reasoning', icon: 'grid', title: 'Aptitude & Reasoning' },
    { route: 'assistant', label: 'AI Assistant', icon: 'sparkles', title: 'AI Question Assistant' },
    { route: 'performance', label: 'Performance', icon: 'chart', title: 'Performance Dashboard' },
    { route: 'history', label: 'Test History', icon: 'history', title: 'Previous Test History' },
  ];

  const TYPE_LABEL = { daily: 'Daily', subject: 'Subject', aptitude: 'Aptitude', mock: 'Mock' };

  async function api(path, { method = 'GET', body } = {}) {
    let res;
    try {
      res = await fetch(path, {
        method,
        credentials: 'same-origin',
        headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch (e) {
      const err = new Error('Cannot reach the server. Check that the Flask app is running.');
      err.status = 0;
      throw err;
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* non-JSON response */ }
    if (!res.ok) {
      const err = new Error((data && data.error) || `Request failed (${res.status})`);
      err.status = res.status;
      err.data = data;
      if (res.status === 401 && state.user) sessionExpired();
      throw err;
    }
    return data;
  }

  function fmtClock(sec) {
    sec = Math.max(0, Math.floor(sec));
    const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
    const mm = String(m).padStart(2, '0'), ss = String(s).padStart(2, '0');
    return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
  }
  function fmtDuration(sec) {
    sec = Math.max(0, Math.round(sec));
    if (sec < 60) return `${sec}s`;
    const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
    if (h) return `${h}h ${m}m`;
    return s ? `${m}m ${String(s).padStart(2, '0')}s` : `${m}m`;
  }
  function fmtDate(iso, withTime = true) {
    if (!iso) return '';
    const d = new Date(iso);
    if (isNaN(d)) return String(iso);
    const opts = withTime
      ? { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }
      : { day: 'numeric', month: 'short', year: 'numeric' };
    return d.toLocaleString([], opts);
  }
  const num = (n) => (Number.isInteger(n) ? String(n) : String(+n.toFixed(2)));
  const pctClass = (p) => (p >= 75 ? 'good' : p >= 50 ? 'ok' : 'low');

  function md(text) {
    const inline = (s) => s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/(^|\s)_(.+?)_(?=\s|$|[.,)])/g, '$1<em>$2</em>');
    let html = '', inList = false;
    for (const line of esc(text).split('\n')) {
      if (/^- /.test(line)) {
        if (!inList) { html += '<ul>'; inList = true; }
        html += `<li>${inline(line.slice(2))}</li>`;
      } else {
        if (inList) { html += '</ul>'; inList = false; }
        html += line.trim() ? `<p>${inline(line)}</p>` : '';
      }
    }
    return inList ? html + '</ul>' : html;
  }

  /* ------------------------------------------------------------------ toast & modal */
  function toast(message, type = 'info') {
    const box = $('#toasts');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.setAttribute('role', type === 'error' ? 'alert' : 'status');
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 300); }, type === 'error' ? 5200 : 3200);
  }

  let modalStack = [];
  function openModal({ title, html, actions = [], wide = false, onMount, onClose, dismissible = true }) {
    const root = $('#modal-root');
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.innerHTML = `
      <div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true" aria-label="${esc(title)}">
        <div class="modal-head"><h2>${esc(title)}</h2>${dismissible ? `<button class="icon-btn" data-close aria-label="Close">${icon('x', 18)}</button>` : ''}</div>
        <div class="modal-body">${html || ''}</div>
        <div class="modal-foot"></div>
      </div>`;
    const foot = $('.modal-foot', overlay);
    const api_ = { el: overlay, close };
    actions.forEach((a) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = `btn ${a.cls || 'ghost'}`;
      b.textContent = a.label;
      b.addEventListener('click', () => { if (a.onClick) a.onClick(api_, b); else close(); });
      foot.appendChild(b);
    });
    if (!actions.length) foot.remove();
    function close() {
      if (!overlay.isConnected) return;
      overlay.remove();
      modalStack = modalStack.filter((m) => m !== api_);
      document.body.classList.toggle('modal-open', modalStack.length > 0);
      if (onClose) onClose();
    }
    overlay.addEventListener('mousedown', (e) => { if (dismissible && e.target === overlay) close(); });
    on(overlay, 'click', '[data-close]', close);
    root.appendChild(overlay);
    modalStack.push(api_);
    api_.dismissible = dismissible;
    document.body.classList.add('modal-open');
    if (onMount) onMount(api_);
    const first = $('.modal-foot .btn.primary, .modal-foot .btn.danger, .modal-foot .btn, input, select', overlay);
    if (first) first.focus();
    return api_;
  }
  function closeAllModals() { [...modalStack].forEach((m) => m.close()); }
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && modalStack.length) {
      const top = modalStack[modalStack.length - 1];
      if (top.dismissible) top.close();
    }
  });
  function confirmBox(title, message, okLabel = 'Confirm', danger = false) {
    return new Promise((resolve) => {
      let done = false;
      const finish = (v) => { if (!done) { done = true; resolve(v); } };
      // Any way of closing the dialog (X, Escape, backdrop, Cancel) resolves false unless OK was pressed first.
      openModal({
        title, html: `<p>${esc(message)}</p>`,
        onClose: () => finish(false),
        actions: [
          { label: 'Cancel', cls: 'ghost' },
          { label: okLabel, cls: danger ? 'danger' : 'primary', onClick: (mm) => { finish(true); mm.close(); } },
        ],
      });
    });
  }
  function setBusy(btn, busy) {
    if (!btn) return;
    btn.disabled = busy;
    btn.classList.toggle('busy', busy);
  }

  /* ------------------------------------------------------------------ theme & layout chrome */
  function applyThemeIcon() {
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    $('#theme-btn').innerHTML = icon(dark ? 'sun' : 'moon', 20);
    $('#theme-btn').setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
  }
  function toggleTheme() {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('bm-theme', next); } catch (e) { /* ignore */ }
    applyThemeIcon();
  }
  function buildChrome() {
    $('#nav').innerHTML = NAV.map((n) =>
      `<a class="nav-item" href="#/${n.route}" data-route="${n.route}">${icon(n.icon)}<span>${esc(n.label)}</span></a>`).join('');
    $('#menu-btn').innerHTML = icon('menu', 22);
    $('#btn-logout').innerHTML = `${icon('logout', 18)}<span>Log out</span>`;
    applyThemeIcon();
  }
  function setUserChip() {
    const name = state.user ? state.user.name : '';
    const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('');
    $('#user-chip').innerHTML = `<span class="avatar">${esc(initials)}</span><span class="uc-text"><b>${esc(name)}</b><small>${esc(state.user.email)}</small></span>`;
  }
  const closeNav = () => document.body.classList.remove('nav-open');

  /* ------------------------------------------------------------------ screens: auth / shell / test */
  function show(which) {
    $('#auth-view').hidden = which !== 'auth';
    $('#shell').hidden = which !== 'shell';
    $('#test-view').hidden = which !== 'test';
    document.body.classList.toggle('in-test', which === 'test');
  }

  function renderAuth(tab = 'login') {
    show('auth');
    document.title = 'Log in - Brain Master AI';
    $('#auth-view').innerHTML = `
      <div class="auth-wrap">
        <section class="auth-hero">
          <div class="brand light">
            <svg class="logo" viewBox="0 0 40 40" width="44" height="44" aria-hidden="true"><rect width="40" height="40" rx="10" fill="#e4572e"/><path d="M20 9v22M20 12c-5-3-10 0-9 5-3 2-2 7 2 7 0 3 4 5 7 3M20 12c5-3 10 0 9 5 3 2 2 7-2 7 0 3-4 5-7 3" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/></svg>
            <span class="brand-name">Brain Master <b>AI</b></span>
          </div>
          <h1>Practise smarter.<br>Crack your next exam.</h1>
          <p class="hero-sub">Daily quizzes, timed mock tests, aptitude drills and an AI study assistant - with instant scoring and clear explanations for every answer.</p>
          <ul class="hero-points">
            <li>${icon('check', 18)} Timed mock tests for SSC, Banking, UPSC, Railway and MCA</li>
            <li>${icon('check', 18)} Explanations for every correct and wrong answer</li>
            <li>${icon('check', 18)} Performance analytics that find your weak topics</li>
            <li>${icon('check', 18)} 100% free - works offline, no paid APIs</li>
          </ul>
        </section>
        <section class="auth-card">
          <div class="tabs" role="tablist">
            <button type="button" role="tab" data-tab="login" class="${tab === 'login' ? 'active' : ''}">Log in</button>
            <button type="button" role="tab" data-tab="register" class="${tab === 'register' ? 'active' : ''}">Create account</button>
          </div>
          <form id="login-form" class="auth-form" novalidate ${tab === 'login' ? '' : 'hidden'}>
            <h2>Welcome back</h2>
            <p class="muted">Log in to continue your preparation.</p>
            <label class="field"><span>Email</span><input class="input" type="email" name="email" autocomplete="email" placeholder="you@example.com" required></label>
            <label class="field"><span>Password</span><span class="pw"><input class="input" type="password" name="password" autocomplete="current-password" placeholder="Your password" required><button type="button" class="pw-toggle" data-pw aria-label="Show password">${icon('eye', 18)}</button></span></label>
            <div class="form-error" role="alert" hidden></div>
            <button class="btn primary block" type="submit">Log in</button>
            <p class="switch">New here? <a href="#" data-tab="register">Create a free account</a></p>
          </form>
          <form id="register-form" class="auth-form" novalidate ${tab === 'register' ? '' : 'hidden'}>
            <h2>Create your account</h2>
            <p class="muted">Start practising in under a minute.</p>
            <label class="field"><span>Full name</span><input class="input" type="text" name="name" autocomplete="name" placeholder="Your name" required maxlength="60"></label>
            <label class="field"><span>Email</span><input class="input" type="email" name="email" autocomplete="email" placeholder="you@example.com" required></label>
            <label class="field"><span>Password</span><span class="pw"><input class="input" type="password" name="password" autocomplete="new-password" placeholder="At least 6 characters" required minlength="6"><button type="button" class="pw-toggle" data-pw aria-label="Show password">${icon('eye', 18)}</button></span></label>
            <label class="field"><span>Confirm password</span><input class="input" type="password" name="confirm" autocomplete="new-password" placeholder="Repeat password" required></label>
            <div class="form-error" role="alert" hidden></div>
            <button class="btn primary block" type="submit">Create account</button>
            <p class="switch">Already registered? <a href="#" data-tab="login">Log in</a></p>
          </form>
        </section>
      </div>`;
    const root = $('#auth-view');
    const setTab = (t) => {
      $$('.tabs button', root).forEach((b) => b.classList.toggle('active', b.dataset.tab === t));
      $('#login-form', root).hidden = t !== 'login';
      $('#register-form', root).hidden = t !== 'register';
      document.title = (t === 'login' ? 'Log in' : 'Create account') + ' - Brain Master AI';
      const first = $(`#${t}-form input`, root);
      if (first) first.focus();
    };
    on(root, 'click', '[data-tab]', (e, el) => { e.preventDefault(); setTab(el.dataset.tab); });
    on(root, 'click', '[data-pw]', (e, el) => {
      const input = $('input', el.parentElement);
      const show_ = input.type === 'password';
      input.type = show_ ? 'text' : 'password';
      el.setAttribute('aria-label', show_ ? 'Hide password' : 'Show password');
    });
    const handle = (formId, validate, request) => {
      const form = $(formId, root);
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const errBox = $('.form-error', form);
        const btn = $('button[type=submit]', form);
        errBox.hidden = true;
        const values = Object.fromEntries(new FormData(form).entries());
        const problem = validate(values);
        if (problem) { errBox.textContent = problem; errBox.hidden = false; return; }
        setBusy(btn, true);
        try {
          const data = await request(values);
          await onLoggedIn(data.user);
        } catch (ex) {
          errBox.textContent = ex.message;
          errBox.hidden = false;
        } finally { setBusy(btn, false); }
      });
    };
    const emailOk = (v) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.trim());
    handle('#login-form',
      (v) => (!emailOk(v.email) ? 'Please enter a valid email address.' : !v.password ? 'Please enter your password.' : ''),
      (v) => api('/api/login', { method: 'POST', body: { email: v.email, password: v.password } }));
    handle('#register-form',
      (v) => (v.name.trim().length < 2 ? 'Please enter your name.'
        : !emailOk(v.email) ? 'Please enter a valid email address.'
          : v.password.length < 6 ? 'Password must be at least 6 characters.'
            : v.password !== v.confirm ? 'Passwords do not match.' : ''),
      (v) => api('/api/register', { method: 'POST', body: { name: v.name, email: v.email, password: v.password } }));
    setTab(tab);
  }

  async function onLoggedIn(user) {
    state.user = user;
    state.chat = [];
    state.chatSuggestions = [];
    try { state.meta = await api('/api/meta'); } catch (e) { toast(e.message, 'error'); }
    setUserChip();
    if (!location.hash || location.hash === '#/' || location.hash === '#/test') location.hash = '#/home';
    toast(`Welcome, ${user.name.split(' ')[0]}!`, 'success');
    router();
  }

  function sessionExpired() {
    stopTimer();
    state.test = null;
    state.user = null;
    closeAllModals();
    toast('Your session has ended. Please log in again.', 'error');
    renderAuth('login');
  }

  async function logout() {
    if (state.test && !(await confirmBox('Leave test?', 'Your test is still running. Logging out will abandon it.', 'Log out', true))) return;
    try { await api('/api/logout', { method: 'POST', body: {} }); } catch (e) { /* ignore */ }
    stopTimer();
    Object.assign(state, { user: null, test: null, chat: [], chatSuggestions: [], meta: null });
    closeNav();
    location.hash = '';
    renderAuth('login');
  }

  /* ------------------------------------------------------------------ router */
  const VIEWS = {
    home: viewHome, daily: viewDaily, subjects: viewSubjects, mock: viewMock, aptitude: viewAptitude,
    assistant: viewAssistant, performance: viewPerformance, history: viewHistory, result: viewResult,
  };

  async function router() {
    if (!state.user) { renderAuth('login'); return; }
    const parts = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean);
    const route = parts[0] || 'home';
    const param = parts[1];
    closeNav();

    if (route === 'test') {
      if (!state.test) { location.hash = '#/home'; return; }
      show('test');
      renderTest();
      return;
    }
    if (!VIEWS[route]) { location.hash = '#/home'; return; }

    show('shell');
    const token = ++state.routeToken;
    const navItem = NAV.find((n) => n.route === route);
    const title = navItem ? navItem.title : route === 'result' ? 'Test Result' : 'Brain Master AI';
    $('#page-title').textContent = title;
    document.title = `${title} - Brain Master AI`;
    $$('.nav-item').forEach((a) => a.classList.toggle('active', a.dataset.route === route || (route === 'result' && a.dataset.route === 'history')));

    const view = $('#view');
    view.innerHTML = '<div class="loading"><span class="spinner"></span> Loading...</div>';
    const root = document.createElement('div');
    root.className = 'page';
    try {
      await VIEWS[route](root, param);
      if (token !== state.routeToken) return;
      view.replaceChildren(root);
      window.scrollTo({ top: 0 });
    } catch (e) {
      if (token !== state.routeToken || !state.user) return;
      view.innerHTML = `<div class="card empty"><h2>Something went wrong</h2><p class="muted">${esc(e.message)}</p><button class="btn primary" id="retry">Try again</button></div>`;
      $('#retry').addEventListener('click', router);
    }
  }

  window.addEventListener('hashchange', async () => {
    if (state.test && !/^#\/test$/.test(location.hash)) {
      const leave = await confirmBox('Leave this test?', 'Your timer keeps running and unsaved answers will be lost if you leave.', 'Leave test', true);
      if (!leave) { history.replaceState(null, '', '#/test'); return; }
      stopTimer();
      state.test = null;
    }
    router();
  });
  window.addEventListener('beforeunload', (e) => {
    if (state.test) { e.preventDefault(); e.returnValue = ''; }
  });

  // Generic navigation helper for any element with data-go="route"
  document.addEventListener('click', (e) => {
    const t = e.target.closest('[data-go]');
    if (t) { e.preventDefault(); location.hash = '#/' + t.dataset.go; }
  });

  /* ------------------------------------------------------------------ charts (pure SVG) */
  function lineChart(points) {
    if (!points.length) return '';
    const W = 640, H = 240, pl = 38, pr = 16, pt = 16, pb = 32;
    const iw = W - pl - pr, ih = H - pt - pb;
    const x = (i) => pl + (points.length === 1 ? iw / 2 : (i * iw) / (points.length - 1));
    const y = (v) => pt + ih - (clamp(v, 0, 100) / 100) * ih;
    const grid = [0, 25, 50, 75, 100].map((g) =>
      `<line class="grid" x1="${pl}" x2="${W - pr}" y1="${y(g)}" y2="${y(g)}"/><text class="axis" x="${pl - 8}" y="${y(g) + 4}" text-anchor="end">${g}</text>`).join('');
    const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(p.value).toFixed(1)}`).join(' ');
    const area = `${line} L${x(points.length - 1).toFixed(1)} ${y(0)} L${x(0).toFixed(1)} ${y(0)} Z`;
    const dots = points.map((p, i) =>
      `<circle class="dot" cx="${x(i).toFixed(1)}" cy="${y(p.value).toFixed(1)}" r="4.5"><title>${esc(p.label)}: ${p.value}%</title></circle>`).join('');
    const labels = points.map((p, i) => `<text class="axis" x="${x(i).toFixed(1)}" y="${H - 10}" text-anchor="middle">${i + 1}</text>`).join('');
    return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Score trend over your last ${points.length} tests">
      ${grid}<path class="area" d="${area}"/><path class="line" d="${line}"/>${dots}${labels}</svg>`;
  }

  function donut(c, w, s) {
    const total = c + w + s;
    if (!total) return '<p class="muted">No answers recorded yet.</p>';
    const R = 54, C = 2 * Math.PI * R;
    let off = 0;
    const seg = (v, cls) => {
      if (!v) return '';
      const len = (v / total) * C;
      const el = `<circle class="${cls}" cx="70" cy="70" r="${R}" fill="none" stroke-width="16" stroke-dasharray="${len.toFixed(2)} ${(C - len).toFixed(2)}" stroke-dashoffset="${(-off).toFixed(2)}" transform="rotate(-90 70 70)"/>`;
      off += len;
      return el;
    };
    return `<svg class="donut" viewBox="0 0 140 140" role="img" aria-label="${c} correct, ${w} wrong, ${s} skipped">
      <circle cx="70" cy="70" r="${R}" fill="none" stroke-width="16" class="d-track"/>
      ${seg(c, 'd-correct')}${seg(w, 'd-wrong')}${seg(s, 'd-skip')}
      <text x="70" y="68" text-anchor="middle" class="d-big">${Math.round((c / total) * 100)}%</text>
      <text x="70" y="86" text-anchor="middle" class="d-small">correct</text></svg>`;
  }

  function scoreRing(pct) {
    const R = 52, C = 2 * Math.PI * R, len = (clamp(pct, 0, 100) / 100) * C;
    return `<svg class="ring ${pctClass(pct)}" viewBox="0 0 130 130" role="img" aria-label="Score ${pct} percent">
      <circle cx="65" cy="65" r="${R}" fill="none" stroke-width="12" class="ring-track"/>
      <circle cx="65" cy="65" r="${R}" fill="none" stroke-width="12" class="ring-bar" stroke-linecap="round" stroke-dasharray="${len.toFixed(2)} ${(C - len).toFixed(2)}" transform="rotate(-90 65 65)"/>
      <text x="65" y="64" text-anchor="middle" class="ring-big">${pct}%</text><text x="65" y="83" text-anchor="middle" class="ring-small">score</text></svg>`;
  }

  /* ------------------------------------------------------------------ starting tests */
  async function startTest(body, btn) {
    setBusy(btn, true);
    try {
      const payload = await api('/api/tests/start', { method: 'POST', body });
      beginTest(payload);
    } catch (e) { toast(e.message, 'error'); } finally { setBusy(btn, false); }
  }
  async function startDaily(btn) {
    setBusy(btn, true);
    try {
      const payload = await api('/api/tests/daily/start', { method: 'POST', body: {} });
      beginTest(payload);
    } catch (e) {
      if (e.status === 409 && e.data && e.data.test_id) {
        toast("You've already completed today's quiz.", 'info');
        location.hash = '#/result/' + e.data.test_id;
      } else toast(e.message, 'error');
    } finally { setBusy(btn, false); }
  }
  function beginTest(p) {
    closeAllModals();
    state.test = {
      id: p.test_id, title: p.title, type: p.type, questions: p.questions, total: p.total,
      negative: p.negative, duration: p.duration, endAt: Date.now() + p.remaining * 1000,
      answers: {}, marked: new Set(), visited: new Set([0]), index: 0, submitting: false, autoSubmitted: false,
    };
    if (location.hash === '#/test') router(); else location.hash = '#/test';
  }

  /* ------------------------------------------------------------------ the timed test runner */
  function stopTimer() { if (state.timerId) { clearInterval(state.timerId); state.timerId = null; } }

  function renderTest() {
    const t = state.test;
    document.title = `${t.title} - Brain Master AI`;
    const root = $('#test-view');
    root.innerHTML = `
      <header class="test-head">
        <div class="test-title"><span class="badge b-${esc(t.type)}">${esc(TYPE_LABEL[t.type] || 'Test')}</span><h1>${esc(t.title)}</h1></div>
        <div class="test-head-right">
          <div class="timer" id="timer" role="timer">${icon('clock', 18)}<span id="timer-text">--:--</span></div>
          <button class="btn primary" id="btn-submit" type="button">Submit test</button>
        </div>
      </header>
      <div class="time-bar"><div id="time-bar-fill"></div></div>
      <div class="test-body">
        <section class="q-panel card" id="q-panel" aria-live="polite"></section>
        <aside class="palette card" aria-label="Question palette">
          <h3>Question palette</h3>
          <div class="palette-grid" id="palette"></div>
          <div class="legend">
            <span><i class="lg answered"></i>Answered</span><span><i class="lg unanswered"></i>Not answered</span>
            <span><i class="lg marked"></i>Marked</span><span><i class="lg current"></i>Current</span>
          </div>
          <div class="palette-counts" id="palette-counts"></div>
          <p class="hint">Shortcuts: keys <kbd>1</kbd>-<kbd>4</kbd> choose an option, <kbd>&larr;</kbd> <kbd>&rarr;</kbd> move between questions.</p>
          <button class="btn primary block" id="btn-submit-2" type="button">Submit test</button>
        </aside>
      </div>`;
    root.onclick = (e) => {
      const t_ = state.test;
      if (!t_ || t_.submitting) return;
      const opt = e.target.closest('[data-opt]');
      const act = e.target.closest('[data-act]');
      const go = e.target.closest('[data-goto]');
      if (opt) selectOption(parseInt(opt.dataset.opt, 10));
      else if (go) gotoQuestion(parseInt(go.dataset.goto, 10));
      else if (act) {
        const q = t_.questions[t_.index];
        if (act.dataset.act === 'prev') gotoQuestion(t_.index - 1);
        else if (act.dataset.act === 'next') (t_.index === t_.total - 1 ? confirmSubmit() : gotoQuestion(t_.index + 1));
        else if (act.dataset.act === 'clear') { delete t_.answers[q.id]; paintTest(); }
        else if (act.dataset.act === 'mark') { t_.marked.has(t_.index) ? t_.marked.delete(t_.index) : t_.marked.add(t_.index); paintTest(); }
      } else if (e.target.closest('#btn-submit, #btn-submit-2')) confirmSubmit();
    };
    paintTest();
    stopTimer();
    tick();
    state.timerId = setInterval(tick, 250);
    window.scrollTo({ top: 0 });
  }

  function selectOption(i) {
    const t = state.test;
    const q = t.questions[t.index];
    if (i < 0 || i >= q.options.length) return;
    t.answers[q.id] = i;
    paintTest();
  }
  function gotoQuestion(i) {
    const t = state.test;
    if (i < 0 || i >= t.total) return;
    t.index = i;
    t.visited.add(i);
    paintTest();
    const panel = $('#q-panel');
    if (panel && panel.getBoundingClientRect().top < 0) panel.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  function paintTest() {
    const t = state.test;
    if (!t) return;
    const q = t.questions[t.index];
    const sel = t.answers[q.id];
    const marked = t.marked.has(t.index);
    const last = t.index === t.total - 1;
    $('#q-panel').innerHTML = `
      <div class="q-top">
        <span class="q-count">Question ${t.index + 1} <small>of ${t.total}</small></span>
        <div class="q-tags"><span class="tag">${esc(q.subject)}</span><span class="tag soft">${esc(q.topic)}</span><span class="tag diff-${esc(q.difficulty)}">${esc(q.difficulty)}</span></div>
      </div>
      <h2 class="q-text">${esc(q.question)}</h2>
      <div class="options" role="radiogroup" aria-label="Answer options">
        ${q.options.map((o, i) => `
          <button type="button" class="opt ${sel === i ? 'selected' : ''}" data-opt="${i}" role="radio" aria-checked="${sel === i}">
            <span class="opt-key">${'ABCD'[i]}</span><span class="opt-text">${esc(o)}</span>
          </button>`).join('')}
      </div>
      <div class="q-actions">
        <button class="btn ghost" type="button" data-act="prev" ${t.index === 0 ? 'disabled' : ''}>&larr; Previous</button>
        <button class="btn ghost" type="button" data-act="clear" ${sel === undefined ? 'disabled' : ''}>Clear answer</button>
        <button class="btn ghost ${marked ? 'is-marked' : ''}" type="button" data-act="mark">${icon('flag', 16)} ${marked ? 'Unmark' : 'Mark for review'}</button>
        <button class="btn primary" type="button" data-act="next">${last ? 'Review &amp; submit' : 'Next &rarr;'}</button>
      </div>`;
    $('#palette').innerHTML = t.questions.map((qq, i) => {
      const cls = ['pal'];
      if (t.answers[qq.id] !== undefined) cls.push('answered'); else if (t.visited.has(i)) cls.push('unanswered');
      if (t.marked.has(i)) cls.push('marked');
      if (i === t.index) cls.push('current');
      return `<button type="button" class="${cls.join(' ')}" data-goto="${i}" aria-label="Question ${i + 1}${t.answers[qq.id] !== undefined ? ', answered' : ''}${t.marked.has(i) ? ', marked for review' : ''}">${i + 1}</button>`;
    }).join('');
    const answered = Object.keys(t.answers).length;
    $('#palette-counts').innerHTML = `<div><b>${answered}</b><span>Answered</span></div><div><b>${t.total - answered}</b><span>Remaining</span></div><div><b>${t.marked.size}</b><span>Marked</span></div>`;
  }

  function tick() {
    const t = state.test;
    if (!t) { stopTimer(); return; }
    const left = Math.max(0, Math.ceil((t.endAt - Date.now()) / 1000));
    const timer = $('#timer');
    if (timer) {
      $('#timer-text').textContent = fmtClock(left);
      timer.classList.toggle('warn', left <= 120 && left > 30);
      timer.classList.toggle('danger', left <= 30);
      $('#time-bar-fill').style.width = `${clamp((left / t.duration) * 100, 0, 100)}%`;
    }
    if (left <= 0 && !t.submitting && !t.autoSubmitted) {
      t.autoSubmitted = true;
      toast("Time's up! Submitting your answers...", 'info');
      submitTest(true);
    }
  }

  function confirmSubmit() {
    const t = state.test;
    if (!t || t.submitting) return;
    const answered = Object.keys(t.answers).length;
    const unanswered = t.total - answered;
    openModal({
      title: 'Submit your test?',
      html: `<div class="sum-grid"><div><b>${answered}</b><span>Answered</span></div><div class="${unanswered ? 'warn' : ''}"><b>${unanswered}</b><span>Not answered</span></div><div><b>${t.marked.size}</b><span>Marked</span></div></div>
             <p class="muted">${unanswered ? `You have ${unanswered} unanswered question${unanswered > 1 ? 's' : ''}. ` : ''}${t.negative ? `Each wrong answer deducts ${num(t.negative)} mark. ` : ''}Once submitted you cannot change your answers.</p>`,
      actions: [
        { label: 'Continue test', cls: 'ghost' },
        { label: 'Submit now', cls: 'primary', onClick: (m) => { m.close(); submitTest(false); } },
      ],
    });
  }

  async function submitTest(auto) {
    const t = state.test;
    if (!t || t.submitting) return;
    t.submitting = true;
    closeAllModals();
    $$('#btn-submit, #btn-submit-2').forEach((b) => setBusy(b, true));
    try {
      const res = await api(`/api/tests/${t.id}/submit`, { method: 'POST', body: { answers: t.answers } });
      stopTimer();
      state.test = null;
      toast(auto ? "Time's up - your test was submitted." : 'Test submitted successfully.', 'success');
      location.hash = '#/result/' + res.test.id;
    } catch (e) {
      if (!state.user) return;
      t.submitting = false;
      $$('#btn-submit, #btn-submit-2').forEach((b) => setBusy(b, false));
      toast(`${e.message} Your answers are safe - please try submitting again.`, 'error');
      if (auto) setTimeout(() => { if (state.test === t) t.autoSubmitted = false; }, 5000);
    }
  }

  document.addEventListener('keydown', (e) => {
    const t = state.test;
    if (!t || t.submitting || modalStack.length || e.ctrlKey || e.metaKey || e.altKey) return;
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement && document.activeElement.tagName)) return;
    if (['1', '2', '3', '4'].includes(e.key)) { selectOption(parseInt(e.key, 10) - 1); }
    else if (e.key === 'ArrowRight') gotoQuestion(t.index + 1);
    else if (e.key === 'ArrowLeft') gotoQuestion(t.index - 1);
  });

  /* ------------------------------------------------------------------ page: dashboard */
  function greeting() {
    const h = new Date().getHours();
    return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
  }
  function weekDots(week) {
    return week.map((d) => {
      const day = new Date(d.date + 'T00:00:00').toLocaleDateString([], { weekday: 'narrow' });
      return `<span class="wd ${d.done ? 'done' : ''}" title="${esc(d.date)}${d.done ? ' - completed' : ''}"><i>${d.done ? icon('check', 14) : ''}</i><small>${esc(day)}</small></span>`;
    }).join('');
  }
  function recentRows(list) {
    return list.map((t) => `
      <a class="row-link" href="#/result/${t.id}">
        <span class="badge b-${esc(t.type)}">${esc(TYPE_LABEL[t.type] || t.type)}</span>
        <span class="rl-main"><b>${esc(t.title)}</b><small>${esc(fmtDate(t.submitted_at))}</small></span>
        <span class="pill ${pctClass(t.percentage)}">${t.percentage}%</span>
      </a>`).join('');
  }

  async function viewHome(root) {
    const [d, daily] = await Promise.all([api('/api/dashboard'), api('/api/tests/daily')]);
    const s = d.stats;
    const first = d.user.name.split(' ')[0];
    const focus = [];
    d.weak_subjects.forEach((w) => focus.push({ label: w.subject, sub: `${w.accuracy}% accuracy over ${w.attempted} questions`, subject: w.subject }));
    d.weak_topics.filter((w) => !focus.some((f) => f.label === w.subject)).slice(0, 3)
      .forEach((w) => focus.push({ label: `${w.subject}: ${w.topic}`, sub: `${w.accuracy}% accuracy over ${w.attempted} questions`, subject: w.subject }));

    let dailyCard;
    if (daily.completed) {
      dailyCard = `<div><span class="eyebrow">Today's daily quiz</span><h2>Completed - nice work!</h2>
        <p>You scored <b>${daily.result.percentage}%</b> (${daily.result.correct}/${daily.result.total} correct). Come back tomorrow to keep your streak alive.</p></div>
        <a class="btn light" href="#/result/${daily.result.id}">Review answers ${icon('arrow', 16)}</a>`;
    } else {
      dailyCard = `<div><span class="eyebrow">Today's daily quiz</span><h2>${daily.total} questions &middot; ${Math.round(daily.duration / 60)} minutes</h2>
        <p>A fresh mix of GK, aptitude, reasoning, English and computer questions - the same set for everyone, every day.</p></div>
        <button class="btn light" id="home-daily" type="button">${daily.in_progress ? 'Resume quiz' : 'Start daily quiz'} ${icon('arrow', 16)}</button>`;
    }

    root.innerHTML = `
      <section class="page-head"><div><h2 class="greet">${greeting()}, ${esc(first)}</h2>
        <p class="muted">${s.tests_taken ? "Here's how your preparation is going." : 'Take your first test to start tracking your progress.'}</p></div></section>

      <section class="grid stats">
        <div class="stat"><span class="stat-ic c1">${icon('clipboard')}</span><div><b>${s.tests_taken}</b><span>Tests taken</span></div></div>
        <div class="stat"><span class="stat-ic c2">${icon('target')}</span><div><b>${s.avg_percentage}%</b><span>Average score</span></div></div>
        <div class="stat"><span class="stat-ic c3">${icon('check')}</span><div><b>${s.accuracy}%</b><span>Answer accuracy</span></div></div>
        <div class="stat"><span class="stat-ic c4">${icon('flame')}</span><div><b>${s.streak}</b><span>Day streak</span></div></div>
      </section>

      <section class="grid two-one">
        <div class="hero-card">${dailyCard}</div>
        <div class="card streak-card"><h3>This week</h3><div class="week">${weekDots(d.week)}</div>
          <p class="muted small">${s.streak ? `${s.streak}-day streak. Finish today's quiz to extend it.` : 'Complete a daily quiz to start a streak.'}</p></div>
      </section>

      <h3 class="section-title">Start practising</h3>
      <section class="grid tiles">
        <a class="tile" href="#/subjects"><span class="tile-ic">${icon('book', 26)}</span><b>Subject quizzes</b><span>History, polity, science, computer and more.</span></a>
        <a class="tile" href="#/mock"><span class="tile-ic">${icon('clipboard', 26)}</span><b>Mock tests</b><span>Full timed papers for SSC, Banking, UPSC, RRB, MCA.</span></a>
        <a class="tile" href="#/aptitude"><span class="tile-ic">${icon('grid', 26)}</span><b>Aptitude &amp; reasoning</b><span>Topic-wise drills with step-by-step solutions.</span></a>
        <a class="tile" href="#/assistant"><span class="tile-ic">${icon('sparkles', 26)}</span><b>AI assistant</b><span>Solve maths, get formulas, quiz yourself.</span></a>
      </section>

      <section class="grid two">
        <div class="card"><div class="card-head"><h3>Recent tests</h3><a href="#/history" class="link">View all</a></div>
          ${d.recent.length ? `<div class="rows">${recentRows(d.recent)}</div>` : '<p class="empty-note">No tests yet. Your results will appear here.</p>'}</div>
        <div class="card"><div class="card-head"><h3>Focus areas</h3></div>
          ${focus.length ? `<div class="rows">${focus.map((f) => `
            <div class="row-link"><span class="rl-main"><b>${esc(f.label)}</b><small>${esc(f.sub)}</small></span>
            <button class="btn sm primary" data-practice="${esc(f.subject)}" type="button">Practise</button></div>`).join('')}</div>`
            : `<p class="empty-note">${s.tests_taken ? 'No weak areas detected - great job! Keep taking mock tests.' : 'Take a few quizzes and we will highlight the topics that need work.'}</p>`}</div>
      </section>

      ${d.trend.length ? `<section class="card"><div class="card-head"><h3>Score trend</h3><span class="muted small">Last ${d.trend.length} test${d.trend.length > 1 ? 's' : ''}</span></div>
        <div class="chart-wrap">${lineChart(d.trend.map((t) => ({ label: t.title, value: t.percentage })))}</div></section>` : ''}`;

    const dailyBtn = $('#home-daily', root);
    if (dailyBtn) dailyBtn.addEventListener('click', () => startDaily(dailyBtn));
    on(root, 'click', '[data-practice]', (e, el) => startTest({ type: 'subject', subject: el.dataset.practice, count: 10 }, el));
  }

  /* ------------------------------------------------------------------ page: daily quiz */
  async function viewDaily(root) {
    const d = await api('/api/tests/daily');
    const dateLabel = new Date(d.date + 'T00:00:00').toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
    const status = d.completed
      ? `<div class="result-mini"><div>${scoreRing(d.result.percentage)}</div><div>
          <h3>You completed today's quiz</h3>
          <p class="muted">${d.result.correct} correct &middot; ${d.result.wrong} wrong &middot; ${d.result.skipped} skipped &middot; ${fmtDuration(d.result.time_taken)}</p>
          <a class="btn primary" href="#/result/${d.result.id}">Review answers &amp; explanations</a></div></div>`
      : `<div class="daily-start"><ul class="checklist">
          <li>${icon('check', 18)} ${d.total} questions: 4 general awareness, 2 aptitude, 2 reasoning, 1 English, 1 computer</li>
          <li>${icon('check', 18)} ${Math.round(d.duration / 60)} minutes, no negative marking</li>
          <li>${icon('check', 18)} Instant score with an explanation for every question</li></ul>
          <button class="btn primary lg" id="daily-go" type="button">${d.in_progress ? 'Resume daily quiz' : 'Start daily quiz'} ${icon('arrow', 18)}</button></div>`;
    root.innerHTML = `
      <section class="page-head"><div><h2>${esc(dateLabel)}</h2><p class="muted">One short quiz every day builds a lasting habit.</p></div></section>
      <section class="grid two-one">
        <div class="card daily-card">${status}</div>
        <div class="card streak-card"><h3>${icon('flame', 20)} ${d.streak}-day streak</h3><div class="week">${weekDots(d.week)}</div>
          <p class="muted small">Complete one daily quiz each day to grow your streak.</p></div>
      </section>`;
    const go = $('#daily-go', root);
    if (go) go.addEventListener('click', () => startDaily(go));
  }

  /* ------------------------------------------------------------------ page: subject quizzes */
  function subjectModal(subj) {
    const counts = [5, 10, 15, 20].filter((n) => n <= subj.count);
    if (!counts.length) counts.push(subj.count);
    const defaultCount = counts.includes(10) ? 10 : counts[counts.length - 1];
    openModal({
      title: `${subj.name} quiz`,
      html: `
        <p class="muted">${esc(subj.blurb)}</p>
        <label class="field"><span>Topic</span><select class="input" id="m-topic"><option value="">All topics (${subj.count})</option>
          ${subj.topics.map((t) => `<option value="${esc(t.name)}">${esc(t.name)} (${t.count})</option>`).join('')}</select></label>
        <div class="field-row">
          <label class="field"><span>Difficulty</span><select class="input" id="m-diff"><option value="">Any</option><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
          <label class="field"><span>Questions</span><select class="input" id="m-count">${counts.map((n) => `<option value="${n}" ${n === defaultCount ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
        </div>
        <p class="info-line" id="m-info"></p>`,
      actions: [
        { label: 'Cancel', cls: 'ghost' },
        { label: 'Start quiz', cls: 'primary', onClick: (m, btn) => {
          const body = { type: 'subject', subject: subj.name, count: parseInt($('#m-count', m.el).value, 10),
            topic: $('#m-topic', m.el).value || null, difficulty: $('#m-diff', m.el).value || null };
          startTest(body, btn);
        } },
      ],
      onMount: (m) => {
        const upd = () => {
          const n = parseInt($('#m-count', m.el).value, 10);
          $('#m-info', m.el).textContent = `Time limit: ${fmtDuration(n * (state.meta.seconds_per_question || 60))} - no negative marking.`;
        };
        $('#m-count', m.el).addEventListener('change', upd);
        upd();
      },
    });
  }

  async function viewSubjects(root) {
    if (!state.meta) state.meta = await api('/api/meta');
    const groups = {};
    state.meta.subjects.forEach((s) => { (groups[s.group] = groups[s.group] || []).push(s); });
    root.innerHTML = `
      <section class="page-head"><div><h2>Choose a subject</h2><p class="muted">Pick a subject, then narrow down by topic and difficulty. Every quiz is timed and scored automatically.</p></div></section>
      ${Object.entries(groups).map(([g, list]) => `
        <h3 class="section-title">${esc(g)}</h3>
        <div class="grid subjects">${list.map((s) => `
          <button type="button" class="subject-card" data-subject="${esc(s.name)}">
            <span class="sc-icon">${s.icon}</span><b>${esc(s.name)}</b><span class="muted">${esc(s.blurb)}</span>
            <span class="sc-meta">${s.count} questions &middot; ${s.topics.length} topics</span></button>`).join('')}</div>`).join('')}`;
    on(root, 'click', '[data-subject]', (e, el) => subjectModal(state.meta.subjects.find((s) => s.name === el.dataset.subject)));
  }

  /* ------------------------------------------------------------------ page: mock tests */
  function mockModal(ex) {
    openModal({
      title: ex.name, wide: true,
      html: `<p class="muted">${esc(ex.description)}</p>
        <div class="sum-grid"><div><b>${ex.total}</b><span>Questions</span></div><div><b>${Math.round(ex.duration / 60)} min</b><span>Duration</span></div><div><b>${ex.negative ? '-' + num(ex.negative) : 'None'}</b><span>Per wrong answer</span></div></div>
        <table class="mini-table"><thead><tr><th>Section</th><th>Questions</th></tr></thead><tbody>${ex.sections.map((s) => `<tr><td>${esc(s.name)}</td><td>${s.count}</td></tr>`).join('')}</tbody></table>
        <h4>Instructions</h4>
        <ul class="bullets"><li>+1 mark for every correct answer${ex.negative ? `, -${num(ex.negative)} for every wrong answer` : ''}. Unanswered questions score zero.</li>
        <li>The timer starts as soon as you begin and the test is submitted automatically at zero.</li>
        <li>Use <b>Mark for review</b> and the question palette to move around freely.</li>
        <li>This is a scaled-down practice paper inspired by the real exam - not the official format.</li></ul>`,
      actions: [
        { label: 'Not now', cls: 'ghost' },
        { label: 'Start mock test', cls: 'primary', onClick: (m, btn) => startTest({ type: 'mock', exam: ex.key }, btn) },
      ],
    });
  }
  async function viewMock(root) {
    if (!state.meta) state.meta = await api('/api/meta');
    root.innerHTML = `
      <section class="page-head"><div><h2>Competitive exam mock tests</h2><p class="muted">Full-length practice under real exam conditions: strict timer, section mix and negative marking.</p></div></section>
      <div class="grid exams">${state.meta.exams.map((ex) => `
        <article class="exam-card"><div class="exam-top"><span class="exam-badge">${esc(ex.badge)}</span><span class="muted small">${ex.total} questions &middot; ${Math.round(ex.duration / 60)} min</span></div>
          <h3>${esc(ex.name)}</h3><p class="muted">${esc(ex.description)}</p>
          <div class="chips">${ex.sections.map((s) => `<span class="chip">${esc(s.name)} <b>${s.count}</b></span>`).join('')}</div>
          <div class="exam-foot"><span class="small muted">Negative marking: ${ex.negative ? '-' + num(ex.negative) : 'none'}</span>
          <button class="btn primary" data-exam="${esc(ex.key)}" type="button">View &amp; start</button></div></article>`).join('')}</div>`;
    on(root, 'click', '[data-exam]', (e, el) => mockModal(state.meta.exams.find((x) => x.key === el.dataset.exam)));
  }

  /* ------------------------------------------------------------------ page: aptitude & reasoning */
  async function viewAptitude(root) {
    if (!state.meta) state.meta = await api('/api/meta');
    const subs = state.meta.subjects.filter((s) => s.group === 'Aptitude & Reasoning');
    const counts = [5, 10, 15, 20];
    root.innerHTML = `
      <section class="page-head"><div><h2>Aptitude &amp; Reasoning</h2><p class="muted">Sharpen speed and accuracy topic by topic. Tap a topic to start straight away.</p></div>
        <div class="seg" role="group" aria-label="Number of questions">${counts.map((n) => `<button type="button" class="${n === state.aptCount ? 'active' : ''}" data-count="${n}">${n} Qs</button>`).join('')}</div></section>
      <div class="grid two">${subs.map((s) => `
        <section class="card topic-card"><div class="card-head"><h3><span class="sc-icon sm">${s.icon}</span> ${esc(s.name)}</h3><span class="muted small">${s.count} questions</span></div>
          <p class="muted">${esc(s.blurb)}</p>
          <button class="btn primary" data-apt="${esc(s.name)}" data-topic="" type="button">Mixed practice</button>
          <div class="chips topics">${s.topics.map((t) => `<button type="button" class="chip btn-chip" data-apt="${esc(s.name)}" data-topic="${esc(t.name)}">${esc(t.name)} <b>${t.count}</b></button>`).join('')}</div>
        </section>`).join('')}</div>`;
    on(root, 'click', '[data-count]', (e, el) => {
      state.aptCount = parseInt(el.dataset.count, 10);
      $$('[data-count]', root).forEach((b) => b.classList.toggle('active', b === el));
    });
    on(root, 'click', '[data-apt]', (e, el) => startTest({ type: 'aptitude', subject: el.dataset.apt, topic: el.dataset.topic || null, count: state.aptCount }, el));
  }

  /* ------------------------------------------------------------------ page: AI assistant */
  function chatMessageHTML(m, i) {
    if (m.role === 'user') return `<div class="msg user"><div class="bubble">${esc(m.text)}</div></div>`;
    let extra = '';
    if (m.question) {
      const q = m.question, r = m.result;
      extra = `<div class="ai-q" data-qi="${i}"><div class="ai-q-meta"><span class="tag">${esc(q.subject)}</span><span class="tag soft">${esc(q.topic)}</span></div>
        <p class="ai-q-text">${esc(q.question)}</p>
        <div class="ai-opts">${q.options.map((o, k) => {
          let cls = '';
          if (r) cls = k === r.correct_index ? 'right' : k === m.picked ? 'wrong' : 'dim';
          return `<button type="button" class="ai-opt ${cls}" data-pick="${k}" ${r ? 'disabled' : ''}><span class="opt-key">${'ABCD'[k]}</span>${esc(o)}</button>`;
        }).join('')}</div>
        ${r ? `<div class="ai-explain ${r.correct ? 'ok' : 'bad'}"><b>${r.correct ? 'Correct!' : 'Not quite.'}</b> ${r.correct ? '' : `The answer is <b>${esc(r.correct_answer)}</b>. `}${esc(r.explanation)}</div>` : ''}</div>`;
    }
    return `<div class="msg bot"><span class="bot-ic">${icon('sparkles', 18)}</span><div class="bubble">${md(m.text)}${extra}</div></div>`;
  }
  function paintChat(root) {
    const log = $('#chat-log', root);
    log.innerHTML = state.chat.map(chatMessageHTML).join('');
    $('#chat-chips', root).innerHTML = state.chatSuggestions.map((s) => `<button type="button" class="chip btn-chip" data-suggest="${esc(s)}">${esc(s)}</button>`).join('');
    log.scrollTop = log.scrollHeight;
  }
  async function askAssistant(root, text, { silentUser = false } = {}) {
    const input = $('#chat-input', root);
    if (text && !silentUser) state.chat.push({ role: 'user', text });
    paintChat(root);
    const log = $('#chat-log', root);
    const typing = document.createElement('div');
    typing.className = 'msg bot';
    typing.innerHTML = `<span class="bot-ic">${icon('sparkles', 18)}</span><div class="bubble typing"><i></i><i></i><i></i></div>`;
    log.appendChild(typing);
    log.scrollTop = log.scrollHeight;
    input.disabled = true;
    try {
      const res = await api('/api/assistant', { method: 'POST', body: { message: text } });
      state.chat.push({ role: 'bot', text: res.reply, question: res.question || null });
      state.chatSuggestions = res.suggestions || [];
    } catch (e) {
      if (!state.user) return;
      state.chat.push({ role: 'bot', text: `Sorry, I couldn't answer that: ${e.message}` });
    } finally {
      input.disabled = false;
      if (document.body.contains(root)) { paintChat(root); input.focus(); }
    }
  }
  async function viewAssistant(root) {
    root.innerHTML = `
      <section class="page-head"><div><h2>AI Question Assistant</h2><p class="muted">Solve aptitude problems, revise formulas, look up facts or practise with endless generated questions. Runs fully offline - no paid API.</p></div></section>
      <div class="chat card">
        <div class="chat-log" id="chat-log" aria-live="polite"></div>
        <div class="chips chat-chips" id="chat-chips"></div>
        <form class="chat-form" id="chat-form" autocomplete="off">
          <input class="input" id="chat-input" type="text" maxlength="500" placeholder="Try: 20% of 450, quiz me on History, formula for compound interest..." aria-label="Message">
          <button class="btn primary" type="submit">${icon('send', 18)}<span>Send</span></button>
          <button class="btn ghost" type="button" id="chat-clear" title="Clear conversation">Clear</button>
        </form>
      </div>`;
    const form = $('#chat-form', root), input = $('#chat-input', root);
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      input.value = '';
      askAssistant(root, text);
    });
    $('#chat-clear', root).addEventListener('click', () => {
      state.chat = []; state.chatSuggestions = [];
      askAssistant(root, '', { silentUser: true });
    });
    on(root, 'click', '[data-suggest]', (e, el) => askAssistant(root, el.dataset.suggest));
    on(root, 'click', '[data-pick]', async (e, el) => {
      const holder = el.closest('[data-qi]');
      const m = state.chat[parseInt(holder.dataset.qi, 10)];
      if (!m || m.result) return;
      $$('.ai-opt', holder).forEach((b) => { b.disabled = true; });
      try {
        const r = await api('/api/assistant/check', { method: 'POST', body: { token: m.question.token, selected: parseInt(el.dataset.pick, 10) } });
        m.picked = parseInt(el.dataset.pick, 10);
        m.result = r;
        state.chatSuggestions = ['Quiz me on ' + (m.question.subject), 'Generate an aptitude question', 'Formula for percentage'];
        paintChat(root);
      } catch (ex) { toast(ex.message, 'error'); $$('.ai-opt', holder).forEach((b) => { b.disabled = false; }); }
    });
    paintChat(root);
    if (!state.chat.length) await askAssistant(root, '', { silentUser: true });
    if (state.assistantPrefill) { input.value = state.assistantPrefill; state.assistantPrefill = ''; input.focus(); }
  }

  /* ------------------------------------------------------------------ page: performance */
  async function viewPerformance(root) {
    const d = await api('/api/dashboard');
    const s = d.stats;
    if (!s.tests_taken) {
      root.innerHTML = `<div class="card empty"><div class="empty-ic">${icon('chart', 36)}</div><h2>No performance data yet</h2>
        <p class="muted">Complete a quiz or mock test and your analytics will appear here.</p>
        <a class="btn primary" href="#/daily">Take today's quiz</a></div>`;
      return;
    }
    const typeNames = { daily: 'Daily quizzes', subject: 'Subject quizzes', aptitude: 'Aptitude & reasoning', mock: 'Mock tests' };
    const maxType = Math.max(...Object.values(d.by_type), 1);
    root.innerHTML = `
      <section class="grid stats">
        <div class="stat"><span class="stat-ic c1">${icon('clipboard')}</span><div><b>${s.tests_taken}</b><span>Tests completed</span></div></div>
        <div class="stat"><span class="stat-ic c2">${icon('target')}</span><div><b>${s.avg_percentage}%</b><span>Average score</span></div></div>
        <div class="stat"><span class="stat-ic c3">${icon('trophy')}</span><div><b>${s.best_percentage}%</b><span>Best score</span></div></div>
        <div class="stat"><span class="stat-ic c4">${icon('clock')}</span><div><b>${fmtDuration(s.time_spent)}</b><span>Time practising</span></div></div>
      </section>
      <section class="grid two-one">
        <div class="card"><div class="card-head"><h3>Score trend</h3><span class="muted small">Last ${d.trend.length} tests (percentage)</span></div><div class="chart-wrap">${lineChart(d.trend.map((t) => ({ label: t.title, value: t.percentage })))}</div></div>
        <div class="card"><div class="card-head"><h3>Answer breakdown</h3></div><div class="donut-wrap">${donut(s.correct, s.wrong, s.skipped)}</div>
          <ul class="legend-list"><li><i class="lg answered"></i>Correct <b>${s.correct}</b></li><li><i class="lg wrongc"></i>Wrong <b>${s.wrong}</b></li><li><i class="lg skipc"></i>Skipped <b>${s.skipped}</b></li></ul></div>
      </section>
      <section class="grid two">
        <div class="card"><div class="card-head"><h3>Accuracy by subject</h3></div>
          ${d.subject_performance.length ? `<div class="bars">${d.subject_performance.map((x) => `
            <div class="bar-row"><div class="bar-label"><span>${esc(x.subject)}</span><b>${x.accuracy}%</b></div>
            <div class="bar"><div class="bar-fill ${pctClass(x.accuracy)}" style="width:${clamp(x.accuracy, 2, 100)}%"></div></div>
            <small class="muted">${x.correct} of ${x.attempted} answered correctly</small></div>`).join('')}</div>` : '<p class="empty-note">No answered questions yet.</p>'}</div>
        <div class="card"><div class="card-head"><h3>Insights</h3></div>
          <h4 class="mini-h">Needs more practice</h4>
          ${(d.weak_subjects.length || d.weak_topics.length) ? `<ul class="insight">${d.weak_subjects.map((w) => `<li><span><b>${esc(w.subject)}</b><small>${w.accuracy}% over ${w.attempted} questions</small></span><button class="btn sm primary" data-practice="${esc(w.subject)}" type="button">Practise</button></li>`).join('')}
            ${d.weak_topics.map((w) => `<li><span><b>${esc(w.topic)}</b><small>${esc(w.subject)} &middot; ${w.accuracy}% over ${w.attempted} questions</small></span><button class="btn sm ghost" data-practice="${esc(w.subject)}" type="button">Practise</button></li>`).join('')}</ul>`
            : '<p class="empty-note">Nothing flagged. Keep practising to unlock insights.</p>'}
          <h4 class="mini-h">Strong areas</h4>
          ${d.strong_topics.length ? `<ul class="insight">${d.strong_topics.map((w) => `<li><span><b>${esc(w.topic)}</b><small>${esc(w.subject)} &middot; ${w.accuracy}% over ${w.attempted} questions</small></span><span class="pill good">${w.accuracy}%</span></li>`).join('')}</ul>` : '<p class="empty-note">Topics above 75% accuracy will show here.</p>'}
          <h4 class="mini-h">Tests by type</h4>
          <div class="bars slim">${Object.entries(d.by_type).map(([k, n]) => `<div class="bar-row"><div class="bar-label"><span>${esc(typeNames[k] || k)}</span><b>${n}</b></div><div class="bar"><div class="bar-fill neutral" style="width:${(n / maxType) * 100}%"></div></div></div>`).join('')}</div>
        </div>
      </section>`;
    on(root, 'click', '[data-practice]', (e, el) => startTest({ type: 'subject', subject: el.dataset.practice, count: 10 }, el));
  }

  /* ------------------------------------------------------------------ page: history */
  async function viewHistory(root) {
    const filter = state.historyFilter;
    const data = await api('/api/history' + (filter !== 'all' ? `?type=${encodeURIComponent(filter)}` : ''));
    const filters = [['all', 'All'], ['daily', 'Daily'], ['subject', 'Subject'], ['aptitude', 'Aptitude'], ['mock', 'Mock']];
    root.innerHTML = `
      <section class="page-head"><div><h2>Previous tests</h2><p class="muted">Every test you finish is saved. Open one to review each question with explanations.</p></div></section>
      <div class="seg wrap" role="group" aria-label="Filter by type">${filters.map(([k, l]) => `<button type="button" class="${k === filter ? 'active' : ''}" data-filter="${k}">${l}</button>`).join('')}</div>
      ${data.tests.length ? `<div class="card table-card"><div class="hist-head"><span>Test</span><span>Score</span><span>Result</span><span>Time</span><span></span></div>
        ${data.tests.map((t) => `
          <div class="hist-row" data-id="${t.id}">
            <span class="hist-main"><span class="badge b-${esc(t.type)}">${esc(TYPE_LABEL[t.type] || t.type)}</span><span><b>${esc(t.title)}</b><small>${esc(fmtDate(t.submitted_at))}</small></span></span>
            <span class="hist-score">${num(t.score)} / ${t.total}<small>${t.correct} correct &middot; ${t.wrong} wrong</small></span>
            <span><span class="pill ${pctClass(t.percentage)}">${t.percentage}%</span></span>
            <span class="hist-time">${fmtDuration(t.time_taken)}</span>
            <span class="hist-actions"><a class="btn sm ghost" href="#/result/${t.id}">View</a><button class="btn sm icon-danger" data-del="${t.id}" type="button" aria-label="Delete this result">${icon('trash', 16)}</button></span>
          </div>`).join('')}</div>`
        : `<div class="card empty"><div class="empty-ic">${icon('history', 36)}</div><h2>No tests found</h2><p class="muted">${filter === 'all' ? 'Take a quiz and it will be saved here.' : 'You have no tests of this type yet.'}</p><a class="btn primary" href="#/daily">Take a quiz</a></div>`}`;
    on(root, 'click', '[data-filter]', (e, el) => { state.historyFilter = el.dataset.filter; router(); });
    on(root, 'click', '[data-del]', async (e, el) => {
      if (!(await confirmBox('Delete this result?', 'This permanently removes the test from your history and statistics.', 'Delete', true))) return;
      try { await api('/api/history/' + el.dataset.del, { method: 'DELETE' }); toast('Result deleted.', 'success'); router(); }
      catch (ex) { toast(ex.message, 'error'); }
    });
  }

  /* ------------------------------------------------------------------ page: result & review */
  function verdict(p) {
    return p >= 85 ? ['Outstanding!', 'You are well prepared for this topic.']
      : p >= 65 ? ['Great job!', 'A little more polish and you will be exam-ready.']
        : p >= 40 ? ['Good effort.', 'Review the explanations below to close the gaps.']
          : ['Keep going.', 'Study the explanations carefully and try again - improvement comes quickly.'];
  }
  function reviewItem(r) {
    const label = { correct: 'Correct', wrong: 'Wrong', skipped: 'Skipped' }[r.status];
    const optRows = r.options.map((o, i) => {
      let cls = '', tag = '';
      if (i === r.correct_index) { cls = 'right'; tag = i === r.selected_index ? 'Your answer - correct' : 'Correct answer'; }
      else if (i === r.selected_index) { cls = 'wrong'; tag = 'Your answer'; }
      return `<li class="${cls}"><span class="opt-key">${'ABCD'[i]}</span><span class="rv-text">${esc(o)}</span>${tag ? `<span class="rv-tag">${tag}</span>` : ''}</li>`;
    }).join('');
    let why = '';
    if (r.status === 'wrong') why = `<p class="why bad"><b>Why your answer is wrong:</b> you chose &ldquo;${esc(r.selected_answer)}&rdquo;, but the correct answer is &ldquo;${esc(r.correct_answer)}&rdquo;.</p>`;
    else if (r.status === 'skipped') why = `<p class="why skip"><b>Not attempted.</b> The correct answer is &ldquo;${esc(r.correct_answer)}&rdquo;.</p>`;
    else why = `<p class="why ok"><b>Well done!</b> &ldquo;${esc(r.correct_answer)}&rdquo; is correct.</p>`;
    return `<article class="review ${r.status}">
      <header><span class="num">Q${r.number}</span><span class="tag">${esc(r.subject)}</span><span class="tag soft">${esc(r.topic)}</span>
        <span class="status-pill ${r.status}">${label}</span></header>
      <h3>${esc(r.question)}</h3><ul class="rv-options">${optRows}</ul>
      <div class="explain"><b>Explanation</b>${why}<p>${esc(r.explanation)}</p>
        ${r.status !== 'correct' ? `<button class="btn sm ghost" data-ask="${r.id}" type="button">${icon('sparkles', 14)} Ask AI assistant</button>` : ''}</div></article>`;
  }

  async function viewResult(root, id) {
    if (!id) { location.hash = '#/history'; return; }
    const data = await api('/api/history/' + encodeURIComponent(id));
    const t = data.test;
    const [head, sub] = verdict(t.percentage);
    const again = { daily: 'daily', subject: 'subjects', aptitude: 'aptitude', mock: 'mock' }[t.type] || 'home';
    let filter = 'all';
    const counts = { all: data.review.length, correct: t.correct, wrong: t.wrong, skipped: t.skipped };

    root.innerHTML = `
      <section class="page-head"><div><span class="badge b-${esc(t.type)}">${esc(TYPE_LABEL[t.type] || t.type)}</span><h2>${esc(t.title)}</h2>
        <p class="muted">${esc(fmtDate(t.submitted_at))}</p></div>
        <div class="head-actions"><a class="btn ghost" href="#/history">All results</a><a class="btn primary" href="#/${again}">Take another ${icon('arrow', 16)}</a></div></section>

      <section class="card result-card">
        <div class="result-ring">${scoreRing(t.percentage)}</div>
        <div class="result-info"><h3>${head}</h3><p class="muted">${sub}</p>
          <div class="result-grid">
            <div><b>${num(t.score)} <small>/ ${t.total}</small></b><span>Marks${t.negative ? ` (-${num(t.negative)} per wrong)` : ''}</span></div>
            <div class="c-good"><b>${t.correct}</b><span>Correct</span></div>
            <div class="c-bad"><b>${t.wrong}</b><span>Wrong</span></div>
            <div class="c-skip"><b>${t.skipped}</b><span>Skipped</span></div>
            <div><b>${t.accuracy}%</b><span>Accuracy</span></div>
            <div><b>${fmtDuration(t.time_taken)}</b><span>of ${fmtDuration(t.duration)}</span></div>
          </div></div></section>

      ${data.breakdown.length > 1 ? `<section class="card"><div class="card-head"><h3>Subject breakdown</h3></div><div class="bars">${data.breakdown.map((b) => `
        <div class="bar-row"><div class="bar-label"><span>${esc(b.subject)}</span><b>${b.correct}/${b.total}</b></div>
        <div class="stack"><i class="s-good" style="width:${(b.correct / b.total) * 100}%"></i><i class="s-bad" style="width:${(b.wrong / b.total) * 100}%"></i><i class="s-skip" style="width:${(b.skipped / b.total) * 100}%"></i></div></div>`).join('')}</div></section>` : ''}

      <section><div class="card-head spaced"><h3>Review answers</h3>
        <div class="seg wrap" id="rv-filter" role="group" aria-label="Filter review">${[['all', 'All'], ['wrong', 'Wrong'], ['skipped', 'Skipped'], ['correct', 'Correct']].map(([k, l]) => `<button type="button" class="${k === 'all' ? 'active' : ''}" data-rv="${k}">${l} (${counts[k]})</button>`).join('')}</div></div>
        <div id="rv-list" class="rv-list"></div></section>`;

    const list = $('#rv-list', root);
    const paint = () => {
      const items = data.review.filter((r) => filter === 'all' || r.status === filter);
      list.innerHTML = items.length ? items.map(reviewItem).join('') : '<div class="card empty"><p class="muted">Nothing to show for this filter.</p></div>';
    };
    paint();
    on(root, 'click', '[data-rv]', (e, el) => {
      filter = el.dataset.rv;
      $$('[data-rv]', root).forEach((b) => b.classList.toggle('active', b === el));
      paint();
    });
    on(root, 'click', '[data-ask]', (e, el) => {
      const r = data.review.find((x) => String(x.id) === el.dataset.ask);
      if (r) { state.assistantPrefill = r.question; location.hash = '#/assistant'; }
    });
  }

  /* ------------------------------------------------------------------ boot */
  function wireChrome() {
    buildChrome();
    $('#menu-btn').addEventListener('click', () => document.body.classList.toggle('nav-open'));
    $('#backdrop').addEventListener('click', closeNav);
    $('#theme-btn').addEventListener('click', toggleTheme);
    $('#btn-logout').addEventListener('click', logout);
    on($('#nav'), 'click', '.nav-item', closeNav);
  }

  async function init() {
    wireChrome();
    try {
      const me = await api('/api/me');
      if (me.user) {
        state.user = me.user;
        state.meta = await api('/api/meta');
        setUserChip();
        if (!location.hash || location.hash === '#/test') location.hash = '#/home'; else router();
        return;
      }
    } catch (e) {
      toast(e.message, 'error');
    }
    renderAuth('login');
  }

  init();
})();
