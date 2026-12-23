// Zero-laptop Control Center (Drive-Only, No YouTube, Smart Multi-Key Auto-Switch Router)
const $ = (id) => document.getElementById(id);

function detectRepo() {
  const host = window.location.hostname;
  const parts = window.location.pathname.split('/').filter(Boolean);
  if (host.endsWith('.github.io') && parts.length >= 1) {
    return `${host.replace('.github.io', '')}/${parts[0]}`;
  }
  return localStorage.getItem('ytms_repo') || '';
}

function log(msg) {
  $('logBox').textContent = `[${new Date().toLocaleTimeString()}] ${msg}`;
}

function updateLinks(repo) {
  if (!repo || !repo.includes('/')) return;
  $('btnOpenActions').href = `https://github.com/${repo}/actions`;
  if ($('btnActionsLive')) $('btnActionsLive').href = `https://github.com/${repo}/actions`;
  $('btnColab').href = `https://colab.research.google.com/github/${repo}/blob/main/colab/Manga_Studio_Colab.ipynb`;
}

function getWorkerApi() {
  const qs = new URLSearchParams(window.location.search).get('api');
  if (qs && /^https?:\/\//i.test(qs.trim())) {
    const clean = qs.trim().replace(/\/+$/, '');
    localStorage.setItem('ytms_api', clean);
    return clean;
  }
  return (localStorage.getItem('ytms_api') || '').trim().replace(/\/+$/, '');
}

function hasSavedAuth() {
  const api = getWorkerApi();
  if (api && localStorage.getItem('ytms_pass')) return true;
  return Boolean(localStorage.getItem('ytms_token'));
}

function getAuth() {
  const repo = $('repoInput').value.trim();
  const api = getWorkerApi();
  const pass = (localStorage.getItem('ytms_pass') || '').trim();
  if (api && pass) {
    if (repo && repo.includes('/')) {
      localStorage.setItem('ytms_repo', repo);
      updateLinks(repo);
    }
    return { repo, api, pass, mode: 'worker' };
  }
  const token = $('ghToken').value.trim();
  if (!repo || !repo.includes('/')) throw new Error('Enter repo as username/repo');
  if (!token) throw new Error('Paste your GitHub PAT first (or unlock with your passcode link)');
  localStorage.setItem('ytms_repo', repo);
  localStorage.setItem('ytms_token', token);
  updateLinks(repo);
  return { repo, token, mode: 'pat' };
}

