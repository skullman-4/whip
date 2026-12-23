"""Whip - local companion for VALORANT and League of Legends.

Run:  python server.py   then open http://localhost:7373
Listens on 127.0.0.1 only.
"""
import json
import mimetypes
import hashlib
import os
import ctypes
import re
import subprocess
import sys
import time
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trust


def _drop_admin():
    """With admin rights Whip only runs files that normal programs cannot change. Otherwise (old autostart task,
    Python in the user folder, another folder) it starts again with normal rights, or stops."""
    here = os.path.dirname(os.path.abspath(__file__))
    if __name__ != "__main__" or not trust.is_admin() or trust.safe_to_elevate(here):
        return
    import lowrights
    try:
        args = [sys.executable, "-I", os.path.abspath(__file__), "--lowered"] + [a for a in sys.argv[1:] if a != "--lowered"]
        if lowrights.spawn(args):
            sys.exit(0)
    except OSError as e:
        print("Whip stopped: unsafe to run as admin and could not restart with normal rights:", e)
        sys.exit(1)


_drop_admin()


def _use_newer_copy():
    """Installed Whip: if a newer build was downloaded by the updater, run that copy instead of this one.
    With admin rights only the copy under Program Files counts; the one in %LOCALAPPDATA% can be changed by any
    program on the PC, so it is used with normal rights only."""
    here = os.path.dirname(os.path.abspath(__file__))
    if not os.path.exists(os.path.join(here, "installed.ini")):
        return

    def build(folder):
        try:
            with open(os.path.join(folder, "build.txt")) as f:
                return int(f.read().strip())
        except (OSError, ValueError):
            return 0
    protected = trust.protected_copy(here)
    if trust.is_admin():
        found = [protected] if trust.under_protected(protected) else []
    else:
        found = [protected, os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Whip", "update", "app")]
    found = [d for d in found if os.path.exists(os.path.join(d, "server.py")) and build(d) > build(here)]
    if not found:
        return
    live = max(found, key=build)
    import runpy
    import shutil
    known, path = set(sys.modules), list(sys.path)
    sys.path.insert(0, live)
    os.chdir(live)
    try:
        runpy.run_path(os.path.join(live, "server.py"), run_name="__main__")
        sys.exit(0)
    except SystemExit:
        raise
    except Exception:                       # the new copy is broken: put it aside and carry on with this one
        try:
            shutil.rmtree(live + ".bad", ignore_errors=True)
            shutil.move(live, live + ".bad")
        except OSError:
            pass                            # no rights to move it (normal run, protected copy)
        for m in set(sys.modules) - known:
            del sys.modules[m]
        sys.path[:] = path
        os.chdir(here)


_use_newer_copy()

import automation
from automation import config, events, presets
import chat
import chat_relay
import acme
import player_profile
import playstyle
import league_match
import opgg
import updater
import lowrights
from common import APP_VERSION, DATA_DIR, HttpError, Store, log
import league as lol_mod
import valorant as val_mod
import hmac
import secrets
import socket

PORT = int(os.environ.get("WHIP_PORT", "7373"))
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
ALLOWED_HOSTS = {"localhost:%d" % PORT, "127.0.0.1:%d" % PORT}
ALLOWED_ORIGINS = {"http://" + h for h in ALLOWED_HOSTS}

val = val_mod.Valorant()
lol = lol_mod.League()
translator = chat.Translator(val, config)


# ---------------------------------------------------------------- phone (LAN) access
PHONE_PORT = PORT + 1
phones = Store("phones.json", {"devices": []})
pairing = {"code": None, "until": 0}
lan = {"server": None}
FW_RULE = "Whip phone access"


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))          # no packet is sent; just picks the LAN interface
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def phone_state():
    return {"enabled": bool(config.data["phone"].get("enabled")), "running": lan["server"] is not None,
            "url": "http://%s:%d" % (lan_ip(), PHONE_PORT),
            "code": pairing["code"] if pairing["until"] > time.time() else None,
            "codeLeft": max(0, int(pairing["until"] - time.time())),
            "devices": [{"id": d["id"], "name": d.get("name", ""), "seen": d.get("seen")} for d in phones.data["devices"]]}


def phone_new_code(_=None):
    pairing["code"] = "%06d" % secrets.randbelow(1000000)
    pairing["until"] = time.time() + 300
    pairing["fails"] = 0
    return phone_state()


def phone_revoke(body):
    phones.data["devices"] = [d for d in phones.data["devices"] if d["id"] != body.get("id")]
    phones.save()
    return phone_state()


def phone_token_ok(token):
    if not token:
        return False
    for d in phones.data["devices"]:
        if hmac.compare_digest(d["token"], token):
            if time.time() - d.get("seen", 0) > 60:
                d["seen"] = time.time()
                phones.save()
            return True
    return False


def lan_apply():
    """Start/stop the LAN listener (and its firewall rule) to match the setting."""
    want = bool(config.data["phone"].get("enabled"))
    if want and lan["server"] is None:
        try:
            srv = ThreadingHTTPServer(("0.0.0.0", PHONE_PORT), LanHandler)
        except OSError as e:
            log("phone listener failed:", e)
            return
        srv.daemon_threads = True
        lan["server"] = srv
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", "name=" + FW_RULE, "dir=in", "action=allow",
                        "protocol=TCP", "localport=%d" % PHONE_PORT, "profile=private", "remoteip=LocalSubnet"],
                       capture_output=True, creationflags=0x08000000)
        log("phone access on", PHONE_PORT)
    elif not want and lan["server"] is not None:
        lan["server"].shutdown()
        lan["server"].server_close()
        lan["server"] = None
        subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", "name=" + FW_RULE],
                       capture_output=True, creationflags=0x08000000)
        log("phone access off")


