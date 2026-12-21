"""Whip in-game overlay for VALORANT.

A transparent, click-through, always-on-top window laid over the VALORANT window.
It only draws while VALORANT is the foreground window (borderless / windowed mode -
exclusive fullscreen can't be drawn over). It never reads game memory and never sends
input: it shows data from the Whip server and only *reads* whether the table key is held.

  python overlay.py <port> <server-pid>        normal (started by server.py)
  python overlay.py --demo pregame|table|post  preview with sample data in a window
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.request

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)     # real pixels, matches GetWindowRect
except Exception:
    pass

GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x80000, 0x20
WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE, WS_EX_TOPMOST = 0x80, 0x8000000, 0x8
HWND_TOPMOST = -1
SWP_NOACTIVATE, SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW = 0x10, 0x2, 0x1, 0x40
VK = {"TAB": 0x09, "ALT": 0x12, "CAPS": 0x14, "F1": 0x70, "F2": 0x71, "F3": 0x72, "M": 0x4D}
GAME_EXE = "valorant-win64-shipping.exe"
KEY = "#010203"            # transparent color key
FONT = "Malgun Gothic"

user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.GetParent.restype = wt.HWND
kernel32.OpenProcess.restype = wt.HANDLE


# ---------------------------------------------------------------- win32 helpers
def proc_name(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = wt.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        kernel32.CloseHandle(h)


def window_rect(hwnd):
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def process_alive(pid):
    h = kernel32.OpenProcess(0x100000, False, pid)              # SYNCHRONIZE
    if not h:
        return False
    try:
        return kernel32.WaitForSingleObject(h, 0) == 0x102        # WAIT_TIMEOUT -> still running
    finally:
        kernel32.CloseHandle(h)


class RawKeys(threading.Thread):
    """Keyboard state via Raw Input with RIDEV_INPUTSINK: Windows delivers a copy of every key
    event to this (hidden, message-only) window even when another app has focus. Some games keep
    GetAsyncKeyState from seeing keys while they're focused; raw input still arrives. Read-only:
    nothing is hooked, blocked or injected."""
    daemon = True
    WM_INPUT, RID_INPUT, RIM_TYPEKEYBOARD = 0x00FF, 0x10000003, 1

    def __init__(self):
        super().__init__(name="rawkeys")
        self.down = set()
        self.ok = False

    def run(self):
        try:
            self._loop()
        except Exception:
            self.ok = False

    def _loop(self):
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        user32.DefWindowProcW.restype = LRESULT
        user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON), ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                        ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]

        class RAWINPUTDEVICE(ctypes.Structure):
            _fields_ = [("usUsagePage", wt.USHORT), ("usUsage", wt.USHORT), ("dwFlags", wt.DWORD), ("hwndTarget", wt.HWND)]

        class RAWINPUTHEADER(ctypes.Structure):
            _fields_ = [("dwType", wt.DWORD), ("dwSize", wt.DWORD), ("hDevice", wt.HANDLE), ("wParam", wt.WPARAM)]

        class RAWKEYBOARD(ctypes.Structure):
            _fields_ = [("MakeCode", wt.USHORT), ("Flags", wt.USHORT), ("Reserved", wt.USHORT), ("VKey", wt.USHORT),
                        ("Message", wt.UINT), ("ExtraInformation", wt.ULONG)]

        class RAWINPUT(ctypes.Structure):
            _fields_ = [("header", RAWINPUTHEADER), ("keyboard", RAWKEYBOARD)]

        user32.GetRawInputData.argtypes = [wt.HANDLE, wt.UINT, ctypes.c_void_p, ctypes.POINTER(wt.UINT), wt.UINT]
        user32.CreateWindowExW.restype = wt.HWND
        user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                           ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]

        def proc(hwnd, msg, wparam, lparam):
            if msg == self.WM_INPUT:
                ri = RAWINPUT()
                size = wt.UINT(ctypes.sizeof(ri))
                if user32.GetRawInputData(lparam, self.RID_INPUT, ctypes.byref(ri), ctypes.byref(size),
                                          ctypes.sizeof(RAWINPUTHEADER)) != 0xFFFFFFFF and ri.header.dwType == self.RIM_TYPEKEYBOARD:
                    vk = ri.keyboard.VKey
                    if vk in (0xA4, 0xA5):            # left/right alt -> generic ALT
                        vk = 0x12
                    if ri.keyboard.Flags & 1:         # RI_KEY_BREAK = released
                        self.down.discard(vk)
                    else:
                        self.down.add(vk)
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._proc = WNDPROC(proc)                    # keep a reference alive
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW(lpfnWndProc=self._proc, hInstance=hinst, lpszClassName="WhipRawKeys")
        user32.RegisterClassW(ctypes.byref(wc))
        hwnd = user32.CreateWindowExW(0, "WhipRawKeys", "WhipRawKeys", 0, 0, 0, 0, 0, wt.HWND(-3), None, hinst, None)
        dev = RAWINPUTDEVICE(1, 6, 0x00000100, hwnd)  # generic desktop / keyboard, RIDEV_INPUTSINK
        self.ok = bool(hwnd) and bool(user32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(dev)))
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


RAW = RawKeys()


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def process_elevated(hwnd):
    """True if the window's process runs elevated (then a non-elevated overlay can't read keys - UIPI)."""
    advapi32 = ctypes.windll.advapi32
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)
    if not h:
        return None
    tok = wt.HANDLE()
    try:
        if not advapi32.OpenProcessToken(h, 0x0008, ctypes.byref(tok)):
            return None
        val, ret = wt.DWORD(), wt.DWORD()
        advapi32.GetTokenInformation(tok, 20, ctypes.byref(val), 4, ctypes.byref(ret))   # TokenElevation
        kernel32.CloseHandle(tok)
        return bool(val.value)
    finally:
        kernel32.CloseHandle(h)


def key_down(name):
    vk = VK.get(name, 0x09)
    return vk in RAW.down or bool(user32.GetAsyncKeyState(vk) & 0x8000)


# ---------------------------------------------------------------- data
class Data:
    def __init__(self, port):
        self.base = "http://127.0.0.1:%d" % port
        self.host = "localhost:%d" % port
        self.cfg = {"enabled": True, "pregame": True, "table": True, "postmatch": True, "key": "TAB", "side": "right", "scale": 1.0}
        self.live = {"state": None, "players": []}
        self.post = None              # (shown_until, result)
        self.version = 0
        self.fail_since = None
        self.test_until = 0
        self.cfg_loaded = False
        self.trans_cfg, self.trans, self.trans_version = {}, [], None
        self.agents, self.tiers, self.agent_icons, self.maps = {}, {}, {}, {}
        self.map_art, self.tier_icons = {}, {}
        self.map_geo = {}             # mapUrl -> (xm, ym, xa, ya, [(name, x, y)])
        self.calib = None             # {"target", "until"} while a calibration is running
        self.minimap_cfg = {}
        self.img_bytes = {}           # url -> base64 png (downloaded off the UI thread)

    def want_image(self, url):
        if not url or url in self.img_bytes:
            return
        self.img_bytes[url] = None

        def fetch():
            try:
                import base64
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Whip"}), timeout=15) as r:
                    self.img_bytes[url] = base64.b64encode(r.read())
                self.version += 1
            except Exception:
                pass
        threading.Thread(target=fetch, daemon=True).start()

    def send(self, path, body, timeout=10):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Host": self.host, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"null")

    def get(self, path, timeout=10):
        req = urllib.request.Request(self.base + path, headers={"Host": self.host})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"null")

    def load_static(self):
        def fetch(u):
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Whip"}), timeout=15) as r:
                return json.loads(r.read())["data"]
        try:
            for a in fetch("https://valorant-api.com/v1/agents?isPlayableCharacter=true&language=ko-KR"):
                self.agents[a["uuid"]] = a["displayName"]
                self.agent_icons[a["uuid"]] = a["displayIcon"]
            for m in fetch("https://valorant-api.com/v1/maps?language=ko-KR"):
                self.maps[m["mapUrl"]] = m["displayName"]
                self.map_art[m["mapUrl"]] = m.get("splash") or m.get("listViewIcon")
                if m.get("xMultiplier"):
                    cos = []
                    for co in m.get("callouts") or []:
                        sup, reg = co.get("superRegionName") or "", co.get("regionName") or ""
                        name = reg if sup in ("", "Mid", reg) or len(sup) > 2 else sup + reg
                        cos.append((name, co["location"]["x"], co["location"]["y"]))
                    self.map_geo[m["mapUrl"]] = (m["xMultiplier"], m["yMultiplier"], m["xScalarToAdd"], m["yScalarToAdd"], cos)
            tiers = fetch("https://valorant-api.com/v1/competitivetiers")[-1]["tiers"]
            for t in tiers:
                self.tiers[t["tier"]] = (t["tierName"], "#" + (t.get("color") or "888888ff")[:6])
                self.tier_icons[t["tier"]] = t.get("smallIcon")
        except Exception:
            pass

    def tier(self, n):
        if not n:
            return ("언랭", "#8a90a2")
        name, color = self.tiers.get(n, ("티어 %s" % n, "#8a90a2"))
        return (name.title() if name.isupper() else name, color)

    def run(self):
        self.load_static()
        last_cfg = 0
        prev_state = None
        last_id = None
        while True:
            try:
                if time.time() - last_cfg > 1.5:
                    root = self.get("/api/config")
                    self.cfg = root.get("overlay", self.cfg)
                    self.trans_cfg = root.get("translator") or {}
                    self.cfg_loaded = True
                    if root.get("overlayCalib") != self.calib:
                        self.calib = root.get("overlayCalib")
                        self.version += 1
                    if root.get("overlayTest", 0) != self.test_until:
                        self.test_until = root.get("overlayTest", 0)
                        self.version += 1
                    last_cfg = time.time()
                    if time.time() - getattr(self, "_mm_at", 0) > 60:
                        self._mm_at = time.time()
                        try:
                            self.minimap_cfg = self.get("/api/val/minimap") or {}
                        except Exception:
                            pass
                if self.trans_cfg.get("enabled") and self.trans_cfg.get("overlay"):
                    tr = self.get("/api/chat/translations")
                    if tr.get("version") != self.trans_version:
                        self.trans_version = tr.get("version")
                        self.trans = tr.get("items") or []
                        self.version += 1
                live = self.get("/api/val/live", timeout=15)
                self.fail_since = None
                state = live.get("state")
                if state != prev_state and state == "INGAME":
                    try:
                        last = self.get("/api/val/last", timeout=30)
                        last_id = last and last.get("id")
                    except Exception:
                        pass
                if prev_state == "INGAME" and state != "INGAME" and self.cfg.get("postmatch"):
                    threading.Thread(target=self._await_result, args=(last_id,), daemon=True).start()
                prev_state = state
                if live != self.live:
                    self.live = live
                    self.version += 1
            except Exception:
                self.fail_since = self.fail_since or time.time()
            fast = self.live.get("state") == "PREGAME" or self.trans_cfg.get("enabled")
            time.sleep(2 if fast else 4)

    def _await_result(self, old_id):
        # match details show up some seconds after the match ends
        for _ in range(30):
            time.sleep(5)
            try:
                res = self.get("/api/val/last", timeout=30)
            except Exception:
                continue
            if res and res.get("id") != old_id:
                self.post = (time.time() + 25, res)
                self.version += 1
                return


# ---------------------------------------------------------------- drawing
QUEUES = {"abilitydraftarena": "건틀릿: 시스템 오류", "skirmish2v2": "2대2 스커미시", "competitive": "경쟁전", "unrated": "일반전", "swiftplay": "신속플레이", "spikerush": "스파이크 돌격",
          "deathmatch": "데스매치", "ggteam": "에스컬레이션", "hurm": "팀 데스매치", "premier": "프리미어"}
PARTY = {1: "#7c8cff", 2: "#f29e4c", 3: "#c86bfa", 4: "#5bd16f"}
BG, BG2, LINE, TEXT, DIM, ALLY, ENEMY, ACCENT = "#11141b", "#191d26", "#2a3040", "#e8eaf0", "#8a90a2", "#3ec7b0", "#ff5a6a", "#ff4d5e"


def rrect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


def clip(s, n):
    s = s or ""
    return s if len(s) <= n else s[: n - 1] + "…"


class Overlay:
    def __init__(self, data, parent_pid=None, demo=None):
        self.d = data
        self.parent = parent_pid
        self.demo = demo
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=KEY)
        self.root.attributes("-transparentcolor", KEY)
        self.c = tk.Canvas(self.root, bg=KEY, highlightthickness=0, bd=0)
        self.c.pack(fill="both", expand=True)
        self.root.update_idletasks()
        self.hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST
        if not demo:
            style |= WS_EX_TRANSPARENT          # clicks go through to the game
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)
        self.geom = None
        self.drawn = None
        self.imgs = {}
        self.admin = is_admin()
        self.game_elevated = None
        self.game_hwnd = None
        self.fg_ok = False
        self.last_fg = 0
        self.last_top = 0
        self.last_parent = 0
        self.offs = {"post": [0, 0], "pregame": [0, 0]}   # where each panel was dragged to
        self._clickable = False
        self.c.tag_bind("drag", "<ButtonPress-1>", self.post_press)
        self.c.tag_bind("drag", "<B1-Motion>", self.post_drag)
        self.c.tag_bind("postx", "<ButtonRelease-1>", self.post_close)
        self.c.tag_bind("postx", "<Enter>", lambda e: self.c.itemconfigure("postxbg", fill="#3a2028"))
        self.c.tag_bind("postx", "<Leave>", lambda e: self.c.itemconfigure("postxbg", fill=BG2))
        if demo:
            self.place((80, 60, 1600, 900))
        self.tick()

    def heartbeat(self):
        try:
            path = os.path.join(os.environ.get("LOCALAPPDATA", "."), "Whip", "overlay.alive")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"t": time.time(), "admin": self.admin, "gameElevated": self.game_elevated,
                           "rawKeys": RAW.ok}, f)
        except OSError:
            pass

    def place(self, rect):
        if rect != self.geom:
            x, y, w, h = rect
            self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
            self.geom = rect
            self.drawn = None

    def tick(self):
        now = time.time()
        try:
            if self.parent and now - self.last_parent > 2:
                self.last_parent = now
                # quit when the server is gone, or when the admin setting no longer matches how we run
                # (the server then starts us again the right way)
                # (an elevated overlay is always fine; a normal one quits when admin is wanted)
                if not process_alive(self.parent) or (self.d.cfg_loaded and self.d.cfg.get("admin") and not self.admin):
                    self.root.destroy()
                    return
                self.heartbeat()
            if not self.demo and now - self.last_fg > 0.3:
                self.last_fg = now
                fg = user32.GetForegroundWindow()
                if fg and fg != self.game_hwnd:
                    self.game_hwnd = fg if proc_name(fg) == GAME_EXE else None
                    if self.game_hwnd:
                        self.game_elevated = process_elevated(fg)
                self.fg_ok = bool(fg) and fg == self.game_hwnd
                if self.fg_ok:
                    self.place(window_rect(fg))
            # calibration starts once VALORANT is in front (so the real map is visible behind the frame)
            # the 2-minute limit is only for switching to the game; once open it stays until Enter/Esc
            cal = getattr(self, "_interactive", False) or (self.calibrating() and (self.fg_ok or self.demo))
            if cal != getattr(self, "_interactive", False):
                self.set_interactive(cal)
            if cal and not self.geom:
                self.place((0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()))
            if not self.demo and self.fg_ok and now - self.last_top > 1:
                self.last_top = now
                user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            self.render()
        except tk.TclError:
            return
        except Exception as e:
            self._err = repr(e)[:160]
        self.root.after(50, self.tick)

    def calibrating(self):
        c = self.d.calib
        return bool(c and c.get("target") and c.get("until", 0) > time.time())

    def calib_active(self):
        return getattr(self, "_interactive", False)

    def mode(self):
        cfg = self.d.cfg
        if self.calib_active():
            return "calib"
        if self.demo:
            return self.demo
        if not self.fg_ok:
            return None
        if self.d.test_until > time.time():
            return "test"
        if not cfg.get("enabled"):
            return None
        if self.d.post and self.d.post[0] > time.time():
            return "post"
        st = self.d.live.get("state")
        if st == "PREGAME" and cfg.get("pregame") and self.d.live.get("players"):
            return "pregame"
        if st == "INGAME" and self.d.live.get("loading") and cfg.get("pregame") and self.d.live.get("players"):
            return "loading"
        if st == "INGAME" and cfg.get("table") and key_down(cfg.get("key", "TAB")):
            return "table"
        return None

    def debug(self, m):
        info = (m, self.fg_ok, self.d.live.get("state"), len(self.d.live.get("players") or []), self.geom,
                bool(self.d.calib), getattr(self, "_interactive", False), getattr(self, "_err", ""))
        if info != getattr(self, "_last_dbg", None):
            self._last_dbg = info
            try:
                with open(os.path.join(os.environ.get("LOCALAPPDATA", "."), "Whip", "overlay.log"), "a", encoding="utf-8") as f:
                    f.write("%s mode=%s fg=%s state=%s players=%s geom=%s calib=%s inter=%s err=%s\n" % ((time.strftime("%H:%M:%S"),) + info))
            except OSError:
                pass

    def recent_translations(self):
        if not self.fg_ok and not self.demo:
            return []
        now = time.time()
        return [t for t in self.d.trans[:4] if now - t.get("t", 0) < 14][::-1]

    def render(self):
        m = self.mode()
        self.debug(m)
        tr = self.recent_translations()
        co = self.callout_target(m)
        sig = (m, self.d.version, self.geom, json.dumps(self.d.cfg, sort_keys=True),
               key_down(self.d.cfg.get("key", "TAB")) if m == "test" else None, tuple(t["t"] for t in tr),
               co, json.dumps(getattr(self, "cal", None), sort_keys=True) if m == "calib" else None)
        if sig == self.drawn:
            return
        self.drawn = sig
        self.set_clickable(m in ("post", "pregame"))
        self.c.delete("all")
        first = self.c.create_line(0, 0, 0, 0)          # items drawn after this belong to the panel
        self._drag_key = "post" if m == "post" else "pregame"
        if m == "pregame":
            self.draw_pregame()
        elif m == "table":
            self.draw_pregame("게임 중")          # Tab: same panel as agent select
        elif m == "loading":
            self.draw_loading()
        elif m == "post":
            self.draw_post()
        if m in ("post", "pregame"):
            for i in self.c.find_all():
                if i > first:
                    self.c.addtag_withtag("drag", i)
        elif m == "test":
            self.draw_test()
        elif m == "calib":
            self.draw_calib()
        if co and m != "calib":
            rect = (self.d.cfg.get("callouts") or {}).get(co + "Rect")
            self.draw_callouts(self.d.live.get("map"), rect)
        if tr:
            self.draw_translations(tr)

    # ------------------------------------------------ result card: drag + close
    def set_clickable(self, on):
        if on == self._clickable or getattr(self, "_interactive", False):
            return
        self._clickable = on
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        if on or self.demo:
            style &= ~WS_EX_TRANSPARENT
        else:
            style |= WS_EX_TRANSPARENT
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)

    def post_press(self, e):
        hit = self.c.find_withtag("current")
        self._pdrag = None if hit and "postx" in self.c.gettags(hit[0]) else (e.x, e.y)

    def post_drag(self, e):
        if not getattr(self, "_pdrag", None):
            return
        dx, dy = e.x - self._pdrag[0], e.y - self._pdrag[1]
        self._pdrag = (e.x, e.y)
        self.c.move("drag", dx, dy)
        off = self.offs[self._drag_key]
        off[0] += dx
        off[1] += dy

    def post_close(self, e=None):
        self.d.post = None
        self._pdrag = None
        self.drawn = None

    # ------------------------------------------------ place names (callouts)
    def callout_target(self, m):
        """'bigmap' while the map key is held, else 'minimap' (if set up and usable), else None."""
        if self.demo or not self.fg_ok or m in ("calib", "test"):
            return None
        cfg = self.d.cfg
        co = cfg.get("callouts") or {}
        if not cfg.get("enabled") or self.d.live.get("state") != "INGAME" or self.d.live.get("map") not in self.d.map_geo:
            return None
        if co.get("bigmap", True) and co.get("bigmapRect") and key_down(co.get("mapKey", "M")):
            return "bigmap"
        mm = self.d.minimap_cfg or {}
        if co.get("minimap", True) and co.get("minimapRect") and not mm.get("rotate") and not mm.get("centered"):
            return "minimap"
        return None

    def rect_px(self, r):
        W, H = (self.geom[2], self.geom[3]) if self.geom else (1920, 1080)
        return r["x"] * W, r["y"] * H, r["s"] * H

    def map_point(self, geo, x, y, rect):
        xm, ym, xa, ya, _ = geo
        u, v = y * xm + xa, x * ym + ya                    # valorant-api minimap transform
        if rect.get("flip"):
            u = 1 - u                                       # mirrored left/right
        rot = int(rect.get("rot", 0))
        side = self.d.live.get("side")
        if rect.get("side") and side and side != rect["side"]:
            rot += 2                                        # the map is drawn upside down on the other side
        for _ in range(rot % 4):                            # rotate 90 deg clockwise per step
            u, v = 1 - v, u
        X, Y, S = self.rect_px(rect)
        return X + u * S, Y + v * S

    def draw_callouts(self, map_url, rect, preview=False):
        geo = self.d.map_geo.get(map_url)
        if not geo or not rect:
            return
        c = self.c
        size = self.rect_px(rect)[2]
        fs = max(7, int(size / 72 * float((self.d.cfg.get("callouts") or {}).get("font", 1))))
        for name, x, y in geo[4]:
            px, py = self.map_point(geo, x, y, rect)
            t = c.create_text(px, py, text=name, fill="#ffffff", font=(FONT, fs, "bold"))
            x1, y1, x2, y2 = c.bbox(t)
            box = c.create_rectangle(x1 - 4, y1 - 1, x2 + 4, y2 + 1, fill="#14161d", outline="#c8a24a" if not preview else ACCENT)
            c.tag_lower(box, t)

    # ------------------------------------------------ calibration (drag the frame onto the map)
    def set_interactive(self, on):
        self._interactive = on
        style = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        if on:
            style &= ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
        else:
            style |= WS_EX_NOACTIVATE | (0 if self.demo else WS_EX_TRANSPARENT)
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)
        if on:
            self._cal_game = self.game_hwnd
            target = self.d.calib.get("target")
            co = self.d.cfg.get("callouts") or {}
            W, H = (self.geom[2], self.geom[3]) if self.geom else (1920, 1080)
            default = {"minimap": {"x": 0.012, "y": 0.04, "s": 0.42, "rot": 0},
                       "bigmap": {"x": round((W - 0.86 * H) / 2 / W, 4), "y": 0.07, "s": 0.86, "rot": 0}}[target]
            self.cal = dict(co.get(target + "Rect") or default, target=target)
            self.cal["side"] = self.d.live.get("side")
            c = self.c
            c.bind("<ButtonPress-1>", self.cal_press)
            c.bind("<B1-Motion>", self.cal_drag)
            c.bind("<MouseWheel>", lambda e: self.cal_resize(1.02 if e.delta > 0 else 1 / 1.02))
            for key, fn in (("<Return>", self.cal_save), ("<space>", self.cal_save), ("<Escape>", self.cal_cancel),
                            ("r", self.cal_rotate), ("R", self.cal_rotate),
                            ("f", self.cal_flip), ("F", self.cal_flip),
                            ("<Left>", lambda e: self.cal_move(-1, 0)), ("<Right>", lambda e: self.cal_move(1, 0)),
                            ("<Up>", lambda e: self.cal_move(0, -1)), ("<Down>", lambda e: self.cal_move(0, 1)),
                            ("<plus>", lambda e: self.cal_resize(1.01)), ("<equal>", lambda e: self.cal_resize(1.01)),
                            ("<minus>", lambda e: self.cal_resize(1 / 1.01))):
                self.root.bind(key, fn)
            self.root.focus_force()
            user32.SetForegroundWindow(self.hwnd)
        else:
            self.c.unbind("<ButtonPress-1>")
            self.c.unbind("<B1-Motion>")
            self.c.unbind("<MouseWheel>")
        self.drawn = None

    def cal_press(self, e):
        X, Y, S = self.rect_px(self.cal)
        handle = abs(e.x - (X + S)) < 22 and abs(e.y - (Y + S)) < 22
        self._drag = ("resize" if handle else "move", e.x, e.y, dict(self.cal))

    def cal_drag(self, e):
        if not getattr(self, "_drag", None):
            return
        kind, x0, y0, start = self._drag
        W, H = (self.geom[2], self.geom[3]) if self.geom else (1920, 1080)
        if kind == "move":
            self.cal["x"] = start["x"] + (e.x - x0) / W
            self.cal["y"] = start["y"] + (e.y - y0) / H
        else:
            self.cal["s"] = max(0.05, start["s"] + max(e.x - x0, e.y - y0) / H)
        self.drawn = None

    def cal_move(self, dx, dy):
        W, H = (self.geom[2], self.geom[3]) if self.geom else (1920, 1080)
        self.cal["x"] += dx / W
        self.cal["y"] += dy / H
        self.drawn = None

    def cal_resize(self, f):
        W, H = (self.geom[2], self.geom[3]) if self.geom else (1920, 1080)
        X, Y, S = self.rect_px(self.cal)
        ns = max(0.05, self.cal["s"] * f)
        d = (ns - self.cal["s"]) * H / 2                     # grow around the centre
        self.cal["s"] = ns
        self.cal["x"] -= d / W
        self.cal["y"] -= d / H
        self.drawn = None

    def cal_rotate(self, e=None):
        self.cal["rot"] = (int(self.cal.get("rot", 0)) + 1) % 4
        self.drawn = None

    def cal_flip(self, e=None):
        self.cal["flip"] = not self.cal.get("flip")
        self.drawn = None

    def cal_finish(self, save):
        target = self.cal.get("target")
        try:
            if save:
                rect = {k: self.cal[k] for k in ("x", "y", "s", "rot")}
                rect["flip"] = bool(self.cal.get("flip"))
                rect["side"] = self.d.live.get("side")      # orientation this was lined up for
                self.d.send("/api/config", {"overlay": {"callouts": {target + "Rect": rect}}})
            self.d.send("/api/overlay/calibrate", {"target": None})
        except Exception:
            pass
        self.d.calib = None
        self.d.cfg_loaded = True
        self.set_interactive(False)
        if getattr(self, "_cal_game", None):
            user32.SetForegroundWindow(self._cal_game)

    def cal_save(self, e=None):
        self.cal_finish(True)

    def cal_cancel(self, e=None):
        self.cal_finish(False)

    def draw_calib(self):
        c, S = self.c, self.S
        X, Y, Z = self.rect_px(self.cal)
        map_url = self.d.live.get("map") if self.d.live.get("map") in self.d.map_geo else "/Game/Maps/Ascent/Ascent"
        c.create_rectangle(X, Y, X + Z, Y + Z, outline=ACCENT, width=2, dash=(6, 4))
        c.create_rectangle(X + Z - 14, Y + Z - 14, X + Z + 6, Y + Z + 6, fill=ACCENT, outline="")
        self.draw_callouts(map_url, self.cal, preview=True)
        # instructions
        W = self.geom[2] if self.geom else 1920
        w = S(560)
        bx, by = (W - w) // 2, S(24)
        rrect(c, bx, by, bx + w, by + S(96), S(12), fill=BG, outline=ACCENT)
        title = "미니맵 위치 맞추기" if self.cal.get("target") == "minimap" else "큰 지도(M) 위치 맞추기"
        sd = {"attack": " (지금 공격)", "defense": " (지금 수비)"}.get(self.d.live.get("side"), "")
        title += sd
        c.create_text(bx + w // 2, by + S(20), text="Whip · " + title, fill=TEXT, font=(FONT, S(12), "bold"))
        c.create_text(bx + w // 2, by + S(48), fill="#c9ccd6", font=(FONT, S(9)),
                      text="지역 이름이 게임 지도의 실제 위치에 오도록 상자를 끌어서 옮기세요.")
        c.create_text(bx + w // 2, by + S(72), fill=DIM, font=(FONT, S(8)),
                      text="드래그: 이동 · 오른쪽 아래 네모/휠/+−: 크기 · 화살표: 1px · R: 90° 회전 · F: 좌우 반전 · Enter: 저장 · Esc: 취소")

    def draw_translations(self, items):
        """Translated chat lines, bottom-left above VALORANT's own chat box. Only you see these."""
        S, c = self.S, self.c
        H = self.geom[3] if self.geom else 1080
        K = 1.4                                   # card size relative to the original design
        w, ch, gap = S(470 * K), S(40 * K), S(6 * K)
        x = S(24)
        y = int(H * 0.60) - len(items) * (ch + gap)
        for t in items:
            col = {"team": "#3ec7b0", "party": "#7c8cff", "all": "#f2c14e"}.get(t.get("kind"), "#c9a6ff")
            rrect(c, x, y, x + w, y + ch, S(10), fill="#0f1218", outline="#2a3040")
            c.create_text(x + S(14), y + S(8), text="%s  [%s]" % (clip(t.get("from"), 16), (t.get("src") or "?").upper()),
                          anchor="nw", fill=col, font=(FONT, S(11), "bold"))
            c.create_text(x + S(14), y + S(29), text=clip(t.get("text"), 46), anchor="nw", fill=TEXT, font=(FONT, S(14), "bold"))
            y += ch + gap

    def draw_test(self):
        S, c = self.S, self.c
        w, h = S(420), S(120)
        x, y = self.side_x(w), S(110)
        rrect(c, x, y, x + w, y + h, S(12), fill=BG, outline=ACCENT, width=2)
        self.header(x, y, w, "오버레이 테스트", "")
        c.create_text(x + S(16), y + S(46), text="이 카드가 보이면 오버레이가 정상이에요.", anchor="nw", fill=TEXT, font=(FONT, S(11), "bold"))
        held = key_down(self.d.cfg.get("key", "TAB"))
        c.create_text(x + S(16), y + S(76), text="%s 키: %s" % (self.d.cfg.get("key", "TAB"), "눌림 ✓" if held else "누르고 있으면 여기 표시돼요"),
                      anchor="nw", fill=ALLY if held else DIM, font=(FONT, S(10)))

    # -------------------------------------------------- layouts
    def S(self, v):
        return int(v * float(self.d.cfg.get("scale") or 1))

    def side_x(self, w):
        W = self.geom[2] if self.geom else 1920
        side = self.d.cfg.get("side", "right")
        if side == "left":
            return self.S(24)
        if side == "center":
            return (W - w) // 2
        return W - w - self.S(24)

    def header(self, x, y, w, title, sub):
        self.c.create_text(x + self.S(14), y + self.S(14), text="WHIP", anchor="nw", fill=ACCENT, font=(FONT, self.S(9), "bold"))
        self.c.create_text(x + self.S(56), y + self.S(12), text=title, anchor="nw", fill=TEXT, font=(FONT, self.S(12), "bold"))
        self.c.create_text(x + w - self.S(14), y + self.S(14), text=sub, anchor="ne", fill=DIM, font=(FONT, self.S(9)))

    def player_row(self, x, y, w, p, me, compact=False):
        S, c = self.S, self.c
        h = S(40)
        is_me = p.get("puuid") == me
        rrect(c, x, y, x + w, y + h, S(8), fill="#2a1820" if is_me else BG2, outline="")
        if p.get("party"):
            c.create_rectangle(x, y + S(6), x + S(3), y + h - S(6), fill=PARTY.get(p["party"], DIM), outline="")
        agent = self.d.agents.get(p.get("agent"), "")
        name = p.get("name") or ("(숨김) " + agent if p.get("hidden") else "…")
        c.create_text(x + S(12), y + S(6), text=clip(name, 18 if compact else 22), anchor="nw", fill=TEXT, font=(FONT, S(10), "bold"))
        meta = [agent or "선택 중"]
        if p.get("locked") == "locked":
            meta.append("확정")
        if p.get("level"):
            meta.append("Lv %s" % p["level"])
        c.create_text(x + S(12), y + S(23), text=" · ".join(meta), anchor="nw", fill=DIM, font=(FONT, S(8)))
        tname, tcol = self.d.tier(p.get("tier"))
        rank = tname + (" %dRR" % p.get("rr", 0) if p.get("tier") else "")
        c.create_text(x + w - S(12), y + S(6), text=rank, anchor="ne", fill=tcol, font=(FONT, S(10), "bold"))
        pk, _ = self.d.tier(p.get("peak"))
        c.create_text(x + w - S(12), y + S(23), text="최고 " + pk, anchor="ne", fill=DIM, font=(FONT, S(8)))
        return h

    def draw_pregame(self, phase="요원 선택"):
        """Agent select (and the in-game Tab view): map banner, team comparison, allies, then the other team."""
        live, S, c = self.d.live, self.S, self.c
        players = live.get("players") or []
        allies = [p for p in players if p.get("team") == "ally"]
        enemies = [p for p in players if p.get("team") == "enemy"]
        me = live.get("me")
        w = S(420)
        x, y = self.side_x(w) + self.offs["pregame"][0], S(80) + self.offs["pregame"][1]
        h = S(196) + S(16) + len(allies) * S(44) + (S(24) + len(enemies) * S(44) if enemies else 0) + S(6)
        rrect(c, x, y, x + w, y + h, S(16), fill=BG, outline=LINE)
        # title bar
        rrect(c, x + S(12), y + S(11), x + S(32), y + S(31), S(5), fill=ACCENT, outline="")
        c.create_text(x + S(22), y + S(21), text="W", fill="#fff", font=(FONT, S(9), "bold"))
        c.create_text(x + S(40), y + S(21), text="Whip", anchor="w", fill=TEXT, font=(FONT, S(11), "bold"))
        rrect(c, x + w - S(96), y + S(11), x + w - S(12), y + S(31), S(10), fill="#2a1820", outline="#5a2832")
        c.create_oval(x + w - S(88), y + S(18), x + w - S(82), y + S(24), fill=ACCENT, outline="")
        c.create_text(x + w - S(50), y + S(21), text=phase, fill="#ffb0b8", font=(FONT, S(8), "bold"))
        # map banner
        by = y + S(42)
        rrect(c, x + S(12), by, x + w - S(12), by + S(56), S(10), fill="#1a1d26", outline=LINE)
        bw, bh = w - S(26), S(54)
        art = self.image_cover(self.d.map_art.get(live.get("map")), bw, bh)
        if art:   # the map picture runs under the text too; a light shade on the left keeps the text readable
            c.create_image(x + S(13), by + S(1), image=art, anchor="nw")
            for i, st in enumerate(("gray50", "gray50", "gray25", "gray25", "gray12", "gray12")):
                fx = x + S(13) + i * S(22)
                c.create_rectangle(fx, by + S(1), fx + S(22), by + S(55), fill="#0b0d12", outline="", stipple=st)
        mapname = self.d.maps.get(live.get("map"), (live.get("map") or "").split("/")[-1])
        c.create_text(x + S(24), by + S(22), text=mapname.upper(), anchor="w", fill="#fff", font=(FONT, S(17), "bold italic"))
        side = {"Red": "공격", "Blue": "수비"}.get(live.get("side"), "")
        c.create_text(x + S(24), by + S(43), text="%s · %s" % (QUEUES.get(live.get("queue"), live.get("queue") or ""), side),
                      anchor="w", fill="#c9ccd6", font=(FONT, S(8), "bold"))
        mine = next((p for p in allies if p.get("puuid") == me), {})
        if mine.get("locked") == "locked" and mine.get("agent"):
            label = "%s 고정됨" % self.d.agents.get(mine["agent"], "")
            rrect(c, x + w - S(110), by + S(8), x + w - S(20), by + S(26), S(9), fill="#3a1820", outline="#7a2a38")
            c.create_text(x + w - S(65), by + S(17), text=label, fill="#ff9aa5", font=(FONT, S(8), "bold"))
        # team comparison
        cy = by + S(66)
        rrect(c, x + S(12), cy, x + w - S(12), cy + S(62), S(10), fill="#14161d", outline=LINE)
        avg = lambda ps: (sum(p["tier"] for p in ps if p.get("tier", 0) > 2) / max(1, sum(1 for p in ps if p.get("tier", 0) > 2))) or 0
        a_avg, e_avg = avg(allies), avg(enemies)
        an, acol = self.d.tier(round(a_avg)) if a_avg else ("-", DIM)
        c.create_text(x + S(24), cy + S(14), text="아군", anchor="w", fill=ALLY, font=(FONT, S(7), "bold"))
        c.create_text(x + S(24), cy + S(30), text=an, anchor="w", fill=acol, font=(FONT, S(10), "bold"))
        c.create_text(x + w // 2, cy + S(13), text="VS", fill=DIM, font=(FONT, S(8), "bold"))
        if enemies:
            en, ecol = self.d.tier(round(e_avg)) if e_avg else ("-", DIM)
            c.create_text(x + w - S(24), cy + S(14), text="적", anchor="e", fill=ENEMY, font=(FONT, S(7), "bold"))
            c.create_text(x + w - S(24), cy + S(30), text=en, anchor="e", fill=ecol, font=(FONT, S(10), "bold"))
            bx1, bx2 = x + w // 2 - S(60), x + w // 2 + S(60)
            share = a_avg / (a_avg + e_avg) if a_avg + e_avg else .5
            c.create_rectangle(bx1, cy + S(24), bx1 + (bx2 - bx1) * share, cy + S(27), fill="#5b8cff", outline="")
            c.create_rectangle(bx1 + (bx2 - bx1) * share, cy + S(24), bx2, cy + S(27), fill=ENEMY, outline="")
            diff = a_avg - e_avg if a_avg and e_avg else 0
            verdict = ("압도적 우세" if diff >= 3 else "우세" if diff >= 1.2 else "압도적 열세" if diff <= -3 else "열세" if diff <= -1.2 else "비슷함")
            vcol = "#3fd17a" if diff >= 1.2 else ENEMY if diff <= -1.2 else "#c9ccd6"
            c.create_text(x + w // 2, cy + S(48), text=verdict + " · 우리 팀 기준", fill=vcol, font=(FONT, S(8), "bold"))
        else:
            c.create_text(x + w // 2, cy + S(48), text="상대 팀 정보 없음", fill=DIM, font=(FONT, S(8)))
        # rows
        yy = cy + S(72)

        def section(label, col, ps):
            nonlocal yy
            c.create_oval(x + S(14), yy + S(4), x + S(20), yy + S(10), fill=col, outline="")
            c.create_text(x + S(26), yy + S(7), text=label, anchor="w", fill=col, font=(FONT, S(7), "bold"))
            yy += S(16)
            for p in ps:
                self.pregame_row(x + S(10), yy, w - S(20), p, me)
                yy += S(44)
        section("아군", "#5b8cff", allies)
        if enemies:
            yy += S(8)
            section("적", ENEMY, enemies)

    def pregame_row(self, x, y, w, p, me):
        S, c = self.S, self.c
        h = S(40)
        is_me = p.get("puuid") == me
        rrect(c, x, y, x + w, y + h, S(8), fill="#2a1820" if is_me else "#171a22", outline="#5a2832" if is_me else "")
        if p.get("party"):
            c.create_rectangle(x + S(1), y + S(8), x + S(4), y + h - S(8), fill=PARTY.get(p["party"], DIM), outline="")
        # agent icon or "?"
        ic = self.image(self.d.agent_icons.get(p.get("agent")), S(30)) if p.get("agent") else None
        rrect(c, x + S(8), y + S(5), x + S(38), y + S(35), S(7), fill="#20242e", outline="")
        if ic:
            c.create_image(x + S(23), y + S(20), image=ic)
        else:
            c.create_text(x + S(23), y + S(20), text="?", fill=DIM, font=(FONT, S(11), "bold"))
        name = p.get("name") or ""
        gn, _, tag = name.partition("#")
        hidden = not gn
        c.create_text(x + S(46), y + S(12), text=clip("숨김" if hidden else gn, 9), anchor="w", fill=TEXT if not hidden else "#c9ccd6",
                      font=(FONT, S(10), "bold"))
        if tag and not hidden:
            nw = tkfont.Font(family=FONT, size=S(10), weight="bold").measure(clip(gn, 9))
            c.create_text(x + S(46) + nw + S(4), y + S(13), text="#" + clip(tag, 8), anchor="w", fill=DIM, font=(FONT, S(7)))
        meta = []
        if is_me:
            meta.append("나")
        if p.get("games"):
            meta.append("WR %d%%" % round(100 * p.get("wins", 0) / max(1, p["games"])))
        if p.get("level"):
            meta.append("Lvl %s" % p["level"])
        c.create_text(x + S(46), y + S(28), text=" · ".join(meta), anchor="w", fill="#ff9aa5" if is_me else DIM, font=(FONT, S(7)))
        # recent form dots
        rc = p.get("recent")
        if rc and rc.get("games"):
            dx = x + w - S(186)
            for i, won in enumerate(rc["games"][:5]):
                col = "#3fd17a" if won is True else "#ff5a6a" if won is False else "#6b7080"
                c.create_oval(dx + i * S(9), y + S(10), dx + i * S(9) + S(6), y + S(16), fill=col, outline="")
            c.create_text(dx + S(22), y + S(28), text="%dW · %dL" % (rc["wins"], rc["losses"]), fill=DIM, font=(FONT, S(7)))
        # rank
        tname, tcol = self.d.tier(p.get("tier"))
        ri = self.image(self.d.tier_icons.get(p.get("tier")), S(22)) if p.get("tier") else None
        rx = x + w - S(118)
        if ri:
            c.create_image(rx + S(11), y + S(20), image=ri)
        else:
            c.create_oval(rx + S(6), y + S(15), rx + S(16), y + S(25), fill="#2a2e38", outline="")
        c.create_text(rx + S(28), y + S(12), text=tname, anchor="w", fill=tcol if p.get("tier") else "#c9ccd6", font=(FONT, S(9), "bold"))
        if p.get("tier"):
            c.create_text(rx + S(28), y + S(28), text="%d RR" % p.get("rr", 0), anchor="w", fill=DIM, font=(FONT, S(7)))

    def draw_loading(self):
        """Loading screen: a stats box over each player card (allies left, enemies right, in the game's order)."""
        c = self.c
        W, H = (self.geom[2], self.geom[3]) if self.geom else (1920, 1080)
        u = H / 1080.0
        U = lambda v: int(round(v * u))
        cx = W / 2
        players = self.d.live.get("players") or []
        me = self.d.live.get("me")
        for team, x0 in (("ally", cx - U(777)), ("enemy", cx + U(441))):
            for i, p in enumerate([p for p in players if p.get("team") == team][:5]):
                self.loading_box(x0, U(178 + 167 * i + 26), U, p, p.get("puuid") == me)

    def outlined(self, x, y, **kw):
        """Text with a dark outline so it stays readable over the busy picture behind a semi-transparent card."""
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, 1), (1, 0), (-1, 0), (0, -1)):
            self.c.create_text(x + dx, y + dy, **dict(kw, fill="#05070a"))
        return self.c.create_text(x, y, **kw)

    def loading_box(self, x, y, U, p, is_me):
        c = self.c
        w, h = U(334), U(94)
        txt = self.outlined
        # semi-transparent: the dark fill is a 75% dither (the overlay is a colour-keyed window, so no real alpha)
        rrect(c, x, y, x + w, y + h, U(6), fill="#0f1117", stipple="gray75", outline="#5a2832" if is_me else "#262a35")
        # rank icon (or ?)
        ri = self.image(self.d.tier_icons.get(p.get("tier")), U(30)) if p.get("tier") else None
        if ri:
            c.create_image(x + U(32), y + h // 2, image=ri)
        else:
            c.create_oval(x + U(18), y + h // 2 - U(14), x + U(46), y + h // 2 + U(14), fill="#2a2e38", outline="")
            c.create_text(x + U(32), y + h // 2, text="?", fill="#e8eaf0", font=(FONT, U(11), "bold"))
        rc = p.get("recent")
        tx = x + U(64)
        if not rc:
            txt(tx, y + h // 2, text="전적 불러오는 중…", anchor="w", fill="#e4e7ee", font=(FONT, U(9)))
            return
        if not rc.get("games"):
            txt(tx, y + h // 2, text="최근 경기 기록이 없어요", anchor="w", fill="#e4e7ee", font=(FONT, U(9)))
            return
        txt(tx, y + U(22), text="승률 %d%%" % rc.get("winRate", 0), anchor="w", fill=TEXT, font=(FONT, U(9), "bold"))
        txt(tx, y + U(41), text="%.2f K/D" % rc.get("kd", 0), anchor="w", fill="#c9ccd6", font=(FONT, U(8)))
        for j, won in enumerate(rc["games"][:5]):
            bx = tx + j * U(24)
            col = "#3a6fd8" if won is True else "#d8434f" if won is False else "#3a3e48"
            c.create_rectangle(bx, y + U(55), bx + U(18), y + U(73), fill=col, outline="")
            c.create_text(bx + U(9), y + U(64), text="W" if won is True else "L" if won is False else "-", fill="#ffffff",
                          font=(FONT, U(7), "bold"))
        rx = x + U(192)
        for k, (val, label) in enumerate((("%.1f%%" % (rc.get("hsp") or rc.get("hs") or 0), "헤드"),
                                          (rc.get("adr"), "평균 데미지"), (rc.get("acs"), "평균 점수"))):
            if val is None:
                continue
            txt(rx, y + U(22 + 21 * k), text="%s %s" % (val, label), anchor="w", fill="#e4e7ee", font=(FONT, U(8), "bold"))

    def draw_table(self):
        live, S = self.d.live, self.S
        players = live.get("players") or []
        W = self.geom[2] if self.geom else 1920
        ally = sorted([p for p in players if p.get("team") == "ally"], key=lambda p: -p.get("tier", 0))
        enemy = sorted([p for p in players if p.get("team") == "enemy"], key=lambda p: -p.get("tier", 0))
        if not enemy:                                # free-for-all
            ally, enemy = ally[0::2], ally[1::2]
            titles = ("개인전", "")
        else:
            titles = ("우리 팀", "상대 팀")
        colw = S(380)
        w = colw * 2 + S(36)
        x, y = (W - w) // 2, S(70)
        rows = max(len(ally), len(enemy))
        h = S(70) + rows * S(46) + S(8)
        rrect(self.c, x, y, x + w, y + h, S(14), fill=BG, outline=LINE)
        self.header(x, y, w, "플레이어", "%s · %d명" % (QUEUES.get(live.get("queue"), live.get("queue") or ""), len(players)))
        for i, (team, title, col) in enumerate(((ally, titles[0], ALLY), (enemy, titles[1], ENEMY))):
            cx = x + S(12) + i * (colw + S(12))
            self.c.create_text(cx, y + S(44), text=title, anchor="nw", fill=col, font=(FONT, S(9), "bold"))
            yy = y + S(64)
            for p in team:
                self.player_row(cx, yy, colw, p, live.get("me"), compact=True)
                yy += S(46)

    def image(self, url, size, ceil=False):
        """PhotoImage for url scaled down to about `size` px (Tk can only shrink by whole factors)."""
        key = (url, size, ceil)
        if key in self.imgs:
            return self.imgs[key]
        data = self.d.img_bytes.get(url)
        if data is None:
            self.d.want_image(url)
            return None
        try:
            img = tk.PhotoImage(data=data)
            f = max(1, -(-img.width() // size) if ceil else round(img.width() / size))
            img = img.subsample(f, f) if f > 1 else img
        except tk.TclError:
            img = None
        self.imgs[key] = img
        return img

    def image_cover(self, url, w, h):
        """PhotoImage of url scaled to cover w x h and cropped to exactly that box. Large pictures are averaged
        down (box filter) so they stay smooth; Tk itself can only drop pixels."""
        key = (url, "cover", w, h)
        if key in self.imgs:
            return self.imgs[key]
        data = self.d.img_bytes.get(url)
        if data is None:
            self.d.want_image(url)
            return None
        out = None
        try:
            src = tk.PhotoImage(data=data)
            iw, ih = src.width(), src.height()
            ch = min(ih, max(1, round(iw * h / w)))                # centre band with the banner's aspect ratio
            y1 = (ih - ch) // 2
            band = tk.PhotoImage()
            band.tk.call(band, "copy", src, "-from", 0, y1, iw, y1 + ch)
            out = self._box_down(band, iw, ch, w, h)
        except Exception:
            out = None
        if out is None:
            out = self.image(url, w, ceil=True)
        self.imgs[key] = out
        return out

    @staticmethod
    def _box_down(img, sw, sh, w, h):
        ppm = bytes(img.tk.call(img, "data", "-format", "ppm"))
        head = ppm.split(b"\n", 3)
        pix = head[3]
        if sw < w or sh < h:                                       # smaller than the box: let Tk stretch it instead
            return None
        xs = [(i * sw // w, max(i * sw // w + 1, (i + 1) * sw // w)) for i in range(w)]
        rows = []
        for y in range(sh):
            row = pix[y * sw * 3:(y + 1) * sw * 3]
            r = bytearray(w * 3)
            for i, (a, b) in enumerate(xs):
                n = b - a
                r[i * 3] = sum(row[a * 3:b * 3:3]) // n
                r[i * 3 + 1] = sum(row[a * 3 + 1:b * 3:3]) // n
                r[i * 3 + 2] = sum(row[a * 3 + 2:b * 3:3]) // n
            rows.append(r)
        out = bytearray()
        for j in range(h):
            y0, y1 = j * sh // h, max(j * sh // h + 1, (j + 1) * sh // h)
            n = y1 - y0
            for k in range(w * 3):
                out.append(sum(rows[y][k] for y in range(y0, y1)) // n)
        return tk.PhotoImage(data=b"P6\n%d %d\n255\n" % (w, h) + bytes(out), format="ppm")

    def draw_post(self):
        r, S, c = self.d.post[1], self.S, self.c
        w = S(380)
        x, y = self.side_x(w) + self.offs["post"][0], S(100) + self.offs["post"][1]
        h = S(352)
        won = r.get("won")
        res_col = TEXT if won is None else (ALLY if won else ENEMY)
        rrect(c, x, y, x + w, y + h, S(16), fill=BG, outline=LINE)

        # title bar
        rrect(c, x + S(14), y + S(12), x + S(40), y + S(38), S(7), fill=ACCENT, outline="")
        c.create_text(x + S(27), y + S(25), text="W", fill="#ffffff", font=(FONT, S(11), "bold"))
        c.create_text(x + S(50), y + S(25), text="Whip", anchor="w", fill=TEXT, font=(FONT, S(12), "bold"))
        c.create_line(x + S(1), y + S(50), x + w - S(1), y + S(50), fill=LINE)
        bx = x + w - S(40)
        rrect(c, bx, y + S(12), bx + S(26), y + S(38), S(7), fill=BG2, outline=LINE, tags=("postx", "postxbg"))
        c.create_text(bx + S(13), y + S(25), text="✕", fill=DIM, font=(FONT, S(10), "bold"), tags=("postx",))

        # result line
        c.create_oval(x + S(16), y + S(66), x + S(24), y + S(74), fill=res_col if won is not None else ACCENT, outline="")
        q = QUEUES.get(r.get("queue"), r.get("queue") or "")
        c.create_text(x + S(30), y + S(70), text="매치 결과 · %s" % q, anchor="w", fill=ACCENT, font=(FONT, S(9), "bold"))
        big = "%s : %s" % tuple(r["score"]) if r.get("score") else "%d위" % r["place"]
        c.create_text(x + w - S(16), y + S(80), text=big, anchor="e", fill=res_col, font=(FONT, S(24), "bold italic"))
        mapname = self.d.maps.get(r.get("map"), (r.get("map") or "").split("/")[-1])
        mins = round((r.get("length") or 0) / 60000)
        sub = "%s · %d분 · %d명 중 %d위" % (mapname, mins, r["of"], r["place"])
        if won is not None:
            sub = ("승리 · " if won else "패배 · ") + sub
        c.create_text(x + S(16), y + S(100), text=sub, anchor="w", fill=DIM, font=(FONT, S(9)))

        # agent + grade
        top = y + S(122)
        icon = self.image(self.d.agent_icons.get(r.get("agent")), S(60))
        rrect(c, x + S(16), top, x + S(76), top + S(60), S(10), fill=BG2, outline=LINE)
        if icon:
            c.create_image(x + S(46), top + S(30), image=icon)
        v = r.get("vsLobby", 0)
        grade = "S" if v >= 30 else "A" if v >= 10 else "B" if v >= -10 else "C" if v >= -25 else "D"
        gcol = {"S": "#f2c14e", "A": "#9be15d", "B": "#7c8cff", "C": "#b0b6c6", "D": "#ff7a7a"}[grade]
        rrect(c, x + S(86), top, x + S(146), top + S(60), S(10), fill=gcol, outline="")
        c.create_text(x + S(116), top + S(30), text=grade, fill="#1a1406", font=(FONT, S(26), "bold"))
        c.create_text(x + S(160), top + S(18), text="등급 " + grade, anchor="w", fill=TEXT, font=(FONT, S(13), "bold"))
        if r.get("mvp"):
            label = "매치 MVP" if r["mvp"] == "match" else "팀 MVP"
            bx = x + S(232)
            rrect(c, bx, top + S(7), bx + S(76), top + S(29), S(11), fill="#3a1820", outline="#7a2a38")
            c.create_text(bx + S(38), top + S(18), text=label, fill="#ff8a98", font=(FONT, S(9), "bold"))
        c.create_text(x + S(160), top + S(44), text="로비 평균보다 %d%% %s" % (abs(v), "높음" if v >= 0 else "낮음"),
                      anchor="w", fill=DIM, font=(FONT, S(9)))

        # stat tiles
        ty = top + S(76)
        tw = (w - S(32) - S(3) * S(8)) // 4
        delta = r.get("delta") or {}
        tiles = [("%d/%d/%d" % (r["kills"], r["deaths"], r["assists"]), "K/D/A", None),
                 (str(r["acs"]), "ACS", delta.get("acs")), (str(r["adr"]), "ADR", delta.get("adr")),
                 ("%d %%" % round(r["hs"]), "HS", delta.get("hs"))]
        for i, (val, label, dv) in enumerate(tiles):
            tx = x + S(16) + i * (tw + S(8))
            rrect(c, tx, ty, tx + tw, ty + S(58), S(10), fill=BG2, outline=LINE)
            c.create_text(tx + tw // 2, ty + S(22), text=val, fill=TEXT, font=(FONT, S(13), "bold"))
            if dv is None:
                c.create_text(tx + tw // 2, ty + S(43), text=label, fill=DIM, font=(FONT, S(8)))
            else:
                c.create_text(tx + tw // 2 - S(4), ty + S(43), text=label, anchor="e", fill=DIM, font=(FONT, S(8)))
                c.create_text(tx + tw // 2, ty + S(43), text="%+g" % dv, anchor="w",
                              fill="#3fd17a" if dv >= 0 else ENEMY, font=(FONT, S(8), "bold"))

        # footer
        fy = ty + S(76)
        foot = "K/D %.2f · 퍼스트 킬 %d" % (r.get("kd", 0), r.get("fk", 0))
        if r.get("rr") is not None:
            foot += " · RR %+d" % r["rr"]
        c.create_text(x + w // 2, fy, text=foot, fill=DIM, font=(FONT, S(9)))
        rrect(c, x + S(16), fy + S(16), x + w - S(16), fy + S(46), S(10), fill=BG2, outline=LINE)
        c.create_text(x + w // 2, fy + S(31), text="자세한 분석은 Whip 전적 탭에서  →", fill=TEXT, font=(FONT, S(9), "bold"))


# ---------------------------------------------------------------- demo data
def demo_data(d, which):
    d.load_static()
    if which == "calib":
        d.calib = {"target": "bigmap", "until": time.time() + 9e9}
    ids = list(d.agents)[:10] or [None] * 10
    names = ["Kenji#JP1", "나#KR1", "Lukas#1337", "Mira#EUW", "Nova#4444", "Reyz#0001", "Blaze#EUW2", "Ghost#666", "Ari#KR1", "Storm#9999"]
    tiers = [22, 24, 19, 18, 17, 23, 20, 16, 21, 15]
    players = []
    for i in range(10):
        players.append({"puuid": "me" if i == 1 else str(i), "name": names[i], "agent": ids[i], "tier": tiers[i], "rr": 10 * i,
                        "peak": tiers[i] + 1, "level": 50 + 13 * i, "team": "ally" if i < 5 else "enemy",
                        "locked": "locked" if i % 2 else "selected", "party": 1 if i in (1, 2) else 2 if i in (6, 7) else None,
                        "hidden": i == 8})
    import random as _r
    for i, pl in enumerate(players):
        pl["games"], pl["wins"] = 40 + i, 18 + i
        pl["recent"] = {"games": [_r.choice([True, False]) for _ in range(5)], "wins": 2, "losses": 3,
                        "winRate": 40, "kd": 1.21, "hsp": 16.2, "adr": 159, "acs": 257}
        if i >= 5:
            pl["agent"] = None if i % 2 else pl["agent"]
            pl["level"] = 0
    players[1]["locked"] = "locked"
    players[3]["name"] = ""
    d.live = {"state": "PREGAME" if which == "pregame" else "INGAME", "me": "me", "map": "/Game/Maps/Infinity/Infinity",
              "queue": "spikerush", "side": "Blue", "players": players, "loading": which == "loading"}
    players[7]["recent"] = None
    players[9]["recent"] = {"games": []}
    d.post = (time.time() + 9e9, {"queue": "spikerush", "map": "/Game/Maps/Bonsai/Bonsai", "length": 480000, "won": False,
                                  "score": [3, 4], "agent": "add6443a-41bd-e414-f6ad-e58d267f4e95", "kills": 13, "deaths": 5,
                                  "assists": 0, "acs": 439, "adr": 266, "hs": 36.0, "vsLobby": 116, "place": 1, "of": 10,
                                  "rr": None, "mvp": "match", "delta": {"acs": 247, "adr": 130, "hs": 17.0}, "fk": 1, "kd": 2.6})


def main():
    RAW.start()
    if "--keytest" in sys.argv:              # prints raw key events for 15 s (diagnostics)
        end = time.time() + 15
        last = None
        while time.time() < end:
            cur = (RAW.ok, sorted(RAW.down), proc_name(user32.GetForegroundWindow()))
            if cur != last:
                print(time.strftime("%H:%M:%S"), cur, flush=True)
                last = cur
            time.sleep(0.05)
        return
    if "--demo" in sys.argv:
        which = sys.argv[sys.argv.index("--demo") + 1] if len(sys.argv) > sys.argv.index("--demo") + 1 else "table"
        d = Data(7373)
        demo_data(d, which)
        Overlay(d, demo=which).root.mainloop()
        return
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 7373
    parent = int(sys.argv[2]) if len(sys.argv) > 2 else None
    d = Data(port)
    threading.Thread(target=d.run, daemon=True).start()
    Overlay(d, parent).root.mainloop()


if __name__ == "__main__":
    main()