async function ghFetch(path, opts = {}) {
  const auth = getAuth();
  const url = auth.mode === 'worker'
    ? `${auth.api}/gh${path}`
    : `https://api.github.com/repos/${auth.repo}${path}`;
  const authHeaders = auth.mode === 'worker'
    ? { 'X-Studio-Pass': auth.pass }
    : { Authorization: `Bearer ${auth.token}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' };
  const res = await fetch(url, {
    cache: 'no-store',
    ...opts,
    headers: {
      ...authHeaders,
      ...(opts.headers || {}),
    },
  });
  if (!res.ok) {
    const t = await res.text();
    throw new Error(`GitHub ${res.status}: ${t.slice(0, 140)}`);
  }
  return res.status === 204 ? null : res.json();
}

// Passcode-encrypted device-sync magic link (PBKDF2 + AES-GCM-256 in URL #vault=..., never sent to server)
const _b64uEnc = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
const _b64uDec = (str) => Uint8Array.from(atob(str.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));

async function _deriveAesKey(passcode, salt) {
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(passcode), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey(
    { name: 'PBKDF2', salt, iterations: 150000, hash: 'SHA-256' },
    base,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt']
  );
}

async function encryptMagicVault(obj, passcode) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await _deriveAesKey(passcode, salt);
  const cipher = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(JSON.stringify(obj))));
  const out = new Uint8Array(28 + cipher.length);
  out.set(salt, 0); out.set(iv, 16); out.set(cipher, 28);
  return _b64uEnc(out);
}

async function decryptMagicVault(blob, passcode) {
  const raw = _b64uDec(blob);
  const key = await _deriveAesKey(passcode, raw.slice(0, 16));
  const plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: raw.slice(16, 28) }, key, raw.slice(28));
  return JSON.parse(new TextDecoder().decode(plain));
}

function b64ToBytes(b64) {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
function bytesToB64(bytes) {
  let s = '';
  bytes.forEach((b) => (s += String.fromCharCode(b)));
  return btoa(s);
}

// Pure-JS RFC 7693 BLAKE2b (unkeyed, up to 64-byte output) — zero external CDN dependency
const _B2B_IV = [
  0x6a09e667f3bcc908n, 0xbb67ae8584caa73bn, 0x3c6ef372fe94f82bn, 0xa54ff53a5f1d36f1n,
  0x510e527fade682d1n, 0x9b05688c2b3e6c1fn, 0x1f83d9abfb41bd6bn, 0x5be0cd19137e2179n,
];
const _B2B_SIGMA = [
  [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15],
  [14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3],
  [11,8,12,0,5,2,15,13,10,14,3,6,7,1,9,4],
  [7,9,3,1,13,12,11,14,2,6,5,10,4,0,15,8],
  [9,0,5,7,2,4,10,15,14,1,11,12,6,8,3,13],
  [2,12,6,10,0,11,8,3,4,13,7,5,15,14,1,9],
  [12,5,1,15,14,13,4,10,0,7,6,3,9,2,8,11],
  [13,11,7,14,12,1,3,9,5,0,15,4,8,6,2,10],
  [6,15,14,9,11,3,0,8,12,2,13,7,1,4,10,5],
  [10,2,8,4,7,6,1,5,15,11,9,14,3,12,13,0],
  [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15],
  [14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3],
];
const _M64 = 0xffffffffffffffffn;
const _rotr64 = (x, n) => ((x >> n) | (x << (64n - n))) & _M64;

function blake2b(input, outLen = 24) {
  const h = _B2B_IV.slice();
  h[0] ^= 0x01010000n ^ BigInt(outLen);
  const blockLen = 128;
  const totalBlocks = Math.max(1, Math.ceil(input.length / blockLen));
  const v = new Array(16);
  const m = new Array(16);
  const compress = (blk, t, last) => {
    for (let i = 0; i < 8; i++) { v[i] = h[i]; v[i + 8] = _B2B_IV[i]; }
    v[12] ^= BigInt(t) & _M64;
    if (last) v[14] ^= _M64;
    for (let i = 0; i < 16; i++) {
      let w = 0n;
      for (let j = 7; j >= 0; j--) w = (w << 8n) | BigInt(blk[i * 8 + j] || 0);
      m[i] = w;
    }
    const g = (a, b, c, d, x, y) => {
      v[a] = (v[a] + v[b] + x) & _M64; v[d] = _rotr64(v[d] ^ v[a], 32n);
      v[c] = (v[c] + v[d]) & _M64;     v[b] = _rotr64(v[b] ^ v[c], 24n);
      v[a] = (v[a] + v[b] + y) & _M64; v[d] = _rotr64(v[d] ^ v[a], 16n);
      v[c] = (v[c] + v[d]) & _M64;     v[b] = _rotr64(v[b] ^ v[c], 63n);
    };
    for (let r = 0; r < 12; r++) {
      const s = _B2B_SIGMA[r];
      g(0,4,8,12,m[s[0]],m[s[1]]);  g(1,5,9,13,m[s[2]],m[s[3]]);
      g(2,6,10,14,m[s[4]],m[s[5]]); g(3,7,11,15,m[s[6]],m[s[7]]);
      g(0,5,10,15,m[s[8]],m[s[9]]); g(1,6,11,12,m[s[10]],m[s[11]]);
      g(2,7,8,13,m[s[12]],m[s[13]]); g(3,4,9,14,m[s[14]],m[s[15]]);
    }
    for (let i = 0; i < 8; i++) h[i] ^= v[i] ^ v[i + 8];
  };
  for (let b = 0; b < totalBlocks; b++) {
    const start = b * blockLen;
    const end = Math.min(input.length, start + blockLen);
    const blk = new Uint8Array(blockLen);
    if (end > start) blk.set(input.subarray(start, end));
    compress(blk, end, b === totalBlocks - 1);
  }
  const out = new Uint8Array(outLen);
  for (let i = 0; i < outLen; i++) {
    out[i] = Number((h[Math.floor(i / 8)] >> BigInt((i % 8) * 8)) & 0xffn);
  }
  return out;
}

function sealBox(msgBytes, pubBytes) {
  if (!window.nacl) {
    throw new Error('Encryption library failed to load — refresh page.');
  }
  const eph = window.nacl.box.keyPair();
  const nonceInput = new Uint8Array(eph.publicKey.length + pubBytes.length);
  nonceInput.set(eph.publicKey, 0);
  nonceInput.set(pubBytes, eph.publicKey.length);
  const nonce = blake2b(nonceInput, 24);
  const cipher = window.nacl.box(msgBytes, nonce, pubBytes, eph.secretKey);
  const sealed = new Uint8Array(eph.publicKey.length + cipher.length);
  sealed.set(eph.publicKey, 0);
  sealed.set(cipher, eph.publicKey.length);
  return sealed;
}

async function setSecret(name, value) {
  if (!value || !value.trim()) return false;
  const pk = await ghFetch('/actions/secrets/public-key');
  const sealed = sealBox(new TextEncoder().encode(value.trim()), b64ToBytes(pk.key));
  await ghFetch(`/actions/secrets/${encodeURIComponent(name)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ encrypted_value: bytesToB64(sealed), key_id: pk.key_id }),
  });
  return true;
}

