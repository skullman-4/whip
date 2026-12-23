"""Chat relay: the Riot Client's chat connection runs through Whip so chat animations can work.

How it works:
  1. Whip starts the Riot Client with --client-config-url=http://127.0.0.1:<CFG_PORT>.
  2. The config server fetches the real config from clientconfig.rpg.riotgames.com and points
     chat.host / chat.affinities at local.<domain> (a public name for 127.0.0.1) on CHAT_PORT.
  3. The chat server accepts the client's TLS connection with our Let's Encrypt certificate,
     opens a verified TLS connection to Riot's real chat server and passes everything through.
     Only your OWN messages that start with ';' (an animation command) are changed.
If the certificate isn't ready the config is passed through untouched, so chat never breaks.
"""

import base64
import gzip
import json
import os
import re
import select
import socket
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import acme
import chatfx
import lowrights
from common import DATA_DIR, log

CFG_PORT, CHAT_PORT = 51141, 51142
CONFIG_URL = "https://clientconfig.rpg.riotgames.com"
PAS_URL = "https://riot-geo.pas.si.riotgames.com/pas/v1/service/chat"
DEFAULT_CHAT_PORT = 5223
STATE_FILE = os.path.join(DATA_DIR, "relay-state.json")
NOWIN = 0x08000000
RIOT_PROCS = ("RiotClientServices.exe", "Riot Client.exe", "RiotClientUx.exe", "RiotClientUxRender.exe",
              "VALORANT.exe", "VALORANT-Win64-Shipping.exe", "LeagueClient.exe", "LeagueClientUx.exe")

state = {"host": "", "ctx": None, "upstream": None, "conns": 0, "err": "", "rewrote": False, "started": False,
         "fx": {"enabled": False, "speed": "normal", "loops": 2}, "played": 0, "last": None}
lock = threading.Lock()


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d.get("upstream"), list):
            state["upstream"] = tuple(d["upstream"])
    except (OSError, ValueError):
        pass


def save_state():
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"upstream": state["upstream"]}, f)
    except OSError:
        pass


def local_host():
    return state["host"] or None


def make_ctx():
    if not os.path.isfile(acme.CERT_PEM) or not os.path.isfile(acme.CERT_KEY):
        return None
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(acme.CERT_PEM, acme.CERT_KEY)
    return ctx


def ready():
    """Certificate loaded and both servers listening: only then may the Riot Client be pointed at them."""
    return bool(state["ctx"] and state["host"] and state["started"])


# ------------------------------------------------------------------ config server
def jwt_payload(tok):
    try:
        p = tok.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    except Exception:
        return None


