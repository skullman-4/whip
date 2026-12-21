"""Whip minimap timers for League of Legends.

A transparent, click-through window laid over the League game window (borderless / windowed mode).
It draws countdowns on the minimap: first spawn of every jungle camp, and Dragon / Baron / Herald
(first spawn, then respawn after the kill). It only reads Riot's official in-game data on
https://127.0.0.1:2999 (Live Client Data) and never touches game memory or sends input.

The Live Client Data has no event for normal jungle camps, so they are counted down until their first
spawn, then as a small dot (assumed up) until you check a camp and press the mark key (default F8) with the mouse over a camp you just cleared.
Epic monsters use their kill events.

  python lol_overlay.py <port> <server-pid>
  python lol_overlay.py --demo          preview with a fake clock
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import ssl
import sys
import threading
import time
import tkinter as tk
import urllib.request

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x80000, 0x20
WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE, WS_EX_TOPMOST = 0x80, 0x8000000, 0x8
HWND_TOPMOST = -1
SWP_NOACTIVATE, SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW = 0x10, 0x2, 0x1, 0x40
GAME_EXE = "league of legends.exe"
KEY = "#010203"
FONT = "Malgun Gothic"
MAP = 14870.0

user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.GetParent.restype = wt.HWND
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
kernel32.OpenProcess.restype = wt.HANDLE

# ---- game constants (seconds). These change with patches; edit here if Riot changes them.
CAMP_FIRST = {"blue": 55, "gromp": 67, "wolves": 55, "raptors": 55, "red": 55, "krugs": 67}      # 0:55 / 1:07 since patch 26.1
SCUTTLE_FIRST = 175          # 2:55
CAMP_RESPAWN = {"blue": 300, "red": 300, "gromp": 135, "wolves": 135, "raptors": 135, "krugs": 135}
SCUTTLE_RESPAWN = 150
KEYS = {"F6": 0x75, "F7": 0x76, "F8": 0x77, "F9": 0x78, "INSERT": 0x2D, "HOME": 0x24, "PAGEUP": 0x21}
CAMP_NEAR = 2800            # map units: the camera must be this close to a camp for a kill to count for it
MARK_RADIUS = 0.075          # of the minimap size: how close the cursor must be to a camp
EPIC = {                      # name: (first spawn, respawn after kill)
    "dragon": (300, 300),
    "baron": (1200, 360),
    "herald": (900, None),    # spawns 15:00, does not come back
}
ELDER_RESPAWN = 360
# ---- positions in game units, blue (Order) side; the red side is the mirror image
CAMP_POS = {"blue": (3822, 7902), "gromp": (2288, 8448), "wolves": (3780, 6444),
            "raptors": (6850, 5400), "red": (7800, 4000), "krugs": (8400, 2700)}
SCUTTLE_POS = [(4400, 9600), (10470, 5270)]
DRAGON_POS = (9866, 4414)
BARON_POS = (5007, 10471)
COLORS = {"camp": "#f2f2f2", "scuttle": "#7ce0c8", "dragon": "#ffb347", "baron": "#c58bff", "herald": "#ff7aa8",
          "camp~": "#a9aebd", "scuttle~": "#6fa89c"}


def proc_name(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)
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


def proc_path(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1040)
        size = wt.DWORD(1040)
        return buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else ""
    finally:
        kernel32.CloseHandle(h)


MINIMAP_BASE = 0.18          # minimap side as a fraction of the window height at MinimapScale 1.0 (HUD scale 1.0)


def read_game_cfg(exe_path):
    """Minimap settings from League's own Config/game.cfg: {"scale": float, "flip": bool}, or None."""
    try:
        cfg = os.path.join(os.path.dirname(os.path.dirname(exe_path)), "Config", "game.cfg")
        with open(cfg, encoding="utf-8", errors="ignore") as f:
            t = f.read()
        def val(k, d):
            m = re.search(r"(?im)^%s=([-0-9.]+)" % k, t)
            return float(m.group(1)) if m else d
        return {"scale": val("MinimapScale", 1.0) * val("GlobalScale", 1.0), "flip": val("FlipMiniMap", 0) >= 1}
    except OSError:
        return None