def translate_once(body):
    text = str(body.get("text") or "").strip()
    if not text:
        raise ValueError("empty")
    out, src = chat.translate(text, body.get("target") or config.data["translator"].get("target", "ko"))
    return {"text": out, "src": src}


def info():
    return {"version": APP_VERSION, "dataDir": DATA_DIR, "elevated": bool(ctypes.windll.shell32.IsUserAnAdmin()),
            "task": subprocess.run(["schtasks", "/query", "/tn", "Whip"], capture_output=True,
                                   creationflags=0x08000000).returncode == 0,
            "port": PORT, "phonePort": PHONE_PORT, "python": sys.version.split()[0]}


TASK_CACHE = []      # schtasks query result, checked once per server run


def status():
    out = {"version": APP_VERSION, "riot": False, "valorant": None, "league": None,
           "elevated": bool(ctypes.windll.shell32.IsUserAnAdmin()),
           "task": subprocess.run(["schtasks", "/query", "/tn", "Whip"], capture_output=True,
                                  creationflags=0x08000000).returncode == 0 if not TASK_CACHE else TASK_CACHE[0],
           "lowered": "--lowered" in sys.argv and not os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".git"))}
    TASK_CACHE[:] = [out["task"]]
    try:
        a = val.ensure_auth()
        out["riot"] = True
        out["puuid"] = a["puuid"]
        out["region"] = val.region
        out["name"] = val.names([a["puuid"]]).get(a["puuid"], "") if val.region else ""
        out["valorant"] = val.game_state()
    except (val_mod.NotRunning, HttpError) as e:
        out["riotError"] = str(e)
    try:
        out["league"] = lol.phase()
    except (lol_mod.NotRunning, HttpError):
        pass
    return out


DEFAULT_TIMERS = {"enabled": True, "size": 0.27, "x": 0.0, "y": 0.0, "font": 1.0, "left": False, "key": "F8", "auto": True}
config.data["lol"].setdefault("timers", dict(DEFAULT_TIMERS))
lol_timer_preview = {"until": 0}


def lol_timers_preview(body):
    lol_timer_preview["until"] = time.time() + 20 if body.get("on", True) else 0
    return {"ok": True, "until": lol_timer_preview["until"]}


