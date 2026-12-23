const $ = id => document.getElementById(id);
const STATE = { none: "신청 전", pending: "승인 대기 중", approved: "승인됨", rejected: "거절됨" };

async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({ error: "서버에 연결하지 못했어요" }));
  if (!r.ok) throw new Error(d.error || "오류");
  return d;
}
const say = t => { $("msg").textContent = t; };
const guard = fn => async () => { say(""); try { await fn(); } catch (e) { say(e.message); } };

function show(me) {
  $("login").hidden = !!me;
  $("me").hidden = !me;
  $("admin").hidden = !(me && me.admin);
  $("inbox").hidden = !(me && me.admin);
  if (!me) return;
  $("hello").textContent = (me.name || "사용자") + " 님";
  $("email").textContent = me.email;
  $("state").textContent = STATE[me.status] || me.status;
  $("state").className = "status " + me.status;
  $("apply").hidden = !["none", "rejected"].includes(me.status);
  $("linkbox").hidden = me.status !== "approved";
  if (me.admin) { loadUsers(); checkServer(); loadMessages(); }
}

async function checkServer() {
  try {
    const c = await api("/api/admin/check");
    $("check").textContent = c.ok ? "서버 점검: DNS 토큰 정상" :
      "서버 점검: DNS 토큰 문제 — " + (c.tokenSet ? c.error + " (저장된 값 " + c.tokenLength + "자)" : "CF_TOKEN이 비어 있어요");
    $("check").className = "status " + (c.ok ? "approved" : "rejected");
  } catch (e) { $("check").textContent = "서버 점검 실패: " + e.message; }
}

function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
async function loadUsers() {
  const list = await api("/api/admin/users");
  $("users").replaceChildren(...(list.length ? list.map(u => {
    const box = el("div", undefined, "user");
    const head = el("p"); head.append(el("b", u.name || "(이름 없음)"), " · " + u.email + " · ", el("span", STATE[u.status], "status " + u.status));
    box.append(head);
    if (u.note) box.append(el("p", u.note));
    const row = el("div", undefined, "row");
    for (const [status, label] of [["approved", "승인"], ["rejected", u.status === "approved" ? "승인 취소" : "거절"]]) {
      if (u.status === status) continue;
      const b = el("button", label, status === "approved" ? "primary" : "");
      b.onclick = guard(async () => { await api("/api/admin/decide", { sub: u.sub, status }); await loadUsers(); });
      row.append(b);
    }
    box.append(row);
    return box;
  }) : [el("p", "아직 신청이 없어요.")]));
}

async function loadMessages() {
  const list = await api("/api/admin/messages");
  $("msgs").replaceChildren(...(list.length ? list.map(m => {
    const box = el("div", undefined, "user");
    const head = el("p");
    head.append(el("b", m.name || "(이름 없음)"), " · " + (m.email || "-") + (m.contact ? " · " + m.contact : "") + " · " + new Date(m.created * 1000).toLocaleString("ko-KR"), m.done ? " · 처리됨" : "");
    box.append(head, el("p", m.message));
    const row = el("div", undefined, "row");
    const done = el("button", m.done ? "다시 열기" : "처리함");
    done.onclick = guard(async () => { await api("/api/admin/message", { id: m.id, done: !m.done }); await loadMessages(); });
    const del = el("button", "삭제");
    del.onclick = guard(async () => { await api("/api/admin/message", { id: m.id, remove: true }); await loadMessages(); });
    row.append(done, del);
    box.append(row);
    return box;
  }) : [el("p", "아직 문의가 없어요.")]));
}

$("send").onclick = guard(async () => { await api("/api/request", { note: $("note").value }); show(await api("/api/me")); say("신청했어요. 승인되면 이 화면에서 확인할 수 있어요."); });
$("logout").onclick = guard(async () => { await api("/api/logout", {}); show(null); });
$("remove").onclick = guard(async () => { if (!confirm("계정과 신청 기록을 삭제할까요?")) return; await api("/api/delete", {}); show(null); say("삭제했어요."); });
$("confirm").onclick = guard(async () => {
  const code = $("code").value.toUpperCase().replace(/[^A-Z0-9]/g, "");
  if (code.length !== 8) return say("Whip 화면에 나온 8자리 코드를 입력해 주세요.");
  await api("/api/link/confirm", { code }); $("linkbox").hidden = true; say("연결했어요. Whip 화면으로 돌아가세요.");
});

(async () => {
  try {
    const [cfg, me] = await Promise.all([api("/api/config"), api("/api/me")]);
    show(me);
    if (me) return;
    if (!cfg.clientId) return say("로그인 설정이 아직 끝나지 않았어요.");
    const s = document.createElement("script");
    s.src = "https://accounts.google.com/gsi/client";
    s.onload = () => {
      google.accounts.id.initialize({ client_id: cfg.clientId, callback: r => guard(async () => show(await api("/api/login", { credential: r.credential })))() });
      google.accounts.id.renderButton($("gbtn"), { theme: "filled_black", size: "large", text: "signin_with", locale: "ko" });
    };
    s.onerror = () => say("Google 로그인 버튼을 불러오지 못했어요.");
    document.head.append(s);
  } catch (e) { say(e.message); }
})();
