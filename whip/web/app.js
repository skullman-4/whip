"use strict";
// ---------------------------------------------------------------- helpers
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = n => (n ?? 0).toLocaleString("ko-KR");
const dur = s => { s = Math.max(0, Math.floor(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return h ? `${h}시간 ${m}분` : `${m}분`; };

async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(j.error || r.statusText), { data: j, status: r.status });
  return j;
}
function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.add("hidden"), 2600);
}
function modal(html, cls) { const m = $("#modal"); $("#modal-body").innerHTML = html; m.classList.remove("hidden", "wide", "settings"); if (cls) m.classList.add(cls); }
$("#modal").addEventListener("click", e => {
  if (e.target.id === "modal" || e.target.closest("[data-close]")) { $("#modal").classList.add("hidden"); $("#modal").classList.remove("wide", "settings"); }
});
document.addEventListener("keydown", e => { if (e.key === "Escape") { $("#modal").classList.add("hidden"); $("#modal").classList.remove("wide", "settings"); } });

// ---------------------------------------------------------------- static game data
// line icons (stroke 1.5) used instead of symbol characters
const IC = {
  target: '<svg class="ic ic-target" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="7"/><path d="M12 2v5M12 17v5M2 12h5M17 12h5"/></svg>',
  stats: '<svg class="ic ic-stats" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20V10M10 20V4M16 20v-7M2 20h20"/></svg>',
  bag: '<svg class="ic ic-bag" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h16l-1.2 12H5.2zM8.5 8V6.5a3.5 3.5 0 0 1 7 0V8"/></svg>',
  spark: '<svg class="ic ic-spark" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z"/></svg>',
  diamond: '<svg class="ic ic-diamond" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l9 9-9 9-9-9z"/></svg>',
  flag: '<svg class="ic ic-flag" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 21V4h13l-3 4.500 3 4.500H5"/></svg>',
  sound: '<svg class="ic ic-sound" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4zM16.500 9a4 4 0 0 1 0 6M19 6.500a8 8 0 0 1 0 11"/></svg>',
  mute: '<svg class="ic ic-mute" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4zM17 9.500l5 5M22 9.500l-5 5"/></svg>',
  gear: '<svg class="ic ic-gear" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9L7 7M17 17l2.100 2.100M19.100 4.900L17 7M7 17l-2.100 2.100"/><circle cx="12" cy="12" r="7"/></svg>',
  bars: '<svg class="ic ic-bars" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 6h4v12H5zM15 6h4v12h-4z"/></svg>',
  lock: '<svg class="ic ic-lock" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 11h12v10H6zM8.500 11V7.500a3.500 3.500 0 0 1 7 0V11"/></svg>',
  unlock: '<svg class="ic ic-unlock" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 11h12v10H6zM8.500 11V7.500a3.500 3.500 0 0 1 7-.8"/></svg>',
  star: '<svg class="ic ic-star" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2.700 5.700 6.300.8-4.600 4.300 1.200 6.200-5.600-3.100-5.600 3.100 1.200-6.200L3 9.500l6.300-.8z"/></svg>',
  bolt: '<svg class="ic ic-bolt" viewBox="0 0 24 24" aria-hidden="true"><path d="M13 2L5 14h6l-1 8 9-13h-6z"/></svg>',
  check: '<svg class="ic ic-check" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12.500l5 5L20 6.500"/></svg>',
  stop: '<svg class="ic ic-stop" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7h10v10H7z"/></svg>',
  play: '<svg class="ic ic-play" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5l11 7-11 7z"/></svg>',
  warn: '<svg class="ic ic-warn" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l10 18H2zM12 10v5M12 17.500v.500"/></svg>',
  clock: '<svg class="ic ic-clock" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 2h6"/></svg>',
  x: '<svg class="ic ic-x" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  crown: '<svg class="ic ic-crown" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 8l4.500 4L12 5l4.500 7L21 8l-2 11H5z"/></svg>',
  arrow: '<svg class="ic ic-arrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 6l6 6-6 6"/></svg>',
  back: '<svg class="ic ic-back" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12H5M11 6l-6 6 6 6"/></svg>',
  ext: '<svg class="ic ic-ext" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17L17 7M9 7h8v8"/></svg>',
  refresh: '<svg class="ic ic-refresh" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.500-5.800M20 4v5h-5"/></svg>',
  shield: '<svg class="ic ic-shield" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l8 3v5c0 5-3.500 8.500-8 10-4.500-1.500-8-5-8-10V6z"/></svg>',
  leaf: '<svg class="ic ic-leaf" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 19c0-9 6-14 14-14 0 9-5 14-14 14zM5 19l8-8"/></svg>',
  slash: '<svg class="ic ic-slash" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 19L19 5M5 13l8-8M11 19l8-8"/></svg>',
  plus: '<svg class="ic ic-plus" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
  circle: '<svg class="ic ic-circle" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/></svg>',
  screen: '<svg class="ic ic-screen" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h18v12H3zM9 20h6M12 16v4"/></svg>',
  translate: '<svg class="ic ic-translate" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h9M8.500 4v2M6 6c1 4 4 7 7 8M12 6c-1 4-4 7-8 8M13 20l4-9 4 9M14.500 17h5"/></svg>',
  swap: '<svg class="ic ic-swap" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h15l-3-3M20 16H5l3 3"/></svg>',
  info: '<svg class="ic ic-info" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.500v.500"/></svg>',
  globe: '<svg class="ic ic-globe" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></svg>',
  users: '<svg class="ic ic-users" viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="8" r="3.500"/><path d="M3 20c0-4 3-6 6-6s6 2 6 6M16 5a3.500 3.500 0 0 1 0 6M18 14.500c2 .8 3 2.700 3 5.500"/></svg>',
  grid: '<svg class="ic ic-grid" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h16v16H4zM4 10h16M10 4v16"/></svg>',
  keyboard: '<svg class="ic ic-keyboard" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18v12H3zM7 10h.01M11 10h.01M15 10h.01M8 14h8"/></svg>',
  panel: '<svg class="ic ic-panel" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 5h18v14H3zM14 5v14"/></svg>',
  resize: '<svg class="ic ic-resize" viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/></svg>',
  mail: '<svg class="ic ic-mail" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18v12H3zM3 7l9 7 9-7"/></svg>',
  key: '<svg class="ic ic-key" viewBox="0 0 24 24" aria-hidden="true"><circle cx="8" cy="14" r="4"/><path d="M11 11l9-8M16 7l3 3"/></svg>',
  phone: '<svg class="ic ic-phone" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3h10v18H7zM10.500 18h3"/></svg>',
  power: '<svg class="ic ic-power" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v9M7 6.500a8 8 0 1 0 10 0"/></svg>',
  folder: '<svg class="ic ic-folder" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h6l2 2h10v11H3z"/></svg>',
  port: '<svg class="ic ic-port" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h16M4 16h16M9 4L7 20M17 4l-2 16"/></svg>',
  bulb: '<svg class="ic ic-bulb" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.500 11c.7.6 1 1.3 1 2h5c0-.7.3-1.400 1-2A6 6 0 0 0 12 3z"/></svg>',
};
const D = { agents: {}, agentList: [], maps: {}, tiers: {}, weapons: {}, skinByLevel: {}, skinByChroma: {}, skin: {}, bundles: {}, champs: {}, champByAlias: {} };
const QUEUES = { competitive: "경쟁전", unrated: "일반전", swiftplay: "신속플레이", spikerush: "스파이크 돌격", deathmatch: "데스매치",
  ggteam: "에스컬레이션", hurm: "팀 데스매치", skirmish2v2: "2대2 스커미시", abilitydraftarena: "건틀릿: 시스템 오류", premier: "프리미어", onefa: "복제", snowball: "눈싸움", newmap: "새 맵", "": "사용자 설정" };

async function loadStatic() {
  const V = "https://valorant-api.com/v1";
  const get = u => fetch(u, { signal: AbortSignal.timeout(15000) }).then(r => r.json()).then(j => j.data).catch(() => []);
  const [agents, maps, tiers, weapons, bundles] = await Promise.all([
    get(`${V}/agents?isPlayableCharacter=true&language=ko-KR`), get(`${V}/maps?language=ko-KR`),
    get(`${V}/competitivetiers`), get(`${V}/weapons?language=ko-KR`), get(`${V}/bundles?language=ko-KR`)]);
  for (const a of agents) D.agents[a.uuid] = { name: a.displayName, icon: a.displayIcon, role: a.role?.displayName,
    portrait: a.fullPortrait || a.bustPortrait, en: a.developerName };
  D.agentList = agents.map(a => a.uuid).sort((x, y) => D.agents[x].name.localeCompare(D.agents[y].name, "ko"));
  for (const m of maps) D.maps[m.mapUrl] = { name: m.displayName, splash: m.splash, icon: m.listViewIcon, mini: m.displayIcon,
    xm: m.xMultiplier, ym: m.yMultiplier, xa: m.xScalarToAdd, ya: m.yScalarToAdd,
    callouts: (m.callouts || []).map(c => ({ name: `${c.superRegionName === "Mid" || c.superRegionName === c.regionName ? "" : c.superRegionName + " "}${c.regionName}`,
      region: c.superRegionName, x: c.location.x, y: c.location.y })) };
  try {
    const seasons = await get(`${V}/seasons`);
    D.seasons = {};
    for (const s of seasons) D.seasons[s.uuid] = { name: s.displayName, parent: s.parentUuid };
  } catch { }
  const last = tiers[tiers.length - 1];
  for (const t of last?.tiers || []) D.tiers[t.tier] = { name: t.tierName, icon: t.smallIcon, color: "#" + (t.color || "888888ff").slice(0, 6) };
  for (const w of weapons) {
    D.weapons[w.uuid] = { name: w.displayName, icon: w.displayIcon, cat: w.shopData?.categoryText || "근접 무기" };
    for (const s of w.skins) {
      const info = { name: s.displayName, icon: s.levels?.[0]?.displayIcon || s.displayIcon || s.chromas?.[0]?.fullRender || w.displayIcon,
        weapon: w.uuid, tier: s.contentTierUuid };
      D.skin[s.uuid] = info;
      for (const l of s.levels || []) D.skinByLevel[l.uuid] = info;
      for (const c of s.chromas || []) D.skinByChroma[c.uuid] = { ...info, icon: c.fullRender || c.displayIcon || info.icon };
    }
    D.weapons[w.uuid].def = w.defaultSkinUuid;
    D.weapons[w.uuid].skins = w.skins.map(s => ({ uuid: s.uuid, name: s.displayName, tier: s.contentTierUuid,
      icon: s.uuid === w.defaultSkinUuid ? w.displayIcon : D.skin[s.uuid].icon, levels: (s.levels || []).map(l => l.uuid),
      chromas: (s.chromas || []).map(c => ({ uuid: c.uuid, name: c.displayName, swatch: c.swatch, icon: c.fullRender || c.displayIcon || D.skin[s.uuid].icon })) }));
  }
  for (const b of bundles) D.bundles[b.uuid] = { name: b.displayName, img: b.displayIcon2 || b.displayIcon };
  const [ctiers, currencies] = await Promise.all([get(`${V}/contenttiers`), get(`${V}/currencies`)]);
  D.ctiers = {}; D.cur = {};
  for (const t of ctiers) D.ctiers[t.uuid] = { icon: t.displayIcon, color: "#" + (t.highlightColor || "ffffff33").slice(0, 6), rank: t.rank };
  for (const c of currencies) D.cur[c.uuid] = c.displayIcon;
  // League champions
  try { D.ddVer = (await fetch("https://ddragon.leagueoflegends.com/api/versions.json").then(r => r.json()))[0]; } catch { }
  try {
    const champs = await fetch("https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/ko_kr/v1/champion-summary.json").then(r => r.json());
    for (const c of champs) if (c.id > 0) { D.champs[c.id] = { name: c.name, alias: c.alias }; D.champByAlias[c.alias.toLowerCase()] = c.id; }
  } catch { }
}
const champIcon = id => `https://cdn.communitydragon.org/latest/champion/${id}/square`;
const agentImg = id => D.agents[id]?.icon || "";
const tierInfo = t => D.tiers[t] || { name: t ? `티어 ${t}` : "언랭", icon: "", color: "#888" };
const mapInfo = id => D.maps[id] || { name: (id || "").split("/").pop() || "?", splash: "" };

// ---------------------------------------------------------------- tabs / polling
let tab = "live", status = {};
const renderers = {};
document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => {
  tab = b.dataset.tab;
  document.querySelectorAll("#tabs button").forEach(x => x.classList.toggle("on", x === b));
  document.querySelectorAll(".tab").forEach(s => s.classList.toggle("on", s.id === "tab-" + tab));
  renderers[tab]?.(true);
});

// shown when Whip gave up admin rights because the old install or autostart was not safe
function securityNotice() {
  if (!status?.lowered || document.getElementById("secnote") || localStorage.getItem("whip-secnote")) return;
  const d = document.createElement("div");
  d.id = "secnote";
  d.innerHTML = `<span><b>보안 안내</b> 지금은 일반 권한으로 실행 중이에요. 버튼을 누르고 Windows 확인창에서 "예"를 누르면 알아서 해결돼요.</span><button type="button" class="fix">지금 해결하기</button><button type="button" class="no">닫기</button>`;
  d.querySelector(".no").onclick = () => { localStorage.setItem("whip-secnote", "1"); d.remove(); };
  d.querySelector(".fix").onclick = async e => {
    const btn = e.target, text = d.querySelector("span");
    btn.disabled = true; btn.textContent = "받는 중…";
    try {
      await api("/api/update/setup", {});
      text.textContent = "설치하는 중이에요. 몇 분 뒤 Whip이 다시 열려요.";
      d.querySelectorAll("button").forEach(x => x.remove());
    } catch (err) { btn.disabled = false; btn.textContent = "지금 해결하기"; toast(err.message); }
  };
  document.querySelector("main").prepend(d);
}
async function pollStatus() {
  try { status = await api("/api/status"); } catch { status = { riot: false, riotError: "Whip 서버에 연결할 수 없어요" }; }
  securityNotice();
}

// ---------------------------------------------------------------- VALORANT live
let liveSig = "", liveData = null, partyData = null;
let postMatch = null;          // {id, data} after a game ends, until "로비로 돌아가기"
let lastIngameId = null;
renderers.live = async force => {
  const el = $("#tab-live");
  if (!status.riot) { if (force || liveSig !== waitKey()) { el.innerHTML = waitingView(); liveSig = waitKey(); } document.body.classList.add("waiting"); return; }
  try {
    liveData = await api("/api/val/live");
  } catch (e) {
    // Riot client left running after closing the game: its chat API answers 404 until a game starts
    if (e.data?.notRunning || /Riot API 404/.test(e.message || e.data?.error || "")) { goWaiting(); return; }
    el.innerHTML = errBox(e); liveSig = ""; return;
  }
  const st = liveData.state;
  document.body.classList.toggle("waiting", st === "CLOSED");
  if (st !== "CLOSED") waitPick = null;
  if (st === "INGAME" && liveData.matchId) { lastIngameId = liveData.matchId; postMatch = null; }
  if (st === "PREGAME") postMatch = null;
  if (st === "MENUS" && lastIngameId && !postMatch) {           // a game just ended: show its analysis here
    postMatch = { id: lastIngameId, data: null };
    lastIngameId = null;
  }
  if (st === "MENUS" && postMatch) {
    if (!postMatch.data) {
      try { postMatch.data = await api("/api/val/match/" + postMatch.id); }
      catch { if (force || liveSig !== "post-wait") { el.innerHTML = `<div class="empty"><b>경기 결과를 기다리는 중…</b>Riot이 기록을 올리는 데 몇 초 걸려요.
        <br><br><button class="btn" onclick="closePost()">로비로 돌아가기</button></div>`; liveSig = "post-wait"; } return; }
    }
    if (force || liveSig !== "post:" + postMatch.id) { el.innerHTML = analysisView(postMatch.data, true); liveSig = "post:" + postMatch.id; }
    return;
  }
  if (st === "MENUS") {
    try { partyData = await api("/api/val/party"); } catch { partyData = null; }
    try { lobbyCfg = await api("/api/config"); } catch { }
    if (!ownedAgents) { try { ownedAgents = (await api("/api/val/agents")).owned; } catch { } }
  }
  const sig = JSON.stringify([liveData, partyData, lobbyCfg?.instalock, ownedAgents?.length]);
  if (!force && sig === liveSig) return;
  liveSig = sig;
  if (st === "PREGAME" && !liveData.matchId) el.innerHTML = `<div class="empty"><b>요원 선택 종료</b>게임을 불러오는 중이에요…</div>`;
  else if (st === "PREGAME") el.innerHTML = pregameView(liveData);
  else if (st === "INGAME") el.innerHTML = ingameView(liveData);
  else if (st === "MENUS") el.innerHTML = menusView(partyData);
  else el.innerHTML = waitingView();
};
function closePost() { postMatch = null; lastIngameId = null; liveSig = ""; renderers.live(true); window.scrollTo(0, 0); }
// three animated waiting screens, one picked at random each time the wait begins (it stays put while you are waiting)
const WHIP_DOWN = "Whip 서버에 연결할 수 없어요";
let waitPick = null;
const waitKey = () => "wait:" + (status.riotError === WHIP_DOWN ? "down" : status.riot ? "ok" : "no");
function waitHead() {
  const sound = ((setCfg || {}).ui || {}).sound !== false;
  return `<header class="ws-head"><span class="ws-brand">WhipGG</span><div>
    <button type="button" class="ws-sound" aria-label="소리" title="사운드" onclick="toggleSound()">${sound ? IC.sound : IC.mute}</button>
    <button type="button" aria-label="Riot 클라이언트 연결" title="Riot 클라이언트 연결" onclick="riotConnect()"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/></svg></button>
    <button type="button" aria-label="설정" title="설정" onclick="openSettings()"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/></svg></button>
  </div></header>`;
}
function waitingView() {
  if (waitPick === null) waitPick = Math.floor(Math.random() * 3);
  const down = status.riotError === WHIP_DOWN, ok = !!status.riot && !down;
  const whip = down ? "Whip이 꺼져 있어요" : "Whip 준비 완료";
  const riot = down ? "바탕화면의 Whip 아이콘으로 켜 주세요" : ok ? "Riot Client 연결 완료" : "Riot Client 연결 대기 중";
  wsStart();
  return [waitLine, waitTwo, waitMono][waitPick]({ ok, down, whip, riot });
}
// A: a rope from Whip to the Riot Client, cracked like a whip, then a dashed trail to the game
function waitLine(s) {
  const strand = (i, w, o) => `<path data-s="${i}" d="M150 600C360 ${600 - i * 8} 420 ${270 - i * 16} 640 ${320 - i * 16}C750 ${345 - i * 16} 790 ${425 - i * 8} 825 489" stroke-width="${w}" opacity="${o}"/>`;
  return `<div class="ws ws-a ${s.down ? "down" : ""}" data-kind="a" data-ok="${s.ok ? 1 : ""}"><div class="ws-stage">${waitHead()}
    <div class="ws-core">
      <div class="ws-glow" data-k="glow"></div>
      <svg class="ws-map" viewBox="0 0 1440 820" fill="none" role="img" aria-label="${esc(s.whip + ", " + s.riot)}">
        <path data-k="tail" class="ws-tail" d="M825 489C860 552.5 890 600 980 560C1160 480 1120 300 1270 300"/>
        <g class="ws-strands">${strand(5, 1.5, .16)}${strand(4, 2, .22)}${strand(3, 2.5, .3)}${strand(2, 3, .42)}${strand(1, 4, .6)}${strand(0, 8, .7)}</g>
        <path data-k="hot" d="M150 600" stroke="#fff" stroke-width="9" opacity="0"/>
        <circle data-k="ring1" class="ws-acc" cx="825" cy="489" r="20" stroke-width="4" opacity="0"/>
        <g data-k="node">${s.ok
          ? `<circle cx="825" cy="489" r="22" fill="#F4F4F8" stroke="#0B0C11" stroke-width="6"/><path d="M816.500 489.500l6 6 11-12" stroke="#0B0C11" stroke-width="3.500"/>`
          : `<circle cx="825" cy="489" r="25" fill="#0B0C11"/><circle class="ws-acc" cx="825" cy="489" r="18" stroke-width="4"/><circle cx="825" cy="489" r="6" fill="#F4F4F8"/>`}</g>
        <circle data-k="scout" cx="980" cy="560" r="6" fill="#fff" opacity="0"/>
        <circle data-k="echo" cx="1270" cy="300" r="34" stroke="#F4F0F5" stroke-width="1.500" opacity="0"/>
        <circle data-k="dash" cx="1270" cy="300" r="34" stroke="#F4F0F5" stroke-width="2.500" stroke-dasharray="5 9"/>
        <circle data-k="core" cx="1270" cy="300" r="8" fill="#F4F0F5"/>
      </svg>
      <div class="ws-up ws-riot">${esc(s.riot)}</div>
      <div class="ws-pop ws-logo"><div data-k="logo">W</div></div>
      <div class="ws-up ws-whip">${esc(s.whip)}</div>
      <div class="ws-up ws-game"><b>아직 실행 중인 게임 없음</b><span>VALORANT<br>League of Legends</span></div>
    </div>
    <div class="ws-list"><b>${esc(s.whip)}</b><b>${esc(s.riot)}</b><span>VALORANT 또는 League of Legends를 실행해 주세요</span></div></div></div>`;
}
// B: the two games side by side; a practice target on one side, minions on the other
function waitTwo(s) {
  const state = s.down ? "Whip을 켜 주세요" : "실행을 기다리는 중";
  const minions = WS_DOTS.map(d => `<circle data-m="${d.key}" r="9" fill="${d.side ? "#FF8A8F" : "#8FD0FF"}"/>`).join("");
  return `<div class="ws ws-b" data-kind="b"><div class="ws-stage">
    <div class="ws-inl"><section class="ws-val" data-k="left" aria-label="VALORANT"><div class="ws-band"></div>
      <svg class="ws-range" viewBox="0 0 1440 820" fill="none" aria-hidden="true">
        <g data-k="target" transform="translate(400 300)"><circle r="30" fill="#7E1D28"/><circle r="30" stroke="#F3A9B0" stroke-width="4"/><circle r="9" fill="#F3A9B0"/></g>
        <circle data-k="hit" cx="400" cy="300" r="30" stroke="#fff" stroke-width="6" opacity="0"/>
        <path data-k="shards" d="M400 300" stroke="#fff" stroke-width="7" opacity="0"/>
        <g data-k="aim" transform="translate(400 300)" stroke="#fff" stroke-width="9"><path data-k="aN" d="M0-30V-78"/><path data-k="aS" d="M0 30V78"/><path data-k="aW" d="M-30 0H-78"/><path data-k="aE" d="M30 0H78"/><circle r="5" fill="#fff" stroke="none"/></g>
      </svg>
      <div class="ws-up ws-name"><h2>VALORANT</h2><p>${state}</p></div></section></div>
    <div class="ws-inr"><section class="ws-lol" data-k="right" aria-label="League of Legends"><div class="ws-band ws-back"></div>
      <svg class="ws-rift" viewBox="0 0 600 600" fill="none" stroke="#4A72B2" stroke-width="14" stroke-linecap="round" aria-hidden="true">
        <path d="M60 540V110a50 50 0 0 1 50-50h430M60 540h430a50 50 0 0 0 50-50V60M60 540L540 60"/>
        <path data-k="river" d="M130 130L470 470" stroke="#6FA8E8" stroke-width="8" stroke-dasharray="34 26"/>
        ${[74, 300, 526].map((v, i) => `<circle data-k="c${i}" cx="${v}" cy="${v}" r="10" stroke="#fff" stroke-width="5" opacity="0"/>`).join("")}
        <g stroke="none">${minions}</g>
        <circle data-k="n0" cx="60" cy="540" r="36" fill="#17325C" stroke="#8FD0FF" stroke-width="12"/><circle data-k="n1" cx="540" cy="60" r="36" fill="#17325C" stroke="#FF8A8F" stroke-width="12"/>
      </svg>
      <div class="ws-up ws-name"><h2>League of Legends</h2><p>${state}</p></div></section></div>
    ${waitHead()}
    <footer><div><span>${esc(s.whip)}</span><span>${esc(s.riot)}</span></div><em>게임을 자동으로 인식해요.</em></footer></div></div>`;
}
// C: black and white; a pixel icon and a word that change every three seconds
function waitMono(s) {
  let cells = "";
  for (let r = 0; r < 11; r++) for (let c = 0; c < 13; c++)
    cells += `<i style="left:${c * 40 + 1}px;top:${r * 40 + 1}px;transition-delay:${(c + 10 - r) * 24}ms;transform:scale(${WS_ICONS[0][r][c] === "#" ? 1 : 0})"></i>`;
  return `<div class="ws ws-c" data-kind="c"><div class="ws-stage">
    <div class="ws-trail">${"<i></i>".repeat(16)}</div>
    <div class="ws-pixels">${cells}</div>
    ${waitHead()}
    <h1 aria-label="게임 대기 중"><span class="ws-l1" aria-hidden="true"><span class="ws-rise">게임</span></span>
      <span class="ws-wipe" aria-hidden="true"><span class="ws-box">${["대기 중", "찾는 중", "승리를 위해"].map((w, i) => `<span class="ws-word" style="transform:translateY(${i ? 115 : 0}%)">${w}</span>`).join("")}</span></span></h1>
    <footer><div class="ws-track"><i></i></div><div class="ws-foot"><div><div><span>${esc(s.whip)}</span><span>${esc(s.riot)}</span></div>${s.down ? "" : `<em>아직 실행 중인 게임 없음</em>`}</div>
      <p>VALORANT나 League of Legends를 실행하면<br>Whip이 자동으로 인식해요.</p></div></footer></div></div>`;
}
const WS_ICONS = [
  [".............", "..##.....##..", ".###########.", "###.#####.###", "##...###.#.##", "###.#####.###", "#############", "####.....####", "###.......###", ".............", "............."],
  ["......#......", "...#######...", "..##..#..##..", ".##...#...##.", ".#.........#.", "####..#..####", ".#.........#.", ".##...#...##.", "..##..#..##..", "...#######...", "......#......"],
  [".............", "##.........##", "##.........##", "##...###...##", "##...###...##", "##..##.##..##", "##..##.##..##", ".####...####.", ".####...####.", "..##.....##..", "............."],
  ["..........###", ".........####", "........####.", ".......####..", "......####...", ".##..####....", "..#.####.....", "..#####......", "...###.......", "..##.##......", "###...##....."]];
const WS_DOTS = [];
for (let lane = 0; lane < 3; lane++) for (let side = 0; side < 2; side++) for (let i = 0; i < 4; i++) WS_DOTS.push({ key: lane + "-" + side + "-" + i, lane, side, i });