let currentStudio = null;
let studioSha = null;

async function loadStudio() {
  const data = await ghFetch('/contents/config/studio.json');
  studioSha = data.sha;
  currentStudio = JSON.parse(atob(data.content.replace(/\n/g, '')));
  $('cfgFreshImgs').value = String(currentStudio.assets?.generate_new_images ?? true);
  $('cfgFreeFallback').value = String(currentStudio.assets?.free_image_fallback ?? true);
  $('cfgBgVideo').value = currentStudio.assets?.background_video || '';
  $('cfgGreenScreen').value = currentStudio.assets?.green_screen_overlay || '';
}

async function saveStudio() {
  if (!currentStudio) await loadStudio();
  currentStudio.assets.generate_new_images = $('cfgFreshImgs').value === 'true';
  currentStudio.assets.free_image_fallback = $('cfgFreeFallback').value === 'true';
  currentStudio.assets.background_video = $('cfgBgVideo').value.trim();
  currentStudio.assets.green_screen_overlay = $('cfgGreenScreen').value.trim();
  const content = btoa(unescape(encodeURIComponent(JSON.stringify(currentStudio, null, 2))));
  const res = await ghFetch('/contents/config/studio.json', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: 'chore: update studio.json via Control Center', content, sha: studioSha }),
  });
  studioSha = res.content.sha;
  log('Saved config/studio.json!');
}

async function loadHealth() {
  const data = await ghFetch('/contents/state/model_health.json');
  const h = JSON.parse(atob(data.content.replace(/\n/g, '')));
  const lines = [
    `Last checked: ${h.last_checked || 'never'}`,
    `Gemini keys: ${h.gemini_keys_count || 0}`,
    `Healthy TEXT models: ${(h.healthy_text_models || []).join(', ') || 'none probed yet'}`,
    `Healthy IMAGE models: ${(h.healthy_image_models || []).join(', ') || 'none probed yet'}`,
  ];
  if (Array.isArray(h.model_details) && h.model_details.length) {
    lines.push('---');
    h.model_details.forEach((m) => {
      lines.push(`[${m.kind}] ${m.model}: ${m.ok ? 'OK' : 'SKIP (' + (m.error || 'err') + ')'}${m.ms ? ' ' + m.ms + 'ms' : ''}`);
    });
  }
  $('healthBox').textContent = lines.join('\n');
}

let liveTimer = null;
let autoRefresh = true;
const EXPECTED_SECRETS = ['GEMINI_KEYS', 'GEMINI_IMG_KEYS', 'GROQ_KEYS', 'OPENROUTER_KEYS', 'GDRIVE_TOKEN_JSON', 'DRIVE_FOLDER_ID'];

