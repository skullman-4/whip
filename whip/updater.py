"""Self-update. Whip asks whipgg.com for version.json; a newer build is downloaded as whip-app.zip,
checked against the published SHA-256 and unpacked into %LOCALAPPDATA%\\Whip\\update\\app (no admin rights
needed, even when Whip is installed under Program Files). On the next start server.py runs that copy instead.

Two modes (update.json): "ask" - only tell the user, they press the button;  "auto" - install by itself
when no game is running.  A copy of Whip that is not installed (the dev folder) never updates itself.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

from common import DATA_DIR, log

HERE = os.path.dirname(os.path.abspath(__file__))
UPDATE_DIR = os.path.join(DATA_DIR, "update")
LIVE = os.path.join(UPDATE_DIR, "app")
SETTINGS = os.path.join(DATA_DIR, "update.json")
SITE = "https://whipgg.com"
NOWIN = 0x08000000


def build_of(folder):
    try:
        with open(os.path.join(folder, "build.txt")) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


BUILD = build_of(HERE)
ENABLED = os.path.exists(os.path.join(HERE, "installed.ini")) or os.path.normcase(HERE) == os.path.normcase(LIVE)
state = {"build": BUILD, "latest": 0, "available": False, "busy": False, "error": "", "checked": 0, "enabled": ENABLED}
_lock = threading.Lock()


def mode():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return "auto" if json.load(f).get("mode") == "auto" else "ask"
    except (OSError, ValueError):
        return "ask"


def set_mode(m):
    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump({"mode": "auto" if m == "auto" else "ask"}, f)


def status():
    return dict(state, mode=mode(), ready=build_of(LIVE) > BUILD)


def _get(url, limit=80 * 2 ** 20):
    req = urllib.request.Request(url, headers={"User-Agent": "Whip-updater", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(limit)


def check():
    """Look for a newer build. Returns the version info dict or None."""
    if not ENABLED:
        return None
    try:
        info = json.loads(_get("%s/version.json?t=%d" % (SITE, time.time()), 100000))
        state.update(latest=int(info["build"]), checked=int(time.time()), error="")
        state["available"] = state["latest"] > BUILD
        return info
    except Exception as e:
        state["error"] = "확인하지 못했어요: " + repr(e)[:80]
        log("update check failed", repr(e)[:120])
        return None


def download(info):
    """Fetch, verify and unpack the new files into the update folder."""
    data = _get("%s/%s" % (SITE, info.get("file", "whip-app.zip")))
    if hashlib.sha256(data).hexdigest() != str(info.get("sha256", "")).lower():
        raise RuntimeError("파일 검증에 실패했어요 (해시 불일치)")
    tmp = os.path.join(UPDATE_DIR, "new")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    zpath = os.path.join(UPDATE_DIR, "app.zip")
    with open(zpath, "wb") as f:
        f.write(data)
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            dest = os.path.normpath(os.path.join(tmp, n))
            if not dest.startswith(os.path.normpath(tmp) + os.sep):
                raise RuntimeError("잘못된 파일 경로")
        z.extractall(tmp)
    os.remove(zpath)
    if not os.path.exists(os.path.join(tmp, "server.py")) or build_of(tmp) != int(info["build"]):
        raise RuntimeError("업데이트 파일이 올바르지 않아요")
    shutil.rmtree(LIVE, ignore_errors=True)
    os.replace(tmp, LIVE)


def game_running():
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="ignore",
                             creationflags=NOWIN, timeout=15).stdout
        return "VALORANT-Win64-Shipping.exe" in out or "League of Legends.exe" in out
    except Exception:
        return False


def restart():
    """Stop this Whip (and the overlay it started) and start it again through the logon task."""
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'overlay\\.py' } | "
                        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"], creationflags=NOWIN, timeout=15)
    except Exception:
        pass
    vbs = os.path.join(HERE, "Whip.vbs")
    cmd = 'cmd /c "ping -n 4 127.0.0.1 >nul & schtasks /run /tn Whip >nul 2>&1 || wscript.exe "%s""' % vbs
    for flags in (NOWIN | 0x00000008 | 0x01000000, NOWIN | 0x00000008):        # detached (+ leave the task's job if allowed)
        try:
            subprocess.Popen(cmd, creationflags=flags, close_fds=True)
            break
        except OSError:
            continue
    log("restarting for update")
    time.sleep(0.5)
    os._exit(0)


def apply():
    """Download the newest build if needed, then restart into it."""
    with _lock:
        if state["busy"]:
            return
        state["busy"] = True
    try:
        if build_of(LIVE) <= BUILD:
            info = check()
            if not info or not state["available"]:
                return
            download(info)
        state["error"] = ""
        restart()
    except Exception as e:
        state["error"] = "업데이트 실패: " + str(e)[:100]
        log("update failed", repr(e)[:160])
    finally:
        state["busy"] = False


def apply_async():
    threading.Thread(target=apply, daemon=True).start()


def start():
    if not ENABLED:
        return

    def loop():
        time.sleep(45)
        while True:
            try:
                check()
                if state["available"] and mode() == "auto" and not game_running():
                    apply()
            except Exception as e:
                log("updater error", repr(e)[:120])
            time.sleep(3 * 3600 if not state["available"] else 20 * 60)   # in-game: try again soon

    threading.Thread(target=loop, daemon=True).start()