def set_config(body):
    il = body.get("instalock")
    if isinstance(il, dict):
        cur = config.data["instalock"]
        if "enabled" in il:
            cur["enabled"] = bool(il["enabled"])
        if isinstance(il.get("agents"), list):
            cur["agents"] = [str(a) for a in il["agents"]][:10]
        if "delay" in il:
            cur["delay"] = min(30.0, max(0.0, float(il["delay"] or 0)))
        if "lock" in il:
            cur["lock"] = bool(il["lock"])
        for k in ("random", "acknowledged"):
            if k in il:
                cur[k] = bool(il[k])
        if isinstance(il.get("favorites"), list):
            cur["favorites"] = [str(a) for a in il["favorites"]][:8]
    lc = body.get("lol")
    if isinstance(lc, dict):
        cur = config.data["lol"]
        for k in ("autoAccept", "autoBan", "autoPick", "autoBuild"):
            if k in lc:
                cur[k] = bool(lc[k])
        if "delay" in lc:
            cur["delay"] = min(25.0, max(0.0, float(lc["delay"] or 0)))
        tm = lc.get("timers")
        if isinstance(tm, dict):
            t = cur.setdefault("timers", dict(DEFAULT_TIMERS))
            for k in ("enabled", "left", "auto", "estimate", "alive", "auto_mark"):
                if k in tm:
                    t[k] = bool(tm[k])
            if tm.get("key") in ("F6", "F7", "F8", "F9", "INSERT", "HOME", "PAGEUP"):
                t["key"] = tm["key"]
            for k, lo, hi in (("size", 0.1, 0.5), ("x", -0.1, 0.3), ("y", -0.1, 0.3), ("font", 0.6, 2.0), ("adj", 0.7, 1.4)):
                if k in tm:
                    t[k] = min(hi, max(lo, float(tm[k] or 0)))
        if isinstance(lc.get("roles"), dict):
            for role, v in lc["roles"].items():
                if role in cur["roles"] and isinstance(v, dict):
                    for kind in ("ban", "pick"):
                        if isinstance(v.get(kind), list):
                            cur["roles"][role][kind] = [int(c) for c in v[kind] if str(c).lstrip("-").isdigit()][:5]
    ov = body.get("overlay")
    if isinstance(ov, dict):
        cur = config.data["overlay"]
        for k in ("enabled", "pregame", "table", "postmatch", "admin"):
            if k in ov:
                cur[k] = bool(ov[k])
        if ov.get("key") in ("TAB", "ALT", "CAPS", "F1", "F2", "F3"):
            cur["key"] = ov["key"]
        if ov.get("side") in ("left", "right", "center"):
            cur["side"] = ov["side"]
        if "scale" in ov:
            cur["scale"] = min(1.6, max(0.7, float(ov["scale"] or 1)))
        co = ov.get("callouts")
        if isinstance(co, dict):
            cc = cur.setdefault("callouts", {})
            for k in ("minimap", "bigmap"):
                if k in co:
                    cc[k] = bool(co[k])
            if co.get("mapKey") in ("M", "TAB", "ALT", "CAPS", "F1", "F2", "F3"):
                cc["mapKey"] = co["mapKey"]
            if "font" in co:
                cc["font"] = min(1.8, max(0.6, float(co["font"] or 1)))
            for k in ("minimapRect", "bigmapRect"):
                r = co.get(k, "keep")
                if r is None:
                    cc[k] = None
                elif isinstance(r, dict):
                    cc[k] = {"x": min(1, max(0, float(r.get("x", 0)))), "y": min(1, max(0, float(r.get("y", 0)))),
                             "s": min(1, max(0.02, float(r.get("s", .2)))), "rot": int(r.get("rot", 0)) % 4,
                             "side": r.get("side") if r.get("side") in ("attack", "defense") else None,
                             "flip": bool(r.get("flip"))}
    ui = body.get("ui")
    if isinstance(ui, dict):
        cur = config.data["ui"]
        if isinstance(ui.get("accent"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", ui["accent"]):
            cur["accent"] = ui["accent"]
        for k in ("perf", "sound"):
            if k in ui:
                cur[k] = bool(ui[k])
        if "volume" in ui:
            cur["volume"] = min(100, max(0, int(ui["volume"] or 0)))
        if isinstance(ui.get("weapon"), str) and re.fullmatch(r"[0-9a-f-]{36}", ui["weapon"]):
            cur["weapon"] = ui["weapon"]
    tr = body.get("translator")
    if isinstance(tr, dict):
        cur = config.data["translator"]
        for k in ("enabled", "overlay", "dm"):
            if k in tr:
                cur[k] = bool(tr[k])
        if isinstance(tr.get("target"), str) and re.fullmatch(r"[a-zA-Z-]{2,7}", tr["target"]):
            cur["target"] = tr["target"]
    fx = body.get("chatfx")
    if isinstance(fx, dict):
        cur = config.data["chatfx"]
        if "enabled" in fx:
            cur["enabled"] = bool(fx["enabled"])
        if fx.get("speed") in ("slow", "normal", "fast"):
            cur["speed"] = fx["speed"]
        if "loops" in fx:
            cur["loops"] = min(3, max(1, int(fx["loops"] or 1)))
        chat_relay.state["fx"] = cur
    ph = body.get("phone")
    if isinstance(ph, dict) and "enabled" in ph:
        config.data["phone"]["enabled"] = bool(ph["enabled"])
    config.save()
    if isinstance(ph, dict):
        lan_apply()
    return config.data


# ---- chat relay setup: an approved Whip account (default), or your own domain + Cloudflare token.
# Secrets live in relay.json and are never sent to the page.
relay_cfg = Store("relay.json", {"domain": "", "token": "", "verified": False, "devkey": "", "host": "", "link": None})
SITE = os.environ.get("WHIP_SITE", "https://whipgg.com")


def relay_host():
    d = relay_cfg.data
    if d.get("devkey") and d.get("host"):
        return d["host"]
    return ("local." + d["domain"]) if d.get("domain") and d.get("token") and d.get("verified") else ""


def relay_view(q=None):
    d = relay_cfg.data
    link = d.get("link") or None
    return {"host": relay_host(), "linked": bool(d.get("devkey")), "own": bool(d.get("token") and d.get("verified")),
            "linking": {"url": link["url"], "code": link["code"]} if link and link["expires"] > time.time() else None}


def site_post(path, body, key=None):
    dns = acme.SiteDNS(SITE, key or "")
    return dns.call(path, body)


def relay_link(body):
    """Start linking this PC to a Whip site account: the browser confirms, we poll for the key."""
    secret = secrets.token_urlsafe(32)
    r = site_post("/api/app/link/start", {"secretHash": hashlib.sha256(secret.encode()).hexdigest()})
    link = {"code": r["code"], "secret": secret, "url": "%s/account.html" % SITE,
            "expires": time.time() + 600}
    relay_cfg.data["link"] = link
    relay_cfg.save()

    def wait():
        while time.time() < link["expires"] and relay_cfg.data.get("link") is link:
            time.sleep(3)
            try:
                got = site_post("/api/app/link/poll", {"code": link["code"], "secret": link["secret"]})
            except Exception as e:
                log("relay link:", repr(e)[:120])
                continue
            if got.get("key"):
                relay_cfg.data.update(devkey=got["key"], host=got["host"], link=None)
                relay_cfg.save()
                relay_cert_job()
                return
    threading.Thread(target=wait, daemon=True).start()
    try:
        lowrights.open_url(link["url"])
    except Exception:
        pass
    return relay_status()


def relay_unlink(body):
    relay_cfg.data.update(devkey="", host="", link=None)
    relay_cfg.save()
    return relay_status()


def relay_status(q=None):
    st = chat_relay.status()
    st.update(relay_view(), fx=config.data["chatfx"], commands=chat_relay.chatfx.catalog(), renewing=relay_job["msg"])
    return st


relay_job = {"msg": "", "running": False}


def relay_cert_job(force=False):
    """Get / renew the certificate in the background, then load it into the relay."""
    d = relay_cfg.data
    host = relay_host()
    if relay_job["running"] or not host:
        return
    if not force and not acme.needs_renewal(host):
        chat_relay.start(host, config.data["chatfx"])
        return

    def run():
        relay_job["running"] = True
        try:
            dns = acme.SiteDNS(SITE, d["devkey"]) if d.get("devkey") else acme.CloudflareDNS(d["domain"], d["token"])
            acme.issue(host, dns, progress=lambda m: relay_job.update(msg="인증서: " + m))
            relay_job["msg"] = ""
        except Exception as e:
            relay_job["msg"] = "인증서 발급 실패: %s" % str(e)[:160]
            log("relay cert:", repr(e))
        finally:
            relay_job["running"] = False
            chat_relay.start(host, config.data["chatfx"])
    threading.Thread(target=run, daemon=True).start()


def relay_watch():
    checked = 0
    while True:
        try:
            host = relay_host()
            if time.time() - checked > 6 * 3600:
                checked = time.time()
                relay_cert_job()
            elif host and not chat_relay.ready() and not relay_job["running"]:
                chat_relay.start(host, config.data["chatfx"])      # its ports were busy: try again
        except Exception as e:
            log("relay watch:", repr(e))
        time.sleep(20)


def riot_launch(body):
    """Open the Riot Client (and optionally a game) normally; no relay, no restart."""
    import subprocess
    prod0 = {"valorant": "valorant", "league": "league_of_legends"}.get(body.get("product"))
    try:                                   # chat animation set up and client closed: start it through the relay, like the settings button
        if chat_relay.ready() and not chat_relay.running("RiotClientServices.exe"):
            chat_relay.launch(prod0)
            return {"ok": True, "relay": True}
    except Exception:
        pass
    path = chat_relay.riot_client_path()
    if not path:
        raise RuntimeError("Riot Client 설치 위치를 찾지 못했어요")
    prod = {"valorant": "valorant", "league": "league_of_legends"}.get(body.get("product"))
    args = [path] + (["--launch-product=%s" % prod, "--launch-patchline=live"] if prod else [])
    if not lowrights.spawn(args, wait=5):             # never with our admin rights
        subprocess.Popen(args, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), close_fds=True)
    return {"ok": True}


def relay_launch(body):
    prod = body.get("product", "valorant")
    chat_relay.launch(None if prod in ("", "none") else "valorant" if prod == "valorant" else "league_of_legends",
                      restart=bool(body.get("restart")))
    return relay_status()


def presets_action(body):
    name = str(body.get("name") or "").strip()[:40]
    action = body.get("action")
    if action == "save" and name:
        presets.data[name] = val.loadout()
        presets.save()
        return {"saved": name}
    if action == "delete" and name in presets.data:
        presets.data.pop(name)
        presets.save()
        return {"deleted": name}
    if action == "apply" and name in presets.data:
        current = val.loadout()
        wanted = dict(presets.data[name])
        wanted["Subject"] = current.get("Subject")
        wanted["Version"] = current.get("Version")
        val.set_loadout(wanted)
        automation.event("loadout", "preset '%s' applied" % name)
        return {"applied": name}
    raise ValueError("bad preset action")


# ---- skins: what you own, and equipping one item (only that item of the loadout is changed)
SPRAY_TYPE, FLEX_TYPE = "d5f120f8-ff8c-4aac-92ea-f2b5acbe9475", "03a572de-4234-31ed-d344-ababa488f981"
UUID_RE = re.compile(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")


def val_collection(q=None):
    levels = val.owned("e7c63390-eda7-46e0-bb7a-a6abdacd2433")
    return {"levels": levels, "chromas": val.owned("3ad1b2b2-acdb-4524-852f-954a76ddae0a"),
            "cards": val.owned("3f296c07-64c3-494c-923b-fe692a4fa1bd"),
            "sprays": val.owned(SPRAY_TYPE), "flex": val.owned(FLEX_TYPE),
            "name": val.names([val.puuid]).get(val.puuid, "")}


def val_equip(body):
    def uid(k):
        v = str(body.get(k) or "")
        if not UUID_RE.fullmatch(v):
            raise ValueError("bad " + k)
        return v
    current = val.loadout()
    if body.get("card"):
        current["Identity"]["PlayerCardID"] = uid("card")
        what = "player card"
    elif body.get("slot") is not None:          # expression wheel: one of its slots
        slot, kind = int(body["slot"]), body.get("kind")
        wheel = current.get("ActiveExpressions") or []
        if not 0 <= slot < len(wheel) or kind not in ("spray", "flex"):
            raise ValueError("bad slot")
        wheel[slot] = {"TypeID": SPRAY_TYPE if kind == "spray" else FLEX_TYPE, "AssetID": uid("asset")}
        what = "expression"
    else:
        gun = uid("gun").lower()
        g = next((g for g in current["Guns"] if g["ID"].lower() == gun), None)
        if not g:
            raise ValueError("unknown weapon")
        g.update(SkinID=uid("skin"), SkinLevelID=uid("level"), ChromaID=uid("chroma"))
        what = "skin"
    val.set_loadout(current)      # Riot rejects items you don't own
    automation.event("loadout", "%s changed" % what)
    return val.loadout()


overlay_test = {"until": 0}


overlay_calib = {"target": None, "until": 0}


def overlay_calibrate(body):
    t = body.get("target")
    if t not in ("minimap", "bigmap", None):
        raise ValueError("target")
    overlay_calib.update(target=t, until=time.time() + 120 if t else 0)
    return dict(overlay_calib)


def overlay_test_start(body):
    import time
    overlay_test["until"] = time.time() + 15
    return {"ok": True, "until": overlay_test["until"]}


ROUTES_GET = {
    "/api/status": lambda q: status(),
    "/api/events": lambda q: list(events),
    "/api/config": lambda q: dict(config.data, overlayTest=overlay_test["until"], lolTimersPreview=lol_timer_preview["until"],
                                  overlayCalib=overlay_calib if overlay_calib["until"] > time.time() else None),
    "/api/val/minimap": lambda q: val.minimap_settings(),
    "/api/relay": relay_status,
    "/api/overlay/status": lambda q: overlay_status(),
    "/api/val/window": lambda q: valorant_window_mode(),
    "/api/val/live": lambda q: dict(val.live(config.data["ui"].get("weapon") or "9c82e19d-4575-0200-1a81-3eacf00cf872"), dodgeArmed=dodge_arm["on"]),
    "/api/chat/translations": lambda q: translator.recent(),
    "/api/phone": lambda q: phone_state(),
    "/api/info": lambda q: info(),
    "/api/update": lambda q: updater.status(),
    "/api/val/party": lambda q: val.party(),
    "/api/val/history": lambda q: val.history(10),
    "/api/val/last": lambda q: val.last_match(),
    "/api/val/today": lambda q: val.today(),
    "/api/val/session": lambda q: val.session(),
    "/api/val/store": lambda q: val.store(),
    "/api/val/loadout": lambda q: val.loadout(),
    "/api/val/collection": val_collection,
    "/api/val/owned": lambda q: {"skins": val.owned("e7c63390-eda7-46e0-bb7a-a6abdacd2433")},
    "/api/val/agents": lambda q: {"owned": val.owned_agents()},
    "/api/val/presets": lambda q: sorted(presets.data.keys()),
    "/api/lol/view": lambda q: lol.view(),
    "/api/lol/queues": lambda q: lol.queues(),
    "/api/lol/profile": lambda q: lol.profile(),
    "/api/lol/lanes": lambda q: lol.lanes(),
    "/api/lol/last": lambda q: {"gameId": league_match.last_game_id(lol)},
}

ROUTES_POST = {
    "/api/config": set_config,
    "/api/overlay/test": overlay_test_start,
    "/api/lol/timers/preview": lol_timers_preview,
    "/api/overlay/calibrate": overlay_calibrate,
    "/api/relay/link": relay_link,
    "/api/relay/unlink": relay_unlink,
    "/api/relay/launch": relay_launch,
    "/api/riot/launch": riot_launch,
    "/api/translate": translate_once,
    "/api/phone/code": phone_new_code,
    "/api/phone/revoke": phone_revoke,
    "/api/val/presets": presets_action,
    "/api/val/equip": val_equip,
    "/api/val/select": lambda b: (val.select_agent(b["matchId"], b["agent"]),
                                  val.lock_agent(b["matchId"], b["agent"]) if b.get("lock") else None) and {"ok": True},
    "/api/val/dodge": lambda b: val.dodge(b["matchId"]) or {"ok": True},
    "/api/val/dodge/arm": lambda b: dodge_set(bool(b.get("on"))),
    "/api/val/window": lambda b: valorant_window_mode(b),
    "/api/val/queue": lambda b: val.queue_action(b.get("action"), b.get("queue"), b.get("value")) or {"ok": True},
    "/api/lol/lobby": lambda b: lol.lobby_action(b.get("action")) or {"ok": True},
    "/api/update/check": lambda b: updater.check() and None or updater.status(),
    "/api/update/apply": lambda b: updater.apply_async() or {"ok": True},
    "/api/update/mode": lambda b: updater.set_mode(b.get("mode")) or updater.status(),
    "/api/update/setup": lambda b: updater.run_setup(),
    "/api/lol/queue": lambda b: lol.set_queue(b.get("queueId")) and {"ok": True} or {"ok": True},
    "/api/lol/positions": lambda b: lol.set_positions(b.get("first"), b.get("second")) or {"ok": True},
    "/api/lol/build": lambda b: build_data(b),
    "/api/lol/build/apply": lambda b: {"applied": lol.apply_build(int(b["champ"]),
        build_data(b)[b.get("variant") if b.get("variant") in ("popular", "best") else "popular"],
        str(b.get("title") or ""))},
}


class Handler(BaseHTTPRequestHandler):
    server_version = "Whip/" + APP_VERSION

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, data, ctype="application/json; charset=utf-8"):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def _host_ok(self):
        # blocks DNS-rebinding: only our own host names are served
        return (self.headers.get("Host") or "").lower() in ALLOWED_HOSTS

    def _guard(self):
        if not self._host_ok():
            self._json({"error": "bad host"}, 403)
            return False
        return True

    def _run(self, fn, arg):
        try:
            self._json(fn(arg))
        except (val_mod.NotRunning, lol_mod.NotRunning) as e:
            self._json({"error": str(e), "notRunning": True}, 503)
        except HttpError as e:
            self._json({"error": "Riot API %s" % e.status, "detail": e.body[:300]}, 502)
        except (KeyError, ValueError, TypeError) as e:
            self._json({"error": "bad request: %s" % e}, 400)
        except Exception as e:
            log("handler error", self.path, repr(e))
            self._json({"error": repr(e)}, 500)

    def do_GET(self):
        if not self._guard():
            return
        path = urlparse(self.path).path
        if path in ROUTES_GET:
            return self._run(ROUTES_GET[path], None)
        m = re.fullmatch(r"/api/val/match/([0-9a-f-]{36})", path)
        if m:
            return self._run(val.match_analysis, m.group(1))
        m = re.fullmatch(r"/api/val/recent/([0-9a-f-]{36})", path)
        if m:
            q = urllib.parse.parse_qs(urlparse(self.path).query).get("queue", [None])[0]
            return self._run(lambda pid: val.recent(pid, 5, q), m.group(1))
        m = re.fullmatch(r"/api/val/style/([0-9a-f-]{36})", path)
        if m:
            q = urllib.parse.parse_qs(urlparse(self.path).query).get("queue", [None])[0]
            return self._run(lambda pid: playstyle.analyse(val, pid, q), m.group(1))
        m = re.fullmatch(r"/api/lol/match/(\d+)", path)
        if m:
            return self._run(lambda gid: dict(league_match.analyze(lol, gid), riotGrade=league_match.riot_grade(lol, gid)), m.group(1))
        m = re.fullmatch(r"/api/val/profile/([0-9a-f-]{36})", path)
        if m:
            q = urllib.parse.parse_qs(urlparse(self.path).query)
            n = max(5, min(30, int((q.get("n") or ["10"])[0])))
            return self._run(lambda pu: player_profile.build(val, pu, n), m.group(1))
        self._static(path)

    def _origin_ok(self, origin):
        return origin in ALLOWED_ORIGINS

    def do_POST(self):
        if not self._guard():
            return
        # CSRF: browsers always send Origin on cross-site POSTs; require ours + JSON body
        origin = self.headers.get("Origin")
        if origin and not self._origin_ok(origin):
            return self._json({"error": "bad origin"}, 403)
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self._json({"error": "json only"}, 415)
        path = urlparse(self.path).path
        if path not in ROUTES_POST:
            return self._json({"error": "not found"}, 404)
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 1_000_000)
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json({"error": "bad json"}, 400)
        self._run(ROUTES_POST[path], body if isinstance(body, dict) else {})

    def _static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        full = os.path.normpath(os.path.join(WEB_DIR, path.lstrip("/")))
        if not full.startswith(WEB_DIR) or not os.path.isfile(full):
            return self._json({"error": "not found"}, 404)
        with open(full, "rb") as f:
            data = f.read()
        self._send(200, data, mimetypes.guess_type(full)[0] or "application/octet-stream")