function escHtml(s) {
  return String(s || '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function decodeGhContent(b64) {
  const bin = atob((b64 || '').replace(/\n/g, ''));
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

function fmtAgo(iso) {
  if (!iso) return '';
  const sec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (sec < 60) return `${sec}s ago`;
  if (sec < 3600) return `${Math.floor(sec / 60)}m ago`;
  if (sec < 86400) return `${Math.floor(sec / 3600)}h ago`;
  return `${Math.floor(sec / 86400)}d ago`;
}

async function refreshSecretsBadges() {
  try {
    const res = await ghFetch('/actions/secrets');
    const names = new Set((res.secrets || []).map((s) => s.name));
    $('secretPills').innerHTML = EXPECTED_SECRETS.map((k) => {
      const ok = names.has(k);
      return `<span class="badge ${ok ? 'ok' : ''}">${ok ? '✓' : '○'} ${k}</span>`;
    }).join('');
  } catch (_) {}
}

async function loadGallery() {
  const grid = $('galleryGrid');
  const count = $('galleryCount');
  if (!grid) return;
  try {
    const files = [
      'state/history_custom_longs.json',
      'state/history_custom_shorts.json',
      'state/history_longs_v2.json',
      'state/history_shorts_v2.json',
      'state/history_longs.json',
      'state/history_shorts50.json',
      'state/history.json',
    ];
    let all = [];
    for (const fp of files) {
      try {
        const data = await ghFetch(`/contents/${fp}`);
        const hist = JSON.parse(decodeGhContent(data.content));
        if (Array.isArray(hist.outputs)) all = all.concat(hist.outputs);
      } catch (_) {}
    }
    const outs = all.sort((a, b) => String(b.timestamp || '').localeCompare(String(a.timestamp || '')));
    const savedN = outs.filter((v) => v.drive_saved).length;
    const longsN = outs.filter((v) => v.mode === 'long_4min_2k' && v.drive_saved).length;
    const shortsN = outs.filter((v) => v.mode !== 'long_4min_2k' && v.drive_saved).length;
    if ($('statShorts')) $('statShorts').textContent = String(shortsN);
    if ($('statLongs')) $('statLongs').textContent = String(longsN);
    if (count) count.textContent = `${outs.length} videos · ${savedN} in Drive · ${longsN} 2K longs`;
    if (!outs.length) {
      grid.innerHTML = '<div class="log-box">No generated videos yet. Click ▶ 30s Short → Drive, ▶ 60s Short → Drive, or ▶ 4-Min 2K Long → Drive above!</div>';
      return;
    }
    grid.innerHTML = outs.map((v) => {
      const saved = Boolean(v.drive_saved);
      const driveBtn = v.drive_link
        ? `<a class="btn accent" href="${escHtml(v.drive_link)}" target="_blank" rel="noreferrer">Open Video in Drive ↗</a>`
        : '';
      const folderBtn = v.drive_folder_link
        ? `<a class="btn ghost" href="${escHtml(v.drive_folder_link)}" target="_blank" rel="noreferrer">Drive Folder ↗</a>`
        : '';
      const metaBtn = v.meta_link
        ? `<a class="btn ghost" href="${escHtml(v.meta_link)}" target="_blank" rel="noreferrer">Meta JSON ↗</a>`
        : '';
      const sizeTxt = v.size_mb ? ` · ${v.size_mb} MB` : '';
      return `<div class="vid-card ${saved ? 'saved' : ''}">
        <div class="live-head">
          <span class="badge ${saved ? 'ok' : 'fail'}">${saved ? '✓ SAVED TO DRIVE' : '○ NOT SAVED TO DRIVE'}</span>
          <span class="badge">${escHtml(v.mode || 'video')}</span>
        </div>
        <div class="vid-title">${escHtml(v.title || v.id || 'Untitled')}</div>
        <div class="vid-meta">${escHtml(v.resolution || '—')} · ${escHtml(v.duration_s || '?')}s${sizeTxt} · ${escHtml(v.timestamp || '')}</div>
        ${v.drive_folder ? `<div class="vid-meta">Folder: ${escHtml(v.drive_folder)}</div>` : ''}
        <div class="vid-links">${driveBtn}${folderBtn}${metaBtn}</div>
      </div>`;
    }).join('');
  } catch (e) {
    grid.innerHTML = `<div class="log-box">No history loaded yet (${escHtml(e.message)}).</div>`;
  }
}

async function loadConsoleLog() {
  const box = $('consoleLogBox');
  if (!box) return;
  const sel = $('logSource') ? $('logSource').value : 'logs/latest_run.log';
  try {
    const data = await ghFetch(`/contents/${sel}`);
    const text = decodeGhContent(data.content).trim();
    box.textContent = text || `${sel} is empty.`;
    box.scrollTop = box.scrollHeight;
  } catch (_) {
    box.textContent = `No ${sel} yet — launch a batch above or switch Log Source to see finished runs!`;
  }
}

async function dispatchCustomBatch(testMode = false) {
  const shorts = Math.max(0, Math.min(100, parseInt($('batchShorts').value || '0', 10) || 0));
  const longs = Math.max(0, Math.min(30, parseInt($('batchLongs').value || '0', 10) || 0));
  if (shorts <= 0 && longs <= 0) throw new Error('Set Shorts or Longs to at least 1!');
  const inputs = {
    shorts: String(shorts),
    longs: String(longs),
    short_mode: $('batchShortMode').value || 'short_30s',
    test_mode: testMode ? 'true' : 'false',
  };
  const topic = $('customTopic').value.trim();
  if (topic) inputs.topic = topic;
  await ghFetch('/actions/workflows/custom-cloud-batch.yml/dispatches', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs }),
  });
  if ($('logSource')) $('logSource').value = shorts > 0 ? 'logs/batch_custom_shorts.md' : 'logs/batch_custom_longs.md';
  log(`Launched cloud batch: ${shorts} Shorts + ${longs} 2K Longs${testMode ? ' (dry-run)' : ''}! Safe to close phone.`);
  setTimeout(refreshLive, 2500);
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const res = String(reader.result || '');
      resolve(res.includes(',') ? res.split(',')[1] : res);
    };
    reader.onerror = () => reject(new Error(`Failed reading ${file.name}`));
    reader.readAsDataURL(file);
  });
}

