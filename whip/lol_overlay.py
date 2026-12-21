"""Whip minimap timers for League of Legends.

A transparent, click-through window laid over the League game window (borderless / windowed mode).
It draws countdowns on the minimap: first spawn of every jungle camp, and Dragon / Baron / Herald
(first spawn, then respawn after the kill). It only reads Riot's official in-game data on
https://127.0.0.1:2999 (Live Client Data) and never touches game memory or sends input.

The Live Client Data has no event for normal jungle camps, so they are only counted down until their
first spawn; epic monsters use their kill events.

  python lol_overlay.py <port> <server-pid>
  python lol_overlay.py --demo          preview with a fake clock
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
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
kernel32.OpenProcess.restype = wt.HANDLE

# ---- game constants (seconds). These change with patches; edit here if Riot changes them.
CAMP_FIRST = {"blue": 90, "gromp": 102, "wolves": 90, "raptors": 90, "red": 90, "krugs": 102}
SCUTTLE_FIRST = 195
EPIC = {                      # name: (first spawn, respawn after kill)
    "dragon": (300, 300),
    "baron": (1200, 360),
    "herald": (960, None),    # does not come back
}
ELDER_RESPAWN = 360
# ---- positions in game units, blue (Order) side; the red side is the mirror image
CAMP_POS = {"blue": (3822, 7902), "gromp": (2288, 8448), "wolves": (3780, 6444),
            "raptors": (6850, 5400), "red": (7800, 4000), "krugs": (8400, 2700)}
SCUTTLE_POS = [(4400, 9600), (10470, 5270)]
DRAGON_POS = (9866, 4414)
BARON_POS = (5007, 10471)
COLORS = {"camp": "#f2f2f2", "scuttle": "#7ce0c8", "dragon": "#ffb347", "baron": "#c58bff", "herald": "#ff7aa8"}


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


# ---------------------------------------------------------------- data
class Data:
    """Polls Whip (settings) and the game (clock + kill events) in the background."""

    def __init__(self, port, demo=False):
        self.port, self.demo = port, demo
        self.cfg = {"enabled": True, "size": 0.27, "x": 0.0, "y": 0.0, "font": 1.0, "left": False}
        self.preview = 0.0
        self.clock = None            # (game time, wall time when read)
        self.kills = []              # [(kind, event time, team or None, dragon type)]
        self.teams = {}              # player name -> "ORDER" / "CHAOS"
        self.in_game = False
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE
        self.want_game = False
        if not demo:
            threading.Thread(target=self.run_cfg, daemon=True).start()
            threading.Thread(target=self.run_game, daemon=True).start()

    def get_cfg(self):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/api/config" % self.port, timeout=3) as r:
                j = json.load(r)
            t = (j.get("lol") or {}).get("timers") or {}
            self.cfg.update({k: t[k] for k in ("enabled", "size", "x", "y", "font", "left") if k in t})
            self.preview = float(j.get("lolTimersPreview") or 0)
        except Exception:
            pass

    def run_cfg(self):
        while True:
            self.get_cfg()
            time.sleep(1.5)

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
                if n % 3 == 0:
                    ev = (self.live("eventlist") or {}).get("Events") or []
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


def all_timers(now, kills):
    """[(kind, (x, y) in game units, seconds left)]"""
    out = []
    for name, first in CAMP_FIRST.items():
        if now < first:
            x, y = CAMP_POS[name]
            out.append(("camp", (x, y), first - now))
            out.append(("camp", (MAP - x, MAP - y), first - now))
    if now < SCUTTLE_FIRST:
        for p in SCUTTLE_POS:
            out.append(("scuttle", p, SCUTTLE_FIRST - now))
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
        if demo:
            self.place((80, 60, 1600, 900))
            self.demo_t0 = time.time()
        self.tick()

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
                self.fg_ok = bool(fg) and fg == self.game_hwnd
                self.d.want_game = self.fg_ok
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

    def minimap(self, W, H):
        c = self.d.cfg
        size = c["size"] * H
        x = c["x"] * W if c.get("left") else W - size - c["x"] * W
        y = H - size - c["y"] * H
        return x, y, size

    def render(self, now):
        c = self.c
        c.delete("all")
        d = self.d
        if not self.geom or not d.cfg.get("enabled", True):
            return
        W, H = self.geom[2], self.geom[3]
        previewing = d.preview > now
        if self.demo:
            gt, kills = (now - self.demo_t0) % 400, []
        elif previewing:
            gt, kills = 10.0, []
        elif self.fg_ok and d.in_game and d.now() is not None:
            gt, kills = d.now(), d.kills
        else:
            return
        mx, my, ms = self.minimap(W, H)
        if previewing or self.demo:
            c.create_rectangle(mx, my, mx + ms, my + ms, outline="#ffcd3c", width=2, dash=(6, 4))
            c.create_text(mx + 6, my - 12, anchor="w", fill="#ffcd3c", font=(FONT, int(10 * d.cfg.get("font", 1) + 2), "bold"),
                          text="미니맵 위치 · 설정에서 크기와 위치를 맞추세요")
        fs = max(8, int(H * 0.0115 * float(d.cfg.get("font", 1.0))))
        for kind, (gx, gy), left in all_timers(gt, kills):
            px, py = mx + gx / MAP * ms, my + (1 - gy / MAP) * ms
            col = COLORS.get(kind, "#fff")
            txt = fmt(left)
            font = (FONT, fs, "bold")
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, 2), (2, 0), (-2, 0), (0, -2)):
                c.create_text(px + dx, py + dy, text=txt, fill="#000000", font=font)
            c.create_text(px, py, text=txt, fill=col, font=font)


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