PAIR_PAGE = """<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Whip 연결</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0d12;color:#e8eaf0;
font-family:system-ui,'Malgun Gothic',sans-serif}div{width:300px;text-align:center}h1{font-size:22px}input{width:100%;box-sizing:border-box;
font-size:28px;letter-spacing:8px;text-align:center;padding:12px;border-radius:12px;border:1px solid #2a3040;background:#13161e;color:#fff}
button{margin-top:14px;width:100%;padding:13px;border:0;border-radius:12px;background:#ff4d5e;color:#fff;font-size:16px;font-weight:800}
p{color:#8a90a2;font-size:14px}</style><div><h1>Whip 휴대폰 연결</h1><p>PC의 Whip 설정 → 연결에 표시된 6자리 코드를 입력하세요.</p>
<input id=c inputmode=numeric maxlength=6 autofocus><button onclick="go()">연결</button><p id=m></p></div>
<script>async function go(){const r=await fetch('/api/pair',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({code:document.getElementById('c').value,name:navigator.userAgent.slice(0,60)})});
if(r.ok)location.href='/';else document.getElementById('m').textContent='코드가 맞지 않거나 만료됐어요.'}</script></html>"""


class LanHandler(Handler):
    """Phone access over the LAN: every request needs the device cookie issued after entering the
    6-digit pairing code shown on the PC. Phone management itself stays PC-only."""

    def _token(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "whip_dev":
                return v
        return ""

    def _origin_ok(self, origin):
        return origin == "http://" + (self.headers.get("Host") or "")

    def _guard(self):
        path = urlparse(self.path).path
        if path.startswith(("/api/phone", "/api/overlay", "/api/relay", "/api/update/setup")):
            self._json({"error": "PC에서만 가능해요"}, 403)
            return False
        if path in ("/pair", "/api/pair"):
            return True
        if phone_token_ok(self._token()):
            return True
        if self.command == "GET" and not path.startswith("/api/"):
            self.send_response(302)
            self.send_header("Location", "/pair")
            self.end_headers()
        else:
            self._json({"error": "not paired"}, 401)
        return False

    def do_GET(self):
        if urlparse(self.path).path == "/pair":
            return self._send(200, PAIR_PAGE, "text/html; charset=utf-8")
        super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path == "/api/pair":
            try:
                n = min(int(self.headers.get("Content-Length") or 0), 10_000)
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._json({"error": "bad json"}, 400)
            code = str(body.get("code") or "")
            if not (pairing["code"] and pairing["until"] > time.time() and hmac.compare_digest(code, pairing["code"])):
                pairing["fails"] = pairing.get("fails", 0) + 1
                if pairing["fails"] >= 8:                        # too many wrong guesses: burn the code
                    pairing["code"], pairing["until"], pairing["fails"] = None, 0, 0
                    automation.event("phone", "잘못된 코드가 여러 번 입력돼 연결 코드를 취소했어요")
                time.sleep(1)
                return self._json({"error": "bad code"}, 403)
            pairing["fails"] = 0
            pairing["code"], pairing["until"] = None, 0         # one device per code
            token = secrets.token_urlsafe(32)
            phones.data["devices"].append({"id": secrets.token_hex(4), "token": token,
                                           "name": str(body.get("name") or "")[:60], "seen": time.time()})
            phones.save()
            automation.event("phone", "새 기기 연결됨")
            self.send_response(200)
            self.send_header("Set-Cookie", "whip_dev=%s; Max-Age=31536000; Path=/; HttpOnly; SameSite=Strict" % token)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "11")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')
            return
        super().do_POST()