// one animation loop for whichever waiting screen is on the page; it stops when the screen is gone
let wsLoop = 0, wsNow = null;
function wsStart() { if (!wsLoop) wsLoop = requestAnimationFrame(wsTick); }
function wsTick(now) {
  const el = document.querySelector(".ws");
  if (!el) { wsLoop = 0; wsNow = null; return; }
  wsLoop = requestAnimationFrame(wsTick);
  if (!el.getClientRects().length) return;              // another tab is showing
  if (!wsNow || wsNow.el !== el) wsNow = wsInit(el, now);
  const w = wsNow, dt = Math.max(0, Math.min(.05, (now - w.last) / 1000));
  w.last = now;
  wsFit(w);
  const still = document.body.classList.contains("perfmode") || matchMedia("(prefers-reduced-motion:reduce)").matches;
  if (still && w.drawn) return;
  w.drawn = true;
  w.draw(still ? 0 : (now - w.t0) / 1000, still ? 0 : dt, still);
}
// the designs are 1440×820: scale them to the window and let the stage grow in the spare direction
function wsFit(w) {
  const W = w.el.clientWidth, H = w.el.clientHeight;
  if (w.W === W && w.H === H) return;
  w.W = W; w.H = H; w.drawn = false;
  const small = W <= 720, k = small ? 1 : Math.min(W / 1440, H / 820), st = w.el.firstElementChild;
  w.k = k; w.sw = W / k; w.sh = H / k;
  st.style.width = w.sw + "px"; st.style.height = w.sh + "px"; st.style.transform = k === 1 ? "" : `scale(${k})`;
  w.el.style.setProperty("--dx", (w.sw - 1440) / 2 + "px");
  w.el.style.setProperty("--dy", (w.sh - 820) / 2 + "px");
  w.el.style.setProperty("--fit", Math.min(1, W / 1440));
}
function wsInit(el, now) {
  const w = { el, t0: now, last: now, k: 1, p: { x: 0, y: 0, on: false }, K: {} };
  el.querySelectorAll("[data-k]").forEach(n => { w.K[n.getAttribute("data-k")] = n; });
  wsFit(w);
  // pointer position in design units, measured from the element that holds the drawing
  const origin = el.querySelector(el.dataset.kind === "a" ? ".ws-core" : ".ws-stage");
  el.onpointermove = e => {
    const r = origin.getBoundingClientRect();
    w.p = { x: (e.clientX - r.left) / w.k, y: (e.clientY - r.top) / w.k, on: true };
    if (w.move) w.move();
  };
  el.onpointerleave = () => { w.p.on = false; };
  ({ a: wsLine, b: wsTwo, c: wsMono })[el.dataset.kind](w);
  return w;
}
const wsSet = (n, o) => { for (const a in o) n.setAttribute(a, o[a]); };
function wsLine(w) {
  const bez = (s, t) => { const m = 1 - t; return [0, 1].map(i => m * m * m * s[0][i] + 3 * m * m * t * s[1][i] + 3 * m * t * t * s[2][i] + t * t * t * s[3][i]); };
  const sample = (segs, n) => segs.flatMap((s, j) => Array.from({ length: n + (j ? 0 : 1) }, (_, i) => bez(s, (i + (j ? 1 : 0)) / n)));
  const L = sample([[[150, 600], [360, 600], [420, 270], [640, 320]], [[640, 320], [750, 345], [790, 425], [825, 489]]], 36);
  const T = sample([[[825, 489], [860, 552.5], [890, 600], [980, 560]], [[980, 560], [1160, 480], [1120, 300], [1270, 300]]], 60);
  const N = L.length - 1, K = w.K, strands = [...w.el.querySelectorAll("[data-s]")].map(n => [n, +n.dataset.s]);
  const ok = !!w.el.dataset.ok, path = a => "M" + a.map(v => v[0].toFixed(1) + " " + v[1].toFixed(1)).join("L");
  let pull = 0;
  w.draw = (time, dt, still) => {
    const c = still ? 4.5 : time % 7, t = time, p = w.p;
    pull += ((p.on ? 1 : 0) - pull) * .08;
    // c seconds: 0~0.45 wind up, 0.45~2.25 the wave runs along the rope, 2.25 it lands
    const wind = c < .45 ? Math.sin(c / .45 * Math.PI / 2) : Math.max(0, 1 - (c - .45) / .6);
    const q = (c - .45) / 1.8, head = q > 0 && q < 1.15 ? Math.pow(q, 1.2) : -1, after = c - 2.25;
    const pts = s => L.map((pt, i) => {
      const u = i / N, a = L[Math.max(0, i - 1)], b = L[Math.min(N, i + 1)];
      const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1, env = Math.sin(Math.PI * u);
      let d = env * ((3 + s * 2.5) * Math.sin(u * 6 - t * 1.1 - s * .4) + s * 8) + env * wind * (-8 + s);
      if (head >= 0) { const g = (u - head + s * .035) / .15; d += Math.exp(-g * g) * env * (20 - s * 2); }
      let x = pt[0] + dy / l * d, y = pt[1] - dx / l * d;
      if (pull > .01) { const ex = p.x - x, ey = p.y - y, f = Math.exp(-(ex * ex + ey * ey) / 30000) * env * pull * .25; x += ex * f; y += ey * f; }
      return [x, y];
    });
    let main;
    strands.forEach(([n, s]) => { const a = pts(s); if (s === 0) main = a; n.setAttribute("d", path(a)); });
    const e = Math.round(Math.min(1, head) * N), b = Math.max(0, e - 12);
    if (head > 0 && e > b) wsSet(K.hot, { d: path(main.slice(b, e + 1)), opacity: Math.min(1, q * 6, Math.max(0, (1.15 - q) * 5)).toFixed(2) });
    else wsSet(K.hot, { opacity: 0 });
    K.glow.style.opacity = (.1 + (after > 0 ? Math.min(1, after * 2.5) * Math.exp(-after * .9) : 0) * .05).toFixed(3);
    K.logo.style.transform = `rotate(${(-wind * 3).toFixed(2)}deg)`;
    const v = after / 1.6;
    wsSet(K.ring1, v > 0 && v < 1 ? { r: (20 + (1 - Math.pow(1 - v, 3)) * 32).toFixed(1), opacity: ((1 - v) * .55).toFixed(2) } : { opacity: 0 });
    const sc = 1 + (after > 0 && after < 1 ? Math.sin(after * Math.PI) * .08 : 0);
    K.node.setAttribute("transform", `translate(825 489) scale(${sc.toFixed(3)}) translate(-825 -489)`);
    // once the client is connected, a signal goes looking for the game
    const g = (after - .1) / 1.5;
    if (ok && g > 0 && g < 1) { const pt = T[Math.round(g * g * (3 - 2 * g) * (T.length - 1))]; wsSet(K.scout, { cx: pt[0].toFixed(1), cy: pt[1].toFixed(1), opacity: Math.min(1, g * 8, (1 - g) * 8).toFixed(2) }); }
    else wsSet(K.scout, { opacity: 0 });
    const x = ok ? after - 1.55 : -1;
    wsSet(K.echo, x > 0 && x < 1 ? { r: (34 + (1 - Math.pow(1 - x, 3)) * 44).toFixed(1), opacity: ((1 - x) * .8).toFixed(2) } : { opacity: 0 });
    K.dash.setAttribute("transform", `rotate(${(t * 12 % 360).toFixed(1)} 1270 300)`);
    K.core.setAttribute("r", (8 + Math.sin(t * 2.4) * 1.5 + (x > 0 ? Math.exp(-x * 5) : 0) * 7).toFixed(1));
    K.tail.setAttribute("stroke-dashoffset", (-t * 18 % 15).toFixed(1));
  };
}
function wsTwo(w) {
  const K = w.K, spots = [[400, 300], [190, 210], [560, 220], [470, 440], [230, 410], [600, 370], [340, 190], [150, 330]];
  const dots = WS_DOTS.map(d => [w.el.querySelector(`[data-m="${d.key}"]`), d]);
  const lane = (l, t) => {
    if (l === 1) return [60 + 480 * t, 540 - 480 * t];
    let x, y;
    if (t < .45) { x = 60; y = 540 - 430 * t / .45; }
    else if (t > .55) { x = 110 + 430 * (t - .55) / .45; y = 60; }
    else { const a = (t - .45) / .1 * Math.PI / 2; x = 110 - 50 * Math.cos(a); y = 110 - 50 * Math.sin(a); }
    return l === 0 ? [x, y] : [600 - y, 600 - x];
  };
  let seam = null, ax = 330, ay = 330, spread = 0, spot = 0, born = 0, shot = -9, hx = 400, hy = 300;
  w.draw = (t, dt, still) => {
    // the middle line sways, and gives way to the side the pointer is on
    const mid = w.sw / 2, dy = (w.sh - 820) / 2, small = w.W <= 720;
    if (seam === null || still) seam = mid;
    const p = { x: w.p.x, y: w.p.y - dy, on: w.p.on && !small };
    const want = p.on ? (p.x < seam ? mid + 66 : mid - 56) : mid + (still ? 0 : Math.sin(t * .7) * 34 + Math.sin(t * 1.7) * 8);
    seam += (want - seam) * (1 - Math.exp(-dt * 5));
    K.left.style.clipPath = small ? "" : `polygon(0 0,${seam + 72}px 0,${seam - 72}px 100%,0 100%)`;
    K.right.style.clipPath = small ? "" : `polygon(${seam + 78}px 0,100% 0,100% 100%,${seam - 66}px 100%)`;
    // shooting practice: the crosshair finds the target by itself, or follows the pointer
    const sp = spots[spot], age = t - born, mine = p.on && p.x < seam && p.y < 560;
    const tx = mine ? p.x : age > .25 ? sp[0] : ax, ty = mine ? p.y : age > .25 ? sp[1] : ay, f = 1 - Math.exp(-dt * (mine ? 18 : 8));
    ax += (tx - ax) * f; ay += (ty - ay) * f;
    if (!still && Math.hypot(ax - sp[0], ay - sp[1]) < (mine ? 30 : 5) && age > (mine ? .3 : 1)) { hx = sp[0]; hy = sp[1]; shot = t; born = t + .45; spot = (spot + 1) % spots.length; }
    const since = t - shot, a2 = still ? 9 : t - born, ns = spots[spot], o = a2 / .35 - 1;
    const g = a2 <= 0 ? 0 : a2 < .35 ? 1 + 2.7 * o * o * o + 1.7 * o * o : 1 + Math.sin(a2 * 5) * .04;
    K.target.setAttribute("transform", `translate(${ns[0]} ${ns[1]}) scale(${Math.max(0, g).toFixed(3)})`);
    const h = since / .5;
    if (h < 1) {
      const z = 1 - Math.pow(1 - h, 3); let d = "";
      for (let i = 0; i < 6; i++) {
        const a = i * Math.PI / 3 + .4, r1 = 34 + z * 66, r0 = 34 + z * z * 66;
        d += `M${(hx + Math.cos(a) * r0).toFixed(1)} ${(hy + Math.sin(a) * r0).toFixed(1)}L${(hx + Math.cos(a) * r1).toFixed(1)} ${(hy + Math.sin(a) * r1).toFixed(1)}`;
      }
      wsSet(K.shards, { d, opacity: (1 - h).toFixed(2) });
      wsSet(K.hit, { cx: hx, cy: hy, r: (30 + z * 40).toFixed(1), opacity: (1 - h).toFixed(2) });
    } else { wsSet(K.shards, { opacity: 0 }); wsSet(K.hit, { opacity: 0 }); }
    const kick = since < 1 ? Math.exp(-since * 7) * 30 : 0;
    spread += (Math.min(26, Math.hypot(tx - ax, ty - ay) * .14) + kick - spread) * .45;
    const e = spread.toFixed(1);
    K.aim.setAttribute("transform", `translate(${ax.toFixed(1)} ${(ay - kick * .5).toFixed(1)})`);
    K.aN.setAttribute("transform", `translate(0 ${-e})`); K.aS.setAttribute("transform", `translate(0 ${e})`);
    K.aW.setAttribute("transform", `translate(${-e} 0)`); K.aE.setAttribute("transform", `translate(${e} 0)`);
    // minimap
    const tm = still ? 1.6 : t;
    dots.forEach(([n, d]) => {
      const u = (tm * .045 + d.i * .125 + d.lane * .04) % .5, q = lane(d.lane, d.side ? 1 - u : u);
      wsSet(n, { cx: q[0].toFixed(1), cy: q[1].toFixed(1), r: (9 * Math.min(1, u * 14, (.5 - u) * 45)).toFixed(1) });
    });
    for (let l = 0; l < 3; l++) {
      const v = ((tm * .045 + l * .04) % .125) / .045 / .8;
      wsSet(K["c" + l], v < 1 && !still ? { r: (10 + (1 - Math.pow(1 - v, 3)) * 46).toFixed(1), opacity: (1 - v).toFixed(2) } : { opacity: 0 });
    }
    K.river.setAttribute("stroke-dashoffset", (-t * 34 % 60).toFixed(1));
    K.n0.setAttribute("r", (36 + Math.sin(t * 2.6) * 4).toFixed(1));
    K.n1.setAttribute("r", (36 - Math.sin(t * 2.6) * 4).toFixed(1));
  };
}
function wsMono(w) {
  const cells = [...w.el.querySelectorAll(".ws-pixels i")], words = [...w.el.querySelectorAll(".ws-word")], box = w.el.querySelector(".ws-box");
  const trail = [...w.el.querySelectorAll(".ws-trail i")];
  let step = -1, ti = 0, last = "";
  w.draw = t => {
    const i = Math.floor(t / 3) % 4, word = [0, 1, 0, 2][i], prev = [0, 1, 0, 2][(i + 3) % 4];
    const width = words[word].offsetWidth;
    if (width) box.style.width = width + parseFloat(getComputedStyle(words[word]).left) * 2 + 8 + "px";
    if (i === step) return;
    cells.forEach((c, n) => { c.style.transform = `scale(${WS_ICONS[i][Math.floor(n / 13)][n % 13] === "#" ? 1 : 0})`; });
    if (step >= 0) words.forEach((el, n) => { el.style.transform = `translateY(${n === word ? 0 : n === prev ? -115 : 115}%)`; });
    step = i;
    w.drawn = false;
  };
  // the grid square under the pointer lights up and fades
  w.move = () => {
    const x = Math.floor(w.p.x / 40), y = Math.floor(w.p.y / 40);
    if (last === x + "," + y || document.body.classList.contains("perfmode")) return;
    last = x + "," + y;
    const n = trail[ti++ % 16];
    n.style.left = x * 40 + 1 + "px"; n.style.top = y * 40 + 1 + "px";
    n.animate([{ opacity: .34 }, { opacity: 0 }], { duration: 900, easing: "ease-out" });
  };
}

// no Riot Client (closed, signed out, connection lost) always looks like the waiting screen
function notRiot() { return waitingView(); }
function errBox(e) {
  if (e.data?.notRunning) return waitingView();
  return `<div class="empty"><b>불러오지 못했어요</b>${esc(e.message)}</div>`;
}
function goWaiting() {
  status = { ...status, riot: false };
  if (tab !== "live") {
    tab = "live";
    document.querySelectorAll("#tabs button").forEach(x => x.classList.toggle("on", x.dataset.tab === "live"));
    document.querySelectorAll(".tab").forEach(t => t.classList.toggle("on", t.id === "tab-live"));
  }
  document.body.classList.add("waiting");
  if (liveSig !== waitKey()) { $("#tab-live").innerHTML = waitingView(); liveSig = waitKey(); }
  // the other tabs load again once the client is back
  for (const id of ["history", "store", "skins"]) delete $("#tab-" + id).dataset.loaded;
}

const PG_SILHOUETTE = `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="9" r="4"/><path d="M4 21c0-4.500 3.500-7 8-7s8 2.500 8 7"/></svg>`;
function playerCard(p, me) {
  const ag = D.agents[p.agent];
  const t = tierInfo(p.tier), pk = tierInfo(p.peak);
  const full = p.name || "";
  const [gn, tag] = full.split("#");
  let nameHtml;
  if (gn) nameHtml = `<span class="pg-nm">${esc(gn)}</span>${tag ? `<span class="pg-tag">#${esc(tag)}</span>` : ""}`;
  else nameHtml = `<span class="pg-nm pg-dim">${p.hidden ? "(숨김)" : "•••"}</span>`;
  const img = p.agent ? agentImg(p.agent) : "";
  const picking = !p.agent || (p.locked && p.locked !== "locked");
  const meta = [p.agent ? (ag?.name || "") : "선택 중", p.level ? `Lv ${p.level}` : ""].filter(Boolean).join(" · ");
  const partyN = p.party ? (PARTY_LABEL[(window.__pgParty || {})[p.party]] || "파티") + " " + p.party : "";
  const sub = `최고 ${pk.name}${p.leaderboard ? ` · #${p.leaderboard}` : ""}${p.games ? ` · ${p.wins}승/${p.games}판` : ""}`;
  return `<div class="pg-row ${p.puuid === me ? "me" : ""} ${p.party ? "party" + p.party : ""} ${p.locked === "locked" ? "locked" : ""} ${picking ? "picking" : ""}">
    <div class="pg-av">${img ? `<img src="${img}" alt="">` : PG_SILHOUETTE}</div>
    <div class="pg-name"><div class="pg-n" title="${esc(full || (p.hidden ? "(숨김)" : ""))}">${nameHtml}</div><div class="pg-m">${esc(meta)}</div></div>
    <div class="pg-badges">${partyN ? `<span class="pg-b p${p.party}">${esc(partyN)}</span>` : ""}${p.locked === "locked" ? `<span class="pg-b lk">확정</span>` : ""}</div>
    <div class="pg-rank"><div class="t" style="color:${p.tier ? t.color : "var(--dim)"}">${esc(t.name)}${p.tier ? ` · ${p.rr}RR` : ""}</div><div class="s" title="${esc(sub)}">${esc(sub)}</div></div>
    <div class="pg-ri">${t.icon ? `<img src="${t.icon}" alt="">` : `<span>?</span>`}</div>
  </div>`;
}
function teamAvg(ps) {
  const ranked = ps.filter(p => p.tier > 2);
  if (!ranked.length) return "";
  return tierInfo(Math.round(ranked.reduce((a, p) => a + p.tier, 0) / ranked.length)).name;
}

function pregameView(d) {
  window.__pgParty = {};
  d.players.forEach(p => { if (p.party) window.__pgParty[p.party] = (window.__pgParty[p.party] || 0) + 1; });
  const m = mapInfo(d.map);
  const mine = d.players.find(p => p.puuid === d.me) || {};
  const taken = new Set(d.players.filter(p => p.team === "ally" && p.puuid !== d.me && p.locked === "locked").map(p => p.agent));
  const lockedMe = mine.locked === "locked";
  return `<div class="hero" style="background-image:url('${m.splash}')">
      <span class="tag live">요원 선택</span><span class="tag">${esc(QUEUES[d.queue] ?? d.queue)}</span>
      <div class="big">${esc(m.name)}</div>
      <div class="row"><span class="sub">${d.side === "Red" ? "공격 시작" : d.side === "Blue" ? "수비 시작" : ""} · 남은 시간 약 ${Math.round(d.phaseLeft)}초</span>
      <span class="grow"></span>${d.dodgeArmed
        ? `<button class="btn" onclick="dodgeArm(false)">닷지 예약됨 · 취소</button>`
        : `<button class="btn danger" onclick="dodgeArm(true)">닷지 예약 (모두 확정되면 게임 종료)</button>`}
      <button class="btn" onclick="dodge('${d.matchId}')">지금 나가기</button></div></div>
    <div class="panel"><div class="row"><b class="grow">요원 선택</b><span class="sub">클릭: 선택 · 더블클릭: 확정</span></div><br>
      <div class="agents">${D.agentList.map(id => `<button class="agent-btn ${mine.agent === id ? "sel" : ""} ${taken.has(id) ? "taken" : ""}"
        ${taken.has(id) || lockedMe ? "disabled" : ""} onclick="pick('${d.matchId}','${id}',false)" ondblclick="pick('${d.matchId}','${id}',true)">
        <img src="${D.agents[id].icon}" alt=""><span>${esc(D.agents[id].name)}</span></button>`).join("")}</div></div>
    <div class="teams pg"><div class="team ally"><h3>우리 팀 <span class="pg-avg">${teamAvg(d.players.filter(p => p.team === "ally"))}</span></h3>
      ${d.players.filter(p => p.team === "ally").map(p => playerCard(p, d.me)).join("")}</div>
      ${d.players.some(p => p.team === "enemy") ? `<div class="team enemy"><h3>상대 팀 <span class="pg-avg">${teamAvg(d.players.filter(p => p.team === "enemy"))}</span></h3>
      ${d.players.filter(p => p.team === "enemy").map(p => playerCard(p, d.me)).join("")}</div>` : ""}</div>`;
}
async function pick(matchId, agent, lock) {
  try { await api("/api/val/select", { matchId, agent, lock }); toast(lock ? "확정했어요" : "선택했어요"); liveSig = ""; renderers.live(); }
  catch (e) { toast("실패: " + e.message); }
}
async function dodgeArm(on) {
  if (on && !confirm("모든 플레이어가 요원을 확정하고 로딩이 시작되는 순간 VALORANT를 바로 종료해요.\n이미 시작된 매치를 나가는 것이라 패배 처리와 RR 감소, 대기 페널티가 있을 수 있어요. 예약할까요?")) return;
  try { await api("/api/val/dodge/arm", { on }); toast(on ? "예약했어요. 모두 확정되면 게임이 꺼져요" : "예약을 취소했어요"); liveSig = ""; renderers.live(true); }
  catch (e) { toast("실패: " + e.message); }
}
async function dodge(matchId) {
  if (!confirm("정말 닷지할까요? 경쟁전에서는 RR 감소와 대기 페널티가 있어요.")) return;
  try { await api("/api/val/dodge", { matchId }); toast("매치에서 나갔어요"); } catch (e) { toast("실패: " + e.message); }
}

const PARTY_LABEL = { 2: "듀오", 3: "트리오", 4: "4인 파티", 5: "풀파티" };
function metText(m) {
  if (!m) return "";
  const t = [m.with ? `같은 팀 ${m.with}번` : "", m.against ? `상대팀 ${m.against}번` : ""].filter(Boolean).join(" · ");
  return t ? `재대결 ${m.with + m.against}회 (${t})` : "";
}
function ingameView(d) {
  window.__gameQueue = d.queue;
  window.__partySize = {};
  d.players.forEach(p => { if (p.party) window.__partySize[p.party] = (window.__partySize[p.party] || 0) + 1; });
  const m = mapInfo(d.map);
  const ally = d.players.filter(p => p.team === "ally"), enemy = d.players.filter(p => p.team === "enemy");
  const ffa = d.queue === "deathmatch" || !enemy.length;
  const byTier = a => [...a].sort((x, y) => y.tier - x.tier);
  const avgBox = (ps, label, cls) => {
    const ranked = ps.filter(p => p.tier > 2);
    const t = ranked.length ? Math.round(ranked.reduce((s, p) => s + p.tier, 0) / ranked.length) : 0;
    const rr = ranked.length ? Math.round(ranked.reduce((s, p) => s + (p.rr || 0), 0) / ranked.length) : 0;
    const ti = tierInfo(t);
    return { t, html: `<div class="cmp-side ${cls}">${ti.icon && t ? `<img src="${ti.icon}">` : ""}<div><small>${label}</small><b style="color:${ti.color}">${t ? esc(ti.name) : "-"}</b>
      <em>Ø ${rr} RR · ${ps.length - ranked.length} 언랭크</em></div></div>` };
  };
  let compare = "";
  if (!ffa) {
    const A = avgBox(ally, "우리 팀", "a"), E = avgBox(enemy, "상대 팀", "e");
    const diff = A.t - E.t, share = A.t + E.t ? 100 * A.t / (A.t + E.t) : 50;
    const verdict = Math.abs(diff) < 1 ? "비슷함" : `${Math.abs(diff) >= 3 ? "압도적" : "약간"} ${diff > 0 ? "우세" : "열세"} 우리 팀 기준`;
    compare = `<div class="cmp">${A.html}<div class="cmp-mid"><b>VS</b><div class="cmp-bar"><i style="width:${share}%"></i></div>
      <small class="${diff > 0 ? "up" : diff < 0 ? "down" : ""}">${verdict}</small></div>${E.html}</div>`;
  }
  const team = (title, cls, ps) => `<div class="sec-head ${cls}"><span class="gem"></span><h2>${title}</h2><span class="line"></span><span class="count">${ps.length}명</span></div>
    <div class="gcards">${byTier(ps).map(p => gameCard(p, d.me)).join("")}</div>`;
  return `<div class="g-hero" style="--map:url('${m.splash}')"><i class="cn tl"></i><i class="cn tr"></i><i class="cn bl"></i><i class="cn br"></i>
      <div><div class="g-tags"><span class="live"><i></i>실시간</span><span>${esc((QUEUES[d.queue] ?? d.queue ?? "").toUpperCase())}</span></div>
        <div class="g-map">${esc(m.name)}</div><div class="g-sub">${ffa ? "개인전" : "A/B SITES"} · ${d.players.length}명</div></div>${compare}</div>
    ${ffa ? team("플레이어", "a", d.players) : team("우리 팀", "a", ally) + team("상대 팀", "e", enemy)}`;
}

// ---- smurf (부계정) suspicion: low account level but numbers that look too good for it
function smurfCheck(p) {
  const lvl = p.level || 0;
  if (!lvl || lvl > 100) return null;                                  // hidden level or an established account
  const rc = p.recent, why = [];
  if (rc) {
    if (rc.kd >= 1.3) why.push(`최근 K/D ${rc.kd.toFixed(2)}`);
    if (rc.hs >= 26) why.push(`헤드샷 ${rc.hs}%`);
    if ((rc.acs || 0) >= 260) why.push(`ACS ${Math.round(rc.acs)}`);
    if (rc.wins + rc.losses >= 4 && rc.wins / (rc.wins + rc.losses) >= 0.75) why.push(`최근 ${rc.wins}승 ${rc.losses}패`);
  }
  if (p.games >= 10 && p.wins / p.games >= 0.6 && lvl <= 80) why.push(`시즌 승률 ${Math.round(100 * p.wins / p.games)}%`);
  if (p.tier >= 15 && lvl <= 50) why.push(`레벨 ${lvl}인데 ${tierInfo(p.tier).name}`);
  if (p.tier >= 21 && lvl <= 100) why.push(`레벨 ${lvl}인데 ${tierInfo(p.tier).name}`);
  const uniq = [...new Set(why)];
  const need = lvl <= 40 ? 2 : 3;
  return uniq.length >= need ? { lvl, why: uniq } : null;
}