async function uploadAssetsToRepoAndDrive() {
  const box = $('assetLogBox');
  const input = $('assetFiles');
  const folder = $('assetFolder').value;
  const files = Array.from(input.files || []);
  if (!files.length) throw new Error('Choose at least one photo, PNG, or MP4 first.');
  box.textContent = `Uploading ${files.length} file(s) to ${folder}...`;
  let okCount = 0;
  for (const file of files) {
    if (file.size > 20 * 1024 * 1024) {
      box.textContent += `\nSkipped ${file.name} (>20 MB GitHub API limit — upload directly via Drive button).`;
      continue;
    }
    const safeName = file.name.replace(/[^A-Za-z0-9._-]/g, '_');
    const path = `${folder}/${safeName}`;
    let sha;
    try {
      const existing = await ghFetch(`/contents/${path}`);
      sha = existing.sha;
    } catch (_) {}
    const content = await fileToBase64(file);
    await ghFetch(`/contents/${path}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: `feat: upload ${safeName} via mobile Control Center`,
        content,
        ...(sha ? { sha } : {}),
      }),
    });
    // Trigger targeted single-file Google Drive mirror
    await ghFetch('/actions/workflows/sync-assets-to-drive.yml/dispatches', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ref: 'main', inputs: { target_path: path } }),
    }).catch(() => {});
    okCount++;
    box.textContent += `\n✓ Uploaded ${safeName} → ${path} (+ syncing to Drive!)`;
  }
  input.value = '';
  log(`Uploaded ${okCount}/${files.length} asset(s) & queued Google Drive sync!`);
  setTimeout(refreshLive, 2500);
}

async function refreshLive() {
  const pulse = $('livePulse');
  if (!pulse) return;
  try {
    const data = await ghFetch('/actions/runs?per_page=8');
    const runs = (data.workflow_runs || []).slice(0, 6);
    const activeCount = (data.workflow_runs || []).filter((r) => r.status === 'in_progress' || r.status === 'queued').length;
    const active = activeCount > 0;
    if ($('statActive')) $('statActive').textContent = String(activeCount);
    pulse.textContent = active ? `● ${activeCount} LIVE RUNNING` : `Updated ${new Date().toLocaleTimeString()}`;
    pulse.className = `badge ${active ? 'run' : 'ok'}`;

    if (!runs.length) {
      $('liveList').innerHTML = '<div class="log-box">No workflow runs yet. Click a Generate button above to start!</div>';
      return;
    }

    const cards = await Promise.all(runs.map(async (r) => {
      const isActive = r.status === 'in_progress' || r.status === 'queued';
      const cls = isActive ? 'running' : r.conclusion === 'failure' ? 'failed' : '';
      const badgeCls = isActive ? 'run' : r.conclusion === 'success' ? 'ok' : r.conclusion === 'failure' ? 'fail' : '';
      const badgeTxt = isActive ? r.status.replace('_', ' ') : (r.conclusion || r.status);
      let stepsHtml = '';
      if (isActive || r === runs[0]) {
        try {
          const jobs = await ghFetch(`/actions/runs/${r.id}/jobs`);
          const steps = ((jobs.jobs || [])[0] || {}).steps || [];
          if (steps.length) {
            stepsHtml = `<div class="steps">${steps.map((st) => {
              const sCls = st.status === 'in_progress' ? 'step-active' : st.conclusion === 'success' ? 'step-ok' : st.conclusion === 'failure' ? 'step-fail' : '';
              const icon = st.status === 'in_progress' ? '●' : st.conclusion === 'success' ? '✓' : st.conclusion === 'failure' ? '✕' : '·';
              return `<div class="${sCls}">${icon} ${escHtml(st.name)}</div>`;
            }).join('')}</div>`;
          }
        } catch (_) {}
      }
      let artifactsHtml = '';
      if (!isActive && r === runs[0]) {
        try {
          const arts = await ghFetch(`/actions/runs/${r.id}/artifacts`);
          const list = arts.artifacts || [];
          if (list.length) {
            artifactsHtml = `<div class="vid-links" style="margin-top:8px;">${list.map((a) =>
              `<a class="btn ghost" href="${escHtml(r.html_url)}#artifacts" target="_blank" rel="noreferrer">⬇ Artifact: ${escHtml(a.name)} (${Math.max(0.1, (a.size_in_bytes || 0) / 1048576).toFixed(1)} MB)</a>`
            ).join('')}</div>`;
          }
        } catch (_) {}
      }
      return `<div class="live-run ${cls}">
        <div class="live-head">
          <div>
            <span class="badge ${badgeCls}">${escHtml(badgeTxt)}</span>
            <span class="live-name" style="margin-left:8px;">${escHtml(r.name)} #${r.run_number}</span>
          </div>
          <div class="live-meta">${fmtAgo(r.updated_at || r.created_at)} · <a href="${escHtml(r.html_url)}" target="_blank" rel="noreferrer" style="color:var(--accent);">Raw Logs ↗</a></div>
        </div>
        ${stepsHtml}
        ${artifactsHtml}
      </div>`;
    }));
    $('liveList').innerHTML = cards.join('');
    loadConsoleLog().catch(() => {});
    loadGallery().catch(() => {});
    if (runs[0]?.conclusion === 'success') loadHealth().catch(() => {});
  } catch (e) {
    pulse.textContent = 'Offline / Error';
    pulse.className = 'badge fail';
  }
}

function startLivePolling() {
  if (liveTimer) clearInterval(liveTimer);
  refreshSecretsBadges();
  refreshLive();
  liveTimer = setInterval(() => {
    if (autoRefresh && hasSavedAuth()) refreshLive();
  }, 6000);
}

async function dispatchVideo(mode, testMode = false) {
  const inputs = { mode, test_mode: testMode ? 'true' : 'false' };
  const topic = $('customTopic').value.trim();
  if (topic) inputs.topic = topic;
  await ghFetch('/actions/workflows/generate-video.yml/dispatches', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs }),
  });
  log(`Launched ${mode}${testMode ? ' (dry-run)' : ''} → Drive! Watching live below...`);
  setTimeout(refreshLive, 2500);
}

async function bind(id, fn) {
  $(id).addEventListener('click', async () => {
    try { await fn(); } catch (e) { log(`Error: ${e.message}`); }
  });
}

function updateSavedBadge() {
  const b = $('savedBadge');
  if (!b) return;
  const has = hasSavedAuth();
  const api = getWorkerApi();
  b.textContent = has ? (api && localStorage.getItem('ytms_pass') ? '✓ Passcode linked' : '✓ Saved on this device') : 'Not saved';
  b.className = `badge ${has ? 'ok' : ''}`;
}

async function connectRepo(quiet = false) {
  const info = await ghFetch('');
  $('connPill').textContent = info.full_name;
  $('connPill').classList.add('ok');
  updateSavedBadge();
  await loadStudio();
  await loadHealth().catch(() => {});
  startLivePolling();
  if (!quiet) log(`Connected to ${info.full_name} (saved permanently in this browser).`);
  else log(`Auto-connected to ${info.full_name}. Ready.`);
}

window.addEventListener('DOMContentLoaded', () => {
  const repo = detectRepo();
  const workerApi = getWorkerApi();
  $('repoInput').value = repo;
  $('ghToken').value = localStorage.getItem('ytms_token') || '';
  updateLinks(repo);
  updateSavedBadge();

  const hashMatch = window.location.hash.match(/vault=([A-Za-z0-9_-]+)/);
  const doUnlock = async () => {
    const uLog = $('unlockLog');
    try {
      const pass = $('unlockPass').value;
      if (!pass) throw new Error('Enter your passcode first');
      if (uLog) { uLog.style.display = 'block'; uLog.textContent = 'Unlocking & auto-syncing...'; }
      if (hashMatch) {
        const data = await decryptMagicVault(hashMatch[1], pass);
        $('repoInput').value = data.repo || repo;
        $('ghToken').value = data.token || '';
        localStorage.setItem('ytms_repo', $('repoInput').value.trim());
        localStorage.setItem('ytms_token', $('ghToken').value.trim());
        updateLinks($('repoInput').value.trim());
        history.replaceState(null, '', window.location.pathname + window.location.search);
      } else if (workerApi) {
        localStorage.setItem('ytms_pass', pass);
      }
      await connectRepo(false);
      $('unlockBanner').style.display = 'none';
      if (uLog) uLog.style.display = 'none';
    } catch (e) {
      if (workerApi) localStorage.removeItem('ytms_pass');
      if (uLog) { uLog.style.display = 'block'; uLog.textContent = 'Wrong passcode or connection error — try again.'; }
      log(`Unlock error: ${e.message}`);
    }
  };

  if (hashMatch) {
    $('unlockBanner').style.display = 'block';
    $('unlockPass').focus();
    $('btnUnlockVault').addEventListener('click', doUnlock);
    $('unlockPass').addEventListener('keydown', (e) => { if (e.key === 'Enter') doUnlock(); });
  } else if (workerApi) {
    if (localStorage.getItem('ytms_pass')) {
      connectRepo(true).catch(() => {
        localStorage.removeItem('ytms_pass');
        updateSavedBadge();
        $('unlockBanner').style.display = 'block';
      });
    } else {
      $('unlockBanner').style.display = 'block';
      $('unlockPass').focus();
    }
    $('btnUnlockVault').addEventListener('click', doUnlock);
    $('unlockPass').addEventListener('keydown', (e) => { if (e.key === 'Enter') doUnlock(); });
  } else if ($('ghToken').value.trim() && $('repoInput').value.trim().includes('/')) {
    connectRepo(true).catch((e) => log(`Saved token auto-connect failed: ${e.message}`));
  }

  $('ghToken').addEventListener('keydown', (e) => { if (e.key === 'Enter') connectRepo(false).catch((err) => log(`Error: ${err.message}`)); });

  bind('btnConnect', () => connectRepo(false));
  bind('btnForget', () => {
    localStorage.removeItem('ytms_token');
    localStorage.removeItem('ytms_pass');
    localStorage.removeItem('ytms_api');
    $('ghToken').value = '';
    $('connPill').textContent = 'Not Connected';
    $('connPill').classList.remove('ok');
    updateSavedBadge();
    if (liveTimer) clearInterval(liveTimer);
    log('Forgot saved credentials on this device. Your GitHub Secrets remain safely stored in the cloud.');
  });

  const makeMagic = async () => {
    const auth = getAuth();
    if (!auth.token) throw new Error('Already using a passcode-only link — no Magic Link needed!');
    const { repo: r, token: t } = auth;
    const pass = $('magicPass').value;
    if (!pass || pass.length < 4) throw new Error('Enter a passcode (4+ chars; 8+ recommended) in the Magic Link box first.');
    const blob = await encryptMagicVault({ repo: r, token: t }, pass);
    const url = `${window.location.origin}${window.location.pathname}#vault=${blob}`;
    const out = $('magicLinkOut');
    if (out) {
      out.style.display = 'block';
      out.value = url;
      out.select();
    }
    let copied = false;
    try { await navigator.clipboard.writeText(url); copied = true; } catch (_) {}
    log(copied
      ? 'Magic Link copied! Bookmark or send it to your phone — enter your passcode ONCE per device.'
      : 'Magic Link ready below! Tap & copy the box, then bookmark it on your phone.');
  };
  bind('btnMagicLink', makeMagic);
  $('magicPass').addEventListener('keydown', (e) => { if (e.key === 'Enter') makeMagic().catch((err) => log(`Error: ${err.message}`)); });
  bind('btnSaveKeys', async () => {
    const saved = [];
    if (await setSecret('GEMINI_KEYS', $('geminiKeys').value)) saved.push('GEMINI_KEYS');
    if (await setSecret('GROQ_KEYS', $('groqKeys').value)) saved.push('GROQ_KEYS');
    if (await setSecret('OPENROUTER_KEYS', $('openrouterKeys').value)) saved.push('OPENROUTER_KEYS');
    if (!saved.length) throw new Error('Paste at least one API key first');
    log(`Encrypted & saved: ${saved.join(', ')}`);
    refreshSecretsBadges();
  });
  bind('btnProbeModels', async () => {
    await ghFetch('/actions/workflows/test-models.yml/dispatches', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ref: 'main' }),
    });
    log('Started live key & model health probe! Watching live below...');
    setTimeout(refreshLive, 2500);
  });
  bind('btnSaveDrive', async () => {
    const saved = [];
    if (await setSecret('GDRIVE_TOKEN_JSON', $('gdriveToken').value)) saved.push('GDRIVE_TOKEN_JSON');
    if (await setSecret('DRIVE_FOLDER_ID', $('driveFolderId').value)) saved.push('DRIVE_FOLDER_ID');
    if (!saved.length) throw new Error('Enter GDRIVE_TOKEN_JSON or DRIVE_FOLDER_ID');
    log(`Saved Google Drive secret(s): ${saved.join(', ')}`);
    refreshSecretsBadges();
  });
  bind('btnRefreshLive', async () => { await refreshSecretsBadges(); await refreshLive(); });
  bind('btnToggleAuto', () => {
    autoRefresh = !autoRefresh;
    $('btnToggleAuto').textContent = `Auto-Sync: ${autoRefresh ? 'ON (6s)' : 'PAUSED'}`;
    if (autoRefresh) refreshLive();
  });
  bind('btnSaveStudio', saveStudio);
  bind('btnLoadHealth', loadHealth);
  bind('btnStartBatch', () => dispatchCustomBatch(false));
  bind('btnUploadAssets', uploadAssetsToRepoAndDrive);
  bind('btnSyncAllDrive', async () => {
    await ghFetch('/actions/workflows/sync-assets-to-drive.yml/dispatches', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ref: 'main' }),
    });
    $('assetLogBox').textContent = 'Queued full asset pack sync → Google Drive Generated_Images/!';
    setTimeout(refreshLive, 2500);
  });
  if ($('logSource')) $('logSource').addEventListener('change', () => loadConsoleLog().catch(() => {}));
  document.querySelectorAll('[data-set-shorts]').forEach((btn) => {
    btn.addEventListener('click', () => { $('batchShorts').value = btn.getAttribute('data-set-shorts'); });
  });
  document.querySelectorAll('[data-set-longs]').forEach((btn) => {
    btn.addEventListener('click', () => { $('batchLongs').value = btn.getAttribute('data-set-longs'); });
  });
  bind('btnRun30', () => dispatchVideo('short_30s', false));
  bind('btnRunLong', () => dispatchVideo('long_4min_2k', false));
  bind('btnDryRun', () => dispatchCustomBatch(true));
});