def chat_affinity(auth):
    try:
        req = urllib.request.Request(PAS_URL, headers={"Authorization": auth, "User-Agent": "RiotClient"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return (jwt_payload(r.read().decode().strip()) or {}).get("affinity")
    except Exception:
        return None


def rewrite(cfg, auth):
    host = cfg.get("chat.host") if isinstance(cfg.get("chat.host"), str) else None
    port = cfg.get("chat.port") if isinstance(cfg.get("chat.port"), int) else DEFAULT_CHAT_PORT
    aff = cfg.get("chat.affinities")
    if isinstance(aff, dict):
        if cfg.get("chat.affinity.enabled") and auth:
            a = chat_affinity(auth)
            if a and isinstance(aff.get(a), str):
                host = aff[a]
        for k in list(aff):
            aff[k] = local_host()
    if "chat.host" in cfg:
        cfg["chat.host"] = local_host()
    cfg["chat.port"] = CHAT_PORT
    return cfg, ((host, port) if host else None)


class CfgHandler(BaseHTTPRequestHandler):
    timeout = 30

    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Origin") or not self.path.startswith("/") or self.path.startswith("//"):
            return self.reply(403, b"{}")
        req = urllib.request.Request(CONFIG_URL + self.path)
        for name in ("User-Agent", "X-Riot-Entitlements-JWT", "Authorization", "Accept"):
            if self.headers.get(name):
                req.add_header(name, self.headers[name])
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
                if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                code, ctype = r.status, r.headers.get("Content-Type") or "application/json"
        except urllib.error.HTTPError as e:
            return self.reply(e.code, e.read() or b"{}", e.headers.get("Content-Type") or "application/json")
        except Exception:
            return self.reply(502, b"{}")
        try:
            cfg = json.loads(raw)
        except ValueError:
            return self.reply(code, raw, ctype)
        if code == 200 and isinstance(cfg, dict) and ("chat.host" in cfg or "chat.affinities" in cfg) and ready():
            try:
                cfg, up = rewrite(cfg, self.headers.get("Authorization"))
                if up and up != state["upstream"]:
                    state["upstream"] = up
                    save_state()
                state["rewrote"] = True
                log("relay: chat config rewritten, upstream", up[0] if up else "unchanged")
                raw = json.dumps(cfg).encode()
            except Exception as e:
                log("relay: rewrite failed", repr(e))
        self.reply(code, raw, ctype)


# ------------------------------------------------------------------ XMPP helpers
NAMES = (b"message", b"presence", b"iq")
DELIM = (b" ", b">", b"/", b"\t", b"\r", b"\n")
RE_ATTR = re.compile(rb"\s(id|to|from|type)\s*=\s*(['\"])(.*?)\2", re.S)
RE_BODY = re.compile(rb"<body>(.*?)</body>", re.S)
RE_USER = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}@[a-z0-9]+\.pvp\.net$", re.I)
RE_ROOM = re.compile(r"^[^@\s'\"<>&]{1,200}@ares-(?:coregame|pregame|parties)[a-z0-9.\-]{0,120}$", re.I)


def tag_end(buf, start=0):
    q = 0
    for j in range(start + 1, len(buf)):
        ch = buf[j]
        if q:
            if ch == q:
                q = 0
        elif ch in (0x22, 0x27):
            q = ch
        elif ch == 0x3E:
            return j + 1
    return None


def stanza_end(buf, name):
    n = len(name) + 1
    if len(buf) <= n:
        return None
    if buf[n:n + 1] not in DELIM:
        return -1
    head = tag_end(buf)
    if head is None:
        return None
    if buf[head - 2:head] == b"/>":
        return head
    k = buf.find(b"</" + name, head)
    if k < 0:
        return None
    e = buf.find(b">", k)
    return None if e < 0 else e + 1


def xml_unescape(s):
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'").replace("&amp;", "&")


def xml_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&apos;").replace('"', "&quot;")


def room_of(addr):
    room = (addr or "").split("/", 1)[0]
    low = room.lower()
    if low.count(".pvp.net") > 1:
        room = room[:low.index(".pvp.net") + len(".pvp.net")]
    return room if RE_ROOM.match(room) else None


class Splitter:
    """Client -> server stream cut at stanza boundaries so we can rewrite / inject whole stanzas."""

    def __init__(self, on_message):
        self.buf = b""
        self.on_message = on_message

    def feed(self, data):
        self.buf += data
        out = []
        while self.buf:
            b = self.buf
            name = next((n for n in NAMES if b.startswith(b"<" + n)), None)
            if name:
                end = stanza_end(b, name)
                if end is None:
                    break
                if end < 0:
                    end = 1
                    out.append(b[:end])
                else:
                    st = b[:end]
                    out.append(self.on_message(st) if name == b"message" else st)
                self.buf = b[end:]
                continue
            # pass through until the next stanza start; keep a possible partial "<messa" at the end
            nxt = [i for i in (b.find(b"<" + n, 1) for n in NAMES) if i > 0]
            if nxt:
                i = min(nxt)
                out.append(b[:i])
                self.buf = b[i:]
                continue
            # hold back only a tail that could be the start of a stanza ("<mes"), never "</auth>"
            lt = b.rfind(b"<")
            if lt >= 0 and any((b"<" + n).startswith(b[lt:]) for n in NAMES):
                out.append(b[:lt])
                self.buf = b[lt:]
            else:
                out.append(b)
                self.buf = b""
            break
        return b"".join(x for x in out if x)

    def clean(self):
        return not self.buf


def send_all(sock, data, limit=30.0):
    view = memoryview(data)
    end = time.time() + limit
    while view:
        try:
            n = sock.send(view)
            view = view[n:]
        except (ssl.SSLWantWriteError, ssl.SSLWantReadError, BlockingIOError):
            if time.time() > end:
                raise TimeoutError("send")
            select.select([], [sock], [], 1.0)


# ------------------------------------------------------------------ one connection
class Conn:
    def __init__(self, cli, up):
        self.cli, self.up = cli, up
        self.player = chatfx.Player()
        self.split = Splitter(self.outgoing)

    def outgoing(self, st):
        """Your own message to the server. Animation commands become the first frame."""
        if not state["fx"].get("enabled"):
            return st
        head = tag_end(st)
        if head is None:
            return st
        a = {m.group(1).decode(): xml_unescape(m.group(3).decode("utf-8", "replace")) for m in RE_ATTR.finditer(st[:head])}
        kind, dest = a.get("type"), None
        if kind == "groupchat":
            dest = room_of(a.get("to"))
        elif kind == "chat" and state["fx"].get("whisper", True):          # whisper to a friend (bare JID)
            bare = (a.get("to") or "").split("/", 1)[0]
            dest = bare if RE_USER.match(bare) else None
        if not dest:
            if kind != "groupchat":       # diagnostics for whispers: only type and the server part of the address, never the text
                log("relay: outgoing", kind, "to=*@" + ((a.get("to") or "?").split("@", 1)[-1][:60]), "(not animated)")
            return st
        m = RE_BODY.search(st)
        if not m:
            return st
        body = xml_unescape(m.group(1).decode("utf-8", "replace"))
        steps = chatfx.plan(body, speed=state["fx"].get("speed", "normal"), loops=state["fx"].get("loops", 2))
        if not steps:
            if kind == "chat":
                log("relay: whisper without an animation command")
            return st
        first = steps[0][0]
        if kind == "chat":
            log("relay: whisper animation start")
        self.player.start(dest, a.get("id") or ("whip-fx-%x" % int(time.time() * 1000)), steps, kind)
        state["played"] += 1
        state["last"] = body.split()[0]
        return st[:m.start(1)] + xml_escape(first).encode() + st[m.end(1):]

    def run(self):
        a, b = self.cli, self.up
        a.setblocking(False)
        b.setblocking(False)
        while True:
            now = time.time()
            if self.split.clean():
                st = self.player.tick(now)
                if st:
                    room, mid, text, kind = st
                    send_all(b, ("<message id='%s' to='%s' type='%s'><body>%s</body></message>"
                                 % (xml_escape(mid), xml_escape(room), kind, xml_escape(text))).encode())
            wait = self.player.due(now)
            ready_s = [s for s in (a, b) if s.pending()]
            if not ready_s:
                ready_s = select.select([a, b], [], [], 0.5 if wait is None else max(0.02, min(0.5, wait)))[0]
            for s in ready_s:
                try:
                    data = s.recv(65536)
                except (ssl.SSLWantReadError, ssl.SSLWantWriteError, BlockingIOError):
                    continue
                if not data:
                    return
                if s is a:
                    data = self.split.feed(data)
                    if data:
                        send_all(b, data)
                else:
                    send_all(a, data)


def handle(raw):
    cli = up = None
    try:
        raw.settimeout(20)
        if not state["ctx"]:
            return
        try:
            cli = state["ctx"].wrap_socket(raw, server_side=True)
        except (ssl.SSLError, OSError) as e:
            state["err"] = "Riot Client가 인증서를 거부했어요: %s" % e
            log("relay: client TLS failed", repr(e))
            return
        target = state["upstream"]
        if not target:
            state["err"] = "채팅 서버 주소를 아직 몰라요"
            return
        rawu = socket.create_connection(tuple(target), timeout=15)
        up = ssl.create_default_context().wrap_socket(rawu, server_hostname=target[0])
        with lock:
            state["conns"] += 1
        state["err"] = ""
        log("relay: chat connected to", target[0])
        t0 = time.time()
        why = "closed"
        try:
            Conn(cli, up).run()
        except Exception as e:
            why = repr(e)[:160]
            raise
        finally:
            log("relay: chat disconnected after %ds (%s)" % (time.time() - t0, why))
            with lock:
                state["conns"] -= 1
    except Exception as e:
        state["err"] = "채팅 중계 오류: %s" % str(e)[:120]
        log("relay: error", repr(e))
    finally:
        for s in (cli, up, raw):
            try:
                if s is not None:
                    s.close()
            except Exception:
                pass


def accept_loop(sock):
    while True:
        try:
            raw, _ = sock.accept()
        except OSError:
            time.sleep(1)
            continue
        threading.Thread(target=handle, args=(raw,), daemon=True).start()


def start(host, fx_cfg):
    """Start both servers once; refresh the certificate context."""
    state["host"] = host or ""
    state["fx"] = fx_cfg
    try:
        state["ctx"] = make_ctx()
    except Exception as e:
        state["ctx"] = None
        state["err"] = "인증서를 불러오지 못했어요: %s" % e
    if state["started"]:
        return True
    load_state()
    try:
        cfg = ThreadingHTTPServer(("127.0.0.1", CFG_PORT), CfgHandler)
        cfg.daemon_threads = True
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("127.0.0.1", CHAT_PORT))
        s.listen(8)
    except OSError as e:
        state["err"] = "포트를 열 수 없어요: %s" % e
        return False
    threading.Thread(target=cfg.serve_forever, daemon=True).start()
    threading.Thread(target=accept_loop, args=(s,), daemon=True).start()
    state["started"] = True
    state["err"] = ""
    return True