function gameCard(p, me) {
  const ag = D.agents[p.agent] || {};
  const t = tierInfo(p.tier), pk = tierInfo(p.peak);
  const [gn, tag] = (p.name || "").split("#");
  const name = gn || (p.hidden ? "숨김" : "…");
  const sk = p.vandal && (D.skinByChroma[p.vandal] || D.skin[p.vandal]);
  const weapon = D.weapons[(sk || {}).weapon] || D.weapons["9c82e19d-4575-0200-1a81-3eacf00cf872"] || {};
  const rc = p.recent;
  const isMe = p.puuid === me;
  const sm = isMe ? null : smurfCheck(p);
  return `<div class="gcard ${isMe ? "me" : ""} ${sm ? "smurf" : ""} ${p.party ? "party" + p.party : ""}" onclick='openProfileFor(${JSON.stringify(p)})'>
    <div class="gc-art" style="--agent:url('${ag.portrait || ag.icon || ""}')">${isMe ? `<span class="me-pill">나</span>` : ""}
      ${p.party ? `<span class="party-pill p${p.party}">${PARTY_LABEL[(window.__partySize || {})[p.party]] || "파티"} ${p.party}</span>` : ""}
      ${sm ? `<span class="smurf-pill" title="${esc(sm.why.join(" · "))}">${IC.flag} 부계정 의심</span>` : ""}
      <div class="gc-name"><b>${esc(name)}</b>${tag ? `<small>#${esc(tag)}</small>` : ""}</div>
      <div class="gc-role">${esc(ag.name || "")}${ag.role ? " · " + esc(ag.role) : ""}</div></div>
    <div class="lbody">
      ${p.style ? styleTags(p.style) : ""}
      <div class="lr-cur">${t.icon && p.tier ? `<img src="${t.icon}">` : `<span class="q">?</span>`}<div><small>현재 티어</small><b style="color:${p.tier ? t.color : "#c9ccd6"}">${p.tier ? esc(t.name) : "Unranked"}</b></div>
        <div class="rrv"><b>${p.tier ? p.rr : 0}</b><small>RR</small></div>
        <div class="rrbar"><i style="width:${Math.min(100, p.rr || 0)}%;background:${t.color}"></i></div></div>
      <div class="lr-peak"><small>최고 티어</small>${pk.icon && p.peak ? `<img src="${pk.icon}">` : ""}<b style="color:${p.peak ? pk.color : "#c9ccd6"}">${p.peak ? esc(pk.name) : "Unranked"}</b>
        <span>${esc(actLabel(p.peakAct))}</span></div>
      <div class="lr-recent"><small>최근 ${window.__gameQueue && QUEUES[window.__gameQueue] ? esc(QUEUES[window.__gameQueue]) + " " : ""}5경기</small><div class="row5">
        ${rc ? rc.agents.map((a, i) => `<img class="${rc.games[i] === true ? "w" : rc.games[i] === false ? "l" : "d"}" src="${agentImg(a)}">`).join("") + `<span class="wl">${rc.wins}W · ${rc.losses}L</span>`
          : `<span class="sub">불러오는 중…</span>`}</div></div>
      <div class="gc-skin">${sk?.icon ? `<img src="${sk.icon}">` : weapon.icon ? `<img src="${weapon.icon}">` : ""}
        <div><b>${esc(sk?.name || "기본 " + (weapon.name || ""))}</b> <small>${esc((weapon.name || "").toUpperCase())}</small></div></div>
      <div class="lstats"><div><b>${rc ? rc.hs + "%" : "—"}</b><small>HS</small></div><div><b>${p.games ? Math.round(100 * p.wins / p.games) + "%" : "N/A"}</b><small>WIN</small></div>
        <div><b>${rc ? rc.kd.toFixed(2) : "—"}</b><small>K/D</small></div><div><b>${p.level || 0}</b><small>LVL</small></div></div>
      ${p.met && !isMe ? `<div class="met-row" title="과거 매치에서 만난 기록">${IC.flag}<span>${esc(metText(p.met))}</span></div>` : ""}
      ${sm ? `<div class="smurf-why"><b>레벨 ${sm.lvl}</b> · ${esc(sm.why.join(" · "))}</div>` : ""}
    </div></div>`;
}
function openProfileFor(p) {
  partyData = partyData || { members: [] };
  if (!partyData.members.find(m => m.puuid === p.puuid)) partyData.members.push({ ...p, card: p.card });
  openProfile(p.puuid);
}

// ---------------- lobby: instalock panel + lobby cards
let lobbyCfg = null, ownedAgents = null;

function instalockPanel() {
  const il = lobbyCfg?.instalock || {};
  const on = !!il.enabled;
  const sel = il.random ? "random" : (il.agents || [])[0];
  const favs = (il.favorites || []).filter(id => D.agents[id]);
  const owned = new Set(ownedAgents || D.agentList);
  const name = id => id === "random" ? "랜덤" : D.agents[id]?.name || "";
  const tile = (id, big) => {
    const locked = !owned.has(id);
    const fav = favs.includes(id);
    return `<div class="ag ${big ? "big" : ""} ${sel === id ? "sel" : ""} ${locked ? "locked" : ""}" ${locked ? "" : `onclick="ilPick('${id}')"`}
        title="${locked ? "보유하지 않은 요원" : esc(name(id))}">
      <img src="${D.agents[id]?.icon || ""}" alt=""><span class="nm">${esc(name(id))}</span>
      ${locked ? `<span class="lock">${IC.lock}</span>` : `<button class="star ${fav ? "on" : ""}" onclick="event.stopPropagation();ilFav('${id}')" title="즐겨찾기">${IC.star}</button>`}
    </div>`;
  };
  const delay = +il.delay || 0;
  return `<section class="il-panel ${on ? "on" : ""}">
    <div class="il-head"><div class="il-icon">${IC.bolt}</div><div><div class="il-kicker">VALORANT</div><div class="il-title">Instalock</div></div></div>
    <p class="il-desc">요원을 고르고 인스타락을 켜세요. 다음 요원 선택이 시작되면 Whip이 ${delay ? `${delay}초 뒤에 ` : "곧바로 "}대신 확정해요.
      켜 두면 매치마다 계속 동작하고, 고른 요원을 팀원이 먼저 가져가면 즐겨찾기 순서대로 다음 요원을 시도해요.</p>
    ${on ? `<div class="il-active">${IC.check} 활성화됨: ${esc(name(sel) || "-")}</div>` : ""}
    <div class="il-label">즐겨찾기</div>
    <div class="il-favs">${favs.length ? favs.map(id => tile(id, true)).join("") : `<span class="sub">요원 오른쪽 위 ${IC.star}을 누르면 여기에 고정돼요.</span>`}</div>
    <div class="il-sep"></div>
    <div class="il-grid">
      <div class="ag random ${sel === "random" ? "sel" : ""}" onclick="ilPick('random')"><span class="rnd">${IC.spark}</span><span class="nm">랜덤</span></div>
      ${D.agentList.map(id => tile(id, false)).join("")}</div>
    <div class="il-opts">
      <label>대기 시간 <input type="range" min="0" max="30" step="0.5" value="${delay}" oninput="this.nextElementSibling.textContent=this.value+'초'"
        onchange="ilSave({delay:+this.value})"><b>${delay}초</b></label>
      <label class="switch"><input type="checkbox" ${il.lock !== false ? "checked" : ""} onchange="ilSave({lock:this.checked})"><i></i>확정까지 (끄면 선택만)</label>
    </div>
    <div class="il-actions">${on
      ? `<button class="btn il-off" onclick="ilToggle(false)">${IC.stop} 인스타락 끄기</button>`
      : `<button class="btn primary" ${sel ? "" : "disabled"} onclick="ilToggle(true)">${IC.play} 인스타락 켜기</button>`}</div>
  </section>`;
}

const recentCache = {};
function actLabel(id) {
  const s = D.seasons?.[id];
  if (!s) return "";
  const p = D.seasons[s.parent];
  const roman = { I: 1, II: 2, III: 3, IV: 4, V: 5, VI: 6 };
  const act = s.name.replace(/ACT\s*/i, "").trim();
  return `${p ? p.name.replace(/EPISODE\s*/i, "E").replace(/\s+/g, "") : ""}a${roman[act.toUpperCase()] || act}`.toLowerCase();
}
function wantRecent(puuid, queue) {
  const k = puuid + "|" + (queue || "");
  if (recentCache[k] !== undefined) return recentCache[k];
  recentCache[k] = null;
  api("/api/val/recent/" + puuid + (queue ? "?queue=" + encodeURIComponent(queue) : "")).then(r => { recentCache[k] = r; liveSig = ""; renderers.live(true); }).catch(() => { });
  return null;
}


// ---- play-style tags (엔트리, A 앵커, 클러치 …) from the last matches
function styleTags(st) {
  if (st === undefined || st === null) return `<div class="sty"><span class="sty-load">플레이 스타일 분석 중…</span></div>`;
  const g = st.score ? gradeBadge(st.score, st.matches) : "";
  if (!st.tags || !st.tags.length) return g ? `<div class="sty-bar">${g}</div>` : "";
  const tip = st.tags.map(t => "• " + esc(t.tip.replace("{map}", mapInfo(t.map).name)).replace(/^(.*)$/, "$1")).join("<br>");
  const first = st.tags[0], rest = st.tags.length - 1;
  return `<div class="sty-bar">${g}<div class="sty"><span class="sty-pill ${first.tone}">${esc(first.label)}</span>${rest ? `<span class="sty-more">+${rest}</span>` : ""}
    <div class="sty-tip"><b>${esc(st.head || "")}</b><br>${tip}</div></div></div>`;
}
// Whip's own S~D grade over the recent matches (not the Tracker Score)
function gradeBadge(s, n) {
  return `<div class="grade g${s.grade}"><span>${s.grade}</span>
    <div class="sty-tip"><b>Whip 등급 ${s.grade} · ${s.value}/1000</b><br>최근 ${n}경기 기준<br>승률 ${s.win}% · KAST ${s.kast}% · ACS ${s.acs} · 라운드당 피해 차이 ${s.dd > 0 ? "+" : ""}${s.dd}</div></div>`;
}
function styleRow(st) {
  return `<div class="sty-row"><div class="sty-head">${esc(st.head || "")}</div>${st.tags.map(t =>
    `<div class="sty-line ${t.tone}"><span class="sty-pill ${t.tone}">${esc(t.label)}</span><span>${esc(t.tip.replace("{map}", mapInfo(t.map).name))}</span></div>`).join("")}</div>`;
}
const styleCache = {};
function wantStyle(puuid, queue) {
  const k = puuid + "|" + (queue || "");
  if (styleCache[k] !== undefined) return styleCache[k];
  styleCache[k] = null;
  api("/api/val/style/" + puuid + (queue ? "?queue=" + encodeURIComponent(queue) : "")).then(r => { styleCache[k] = r; liveSig = ""; renderers.live(true); }).catch(() => { delete styleCache[k]; });
  return null;
}

function lobbyCard(m) {
  const t = tierInfo(m.tier), pk = tierInfo(m.peak);
  const art = m.card ? `https://media.valorant-api.com/playercards/${m.card}/largeart.png` : "";
  const [gn, tag] = (m.name || "").split("#");
  const rc = wantRecent(m.puuid, window.__lobbyQueue);
  const me = m.puuid === status.puuid;
  return `<div class="lcard ${me ? "me" : ""}" onclick='openProfile(${JSON.stringify(m.puuid)})' title="눌러서 전적 보기">
    <div class="lart" style="background-image:url('${art}')">${me ? `<span class="me-pill">나</span>` : ""}
      ${m.owner ? `<span class="owner-pill">파티장</span>` : ""}
      ${t.icon ? `<img class="emblem" src="${t.icon}" alt="">` : ""}
      <div class="lname"><b>${esc(gn || "…")}</b><small>#${esc(tag || "")}</small></div><div class="llv">레벨 ${m.level || "-"}</div></div>
    <div class="lbody">
      ${rc ? styleTags(wantStyle(m.puuid, window.__lobbyQueue)) : ""}
      <div class="lr-cur">${t.icon ? `<img src="${t.icon}">` : ""}<div><small>현재 티어</small><b style="color:${t.color}">${esc(t.name)}</b></div>
        <div class="rrv"><b>${m.tier ? m.rr : "-"}</b><small>RR</small></div>
        <div class="rrbar"><i style="width:${Math.min(100, m.rr || 0)}%;background:${t.color}"></i></div></div>
      <div class="lr-peak"><small>최고 티어</small>${pk.icon ? `<img src="${pk.icon}">` : ""}<b style="color:${pk.color}">${esc(pk.name)}</b>
        <span>${esc(actLabel(m.peakAct))}</span></div>
      <div class="lr-recent"><small>최근 ${window.__lobbyQueue && QUEUES[window.__lobbyQueue] ? esc(QUEUES[window.__lobbyQueue]) + " " : ""}5경기</small><div class="row5">
        ${rc ? rc.games.map(g => `<img class="${g.won === true ? "w" : g.won === false ? "l" : "d"}" src="${agentImg(g.agent)}">`).join("")
          : `<span class="sub">불러오는 중…</span>`}
        ${rc ? `<span class="wl">${rc.wins}W · ${rc.losses}L</span>` : ""}</div></div>
      <div class="lstats"><div><b>${rc ? rc.hs + "%" : "-"}</b><small>HS</small></div><div><b>${rc ? rc.winRate + "%" : "-"}</b><small>WIN</small></div>
        <div><b>${rc ? rc.kd.toFixed(2) : "-"}</b><small>K/D</small></div><div><b>${m.level || "-"}</b><small>LVL</small></div></div>
    </div>
  </div>`;
}

function gameStartPanel(p) {
  const searching = p.state === "MATCHMAKING";
  const qs = p.queues.length ? p.queues : [p.queue];
  return `<section class="gs">
    <div class="gs-head"><span class="gem"></span><h2>게임 시작</h2><span class="line"></span><span class="count">${p.members.length} 명의 파티원</span></div>
    <div class="gs-modes">${qs.map(q => `<button class="${q === p.queue ? "on" : ""}" ${searching || !p.owner ? "disabled" : ""}
      onclick="setQueue('${q}')">${esc(QUEUES[q] ?? q)}</button>`).join("")}</div>
    ${searching ? `<div class="gs-search"><i></i>매칭 중… ${esc(QUEUES[p.queue] ?? p.queue)}</div>` : ""}
    <div class="gs-actions">
      ${searching ? `<button class="btn" onclick="queue('leave')">${IC.stop} 검색 취소</button>`
        : `<button class="btn primary" ${p.owner ? "" : "disabled"} onclick="queue('join')">${IC.play} 검색 시작</button>`}
      <button class="btn ${p.ready ? "ok" : ""}" onclick="partyAct('ready', ${!p.ready})">${IC.check} ${p.ready ? "준비 완료" : "준비 안 됨"}</button>
      <button class="btn" ${p.owner ? "" : "disabled"} onclick="partyAct('access', ${!p.open})">${p.open ? `${IC.unlock} 파티 닫기` : `${IC.lock} 파티 열기`}</button>
    </div>
    ${p.owner ? "" : `<p class="sub">모드 변경과 검색 시작은 파티장만 할 수 있어요.</p>`}
  </section>`;
}
async function partyAct(action, value) {
  try { await api("/api/val/queue", { action, value }); liveSig = ""; renderers.live(true); }
  catch (e) { toast("실패: " + e.message); }
}

function menusView(p) {
  window.__lobbyQueue = p && p.queue;
  if (!p) return `<div class="empty"><b>로비</b>파티 정보를 불러오는 중…</div>`;
  return `<div class="lobby-head"><span class="diamond"></span><h2>내 로비</h2><span class="line"></span><span class="count">${p.members.length}명</span></div>
    <div class="lcards">${p.members.map(lobbyCard).join("")}</div>
    ${gameStartPanel(p)}`;
}

// ---------------------------------------------------------------- VALORANT preset tab (instalock lives here, apart from the lobby)
renderers.valpreset = async () => {
  const el = $("#tab-valpreset");
  try { lobbyCfg = await api("/api/config"); } catch { }
  if (!ownedAgents) { try { ownedAgents = (await api("/api/val/agents")).owned; } catch { } }
  el.innerHTML = `<div class="lobby-head"><span class="diamond"></span><h2>프리셋</h2><span class="line"></span></div>${instalockPanel()}`;
};

async function ilSave(patch, msg) {
  try { lobbyCfg = await api("/api/config", { instalock: patch }); if (msg) toast(msg); liveSig = ""; renderers.live(true); if (tab === "valpreset") renderers.valpreset(true); }
  catch (e) { toast("실패: " + e.message); }
}
function ilPick(id) {
  const il = lobbyCfg?.instalock || {};
  if (id === "random") return ilSave({ random: true });
  const rest = (il.favorites || []).filter(x => x !== id);       // fallbacks if the pick is taken
  ilSave({ random: false, agents: [id, ...rest] });
}
function ilFav(id) {
  const il = lobbyCfg?.instalock || {};
  const favs = il.favorites || [];
  const next = favs.includes(id) ? favs.filter(x => x !== id) : [...favs, id].slice(0, 8);
  const sel = (il.agents || [])[0];
  ilSave({ favorites: next, ...(sel && !il.random ? { agents: [sel, ...next.filter(x => x !== sel)] } : {}) });
}
function ilToggle(on) {
  const il = lobbyCfg?.instalock || {};
  if (!on) return ilSave({ enabled: false }, "인스타락을 껐어요");
  if (!il.acknowledged) return ilConfirm();
  ilEnable();
}
function ilEnable(extra = {}) {
  const il = lobbyCfg?.instalock || {};
  const sel = il.random ? "랜덤 요원" : D.agents[(il.agents || [])[0]]?.name;
  ilSave({ enabled: true, ...extra }).then(() => {
    const d = extra.delay ?? il.delay ?? 0;
    notify("자동 선택 활성화됨", `탭을 닫아도 동작해요. 다음 매치에서 ${d ? d + "초 후 " : ""}${sel}${/[가-힣]$/.test(sel || "") && (sel.charCodeAt(sel.length - 1) - 0xAC00) % 28 ? "이" : "가"} 확정돼요.`);
  });
}
function ilConfirm() {
  const il = lobbyCfg?.instalock || {};
  const fast = (+il.delay || 0) < 3;
  modal(`<div class="confirm">
    <div class="cf-head"><div class="cf-icon">${IC.bolt}</div><div><span class="cf-tag">${IC.warn} INSTALOCK</span><h3>요원 자동 선택 사용 전 안내</h3></div></div>
    <div class="cf-list">
      <div><i class="g">${IC.clock}</i><span>현재 대기 시간은 <b>${+il.delay || 0}초</b>예요. 요원 선택이 시작되고 이만큼 기다린 뒤 확정해요.</span></div>
      <div><i class="r">${IC.bolt}</i><span>요원 선택이 시작되자마자(1초 안에) 확정하면 사람이 누른 것으로 보기 어려워서, 자동화로 판단돼 제재받을 가능성이 커져요.</span></div>
      <div><i class="y">${IC.warn}</i><span>인스타락은 라이엇 약관상 허용되지 않는 자동화예요. 제재 위험이 없다고 보장할 수 없고, 사용 책임은 본인에게 있어요.</span></div>
    </div>
    ${fast ? `<label class="cf-check"><input type="checkbox" id="cf-delay" checked><span>권장 대기 시간 <b>11초</b>로 설정하기</span></label>` : ""}
    <label class="cf-check"><input type="checkbox" id="cf-ok" onchange="document.getElementById('cf-go').disabled=!this.checked"><span><b>위 내용을 확인했으며 계속합니다</b></span></label>
    <div class="cf-actions"><button class="btn" data-close>취소</button>
      <button class="btn primary" id="cf-go" disabled onclick="ilConfirmGo()">${IC.check} 계속하기</button></div></div>`);
}
function ilConfirmGo() {
  const extra = { acknowledged: true };
  if (document.getElementById("cf-delay")?.checked) extra.delay = 11;
  $("#modal").classList.add("hidden");
  ilEnable(extra);
}
function notify(title, body) {
  let n = $("#notify");
  if (!n) { n = document.createElement("div"); n.id = "notify"; document.body.appendChild(n); }
  n.innerHTML = `<i>${IC.check}</i><div><b>${esc(title)}</b><p>${esc(body)}</p></div><button onclick="this.parentElement.classList.remove('show')">${IC.x}</button>`;
  n.classList.add("show");
  clearTimeout(notify.h); notify.h = setTimeout(() => n.classList.remove("show"), 6000);
}
async function openLastMatch() {
  try { const ms = await api("/api/val/last"); if (ms?.id) openMatch(ms.id); else toast("지난 매치가 없어요"); }
  catch (e) { toast("실패: " + e.message); }
}
async function queue(action) { try { await api("/api/val/queue", { action }); liveSig = ""; renderers.live(); } catch (e) { toast("실패: " + e.message); } }
async function setQueue(q) { try { await api("/api/val/queue", { action: "set", queue: q }); toast("모드 변경"); } catch (e) { toast("실패: " + e.message); } }

// ---------------------------------------------------------------- history / analysis
renderers.history = async force => {
  const el = $("#tab-history");
  if (!status.riot) { el.innerHTML = notRiot(); return; }
  if (!force && el.dataset.loaded) return;
  el.innerHTML = `<div class="empty">최근 매치를 불러오는 중…</div>`;
  try {
    const ms = await api("/api/val/history");
    el.dataset.loaded = 1;
    el.innerHTML = `<h2>최근 경쟁전</h2><p class="sub">매치를 누르면 상세 분석이 열려요.</p><div class="matches">${ms.map(matchRow).join("") || `<div class="empty">기록이 없어요</div>`}</div>`;
  } catch (e) { el.innerHTML = errBox(e); }
};
function matchRow(m) {
  const res = m.won === true ? "win" : m.won === false ? "loss" : "";
  const rr = m.comp?.rr;
  return `<div class="match ${res}" style="--mapimg:url('${mapInfo(m.map).icon || mapInfo(m.map).splash || ""}')" onclick="openMatch('${m.id}')"><div class="bar"></div><img src="${agentImg(m.agent)}" alt="">
    <div><div class="res">${m.place ? `${m.players}명 중 ${m.place}위` : `${m.won === true ? "승리" : m.won === false ? "패배" : "무승부"} ${m.score[0] ?? ""}${m.score[1] != null ? " : " + m.score[1] : ""}`}</div>
      <div class="sub">${esc(mapInfo(m.map).name)} · ${esc(QUEUES[m.queue] ?? m.queue)}</div></div>
    <div><b>${m.kills}/${m.deaths}/${m.assists}</b><div class="sub">K/D/A</div></div>
    <div><b>${m.acs}</b><div class="sub">ACS</div></div>
    <div class="sub">${new Date(m.start).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" })}<br>${dur(m.length / 1000)}</div>
    <div>${rr != null ? `<b class="rr ${rr >= 0 ? "up" : "down"}">${rr >= 0 ? "+" : ""}${rr} RR</b>` : ""}</div></div>`;
}
const GRADE = v => v >= 30 ? "S" : v >= 10 ? "A" : v >= -10 ? "B" : v >= -25 ? "C" : "D";
const GRADE_COL = { S: "#f2c14e", A: "#9be15d", B: "#7c8cff", C: "#b0b6c6", D: "#ff7a7a" };
const signed = (v, d = 0) => (v >= 0 ? "+" : "") + Number(v).toFixed(d);
const deltaChip = (v, d = 0) => v == null || isNaN(v) ? "" : `<span class="dchip ${v >= 0 ? "up" : "down"}">${signed(v, d)}</span>`;

async function openMatch(id, as) {
  modal(`<div class="empty">분석 중…</div>`, "wide");
  try { modal(analysisView(await api("/api/val/match/" + id + (as ? "?as=" + as : ""))), "wide"); }
  catch (e) { modal(errBox(e)); }
}

function analysisView(a, inline) {
  const me = a.players.find(p => p.puuid === a.me) || {};
  const myTeam = me.team;
  const team = id => a.teams.find(x => x.teamId === id) || {};
  const other = a.teams.find(x => x.teamId !== myTeam) || {};
  const ffa = a.teams.length !== 2;
  const won = ffa ? null : team(myTeam).won;
  const ag = D.agents[me.agent] || {};
  const m = mapInfo(a.map);
  const g = GRADE(me.vsLobby);
  const L = a.lobby || {};
  const resCls = won === null ? "draw" : won ? "win" : "loss";
  const when = new Date(a.start).toLocaleString("ko-KR", { weekday: "short", hour: "numeric", minute: "2-digit" });

  // lobby distribution: x by ACS vs lobby, allies above the line, enemies below
  const maxDev = Math.max(30, ...a.players.map(p => Math.abs(p.vsLobby)));
  const xOf = p => 4 + 92 * (0.5 + p.vsLobby / maxDev / 2);
  const place = (list, dir) => {
    const rows = [];
    return list.sort((x, y) => xOf(x) - xOf(y)).map(p => {
      const x = xOf(p);
      let row = 0;
      while ((rows[row] ?? -99) > x - 6) row++;
      rows[row] = x;
      const isMe = p.puuid === a.me;
      const y = dir * (isMe ? 30 : 28 + row * 40);
      return `<img class="dot ${p.team === myTeam ? "ally" : "enemy"} ${isMe ? "me" : ""}" src="${agentImg(p.agent)}"
        style="left:${x}%;top:calc(50% + ${y}px)" title="${esc(p.name)} · ACS ${p.acs} (${signed(p.vsLobby)}%)">`;
    }).join("");
  };
  const allies = a.players.filter(p => p.team === myTeam && p.puuid !== a.me);
  const enemies = a.players.filter(p => p.team !== myTeam);

  const tile = (label, value, d, sub) => `<div class="stat"><div class="lbl">${label}</div>
    <div class="val">${value} ${d ?? ""}</div>${sub ? `<div class="subv">${sub}</div>` : ""}</div>`;
  const mk = me.multi || {};
  const bar = (label, [w, n]) => `<div class="wbar"><span>${label}</span><div class="track"><i style="width:${n ? 100 * w / n : 0}%"></i></div><b>${w}/${n}</b></div>`;
  const HL_ICON = { mvp: IC.crown, ace: IC.spark, "4k": IC.spark, clutch: IC.diamond, fk: IC.arrow };

  const scoreTable = tid => {
    const rows = a.players.filter(p => p.team === tid).sort((x, y) => y.acs - x.acs);
    return `<div class="sb-head"><b class="${tid === myTeam ? "ally" : "enemy"}">${ffa ? "플레이어" : tid === myTeam ? "우리 팀" : "상대 팀"}</b>
      ${ffa ? "" : `<span class="big-n">${team(tid).roundsWon ?? ""}</span>`}</div>
      <table class="sb"><tr><th>플레이어</th><th>등급</th><th>ACS</th><th>K / D / A</th><th>+/−</th><th>ADR</th><th>HS%</th><th>KAST</th><th>FK</th><th>FD</th></tr>
      ${rows.map(p => { const pg = GRADE(p.vsLobby); return `<tr class="${p.puuid === a.me ? "me" : ""}"><td><img src="${agentImg(p.agent)}">${tierInfo(p.tier).icon && p.tier ? `<img class="sb-rank" src="${tierInfo(p.tier).icon}" title="${esc(tierInfo(p.tier).name)}">` : `<span class="sb-rank none"></span>`}${esc(p.name)}
          ${p.puuid === a.me ? `<span class="mini me">나</span>` : ""}${p.matchMvp ? `<span class="mini mvp">MVP</span>` : p.teamMvp && !ffa ? `<span class="mini tmvp">TEAM MVP</span>` : ""}</td>
        <td><span class="gchip" style="--g:${GRADE_COL[pg]}">${pg}</span> <span class="sub">${signed(p.vsLobby)}%</span></td>
        <td><b>${p.acs}</b></td><td>${p.kills} / ${p.deaths} / ${p.assists}</td>
        <td class="${p.kills - p.deaths >= 0 ? "up" : "down"}">${signed(p.kills - p.deaths)}</td>
        <td>${p.adr}</td><td>${p.hs}%</td><td>${p.kast}%</td><td>${p.fk}</td><td>${p.fd}</td></tr>`; }).join("")}</table>`;
  };
  const teamIds = ffa ? [myTeam] : [myTeam, other.teamId];

  return `<div class="an">
    <section class="an-hero ${resCls}" style="--map:url('${m.splash}')">
      <div class="an-left">
        <div class="eyebrow"><i></i>매치 분석 · ${esc(m.name)}</div>
        <div class="result">${ffa ? `${a.players.length}명 중 ${me.place}위` : won ? "승리" : "패배"}</div>
        ${ffa ? `<div class="score"><b>${me.kills}</b><span>킬</span></div>` :
          `<div class="score"><b class="${won ? "w" : ""}">${team(myTeam).roundsWon}</b><span>:</span><b class="${won ? "" : "l"}">${other.roundsWon}</b></div>`}
        <div class="chips"><span>${esc(QUEUES[a.queue] ?? a.queue)}</span><span>${Math.round(a.length / 60000)}분</span>
          <span>${a.rounds.length}라운드</span><span>${esc(when)}</span></div>
      </div>
      <div class="an-right">
        <div class="pname">${esc(me.name)} ${me.matchMvp ? `<span class="mvp-badge">${IC.crown} 매치 MVP</span>` : me.teamMvp && !ffa ? `<span class="mvp-badge">팀 MVP</span>` : ""}</div>
        <div class="prole">${esc(ag.name || "")}${ag.role ? " · " + esc(ag.role) : ""}</div>
        <div class="kda"><b>${me.kills}</b><i>/</i><b>${me.deaths}</b><i>/</i><b>${me.assists}</b><span class="acs">ACS ${me.acs}</span></div>
      </div>
      ${ag.portrait ? `<img class="portrait" src="${ag.portrait}" alt="">` : ""}
      <div class="hero-actions">${inline ? `<button class="btn ghost" onclick="closePost()">${IC.back} 로비로 돌아가기</button>` : `<button class="btn ghost" data-close>${IC.back} 닫기</button>`}</div>
    </section>

    <div class="an-grid">
      <section class="card">
        <div class="card-head"><span>내 퍼포먼스</span><span>색 표시: 이 매치 로비 평균과 비교</span></div>
        <div class="perf">
          <div class="ring" style="--g:${GRADE_COL[g]}"><b>${g}</b><small>${signed(me.vsLobby)} %</small></div>
          <div><h3 class="perf-title">로비 평균보다 ${Math.abs(me.vsLobby)}% ${me.vsLobby >= 0 ? "높음" : "낮음"}</h3>
            <div class="perf-sub">매치 ${a.players.length}명 중 ${me.place}위</div>
            <div class="perf-note">등급은 내 ACS를 이 매치의 다른 플레이어와 비교한 결과예요.</div></div>
        </div>
        <div class="dist"><div class="axis"></div><div class="mid"><span>로비 평균</span></div>
          ${place(allies, -1)}${place(enemies, 1)}${place([me], -1)}</div>
        <div class="legend"><span><i class="ally"></i>우리 팀</span><span><i class="enemy"></i>상대 팀</span><span><i class="me"></i>나</span></div>
        <div class="stats">
          ${tile("K / D / A", `${me.kills}/${me.deaths}/${me.assists}`, "", `K/D ${me.kd?.toFixed(2)} ${deltaChip(me.kd - L.kd, 2)}`)}
          ${tile("ACS", me.acs, deltaChip(me.acs - L.acs))}
          ${tile("ADR", me.adr, deltaChip(me.adr - L.adr))}
          ${tile("HS%", me.hs.toFixed(1) + "%", deltaChip(me.hs - L.hs, 1))}
          ${tile("KAST", me.kast + "%", deltaChip(me.kast - L.kast))}
          ${tile("FIRST KILLS", me.fk, "", `퍼스트 데스 ${me.fd}`)}
          ${tile("MULTIKILLS", (mk[3] || 0) + (mk[4] || 0) + (mk[5] || 0), "", `3K ${mk[3] || 0} · 4K ${mk[4] || 0} · ACE ${mk[5] || 0}`)}
          ${tile("ECON", me.econ || "—", "", "1000 크레드당 피해량")}
        </div>
      </section>

      <section class="card">
        <div class="card-head"><span>하이라이트</span></div>
        <div class="hls">${(a.highlights || []).map(h => `<div class="hl ${h.kind}"><i>${HL_ICON[h.kind] || "•"}</i>${esc(h.text)}</div>`).join("")
          || `<div class="sub">이번엔 눈에 띄는 순간이 없네요 – 다음 경기에서!</div>`}</div>
        ${a.sides ? `<div class="card-sub">공수별 승리 라운드 (우리 팀)</div>${bar("공격", a.sides.attack)}${bar("수비", a.sides.defense)}` : ""}
        ${a.buys ? `<div class="card-sub">구매 유형별 승리 라운드 (우리 팀)</div>${Object.entries(a.buys).filter(([, v]) => v[1]).map(([k, v]) => bar(k, v)).join("")}` : ""}
      </section>
    </div>

    ${ffa ? "" : flowSection(a, myTeam)}

    <section class="card"><div class="card-head"><span>점수판</span></div>${teamIds.map(scoreTable).join("")}</section>
  </div>`;
}