OVERLAY_ALIVE = os.path.join(DATA_DIR, "overlay.alive")


def overlay_status():
    try:
        with open(OVERLAY_ALIVE, "r", encoding="utf-8") as f:
            st = json.load(f)
        st["running"] = time.time() - st.get("t", 0) < 8
        return st
    except (OSError, ValueError):
        return {"running": False}


class OverlayKeeper(threading.Thread):
    """Keeps exactly one overlay process running, normal or elevated as configured.
    The overlay is its own process (tkinter wants the main thread); it exits by itself when this
    server is gone or when the admin setting no longer matches how it runs."""
    daemon = True

    def __init__(self):
        super().__init__(name="overlay-keeper")
        self.started_at = 0
        self.started_admin = False

    def spawn(self, admin):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "overlay.py")
        exe = sys.executable
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pyw):
            exe = pyw
        args = ["-I", script, str(PORT), str(os.getpid())]
        self.started_at, self.started_admin = time.time(), admin
        if admin and not trust.is_admin() and not trust.safe_to_elevate(os.path.dirname(script)):
            # elevating files that any program can change would hand it admin rights
            config.data["overlay"]["admin"] = False
            config.save()
            automation.event("overlay", "Python이나 Whip 폴더를 일반 권한으로 바꿀 수 있어서 관리자 권한으로 켜지 않았어요")
            self.started_admin = False
            subprocess.Popen([exe] + args, creationflags=0x08000000)
        elif admin and not ctypes.windll.shell32.IsUserAnAdmin():
            # one UAC prompt; the user decides
            params = " ".join('"%s"' % a for a in args)
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 0)
            log("overlay start (admin) rc=%s" % rc)
        else:
            subprocess.Popen([exe] + args, creationflags=0x08000000)
            log("overlay start")

    def run(self):
        while True:
            try:
                admin = bool(config.data["overlay"].get("admin"))
                st = overlay_status()
                if st["running"] and (st.get("admin") or not admin):
                    pass                                    # all good (elevated server -> elevated overlay, no prompt)
                elif self.started_at and time.time() - self.started_at < 25:
                    pass                                    # starting / old one exiting / UAC prompt open
                elif admin and self.started_admin and not st["running"]:
                    # UAC declined or failed: fall back to normal mode instead of prompting again
                    config.data["overlay"]["admin"] = False
                    config.save()
                    automation.event("overlay", "관리자 권한 실행이 취소돼서 일반 권한으로 실행해요")
                    self.spawn(False)
                elif not st["running"]:
                    self.spawn(admin)
            except Exception as e:
                log("overlay keeper error", repr(e))
            time.sleep(3)


