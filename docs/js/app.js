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
  $('btnColab').href = `https://colab.research.google.com/github/${repo}/blob/main/colab/Manga_Studio_Colab.ipynb`;
}

function getAuth() {
  const repo = $('repoInput').value.trim();
  const token = $('ghToken').value.trim();
  if (!repo || !repo.includes('/')) throw new Error('Enter repo as username/repo');
  if (!token) throw new Error('Paste your GitHub PAT first');
  localStorage.setItem('ytms_repo', repo);
  localStorage.setItem('ytms_token', token);
  updateLinks(repo);
  return { repo, token };
}

async function ghFetch(path, opts = {}) {
  const { repo, token } = getAuth();
  const res = await fetch(`https://api.github.com/repos/${repo}${path}`, {
    ...opts,
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      ...(opts.headers || {}),
    },
  });
  if (!res.ok) {
    const t = await res.text();
    throw new Error(`GitHub ${res.status}: ${t.slice(0, 140)}`);
  }
  return res.status === 204 ? null : res.json();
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

function sealBox(msgBytes, pubBytes) {
  if (!window.nacl || typeof window.blake2b !== 'function') {
    throw new Error('Encryption library failed to load — refresh page.');
  }
  const eph = window.nacl.box.keyPair();
  const nonceInput = new Uint8Array(eph.publicKey.length + pubBytes.length);
  nonceInput.set(eph.publicKey, 0);
  nonceInput.set(pubBytes, eph.publicKey.length);
  const nonce = window.blake2b(nonceInput, null, 24);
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

async function dispatchVideo(mode, testMode = false) {
  const inputs = { mode, test_mode: testMode ? 'true' : 'false' };
  const topic = $('customTopic').value.trim();
  if (topic) inputs.topic = topic;
  await ghFetch('/actions/workflows/generate-video.yml/dispatches', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs }),
  });
  log(`Launched ${mode}${testMode ? ' (dry-run)' : ''} → Drive! Check Actions tab.`);
}

async function bind(id, fn) {
  $(id).addEventListener('click', async () => {
    try { await fn(); } catch (e) { log(`Error: ${e.message}`); }
  });
}

window.addEventListener('DOMContentLoaded', () => {
  const repo = detectRepo();
  $('repoInput').value = repo;
  $('ghToken').value = localStorage.getItem('ytms_token') || '';
  updateLinks(repo);

  bind('btnConnect', async () => {
    const info = await ghFetch('');
    $('connPill').textContent = info.full_name;
    $('connPill').classList.add('ok');
    await loadStudio();
    await loadHealth().catch(() => {});
    log(`Connected to ${info.full_name}`);
  });
  bind('btnSaveKeys', async () => {
    const saved = [];
    if (await setSecret('GEMINI_KEYS', $('geminiKeys').value)) saved.push('GEMINI_KEYS');
    if (await setSecret('GROQ_KEYS', $('groqKeys').value)) saved.push('GROQ_KEYS');
    if (await setSecret('OPENROUTER_KEYS', $('openrouterKeys').value)) saved.push('OPENROUTER_KEYS');
    if (!saved.length) throw new Error('Paste at least one API key first');
    log(`Encrypted & saved: ${saved.join(', ')}`);
  });
  bind('btnProbeModels', async () => {
    await ghFetch('/actions/workflows/test-models.yml/dispatches', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ref: 'main' }),
    });
    log('Started live key & model health probe! Refresh Model Health in ~30s.');
  });
  bind('btnSaveDrive', async () => {
    const saved = [];
    if (await setSecret('GDRIVE_TOKEN_JSON', $('gdriveToken').value)) saved.push('GDRIVE_TOKEN_JSON');
    if (await setSecret('DRIVE_FOLDER_ID', $('driveFolderId').value)) saved.push('DRIVE_FOLDER_ID');
    if (!saved.length) throw new Error('Enter GDRIVE_TOKEN_JSON or DRIVE_FOLDER_ID');
    log(`Saved Google Drive secret(s): ${saved.join(', ')}`);
  });
  bind('btnSaveStudio', saveStudio);
  bind('btnLoadHealth', loadHealth);
  bind('btnRun30', () => dispatchVideo('short_30s', false));
  bind('btnRun60', () => dispatchVideo('short_60s', false));
  bind('btnRunLong', () => dispatchVideo('long_4min_2k', false));
  bind('btnDryRun', () => dispatchVideo('short_30s', true));
});