// ---------------------------------------------------------------- store
renderers.store = async force => {
  const el = $("#tab-store");
  if (!status.riot) { el.innerHTML = notRiot(); return; }
  if (!force && el.dataset.loaded) return;
  el.innerHTML = `<div class="empty">상점을 불러오는 중…</div>`;
  try {
    const [s] = await Promise.all([api("/api/val/store"), loadStoreExtras()]);
    el.dataset.loaded = 1;
    el.innerHTML = storeView(s);
  } catch (e) { el.innerHTML = errBox(e); }
};

// cards, sprays, buddies for bundle contents (loaded once, only when the shop opens)
async function loadStoreExtras() {
  if (D.extras) return;
  const V = "https://valorant-api.com/v1";
  const get = u => fetch(u).then(r => r.json()).then(j => j.data).catch(() => []);
  const [cards, sprays, buddies] = await Promise.all([get(`${V}/playercards?language=ko-KR`), get(`${V}/sprays?language=ko-KR`), get(`${V}/buddies?language=ko-KR`)]);
  D.extras = {};
  for (const c of cards) D.extras[c.uuid] = { name: c.displayName, icon: c.largeArt || c.displayIcon, kind: "card" };
  for (const s of sprays) D.extras[s.uuid] = { name: s.displayName, icon: s.fullTransparentIcon || s.displayIcon, kind: "spray" };
  for (const b of buddies) for (const l of b.levels || []) D.extras[l.uuid] = { name: b.displayName, icon: l.displayIcon || b.displayIcon, kind: "buddy" };
}

const hm = s => { s = Math.max(0, Math.floor(s || 0)); return `${Math.floor(s / 3600)}시간 ${Math.floor(s % 3600 / 60)}분`; };
const vpIcon = () => D.cur?.["85ad13f7-3d1b-5128-9eb2-7cd8ee0b5741"] ? `<img class="vp" src="${D.cur["85ad13f7-3d1b-5128-9eb2-7cd8ee0b5741"]}">` : "VP ";

function storeView(s) {
  const C = D.cur || {};
  const wallet = [["85ad13f7-3d1b-5128-9eb2-7cd8ee0b5741", s.wallet.vp, "VALORANT POINTS"],
    ["85ca954a-41f2-ce94-9b45-8ca3dd39a00d", s.wallet.kc, "KINGDOM CREDITS"], ["e59aa87c-4cbf-517a-5983-6e81511be9b7", s.wallet.rad, "RADIANITE POINTS"]];
  const itemOf = id => D.skinByLevel[id] || D.skin[id] || D.extras?.[id] || { name: "아이템", icon: "" };
  const tierOf = it => D.ctiers?.[it.tier] || null;

  const bundle = b => {
    const info = D.bundles[b.id] || {};
    const pct = b.base > b.total ? Math.round(100 * (1 - b.total / b.base)) : 0;
    return `<div class="sh-bundle" style="--img:url('${info.img || ""}')">
        <div><h2>${esc((info.name || "번들").toUpperCase())}</h2>
          <div class="sh-meta">${b.items.length}개 아이템 · <b>${hm(b.left)}</b> 남음</div>
          ${pct ? `<span class="sh-off">${pct}% 할인</span>` : ""}</div>
        <div class="sh-total">${b.base > b.total ? `<s>${fmt(b.base)}</s>` : ""}<div>${vpIcon()}${fmt(b.total)}</div></div></div>
      <div class="sh-bitems">${b.items.map(i => {
        const it = itemOf(i.id);
        return `<div class="sh-bitem ${it.kind || ""}"><div class="img"><img src="${it.icon || ""}" alt="" onerror="this.replaceWith(Object.assign(document.createElement('span'),{className:'noimg',textContent:'✕'}))"></div>
          <div class="nm">${esc(it.name)}${i.amount > 1 ? ` ×${i.amount}` : ""}</div>
          <div class="pr">${i.cost ? fmt(i.cost) : `<span>포함</span>`}</div></div>`;
      }).join("")}</div>`;
  };
  const skinCard = (id, cost, base, pct, night) => {
    const it = itemOf(id), t = tierOf(it);
    return `<div class="sh-card ${night ? "night" : ""}" style="--tc:${t?.color || "#8a90a2"}">
      ${t?.icon ? `<img class="tier" src="${t.icon}" alt="">` : ""}${pct ? `<span class="sh-pct">−${pct}%</span>` : ""}
      <div class="img"><img src="${it.icon || ""}" alt="" onerror="this.replaceWith(Object.assign(document.createElement('span'),{className:'noimg',textContent:'✕'}))"></div>
      <div class="nm">${esc(it.name)}</div>
      <div class="pr">${vpIcon()}<b>${fmt(cost)}</b>${base && base !== cost ? `<s>${fmt(base)}</s>` : ""}</div></div>`;
  };

  return `<div class="sh">
    <div class="sh-top"><div><div class="sh-eyebrow">VALORANT</div><h1>상점</h1></div>
      <div class="sh-wallet">${wallet.map(([id, v, l]) => `<div>${C[id] ? `<img src="${C[id]}">` : ""}<span><b>${fmt(v)}</b><small>${l}</small></span></div>`).join("")}</div></div>
    ${s.bundles.length ? `<div class="sh-sec"><span>번들</span></div>${s.bundles.map(bundle).join("")}` : ""}
    <div class="sh-sec"><span>오늘의 상점</span></div>
    <div class="sh-tools"><span class="sh-timer">${IC.clock} 오늘의 상점 갱신까지 <b>${hm(s.dailyLeft)}</b></span>
      <button class="btn" onclick="renderers.store(true)">${IC.refresh} 새로고침</button></div>
    <div class="sh-daily">${s.daily.map(o => skinCard(o.id, o.cost)).join("")}</div>
    ${s.night.length ? `<div class="sh-sec"><span>야시장</span><em>남은 시간 ${hm(s.nightLeft)}</em></div>
      <div class="sh-night">${s.night.map(o => skinCard(o.id, o.cost, o.base, o.pct, true)).join("")}</div>` : ""}
  </div>`;
}

// ---------------------------------------------------------------- skins / presets
// same arrangement as the in-game collection screen: [column title, weapon names]
const GUN_COLUMNS = [
  [["보조 무기", ["클래식", "쇼티", "프렌지", "고스트", "밴딧", "셰리프"]]],
  [["기관단총", ["스팅어", "스펙터"]], ["산탄총", ["버키", "저지"]], ["근접 무기", ["근접 무기"]]],
  [["소총", ["불독", "가디언", "워든", "팬텀", "밴달"]]],
  [["저격소총", ["마샬", "아웃로", "오퍼레이터"]], ["기관총", ["아레스", "오딘"]]],
];
let LO = null, COL = null, pickState = null;
const cardArt = (id, size) => `https://media.valorant-api.com/playercards/${id}/${size}.png`;

function gunTile(name) {
  const [id, w] = Object.entries(D.weapons).find(([, w]) => w.name === name) || [];
  const g = id && (LO.Guns || []).find(g => g.ID === id);
  if (!g) return "";
  const sk = D.skinByChroma[g.ChromaID] || D.skin[g.SkinID] || {};
  return `<button class="gtile" onclick="openSkins('${id}')" title="${esc(sk.name || "")}">
    <img src="${sk.icon || w.icon || ""}" alt=""><span class="w">${esc(w.name)}</span><span class="s">${esc(sk.name || "기본")}</span></button>`;
}

function collectionView() {
  const id = LO.Identity || {};
  return `<div class="coll">${GUN_COLUMNS.map(col => `<div class="gcol">${col.map(([title, names]) =>
      `<h3>${title}</h3>${names.map(gunTile).join("")}`).join("")}</div>`).join("")}
    <div class="gcol cardcol"><h3>플레이어 카드</h3>
      <button class="pcardbig" onclick="openCards()">
        ${id.HideAccountLevel || !id.AccountLevel ? "" : `<em>${id.AccountLevel}</em>`}
        <img src="${cardArt(id.PlayerCardID, "largeart")}" alt="장착 중인 플레이어 카드">
        <span>${esc(COL?.name || "")}</span></button>
      <h3>표현</h3>${wheelView()}</div></div>`;
}

renderers.skins = async force => {
  const el = $("#tab-skins");
  if (!status.riot) { el.innerHTML = notRiot(); return; }
  if (!force && el.dataset.loaded) return;
  el.innerHTML = `<div class="empty">로드아웃을 불러오는 중…</div>`;
  try {
    const [lo, ps, col] = await Promise.all([api("/api/val/loadout"), api("/api/val/presets"), api("/api/val/collection"), loadExpressions()]);
    LO = lo; COL = col; presetNames = ps;
    el.dataset.loaded = 1;
    el.innerHTML = `<div class="collbar"><h2 title="총, 플레이어 카드, 표현을 누르면 바꿀 수 있어요">현재 로드아웃</h2>
        <div class="presets">${ps.map((n, i) => `<span class="preset">${esc(n)}
          <button class="btn" onclick="presetAct('apply',${i})">적용</button><button class="btn danger" title="삭제" onclick="presetAct('delete',${i})">${IC.x}</button></span>`).join("") || `<span class="sub">저장된 프리셋이 없어요</span>`}</div>
        <input id="pname" placeholder="프리셋 이름"><button class="btn primary" onclick="presetAct('save')">현재 로드아웃 저장</button></div>
      <div id="coll">${collectionView()}</div>`;
    fitCollection();
  } catch (e) { el.innerHTML = errBox(e); }
};

// fill exactly the rest of the window, so nothing needs scrolling (very small windows still scroll)
function fitCollection() {
  const box = $("#coll");
  if (!box || !box.offsetParent) return;
  const top = box.getBoundingClientRect().top + scrollY;
  box.style.height = Math.max(520, innerHeight - top - 14) + "px";
  const over = document.documentElement.scrollHeight - innerHeight;       // page padding below the box
  if (over > 0) box.style.height = Math.max(520, box.offsetHeight - over) + "px";
}
addEventListener("resize", fitCollection);

// ---- expression wheel (sprays and flex), slots clockwise from the top
const EXPR = { spray: {}, flex: {} };
const EXPR_TYPE = { "d5f120f8-ff8c-4aac-92ea-f2b5acbe9475": "spray", "03a572de-4234-31ed-d344-ababa488f981": "flex" };
let exprLoaded = false;
async function loadExpressions() {
  if (exprLoaded) return;
  const get = u => fetch("https://valorant-api.com/v1/" + u + "?language=ko-KR", { signal: AbortSignal.timeout(15000) }).then(r => r.json()).then(j => j.data).catch(() => []);
  const [sprays, flex] = await Promise.all([get("sprays"), get("flex")]);
  for (const x of sprays) EXPR.spray[x.uuid] = { name: x.displayName, icon: x.fullTransparentIcon || x.displayIcon };
  for (const x of flex) EXPR.flex[x.uuid] = { name: x.displayName, icon: x.displayIcon };
  exprLoaded = sprays.length > 0 && flex.length > 0;
}
function wheelView() {
  const at = ["top", "right", "bottom", "left"];
  return `<div class="wheel">${(LO.ActiveExpressions || []).slice(0, 4).map((e, i) => {
    const kind = EXPR_TYPE[e.TypeID] || "spray", item = EXPR[kind][e.AssetID] || {};
    return `<button class="slot ${at[i]}" onclick="openExpr(${i})" title="${esc(item.name || "")}">${item.icon ? `<img src="${item.icon}" alt="">` : "+"}</button>`;
  }).join("")}<i></i></div>`;
}
function openExpr(slot) {
  pickState = { slot };
  const cur = LO.ActiveExpressions[slot];
  const group = (kind, title) => {
    const worn = (LO.ActiveExpressions || []).filter(e => EXPR_TYPE[e.TypeID] === kind).map(e => e.AssetID);
    const ids = [...new Set([...worn, ...(COL[kind === "spray" ? "sprays" : "flex"] || [])])].filter(id => EXPR[kind][id]);
    return `<h3>${title} ${ids.length}개</h3><div class="egrid">${ids.map(id => `<button class="gtile ${cur.AssetID === id && EXPR_TYPE[cur.TypeID] === kind ? "on" : ""}" onclick="equip({slot:${slot},kind:'${kind}',asset:'${id}'})">
      <img loading="lazy" src="${EXPR[kind][id].icon || ""}" alt=""><span class="s">${esc(EXPR[kind][id].name)}</span></button>`).join("")}</div>`;
  };
  pickShell(["위", "오른쪽", "아래", "왼쪽"][slot] + " 칸의 표현", group("flex", "플렉스") + group("spray", "스프레이"));
}

// ---- picker window
function ownedSkins(weaponId) {
  const w = D.weapons[weaponId], have = new Set(COL.levels);
  return w.skins.filter(s => s.uuid === w.def || s.levels.some(l => have.has(l)))
    .sort((a, b) => (b.uuid === w.def) - (a.uuid === w.def) || a.name.localeCompare(b.name, "ko"));
}
function pickShell(title, body) {
  let el = $("#picker");
  if (!el) {
    el = document.createElement("div"); el.id = "picker"; document.body.appendChild(el);
    el.onclick = e => { if (e.target === el) closePicker(); };
    addEventListener("keydown", e => { if (e.key === "Escape") closePicker(); });
  }
  el.innerHTML = `<div class="pick"><div class="pick-head"><h2>${esc(title)}</h2><button class="btn" onclick="closePicker()">닫기 ${IC.x}</button></div><div class="pick-body">${body}</div></div>`;
  el.classList.add("on");
}
function closePicker() { $("#picker")?.classList.remove("on"); pickState = null; }

function openSkins(weaponId) {
  pickState = { weaponId };
  const g = LO.Guns.find(g => g.ID === weaponId), list = ownedSkins(weaponId);
  const cur = list.find(s => s.uuid === g.SkinID);
  const have = new Set(COL.chromas);
  // the first colour comes with the skin; the others have to be unlocked
  const chromas = cur ? cur.chromas.filter((c, i) => i === 0 || have.has(c.uuid)) : [];
  pickShell(D.weapons[weaponId].name + " 스킨", `${chromas.length > 1 ? `<div class="chromas">${chromas.map(c =>
      `<button class="chroma ${c.uuid === g.ChromaID ? "on" : ""}" title="${esc(c.name)}" onclick="equipSkin('${cur.uuid}','${c.uuid}')">${c.swatch ? `<img src="${c.swatch}" alt="">` : esc(c.name)}</button>`).join("")}</div>` : ""}
    <div class="pgrid">${list.map(s => `<button class="gtile ${s.uuid === g.SkinID ? "on" : ""}" onclick="equipSkin('${s.uuid}')">
      <img loading="lazy" src="${s.icon || ""}" alt=""><span class="s">${esc(s.name)}</span></button>`).join("")}</div>`);
}

function openCards() {
  pickState = { cards: true };
  const cur = LO.Identity?.PlayerCardID;
  pickShell("플레이어 카드", `<div class="cgrid">${[...new Set([cur, ...COL.cards])].map(c =>
    `<button class="ctile ${c === cur ? "on" : ""}" onclick="equip({card:'${c}'})"><img loading="lazy" src="${cardArt(c, "largeart")}" alt=""></button>`).join("")}</div>`);
}

function equipSkin(skinId, chromaId) {
  const weaponId = pickState.weaponId;
  const s = D.weapons[weaponId].skins.find(s => s.uuid === skinId);
  const have = new Set(COL.levels);
  const level = [...s.levels].reverse().find(l => have.has(l)) || s.levels[0];   // highest level you own
  equip({ gun: weaponId, skin: s.uuid, level, chroma: chromaId || s.chromas[0].uuid });
}

let equipping = false;
async function equip(body) {
  if (equipping) return;
  equipping = true;
  try {
    LO = await api("/api/val/equip", body);
    const scroll = $("#picker .pick-body")?.scrollTop || 0;
    $("#coll").innerHTML = collectionView();
    if (pickState?.weaponId) openSkins(pickState.weaponId); else if (pickState?.cards) openCards(); else if (pickState?.slot !== undefined) openExpr(pickState.slot);
    fitCollection();
    const box = $("#picker .pick-body"); if (box) box.scrollTop = scroll;
    toast("바꿨어요");
  } catch (e) { toast("실패: " + e.message); }
  finally { equipping = false; }
}
let presetNames = [];
async function presetAct(action, idx) {
  const name = idx === undefined ? $("#pname")?.value.trim() : presetNames[idx];
  if (!name) return toast("프리셋 이름을 입력하세요");
  if (action === "delete" && !confirm(`'${name}' 프리셋을 삭제할까요?`)) return;
  try { await api("/api/val/presets", { action, name }); toast({ save: "저장했어요", apply: "적용했어요", delete: "삭제했어요" }[action]); renderers.skins(true); }
  catch (e) { toast("실패: " + e.message); }
}

// ---------------------------------------------------------------- League
let lolSig = "";
let lolPost = null, lolLastGame = null;
renderers.lol = async force => {
  const el = $("#tab-lol");
  let v;
  try { v = await api("/api/lol/view"); }
  catch (e) {
    if (force || lolSig !== "off") el.innerHTML = `<div class="empty"><b>리그 오브 레전드 클라이언트가 꺼져 있어요</b>클라이언트를 켜면 이 화면이 자동으로 채워져요.</div>`;
    lolSig = "off"; return;
  }
  window.__lolView = v;
  if (v.gameId) { lolLastGame = v.gameId; lolPost = null; }
  if (v.phase === "ChampSelect") lolPost = null;
  const ended = ["WaitingForStats", "PreEndOfGame", "EndOfGame", "Lobby", "None"].includes(v.phase);
  if (ended && lolLastGame && !lolPost) { lolPost = { id: lolLastGame, data: null }; lolLastGame = null; }
  if (lolPost && ended) {
    if (!lolPost.data) {
      try { lolPost.data = await api("/api/lol/match/" + lolPost.id); }
      catch { if (force || lolSig !== "post-wait") { el.innerHTML = `<div class="empty"><b>경기 결과를 기다리는 중…</b>
        <br><br><button class="btn" onclick="lolClosePost()">로비로 돌아가기</button></div>`; lolSig = "post-wait"; } return; }
    }
    if (force || lolSig !== "post:" + lolPost.id) { el.innerHTML = lolAnalysisView(lolPost.data, true); lolSig = "post:" + lolPost.id; lolMinute(0); }
    return;
  }
  if (!v.champSelect && !v.game) {                  // the lobby screen also shows the queue list and the switches
    try { lobbyCfg = await api("/api/config"); } catch { }
    if (!lolQueues.length) { try { lolQueues = await api("/api/lol/queues"); } catch { } }
  }
  const sig = JSON.stringify([v, lobbyCfg?.lol, lolQueues.length]);
  if (!force && sig === lolSig) return;
  lolSig = sig;
  const PH = { None: "대기", Lobby: "로비", Matchmaking: "매칭 중", ReadyCheck: "매치 찾음", ChampSelect: "챔피언 선택", InProgress: "게임 중",
    GameStart: "게임 시작", WaitingForStats: "결과 대기", EndOfGame: "게임 종료", PreEndOfGame: "게임 종료", Reconnect: "재접속 필요" };
  if (v.champSelect) { el.innerHTML = champSelectView(v.champSelect); return; }
  if (v.game) {
    el.innerHTML = lolGameView(v.game);
    return;
  }
  el.innerHTML = lolHome(v, PH);
};
function lolClosePost() { lolPost = null; lolSig = ""; renderers.lol(true); window.scrollTo(0, 0); }
async function lolOpenLast() {
  try { const r = await api("/api/lol/last"); if (!r.gameId) return toast("지난 경기가 없어요");
    modal(`<div class="empty">분석 중…</div>`, "wide"); modal(lolAnalysisView(await api("/api/lol/match/" + r.gameId), false), "wide"); lolMinute(0); }
  catch (e) { modal(errBox(e)); }
}
// ---- lobby screen: queue, lanes, automation switches, party
let lolQueues = [], lolPickedQueue = 0;
const LANES = [["TOP", "TOP"], ["JUNGLE", "JUNGLE"], ["MIDDLE", "MID"], ["BOTTOM", "BOT"], ["UTILITY", "SUPPORT"], ["FILL", "FILL"]];
const LANE_ICON = { TOP: IC.shield, JUNGLE: IC.leaf, MIDDLE: IC.slash, BOTTOM: IC.target, UTILITY: IC.plus, FILL: IC.circle };
const lolSwitches = () => {
  const lc = (lobbyCfg || setCfg || {}).lol || {};
  return [["autoAccept", "자동 수락"], ["autoBan", "자동 밴"], ["autoPick", "자동 픽"], ["autoBuild", "자동 빌드"]].map(([k, t]) =>
    `<label class="switch pill-sw"><input type="checkbox" ${lc[k] ? "checked" : ""} onchange="lolToggle('${k}', this.checked)"><i></i>${t}</label>`).join("");
};
function lolHeroArt(members) {
  const own = (members || []).find(m => m.me)?.champ;          // most played in my last 10 games
  if (own) return splash(own);
  const roles = (lobbyCfg || setCfg || {}).lol?.roles || {};
  const id = ["jungle", "top", "middle", "bottom", "utility", "default"].map(r => roles[r]?.pick?.[0]).find(Boolean);
  return id ? splash(id) : "";
}
function lolHome(v, PH) {
  const lb = v.lobby, inLobby = !!lb;
  const queueId = lb?.queue || lolPickedQueue || lolQueues[0]?.id || 0;
  const q = lolQueues.find(x => x.id === queueId) || { name: "로비 없음", positions: true };
  const mine = lb?.mine || [];
  const showLanes = inLobby && lb.positions;
  const laneText = showLanes ? mine.filter(p => p && p !== "UNSELECTED").map(p => `<span>${LANE_ICON[p] || ""} ${(LANES.find(l => l[0] === p) || [p, p])[1]}</span>`).join("") : "";
  const lanes = (which, label) => `<div class="lh-lanes"><small>${label}</small><div>${LANES.map(([id, t]) =>
    `<button class="${mine[which] === id ? "on" : ""}" ${showLanes ? "" : "disabled"} onclick="lolLane(${which}, '${id}')">${LANE_ICON[id]}<span>${t}</span></button>`).join("")}</div></div>`;
  const start = v.phase === "Matchmaking" ? `<button class="btn lh-start" onclick="lolLobby('cancel')">${IC.stop} 검색 취소</button>`
    : `<button class="btn primary lh-start" onclick="lolStart(${inLobby}, ${queueId})">${IC.play} ${inLobby ? "대기열 시작" : "로비 만들기"}</button>`;
  const members = lb?.members || [];
  const slots = Math.max(5, members.length);
  return `<section class="lh-hero" style="--sp:url('${lolHeroArt(members)}')"><div class="lh-top"><div>
        <div class="g-tags"><span class="live"><i></i>${esc(PH[v.phase] || "메뉴")}</span>${v.search ? `<span>${Math.round(v.search.time)}초 / 예상 ${Math.round(v.search.estimate)}초</span>` : ""}</div>
        <div class="lh-title">${esc(q.name)}</div>
        <div class="lh-sub">${laneText}<span>${members.length || 1}명</span></div></div>
      <div class="lh-actions">${start}<button class="btn" onclick="lolOpenLast()">지난 경기 분석</button></div></div>
      <div class="lh-toggles">${lolSwitches()}</div></section>
    <section class="panel lh-pick"><div class="lh-queue"><small>대기열</small>
        <div class="dd ${window.__ddOpen ? "open" : ""}"><button class="dd-now" onclick="ddToggle(event)">${esc(q.name)}<span></span></button>
          <div class="dd-list">${lolQueues.map(x => `<button class="${x.id === queueId ? "on" : ""}" onclick="ddPick(${x.id})">${esc(x.name)}</button>`).join("")}</div></div></div>
      ${lanes(0, "라인")}${lanes(1, "2순위")}</section>
    <div class="sec-head a"><span class="gem"></span><h2>내 파티</h2><span class="line"></span><span class="count">${members.length}/${lb?.max || 5}</span></div>
    <div class="lh-party">${Array.from({ length: slots }, (_, i) => {
      const m = members[i];
      if (!m) return `<div class="lh-slot"><span>+</span>빈 자리</div>`;
      return partyCard(m);
    }).join("")}</div>`;
}
const titleCase = s => s.charAt(0) + s.slice(1).toLowerCase();
function partyCard(m) {
  const [name, tag] = (m.name || "소환사").split("#");
  const rank = (key) => { const r = m.rank?.[key]; const on = r && r.tier && r.tier !== "NONE";
    return { on, text: on ? `${titleCase(r.tier)} ${/MASTER|CHALLENGER/.test(r.tier) ? "" : r.div || ""} · ${r.lp}LP` : "Unranked",
      icon: on ? `<img src="https://raw.communitydragon.org/latest/plugins/rcp-fe-lol-static-assets/global/default/images/ranked-mini-crests/${r.tier.toLowerCase()}.svg">` : `<i></i>` }; };
  const solo = rank("RANKED_SOLO_5x5"), flex = rank("RANKED_FLEX_SR");
  const lanes = (m.pos || []).filter(p => p && p !== "UNSELECTED").map((p, i) => `<span class="${i ? "dim" : ""}">${LANE_ICON[p] || ""} ${titleCase((LANES.find(l => l[0] === p) || [p, p])[1])}</span>`).join("");
  return `<div class="pt-card ${m.me ? "me" : ""}">
    <div class="pt-art" style="--sp:url('${m.champ ? splash(m.champ) : ""}')">
      ${m.leader ? `<em class="pt-crown">${IC.crown}</em>` : ""}${m.me ? `<em class="pt-me">나</em>` : ""}
      <div class="pt-name"><b>${esc(name)}</b><small>${tag ? "#" + esc(tag) : ""}</small></div><div class="pt-lanes">${lanes}</div></div>
    <div class="pt-body"><div class="pt-solo">${solo.icon}<span><small>SOLO/DUO</small><b>${esc(solo.text)}</b></span></div>
      <div class="pt-flex"><small>FLEX</small>${flex.icon}<b>${esc(flex.text)}</b></div></div></div>`;
}
function ddToggle(e) { e.stopPropagation(); window.__ddOpen = !window.__ddOpen; e.currentTarget.parentElement.classList.toggle("open", window.__ddOpen); }
function ddClose() { window.__ddOpen = false; document.querySelectorAll(".dd.open").forEach(d => d.classList.remove("open")); }
function ddPick(id) { ddClose(); lolQueue(id); }
document.addEventListener("click", e => { if (!e.target.closest(".dd")) ddClose(); });
addEventListener("keydown", e => { if (e.key === "Escape") ddClose(); });
async function lolCall(path, body) {
  try { await api(path, body); lolSig = ""; setTimeout(() => renderers.lol(true), 400); return true; }
  catch (e) { toast("실패: " + e.message); return false; }
}
function lolQueue(id) { lolPickedQueue = id; lolCall("/api/lol/queue", { queueId: id }); }
function lolStart(inLobby, queueId) { inLobby ? lolCall("/api/lol/lobby", { action: "search" }) : lolCall("/api/lol/queue", { queueId }); }
function lolLane(which, pos) {
  const mine = window.__lolView?.lobby?.mine || [];
  const next = [mine[0] || "UNSELECTED", mine[1] || "UNSELECTED"];
  if (next[1 - which] === pos) next[1 - which] = next[which];      // the client doesn't allow the same lane twice
  next[which] = pos;
  lolCall("/api/lol/positions", { first: next[0], second: next[1] });
}