LOL_ALIVE = os.path.join(DATA_DIR, "lol_overlay.alive")


class LolOverlayKeeper(threading.Thread):
    """Keeps the League minimap-timer overlay running (it draws only while the League game is in front)."""
    daemon = True

    def __init__(self):
        super().__init__(name="lol-overlay-keeper")
        self.started_at = 0

    def alive(self):
        try:
            with open(LOL_ALIVE, "r", encoding="utf-8") as f:
                return time.time() - json.load(f).get("t", 0) < 8
        except (OSError, ValueError):
            return False

    def spawn(self):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lol_overlay.py")
        exe = sys.executable
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pyw):
            exe = pyw
        self.started_at = time.time()
        subprocess.Popen([exe, "-I", script, str(PORT), str(os.getpid())], creationflags=0x08000000)
        log("lol overlay start")

    def run(self):
        while True:
            try:
                on = (config.data["lol"].get("timers") or {}).get("enabled", True)
                if on and not self.alive() and time.time() - self.started_at > 25:
                    self.spawn()
            except Exception as e:
                log("lol overlay keeper error", repr(e))
            time.sleep(3)


# ---- "dodge after everyone locked": wait until the loading screen starts, then close VALORANT
dodge_arm = {"on": False, "since": 0.0}


def dodge_set(on):
    dodge_arm["on"], dodge_arm["since"] = on, time.time()
    automation.event("valorant", "닷지 예약: %s" % ("모두 확정돼 로딩이 시작되면 VALORANT를 종료해요" if on else "취소"))
    return {"ok": True, "on": on}


