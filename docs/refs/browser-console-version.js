/*
 * Steam free-license bulk remover (handles the 100-per-page licenses list)
 * -----------------------------------------------------------------------
 * 1. Open https://store.steampowered.com/account/licenses/ while logged in.
 * 2. F12 -> Console, paste this whole file, press Enter.
 * 3. A small panel appears in the top-right corner. Click "Start".
 *    A helper window opens (allow pop-ups for store.steampowered.com if the
 *    browser asks). Leave both windows open; do not use the helper window.
 *
 * What it does: the helper window walks through Steam's license pages using
 * the real "Next" link. Every license that has a "Remove" link is removed.
 * Purchases and gifts have no such link, so they are never touched.
 *
 * Steam only allows a few removals at a time and then answers "rate limit"
 * (code 84). The script then waits and retries the same license, forever.
 *
 * Stop:    click "Stop" in the panel (or close the tab).
 * Resume:  reload the licenses page and paste the script again. Removed
 *          licenses are gone from the list, so it continues with the rest.
 */
(() => {
  'use strict';

  // ----------------------------- settings -----------------------------
  const CONFIG = {
    // Optional: licenses to KEEP. Strings match anywhere in the name
    // (case-insensitive), /regex/ is tested against the name, numbers are
    // package IDs. Empty = remove every removable free license.
    KEEP: [
      // 'Counter-Strike 2',
      // /Limited Free Promotional/i,
    ],
    DELAY_MS: 3000,          // pause after a successful removal
    RETRY_MS: 2 * 60e3,      // wait before retrying after a rate limit
    PAGE_SETTLE_MS: 800,     // pause after each page load in the helper window
    PAGE_TIMEOUT_MS: 60e3,   // how long to wait for a page to load
  };
  // --------------------------------------------------------------------

  const LICENSES_URL = 'https://store.steampowered.com/account/licenses/';

  if (location.hostname !== 'store.steampowered.com' || !location.pathname.startsWith('/account/licenses')) {
    console.error('Run this on ' + LICENSES_URL);
    return;
  }
  if (window.steamRemover && window.steamRemover.running) {
    console.warn('Already running. Click Stop in the panel first.');
    return;
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const log = (...a) => console.log('%c[remover]', 'color:#66c0f4', ...a);

  const state = {
    running: false, stop: false,
    removed: 0, failed: 0, rateLimits: 0, startedAt: 0, endedAt: 0,
    accountTotal: null, page: 1, failures: [],
  };
  window.steamRemover = state;

  // pause that reacts to Stop within a few seconds
  async function pause(ms) {
    for (let left = ms; left > 0 && !state.stop; left -= 2000) await sleep(Math.min(2000, left));
  }

  // lifetime counter across reloads (cosmetic only)
  const lifetime = {
    get() { try { return parseInt(localStorage.getItem('slrRemovedTotal'), 10) || 0; } catch (e) { return 0; } },
    add() { try { localStorage.setItem('slrRemovedTotal', String(this.get() + 1)); } catch (e) {} },
  };

  // ------------------------------ panel -------------------------------
  const old = document.getElementById('slr-panel');
  if (old) old.remove();
  const panel = document.createElement('div');
  panel.id = 'slr-panel';
  panel.style.cssText = 'position:fixed;top:12px;right:12px;z-index:99999;width:320px;padding:12px 14px;' +
    'background:#171a21;color:#c7d5e0;border:1px solid #66c0f4;border-radius:6px;' +
    'font:13px/1.45 Arial,sans-serif;box-shadow:0 4px 18px rgba(0,0,0,.6)';
  const title = document.createElement('div');
  title.textContent = 'Free license remover';
  title.style.cssText = 'font-weight:bold;color:#fff;margin-bottom:6px';
  const info = document.createElement('div');
  info.style.cssText = 'white-space:pre-line;margin-bottom:10px';
  const btn = document.createElement('button');
  btn.style.cssText = 'padding:6px 14px;border:0;border-radius:3px;background:#66c0f4;color:#171a21;' +
    'font-weight:bold;cursor:pointer';
  panel.appendChild(title); panel.appendChild(info); panel.appendChild(btn);
  document.body.appendChild(panel);

  let note = 'Removes every free license that has a "Remove" link, on all pages. ' +
    'This cannot be undone for giveaways that are no longer free.';
  function render() {
    btn.textContent = state.running ? (state.stop ? 'Stopping...' : 'Stop') : 'Start';
    const lines = [note];
    if (state.startedAt) {
      const elapsed = (state.running ? Date.now() : state.endedAt) - state.startedAt;
      const hours = elapsed / 3600e3;
      const sec = Math.floor(elapsed / 1000);
      const pad = (n) => String(n).padStart(2, '0');
      const days = Math.floor(sec / 86400);
      const clock = (days ? days + 'd ' : '') +
        `${pad(Math.floor((sec % 86400) / 3600))}:${pad(Math.floor((sec % 3600) / 60))}:${pad(sec % 60)}`;
      const rate = hours > 0.05 ? state.removed / hours : null;
      lines.push('');
      lines.push(`Running: ${clock}`);
      lines.push(`Removed this run: ${state.removed}   (all runs: ${lifetime.get()})`);
      if (state.failed) lines.push(`Could not remove: ${state.failed}`);
      lines.push(`Rate-limit waits: ${state.rateLimits}`);
      if (state.accountTotal != null) lines.push(`Licenses left on account: ${state.accountTotal}`);
      if (rate) lines.push(`Pace: ${rate.toFixed(1)} per hour`);
    }
    info.textContent = lines.join('\n');
    document.title = state.running ? `${state.removed} removed` : document.title;
  }
  function say(msg) { note = msg; log(msg); render(); }

  // -------------------------- helper window ---------------------------
  let w = null;

  // wait until the helper window shows a freshly loaded document
  async function waitLoaded() {
    for (let waited = 0; waited < CONFIG.PAGE_TIMEOUT_MS; waited += 250) {
      await sleep(250);
      if (!w || w.closed) throw new Error('HELPER_CLOSED');
      try {
        if (w.location.href !== 'about:blank' && w.document.readyState === 'complete' && !w.__slrSeen) {
          w.__slrSeen = true;
          await sleep(CONFIG.PAGE_SETTLE_MS);
          if (!w.location.pathname.startsWith('/account/licenses')) throw new Error('LOGGED_OUT');
          return w.document;
        }
      } catch (e) {
        if (e.message === 'LOGGED_OUT') throw e;   // anything else: page still loading
      }
    }
    throw new Error('PAGE_TIMEOUT');
  }

  async function gotoFirst() {
    for (let attempt = 1; ; attempt++) {
      try {
        w.location.href = LICENSES_URL;
        const doc = await waitLoaded();
        state.page = 1;
        return doc;
      } catch (e) {
        if (e.message !== 'PAGE_TIMEOUT' || attempt >= 5) throw e;
        log('Licenses page did not load, retrying...');
        await pause(15000);
      }
    }
  }

  // ----------------------------- parsing ------------------------------
  const skip = new Set();           // ids already handled, kept or given up on

  const isKept = (id, name) => CONFIG.KEEP.some((k) =>
    typeof k === 'number' ? String(k) === id
      : k instanceof RegExp ? k.test(name)
      : name.toLowerCase().includes(String(k).toLowerCase()));

  function collect(doc) {
    const m = (doc.body ? doc.body.textContent : '').match(/Showing licenses[^\n]*?of\s+([\d.,]+)/i);
    if (m) state.accountTotal = parseInt(m[1].replace(/[.,]/g, ''), 10);

    const out = [];
    for (const a of doc.querySelectorAll('a[href^="javascript:RemoveFreeLicense"]')) {
      const href = a.getAttribute('href') || '';
      const im = href.match(/RemoveFreeLicense\(\s*(\d+)\s*(?:,\s*'([^']*)')?/);
      if (!im || skip.has(im[1])) continue;
      let name = '';
      if (im[2]) { try { name = decodeURIComponent(escape(atob(im[2]))); } catch (e) { name = ''; } }
      if (!name) {
        const cell = a.closest('td');
        name = cell ? cell.textContent.replace(a.textContent, '').replace(/\s+/g, ' ').trim() : '';
      }
      if (isKept(im[1], name)) { skip.add(im[1]); continue; }
      out.push({ id: im[1], name });
    }
    return out;
  }

  // ----------------------------- removal ------------------------------
  // returns 'ok' | 'ratelimit' | 'session' | 'network' | 'error'
  async function removeOne(id, sessionId) {
    let res;
    try {
      res = await fetch('https://store.steampowered.com/account/removelicense', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8' },
        body: `sessionid=${encodeURIComponent(sessionId)}&packageid=${encodeURIComponent(id)}`,
      });
    } catch (e) { return 'network'; }
    if (res.status === 429) return 'ratelimit';
    if (res.status === 401 || res.status === 403) return 'session';
    if (res.status >= 500) return 'network';
    if (!res.ok) return 'error';
    let data;
    try { data = await res.json(); } catch (e) { return 'error'; }
    const code = data && data.success;
    if (code === 1 || code === 29) return 'ok';      // 29 = already removed
    if (code === 84) return 'ratelimit';             // rate limit exceeded
    if (code === 21) return 'session';               // session expired
    return 'error';
  }

  // ---------------------------- main loop -----------------------------
  async function run() {
    let walkFails = 0, sessionFails = 0, finished = false;

    outer: while (!state.stop) {
      // 1. from the first page, walk forward to the first page with something to remove
      let doc = await gotoFirst();
      let batch;
      for (;;) {
        if (state.stop) break outer;
        batch = collect(doc);
        if (batch.length) break;
        const next = doc.querySelector('a.license_paginator_next');
        if (!next) { finished = true; break outer; }
        next.click();
        doc = await waitLoaded();
        if (!/[?&]offset=\d+/.test(w.location.search)) {
          // Steam sent us back to the start (page token expired) - walk again
          if (++walkFails > 5) throw new Error('PAGING_FAILED');
          continue outer;
        }
        state.page++;
        say(`Looking for removable licenses... page ${state.page}`);
      }
      walkFails = 0;
      let sessionId = w.g_sessionID || (typeof g_sessionID !== 'undefined' ? g_sessionID : '');
      if (!sessionId) throw new Error('LOGGED_OUT');

      // 2. remove everything found on that page
      for (const lic of batch) {
        let tries = 0;
        while (!state.stop) {
          say(`Removing: ${lic.name || 'package ' + lic.id}`);
          const r = await removeOne(lic.id, sessionId);

          if (r === 'ok') {
            skip.add(lic.id); state.removed++; lifetime.add(); sessionFails = 0;
            if (state.accountTotal) state.accountTotal--;
            render();
            await pause(CONFIG.DELAY_MS);
            break;
          }
          if (r === 'ratelimit') {
            state.rateLimits++;
            say(`Steam rate limit reached. Retrying at ` +
                new Date(Date.now() + CONFIG.RETRY_MS).toLocaleTimeString() + '.');
            await pause(CONFIG.RETRY_MS);
            continue;
          }
          if (r === 'session') {
            if (++sessionFails > 3) throw new Error('LOGGED_OUT');
            say('Session expired, refreshing...');
            await gotoFirst();
            sessionId = w.g_sessionID || sessionId;
            continue;
          }
          if (r === 'network') {
            say('No connection to Steam. Retrying in a minute.');
            await pause(60e3);
            continue;
          }
          if (++tries >= 3) {
            skip.add(lic.id); state.failed++; state.failures.push(lic);
            log(`Skipping ${lic.name || lic.id} (package ${lic.id}) after 3 failed attempts.`);
            break;
          }
          await pause(15000);
        }
        if (state.stop) break outer;
      }
      // 3. loop: removed licenses are gone, so start again from the first page
    }
    return finished;
  }

  btn.addEventListener('click', async () => {
    if (state.running) { state.stop = true; render(); return; }

    w = window.open('about:blank', 'slrHelper', 'width=760,height=620');
    if (!w) {
      say('The browser blocked the helper window. Allow pop-ups for store.steampowered.com, then click Start again.');
      return;
    }
    state.running = true; state.stop = false; state.startedAt = Date.now();
    const ticker = setInterval(render, 1000);
    state.removed = 0; state.failed = 0; state.rateLimits = 0;
    say('Starting...');
    try {
      const finished = await run();
      say(finished
        ? 'Finished: no removable free licenses are left.'
        : 'Stopped. Click Start (or reload and paste the script again) to continue.');
    } catch (e) {
      const why = {
        HELPER_CLOSED: 'The helper window was closed. Click Start to continue.',
        LOGGED_OUT: 'Steam asked for a login. Log in again, reload this page and paste the script again.',
        PAGE_TIMEOUT: 'The licenses page keeps failing to load. Try again later with Start.',
        PAGING_FAILED: 'Steam keeps rejecting the page links. Try again later with Start.',
      }[e.message];
      say(why || 'Unexpected error: ' + e.message);
      if (!why) console.error(e);
    }
    state.running = false; state.endedAt = Date.now();
    clearInterval(ticker);
    if (state.failures.length) { log('Could not remove:'); console.table(state.failures); }
    render();
  });

  render();
  log('Panel added in the top-right corner. Click Start.');
})();
