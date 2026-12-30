// whipgg.com backend (Cloudflare Pages "advanced mode"): Google sign-in, access requests, admin approval,
// and the DNS step of Let's Encrypt for approved users. Everything else is the static site.
// Bindings: DB (D1). Variables: GOOGLE_CLIENT_ID, ADMIN_EMAIL, CF_ZONE_ID, BASE_DOMAIN. Secrets: CF_TOKEN, IP_SALT,
// DISCORD_WEBHOOK (optional).

const json = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...headers } });
const fail = (msg, status = 400) => json({ error: msg }, status);
const now = () => Math.floor(Date.now() / 1000);
const enc = new TextEncoder();

const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64u = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - s.length % 4) % 4)), c => c.charCodeAt(0));
const sha256hex = async s => [...new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(s)))].map(b => b.toString(16).padStart(2, "0")).join("");
const randomToken = (n = 32) => b64u(crypto.getRandomValues(new Uint8Array(n)));
function randomFrom(alphabet, n) {
  const bytes = crypto.getRandomValues(new Uint8Array(n));
  return [...bytes].map(b => alphabet[b % alphabet.length]).join("");
}

// ---------------------------------------------------------------- Google ID token
let jwksCache = { at: 0, keys: [] };
async function googleUser(credential, clientId) {
  const parts = String(credential || "").split(".");
  if (parts.length !== 3) return null;
  const dec = p => JSON.parse(new TextDecoder().decode(unb64u(p)));
  let head, body;
  try { head = dec(parts[0]); body = dec(parts[1]); } catch { return null; }
  if (head.alg !== "RS256") return null;
  if (now() - jwksCache.at > 3600 || !jwksCache.keys.some(k => k.kid === head.kid)) {
    const r = await fetch("https://www.googleapis.com/oauth2/v3/certs");
    jwksCache = { at: now(), keys: (await r.json()).keys || [] };
  }
  const jwk = jwksCache.keys.find(k => k.kid === head.kid);
  if (!jwk) return null;
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, unb64u(parts[2]), enc.encode(parts[0] + "." + parts[1]));
  if (!ok || body.aud !== clientId || !["accounts.google.com", "https://accounts.google.com"].includes(body.iss)) return null;
  if (body.exp < now() || body.email_verified !== true) return null;
  return { sub: body.sub, email: body.email, name: String(body.name || "").slice(0, 80) };
}

// ---------------------------------------------------------------- helpers
const one = (env, sql, ...args) => env.DB.prepare(sql).bind(...args).first();
const run = (env, sql, ...args) => env.DB.prepare(sql).bind(...args).run();
const many = async (env, sql, ...args) => (await env.DB.prepare(sql).bind(...args).all()).results;
const isAdmin = (env, u) => !!u && !!env.ADMIN_EMAIL && u.email.toLowerCase() === env.ADMIN_EMAIL.toLowerCase();
const cookieValue = req => (/(?:^|;\s*)whip=([A-Za-z0-9_-]+)/.exec(req.headers.get("cookie") || "") || [])[1];
const cookie = (value, maxAge) => `whip=${value}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`;

async function sessionUser(env, req) {
  const t = cookieValue(req);
  if (!t) return null;
  return one(env, "SELECT u.* FROM sessions s JOIN users u ON u.sub = s.sub WHERE s.token_hash = ? AND s.expires > ?", await sha256hex(t), now());
}

async function deviceUser(env, req) {
  const m = /^Bearer ([A-Za-z0-9_-]{30,80})$/.exec(req.headers.get("authorization") || "");
  if (!m) return null;
  return one(env, "SELECT u.* FROM devices d JOIN users u ON u.sub = d.sub WHERE d.key_hash = ?", await sha256hex(m[1]));
}

const publicUser = (env, u) => ({ email: u.email, name: u.name, status: u.status, admin: isAdmin(env, u) });