def dodge_watch():
    while True:
        time.sleep(0.3)
        if not dodge_arm["on"]:
            continue
        try:
            me = val.puuid
            loading = False
            try:
                loading = bool((val.req("GET", "glz", "/core-game/v1/players/%s" % me) or {}).get("MatchID"))
            except HttpError:
                pass
            if loading:
                dodge_arm["on"] = False
                r = subprocess.run(["taskkill", "/F", "/IM", "VALORANT-Win64-Shipping.exe"], capture_output=True,
                                   creationflags=0x08000000)
                automation.event("valorant", "로딩 시작 → VALORANT 종료 (%s)" % ("성공" if r.returncode == 0 else "실패: 관리자 권한이 필요할 수 있어요"))
            elif time.time() - dodge_arm["since"] > 20:        # not in agent select any more: forget the request
                try:
                    in_pre = bool((val.req("GET", "glz", "/pregame/v1/players/%s" % me) or {}).get("MatchID"))
                except HttpError:
                    in_pre = False
                if not in_pre:
                    dodge_arm["on"] = False
        except Exception as e:
            log("dodge watch", repr(e))


# ---- VALORANT display mode: exclusive fullscreen can't show the overlay, "windowed fullscreen" can
def valorant_cfg_path():
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "VALORANT", "Saved", "Config")
    try:
        me = val.puuid
    except Exception:
        me = ""
    best = None
    try:
        for d in os.listdir(base):
            p = os.path.join(base, d, "WindowsClient", "GameUserSettings.ini")
            if os.path.isfile(p) and (me and d.startswith(me)):
                return p
            if os.path.isfile(p) and (best is None or os.path.getmtime(p) > os.path.getmtime(best)):
                best = p
    except OSError:
        pass
    return best