# ------------------------------------------------------------------ Riot Client launch
def riot_client_path():
    p = os.path.join(os.environ.get("ProgramData") or r"C:\ProgramData", "Riot Games", "RiotClientInstalls.json")
    try:
        with open(p, encoding="utf-8-sig") as f:
            d = json.load(f)
    except Exception:
        return None
    for k in ("rc_default", "rc_live", "rc_beta"):
        v = d.get(k)
        if isinstance(v, str) and v.lower().endswith(".exe") and os.path.isfile(v):
            return v
    return None


def running(name):
    try:
        out = subprocess.run(["tasklist", "/fi", "imagename eq " + name, "/fo", "csv", "/nh"], capture_output=True,
                             text=True, errors="ignore", timeout=10, creationflags=NOWIN).stdout
        return name.lower() in out.lower()
    except Exception:
        return False


def client_is_ours():
    """True when the running Riot Client was started through this relay."""
    ps = "Get-CimInstance Win32_Process -Filter \"Name='RiotClientServices.exe'\" | ForEach-Object { $_.CommandLine }"
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                             text=True, timeout=15, creationflags=NOWIN).stdout or ""
    except Exception:
        return None
    if not out.strip():
        return None
    return ("127.0.0.1:%d" % CFG_PORT) in out


def game_running():
    return running("VALORANT-Win64-Shipping.exe") or running("League of Legends.exe")