async function cloudflare(env, method, path, body) {
  const r = await fetch(`https://api.cloudflare.com/client/v4/zones/${env.CF_ZONE_ID}${path}`, {
    method, headers: { Authorization: "Bearer " + String(env.CF_TOKEN || "").trim(), "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const d = await r.json();
  if (!d.success) {
    // Cloudflare's own reason (no secrets in it), so a bad token or zone can be told apart
    const why = (d.errors || []).map(e => `${e.code} ${e.message}`).join(", ").slice(0, 200) || "unknown";
    throw Object.assign(new Error("Cloudflare " + r.status + ": " + why), { dns: true });
  }
  return d.result;
}

const acmeName = (env, u) => `_acme-challenge.${u.slug}.u.${env.BASE_DOMAIN}`;
async function clearTxt(env, u) {
  for (const rec of await cloudflare(env, "GET", `/dns_records?type=TXT&name=${acmeName(env, u)}`)) await cloudflare(env, "DELETE", "/dns_records/" + rec.id);
}

// ---------------------------------------------------------------- visitor addresses (only as salted hashes, kept a day)
// Without IP_SALT a random value is used, so the stored hashes still cannot be worked back to an address.
const fallbackSalt = () => (fallbackSalt.v ||= randomToken());
async function ipHash(env, req) {
  let ip = req.headers.get("cf-connecting-ip") || "?";
  if (ip.includes(":")) {                              // IPv6: one home or server gets a whole /64, count it as one
    const [head, tail = ""] = ip.split("::");
    const h = head ? head.split(":") : [], t = tail ? tail.split(":") : [];
    const all = ip.includes("::") ? [...h, ...Array(Math.max(0, 8 - h.length - t.length)).fill("0"), ...t] : h;
    ip = all.slice(0, 4).map(x => parseInt(x || "0", 16).toString(16)).join(":") + "::/64";
  }
  return sha256hex((env.IP_SALT || fallbackSalt()) + "|" + ip);
}
let rateReady = false, sweptAt = 0;
async function ensureRate(env) {
  if (rateReady) return;
  await run(env, "CREATE TABLE IF NOT EXISTS rate_log (ip_hash TEXT NOT NULL, at INTEGER NOT NULL)");
  rateReady = true;
}
// Delete address hashes older than a day (no cron on Pages: done on API traffic, at most once an hour).
async function sweep(env) {
  if (now() - sweptAt < 3600) return;
  sweptAt = now();
  for (const sql of ["UPDATE messages SET ip_hash = NULL WHERE ip_hash IS NOT NULL AND created < ?",
                     "DELETE FROM rate_log WHERE at < ?"]) {
    try { await run(env, sql, now() - 86400); } catch { /* the table does not exist yet */ }
  }
}

// ---------------------------------------------------------------- routes used by the Whip app (no cookies)
async function appRoutes(path, req, env, body) {
  if (path === "/api/app/link/start") {
    if (!/^[0-9a-f]{64}$/.test(body.secretHash || "")) return fail("bad request");
    await ensureRate(env);
    const ip = await ipHash(env, req);
    const tries = await one(env, "SELECT COUNT(*) AS n FROM rate_log WHERE ip_hash = ? AND at > ?", ip, now() - 600);
    if (tries.n >= 5) return fail("잠시 후 다시 시도해 주세요", 429);
    await run(env, "INSERT INTO rate_log (ip_hash, at) VALUES (?, ?)", ip, now());
    await run(env, "DELETE FROM links WHERE expires < ?", now());
    if ((await one(env, "SELECT COUNT(*) AS n FROM links")).n >= 300) return fail("잠시 후 다시 시도해 주세요", 429);
    const code = randomFrom("ABCDEFGHJKLMNPQRSTUVWXYZ23456789", 8);
    await run(env, "INSERT INTO links (code, secret_hash, sub, expires) VALUES (?, ?, NULL, ?)", code, body.secretHash, now() + 600);
    return json({ code });
  }
  if (path === "/api/app/link/poll") {
    const link = await one(env, "SELECT * FROM links WHERE code = ? AND expires > ?", String(body.code || ""), now());
    if (!link || link.secret_hash !== await sha256hex(String(body.secret || ""))) return fail("만료된 연결이에요", 404);
    if (!link.sub) return json({ waiting: true });
    const user = await one(env, "SELECT * FROM users WHERE sub = ?", link.sub);
    if (!user || user.status !== "approved") return fail("승인된 계정이 아니에요", 403);
    const key = randomToken();
    await run(env, "DELETE FROM links WHERE code = ?", link.code);
    await run(env, "DELETE FROM devices WHERE sub = ?", user.sub);          // one PC per account
    await run(env, "INSERT INTO devices (key_hash, sub, created) VALUES (?, ?, ?)", await sha256hex(key), user.sub, now());
    return json({ key, host: `${user.slug}.u.${env.BASE_DOMAIN}` });
  }
  const user = await deviceUser(env, req);
  if (!user) return fail("Whip 계정 연결이 만료됐어요. 다시 연결해 주세요", 401);
  if (user.status !== "approved") return fail("채팅 모션 사용 승인이 없어요", 403);
  if (path === "/api/app/dns") {
    if (!/^[A-Za-z0-9_-]{43}$/.test(body.value || "")) return fail("bad request");
    const used = await one(env, "SELECT COUNT(*) AS n FROM dns_log WHERE sub = ? AND at > ?", user.sub, now() - 86400);
    if (used.n >= 5) return fail("오늘은 더 발급할 수 없어요. 내일 다시 시도해 주세요", 429);
    await clearTxt(env, user);
    await cloudflare(env, "POST", "/dns_records", { type: "TXT", name: acmeName(env, user), content: body.value, ttl: 60 });
    await run(env, "INSERT INTO dns_log (sub, at) VALUES (?, ?)", user.sub, now());     // failed tries don't count
    return json({ ok: true });
  }
  if (path === "/api/app/dns/clear") { await clearTxt(env, user); return json({ ok: true }); }
  return fail("not found", 404);
}

// ---------------------------------------------------------------- contact messages (public form on the landing page)
let messagesReady = false;
async function ensureMessages(env) {
  if (messagesReady) return;
  await run(env, "CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT, contact TEXT, " +
    "message TEXT NOT NULL, created INTEGER NOT NULL, ip_hash TEXT, done INTEGER NOT NULL DEFAULT 0)");
  messagesReady = true;
}
async function contact(env, req, body, ctx) {
  if (body.website) return json({ ok: true });                       // honeypot field: bots fill it in
  const message = String(body.message || "").trim().slice(0, 1500);
  const name = String(body.name || "").trim().slice(0, 60);
  const email = String(body.email || "").trim().slice(0, 120);
  const how = String(body.contact || "").trim().slice(0, 120);
  if (message.length < 2) return fail("메시지를 적어 주세요");
  if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return fail("이메일 형식을 확인해 주세요");
  await ensureMessages(env);
  const ip = await ipHash(env, req);
  const recent = await one(env, "SELECT COUNT(*) AS n FROM messages WHERE ip_hash = ? AND created > ?", ip, now() - 3600);
  if (recent && recent.n >= 5) return fail("잠시 뒤에 다시 보내 주세요", 429);
  const total = await one(env, "SELECT COUNT(*) AS n FROM messages WHERE created > ?", now() - 86400);
  if (total && total.n >= 300) return fail("지금은 문의를 받을 수 없어요. 나중에 다시 시도해 주세요", 429);
  await run(env, "INSERT INTO messages (name, email, contact, message, created, ip_hash) VALUES (?, ?, ?, ?, ?, ?)", name, email, how, message, now(), ip);
  if (env.DISCORD_WEBHOOK && /^https:\/\/(discord|discordapp)\.com\/api\/webhooks\//.test(env.DISCORD_WEBHOOK)) {
    const clip = (v, n) => String(v || "-").replace(/@/g, "@\u200b").slice(0, n) || "-";
    const send = fetch(env.DISCORD_WEBHOOK, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "whipgg 문의", allowed_mentions: { parse: [] },
        embeds: [{ title: "새 문의", description: clip(message, 1800), color: 0xff4655,
          fields: [{ name: "이름", value: clip(name, 60), inline: true }, { name: "이메일", value: clip(email, 120), inline: true },
                   { name: "연락 방법", value: clip(how, 120), inline: true }] }] })
    }).catch(() => {});
    if (ctx && ctx.waitUntil) ctx.waitUntil(send); else await send;
  }
  return json({ ok: true });
}

