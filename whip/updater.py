"""Self-update. Whip asks whipgg.com for version.json; a newer build is downloaded as whip-app.zip,
checked (signature over "build:sha256" made with the developer's private key, then the SHA-256 itself) and unpacked
into %LOCALAPPDATA%\\Whip\\update\\app, or, when Whip runs with admin rights, into an update folder under Program
Files that normal programs cannot write. On the next start server.py runs that copy instead.

Two modes (update.json): "ask" - only tell the user, they press the button;  "auto" - install by itself
when no game is running.  A copy of Whip that is not installed (the dev folder) never updates itself.
"""
import base64
import ctypes
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

import pyrsa
import trust
import update_key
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
INSTALL = trust.install_dir(HERE)                   # the installed app folder, when the setup program made it
ENABLED = INSTALL is not None or os.path.normcase(HERE) == os.path.normcase(LIVE)
TRIED = os.path.join(UPDATE_DIR, "tried.json")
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


def target():
    """Where this run may put a new build: None if it has admin rights but no admin-only place for it."""
    if not trust.is_admin():
        return LIVE
    if INSTALL and trust.under_protected(INSTALL):
        return trust.protected_copy(INSTALL)
    return None


def status():
    t = target()
    return dict(state, mode=mode(), ready=bool(t) and build_of(t) > BUILD)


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


def verified(info):
    """(build, sha256) from version.json, only if the developer signed that pair."""
    try:
        build, digest = int(info["build"]), str(info["sha256"]).lower()
        sig = base64.b64decode(str(info["sig"]), validate=True)
    except (KeyError, TypeError, ValueError):
        raise RuntimeError("업데이트 서명이 없어요")
    if not pyrsa.verify(update_key.N, update_key.E, ("%d:%s" % (build, digest)).encode(), sig):
        raise RuntimeError("업데이트 서명이 맞지 않아요")
    return build, digest


def download(info, dest):
    """Verify the signature, fetch, check and unpack the new files into dest."""
    build, digest = verified(info)                      # nothing is downloaded without a good signature
    if build <= BUILD:
        raise RuntimeError("더 새로운 버전이 아니에요")
    data = _get("%s/%s" % (SITE, info.get("file", "whip-app.zip")))
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError("파일 검증에 실패했어요 (해시 불일치)")
    tmp = dest + ".new"                                 # same parent as dest, so just as protected
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    with zipfile.ZipFile(io.BytesIO(data)) as z:        # from memory: the checked bytes are the unpacked bytes
        for n in z.namelist():
            path = os.path.normpath(os.path.join(tmp, n))
            if not path.startswith(os.path.normpath(tmp) + os.sep):
                raise RuntimeError("잘못된 파일 경로")
        z.extractall(tmp)
    if not os.path.exists(os.path.join(tmp, "server.py")) or build_of(tmp) != build:
        raise RuntimeError("업데이트 파일이 올바르지 않아요")
    shutil.rmtree(dest, ignore_errors=True)
    os.replace(tmp, dest)


def _restarts(build):
    """Count restarts made for one build, so a copy that never takes over cannot restart Whip for ever."""
    try:
        with open(TRIED, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    n = d.get("n", 0) if d.get("build") == build else 0
    os.makedirs(UPDATE_DIR, exist_ok=True)
    with open(TRIED, "w", encoding="utf-8") as f:
        json.dump({"build": build, "n": n + 1}, f)
    return n


def verified_setup(info):
    """(build, sha256) of the setup program, only if the developer signed that pair."""
    try:
        build, digest = int(info["build"]), str(info["setup_sha256"]).lower()
        sig = base64.b64decode(str(info["setup_sig"]), validate=True)
    except (KeyError, TypeError, ValueError):
        raise RuntimeError("설치 파일 서명이 없어요")
    if not pyrsa.verify(update_key.N, update_key.E, ("setup:%d:%s" % (build, digest)).encode(), sig):
        raise RuntimeError("설치 파일 서명이 맞지 않아요")
    return build, digest


def _hold(path):
    """Open so that nothing else can change, delete or rename the file while we check it and start it."""
    create = ctypes.windll.kernel32.CreateFileW
    create.restype = ctypes.c_void_p
    handle = create(path, 0x80000000, 0x1, None, 3, 0, None)     # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING
    if handle in (None, ctypes.c_void_p(-1).value):
        raise RuntimeError("설치 파일을 열 수 없어요")
    return handle


def _elevate(path, params):
    """Windows asks the person at the PC; False when they say no."""
    return ctypes.windll.shell32.ShellExecuteW(None, "runas", path, params, None, 1) > 32


def run_setup():
    """Download the signed setup program and run it: one Windows question, everything else by itself."""
    with _lock:
        if state["busy"]:
            raise RuntimeError("이미 진행 중이에요")
        state["busy"] = True
    try:
        if game_running():
            raise RuntimeError("게임을 끈 뒤에 눌러 주세요")
        _, digest = verified_setup(json.loads(_get("%s/version.json?t=%d" % (SITE, time.time()), 100000)))
        os.makedirs(UPDATE_DIR, exist_ok=True)
        path = os.path.join(UPDATE_DIR, "Whip-Setup.exe")
        with open(path, "wb") as f:
            f.write(_get("%s/Whip-Setup.exe?t=%d" % (SITE, time.time())))
        handle = _hold(path)
        try:
            with open(path, "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != digest:
                    raise RuntimeError("설치 파일 검증에 실패했어요. 잠시 뒤에 다시 해 주세요")
            if not _elevate(path, "/SILENT /SUPPRESSMSGBOXES /NORESTART /MERGETASKS=autostart"):
                raise RuntimeError("관리자 확인을 취소해서 설치하지 않았어요")
        finally:
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
        log("setup started; closing so it can replace Whip")
        threading.Timer(1.5, os._exit, args=(0,)).start()        # free the port and the files; setup starts Whip again
        return {"ok": True}
    finally:
        state["busy"] = False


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
    vbs = os.path.join(INSTALL or HERE, "Whip.vbs")     # the installed launcher picks the newest copy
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
        dest = target()
        if not dest:
            raise RuntimeError("관리자 권한으로는 여기에 설치할 수 없어요. 새 설치 파일로 다시 설치해 주세요")
        if build_of(dest) <= BUILD:
            info = check()
            if not info or not state["available"]:
                return
            if build_of(dest + ".bad") == state["latest"]:
                raise RuntimeError("이 버전은 실행에 실패했어요. 다음 버전을 기다려 주세요")
            download(info, dest)
        if _restarts(build_of(dest)) >= 2:
            raise RuntimeError("새 버전이 적용되지 않아요. 새 설치 파일로 다시 설치해 주세요")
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