def client_rect(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, r.right - r.left, r.bottom - r.top


def process_alive(pid):
    h = kernel32.OpenProcess(0x100000, False, pid)
    if not h:
        return False
    try:
        return kernel32.WaitForSingleObject(h, 0) == 0x102
    finally:
        kernel32.CloseHandle(h)


def fmt(sec):
    sec = max(0, int(sec + 0.999))
    return "%d:%02d" % (sec // 60, sec % 60)



# ---------------------------------------------------------------- minimap camera box (screen capture)
gdi32 = ctypes.windll.gdi32


class _BIH(ctypes.Structure):
    _fields_ = [("s", wt.DWORD), ("w", wt.LONG), ("h", wt.LONG), ("p", wt.WORD), ("b", wt.WORD), ("c", wt.DWORD),
                ("si", wt.DWORD), ("x", wt.LONG), ("y", wt.LONG), ("u", wt.DWORD), ("i", wt.DWORD)]


def grab(x, y, size):
    """BGRA bytes of a square screen region (read-only screen capture; nothing is stored or sent)."""
    hdc = user32.GetDC(0)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, size, size)
    try:
        gdi32.SelectObject(mdc, bmp)
        if not gdi32.BitBlt(mdc, 0, 0, size, size, hdc, int(x), int(y), 0x00CC0020):
            return None
        bi = _BIH(ctypes.sizeof(_BIH), size, -size, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = (ctypes.c_ubyte * (size * size * 4))()
        gdi32.GetDIBits(mdc, bmp, 0, size, buf, ctypes.byref(bi), 0)
        return bytes(buf)
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(0, hdc)


_WHITE = bytes(1 if v >= 225 else 0 for v in range(256))


def camera_box(data, size):
    """The white camera rectangle League draws on its minimap -> (cx, cy) as 0..1 fractions of the map
    (y up), or None. Looks for the longest white horizontal and vertical lines."""
    b = data[0::4].translate(_WHITE)
    g = data[1::4].translate(_WHITE)
    r = data[2::4].translate(_WHITE)
    m = (int.from_bytes(b, "little") & int.from_bytes(g, "little") & int.from_bytes(r, "little")).to_bytes(len(b), "little")

    def lines(rows):
        best = [max((len(p) for p in row.split(b"\x00")), default=0) for row in rows]
        top = max(best)
        if top < size * 0.1:
            return None
        idx = [i for i, v in enumerate(best) if v >= top * 0.8]
        lo, hi = min(idx), max(idx)
        return (lo, hi) if hi - lo > size * 0.04 else None

    hr = lines([m[i * size:(i + 1) * size] for i in range(size)])
    vr = lines([m[j::size] for j in range(size)])
    if not hr or not vr:
        return None
    return ((vr[0] + vr[1]) / 2 / size, 1 - (hr[0] + hr[1]) / 2 / size)


# ---------------------------------------------------------------- data
class Data:
    """Polls Whip (settings) and the game (clock + kill events) in the background."""

    def __init__(self, port, demo=False):
        self.port, self.demo = port, demo
        self.cfg = {"enabled": True, "size": 0.27, "x": 0.0, "y": 0.0, "font": 1.0, "left": False, "key": "F8", "auto": True, "estimate": False, "alive": False, "adj": 1.0, "auto_mark": True}
        self.preview = 0.0
        self.clock = None            # (game time, wall time when read)
        self.kills = []              # [(kind, event time, team or None, dragon type)]
        self.teams = {}              # player name -> "ORDER" / "CHAOS"
        self.in_game = False
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE
        self.want_game = False
        self.marks = {}               # camp id -> game time it comes back (set by F8 or automatically)
        self.mm = None                # minimap rectangle on screen (x, y, size), set by the overlay while the game is in front
        self.cam = None               # (map x, map y, wall time): centre of the camera box on the minimap
        self.my_cs = None
        self.my_name = None
        self.last_gt = 0.0
        self.note = ("", 0.0)
        if not demo:
            threading.Thread(target=self.run_cfg, daemon=True).start()
            threading.Thread(target=self.run_game, daemon=True).start()
            threading.Thread(target=self.run_cam, daemon=True).start()

    def save_cfg(self):
        try:
            body = {"lol": {"timers": {k: self.cfg[k] for k in ("x", "y", "adj")}}}
            req = urllib.request.Request("http://127.0.0.1:%d/api/config" % self.port, data=json.dumps(body).encode(), method="POST",
                                         headers={"Host": "localhost:%d" % self.port, "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=3).read()
        except Exception:
            pass

    def get_cfg(self):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/api/config" % self.port, timeout=3) as r:
                j = json.load(r)
            t = (j.get("lol") or {}).get("timers") or {}
            self.cfg.update({k: t[k] for k in ("enabled", "size", "x", "y", "font", "left", "key", "auto", "estimate", "alive", "adj", "auto_mark") if k in t})
            self.preview = float(j.get("lolTimersPreview") or 0)
        except Exception:
            pass

    def run_cfg(self):
        while True:
            self.get_cfg()
            time.sleep(1.5)

    def run_cam(self):
        """Reads where the camera is on the minimap (white box). Only while the game window is in front."""
        while True:
            time.sleep(0.25)
            mm = self.mm
            if not (self.want_game and mm and self.in_game and self.cfg.get("enabled", True) and self.cfg.get("auto_mark", True)):
                continue
            try:
                size = int(mm[2])
                data = grab(mm[0], mm[1], size)
                c = camera_box(data, size) if data else None
                if c:
                    self.cam = (c[0] * MAP, c[1] * MAP, time.time())
            except Exception:
                pass

    def auto_mark(self, gt):
        """My creep score went up: if the camera is on a jungle camp, that camp was just killed -> start its respawn timer."""
        cam = self.cam
        if not cam or time.time() - cam[2] > 3:
            return
        best, bd = None, CAMP_NEAR
        for cid, kind, (gx, gy), first, respawn in camp_list():
            dd = ((gx - cam[0]) ** 2 + (gy - cam[1]) ** 2) ** 0.5
            if dd < bd and gt >= first:
                best, bd = (cid, respawn), dd
        if best:
            self.marks[best[0]] = gt + best[1]
            self.note = ("캠프 타이머 자동 시작 %s" % fmt(best[1]), time.time() + 1.5)

    def live(self, path):
        with urllib.request.urlopen("https://127.0.0.1:2999/liveclientdata/" + path, timeout=2, context=self.ctx) as r:
            return json.load(r)

    def run_game(self):
        n = 0
        while True:
            if not self.want_game:
                self.in_game = False
                time.sleep(1)
                continue
            try:
                st = self.live("gamestats")
                self.clock = (float(st.get("gameTime") or 0), time.time())
                self.in_game = True
                gt = self.clock[0]
                if gt < self.last_gt - 5:                 # a new game
                    self.marks, self.my_cs, self.kills = {}, None, []
                self.last_gt = gt
                try:
                    if not self.my_name:
                        self.my_name = self.live("activeplayername")
                    for p in self.live("playerlist") or []:
                        if self.my_name in (p.get("riotId"), p.get("summonerName"), p.get("riotIdGameName")):
                            cs = int((p.get("scores") or {}).get("creepScore") or 0)
                            if self.my_cs is not None and cs > self.my_cs and self.cfg.get("auto_mark", True):
                                self.auto_mark(gt)
                            self.my_cs = cs
                            break
                except Exception:
                    pass
                if n % 3 == 0:
                    try:                       # the kill list is optional: the clock alone already gives the first-spawn timers
                        ev = (self.live("eventdata") or {}).get("Events") or []
                        if not self.teams or n % 30 == 0:
                            for p in self.live("playerlist") or []:
                                for nm in (p.get("riotId"), p.get("summonerName"), p.get("riotIdGameName")):
                                    if nm:
                                        self.teams[nm] = p.get("team")
                        kills = []
                        for e in ev:
                            k = {"DragonKill": "dragon", "BaronKill": "baron", "HeraldKill": "herald"}.get(e.get("EventName"))
                            if k:
                                kills.append((k, float(e.get("EventTime") or 0), self.teams.get(e.get("KillerName")), e.get("DragonType")))
                        self.kills = kills
                    except Exception:
                        pass
                n += 1
            except Exception:
                self.in_game = False
            time.sleep(1)

    def now(self):
        if not self.clock:
            return None
        g, w = self.clock
        return g + (time.time() - w)


# ---------------------------------------------------------------- timers
def epic_timers(kills, now):
    """[(kind, seconds left)] for the epic monsters that are currently down or not spawned yet."""
    out = []
    for kind, (first, respawn) in EPIC.items():
        ks = sorted(k for k in kills if k[0] == kind)
        if not ks:
            if kind == "baron" and not any(k[0] == "herald" for k in kills):
                continue                              # Baron's countdown only shows once the Herald has been killed
            if now < first:
                out.append((kind, first - now))
            continue
        last = ks[-1]
        if respawn is None:
            continue
        rs = respawn
        if kind == "dragon":
            by_team = {}
            for _, _, team, _ in ks:
                if team:
                    by_team[team] = by_team.get(team, 0) + 1
            if last[3] == "Elder":
                rs = ELDER_RESPAWN
            elif last[2] and by_team.get(last[2], 0) == 4:
                rs = ELDER_RESPAWN                    # the 4th dragon of a team: Elder comes next
        left = last[1] + rs - now
        if left > 0:
            out.append((kind, left))
    return out


def camp_list():
    """[(id, kind, (x, y) in game units, first spawn, respawn)] for every normal camp on both sides."""
    out = []
    for name, first in CAMP_FIRST.items():
        x, y = CAMP_POS[name]
        out.append((name + "-o", "camp", (x, y), first, CAMP_RESPAWN[name]))
        out.append((name + "-c", "camp", (MAP - x, MAP - y), first, CAMP_RESPAWN[name]))
    for i, p in enumerate(SCUTTLE_POS):
        out.append(("scuttle-%d" % i, "scuttle", p, SCUTTLE_FIRST, SCUTTLE_RESPAWN))
    return out


def all_timers(now, kills, marks=None, estimate=False, alive=True):
    """[(kind, (x, y) in game units, seconds left)]. marks: {camp id: game time it comes back} set by the player.
    After the first spawn a camp is shown as a small dot ("camp!") = assumed up, until the player marks it.
    With estimate on instead, camps nobody marked keep a guessed cycle (kind "camp~", "scuttle~")."""
    marks = marks or {}
    out = []
    for cid, kind, pos, first, respawn in camp_list():
        mk = marks.get(cid, 0)
        if now < first:
            out.append((kind, pos, first - now))
        elif mk > now:
            out.append((kind, pos, mk - now))
        elif estimate:
            base = max(first, mk)
            n = int((now - base) // respawn) + 1
            out.append((kind + "~", pos, base + n * respawn - now))
        elif alive:
            out.append((kind + "!", pos, 0))             # assumed up until you check it and press the mark key
    for kind, left in epic_timers(kills, now):
        out.append((kind, DRAGON_POS if kind == "dragon" else BARON_POS, left))
    return out


# ---------------------------------------------------------------- window
class Overlay:
    def __init__(self, data, parent_pid=None, demo=False):
        self.d, self.parent, self.demo = data, parent_pid, demo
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
            style |= WS_EX_TRANSPARENT
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style)
        self.geom = None
        self.game_hwnd = None
        self.fg_ok = False
        self.last_fg = self.last_top = self.last_beat = self.last_parent = 0
        self.toast = ("", 0.0)
        self.key_was = False
        self.last_gt = 0.0
        self.gamecfg = None
        self.gamecfg_at = 0.0
        self.local_preview = 0.0
        self.save_due = 0
        if demo:
            self.place((80, 60, 1600, 900))
            self.demo_t0 = time.time()
        self.tick()
        self.poll_key()

    def place(self, rect):
        if rect != self.geom:
            x, y, w, h = rect
            self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
            self.geom = rect

    def beat(self, now):
        if now - self.last_beat < 2:
            return
        self.last_beat = now
        try:
            p = os.path.join(os.environ.get("LOCALAPPDATA", "."), "Whip", "lol_overlay.alive")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"t": now}, f)
        except OSError:
            pass

    def tick(self):
        now = time.time()
        try:
            if self.parent and now - self.last_parent > 2:
                self.last_parent = now
                if not process_alive(self.parent):
                    self.root.destroy()
                    return
            self.beat(now)
            if not self.demo and now - self.last_fg > 0.3:
                self.last_fg = now
                fg = user32.GetForegroundWindow()
                if fg and fg != self.game_hwnd:
                    self.game_hwnd = fg if proc_name(fg) == GAME_EXE else None
                    self.gamecfg_at = 0.0
                self.fg_ok = bool(fg) and fg == self.game_hwnd
                self.d.want_game = self.fg_ok
                if self.fg_ok and now - self.gamecfg_at > 5:       # the player may change the minimap size in game
                    self.gamecfg_at = now
                    self.gamecfg = read_game_cfg(proc_path(self.game_hwnd))
                if self.fg_ok:
                    self.place(client_rect(fg))
                if self.fg_ok and now - self.last_top > 1:
                    self.last_top = now
                    user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            self.render(now)
        except tk.TclError:
            return
        except Exception as e:
            self._err = repr(e)[:160]
        self.root.after(100, self.tick)

    def poll_key(self):
        """Read-only: is the mark key held? (GetAsyncKeyState; nothing is sent to the game)"""
        try:
            vk = KEYS.get(str(self.d.cfg.get("key", "F8")).upper(), 0x77)
            down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if down and not self.key_was and (self.fg_ok or self.demo):
                self.mark_camp()
            self.key_was = down
            self.nudge()
        except tk.TclError:
            return
        except Exception as e:
            self._err = repr(e)[:160]
        self.root.after(25, self.poll_key)

    NUDGE = {0x64: ("x", 1), 0x66: ("x", -1), 0x68: ("y", 1), 0x62: ("y", -1), 0x6B: ("adj", 1), 0x6D: ("adj", -1)}   # numpad 4 6 8 2 + -

    def nudge(self):
        """Numpad 4/6/8/2 move the minimap frame, + / - resize it, 0 resets. Only while the preview frame is shown."""
        now = time.time()
        if not (self.fg_ok or self.demo) or not (self.d.preview > now or self.local_preview > now or self.demo):
            return
        c = self.d.cfg
        changed = False
        for vk, (k, sgn) in self.NUDGE.items():
            if user32.GetAsyncKeyState(vk) & 0x8000:
                if k == "adj":
                    c["adj"] = min(1.4, max(0.7, float(c.get("adj", 1.0)) * (1 + 0.0008 * sgn)))
                else:
                    c[k] = min(0.3, max(-0.1, float(c.get(k, 0.0)) + 0.0004 * sgn))
                changed = True
        if user32.GetAsyncKeyState(0x60) & 0x8000:           # numpad 0: back to the automatic position
            c["x"], c["y"], c["adj"] = 0.0, 0.0, 1.0
            changed = True
        if changed:
            self.local_preview = now + 20
            self.save_due = now + 0.6
        elif getattr(self, "save_due", 0) and now > self.save_due:
            self.save_due = 0
            threading.Thread(target=self.d.save_cfg, daemon=True).start()

    def mark_camp(self):
        if not self.geom or not self.d.cfg.get("enabled", True):
            return
        gt = (time.time() - self.demo_t0) % 400 if self.demo else self.d.now()
        if gt is None:
            return
        W, H = self.geom[2], self.geom[3]
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        cx, cy = pt.x - self.geom[0], pt.y - self.geom[1]
        mx, my, ms = self.minimap(W, H)
        best, bd = None, MARK_RADIUS * ms
        for cid, kind, (gx, gy), first, respawn in camp_list():
            px, py = mx + gx / MAP * ms, my + (1 - gy / MAP) * ms
            dd = ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5
            if dd < bd:
                best, bd = (cid, respawn), dd
        if best:
            self.d.marks[best[0]] = gt + best[1]
            self.toast = ("타이머 시작 %s" % fmt(best[1]), time.time() + 1.5)
        else:
            self.toast = ("미니맵의 캠프 위에 마우스를 두고 누르세요", time.time() + 2.0)
        self.toast_pos = (cx, cy)

    def minimap(self, W, H):
        c = self.d.cfg
        g = self.gamecfg if c.get("auto", True) else None
        if g:                                    # taken from the game's own settings
            size, left = MINIMAP_BASE * g["scale"] * H * float(c.get("adj", 1.0)), g["flip"]
        else:
            size, left = c["size"] * H, bool(c.get("left"))
        x = c["x"] * W if left else W - size - c["x"] * W
        y = H - size - c["y"] * H
        return x, y, size

    def render(self, now):
        c = self.c
        c.delete("all")
        d = self.d
        if not self.geom or not d.cfg.get("enabled", True):
            return
        W, H = self.geom[2], self.geom[3]
        previewing = d.preview > now or self.local_preview > now
        if self.demo:
            gt, kills = (now - self.demo_t0) % 400, []
        elif previewing:
            gt, kills = 10.0, []
        elif self.fg_ok and d.in_game and d.now() is not None:
            gt, kills = d.now(), d.kills
        else:
            return
        mx, my, ms = self.minimap(W, H)
        if self.fg_ok:
            d.mm = (self.geom[0] + mx, self.geom[1] + my, ms)
        if d.note[1] > now:
            c.create_text(mx + ms / 2, my - 14, text=d.note[0], fill="#ffcd3c", font=(FONT, max(9, int(H * 0.012)), "bold"))
        if previewing or self.demo:
            c.create_rectangle(mx, my, mx + ms, my + ms, outline="#ffcd3c", width=2, dash=(6, 4))
            c.create_text(mx + 6, my - 12, anchor="w", fill="#ffcd3c", font=(FONT, int(10 * d.cfg.get("font", 1) + 2), "bold"),
                          text="숫자패드 4·6·8·2 = 이동, + / - = 크기, 0 = 처음 위치")
            for lx, ly in ((DRAGON_POS), (BARON_POS), (500, 500), (MAP - 500, MAP - 500)):      # landmarks: dragon, baron, both fountains
                qx, qy = mx + lx / MAP * ms, my + (1 - ly / MAP) * ms
                c.create_line(qx - 7, qy, qx + 7, qy, fill="#ffcd3c", width=2)
                c.create_line(qx, qy - 7, qx, qy + 7, fill="#ffcd3c", width=2)
        g = self.gamecfg if d.cfg.get("auto", True) else None
        fs = max(8, int(H * 0.0067 * (g["scale"] if g else 1.5) * float(d.cfg.get("font", 1.0))))
        font = (FONT, fs, "bold")
        NAMES = {"dragon": "용", "baron": "바론", "herald": "전령"}
        slots = {}                                  # Baron and Herald share one pit: stack their labels
        for kind, (gx, gy), left in all_timers(gt, kills, self.d.marks, d.cfg.get("estimate", False), d.cfg.get("alive", False)):
            key = (round(gx / 400), round(gy / 400))
            n = slots.get(key, 0)
            slots[key] = n + 1
            px, py = mx + gx / MAP * ms, my + (1 - gy / MAP) * ms + n * fs * 1.5
            col = COLORS.get(kind, "#fff")
            if kind.endswith("!"):                    # "spawned": just a small dot so the minimap stays readable
                r = max(3, fs * 0.3)
                c.create_oval(px - r - 1, py - r - 1, px + r + 1, py + r + 1, fill="#000000", outline="")
                c.create_oval(px - r, py - r, px + r, py + r, fill=COLORS.get(kind[:-1], "#fff"), outline="")
                continue
            txt = ("%s %s" % (NAMES[kind], fmt(left))) if kind in NAMES else (("~" + fmt(left)) if kind.endswith("~") else fmt(left))
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, 1), (1, 0), (-1, 0), (0, -1)):
                c.create_text(px + dx, py + dy, text=txt, fill="#000000", font=font)
            c.create_text(px, py, text=txt, fill=col, font=font)
        if self.toast[1] > now and getattr(self, "toast_pos", None):
            tx, ty = self.toast_pos
            for dx, dy in ((-1, -1), (1, 1), (-1, 1), (1, -1)):
                c.create_text(tx + dx, ty - 24 + dy, text=self.toast[0], fill="#000", font=(FONT, fs, "bold"))
            c.create_text(tx, ty - 24, text=self.toast[0], fill="#ffcd3c", font=(FONT, fs, "bold"))


def main():
    demo = "--demo" in sys.argv
    port = 7373
    parent = None
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args:
        port = int(args[0])
    if len(args) > 1:
        parent = int(args[1])
    Overlay(Data(port, demo), parent, demo)
    tk.mainloop()


if __name__ == "__main__":
    main()