// The body, read up to the limit: the Content-Length header alone can be missing or wrong. null = too big.
const BODY_MAX = 8000;
async function readBody(req) {
  if (+(req.headers.get("content-length") || 0) > BODY_MAX) return null;
  if (!req.body) return "";
  const reader = req.body.getReader(), parts = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > BODY_MAX) { await reader.cancel(); return null; }
    parts.push(value);
  }
  const all = new Uint8Array(size);
  let at = 0;
  for (const p of parts) { all.set(p, at); at += p.byteLength; }
  return new TextDecoder().decode(all);
}

// ---------------------------------------------------------------- routes used by the website (cookie)
async function webRoutes(path, req, env, body, url, ctx) {
  if (path === "/api/config") return json({ clientId: env.GOOGLE_CLIENT_ID || "" });
  if (req.method === "POST" && req.headers.get("origin") !== url.origin) return fail("bad origin", 403);
  if (path === "/api/contact" && req.method === "POST") return contact(env, req, body, ctx);

  if (path === "/api/login" && req.method === "POST") {
    const g = await googleUser(body.credential, env.GOOGLE_CLIENT_ID);
    if (!g) return fail("Google 로그인을 확인하지 못했어요", 401);
    await run(env, "INSERT INTO users (sub, email, name, status, slug, created) VALUES (?, ?, ?, 'none', ?, ?) " +
      "ON CONFLICT(sub) DO UPDATE SET email = excluded.email, name = excluded.name",
      g.sub, g.email, g.name, randomFrom("abcdefghijklmnopqrstuvwxyz0123456789", 10), now());
    const token = randomToken();
    await run(env, "DELETE FROM sessions WHERE expires < ?", now());
    await run(env, "INSERT INTO sessions (token_hash, sub, expires) VALUES (?, ?, ?)", await sha256hex(token), g.sub, now() + 30 * 86400);
    const u = await one(env, "SELECT * FROM users WHERE sub = ?", g.sub);
    return json(publicUser(env, u), 200, { "Set-Cookie": cookie(token, 30 * 86400) });
  }

  const me = await sessionUser(env, req);
  if (path === "/api/me") return json(me ? publicUser(env, me) : null);
  if (!me) return fail("로그인이 필요해요", 401);
  if (req.method !== "POST" && !path.startsWith("/api/admin/")) return fail("not found", 404);

  if (path === "/api/logout") {
    await run(env, "DELETE FROM sessions WHERE token_hash = ?", await sha256hex(cookieValue(req)));
    return json({ ok: true }, 200, { "Set-Cookie": cookie("", 0) });
  }
  if (path === "/api/request") {
    if (!["none", "rejected"].includes(me.status)) return fail("이미 신청했거나 처리된 계정이에요", 409);
    await run(env, "UPDATE users SET status = 'pending', note = ?, requested = ? WHERE sub = ?", String(body.note || "").slice(0, 300), now(), me.sub);
    return json({ ok: true });
  }
  if (path === "/api/delete") {
    await run(env, "DELETE FROM devices WHERE sub = ?", me.sub);
    await run(env, "DELETE FROM sessions WHERE sub = ?", me.sub);
    await run(env, "DELETE FROM dns_log WHERE sub = ?", me.sub);
    await run(env, "DELETE FROM users WHERE sub = ?", me.sub);
    return json({ ok: true }, 200, { "Set-Cookie": cookie("", 0) });
  }
  if (path === "/api/link/confirm") {
    if (me.status !== "approved") return fail("아직 승인되지 않았어요", 403);
    const link = await one(env, "SELECT * FROM links WHERE code = ? AND expires > ? AND sub IS NULL", String(body.code || ""), now());
    if (!link) return fail("만료됐거나 없는 연결 코드예요. Whip에서 다시 눌러 주세요", 404);
    await run(env, "UPDATE links SET sub = ? WHERE code = ?", me.sub, link.code);
    return json({ ok: true });
  }

  if (!isAdmin(env, me)) return fail("관리자만 볼 수 있어요", 403);
  if (path === "/api/admin/check") {
    const token = String(env.CF_TOKEN || "");
    const info = { tokenSet: !!token.trim(), tokenLength: token.trim().length, ok: false, error: "" };
    try { await cloudflare(env, "GET", "/dns_records?type=TXT&per_page=1"); info.ok = true; } catch (e) { info.error = e.message; }
    return json(info);
  }
  if (path === "/api/admin/users") {
    return json(await many(env, "SELECT sub, email, name, status, note, requested FROM users WHERE status != 'none' " +
      "ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END, requested DESC LIMIT 500"));
  }
  if (path === "/api/admin/messages") {
    await ensureMessages(env);
    return json(await many(env, "SELECT id, name, email, contact, message, created, done FROM messages ORDER BY done, id DESC LIMIT 200"));
  }
  if (path === "/api/admin/message" && req.method === "POST") {
    await ensureMessages(env);
    if (body.remove) await run(env, "DELETE FROM messages WHERE id = ?", +body.id || 0);
    else await run(env, "UPDATE messages SET done = ? WHERE id = ?", body.done ? 1 : 0, +body.id || 0);
    return json({ ok: true });
  }
  if (path === "/api/admin/decide" && req.method === "POST") {
    if (!["approved", "rejected"].includes(body.status)) return fail("bad request");
    await run(env, "UPDATE users SET status = ?, decided = ? WHERE sub = ?", body.status, now(), String(body.sub || ""));
    if (body.status !== "approved") await run(env, "DELETE FROM devices WHERE sub = ?", String(body.sub || ""));
    return json({ ok: true });
  }
  return fail("not found", 404);
}

