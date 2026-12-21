"""Shared helpers: HTTP, JSON storage, paths."""
import base64
import json
import os
import ssl
import threading
import time
import urllib.error
import urllib.request

APP_NAME = "Whip"
APP_VERSION = "0.1.0"

DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME)
os.makedirs(DATA_DIR, exist_ok=True)

_LOCAL_CTX = ssl.create_default_context()
_LOCAL_CTX.check_hostname = False
_LOCAL_CTX.verify_mode = ssl.CERT_NONE   # Riot/League local clients use self-signed certs on 127.0.0.1
_PUBLIC_CTX = ssl.create_default_context()


class HttpError(Exception):
    def __init__(self, status, body, url):
        super().__init__("HTTP %s for %s" % (status, url))
        self.status = status
        self.body = body
        self.url = url


def http(method, url, headers=None, body=None, local=False, timeout=8):
    """Small JSON-over-HTTP helper. Returns parsed JSON (or None for empty bodies)."""
    data = None
    hdrs = {"User-Agent": "%s/%s" % (APP_NAME, APP_VERSION)}
    if headers:
        hdrs.update(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    ctx = _LOCAL_CTX if local else _PUBLIC_CTX
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise HttpError(e.code, e.read()[:2000].decode("utf-8", "replace"), url) from None
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode("utf-8", "replace")


def basic_auth(user, password):
    return "Basic " + base64.b64encode(("%s:%s" % (user, password)).encode()).decode()


def b64json(s):
    try:
        return json.loads(base64.b64decode(s + "=" * (-len(s) % 4)))
    except Exception:
        return {}


class Store:
    """Thread-safe JSON file in DATA_DIR."""

    def __init__(self, name, default):
        self.path = os.path.join(DATA_DIR, name)
        self.lock = threading.Lock()
        self.data = default
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, type(default)):
                if isinstance(default, dict):
                    merged = dict(default)
                    merged.update(loaded)
                    loaded = merged
                self.data = loaded
        except (OSError, ValueError):
            pass

    def save(self):
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)


class TTLCache:
    def __init__(self):
        self.lock = threading.Lock()
        self.items = {}

    def get(self, key, ttl):
        with self.lock:
            hit = self.items.get(key)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        return None

    def put(self, key, value):
        with self.lock:
            self.items[key] = (time.time(), value)
        return value

    def clear(self):
        with self.lock:
            self.items.clear()


def log(*parts):
    line = time.strftime("%H:%M:%S ") + " ".join(str(p) for p in parts)
    print(line, flush=True)
    try:
        with open(os.path.join(DATA_DIR, "whip.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def pid_alive(pid):
    """Is a process with this id running? (instant; avoids ~2 s timeouts connecting to a dead client)"""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259               # STILL_ACTIVE
    except Exception:
        return True
