// Zero-laptop GitHub Control Center (auto-detects owner/repo from Pages URL, zero hardcoded identity)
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

function getAuth() {
  const repo = $('repoInput').value.trim();
  const token = $('ghToken').value.trim();
  if (!repo || !repo.includes('/')) throw new Error('Enter repo as username/repo');
  if (!token) throw new Error('Paste your GitHub token first');
  localStorage.setItem('ytms_repo', repo);
  localStorage.setItem('ytms_token', token);
  $('btnOpenActions').href = `https://github.com/${repo}/actions`;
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

async function setSecret(name, value) {
  if (!value.trim()) throw new Error(`${name} cannot be empty`);
  const pk = await ghFetch('/actions/secrets/public-key');
  const enc = new TextEncoder().encode(value.trim());
  const key = b64ToBytes(pk.key);
  const sealed = window.sealedbox ? window.sealedbox.seal(enc, key) : null;
  if (!sealed) throw new Error('Encryption library not loaded — reload page');
  await ghFetch(`/actions/secrets/${name}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ encrypted_value: bytesToB64(sealed), key_id: pk.key_id }),
  });
}

let currentStudio = null;
let studioSha = null;

async function loadStudio() {
  const data = await ghFetch('/contents/config/studio.json');
  studioSha = data.sha;
  currentStudio = JSON.parse(atob(data.content.replace(/\n/g, '')));
  $('cfgName').value = currentStudio.channel?.name || 'YOUR CHANNEL';
  $('cfgVoice').value = currentStudio.voice?.voice_name || 'en-US-AndrewNeural';
  $('cfgBgVideo').value = currentStudio.assets?.background_video || '';
  $('cfgGreenScreen').value = currentStudio.assets?.green_screen_overlay || '';
  $('cfgRed').value = currentStudio.style?.accent_target || '#E11D48';
  $('cfgGreen').value = currentStudio.style?.accent_cue || '#10B981';
  $('cfgPrivacy').value = currentStudio.channel?.privacy || 'private';
  if ($('cfgFreshImgs')) $('cfgFreshImgs').value = String(currentStudio.assets?.generate_new_images ?? true);
  if ($('cfgFreeFallback')) $('cfgFreeFallback').value = String(currentStudio.assets?.free_image_fallback ?? true);
  log('Loaded config/studio.json');
}

async function saveStudio() {
  if (!currentStudio) await loadStudio();
  currentStudio.channel.name = $('cfgName').value.trim() || 'YOUR CHANNEL';
  currentStudio.channel.privacy = $('cfgPrivacy').value;
  currentStudio.voice.voice_name = $('cfgVoice').value;
  currentStudio.assets.background_video = $('cfgBgVideo').value.trim();
  currentStudio.assets.green_screen_overlay = $('cfgGreenScreen').value.trim();
  currentStudio.style.accent_target = $('cfgRed').value;
  currentStudio.style.accent_cue = $('cfgGreen').value;
  if ($('cfgFreshImgs')) currentStudio.assets.generate_new_images = $('cfgFreshImgs').value === 'true';
  if ($('cfgFreeFallback')) currentStudio.assets.free_image_fallback = $('cfgFreeFallback').value === 'true';
  const content = btoa(unescape(encodeURIComponent(JSON.stringify(currentStudio, null, 2))));
  const res = await ghFetch('/contents/config/studio.json', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: 'chore: update studio.json via Control Center', content, sha: studioSha }),
  });
  studioSha = res.content.sha;
  log('Saved config/studio.json!');
}

async function dispatch(workflow, testMode = false) {
  const inputs = { privacy: $('cfgPrivacy').value, test_mode: testMode ? 'true' : 'false' };
  const topic = $('customTopic').value.trim();
  if (topic) inputs.topic = topic;
  await ghFetch(`/actions/workflows/${workflow}/dispatches`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs }),
  });
  log(`Launched ${workflow}${testMode ? ' (dry-run)' : ''}! Check Actions tab.`);
}

async function bind(id, fn) {
  $(id).addEventListener('click', async () => {
    try { await fn(); } catch (e) { log(`Error: ${e.message}`); }
  });
}

window.addEventListener('DOMContentLoaded', () => {
  $('repoInput').value = detectRepo();
  $('ghToken').value = localStorage.getItem('ytms_token') || '';
  if ($('repoInput').value) $('btnOpenActions').href = `https://github.com/${$('repoInput').value}/actions`;

  bind('btnConnect', async () => {
    const info = await ghFetch('');
    $('connPill').textContent = info.full_name;
    $('connPill').classList.add('ok');
    await loadStudio();
    log(`Connected to ${info.full_name}`);
  });
  bind('btnSaveGemini', async () => {
    await setSecret('GEMINI_KEYS', $('geminiKeys').value);
    log('Encrypted & saved GEMINI_KEYS secret!');
  });
  bind('btnSaveYT', async () => {
    await setSecret('YOUTUBE_TOKEN_JSON', $('ytToken').value);
    log('Connected YouTube! Saved YOUTUBE_TOKEN_JSON secret.');
  });
  bind('btnSaveDrive', async () => {
    await setSecret('GDRIVE_TOKEN_JSON', $('ytToken').value);
    log('Saved GDRIVE_TOKEN_JSON secret.');
  });
  bind('btnSaveStudio', saveStudio);
  bind('btnLoadStudio', loadStudio);
  bind('btnRunShort', () => dispatch('daily-shorts.yml', false));
  bind('btnRunLong', () => dispatch('bi-daily-long.yml', false));
  bind('btnDryRun', () => dispatch('daily-shorts.yml', true));
});