const inner = {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.pathname === "/robots.txt")
      return new Response("User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /account.html\n\nSitemap: https://whipgg.com/sitemap.xml\n", { headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
    if (url.pathname === "/sitemap.xml")
      return new Response('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <url><loc>https://whipgg.com/</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>\n  <url><loc>https://whipgg.com/privacy.html</loc><changefreq>yearly</changefreq><priority>0.3</priority></url>\n</urlset>\n', { headers: { "Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
    if (!url.pathname.startsWith("/api/")) {
      const res = await env.ASSETS.fetch(req);
      const type = url.pathname.endsWith(".js") ? "text/javascript" : url.pathname.endsWith(".css") ? "text/css" : null;
      if (!type || !res.ok) return res;
      // dashboard uploads serve .js and .css as application/octet-stream, which browsers refuse to use with nosniff
      const typed = new Response(res.body, res);
      typed.headers.set("Content-Type", type + "; charset=utf-8");
      return typed;
    }
    // rate limiting rules apply to the domain only, so the open POST routes are not offered on *.pages.dev
    if (url.hostname.endsWith(".pages.dev") && ["/api/contact", "/api/app/link/start"].includes(url.pathname)) return fail("not found", 404);
    let body = {};
    if (req.method === "POST") {
      if (!(req.headers.get("content-type") || "").includes("application/json")) return fail("json only", 415);
      const text = await readBody(req);
      if (text === null) return fail("too large", 413);
      try { body = JSON.parse(text) || {}; } catch { return fail("bad json"); }
    }
    try {
      const swept = sweep(env);
      if (ctx && ctx.waitUntil) ctx.waitUntil(swept); else await swept;
      if (url.pathname.startsWith("/api/app/")) return req.method === "POST" ? await appRoutes(url.pathname, req, env, body) : fail("not found", 404);
      return await webRoutes(url.pathname, req, env, body, url, ctx);
    } catch (e) {
      console.log("error", url.pathname, e.message);
      if (e.dns) return fail("서버의 DNS 설정 오류예요. 개발자에게 알려 주세요 (" + e.message + ")", 424);
      return fail("서버 오류가 났어요. 잠시 후 다시 시도해 주세요", 500);
    }
  },
};

// Security headers on every response (static pages, API, robots/sitemap).
const CSP = [
  "default-src 'self'",
  "script-src 'self' https://accounts.google.com/gsi/client",
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net https://accounts.google.com/gsi/style",
  "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net data:",
  "img-src 'self' data: https:",
  "connect-src 'self' https://accounts.google.com/gsi/",
  "frame-src https://accounts.google.com/gsi/",
  "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'self'",
].join("; ");
// /demo runs the app's screen (with its inline handlers) on made-up data. It is sandboxed without allow-same-origin,
// so nothing on that page can reach this site's cookies, storage or API.
const DEMO_CSP = [
  "sandbox allow-scripts allow-modals allow-popups allow-popups-to-escape-sandbox allow-downloads allow-top-navigation-by-user-activation",
  "default-src 'none'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src https://fonts.gstatic.com",
  "img-src 'self' data: https:",
  "connect-src https://valorant-api.com https://ddragon.leagueoflegends.com https://raw.communitydragon.org",
  "base-uri 'none'", "form-action 'none'", "frame-ancestors 'self'",
].join("; ");
const SECURITY_TXT = "Contact: https://github.com/skullman-4/whip/issues\nContact: https://discord.gg/ez6W4GY7A5\nExpires: 2027-12-31T00:00:00.000Z\nPreferred-Languages: ko, en\nCanonical: https://whipgg.com/.well-known/security.txt\n";

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const res = url.pathname === "/.well-known/security.txt"
      ? new Response(SECURITY_TXT, { headers: { "Content-Type": "text/plain; charset=utf-8" } })
      : await inner.fetch(req, env, ctx);
    const out = new Response(res.body, res);
    out.headers.set("Content-Security-Policy", url.pathname === "/demo" || url.pathname === "/demo.html" ? DEMO_CSP : CSP);
    out.headers.set("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
    out.headers.set("X-Frame-Options", "SAMEORIGIN");
    out.headers.set("X-Content-Type-Options", "nosniff");
    out.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
    out.headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
    return out;
  },
};