def valorant_running():
    out = subprocess.run(["tasklist", "/fi", "imagename eq VALORANT-Win64-Shipping.exe", "/fo", "csv", "/nh"], capture_output=True,
                         text=True, errors="ignore", creationflags=0x08000000).stdout
    return "valorant-win64-shipping" in out.lower()


def valorant_window_mode(body=None):
    p = valorant_cfg_path()
    if not p:
        return {"found": False}
    with open(p, encoding="utf-8", errors="ignore") as f:
        t = f.read()
    m = re.search(r"(?m)^(?:FullscreenMode)=(\d)", t) or re.search(r"(?m)^PreferredFullscreenMode=(\d)", t)
    cur = int(m.group(1)) if m else None
    if body and "mode" in body:
        want = int(body["mode"])
        if want not in (0, 1, 2):
            raise ValueError("bad mode")
        if valorant_running():
            raise RuntimeError("VALORANT를 끈 다음에 바꿔 주세요 (켜져 있으면 설정이 덮어써져요)")
        bak = p + ".whip-bak"
        if not os.path.exists(bak):
            with open(bak, "w", encoding="utf-8", newline="") as f:
                f.write(t)
        for key in ("LastConfirmedFullscreenMode", "PreferredFullscreenMode", "FullscreenMode"):
            if re.search(r"(?m)^%s=\d" % key, t):
                t = re.sub(r"(?m)^%s=\d" % key, "%s=%d" % (key, want), t)
        if not re.search(r"(?m)^FullscreenMode=\d", t):
            t = re.sub(r"(?m)^(PreferredFullscreenMode=\d[^\r\n]*)", r"\1\nFullscreenMode=%d" % want, t, count=1)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(t)
        automation.event("valorant", "VALORANT 화면 모드를 %s(으)로 바꿨어요" % {0: "전체화면", 1: "창 전체화면", 2: "창 모드"}[want])
        cur = want
    return {"found": True, "mode": cur, "running": valorant_running()}


def build_data(b):
    """Matchup build against one champion, or (opponent 0) the usual build against everyone."""
    champ, opp = int(b["champ"]), int(b.get("opponent") or 0)
    out = dict(opgg.matchup(champ, opp, b.get("position")) if opp else opgg.overall(champ, b.get("position")))
    try:
        out["extra"] = opgg.extra(champ, b.get("position"))        # tier, skill order, item stages, counters
    except Exception as e:
        log("op.gg extra", repr(e))
    return out


class OneServer(ThreadingHTTPServer):
    allow_reuse_address = False               # on Windows "reuse" lets two programs listen on one port


def main():
    if "--lowered" in sys.argv:
        automation.event("security", "보안을 위해 일반 권한으로 실행 중이에요. 새 설치 파일로 다시 설치하고 install.bat을 다시 실행해 주세요")
    automation.Instalock(val).start()
    automation.LeagueAuto(lol).start()
    srv = None
    for _ in range(20):                       # one Whip only: a second one would take over the page but not the relay
        try:
            srv = OneServer(("127.0.0.1", PORT), Handler)
            break
        except OSError:
            time.sleep(0.5)                   # the one being replaced is still closing
    if srv is None:
        log("another Whip is already running on port %d" % PORT)
        return
    srv.daemon_threads = True
    if "--no-overlay" not in sys.argv:
        OverlayKeeper().start()
        LolOverlayKeeper().start()
    threading.Thread(target=dodge_watch, daemon=True).start()
    translator.start()
    updater.start()
    threading.Thread(target=relay_watch, daemon=True).start()
    lan_apply()
    url = "http://localhost:%d" % PORT
    log("Whip %s running at %s" % (APP_VERSION, url))
    if "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: lowrights.open_url(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