function lolRank(r) {
  const s = r?.RANKED_SOLO_5x5;
  if (!s || !s.tier || s.tier === "NONE") return `<div class="rank"><div><div class="t">언랭</div></div></div>`;
  return `<div class="rank"><div><div class="t">${esc(s.tier)} ${s.tier.match(/MASTER|CHALLENGER/) ? "" : esc(s.div)} · ${s.lp}LP</div>
    <div class="s">${s.wins}승 ${s.losses}패 (${Math.round(100 * s.wins / Math.max(1, s.wins + s.losses))}%)${s.prev && s.prev !== "NONE" ? ` · 지난 시즌 ${esc(s.prev)}` : ""}</div></div></div>`;
}
const POS = { top: "탑", jungle: "정글", middle: "미드", bottom: "원딜", utility: "서폿", "": "-" };
const splash = id => `https://cdn.communitydragon.org/latest/champion/${id}/splash-art/centered`;
const POS_ICON = { top: IC.shield, jungle: IC.leaf, middle: IC.slash, bottom: IC.target, utility: IC.plus, "": "·" };
function champSelectView(c) {
  window.__lastCs = c;
  const me = c.me || {};
  const champ = me.champ;
  const lc = (lobbyCfg || setCfg || {}).lol || {};
  const ban = id => `<span class="cs-ban">${id ? `<img src="${champIcon(id)}">` : ""}</span>`;
  const pad = (arr, n) => arr.concat(Array(Math.max(0, n - arr.length)).fill(0)).slice(0, Math.max(n, arr.length));
  const turn = c.current ? (c.current.type === "ban" ? "내 밴 차례" : "내 픽 차례") : c.othersTurn ? "다른 플레이어 차례" : (c.timer.phase === "FINALIZATION" ? "준비 완료" : "대기 중");
  const csRow = (m, enemy, i) => {
    const full = enemy ? `상대${i + 1}` : (m.name || "소환사");
    const [gn, tag] = full.split("#");
    const cn = D.champs[m.champ]?.name || "";
    const state = m.champ ? (m.locked || enemy ? "" : " · 고민 중") : "";
    const sub = [m.pos ? `<i class="cs-pos">${POS_ICON[m.pos] || ""}</i>${esc(m.pos.toUpperCase())}` : "", m.champ ? `<span>${esc(cn)}${state}</span>` : `<span class="dim">선택 중</span>`].filter(Boolean).join(" ");
    return `<div class="cs-row ${enemy ? "enemy" : ""} ${m.me ? "me" : ""}" style="--sp:url('${m.champ ? splash(m.champ) : ""}')">
      ${m.champ ? `<img class="cs-ic" src="${champIcon(m.champ)}" alt="">` : `<span class="cs-ic q">?</span>`}
      <div class="cs-nm"><div class="cs-n" title="${esc(full)}"><b>${esc(gn)}</b>${tag ? `<small>#${esc(tag)}</small>` : ""}${m.me ? `<span class="mi">나</span>` : ""}</div>
        <div class="cs-s">${sub}</div></div>
      <div class="cs-rk">${enemy ? "" : m.hidden ? `<small>비공개</small>` : lolRankShort(m.rank)}</div></div>`;
  };
  const allyCard = m => csRow(m, false);
  const enemyCard = (m, i) => csRow(m, true, i);
  return `<section class="cs-hero" style="--sp:url('${champ ? splash(champ) : ""}')"><i class="cn tl"></i><i class="cn tr"></i><i class="cn bl"></i><i class="cn br"></i>
      <div class="cs-left"><div class="g-tags"><span class="live amber"><i></i>챔피언 선택</span>${me.locked ? `<span class="okp">고정됨</span>` : ""}</div>
        <div class="cs-champ">${esc(D.champs[champ]?.name || "챔피언 선택 중")}</div><div class="g-sub">${POS_ICON[me.pos] || ""} ${(me.pos || "").toUpperCase()}</div></div>
      <div class="cs-right"><div class="cs-timer"><span>${Math.max(0, Math.round(c.timer.left))}</span><b>${turn}</b></div>
        <div class="cs-bans"><small>밴</small><div class="row a">${pad(c.myBans, 5).map(ban).join("")}</div><div class="row e">${pad(c.theirBans, 5).map(ban).join("")}</div></div></div>
      <div class="cs-toggles">${[["autoAccept", "자동 수락"], ["autoBan", "자동 밴"], ["autoPick", "자동 픽"]].map(([k, t]) =>
        `<label class="switch pill-sw"><input type="checkbox" ${lc[k] ? "checked" : ""} onchange="lolToggle('${k}', this.checked)"><i></i>${t}</label>`).join("")}
        <label class="switch pill-sw"><input type="checkbox" ${lc.autoBuild ? "checked" : ""} onchange="lolToggle('autoBuild', this.checked)"><i></i>자동 빌드</label></div></section>
    <div class="cs-grid"><div class="cs-col"><div class="sec-head a"><span class="gem"></span><h2>우리 팀</h2><span class="line"></span></div>${c.team.map(allyCard).join("")}</div>
      <div class="cs-mid card" id="cs-build">${buildPanel(c)}</div>
      <div class="cs-col"><div class="sec-head e"><span class="gem"></span><h2>상대 팀</h2><span class="line"></span></div>${c.enemies.map(enemyCard).join("")}</div></div>`;
}
function lolRankShort(r) {
  const s = r?.RANKED_SOLO_5x5;
  if (!s || !s.tier || s.tier === "NONE") return `<small>Unranked</small>`;
  const t = s.tier[0] + s.tier.slice(1).toLowerCase();
  return `<b>${esc(t)} ${s.tier.match(/MASTER|CHALLENGER/) ? "" : esc(s.div)}</b><small>${s.placing ? "배치 중" : s.lp + " LP"}</small>`;
}
async function lolToggle(k, on) {
  try { const c = await api("/api/config", { lol: { [k]: on } }); lobbyCfg = c; setCfg = c; toast(on ? "켰어요" : "껐어요"); } catch (e) { toast("실패: " + e.message); }
}
function lolGameView(g) {
  const ORDER = ["top", "jungle", "middle", "bottom", "utility"];
  const idOf = p => D.champByAlias[(p.alias || "").toLowerCase()];
  const rankOf = p => (g.ranks.find(r => r.champId === idOf(p)) || {}).rank;
  const metOf = p => (g.ranks.find(r => r.champId === idOf(p)) || {}).met;
  const emblem = t => `https://raw.communitydragon.org/latest/plugins/rcp-fe-lol-static-assets/global/default/images/ranked-emblem/emblem-${String(t || "").toLowerCase()}.png`;
  const rankBox = p => {
    const s = rankOf(p)?.RANKED_SOLO_5x5;
    if (!s || !s.tier || s.tier === "NONE") return `<div class="gv-rank"><b class="un">언랭</b></div>`;
    const t = s.tier[0] + s.tier.slice(1).toLowerCase(), hi = /MASTER|CHALLENGER/.test(s.tier);
    return `<div class="gv-rank"><img src="${emblem(s.tier)}" onerror="this.style.display='none'" alt=""><b>${esc(t)} ${hi ? "" : esc(s.div || "")}</b><small>${s.lp} LP</small></div>`;
  };
  const pos = p => (p.pos || "").toLowerCase();
  const team = t => {
    const list = g.players.filter(p => p.team === t);
    const sorted = ORDER.map(o => list.find(p => pos(p) === o)).filter(Boolean);
    list.forEach(p => { if (!sorted.includes(p)) sorted.push(p); });
    return sorted;
  };
  const mine = g.players.find(p => p.name === g.active);
  const myTeam = mine?.team || "ORDER", other = myTeam === "ORDER" ? "CHAOS" : "ORDER";
  const A = team(myTeam), E = team(other);
  const kills = l => l.reduce((s, p) => s + (p.k || 0), 0);
  const ka = kills(A), ke = kills(E), tot = Math.max(1, ka + ke);
  const nm = p => { const [n, tag] = String(p.name || "").split("#"); return `<b>${esc(n)}</b>${tag ? `<em>#${esc(tag)}</em>` : ""}`; };
  const card = (p, right) => {
    if (!p) return `<div class="gv-card empty"></div>`;
    const id = idOf(p);
    return `<div class="gv-card ${right ? "r" : "l"} ${p.name === g.active ? "me" : ""}" style="--sp:url('${id ? splash(id) : ""}')">
      <div class="gv-ic">${id ? `<img src="${champIcon(id)}">` : ""}<i>${p.level ?? ""}</i></div>
      <div class="gv-who"><div class="gv-name">${nm(p)}${p.name === g.active ? `<span class="gv-you">나</span>` : ""}</div>
        <div class="gv-sub">${POS_ICON[pos(p)] || ""}<span>${esc(p.champ || "")}</span></div>
        ${metOf(p) && p.name !== g.active ? `<div class="gv-met" title="과거 매치에서 만난 기록">${esc(metText(metOf(p)))}</div>` : ""}</div>
      ${rankBox(p)}
      <div class="gv-kda"><b>${p.k}/${p.d}/${p.a}</b><small>${p.cs} CS</small></div></div>`;
  };
  const rows = Array.from({ length: Math.max(A.length, E.length) }, (_, i) => {
    const a = A[i], e = E[i], d = a && e ? (a.cs || 0) - (e.cs || 0) : null;
    return `<div class="gv-row">${card(a, false)}<div class="gv-mid"><span>${POS_ICON[pos(a || e)] || ""}</span>${d === null ? "" : `<small class="${d > 0 ? "up" : d < 0 ? "dn" : ""}">${d > 0 ? "+" : ""}${d}</small>`}</div>${card(e, true)}</div>`;
  }).join("");
  const id = mine ? idOf(mine) : null;
  // the same OP.GG matchup build panel as in champion select, fed from the live game
  const mineId = mine ? idOf(mine) : null;
  const foes = E.map(p => ({ champ: idOf(p) || 0, pos: pos(p) })).filter(e => e.champ);
  const buildCtx = { me: { champ: mineId, pos: mine ? pos(mine) : "" }, enemies: foes,
    opponentGuess: (foes.find(e => mine && e.pos && e.pos === pos(mine)) || {}).champ || 0, live: true };
  window.__lastCs = buildCtx;
  const diff = ka - ke, state = Math.abs(diff) < 4 ? "접전" : diff > 0 ? "우세" : "열세";
  return `<section class="gv-hero" style="--sp:url('${id ? splash(id) : ""}')">
      <div class="gv-hl"><div class="g-tags"><span class="live"><i></i>LIVE</span><span>${esc((g.mode || "").toUpperCase())}</span><span>${dur(g.time)}</span></div>
        <h1>${esc(mine?.champ || "게임 중")}</h1>
        <div class="gv-meta">${mine ? `${POS_ICON[pos(mine)] || ""} ${POS[pos(mine)] ?? ""} · 레벨 ${mine.level}` : ""}</div></div>
      <div class="gv-score"><div class="t a"><small>우리 팀</small></div><div class="k a">${ka}</div>
        <div class="mid"><small>KILLS</small><div class="bar"><i style="width:${100 * ka / tot}%"></i></div><small>${state}</small></div>
        <div class="k e">${ke}</div><div class="t e"><small>상대 팀</small></div></div>
      <div class="gv-sw">${lolSwitches()}</div>
    </section>
    <div class="gv-heads"><span class="a">● 우리 팀</span><span class="e">상대 팀 ●</span></div>
    <div class="gv-rows">${rows}</div>
    <div class="cs-mid card gv-build" id="cs-build">${buildPanel(buildCtx)}</div>
    <div class="row" style="margin-top:14px"><button class="btn" onclick="lolOpenLast()">지난 경기 분석</button></div>`;
}
async function lolLobby(action) { try { await api("/api/lol/lobby", { action }); lolSig = ""; renderers.lol(); } catch (e) { toast("실패: " + e.message); } }

// ---------------------------------------------------------------- automation settings
let cfg = null;
renderers.lolauto = async force => {
  const el = $("#tab-lolauto");
  if (!force && el.dataset.loaded) { renderEvents(); return; }
  cfg = await api("/api/config");
  el.dataset.loaded = 1;
  const lc = cfg.lol;
  const sw1 = (k, t) => `<label class="switch pill-sw"><input type="checkbox" ${lc[k] ? "checked" : ""} onchange="saveCfg({lol:{${k}:this.checked}})"><i></i>${t}</label>`;
  const rows = [["top", "Top", IC.shield], ["jungle", "Jungle", IC.leaf], ["middle", "Mid", IC.slash], ["bottom", "Bot", IC.target], ["utility", "Support", IC.plus], ["default", "다른 모드", IC.circle]];
  el.innerHTML = `<section class="panel pr-head"><div class="sec-head a"><span class="gem"></span><h2>자동 밴 &amp; 자동 픽</h2><span class="line"></span></div>
      <p class="sub">라인마다 목표 1명과 대체 2명. 주 픽이 밴되거나 이미 선택됐으면 다음 챔피언을 써요.</p>
      <div class="pr-switches">${sw1("autoAccept", "자동 수락")}${sw1("autoBan", "프리셋 밴 자동 실행")}${sw1("autoPick", "프리셋 픽 자동 실행")}${sw1("autoBuild", "자동 빌드")}
        <label class="sub">대기(초) <input type="number" min="0" max="25" step="0.5" value="${lc.delay}" style="width:76px" onchange="saveCfg({lol:{delay:+this.value}})"></label></div>
      <p class="sub">자동 수락·밴·픽은 Riot 약관상 제재받을 수 있는 자동화예요. 켜는 건 본인 판단이에요.</p></section>
    <section class="panel pr-grid"><div class="pr-row pr-titles"><span></span><span class="pr-t">픽</span><span class="pr-t">밴</span></div>
      ${rows.map(([r, t, ic]) => `<div class="pr-row"><b>${ic} ${t}</b>${presetSlots(r, "pick")}${presetSlots(r, "ban")}</div>`).join("")}</section>
    <h3>최근 동작</h3><div class="panel log" id="events"></div>`;
  renderEvents();
};
function presetSlots(role, kind) {
  const ids = cfg.lol.roles[role][kind];
  return `<div class="pr-slots">${[0, 1, 2].map(i => {
    const id = ids[i], label = i ? `대체 ${i}` : kind === "ban" ? "주 밴" : "주 픽";
    const tip = `${{ top: "Top", jungle: "Jungle", middle: "Mid", bottom: "Bot", utility: "Support", default: "다른 모드" }[role]} · ${kind === "ban" ? "밴" : "픽"} · ${label}`;
    return `<div class="pr-slot ${i ? "" : "main"}"><button class="pr-champ ${id ? "" : "empty"}" title="${tip}" onclick="champOpen('${role}','${kind}',${i})">${id ? `<img src="${champIcon(id)}">` : "+"}</button>
      ${id ? `<button class="pr-x" title="빼기" onclick="champDel('${role}','${kind}',${id})">${IC.x}</button>` : ""}
      <small>${id ? esc(D.champs[id]?.name || id) : label}</small></div>`;
  }).join("")}</div>`;
}
const PICK_CATS = [["", "전체"], ["TOP", "탑"], ["JUNGLE", "정글"], ["MIDDLE", "미드"], ["BOTTOM", "바텀"], ["SUPPORT", "서폿"]];
let champLanes = null;
async function champOpen(role, kind, slot) {
  window.__slot = { role, kind, slot, cat: "", q: "" };      // always opens on "전체"
  const where = { top: "Top", jungle: "Jungle", middle: "Mid", bottom: "Bot", utility: "Support", default: "다른 모드" }[role];
  pickShell(`${kind === "ban" ? "밴" : "픽"}: ${where}: 챔피언 선택`,
    `<div class="ch-top"><div class="ch-cats">${PICK_CATS.map(([id, t]) => `<button data-cat="${id}" onclick="champCat('${id}')">${t}</button>`).join("")}</div>
      <input class="sinput ch-search" id="champQ" placeholder="챔피언 검색…" oninput="champSearchText(this.value)"></div>
     <div class="champs-grid" id="champList"></div>`);
  champGrid();
  setTimeout(() => $("#champQ")?.focus(), 50);
  if (!champLanes || !Object.keys(champLanes).length) {
    try { champLanes = await api("/api/lol/lanes"); } catch { champLanes = {}; }
    champGrid();
  }
}
function champCat(cat) { window.__slot.cat = cat; champGrid(); }
function champSearchText(q) { window.__slot.q = q; champGrid(); }
function champGrid() {
  const box = $("#champList");
  if (!box) return;
  const { role, kind, cat } = window.__slot, used = cfg.lol.roles[role][kind];
  const q = window.__slot.q.trim().toLowerCase();
  const known = champLanes && Object.keys(champLanes).length;
  document.querySelectorAll(".ch-cats button").forEach(b => b.classList.toggle("on", b.dataset.cat === cat));
  const hits = Object.entries(D.champs).filter(([id, c]) => +id < 3000 && !c.alias.includes("_")
      && (!q || c.name.toLowerCase().includes(q) || c.alias.toLowerCase().includes(q))
      && (q || !cat || !known || (champLanes[id] || []).includes(cat)))       // searching looks through every champion
    .sort((a, b) => a[1].name.localeCompare(b[1].name, "ko"));
  box.innerHTML = hits.map(([id, c]) => `<button class="ch-tile ${used.includes(+id) ? "used" : ""}" title="${esc(c.name)}" onclick="champAdd(${id})"><img loading="lazy" src="${champIcon(id)}"><span>${esc(c.name)}</span></button>`).join("")
    || `<p class="sub">맞는 챔피언이 없어요.</p>`;
}
async function champAdd(id) {
  const { role, kind, slot } = window.__slot;
  const list = cfg.lol.roles[role][kind].filter(x => x !== id);      // moving a champion to another slot
  list.splice(Math.min(slot, list.length), cfg.lol.roles[role][kind][slot] && slot < list.length ? 1 : 0, id);
  closePicker();
  await saveCfg({ lol: { roles: { [role]: { [kind]: list.slice(0, 3) } } } }, true);
}
async function champDel(role, kind, id) {
  const list = cfg.lol.roles[role][kind].filter(x => x !== id);
  await saveCfg({ lol: { roles: { [role]: { [kind]: list } } } }, true);
}

// ---------------------------------------------------------------- League profile
renderers.lolprofile = async force => {
  const el = $("#tab-lolprofile");
  // the open page re-checks by itself: the client adds a finished game to its history a few minutes late
  if (!force && (window.__lpBusy || Date.now() - +(el.dataset.tried || 0) < 15000)) return;
  if (!el.innerHTML.trim()) el.innerHTML = `<div class="empty">프로필을 불러오는 중…</div>`;
  window.__lpBusy = true;
  el.dataset.tried = Date.now();
  let p;
  try { p = await api("/api/lol/profile"); }
  catch (e) {
    if (!force && el.dataset.loaded) return;    // a failed background check keeps what is on screen
    // 404 = the page is newer than the running Whip; anything else is shown as it is
    el.innerHTML = e.status === 404 ? `<div class="empty"><b>Whip을 다시 시작해 주세요</b>실행 중인 Whip이 예전 버전이라 프로필을 불러올 수 없어요.</div>`
      : e.data?.notRunning ? `<div class="empty"><b>리그 오브 레전드 클라이언트가 꺼져 있어요</b>클라이언트를 켜면 프로필이 보여요.</div>` : errBox(e);
    delete el.dataset.loaded; return; }
  finally { window.__lpBusy = false; }
  const games = p.games.filter(g => !g.remake), wins = games.filter(g => g.win).length;
  const avg = k => games.length ? games.reduce((s, g) => s + g[k], 0) / games.length : 0;
  const rate = games.length ? Math.round(100 * wins / games.length) : 0;
  const kda = ((avg("k") + avg("a")) / Math.max(1, avg("d"))).toFixed(2);
  const pool = {};
  for (const g of games) { const c = pool[g.champ] ||= { n: 0, w: 0 }; c.n++; c.w += g.win; }
  const top = Object.entries(pool).sort((a, b) => b[1].n - a[1].n).slice(0, 5);
  const queue = id => lolQueues.find(q => q.id === id)?.name || ({ 420: "솔로 랭크", 440: "자유 랭크", 490: "빠른 대전", 400: "일반", 430: "일반", 450: "칼바람" }[id] || "게임");
  const ago = t => { const m = Math.max(1, Math.round((Date.now() - t) / 60000)); return m < 60 ? `${m}분 전` : m < 1440 ? `${Math.round(m / 60)}시간 전` : `${Math.round(m / 1440)}일 전`; };
  const rankBox = (key, label) => { const r = p.rank?.[key]; const on = r && r.tier && r.tier !== "NONE";
    return `<div class="pr-rank"><small>${label}</small><b>${on ? `${esc(r.tier)} ${esc(r.div || "")} · ${r.lp}LP` : "Unranked"}</b>${on ? `<em>${r.wins}승 ${r.losses}패</em>` : ""}</div>`; };
  const html = `<section class="panel lp-head" style="--sp:url('${top[0] ? splash(top[0][0]) : ""}')">
      <div class="lp-icon"><img src="https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/profile-icons/${p.icon}.jpg" alt=""><em>${p.level || ""}</em></div>
      <div class="lp-name"><small>LEAGUE OF LEGENDS</small><h1>${esc(p.name)} <span>${p.tag ? "#" + esc(p.tag) : ""}</span></h1></div>
      <div class="lp-ranks">${rankBox("RANKED_SOLO_5x5", "SOLO/DUO")}${rankBox("RANKED_FLEX_SR", "FLEX")}</div></section>
    <section class="panel"><div class="sec-head a"><span class="gem"></span><h2>최근 ${games.length}경기</h2><span class="line"></span></div>
      ${games.length ? `<div class="lp-sum"><div class="lp-ring" style="--p:${rate}"><b>${rate}%</b><small>승률</small></div>
        <div class="lp-nums"><div><b>${kda}</b><small>평균 KDA</small></div><div><b>${avg("k").toFixed(1)} / ${avg("d").toFixed(1)} / ${avg("a").toFixed(1)}</b><small>평균 K/D/A</small></div><div><b>${wins}승 ${games.length - wins}패</b><small>전적</small></div></div>
        <div class="lp-pool"><small>챔피언 폭</small>${top.map(([id, c]) => `<div><img src="${champIcon(id)}"><span>${esc(D.champs[id]?.name || id)}</span><i><u style="width:${100 * c.n / games.length}%"></u></i><em>${c.n}× · ${Math.round(100 * c.w / c.n)}%</em></div>`).join("")}</div></div>`
        : `<p class="sub">최근 경기 기록이 없어요.</p>`}</section>
    <section class="panel"><div class="sec-head a"><span class="gem"></span><h2>최근 전적</h2><span class="line"></span></div>
      <div class="lp-games">${p.games.map(g => `<button class="lp-game ${g.remake ? "" : g.win ? "win" : "loss"}" onclick="lolOpenGame(${g.id})">
        <img src="${champIcon(g.champ)}"><span class="r"><b>${g.remake ? "다시하기" : g.win ? "승리" : "패배"}</b><small>${esc(queue(g.queue))} · ${ago(g.time)}</small></span>
        <span class="mid"><b>${g.k} / ${g.d} / ${g.a}</b><small>${((g.k + g.a) / Math.max(1, g.d)).toFixed(2)} KDA</small></span>
        <span class="n"><b>${g.cs}</b><small>CS</small></span><span class="n"><b>${(g.gold / 1000).toFixed(1)}k</b><small>GOLD</small></span>
        <span class="n"><b>${g.vision}</b><small>시야</small></span><span class="n"><b>${Math.round(g.length / 60)}</b><small>분</small></span></button>`).join("")}</div></section>`;
  if (el.dataset.loaded && el.__html === html) return;
  el.__html = html;
  el.innerHTML = html;
  el.dataset.loaded = 1;
};
async function lolOpenGame(id) {
  try { modal(`<div class="empty">분석 중…</div>`, "wide"); modal(lolAnalysisView(await api("/api/lol/match/" + id), false), "wide"); lolMinute(0); }
  catch (e) { modal(errBox(e)); }
}

async function toggleAgent(id) {
  const a = cfg.instalock.agents, i = a.indexOf(id);
  if (i >= 0) a.splice(i, 1); else a.push(id);
  await saveCfg({ instalock: { agents: a } }, true);
}
async function saveCfg(patch, rerender) {
  try { cfg = await api("/api/config", patch); toast("저장했어요"); if (rerender) renderers.lolauto(true); }
  catch (e) { toast("실패: " + e.message); }
}
const WIN_MODES = { 0: "전체화면", 1: "창 전체화면", 2: "창 모드" };
async function showWinMode() {
  const el = $("#winmode"); if (!el) return;
  try {
    const w = await api("/api/val/window");
    if (!w.found) { el.innerHTML = `<span class="sub">설정 파일을 못 찾았어요</span>`; return; }
    el.innerHTML = `<span class="sub">현재: ${WIN_MODES[w.mode] ?? "?"}</span> ` +
      (w.mode === 0 ? `<button class="btn" onclick="setWinMode(1)">창 전체화면으로 바꾸기</button>` : `<span class="tag live">오버레이 OK</span>`);
  } catch { el.textContent = ""; }
}
async function setWinMode(mode) {
  try { await api("/api/val/window", { mode }); toast("바꿨어요. 다음에 VALORANT를 켤 때부터 적용돼요"); }
  catch (e) { toast(e.message.includes("끈") ? e.message : "실패: " + e.message); }
  showWinMode();
}
async function renderEvents() {
  const os = $("#ovstat");
  if (os) {
    const s = await api("/api/overlay/status").catch(() => ({}));
    os.innerHTML = !s.running ? "오버레이: 시작 중…" :
      `오버레이: 실행 중 (${s.admin ? "관리자" : "일반"} 권한)` +
      (s.gameElevated && !s.admin ? ` · <b style="color:var(--gold)">VALORANT가 관리자 권한이라 키 감지가 안 돼요 → 켜 주세요</b>` : "");
  }
  const box = $("#events"); if (!box) return;
  const ev = await api("/api/events").catch(() => []);
  box.innerHTML = ev.map(e => `<div>${new Date(e.t * 1000).toLocaleTimeString("ko-KR")} [${esc(e.kind)}] ${esc(e.msg)}</div>`).join("") || "아직 동작 기록이 없어요.";
}

// ---------------------------------------------------------------- boot
(async () => {
  // draw immediately; the game data (names, icons) arrives in the background and the screen redraws then
  const staticDone = loadStatic().catch(() => { });
  await pollStatus();
  syncMode();
  renderers[tab]?.(true);
  staticDone.then(() => { liveSig = ""; lolSig = ""; renderers[tab]?.(true); });
  setInterval(async () => {
    await pollStatus();
    if (!status.riot && !status.league) { goWaiting(); syncMode(); return; }
    if (tab === "live") renderers.live();
    if (tab === "lol") renderers.lol();
    if (tab === "lolauto") renderEvents();
    if (tab === "lolprofile") renderers.lolprofile();
    syncMode();
  }, 2500);
})();

// ================================================================ settings window
let setTab = "general", setCfg = null;
const ACCENTS = ["#ff4655", "#ff8a3d", "#f2c14e", "#3fd17a", "#2fc4c4", "#4b8bff", "#9b6bff", "#ff5fb5"];
const LANGS = [["ko", "한국어"], ["en", "English"], ["ja", "日本語"], ["zh-CN", "中文(简体)"], ["es", "Español"], ["pt", "Português"],
  ["ru", "Русский"], ["tr", "Türkçe"], ["de", "Deutsch"], ["fr", "Français"], ["vi", "Tiếng Việt"], ["th", "ไทย"]];
const SET_TABS = [["general", IC.circle, "일반"], ["display", IC.spark, "화면"], ["overlay", IC.panel, "게임 오버레이"],
  ["translate", IC.translate, "채팅 번역기"], ["connect", IC.swap, "연결"], ["about", IC.info, "정보"]];

async function openSettings(tabName) {
  setTab = tabName || setTab;
  setCfg = await api("/api/config").catch(() => setCfg);
  modal(`<div class="set"><aside><div class="set-brand"><span class="mark">W</span><div><small>WHIP</small><b>설정</b></div></div>
      ${SET_TABS.map(([id, ic, nm]) => `<button class="${id === setTab ? "on" : ""}" onclick="openSettings('${id}')"><i>${ic}</i>${nm}</button>`).join("")}
      <span class="ver">v${esc(status.version || "")}</span></aside><section id="set-body">${await settingsBody()}</section></div>`, "settings");
  if (setTab === "translate") refreshTranslations();
  if (setTab === "overlay") renderEvents();
}
const row = (icon, title, sub, control) => `<div class="srow"><i>${icon}</i><div><b>${title}</b>${sub ? `<small>${sub}</small>` : ""}</div><div class="sctl">${control}</div></div>`;
const sw = (on, js) => `<label class="switch"><input type="checkbox" ${on ? "checked" : ""} onchange="${js}"><i></i></label>`;
async function setSave(patch, rerender = true) {
  try { setCfg = await api("/api/config", patch); applyUi(); if (rerender) openSettings(); }
  catch (e) { toast("실패: " + e.message); }
}

async function settingsBody() {
  const c = setCfg || {}, ui = c.ui || {}, ov = c.overlay || {}, tr = c.translator || {}, ph = c.phone || {};
  if (setTab === "general") {
    const guns = Object.entries(D.weapons).filter(([, w]) => w.cat !== "근접 무기").sort((a, b) => a[1].name.localeCompare(b[1].name, "ko"));
    return `<h2>일반</h2><p class="sub">언어와 플레이어 카드 표시 방식.</p>
      <div class="sgroup">${row(IC.globe, "언어", "앱 전체에 적용", `<select disabled><option>한국어</option></select>`)}
        ${row(IC.target, "주무기 (미리보기)", "게임 중 플레이어 카드에 이 무기의 스킨이 표시돼요",
          `<select onchange="setSave({ui:{weapon:this.value}})">${guns.map(([id, w]) => `<option value="${id}" ${ui.weapon === id ? "selected" : ""}>${esc(w.name)}</option>`).join("")}</select>`)}</div>
      <div class="slabel">INSTALOCK</div>
      <div class="sgroup">${row(IC.bolt, "인스타락 설정", "요원·대기 시간은 Match 화면 아래 인스타락 패널에 있어요. 롤 자동 밴·픽은 롤 클라이언트가 켜지면 나오는 롤 화면에 있어요",
        `<button class="btn" onclick="document.querySelector('[data-tab=live]').click();$('#modal').classList.add('hidden')">열기</button>`)}</div>`;
  }
  if (setTab === "display") {
    return `<h2>화면</h2><p class="sub">Whip을 얼마나 화려하게 보여줄지 선택하세요.</p>
      <div class="modes"><button class="mode ${ui.perf ? "" : "on"}" onclick="setSave({ui:{perf:false}})"><div class="pv fx"></div><b>전체 효과</b><small>유리, 빛, 애니메이션</small></button>
        <button class="mode ${ui.perf ? "on" : ""}" onclick="setSave({ui:{perf:true}})"><div class="pv"></div><b>성능 모드</b><small>깔끔하고 부드럽게</small></button></div>
      <p class="sub">효과를 줄이면 사양이 낮은 PC나 하드웨어 가속이 꺼진 경우에 더 부드러워요.</p>
      <div class="slabel">강조 색상</div>
      <div class="swatches">${ACCENTS.map(col => `<button style="--c:${col}" class="${ui.accent === col ? "on" : ""}" onclick="setSave({ui:{accent:'${col}'}})"></button>`).join("")}
        <label class="custom" title="직접 고르기"><input type="color" value="${ui.accent || "#ff4d5e"}" onchange="setSave({ui:{accent:this.value}})"></label></div>
      <p class="sub">버튼, 강조 표시에 쓰여요. 기본값은 빨간색이에요.</p>
      <div class="slabel">사운드</div>
      <div class="sgroup">${row(IC.sound, "사운드 켜기", "클릭, 매치 찾음, 경기 종료 알림음", sw(ui.sound, "setSave({ui:{sound:this.checked}})"))}
        ${row("", "음량", "", `<input type="range" min="0" max="100" value="${ui.volume ?? 60}" oninput="this.nextElementSibling.textContent=this.value+'%'"
          onchange="setSave({ui:{volume:+this.value}},false);beep('click')"><b class="vol">${ui.volume ?? 60}%</b>`)}</div>`;
  }
  if (setTab === "overlay") {
    const co = ov.callouts || {};
    setTimeout(showMinimapCfg, 0);
    setTimeout(showWinMode, 0);
    return `<h2>게임 오버레이</h2><p class="sub">랭크, 점수판, 결과를 게임 안에서 바로.</p>
      <div class="sgroup">${row(IC.panel, "오버레이 사용", "VALORANT 위에 작은 창이 표시돼요. 테두리 없는 창 모드 또는 창 모드에서만 보여요", sw(ov.enabled, "setSave({overlay:{enabled:this.checked}})"))}</div>
      <div class="sgroup" id="winmode-row">${row(IC.panel, "VALORANT 화면 모드", "전체화면(독점)에서는 오버레이가 보이지 않아요. 창 전체화면으로 바꾸면 보여요", `<span id="winmode"></span>`)}</div>
      <div class="slabel">표시 항목</div>
      <div class="sgroup">${row(IC.users, "요원 선택", "매치 시작 전 우리 팀 랭크, 최고 랭크", sw(ov.pregame, "setSave({overlay:{pregame:this.checked}})"))}
        ${row(IC.grid, "플레이어 표", "키를 누르고 있는 동안 모든 플레이어의 랭크", sw(ov.table, "setSave({overlay:{table:this.checked}})"))}
        ${row(IC.crown, "매치 후 결과", "경기 직후 등급, K/D/A, RR", sw(ov.postmatch, "setSave({overlay:{postmatch:this.checked}})"))}</div>
      <div class="slabel">조작</div>
      <div class="sgroup">${row(IC.keyboard, "표 표시 키", "", `<select onchange="setSave({overlay:{key:this.value}})">${["TAB", "ALT", "CAPS", "F1", "F2", "F3"].map(k => `<option ${ov.key === k ? "selected" : ""}>${k}</option>`).join("")}</select>`)}
        ${row(IC.panel, "위치", "", `<select onchange="setSave({overlay:{side:this.value}})">${[["right", "오른쪽"], ["left", "왼쪽"], ["center", "가운데"]].map(([v, t]) => `<option value="${v}" ${ov.side === v ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
        ${row(IC.resize, "크기", "", `<select onchange="setSave({overlay:{scale:+this.value}})">${[[0.8, "작게"], [1, "보통"], [1.2, "크게"], [1.4, "아주 크게"]].map(([v, t]) => `<option value="${v}" ${+ov.scale === v ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
        ${row(IC.check, "오버레이 테스트", "15초 동안 테스트 카드를 띄워요. 발로란트로 전환해서 확인하세요",
          `<button class="btn" onclick="api('/api/overlay/test',{}).then(()=>toast('15초 안에 발로란트로 전환하세요'))">테스트</button>`)}</div>
      <div class="slabel">지역 이름 (미니맵 · 큰 지도)</div>
      <div class="sgroup">${row(IC.target, "미니맵에 지역 이름", "게임 중 미니맵 위에 'A 메인', 'B 링크' 같은 지역 이름을 띄워요. 미니맵이 회전하거나 내 위치가 중심에 고정된 설정에서는 표시하지 않아요",
          sw(co.minimap !== false, "setSave({overlay:{callouts:{minimap:this.checked}}})"))}
        ${row(IC.panel, "큰 지도에 지역 이름", "지도 키를 누르고 있는 동안 큰 지도 위에 지역 이름을 띄워요",
          sw(co.bigmap !== false, "setSave({overlay:{callouts:{bigmap:this.checked}}})"))}
        ${row(IC.keyboard, "큰 지도 키", "발로란트에서 큰 지도를 여는 키와 같게 맞춰 주세요 (누르고 있는 동안 표시)",
          `<select onchange="setSave({overlay:{callouts:{mapKey:this.value}}})">${["M", "TAB", "ALT", "CAPS", "F1", "F2", "F3"].map(k => `<option ${(co.mapKey || "M") === k ? "selected" : ""}>${k}</option>`).join("")}</select>`)}
        ${row("A", "글자 크기", "", `<select onchange="setSave({overlay:{callouts:{font:+this.value}}})">${[[0.8, "작게"], [1, "보통"], [1.25, "크게"]].map(([v, t]) => `<option value="${v}" ${(+co.font || 1) === v ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
        ${row(IC.target, "미니맵 위치 맞추기", co.minimapRect ? "맞춰 둠 · 미니맵 크기를 바꿨다면 다시 맞춰 주세요" : "아직 안 맞췄어요 · 맞춰야 미니맵에 표시돼요",
          `<button class="btn" onclick="startCalib('minimap')">맞추기</button>`)}
        ${row(IC.target, "큰 지도 위치 맞추기", co.bigmapRect ? "맞춰 둠" : "아직 안 맞췄어요 · 맞춰야 큰 지도에 표시돼요",
          `<button class="btn" onclick="startCalib('bigmap')">맞추기</button>`)}</div>
      <p class="sub" id="mmcfg"></p>
      <p class="sub" id="ovstat"></p>`;
  }
  if (setTab === "translate") {
    return `<h2>채팅 번역기</h2><p class="sub">VALORANT 채팅의 외국어 메시지를 자동으로 내 언어로 번역해요.</p>
      <div class="sgroup">${row(IC.globe, "채팅 번역기 켜기", "번역은 Whip 화면과 오버레이에만 보이고 팀원에게는 보이지 않아요. 켜면 다른 플레이어의 메시지 내용(이름 제외)이 Google 번역으로 전송돼요",
        sw(tr.enabled, "setSave({translator:{enabled:this.checked}})"))}</div>
      <div class="tr-demo"><div><span class="t">(Team) Sage:</span> gl hf</div><div><span class="t">(Team) Ivan:</span> Давай пушим B, у меня есть флешка</div>
        <div><span class="t">(Team) Ivan:</span> <span class="lang">[RU]</span> <b>B를 밀자, 플래시가 있어</b></div><small>예시</small></div>
      <div class="slabel">사용해 보기</div>
      <div class="tr-try"><input id="tr-in" placeholder="다른 언어로 텍스트를 입력해 보세요…" onkeydown="if(event.key==='Enter')tryTranslate()">
        <button class="btn primary" onclick="tryTranslate()">${IC.globe} 번역</button></div><div id="tr-out" class="sub"></div>
      <div class="slabel">옵션</div>
      <div class="sgroup">${row(IC.globe, "번역할 언어", "", `<select onchange="setSave({translator:{target:this.value}})">${LANGS.map(([v, t]) => `<option value="${v}" ${tr.target === v ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
        ${row(IC.panel, "오버레이에 표시", "게임 화면 왼쪽 아래(채팅창 위)에 14초 동안 떠요", sw(tr.overlay, "setSave({translator:{overlay:this.checked}})"))}
        ${row(IC.mail, "귓속말도 번역", "친구와의 1:1 메시지까지 번역", sw(tr.dm, "setSave({translator:{dm:this.checked}})"))}</div>
      <div class="slabel">최근 번역</div><div id="tr-list" class="tr-list"><span class="sub">${tr.enabled ? "아직 번역된 메시지가 없어요." : "번역기가 꺼져 있어요."}</span></div>`;
  }
  if (setTab === "connect") {
    const p = await api("/api/phone").catch(() => ({ enabled: false, devices: [] }));
    const rl = await api("/api/relay").catch(() => ({}));
    const account = rl.linked || rl.own;
    const relayHtml = `<div class="slabel">채팅 모션</div>
      <div class="sgroup">${row(IC.key, rl.linked ? "Whip 계정 연결됨" : rl.own ? "내 도메인 사용 중" : "Whip 계정 연결",
          rl.linked ? esc(rl.host) : rl.own ? esc(rl.host)
            : rl.linking ? `내 PC에서 직접 시작한 경우에만, 열린 페이지에 이 코드를 입력하세요: <b style="display:inline;letter-spacing:3px">${esc(rl.linking.code)}</b> · <a href="${esc(rl.linking.url)}" target="_blank" rel="noopener">페이지 열기</a>`
            : "whipgg.com에서 Google로 로그인해 신청하고, 승인받은 계정만 쓸 수 있어요",
          rl.linked ? `<button class="btn" onclick="unlinkRelay()">연결 해제</button>`
            : `<button class="btn ${account ? "" : "primary"}" onclick="linkRelay()">${rl.linking ? "다시 시도" : "계정 연결"}</button>`)}
        ${account ? "" : `<label class="srow" style="cursor:pointer"><i></i><div><small><input type="checkbox" id="rlTos"> <a href="https://letsencrypt.org/repository/" target="_blank" rel="noopener">Let's Encrypt 이용 약관</a>에 동의해요 (인증서를 받을 때 필요해요)</small></div><div class="sctl"></div></label>`}</div>
      ${account ? `<div class="sgroup">
        ${row(IC.lock, "인증서", rl.renewing ? esc(rl.renewing) : rl.cert ? `${esc(rl.cert.host)} · ${rl.cert.days}일 남음 (자동 갱신)` : "아직 없어요", "")}
        ${row(IC.swap, "채팅 중계", rl.conns ? `연결됨 · 채팅이 Whip을 거치고 있어요` : rl.err ? esc(rl.err) : "Riot Client를 아래 버튼으로 실행해야 연결돼요",
          `<button class="btn ${rl.conns ? "" : "primary"}" ${rl.ready ? "" : "disabled"} onclick="launchRelay()">${rl.conns ? "다시 실행" : "Riot Client 실행"}</button>`)}
        ${row(IC.spark, "채팅 애니메이션", "팀·파티·로비 채팅에 ;gg 처럼 치면 그림으로 바뀌어 움직여요. 내 메시지만 바뀌어요. 도배하면 신고·채팅 제한을 받을 수 있고, Riot 약관상 제재 대상이 될 수 있어요",
          sw(rl.fx?.enabled, "setSave({chatfx:{enabled:this.checked}})"))}
        ${row(IC.clock, "속도", "", `<select onchange="setSave({chatfx:{speed:this.value}})">${[["slow", "느리게"], ["normal", "보통"], ["fast", "빠르게"]].map(([v, t]) => `<option value="${v}" ${rl.fx?.speed === v ? "selected" : ""}>${t}</option>`).join("")}</select>`)}
      </div>
      <div class="fx-cmds">${(rl.commands || []).map(c => `<span><code>;${esc(c.name)}</code>${esc(c.help)}</span>`).join("")}</div>` : ""}`;
    if (rl.linking || rl.renewing) setTimeout(() => { if (setTab === "connect" && !$("#modal").classList.contains("hidden")) openSettings(); }, 4000);
    return `<h2>연결</h2><p class="sub">휴대폰으로 Whip을 보고 조작하세요.</p>
      <div class="sgroup">${row(IC.phone, "휴대폰 연결", "같은 Wi-Fi의 휴대폰에서 Whip을 쓸 수 있어요. 켜면 PC의 " + p.url?.split(":").pop() + "번 포트가 같은 네트워크(개인 네트워크)에만 열려요",
        sw(p.enabled, "setSave({phone:{enabled:this.checked}})"))}</div>
      ${p.enabled ? `<div class="phone">
        <div class="ph-step"><span>1</span>휴대폰 브라우저에서 이 주소를 여세요<code>${esc(p.url)}</code></div>
        <div class="ph-step"><span>2</span>연결 코드를 입력하세요 ${p.code ? `<code class="code">${p.code}</code><small>${Math.ceil(p.codeLeft / 60)}분 동안 유효 · 한 기기만</small>`
          : `<button class="btn primary" onclick="api('/api/phone/code',{}).then(()=>openSettings())">코드 만들기</button>`}</div>
        <div class="slabel">연결된 기기</div>
        ${p.devices.length ? p.devices.map(d => `<div class="srow"><i>${IC.phone}</i><div><b>${esc(d.name || "휴대폰")}</b><small>마지막 접속 ${d.seen ? new Date(d.seen * 1000).toLocaleString("ko-KR") : "-"}</small></div>
          <div class="sctl"><button class="btn danger" onclick="api('/api/phone/revoke',{id:'${d.id}'}).then(()=>openSettings())">연결 해제</button></div></div>`).join("")
          : `<p class="sub">아직 연결된 기기가 없어요.</p>`}</div>` : ""}${relayHtml}`;
  }
  const i = await api("/api/info").catch(() => ({}));
  return `<h2>정보</h2><p class="sub">버전과 실행 상태.</p>
    <div class="about"><span class="mark big">W</span><div><b>Whip</b><small>Version ${esc(i.version)} · 로컬 전용 · 외부 전송 없음</small></div></div>
    <div class="sgroup">${row(IC.shield, "실행 권한", i.elevated ? "관리자 권한으로 실행 중 (오버레이 키 감지 가능)" : "일반 권한", "")}
      ${row(IC.power, "로그인 시 자동 실행", i.task ? "켜짐 (Windows 예약 작업 'Whip')" : "꺼짐 — install.bat으로 켤 수 있어요", "")}
      ${row(IC.folder, "데이터 폴더", esc(i.dataDir || ""), "")}
      ${row(IC.port, "포트", `PC ${i.port} · 휴대폰 ${i.phonePort}`, "")}
      </div>${await updateBlock()}`;
}

// ---- updates: "ask" shows a banner, "auto" installs by itself when no game is running
const fmtBuild = b => b ? new Date(b * 1000).toLocaleDateString("ko-KR") : "-";
async function updateBlock() {
  const u = await api("/api/update").catch(() => null);
  if (!u) return "";
  if (!u.enabled) return `<div class="slabel">업데이트</div><div class="sgroup">${row(IC.info, "업데이트", "설치 버전에서만 동작해요 (이 폴더는 개발용 복사본이에요)", "")}</div>`;
  const state = u.busy ? "업데이트 중…" : u.available ? `새 버전이 있어요 (${fmtBuild(u.latest)})` : u.error ? esc(u.error) : "최신 버전이에요";
  return `<div class="slabel">업데이트</div><div class="sgroup">
    ${row(IC.info, "현재 버전", `${fmtBuild(u.build)} 빌드 · ${state}`,
      u.available ? `<button class="btn primary" onclick="updateNow()">지금 업데이트</button>` : `<button class="btn" onclick="updateCheck(this)">지금 확인</button>`)}
    <div class="modes"><button class="mode ${u.mode === "ask" ? "on" : ""}" onclick="updateMode('ask')"><b>알림 후 업데이트</b><small>새 버전이 있으면 알려 주고, 누르면 업데이트해요</small></button>
      <button class="mode ${u.mode === "auto" ? "on" : ""}" onclick="updateMode('auto')"><b>완전 자동</b><small>게임이 꺼져 있을 때 알아서 업데이트하고 다시 시작해요</small></button></div></div>`;
}
async function updateMode(m) { await api("/api/update/mode", { mode: m }); openSettings("about"); updateBanner(); }
async function updateCheck(btn) { btn.textContent = "확인 중…"; await api("/api/update/check", {}); openSettings("about"); updateBanner(); }
async function updateNow() {
  await api("/api/update/apply", {});
  toast("업데이트 중이에요. 잠시 후 Whip이 다시 시작돼요");
  setTimeout(() => location.reload(), 15000);
}
async function updateBanner() {
  const u = await api("/api/update").catch(() => null);
  let el = $("#upd-bar");
  const show = u && u.enabled && u.available && u.mode === "ask" && !u.busy;
  if (!show) { el?.remove(); return; }
  if (!el) { el = document.createElement("div"); el.id = "upd-bar"; document.body.appendChild(el); }
  el.innerHTML = `<span>새 버전이 있어요.</span><button onclick="updateNow()">지금 업데이트</button><button class="x" onclick="this.parentElement.remove()">나중에</button>`;
}
setTimeout(updateBanner, 4000); setInterval(updateBanner, 10 * 60 * 1000);

async function tryTranslate() {
  const text = $("#tr-in")?.value.trim();
  if (!text) return;
  $("#tr-out").textContent = "번역 중…";
  try { const r = await api("/api/translate", { text }); $("#tr-out").innerHTML = `<span class="lang">[${esc((r.src || "?").toUpperCase())}]</span> <b>${esc(r.text)}</b>`; }
  catch (e) { $("#tr-out").textContent = "실패: " + e.message; }
}
async function refreshTranslations() {
  const box = $("#tr-list");
  if (!box || $("#modal").classList.contains("hidden")) return;
  const r = await api("/api/chat/translations").catch(() => null);
  if (r?.items?.length) box.innerHTML = r.items.slice(0, 12).map(t => `<div class="tr-item"><span class="k ${t.kind}">${esc(t.kind)}</span>
    <b>${esc(t.from)}</b> <span class="lang">[${esc((t.src || "").toUpperCase())}]</span><div>${esc(t.text)}</div><small>${esc(t.orig)}</small></div>`).join("");
  setTimeout(refreshTranslations, 3000);
}

// ---------------- look & sound
function applyUi() {
  const ui = (setCfg || lobbyCfg || {}).ui || {};
  const root = document.documentElement.style;
  if (ui.accent && ui.accent.toLowerCase() === "#ff4d5e") ui.accent = "#ff4655";   // old default
  if (ui.accent) { root.setProperty("--accent", ui.accent); root.setProperty("--accent2", `color-mix(in srgb, ${ui.accent} 70%, #ffb07a)`); }
  document.body.classList.toggle("perfmode", !!ui.perf);
}
let audioCtx = null;
function beep(kind) {
  const ui = (setCfg || lobbyCfg || {}).ui || {};
  if (ui.sound === false) return;
  try {
    audioCtx = audioCtx || new AudioContext();
    const vol = (ui.volume ?? 60) / 100 * 0.15;
    const notes = { click: [[880, 0.04]], found: [[660, 0.12], [880, 0.12], [1320, 0.2]], win: [[523, 0.12], [659, 0.12], [784, 0.25]],
      end: [[587, 0.15], [440, 0.25]] }[kind] || [[880, 0.05]];
    let t = audioCtx.currentTime;
    for (const [f, d] of notes) {
      const o = audioCtx.createOscillator(), g = audioCtx.createGain();
      o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + d);
      o.connect(g).connect(audioCtx.destination); o.start(t); o.stop(t + d); t += d * 0.9;
    }
  } catch { }
}
document.addEventListener("click", e => { if (e.target.closest(".btn,#tabs button,.ag,.gear")) beep("click"); });
let lastState = null;
setInterval(() => {
  const st = liveData?.state;
  if (lastState === "MENUS" && st === "PREGAME") beep("found");
  if (lastState === "INGAME" && st === "MENUS") beep("end");
  lastState = st || lastState;
}, 1000);
api("/api/config").then(c => { setCfg = c; applyUi(); }).catch(() => { });

// ================================================================ player profile (from a lobby card)
let profN = {};
async function openProfile(puuid, more) {
  profN[puuid] = more ? (profN[puuid] || 10) + 5 : (profN[puuid] || 10);
  const m = partyData?.members?.find(x => x.puuid === puuid) || {};
  if (!more) modal(`<div class="empty">전적을 분석하는 중… (최근 ${profN[puuid]}경기)</div>`, "wide");
  else { const b = $("#pf-more"); if (b) { b.disabled = true; b.textContent = "불러오는 중…"; } }
  try {
    const p = await api(`/api/val/profile/${puuid}?n=${profN[puuid]}`);
    modal(profileView(p, m), "wide");
    pfMap(p, Object.keys(pfMapsOf(p))[0]);
    api(`/api/val/style/${puuid}`).then(st => { const el = $("#pf-tags"); if (el && st?.tags?.length) el.innerHTML = styleRow(st); }).catch(() => { });
  } catch (e) { modal(errBox(e), "wide"); }
}
const ago = ms => { const s = (Date.now() - ms) / 1000; return s < 3600 ? `${Math.max(1, Math.round(s / 60))}분 전` : s < 86400 ? `${Math.round(s / 3600)}시간 전`
  : new Date(ms).toLocaleDateString("ko-KR"); };
const pfMapsOf = p => { const c = {}; for (const pt of p.points) c[pt.map] = (c[pt.map] || 0) + 1; return Object.fromEntries(Object.entries(c).sort((a, b) => b[1] - a[1])); };

function rrChart(list) {
  if (list.length < 2) return `<div class="sub" style="padding:30px;text-align:center">경쟁전 기록이 부족해요.</div>`;
  const val = r => (r.tier || 0) * 100 + (r.rr || 0);
  const vs = list.map(val), lo = Math.min(...vs) - 20, hi = Math.max(...vs) + 20;
  const W = 820, H = 150, X = i => 20 + i * (W - 40) / (list.length - 1), Y = v => 14 + (H - 28) * (1 - (v - lo) / Math.max(1, hi - lo));
  let d = `M${X(0)},${Y(vs[0])}`;
  for (let i = 1; i < vs.length; i++) { const cx = (X(i - 1) + X(i)) / 2; d += ` C${cx},${Y(vs[i - 1])} ${cx},${Y(vs[i])} ${X(i)},${Y(vs[i])}`; }
  const first = list[0], last = list[list.length - 1], sum = list.slice(1).reduce((a, r) => a + (r.earned || 0), 0);
  const tierLine = Math.floor(vs[vs.length - 1] / 100) * 100;
  return `<svg viewBox="0 0 ${W} ${H}" class="rrsvg"><defs><linearGradient id="rrg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="var(--accent)" stop-opacity=".35"/><stop offset="1" stop-color="var(--accent)" stop-opacity="0"/></linearGradient></defs>
    ${tierLine > lo && tierLine < hi ? `<line x1="20" x2="${W - 20}" y1="${Y(tierLine)}" y2="${Y(tierLine)}" class="tl"/><text x="24" y="${Y(tierLine) - 5}" class="tlt">${esc(tierInfo(tierLine / 100).name)}</text>` : ""}
    <path d="${d} L${X(vs.length - 1)},${H} L${X(0)},${H} Z" fill="url(#rrg)"/><path d="${d}" class="ln"/>
    ${list.map((r, i) => `<circle cx="${X(i)}" cy="${Y(vs[i])}" r="5" class="${(r.earned || 0) >= 0 ? "up" : "down"}"><title>${esc(mapInfo(r.map).name)} ${signed(r.earned || 0)} RR</title></circle>`).join("")}</svg>
    <div class="rr-foot"><span>${esc(tierInfo(first.tier).name)} · ${first.rr} RR</span><span class="rr-sum ${sum >= 0 ? "up" : "down"}">최근 ${list.length - 1}경기 동안 ${signed(sum)} RR</span>
      <span>${esc(tierInfo(last.tier).name)} · ${last.rr} RR</span></div>`;
}

function profileView(p, m) {
  const t = tierInfo(m.tier), pk = tierInfo(m.peak), T = p.totals, F = p.flow, S = p.style;
  const [gn, tag] = (m.name || "").split("#");
  const tracker = gn ? `https://tracker.gg/valorant/profile/riot/${encodeURIComponent(gn + "#" + (tag || ""))}/overview` : "";
  const tile = (v, l, cls = "") => `<div class="pf-tile ${cls}"><b>${v}</b><small>${l}</small></div>`;
  const pw = p.pistol.weapon && D.weapons[p.pistol.weapon];
  const maps = pfMapsOf(p);
  return `<div class="pf">
    <div class="pf-head" style="--art:url('${m.card ? `https://media.valorant-api.com/playercards/${m.card}/wideart.png` : ""}')">
      <div><h1>${esc(gn || "플레이어")}<small>#${esc(tag || "")}</small></h1><div class="sub">· 레벨 ${m.level || "-"}</div></div>
      ${tracker ? `<a class="btn ghost" href="${tracker}" target="_blank" rel="noopener">${IC.ext} Tracker</a>` : ""}</div>
    <div id="pf-tags"></div>
    <div class="pf-top">
      <div class="pf-box">${t.icon ? `<img src="${t.icon}">` : ""}<div><small>현재 티어</small><b style="color:${t.color}">${esc(t.name)}</b><small>${m.rr ?? 0} RR</small></div></div>
      <div class="pf-box">${pk.icon ? `<img src="${pk.icon}">` : ""}<div><small>최고 티어</small><b style="color:${pk.color}">${esc(pk.name)}</b><small>${esc(actLabel(m.peakAct))}</small></div></div>
      <div class="pf-box"><div><small>통계</small><b>${F.hs}% HS · ${F.kd} K/D</b><small>이번 시즌 ${m.wins ?? 0}승 (${m.games ?? 0}판)</small></div></div></div>

    <div class="pf-sec">RR 기록</div><div class="card">${rrChart(p.rr)}</div>

    <div class="pf-sec">최근 매치 성적</div>
    <div class="pf-two"><div class="card pf-kda"><div><b class="k">${T.k}</b><i>/</i><b class="d">${T.d}</b><i>/</i><b class="a">${T.a}</b></div><small>K/D/A · ${p.counted}경기 (데스매치 제외)</small></div>
      <div class="card pf-season"><small>시즌 전적</small><div><b>${m.wins ?? 0}</b><span>/${m.games ?? 0}</span></div></div></div>
    <div class="pf-label">흐름</div>
    <div class="pf-grid5">${tile(F.kd, "K/D")}${tile(F.kda, "KDA")}${tile(F.hs + "%", "헤드샷")}${tile(F.adr, "라운드당 피해량")}${tile(F.acs, "전투 점수")}</div>
    <div class="pf-label">전적</div>
    <div class="pf-grid5">${tile(`<span class="w">${T.wins}</span>–<span class="l">${T.losses}</span>`, "승–패")}</div>
    <div class="pf-label">라운드 통계</div>
    <div class="pf-grid5">${tile(T.rounds, "라운드")}${tile(T.fk, "첫 킬")}${tile(T.multi, "멀티킬 (3킬+)")}${tile(T.plants, "스파이크 설치")}${tile(T.defuses, "스파이크 해체")}</div>
    ${p.weapons.length ? `<div class="pf-label">무기 의존도</div>${p.weapons.map(w => `<div class="pf-wbar"><b>${esc(w.name)}</b>
      <div class="track"><i style="width:${Math.max(w.kill, w.buy)}%"></i></div><span><b>${w.kill}%</b> 킬</span><span title="${w.buyRounds}라운드에서 구매"><b>${w.buy}%</b> 구매</span></div>`).join("")}
      <p class="sub">구매 단계가 있는 경기 · ${T.k}킬 · ${p.econRounds}라운드 기준</p>` : ""}

    <div class="pf-sec">개별 매치</div>
    <div class="pf-matches">${p.matches.map(x => {
      const res = x.won === true ? "win" : x.won === false ? "loss" : "draw";
      const ti = tierInfo(x.tier);
      return `<div class="pf-m ${res}" onclick="openMatch('${x.id}')"><div class="mi"><b>${esc(mapInfo(x.map).name)}</b><small>${ago(x.start)}</small>
          <em>${x.place ? `${x.of}명 중 ${x.place}위` : x.won === true ? "승리" : x.won === false ? "패배" : "무승부"}${x.score ? ` ${x.score[0]}:${x.score[1]}` : ""} · ${esc(QUEUES[x.queue] ?? x.queue)}</em></div>
        <div class="kda"><b class="k">${x.k}</b><i>/</i><b class="d">${x.d}</b><i>/</i><b class="a">${x.a}</b></div>
        <div class="chips4">${[["ADR", x.adr], ["HS", x.hs != null ? x.hs + "%" : null], ["ACS", x.acs], ["라운드", x.rounds]].map(([l, v]) => `<div><b>${v ?? "—"}</b><small>${l}</small></div>`).join("")}</div>
        <div class="rk">${ti.icon && x.tier ? `<img src="${ti.icon}">` : ""}<small>${x.tier ? esc(ti.name) : ""}</small></div>
        <img class="ag" src="${agentImg(x.agent)}">${x.rr != null ? `<span class="rrc ${x.rr >= 0 ? "up" : "down"}">${signed(x.rr)}</span>` : ""}</div>`;
    }).join("")}</div>
    <button class="btn pf-more" id="pf-more" onclick="openProfile('${p.puuid}', true)" ${p.n >= 30 ? "disabled" : ""}>5개 더 불러오기</button>

    <div class="pf-sec">플레이 스타일</div>
    <div class="pf-grid6">${tile(S.firstDuel + "%", "첫 교전 참여")}${tile(S.firstDuelWin + "%", "첫 교전 승리")}${tile(S.firstDeath + "%", "먼저 죽음")}
      ${tile(S.tradedDeath + "%", "트레이드된 죽음")}${tile(S.tradeKill + "%", "트레이드 킬")}${tile(`${S.clutchWins}<span class="of">/${S.clutchTries}</span>`, "클러치")}
      ${tile(S.killsPerRound, "라운드당 킬")}</div>
    ${p.pistol.rounds ? `<p class="pf-note">피스톨 라운드: 주로 ${pw ? esc(pw.name) : "기본 권총"} (${p.pistol.rounds}회 중 ${p.pistol.weaponCount}회), 실드 ${p.pistol.shield}%</p>` : ""}
    ${Object.keys(maps).length ? `<div class="pf-label">맵별 위치</div>
      <div class="pf-maptabs">${Object.entries(maps).map(([id, n]) => `<button data-map="${id}" onclick='pfMap(window.__pf, ${JSON.stringify(id)})'>${esc(mapInfo(id).name)} <small>${n}</small></button>`).join("")}</div>
      <div class="pf-mapwrap"><div class="pf-mini" id="pf-mini"></div><div id="pf-mapinfo"></div></div>
      <div class="pf-legend"><span><i class="first"></i>첫 킬 시점 위치</span><span><i class="death"></i>죽음</span><span><i class="kill"></i>킬</span><span><i class="op"></i>오퍼 킬</span></div>` : ""}
    <p class="sub">${p.count}경기 기준. Riot 경기 데이터에서 나온 경향이고, 위치는 킬이 일어난 순간에만 기록돼요.</p>
  </div>`;
}

function pfMap(p, mapId) {
  window.__pf = p;
  const box = $("#pf-mini"), infoEl = $("#pf-mapinfo");
  if (!box || !mapId) return;
  document.querySelectorAll(".pf-maptabs button").forEach(b => b.classList.toggle("on", b.dataset.map === mapId));
  const mi = mapInfo(mapId);
  const pts = p.points.filter(x => x.map === mapId);
  const toMini = pt => mi.xm ? [pt.y * mi.xm + mi.xa, pt.x * mi.ym + mi.ya] : null;   // valorant-api minimap transform
  const near = pt => { let best = null, bd = Infinity; for (const c of mi.callouts || []) { const d = (c.x - pt.x) ** 2 + (c.y - pt.y) ** 2; if (d < bd) { bd = d; best = c; } } return best; };
  box.innerHTML = `${mi.mini ? `<img src="${mi.mini}">` : ""}${pts.map(pt => { const c = toMini(pt); return c ? `<i class="${pt.kind}" style="left:${c[0] * 100}%;top:${c[1] * 100}%"></i>` : ""; }).join("")}`;
  const share = side => {
    const list = pts.filter(x => x.kind === "first" && x.side === side), cnt = {};
    for (const pt of list) { const r = near(pt)?.region || "?"; cnt[r] = (cnt[r] || 0) + 1; }
    const tot = list.length || 1, cols = { A: "#f2b14e", B: "#5b9bff", C: "#c86bfa", Mid: "#3ec7b0" };
    const parts = Object.entries(cnt).sort((a, b) => b[1] - a[1]);
    return list.length ? `<div class="pf-side"><small>${side === "defense" ? "수비" : "공격"}</small>
      <div class="stack">${parts.map(([r, n]) => `<i style="width:${100 * n / tot}%;background:${cols[r] || "#777"}"></i>`).join("")}</div>
      <div class="lg">${parts.map(([r, n]) => `<span><i style="background:${cols[r] || "#777"}"></i>${esc(r)} ${Math.round(100 * n / tot)}%</span>`).join("")}<span class="sub">${list.length}라운드</span></div></div>` : "";
  };
  const top = kind => { const cnt = {}; for (const pt of pts.filter(x => x.kind === kind || (kind === "kill" && x.kind === "op"))) { const n = near(pt)?.name; if (n) cnt[n] = (cnt[n] || 0) + 1; }
    return Object.entries(cnt).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([n, c]) => `<b>${esc(n)}</b> <small>${c}×</small>`).join(" · ") || "-"; };
  const plants = {}; for (const pl of p.plants.filter(x => x.map === mapId)) plants[pl.site] = (plants[pl.site] || 0) + 1;
  infoEl.innerHTML = `${share("defense")}${share("attack")}
    <div class="pf-kv"><small>스파이크 설치</small><div>${Object.entries(plants).map(([s, n]) => `<b>${esc(s)}</b> <small>${n}×</small>`).join(" · ") || "-"}</div></div>
    <div class="pf-kv"><small>자주 죽는 곳</small><div>${top("death")}</div></div>
    <div class="pf-kv"><small>자주 킬하는 곳</small><div>${top("kill")}</div></div>
    <div class="pf-kv"><small>오퍼 킬</small><div>${top("op")}</div></div>`;
}

// ---------------- top bar: session record + popover
let sessionData = null;
async function pollSession() {
  if (!status.riot) { $("#record").classList.add("hidden"); return; }
  try {
    sessionData = await api("/api/val/session");
    const s = sessionData;
    $("#record").classList.toggle("hidden", !s.games.length);   // only while a session is going
    $("#record .wl").innerHTML = `<b class="w">${s.wins}</b><em>–</em><b class="l">${s.losses}</b>`;
    const rr = $("#record .rr");
    rr.textContent = s.hasRR ? `${s.rr >= 0 ? "+" : "−"}${Math.abs(s.rr)} RR` : "";
    rr.className = "rr " + (s.rr >= 0 ? "up" : "down");
    rr.style.display = s.hasRR ? "" : "none";
    if (!$("#session").classList.contains("hidden")) renderSession();
  } catch { }
}
function renderSession() {
  const s = sessionData, box = $("#session");
  if (!s) { box.innerHTML = `<div class="empty">불러오는 중…</div>`; return; }
  const since = s.since ? new Date(s.since).toLocaleTimeString("ko-KR", { hour: "numeric", minute: "2-digit" }) : "";
  box.innerHTML = `<h3>세션</h3><div class="ss-sub">${s.games.length ? `${s.games.length}경기 · ${since}부터` : "진행 중인 세션이 없어요"}</div>
    <div class="ss-tiles"><div><small>전적</small><b><span class="w">${s.wins}</span><em>–</em><span class="l">${s.losses}</span></b></div>
      <div><small>RR</small><b class="${s.rr >= 0 ? "w" : "l"}">${s.hasRR ? signed(s.rr) : "—"}</b></div>
      <div><small>연속</small><b class="${s.streak?.kind === "W" ? "w" : "l"}">${s.streak ? `${s.streak.n}${s.streak.kind === "W" ? "연승" : "연패"}` : "—"}</b></div></div>
    <div class="ss-list">${s.games.map(g => `<div class="ss-g" onclick="openMatch('${g.id}');$('#session').classList.add('hidden')">
      <span class="res ${g.result === "W" ? "w" : g.result === "L" ? "l" : "n"}">${esc(g.result)}</span><img src="${agentImg(g.agent)}">
      <div class="mi"><b>${esc(mapInfo(g.map).name)}</b><small>${esc(QUEUES[g.queue] ?? g.queue)}${g.score ? ` · ${g.score[0]}–${g.score[1]}` : ""}</small></div>
      <span class="kda">${g.k}/${g.d}/${g.a}</span><span class="rrv ${g.rr >= 0 ? "w" : "l"}">${g.rr != null ? signed(g.rr) : ""}</span></div>`).join("")}</div>
    <p class="ss-foot">매치 없이 3시간이 지나면 세션이 끝나요. 경기 기록은 Riot에서 가져와요.</p>`;
}
function toggleSession(e) {
  e.stopPropagation();
  const box = $("#session");
  box.classList.toggle("hidden");
  if (!box.classList.contains("hidden")) { renderSession(); pollSession(); }
}
document.addEventListener("click", e => { if (!e.target.closest("#session")) $("#session")?.classList.add("hidden"); });
function toggleSound() {
  const on = !(((setCfg || {}).ui || {}).sound !== false);
  api("/api/config", { ui: { sound: on } }).then(c => { setCfg = c; syncSoundBtn(); if (on) beep("click"); });
}
function syncSoundBtn() { const on = ((setCfg || {}).ui || {}).sound !== false; document.querySelectorAll("#soundBtn,.ws-sound").forEach(b => { b.innerHTML = on ? IC.sound : IC.mute; b.classList.toggle("muted", !on); }); }
setTimeout(() => { pollSession(); syncSoundBtn(); }, 2500);
setInterval(pollSession, 60000);


// ================================================================ VALORANT / League mode
// League gets its own screen: it shows up by itself when the League client opens (and VALORANT isn't running).
let mode = "val", lolSeen = false, modeLocked = false;
function setMode(m, manual) {
  if (manual) modeLocked = true;
  mode = m;
  document.body.classList.toggle("mode-lol", m === "lol");
  const first = document.querySelector(`#tabs button[data-mode="${m}"]`);
  if (first && !document.querySelector(`#tabs button.on[data-mode="${m}"]`)) first.click();
  $("#modeBtn").innerHTML = m === "lol" ? `${IC.diamond} VALORANT` : `${IC.diamond} League`;
}
function syncMode() {
  const lolOn = status.league != null;
  $("#modeBtn").classList.toggle("hidden", !lolOn);      // League switch only exists while the League client is open
  const valOn = status.valorant && status.valorant !== "CLOSED";
  if (!lolOn) {                                           // no League client -> always the VALORANT screen
    modeLocked = false;
    if (mode === "lol") setMode("val");
  } else if (!lolSeen && !valOn && !modeLocked && mode !== "lol") setMode("lol");
  lolSeen = lolOn;
}


// ================================================================ round flow (match analysis)
const RESULT_KO = { "Eliminated": "섬멸", "Bomb detonated": "스파이크 폭발", "Bomb defused": "스파이크 해제", "Round timer expired": "시간 초과", "Surrendered": "항복" };
const RESULT_ICON = { "Eliminated": IC.x, "Bomb detonated": IC.spark, "Bomb defused": IC.shield, "Round timer expired": IC.clock, "Surrendered": IC.flag };
const BUY_KO = { "Pistol": "Pistol", "Eco": "Eco", "Half Buy": "Half Buy", "Full Buy": "Full Buy" };
function flowSection(a, myTeam) {
  window.__flowTeam = myTeam;
  const halves = [0, 1, 2].map(h => a.rounds.filter(r => r.half === h)).filter(x => x.length);
  const label = ["전반전", "후반전", "연장전"];
  window.__flow = a.rounds;
  const pick = a.rounds.findIndex(r => r.ceremony && /Ace|Clutch/.test(r.ceremony));
  return `<section class="card flow2"><div class="card-head"><span>경기 흐름</span><span>라운드를 누르거나 마우스를 올려 보세요</span></div>
    <div class="fl-wrap"><div class="fl-grid">${halves.map((rs, hi) => {
      const won = rs.filter(r => r.winner === myTeam).length;
      return `<div class="fl-half"><div class="fl-lbl"><small>${label[hi]}</small><b>${rs[0].side === "attack" ? "공격" : "수비"}</b>
        <span><i class="w">${won}</i>:<i>${rs.length - won}</i></span></div>
        <div class="fl-rounds">${rs.map(r => { const idx = a.rounds.indexOf(r); const special = r.ceremony && /Ace|Clutch|TeamAce/.test(r.ceremony) || r.myKills >= 4;
          return `<button class="fl-r ${r.winner === myTeam ? "w" : "l"} ${special ? "star" : ""}" onmouseenter="flowShow(${idx})" onclick="flowShow(${idx})">
            <small>${r.n + 1}</small><i>${RESULT_ICON[r.result] || "•"}</i><em>${"•".repeat(Math.min(r.myKills, 5))}</em></button>`; }).join("")}</div></div>`;
    }).join("")}
      <div class="fl-legend"><span><i class="w"></i>승리</span><span><i class="l"></i>패배</span><span><b>•</b> 내 킬</span><span><i class="star"></i>Ace · Clutch · 4K</span></div></div></div>
    <div class="fl-detail" id="fl-detail">${flowDetail(a.rounds[pick >= 0 ? pick : a.rounds.length - 1], myTeam)}</div></section>`;
}
function flowDetail(r, myTeam) {
  if (!r) return "";
  const won = r.winner === myTeam;
  return `<div class="fd-top"><b>${r.n + 1}라운드</b><span class="fd-res ${won ? "w" : "l"}">${won ? "승리" : "패배"}</span><span class="sub">${r.side === "attack" ? "공격" : "수비"}</span>
      <span class="fd-score">${r.score[0]} : ${r.score[1]}</span></div>
    <div class="fd-grid"><div><small>결정 요인</small><b>${RESULT_ICON[r.result] || ""} ${esc(RESULT_KO[r.result] || r.result || "-")}</b></div>
      <div><small>구매</small><b>${r.buy && r.buy[0] ? `${BUY_KO[r.buy[0]]} 대 ${BUY_KO[r.buy[1]]}` : "-"}</b></div>
      <div><small>내 킬</small><b>${r.myKills}</b></div>
      <div><small>나</small><b class="${r.died ? "l" : "w"}">${r.died ? "사망" : "생존"}${r.planter ? " · 설치" : ""}${r.defuser ? " · 해체" : ""}</b></div></div>
    ${r.ceremony && r.ceremony !== "CeremonyDefault" ? `<div class="fd-cer">${esc(r.ceremony.replace("Ceremony", ""))}</div>` : ""}`;
}
function flowShow(i) {
  const myTeam = (window.__flowTeam);
  const box = document.getElementById("fl-detail");
  if (box && window.__flow) box.innerHTML = flowDetail(window.__flow[i], myTeam);
  document.querySelectorAll(".fl-r").forEach((b, k) => b.classList.toggle("on", k === i));
}


// ================================================================ League post-game analysis
const itemIcon = id => id ? `https://ddragon.leagueoflegends.com/cdn/${D.ddVer || "15.1.1"}/img/item/${id}.png` : "";
function lolAnalysisView(a, inline) {
  window.__lolm = a.minutes;                       // for the per-minute detail panel
  const me = a.players.find(p => p.pid === a.me) || {};
  const champ = D.champs[me.champ] || {};
  const whipG = GRADE(me.vsLobby), rg = a.riotGrade || "";          // Riot's own grade (A+, S, ...) when the client gave it
  const g = rg || whipG, gcol = GRADE_COL[rg ? rg[0] : whipG] || "#f2c14e";
  const won = a.won;
  const when = new Date(a.start).toLocaleString("ko-KR", { weekday: "short", hour: "numeric", minute: "2-digit" });
  const maxDev = Math.max(30, ...a.players.map(p => Math.abs(p.vsLobby)));
  const xOf = p => 4 + 92 * (0.5 + p.vsLobby / maxDev / 2);
  const place = (list, dir) => { const rows = []; return list.sort((x, y) => xOf(x) - xOf(y)).map(p => { const x = xOf(p); let r = 0; while ((rows[r] ?? -99) > x - 6) r++; rows[r] = x;
    const isMe = p.pid === a.me; return `<img class="dot ${p.team === a.myTeam ? "ally" : "enemy"} ${isMe ? "me" : ""}" src="${champIcon(p.champ)}" style="left:${x}%;top:calc(50% + ${dir * (isMe ? 30 : 28 + r * 40)}px)" title="${esc(p.name)} ${signed(p.vsLobby)}%">`; }).join(""); };
  const tile = (l, v, sub) => `<div class="stat"><div class="lbl">${l}</div><div class="val">${v}</div>${sub ? `<div class="subv">${sub}</div>` : ""}</div>`;
  const O = a.objectives;
  const objRow = (label, k) => { const o = O.ours[k] || 0, t = O.theirs[k] || 0, tot = o + t;
    return `<div class="obj"><span>${label}</span><b class="a">${o}</b><div class="track"><i style="width:${tot ? 100 * o / tot : 50}%"></i></div><b class="e">${t}</b></div>`; };
  const fmtK = n => n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, "") + "k" : n;
  const maxDmg = Math.max(...a.players.map(p => p.dmg), 1);
  const table = tid => `<div class="sb-head"><b class="${tid === a.myTeam ? "ally" : "enemy"}">${tid === a.myTeam ? "우리 팀" : "상대 팀"}</b><span class="big-n">${a.players.filter(p => p.team === tid).reduce((s, p) => s + p.k, 0)}</span></div>
    <table class="sb lsb"><tr><th>플레이어</th><th>등급</th><th>K / D / A</th><th>CS</th><th>GOLD</th><th>피해량</th><th>시야</th><th>ITEMS</th></tr>
    ${a.players.filter(p => p.team === tid).map(p => { const pg = GRADE(p.vsLobby); return `<tr class="${p.pid === a.me ? "me" : ""}">
      <td><span class="chl"><img src="${champIcon(p.champ)}"><i>${p.level}</i></span><span class="posi">${POS_ICON[p.pos] || ""}</span>${esc(p.name)}
        ${p.pid === a.me ? `<span class="mini me">나</span>` : ""}${p.matchMvp ? `<span class="mini mvp">MVP</span>` : p.teamMvp ? `<span class="mini tmvp">TEAM MVP</span>` : ""}</td>
      <td><span class="gchip" style="--g:${GRADE_COL[pg]}">${pg}</span> <span class="sub">${signed(p.vsLobby)}%</span></td>
      <td><b>${p.k} / ${p.d} / ${p.a}</b></td><td>${p.cs}</td><td>${fmtK(p.gold)}</td>
      <td><span class="dmgbar"><i style="width:${100 * p.dmg / maxDmg}%"></i><b>${fmtK(p.dmg)}</b></span></td><td>${p.vision}</td>
      <td class="items">${p.items.map((it, i) => `<span class="it ${i === 6 ? "tr" : ""}">${it ? `<img src="${itemIcon(it)}">` : ""}</span>`).join("")}</td></tr>`; }).join("")}</table>`;
  const maxGap = Math.max(1000, ...a.minutes.map(m => Math.abs(m.diff)));
  return `<div class="an lolan">
    <section class="an-hero ${won ? "win" : "loss"}" style="--map:url('${splash(me.champ)}')">
      <div class="an-left"><div class="eyebrow"><i></i>매치 분석 · ${esc((a.map || "").toUpperCase())}</div>
        <div class="result">${won ? "승리" : "패배"}</div>
        <div class="score"><b class="${won ? "w" : ""}">${a.score[0]}</b><span>:</span><b class="${won ? "" : "l"}">${a.score[1]}</b></div>
        <div class="chips"><span>${esc(a.queue)}</span><span>${esc(a.map)}</span><span>${Math.round(a.duration / 60)}분</span><span>${esc(when)}</span></div></div>
      <div class="an-right" style="margin-right:0"><div class="pname">${esc(me.name)} ${me.matchMvp ? `<span class="mvp-badge">${IC.crown} 매치 MVP</span>` : me.teamMvp ? `<span class="mvp-badge">팀 MVP</span>` : ""}</div>
        <div class="prole">${esc(champ.name || "")} · ${(me.pos || "").replace(/^./, c => c.toUpperCase())}</div>
        <div class="kda"><b>${me.k}</b><i>/</i><b>${me.d}</b><i>/</i><b>${me.a}</b><span class="acs">CS ${me.cs}</span></div></div>
      <div class="hero-actions">${inline ? `<button class="btn ghost" onclick="lolClosePost()">${IC.back} 로비로 돌아가기</button>` : `<button class="btn ghost" data-close>${IC.back} 닫기</button>`}</div></section>
    <div class="an-grid">
      <section class="card"><div class="card-head"><span>내 퍼포먼스</span></div>
        <div class="perf"><div class="ring" style="--g:${gcol}"><b>${esc(g)}</b><small>${rg ? "Riot 등급" : signed(me.vsLobby) + " %"}</small></div>
          <div><h3 class="perf-title">로비 평균보다 ${Math.abs(me.vsLobby)}% ${me.vsLobby >= 0 ? "높음" : "낮음"}</h3><div class="perf-sub">매치 ${a.players.length}명 중 ${me.place}위${rg ? ` · Whip 점수 ${whipG}` : ""}</div>
            <div class="perf-note">${rg ? "큰 글자는 Riot이 매긴 등급이에요. " : ""}Whip 점수는 KDA, 킬 관여율, 피해량, 골드, CS, 시야를 이 판의 다른 플레이어와 비교한 결과예요. Riot 등급과 계산 방식이 달라서 다를 수 있어요.</div></div></div>
        <div class="dist"><div class="axis"></div><div class="mid"><span>로비 평균</span></div>
          ${place(a.players.filter(p => p.team === a.myTeam && p.pid !== a.me), -1)}${place(a.players.filter(p => p.team !== a.myTeam), 1)}${place([me], -1)}</div>
        <div class="legend"><span><i class="ally"></i>우리 팀</span><span><i class="enemy"></i>상대 팀</span><span><i class="me"></i>나</span></div>
        <div class="stats">${tile("K / D / A", `${me.k}/${me.d}/${me.a}`, `KDA ${me.kda}`)}${tile("킬 관여율", me.kp + "%")}
          ${tile("피해량", me.dmg.toLocaleString(), `팀의 ${me.dmgShare}% · ${a.perMin.dmg}/min`)}${tile("GOLD", me.gold.toLocaleString(), `${a.perMin.gold}/min`)}
          ${tile("CS", me.cs, `${a.perMin.cs}/min`)}${tile("시야", me.vision)}${tile("받은 피해량", me.taken.toLocaleString())}
          ${tile("MULTIKILLS", me.multi >= 2 ? { 2: "더블", 3: "트리플", 4: "쿼드라", 5: "펜타" }[Math.min(me.multi, 5)] : "—")}</div></section>
      <section class="card"><div class="card-head"><span>하이라이트</span></div>
        <div class="hls">${a.highlights.map(h => `<div class="hl ${h.kind}"><i>${{ mvp: IC.crown, ace: IC.spark, fk: IC.arrow }[h.kind] || "•"}</i>${esc(h.text)}</div>`).join("") || `<div class="sub">이번엔 눈에 띄는 순간이 없네요 – 다음 경기에서!</div>`}</div>
        <div class="card-sub">오브젝트 (우리 팀 : 상대)</div>
        ${objRow("포탑", "tower")}${objRow("드래곤", "dragon")}${objRow("바론", "baron")}${objRow("전령", "herald")}${objRow("공허 유충", "grubs")}${objRow("억제기", "inhib")}</section></div>
    ${a.minutes.length ? `<section class="card"><div class="card-head"><span>골드 격차</span><span>분을 누르거나 마우스를 올려 보세요</span></div>
      <div class="gold">${a.minutes.map(m => { const h = 46 * Math.abs(m.diff) / maxGap; return `<button class="gm" onmouseenter="lolMinute(${m.m})" onclick="lolMinute(${m.m})">
        <span class="up">${m.diff > 0 ? `<i style="height:${h}px"></i>` : ""}</span><span class="dn">${m.diff < 0 ? `<i style="height:${h}px"></i>` : ""}</span>
        <em>${m.events.filter(e => ["kill", "death"].includes(e)).map(e => `<b class="${e}"></b>`).join("")}</em><small>${m.m}</small></button>`; }).join("")}</div>
      <div class="legend"><span><i class="ally"></i>우리 팀 우세</span><span><i class="enemy"></i>상대 팀 우세</span><span><b style="color:#ff6b7a">●</b> 내 킬 · <b>■</b> 내 데스</span></div>
      <div class="gm-detail" id="gm-detail"></div></section>` : ""}
    <section class="card"><div class="card-head"><span>SCOREBOARD</span></div>${table(a.myTeam)}${midStrip(a)}${table(a.players.find(p => p.team !== a.myTeam)?.team)}</section>
  </div>`;
}
// between the two scoreboards (like OP.GG): objectives of each team, total gold and total kills
function midStrip(a) {
  const O = a.objectives || { ours: {}, theirs: {} };
  const sum = (tid, k) => a.players.filter(p => p.team === tid).reduce((s, p) => s + (p[k] || 0), 0);
  const other = a.players.find(p => p.team !== a.myTeam)?.team;
  const bar = (label, x, y) => { const t = x + y; return `<div class="ms-bar"><i style="width:${t ? 100 * x / t : 50}%"></i><span class="l">${x.toLocaleString()}</span><b>${label}</b><span class="r">${y.toLocaleString()}</span></div>`; };
  const NAMES = [["tower", "포탑"], ["dragon", "용"], ["baron", "바론"], ["herald", "전령"], ["grubs", "유충"], ["inhib", "억제기"]];
  const chips = (o, cls) => `<div class="ms-obj ${cls}">${NAMES.map(([k, n]) => `<span class="${o[k] ? "on" : ""}" title="${n}"><small>${n}</small><b>${o[k] || 0}</b></span>`).join("")}</div>`;
  return `<div class="ms">${chips(O.ours, "a")}<div class="ms-bars">${bar("총 골드", sum(a.myTeam, "gold"), sum(other, "gold"))}${bar("총 킬", sum(a.myTeam, "k"), sum(other, "k"))}</div>${chips(O.theirs, "e")}</div>`;
}
const EV_KO = { kill: "킬", death: "데스", assist: "어시스트", our_tower: "포탑 파괴", their_tower: "포탑 잃음", our_dragon: "드래곤 처치", their_dragon: "상대 드래곤",
  our_baron_nashor: "바론 처치", their_baron_nashor: "상대 바론", our_riftherald: "전령 처치", their_riftherald: "상대 전령", our_horde: "공허 유충", their_horde: "상대 공허 유충" };
function lolMinute(i) {
  const m = (window.__lolm || [])[i], box = document.getElementById("gm-detail");
  if (!m || !box) return;
  document.querySelectorAll(".gm").forEach((b, k) => b.classList.toggle("on", k === i));
  const ev = m.events.map(e => EV_KO[e] || e);
  box.innerHTML = `<div class="fd-top"><b>${m.m}분</b><span class="fd-res ${m.diff >= 0 ? "w" : "l"}">골드 ${m.diff >= 0 ? "+" : ""}${m.diff.toLocaleString()}</span></div>
    <div class="fd-grid"><div><small>지금까지 나</small><b>${m.gold.toLocaleString()} Gold · ${m.cs} CS · Lvl ${m.level}</b></div><div><small>K / D / A</small><b>${m.kda.join(" / ")}</b></div>
    <div><small>이벤트</small><b>${ev.length ? esc(ev.join(", ")) : "특별한 일 없음"}</b></div></div>`;
}


// ================================================================ matchup build (OP.GG)
const BUILD = { key: null, data: null, opp: null, all: true, variant: "popular", err: null, loading: false, appliedKey: null };   // default: build against everyone
const CD = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default";
const cdPath = p => p ? CD + p.toLowerCase().replace("/lol-game-data/assets", "") : "";
async function loadLolStatic() {
  if (D.perks) return;
  const get = u => fetch(u).then(r => r.json()).catch(() => []);
  const [perks, styles, spells] = await Promise.all([get(CD + "/v1/perks.json"), get(CD + "/v1/perkstyles.json"), get(CD + "/v1/summoner-spells.json")]);
  D.perks = {}; D.styles = {}; D.spells = {};
  for (const p of perks) D.perks[p.id] = { name: p.name, icon: cdPath(p.iconPath) };
  for (const st of styles.styles || []) D.styles[st.id] = { name: st.name, icon: cdPath(st.iconPath) };
  for (const sp of spells) D.spells[sp.id] = { name: sp.name, icon: cdPath(sp.iconPath) };
}

// ---- OP.GG champion-page details under the matchup build: tier, skill order, item stages, counters
function mbExtra(x) {
  if (!x) return "";
  const num = n => (n || 0).toLocaleString();
  const itemRow = it => `<div class="mx-it"><span class="mx-ic">${(it.ids || []).map(id => `<img class="itm" src="${itemIcon(id)}">`).join(`<i class="arr">›</i>`)}</span>
    <span class="mx-st"><small>승률</small><b class="${it.win >= 50 ? "up" : "down"}">${it.win}%</b></span><span class="mx-st"><small>픽률</small><b>${it.pick}%</b></span>
    <span class="mx-g">${num(it.play)} 게임</span></div>`;
  const stage = (title, list) => list && list.length ? `<div class="mx-col"><h4>${title}</h4>${list.map(itemRow).join("")}</div>` : "";
  const cnt = (title, list, cls) => list && list.length ? `<div class="mx-cnt ${cls}"><h4>${title}</h4><div class="mx-cl">${list.map(c => `<div class="mx-c">
    <img src="${champIcon(c.champ)}" alt=""><b>${esc(c.name || "")}</b><span class="${c.win >= 50 ? "up" : "down"}">${c.win}%</span><small>${num(c.play)} 게임</small></div>`).join("")}</div></div>` : "";
  const order = x.skillOrder || [];
  const TIER = { 1: "OP", 2: "1티어", 3: "2티어", 4: "3티어", 5: "4티어", 6: "5티어" };
  return `<div class="mx">
    ${x.tier ? `<div class="mx-stats"><span class="mx-tier t${x.tier}">${TIER[x.tier] || x.tier + "티어"}</span>
      <div><small>승률</small><b>${x.win}%</b></div><div><small>픽률</small><b>${x.pick}%</b></div><div><small>밴률</small><b>${x.ban}%</b></div>
      <div><small>KDA</small><b>${x.kda ?? "-"}</b></div><div><small>표본</small><b>${num(x.play)}</b></div></div>` : ""}
    ${order.length ? `<div class="mx-sec"><h4>스킬 빌드 <small>${x.skillWin}% · ${num(x.skillPlay)} 게임</small></h4>
      <div class="mx-sk">${order.map((k, i) => `<span class="skc ${k}" title="${i + 1}레벨"><i>${i + 1}</i>${k}</span>`).join("")}</div></div>` : ""}
    ${x.core ? `<div class="mx-sec"><h4>코어 아이템</h4>${itemRow(x.core)}</div>` : ""}
    <div class="mx-stages">${stage("4번째 아이템", x.item4)}${stage("5번째 아이템", x.item5)}${stage("6번째 아이템", x.item6)}</div>
    <div class="mx-cnts">${cnt("유리한 챔피언", x.strong, "good")}${cnt("불리한 챔피언", x.weak, "bad")}</div></div>`;
}
function buildPanel(c) {
  const me = c.me || {};
  const all = !!BUILD.all;                                   // "vs 전체": the usual build against everyone
  const opp = all ? 0 : BUILD.opp && c.enemies.some(e => e.champ === BUILD.opp) ? BUILD.opp : c.opponentGuess;
  const key = me.champ && (opp || all) && me.pos ? `${me.champ}-${opp || 0}-${me.pos}` : null;
  if (key && key !== BUILD.key && !BUILD.loading) fetchBuild(me.champ, opp, me.pos, key);
  const head = `<div class="mb-head"><span class="bar"></span><h2>매치업 빌드</h2><span class="sub">OP.GG</span></div>`;
  if (!me.champ) return head + `<div class="mb-empty">${c.live ? "내 챔피언을 아직 확인하지 못했어요." : "챔피언을 고르면 매치업 빌드가 나와요."}</div>`;
  if (false) return head + `<div class="mb-empty">챔피언을 고르면 매치업 빌드가 나와요.</div>`;
  if (!me.pos) return head + `<div class="mb-empty">라인이 정해지지 않은 모드라 매치업 빌드를 고를 수 없어요.</div>`;
  if (!opp && !all) return head + `<div class="mb-empty">상대 챔피언이 공개되면 맞춤 빌드가 나와요.<br><button class="btn" onclick="BUILD.all=true;lolSig='';renderers.lol(true)">전체 상대 기준으로 보기</button></div>`;
  if (BUILD.err && BUILD.key === key) return head + `<div class="mb-empty">빌드를 불러오지 못했어요: ${esc(BUILD.err)}</div>`;
  if (!BUILD.data || BUILD.key !== key) return head + `<div class="mb-empty">OP.GG에서 불러오는 중…</div>`;
  const d = BUILD.data, b = d[BUILD.variant];
  const ic = (src, cls = "", t = "") => src ? `<img class="${cls}" src="${src}" title="${esc(t)}">` : "";
  const items = ids => (ids || []).map(id => ic(itemIcon(id), "itm")).join(`<i class="arr">›</i>`);
  const applied = BUILD.appliedKey === key + BUILD.variant;
  const r = b.rune;
  return head + `
    <div class="mb-vs"><img src="${champIcon(me.champ)}"><div><b>${esc(d.me)}</b><small>${(me.pos || "").toUpperCase()}</small></div><span class="vs">VS</span>
      ${all ? `<span class="mb-all">${IC.users}</span>` : `<img src="${champIcon(opp)}">`}<div><b>${esc(all ? "전체" : d.opponent)}</b><small>${all ? "모든 상대" : BUILD.opp ? "선택" : "추정"}</small></div>
      ${d.vs ? `<div class="wr"><b class="${d.vs.win >= 50 ? "up" : "down"}">${d.vs.win}%</b><small>${d.vs.play.toLocaleString()}게임</small></div>` : ""}</div>
    ${applied ? `<div class="mb-ok">${IC.check} 적용됨: ${esc(all ? "전체" : d.opponent)} 상대 ${BUILD.variant === "best" ? "최고 승률" : "인기"}</div>` : ""}
    <div class="mb-opp"><small>상대</small><button class="all ${all ? "on" : ""}" title="전체 상대" onclick="BUILD.all=true;lolSig='';renderers.lol(true)">전체</button>${c.enemies.filter(e => e.champ).map(e => `<button class="${!all && e.champ === opp ? "on" : ""}" onclick="BUILD.all=false;BUILD.opp=${e.champ};lolSig='';renderers.lol(true)">${ic(champIcon(e.champ))}</button>`).join("")}</div>
    <div class="mb-var" ${d.overall ? 'style="display:none"' : ""}>${[["popular", "인기"], ["best", "최고 승률"]].map(([v, t]) => `<button class="${BUILD.variant === v ? "on" : ""}" onclick="BUILD.variant='${v}';lolSig='';renderers.lol(true)">
      <b>${t}</b><small>${d[v].win}% · ${d[v].play.toLocaleString()}</small></button>`).join("")}</div>
    <div class="mb-grid">
      <div><div class="lbl">룬</div><div class="mb-runes">${ic(D.perks?.[r.primaryIds[0]]?.icon, "key", D.perks?.[r.primaryIds[0]]?.name)}
        <div><div class="row">${ic(D.styles?.[r.primary]?.icon, "sty")}${r.primaryIds.slice(1).map(id => ic(D.perks?.[id]?.icon, "", D.perks?.[id]?.name)).join("")}</div>
        <div class="row">${ic(D.styles?.[r.secondary]?.icon, "sty")}${r.secondaryIds.map(id => ic(D.perks?.[id]?.icon, "", D.perks?.[id]?.name)).join("")}
          <span class="shards">${r.shards.map(id => ic(D.perks?.[id]?.icon, "sh", D.perks?.[id]?.name)).join("")}</span></div></div></div></div>
      <div><div class="lbl">주문</div><div class="row">${b.spells.map((id, i) => ic(D.spells?.[id]?.icon, "sp", b.spellNames[i])).join("")}</div>
        <div class="lbl">스킬</div><div class="row skills">${b.mastery.map(k => `<span class="sk">${k}</span>`).join(`<i class="arr">›</i>`)}</div>
        <div class="sub">시작: ${b.skills.slice(0, 3).join(" ")}</div></div></div>
    <div class="mb-items"><div><span class="lbl">시작</span>${items(b.start)}</div><div><span class="lbl">신발</span>${items(b.boots)}</div>
      <div><span class="lbl">핵심</span>${items(b.core)}</div><div><span class="lbl">상황별</span>${(b.situational || []).map(id => ic(itemIcon(id), "itm")).join("")}</div></div>
    ${mbExtra(d.extra)}
    ${d.tip ? `<div class="mb-tip">${IC.bulb} ${esc(d.tip)}</div>` : ""}
    <div class="mb-foot"><span class="sub">데이터: OP.GG</span>${c.live ? `<span class="sub">게임 중에는 League가 새 아이템 세트를 불러오지 않아요. 이 빌드는 참고용이에요.</span>` : `<button class="btn primary" onclick="applyBuild(${me.champ}, ${opp || 0}, '${me.pos}')">${IC.check} 적용</button>`}</div>`;
}
async function fetchBuild(champ, opp, pos, key) {
  BUILD.loading = true; BUILD.key = key; BUILD.data = null; BUILD.err = null;
  try { await loadLolStatic(); BUILD.data = await api("/api/lol/build", { champ, opponent: opp, position: pos }); }
  catch (e) { BUILD.err = e.message; }
  BUILD.loading = false;
  const el = document.getElementById("cs-build");
  if (el && window.__lastCs) el.innerHTML = buildPanel(window.__lastCs);
}
async function applyBuild(champ, opp, pos) {
  try {
    const r = await api("/api/lol/build/apply", { champ, opponent: opp, position: pos, variant: BUILD.variant,
      title: `${BUILD.data?.me || ""} vs ${BUILD.data?.opponent || ""}` });
    BUILD.appliedKey = `${champ}-${opp}-${pos}` + BUILD.variant;
    toast("적용했어요: " + (r.applied.join(", ") || "변경 없음"));
    const el = document.getElementById("cs-build"); if (el && window.__lastCs) el.innerHTML = buildPanel(window.__lastCs);
  } catch (e) { toast("적용 실패: " + e.message); }
}

async function startCalib(target) {
  try {
    await api("/api/overlay/calibrate", { target });
    toast("2분 안에 발로란트로 전환하세요. 게임 화면에 맞추기 상자가 떠요");
  } catch (e) { toast("실패: " + e.message); }
}
async function showMinimapCfg() {
  const el = document.getElementById("mmcfg");
  if (!el) return;
  const m = await api("/api/val/minimap").catch(() => null);
  if (!m || !m.raw) { el.textContent = "게임의 미니맵 설정은 Riot Client가 켜져 있을 때 읽어요."; return; }
  const bad = m.rotate || m.centered;
  el.innerHTML = `게임 미니맵 설정: 회전 ${m.rotate ? "켜짐" : "꺼짐"} · 내 위치 중심 ${m.centered ? "켜짐" : "꺼짐"}${m.size != null ? ` · 크기 ${(+m.size).toFixed(2)}` : ""}${m.zoom != null ? ` · 확대 ${(+m.zoom).toFixed(2)}` : ""}`
    + (bad ? ` <b style="color:var(--gold)">→ 미니맵 지역 이름을 쓰려면 발로란트 설정에서 미니맵 회전과 중심 고정을 꺼 주세요.</b>` : "");
}

async function linkRelay() {
  const tos = document.getElementById("rlTos");
  if (tos && !tos.checked) return toast("Let's Encrypt 이용 약관에 동의해 주세요");
  try { await api("/api/relay/link", {}); openSettings(); }
  catch (e) { toast("실패: " + e.message); }
}
async function unlinkRelay() {
  if (!confirm("이 PC의 Whip 계정 연결을 해제할까요?")) return;
  try { await api("/api/relay/unlink", {}); openSettings(); }
  catch (e) { toast("실패: " + e.message); }
}

async function launchRelay() {
  try {
    await api("/api/relay/launch", { restart: true });
    toast("Riot Client를 Whip 채팅 중계로 실행했어요");
    setTimeout(openSettings, 4000);
  } catch (e) { toast("실패: " + e.message); }
}

// no animations while the window is in the background
document.addEventListener("visibilitychange", () => document.body.classList.toggle("paused", document.hidden));

// ---- Riot client connect button (header)
function riotConnect() {
  const ok = (st, t) => `<span class="tag ${st ? "live" : ""}">${t}</span>`;
  modal(`<h3>Riot 클라이언트 연결</h3>
    <p class="sub">클라이언트가 꺼져 있으면 켜고, 켜져 있으면 게임만 실행해요. Whip은 켜진 클라이언트를 자동으로 찾아 연결해요.</p>
    <div class="sub" style="margin:10px 0">${ok(status.riot, status.riot ? "Riot 연결됨" : "Riot 꺼짐")} ${ok(status.valorant, status.valorant ? "VALORANT 연결됨" : "VALORANT 꺼짐")} ${ok(status.league, status.league ? "League 연결됨" : "League 꺼짐")}</div>
    <div class="row"><button class="btn primary" onclick="riotLaunch('')">Riot 클라이언트</button>
      <button class="btn primary" onclick="riotLaunch('valorant')">VALORANT 실행</button>
      <button class="btn primary" onclick="riotLaunch('league')">League 실행</button>
      <button class="btn" onclick="riotRestart()">다시 시작</button></div>`);
}
async function riotRestart() {
  try { await api("/api/relay/launch", { restart: true, product: "none" }); toast("Riot 클라이언트를 다시 시작했어요. 잠시 후 자동으로 연결돼요"); $("#modal").classList.add("hidden"); }
  catch (e) { toast("실패: " + e.message); }
}
async function riotLaunch(product) {
  try { await api("/api/riot/launch", { product }); toast("실행했어요. 잠시 후 자동으로 연결돼요"); $("#modal").classList.add("hidden"); }
  catch (e) { toast("실패: " + e.message); }
}

// paint range sliders' fill (--p = 0..1)
(() => {
  const paint = el => { const mn = +el.min || 0, mx = +el.max || 100; el.style.setProperty("--p", mx > mn ? (el.value - mn) / (mx - mn) : 0); };
  const all = root => (root.querySelectorAll ? root.querySelectorAll("input[type=range]") : []).forEach(paint);
  document.addEventListener("input", e => { if (e.target.type === "range") paint(e.target); });
  new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => { if (n.nodeType === 1) { if (n.type === "range") paint(n); all(n); } }))).observe(document.documentElement, { childList: true, subtree: true });
  all(document);
})();

// ================================================================ player search (Riot ID -> stats page)
const SR_QUEUES = [["competitive", "경쟁전"], ["unrated", "일반전"], ["swiftplay", "신속플레이"], ["", "전체"]];
const ROLE_KO = { Duelist: "타격대", Controller: "전략가", Initiator: "척후대", Sentinel: "감시자" };
let sr = { q: "", puuid: "", name: "", queue: "competitive", n: 10, data: null, err: "", busy: false, seq: 0 };
const srRecent = () => { try { return JSON.parse(localStorage.getItem("whip-search") || "[]"); } catch { return []; } };
renderers.search = () => {
  const el = $("#tab-search");
  if (!status.riot) { el.innerHTML = notRiot(); delete el.dataset.built; return; }
  if (el.dataset.built && $("#sr-q")) return;
  el.dataset.built = 1;
  el.innerHTML = `<form class="sr-bar" onsubmit="srSearch($('#sr-q').value);return false">
      <input id="sr-q" autocomplete="off" spellcheck="false" placeholder="닉네임#태그 (예: Whip#KR1)" value="${esc(sr.q)}">
      <button class="btn primary">검색</button></form><div id="sr-recent"></div><div id="sr-body"></div>`;
  srPaint();
};
function srPaint() {
  const box = $("#sr-body");
  if (!box) return;
  $("#sr-recent").innerHTML = srRecent().map(x => `<button class="sr-chip" onclick="srSearch(this.textContent)">${esc(x)}</button>`).join("");
  box.innerHTML = sr.busy ? `<div class="empty">전적을 불러오는 중… (최근 ${sr.n}경기)</div>`
    : sr.err ? `<div class="empty">${esc(sr.err)}</div>`
    : sr.data ? srView(sr.data)
    : `<div class="empty"><b>플레이어 검색</b>닉네임과 태그를 함께 입력하세요. 같은 서버의 플레이어만 볼 수 있어요.</div>`;
}
async function srSearch(q) {
  q = (q || "").trim();
  if (!q) return;
  const input = $("#sr-q"); if (input) input.value = q;
  Object.assign(sr, { q, data: null, err: "", n: 10, all: false });
  if (!q.includes("#")) { sr.err = "태그까지 입력해 주세요. 예: 닉네임#KR1"; return srPaint(); }
  const seq = ++sr.seq;
  sr.busy = true; srPaint();
  try {
    const r = await api("/api/val/lookup?id=" + encodeURIComponent(q));
    if (seq !== sr.seq) return;
    if (!r.puuid) throw new Error("그런 플레이어를 찾지 못했어요. 닉네임과 태그를 확인해 주세요.");
    Object.assign(sr, { puuid: r.puuid, name: r.name });
    localStorage.setItem("whip-search", JSON.stringify([r.name, ...srRecent().filter(x => x !== r.name)].slice(0, 6)));
    await srLoad();
  } catch (e) { if (seq === sr.seq) { sr.busy = false; sr.err = e.message; srPaint(); } }
}
async function srLoad(quiet) {
  const seq = ++sr.seq;
  if (!quiet) { sr.busy = true; sr.err = ""; srPaint(); }
  try {
    const d = await api(`/api/val/tracker/${sr.puuid}?n=${sr.n}&queue=${sr.queue}`);
    if (seq !== sr.seq) return;
    Object.assign(sr, { data: d, busy: false });
  } catch (e) {
    if (seq !== sr.seq) return;
    if (quiet && sr.data) { sr.n = sr.data.n; toast("더 불러오지 못했어요: " + e.message); }     // keep what is on screen
    else Object.assign(sr, { busy: false, err: e.message });
  }
  srPaint();
}
function srQueue(q) { sr.queue = q; sr.n = 10; sr.data = null; sr.all = false; srLoad(); }
// one more page, or (all) page after page up to everything Riot keeps; a new search or another mode stops it
async function srMore(all) {
  if (sr.more) return;
  const who = sr.puuid, queue = sr.queue, same = () => sr.puuid === who && sr.queue === queue && sr.data;
  sr.more = true; sr.all = all; srPaint();
  do {
    const want = sr.data.n + (all ? 20 : 10);
    sr.n = want;
    await srLoad(true);
    if (!same() || sr.data.n !== want) break;                  // failed, or the page changed
  } while (sr.all && sr.data.n < sr.data.total);
  sr.more = false; sr.all = false; srPaint();
}

// per agent / role / map sums from the match rows (free-for-all games have no rounds and are left out)
function srGroup(ms, key) {
  const out = {};
  for (const m of ms) {
    const id = key(m);
    if (!id || !m.rounds) continue;
    const g = out[id] ||= { id, n: 0, w: 0, k: 0, d: 0, a: 0, r: 0, adr: 0, acs: 0, dd: 0 };
    g.n++; g.w += m.won === true; g.k += m.k; g.d += m.d; g.a += m.a; g.r += m.rounds;
    g.adr += m.adr * m.rounds; g.acs += m.acs * m.rounds; g.dd += m.dd * m.rounds;
  }
  return Object.values(out).sort((a, b) => b.n - a.n || b.w - a.w);
}
const srPct = (a, b) => b ? Math.round(100 * a / b) : 0;
const srKd = (k, d) => (k / Math.max(1, d)).toFixed(2);

function srView(p) {
  const D_ = p.detail, F = p.flow, T = p.totals, R = p.rank || {};
  const t = tierInfo(R.tier), pk = tierInfo(R.peak);
  const [gn, tag] = (p.name || sr.name || "").split("#");
  const games = p.matches.filter(m => m.rounds);
  const winPct = srPct(T.wins, p.counted);
  const stat = (l, v, cls = "") => `<div class="sr-stat ${cls}"><small>${l}</small><b>${v}</b></div>`;
  const shots = D_.head + D_.body + D_.legs;
  const roles = srGroup(games, m => D.agents[m.agent]?.role);
  const maps = srGroup(games, m => m.map).sort((a, b) => b.w / b.n - a.w / a.n || b.n - a.n).slice(0, 5);
  const agents = srGroup(games, m => m.agent).slice(0, 3);
  const queueBar = `<div class="sr-queues">${SR_QUEUES.map(([id, l]) => `<button class="${sr.queue === id ? "on" : ""}" onclick="srQueue('${id}')">${l}</button>`).join("")}</div>`;
  const head = `<div class="sr-head" style="--art:url('${p.card ? `https://media.valorant-api.com/playercards/${p.card}/wideart.png` : ""}')">
      <h1>${esc(gn || "플레이어")}<small>#${esc(tag || "")}</small></h1><span>레벨 ${p.level || "-"}</span></div>`;
  if (!p.matches.length) return head + queueBar + `<div class="empty">이 모드의 최근 경기가 없어요.</div>`;

  const side = `<div class="sr-side">
    <div class="sr-card"><h3>티어</h3>
      <div class="sr-rank">${t.icon && R.tier ? `<img src="${t.icon}">` : ""}<div><small>현재</small><b style="color:${R.tier ? t.color : "var(--dim)"}">${R.tier ? esc(t.name) : "Unranked"}</b><small>${R.tier ? R.rr + " RR" : ""}${R.leaderboard ? ` · #${R.leaderboard}` : ""}</small></div></div>
      <div class="sr-rank">${pk.icon && R.peak ? `<img src="${pk.icon}">` : ""}<div><small>최고</small><b style="color:${R.peak ? pk.color : "var(--dim)"}">${R.peak ? esc(pk.name) : "Unranked"}</b><small>${esc(actLabel(R.peakAct))}</small></div></div></div>
    ${shots ? `<div class="sr-card"><h3>정확도</h3>${[["머리", D_.head], ["몸통", D_.body], ["다리", D_.legs]].map(([l, v]) =>
      `<div class="sr-acc"><span>${l}</span><i style="--w:${100 * v / shots}%"></i><b>${(100 * v / shots).toFixed(1)}%</b><small>${fmt(v)}</small></div>`).join("")}</div>` : ""}
    ${roles.length ? `<div class="sr-card"><h3>역할군</h3>${roles.map(g => `<div class="sr-line"><div><b>${esc(ROLE_KO[g.id] || g.id)}</b><small>승률 ${srPct(g.w, g.n)}% · ${g.w}승 ${g.n - g.w}패</small></div>
      <div class="r"><b>KDA ${((g.k + g.a) / Math.max(1, g.d)).toFixed(2)}</b><small>${g.k} / ${g.d} / ${g.a}</small></div></div>`).join("")}</div>` : ""}
    ${p.arms.length ? `<div class="sr-card"><h3>주 무기</h3>${p.arms.map(([id, c]) => { const w = D.weapons[id] || {}; return `<div class="sr-line">${w.icon ? `<img class="sr-gun" src="${w.icon}">` : ""}<div><b>${esc(w.name || "?")}</b></div><div class="r"><b>${c}</b><small>킬</small></div></div>`; }).join("")}</div>` : ""}
    ${maps.length ? `<div class="sr-card"><h3>맵</h3>${maps.map(g => `<div class="sr-line"><div><b>${esc(mapInfo(g.id).name)}</b></div><div class="r"><b>${srPct(g.w, g.n)}%</b><small>${g.w}승 ${g.n - g.w}패</small></div></div>`).join("")}</div>` : ""}
  </div>`;

  const G = p.grade;
  const overview = `<div class="sr-card sr-over">
      <div class="sr-top">${t.icon && R.tier ? `<img src="${t.icon}">` : ""}<div><small>${R.tier ? esc(t.name) : "Unranked"}</small><b>${R.tier ? R.rr : 0} RR</b></div>
        <div class="sr-ring" style="--p:${winPct}"><div><b class="w">${T.wins}승</b><b class="l">${T.losses}패</b></div></div>
        <div class="sr-chart">${p.rr.length > 1 ? rrChart(p.rr) : ""}</div></div>
      <div class="sr-big">${stat("라운드당 피해량", F.adr)}${stat("K/D", F.kd)}${stat("헤드샷", F.hs + "%")}${stat("승률", winPct + "%")}</div>
      <div class="sr-grid">${stat("승리", T.wins)}${stat("KAST", D_.kast + "%")}${stat("라운드당 피해 차이", signed(D_.dd))}${stat("킬", fmt(T.k))}${stat("데스", fmt(T.d))}${stat("어시스트", fmt(T.a))}
        ${stat("ACS", F.acs)}${stat("KDA", F.kda)}${stat("라운드당 킬", p.style.killsPerRound)}${stat("첫 킬", T.fk)}${stat("무실점 라운드", D_.flawless)}${stat("에이스", D_.aces)}</div>
      ${G ? `<div class="sr-score g${G.grade}"><div class="main"><i>${G.grade}</i><div><small>Whip 점수</small><b>${G.value}<em>/1000</em></b></div></div>
        ${stat("승률", G.win + "%")}${stat("KAST", G.kast + "%")}${stat("ACS", G.acs)}${stat("피해 차이", signed(G.dd))}</div>` : ""}
    </div>`;

  const agentTable = agents.length ? `<div class="sr-card"><h3>주 요원</h3><table class="sr-table"><tr><th>요원</th><th>경기</th><th>승률</th><th>K/D</th><th>ADR</th><th>ACS</th><th>피해 차이</th></tr>
    ${agents.map(g => `<tr><td><img src="${agentImg(g.id)}">${esc(D.agents[g.id]?.name || "")}</td><td>${g.n}</td><td>${srPct(g.w, g.n)}%</td><td>${srKd(g.k, g.d)}</td>
      <td>${Math.round(g.adr / g.r)}</td><td>${Math.round(g.acs / g.r)}</td><td>${signed(g.dd / g.r)}</td></tr>`).join("")}</table></div>` : "";

  const days = [];
  for (const m of p.matches) {
    const day = new Date(m.start).toLocaleDateString("ko-KR", { month: "long", day: "numeric" });
    if (!days.length || days[days.length - 1].day !== day) days.push({ day, list: [] });
    days[days.length - 1].list.push(m);
  }
  const row = m => {
    const res = m.won === true ? "win" : m.won === false ? "loss" : "draw";
    const ti = tierInfo(m.tier), g = m.grade;
    const tags = [];
    if (m.multi) for (const [k, l] of [[5, "에이스"], [4, "4K"], [3, "3K"]]) if (m.multi[k]) tags.push(l + (m.multi[k] > 1 ? ` x${m.multi[k]}` : ""));
    for (const v of (m.clutches || []).slice(0, 2)) tags.push(`1대${v} 클러치`);
    const col = (l, v) => `<div class="c"><small>${l}</small><b>${v ?? "—"}</b></div>`;
    return `<div class="sr-m ${res}" onclick="openMatch('${m.id}', '${p.puuid}')"><img class="ag" src="${agentImg(m.agent)}">
      <div class="mp"><small>${esc(QUEUES[m.queue] ?? m.queue)}</small><b>${esc(mapInfo(m.map).name)}</b><em>${m.place}위</em></div>
      ${ti.icon && m.tier ? `<img class="rk" src="${ti.icon}">` : `<span class="rk"></span>`}
      <div class="c sc"><small>스코어</small><b>${m.score ? `<span class="w">${m.score[0]}</span> : <span class="l">${m.score[1]}</span>` : "—"}</b></div>
      ${g ? `<div class="grade g${g.grade}"><span>${g.grade}</span></div><div class="c"><small>점수</small><b>${g.value}</b></div>` : `<div></div><div></div>`}
      <div class="tags">${tags.slice(0, 3).map(x => `<span>${x}</span>`).join("")}</div>
      ${col("K/D", srKd(m.k, m.d))}${col("K / D / A", `${m.k} / ${m.d} / ${m.a}`)}${col("피해 차이", m.dd != null ? signed(m.dd) : null)}${col("HS%", m.hs)}${col("ACS", m.acs)}</div>`;
  };
  const strip = games.slice(0, 8).map(m => `<div class="${m.won === true ? "win" : m.won === false ? "loss" : "draw"}"><small>${ago(m.start)}</small><b>${m.score ? m.score.join(" : ") : "—"}</b><em>K/D ${srKd(m.k, m.d)}</em></div>`).join("");
  const dayBlock = ({ day, list }) => {
    const c = list.filter(m => m.rounds);
    const k = c.reduce((a, m) => a + m.k, 0), d = c.reduce((a, m) => a + m.d, 0);
    return `<div class="sr-day"><b>${day}</b><span>${c.filter(m => m.won === true).length}승 ${c.filter(m => m.won === false).length}패</span>${c.length ? `<em>K/D ${srKd(k, d)}</em>` : ""}</div>${list.map(row).join("")}`;
  };

  return head + queueBar + `<div class="sr-layout">${side}<div class="sr-main">${overview}${agentTable}
    <div class="sr-card"><h3>최근 ${p.count}경기</h3><div class="sr-strip">${strip}</div></div>
    <div class="sr-list">${days.map(dayBlock).join("")}</div>
    ${p.n < p.total ? (sr.more
      ? `<button class="btn pf-more" disabled>불러오는 중… (${p.count} / ${p.total}경기)</button>`
      : `<div class="sr-morebar"><button class="btn pf-more" onclick="srMore(false)">10경기 더 불러오기</button><button class="btn pf-more" onclick="srMore(true)">전체 ${p.total}경기 불러오기</button></div>`) : ""}
    <p class="sub">전체 ${p.total || p.count}경기 중 불러온 ${p.count}경기 기준이에요. Riot이 보관하는 경기까지만 볼 수 있어요. Whip 점수는 트래커 점수와 다를 수 있어요.</p></div></div>`;
}