def launch(product="valorant", restart=False):
    """Start (or restart) the Riot Client through the relay. Refuses while a game is running."""
    if not ready():
        raise RuntimeError(state["err"] or "인증서가 아직 준비되지 않았어요")
    path = riot_client_path()
    if not path:
        raise RuntimeError("Riot Client 설치 위치를 찾지 못했어요")
    if running("RiotClientServices.exe"):
        if not restart:
            raise RuntimeError("Riot Client가 이미 켜져 있어요")
        if game_running():
            raise RuntimeError("게임이 실행 중이라 다시 시작하지 않았어요")
        for n in RIOT_PROCS:
            subprocess.run(["taskkill", "/F", "/IM", n], capture_output=True, timeout=15, creationflags=NOWIN)
        end = time.time() + 12
        while time.time() < end and running("RiotClientServices.exe"):
            time.sleep(0.5)
        time.sleep(2)
    args = [path, "--client-config-url=http://127.0.0.1:%d" % CFG_PORT]
    if product:
        args += ["--launch-product=%s" % product, "--launch-patchline=live"]
    if not lowrights.spawn(args, wait=5):             # never with our admin rights
        subprocess.Popen(["cmd", "/c", "start", ""] + args, creationflags=NOWIN, close_fds=True)
    return True


def status():
    ci = acme.cert_info()
    return {"ready": ready(), "host": local_host(), "conns": state["conns"],
            "rewrote": state["rewrote"], "err": state["err"], "played": state["played"], "last": state["last"],
            "cert": {"host": ci["host"], "days": int((ci["notAfter"] - time.time()) / 86400)} if ci else None}
