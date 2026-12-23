/**
 * Secure Passcode-Only Proxy for YT Manga Studio Control Center (Cloudflare Workers Free Tier)
 *
 * Keeps your GITHUB_PAT and APP_PASS strictly in Cloudflare encrypted Secrets:
 *   - NEVER commit your PAT or passcode to GitHub!
 *   - Browser sends ONLY the passcode header `X-Studio-Pass` (saved locally after 1st unlock).
 *   - Strictly scoped to ONLY one repository (ALLOWED_REPO).
 *
 * Required Cloudflare Worker Secrets (Dashboard -> Settings -> Variables and Secrets):
 *   - GITHUB_PAT   : your GitHub Personal Access Token (repo + workflow)
 *   - APP_PASS     : your chosen unlock passcode (use a strong 8+ char passcode!)
 *   - ALLOWED_REPO : "forpc1428-eng/yt-manga-studio"
 *   - ALLOWED_ORIGIN (optional): "https://forpc1428-eng.github.io"
 */

async function sha256(str) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(str || ""));
  return new Uint8Array(buf);
}

async function safeEqual(a, b) {
  const ha = await sha256(a);
  const hb = await sha256(b);
  if (ha.length !== hb.length) return false;
  let diff = 0;
  for (let i = 0; i < ha.length; i++) diff |= ha[i] ^ hb[i];
  return diff === 0;
}

export default {
  async fetch(request, env) {
    const allowedOrigin = (env.ALLOWED_ORIGIN || "https://forpc1428-eng.github.io").replace(/\/+$/, "");
    const reqOrigin = (request.headers.get("Origin") || "").replace(/\/+$/, "");
    const corsOrigin = reqOrigin === allowedOrigin ? allowedOrigin : allowedOrigin;

    const corsHeaders = {
      "Access-Control-Allow-Origin": corsOrigin,
      "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, X-Studio-Pass",
      "Access-Control-Max-Age": "86400",
      "Vary": "Origin",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    if (!env.GITHUB_PAT || !env.APP_PASS || !env.ALLOWED_REPO) {
      return new Response(JSON.stringify({ error: "Worker secrets missing (GITHUB_PAT, APP_PASS, ALLOWED_REPO)" }), {
        status: 500,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    const url = new URL(request.url);
    if (url.pathname === "/health") {
      return new Response(JSON.stringify({ ok: true, repo: env.ALLOWED_REPO }), {
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    // Constant-time passcode check
    const supplied = request.headers.get("X-Studio-Pass") || "";
    const ok = await safeEqual(supplied, env.APP_PASS);
    if (!ok) {
      return new Response(JSON.stringify({ error: "Invalid passcode" }), {
        status: 401,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    // Strictly allow ONLY requests inside /gh/repos/<ALLOWED_REPO>
    const prefix = "/gh";
    if (!url.pathname.startsWith(prefix)) {
      return new Response(JSON.stringify({ error: "Not found" }), {
        status: 404,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }
    const subPath = url.pathname.slice(prefix.length); // e.g. "" or "/actions/runs"
    const ghUrl = `https://api.github.com/repos/${env.ALLOWED_REPO}${subPath}${url.search}`;

    const fwdHeaders = {
      Authorization: `Bearer ${env.GITHUB_PAT}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "yt-manga-studio-worker/1.0",
    };
    const ct = request.headers.get("Content-Type");
    if (ct) fwdHeaders["Content-Type"] = ct;

    const ghResp = await fetch(ghUrl, {
      method: request.method,
      headers: fwdHeaders,
      body: request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer(),
    });

    const respHeaders = new Headers(corsHeaders);
    respHeaders.set("Content-Type", ghResp.headers.get("Content-Type") || "application/json");
    return new Response(ghResp.body, { status: ghResp.status, headers: respHeaders });
  },
};
