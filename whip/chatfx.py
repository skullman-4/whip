"""Whip chat animations: pixel art made of block characters, played by editing ONE chat message.

VALORANT's chat font is proportional, but the block characters are all the same width, so every
picture is a grid of them: '#' -> █, '+' -> ▓, '-' -> ▒, '.' -> ░ (background).
Limits of the chat box: about 26 blocks per line, ~13 lines visible, under ~500 characters per
message; edits faster than ~0.3 s get dropped, so an animation sends at most ~36 edits.
All art and the font here were drawn for Whip.
"""

import random
import time

W, H = 26, 12
CELL = {"#": "█", "+": "▓", "-": "▒", ".": "░"}
MAX_EDITS = 36
SPEED = {"slow": 1.3, "normal": 1.0, "fast": 0.75}

# ------------------------------------------------------------------ 4x5 font (Whip)
FONT = {
    "A": [".##.", "#..#", "####", "#..#", "#..#"], "B": ["###.", "#..#", "###.", "#..#", "###."],
    "C": [".###", "#...", "#...", "#...", ".###"], "D": ["###.", "#..#", "#..#", "#..#", "###."],
    "E": ["####", "#...", "###.", "#...", "####"], "F": ["####", "#...", "###.", "#...", "#..."],
    "G": [".###", "#...", "#.##", "#..#", ".###"], "H": ["#..#", "#..#", "####", "#..#", "#..#"],
    "I": ["###", ".#.", ".#.", ".#.", "###"], "J": ["..##", "...#", "...#", "#..#", ".##."],
    "K": ["#..#", "#.#.", "##..", "#.#.", "#..#"], "L": ["#...", "#...", "#...", "#...", "####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"], "N": ["#..#", "##.#", "#.##", "#..#", "#..#"],
    "O": [".##.", "#..#", "#..#", "#..#", ".##."], "P": ["###.", "#..#", "###.", "#...", "#..."],
    "Q": [".##.", "#..#", "#..#", "#.#.", ".#.#"], "R": ["###.", "#..#", "###.", "#.#.", "#..#"],
    "S": [".###", "#...", ".##.", "...#", "###."], "T": ["###", ".#.", ".#.", ".#.", ".#."],
    "U": ["#..#", "#..#", "#..#", "#..#", ".##."], "V": ["#..#", "#..#", "#..#", ".##.", ".##."],
    "W": ["#...#", "#...#", "#.#.#", "##.##", "#...#"], "X": ["#..#", "#..#", ".##.", "#..#", "#..#"],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."], "Z": ["####", "..#.", ".#..", "#...", "####"],
    "0": [".##.", "#.##", "##.#", "#..#", ".##."], "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["###.", "...#", ".##.", "#...", "####"], "3": ["###.", "...#", ".##.", "...#", "###."],
    "4": ["#..#", "#..#", "####", "...#", "...#"], "5": ["####", "#...", "###.", "...#", "###."],
    "6": [".##.", "#...", "###.", "#..#", ".##."], "7": ["####", "...#", "..#.", ".#..", ".#.."],
    "8": [".##.", "#..#", ".##.", "#..#", ".##."], "9": [".##.", "#..#", ".###", "...#", ".##."],
    "!": ["#", "#", "#", ".", "#"], "?": ["###", "..#", ".#.", "...", ".#."], ".": [".", ".", ".", ".", "#"],
    "-": ["...", "...", "###", "...", "..."], "+": ["...", ".#.", "###", ".#.", "..."], " ": ["..", "..", "..", "..", ".."],
    "<": ["..#", ".#.", "#..", ".#.", "..#"], ">": ["#..", ".#.", "..#", ".#.", "#.."], ":": [".", "#", ".", "#", "."],
    "/": ["...#", "..#.", ".#..", "#...", "...."], "♥": [".#.#.", "#####", "#####", ".###.", "..#.."],
}


def text_grid(text, gap=1):
    rows = [""] * 5
    for i, ch in enumerate(text.upper()):
        g = FONT.get(ch) or FONT["?"]
        for r in range(5):
            rows[r] += ("." * gap if i else "") + g[r]
    return rows


def scale(grid, f=2):
    return [("".join(c * f for c in row)) for row in grid for _ in range(f)]


def width(grid):
    return max((len(r) for r in grid), default=0)


def canvas(h=H, w=W):
    return [["."] * w for _ in range(h)]


def paste(cv, grid, x, y, transparent=True):
    for j, row in enumerate(grid):
        for i, c in enumerate(row):
            if 0 <= y + j < len(cv) and 0 <= x + i < len(cv[0]) and not (transparent and c == "."):
                cv[y + j][x + i] = c
    return cv


def rows(cv):
    return ["".join(r) for r in cv]


def centered(grid, h=H, w=W, dy=0):
    cv = canvas(h, w)
    return rows(paste(cv, grid, (w - width(grid)) // 2, (h - len(grid)) // 2 + dy))


def invert(grid):
    return ["".join("#" if c == "." else "." if c == "#" else c for c in r) for r in grid]


# ------------------------------------------------------------------ sprites (Whip)
HEART = ["..##...##..", ".####.####.", "###########", "###########", ".#########.",
         "..#######..", "...#####...", "....###....", ".....#....."]
HEART_S = [".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."]
SPIKE = ["....++....", "...++++...", "..+#--#+..", ".+#----#+.", "+#--##--#+", "+#--##--#+",
         ".+#----#+.", "..+#--#+..", "...++++...", "....++...."]
STAR = ["....#....", "....#....", "...###...", "#########", ".#######.", "..#####..", "..##.##..", ".##...##."]
CROWN = ["#...#...#", "##.###.##", "#########", "#+#+#+#+#", "#########"]
FLAME = [
    ["....-.....", "...-+-....", "...+#+-...", "..-+##+-..", "..+####+..", ".-+####+-.", ".+######+.", ".+######+.", "..+####+.."],
    [".....-....", "....-+-...", "...-+#+...", "..-+##+-..", "..+####+..", ".-+####+-.", ".+######+.", ".+######+.", "..+####+.."],
    ["..........", "....-.....", "...-+-....", "..-+#+-...", "..+###+-..", ".-+####+-.", ".+######+.", ".+######+.", "..+####+.."],
]
DIE = {1: ["...", ".#.", "..."], 2: ["#..", "...", "..#"], 3: ["#..", ".#.", "..#"],
       4: ["#.#", "...", "#.#"], 5: ["#.#", ".#.", "#.#"], 6: ["#.#", "#.#", "#.#"]}


def die_face(n):
    face = DIE[n]
    out = ["+++++++++++"]
    for r in face:
        line = "+"
        for c in r:
            line += "-##-" if c == "#" else "----"
        out.append(line[:10] + "+")
        out.append(line[:10] + "+")
    out.append("+++++++++++")
    return [r.ljust(11, "+")[:11] for r in out]


# ------------------------------------------------------------------ animations -> list of grids
def fx_big(word, caption=""):
    g = scale(text_grid(word[:2])) if width(text_grid(word[:2])) * 2 <= W else text_grid(word[:6])
    frames = []
    for dy in (-6, -3, -1, 0):                                   # drop in
        frames.append(centered(g, dy=dy if dy > -6 else -H))
    frames.append(centered(g))
    blink = [centered(g), rows(canvas()), centered(g)]
    return frames + blink


def fx_banner(text):
    g = text_grid(text[:30] or "GLHF")
    strip = ["." * W + r + "." * W for r in g]
    frames, step = [], max(3, (len(strip[0]) - W) // 28 + 1)
    for x in range(0, len(strip[0]) - W + 1, step):
        frames.append(centered([r[x:x + W] for r in strip], h=7))
    return frames


def fx_heart():
    out = []
    for big in (True, False, True, False, True):
        out.append(centered(HEART if big else HEART_S, h=10))
    return out


def fx_fire():
    return [centered(f, h=10) for f in FLAME * 3]


def fx_star():
    out = []
    for x in range(-9, W, 5):
        cv = canvas(10)
        paste(cv, STAR, x, 1)
        for t in range(1, 4):
            if 0 <= x - 2 * t < W:
                cv[4][x - 2 * t] = "-"
        out.append(rows(cv))
    out.append(centered(STAR, h=10))
    return out


def fx_spike(secs="5"):
    try:
        n = max(1, min(9, int(secs)))
    except ValueError:
        n = 5
    out = []
    for s in range(n, 0, -1):
        cv = canvas(H)
        paste(cv, SPIKE, 1, 1)
        paste(cv, scale(text_grid(str(s))), 14, 1)
        out.append(rows(cv))
    boom = ["..#...#...#..", "...#..#..#...", ".#..#####..#.", "..#########..", "#############",
            "..#########..", ".#..#####..#.", "...#..#..#...", "..#...#...#.."]
    out += [centered(boom), centered(invert(boom)), centered(text_grid("BOOM"))]
    return out


def fx_crown(text="MVP"):
    g = paste(canvas(12), CROWN, (W - 9) // 2, 1)
    t = text_grid(text[:5] or "MVP")
    paste(g, t, (W - width(t)) // 2, 7)
    base = rows(g)
    return [base]


def fx_clutch(n="3"):
    t = text_grid("1V" + (n if n.isdigit() else "3"))
    big = scale(t) if width(t) * 2 <= W else t
    return [centered(big), centered(invert(big)), centered(big), centered(invert(big)), centered(big)]


def fx_dice():
    seq = [random.randint(1, 6) for _ in range(5)]
    return [centered(die_face(n), h=9) for n in seq], seq[-1]


def fx_coin():
    side = random.choice("HT")
    thin = ["..###..", ".#####.", ".#####.", ".#####.", ".#####.", ".#####.", "..###.."]
    edge = ["..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."]
    face = text_grid(side)
    coin = ["..#######..", ".#########.", "###########", "###########", "###########", ".#########.", "..#######.."]
    final = paste([list(r) for r in coin], invert(face), 4, 1)
    final = ["".join(r) for r in final]
    frames = [centered(g, h=9) for g in (coin, thin, edge, thin, coin, thin, edge, thin)] + [centered(final, h=9)]
    return frames, "앞면" if side == "H" else "뒷면"


# ------------------------------------------------------------------ one-line text effects
def line_loading(text):
    label = text or "로딩"
    return ["[%s%s] %d%% %s" % ("█" * i, "░" * (10 - i), i * 10, label) for i in range(0, 11, 2)] + ["[██████████] 완료! %s" % label]


def line_type(text):
    t = text or "gg wp"
    step = max(1, len(t) // 10)
    out = [t[:i] + "▌" for i in range(step, len(t) + 1, step)]
    return out + [t]


def line_cheat(text):
    """A joke: looks like a cheat loader starting up."""
    steps = ["드라이버 연결", "안티치트 우회 시도", "aimbot.dll 로드", "wallhack.dll 로드", "트리거봇 켜는 중", "매크로 동기화", "최종 점검"]
    out = ["[░░░░░░░░░░] CHEAT 시작..."]
    for i, label in enumerate(steps, 1):
        n = round(i * 10 / len(steps))
        out.append("[%s%s] %d%% %s" % ("█" * n, "░" * (10 - n), round(100 * i / len(steps)), label))
    out.append("[██████████] 100%% 로딩 완료 %s" % (text or "").strip())
    return [o.strip() for o in out]


def line_sparkle(text):
    t = text or "nice"
    deco = ["✦ · ✧", "· ✧ ✦", "✧ ✦ ·"]
    return ["%s %s %s" % (d, t, d[::-1]) for d in deco * 2]


# ------------------------------------------------------------------ packing into one message
def pack(grid):
    out = []
    for r in grid:
        r = r[:W]
        left = (W - len(r)) // 2
        out.append("".join(CELL.get(c, "░") for c in "." * left + r + "." * (W - len(r) - left)))
    return " ".join(out)


def nudge(msg):
    """An open chat box only redraws an edit once another one follows: send a near-copy last."""
    return ("▒" + msg[1:]) if msg[:1] == "░" else ("░" + msg[1:]) if msg[:1] == "▒" else msg + " "


COMMANDS = {
    # name: (kind, builder, delay, help)
    "gg": ("grid", lambda a: fx_big("GG"), 0.45, "큰 GG"),
    "ez": ("grid", lambda a: fx_big("EZ"), 0.45, "큰 EZ"),
    "nt": ("grid", lambda a: fx_big("NT"), 0.45, "큰 NT"),
    "wp": ("grid", lambda a: fx_big("WP"), 0.45, "큰 WP"),
    "ty": ("grid", lambda a: fx_big("TY"), 0.45, "큰 TY"),
    "big": ("grid", lambda a: fx_big((a or "GG").upper()[:6]), 0.45, "큰 글자 (;big ACE)"),
    "banner": ("grid", lambda a: fx_banner((a or "GLHF").upper()), 0.4, "흐르는 전광판 (;banner GLHF)"),
    "heart": ("grid", lambda a: fx_heart(), 0.45, "두근거리는 하트"),
    "fire": ("grid", lambda a: fx_fire(), 0.4, "타오르는 불꽃"),
    "star": ("grid", lambda a: fx_star(), 0.4, "별똥별"),
    "spike": ("grid", lambda a: fx_spike(a or "5"), 0.8, "스파이크 카운트다운 (;spike 5)"),
    "mvp": ("grid", lambda a: fx_crown((a or "MVP").upper()), 0.6, "왕관 + MVP"),
    "clutch": ("grid", lambda a: fx_clutch(a or "3"), 0.45, "깜빡이는 1vN (;clutch 4)"),
    "dice": ("grid", lambda a: fx_dice()[0], 0.35, "주사위 굴리기"),
    "coin": ("grid", lambda a: fx_coin()[0], 0.3, "동전 던지기"),
    "load": ("line", line_loading, 0.45, "로딩 바 (;load 캐리 중)"),
    "cheat": ("line", line_cheat, 1.1, "핵 로딩 장난 (;cheat)"),
    "type": ("line", line_type, 0.35, "타자 치기 (;type 안녕)"),
    "sparkle": ("line", line_sparkle, 0.45, "반짝이는 글자"),
}


def parse(body):
    raw = (body or "").strip()
    if not raw.startswith(";") or len(raw) < 2 or raw[1].isspace():
        return None
    parts = raw[1:].split(None, 1)
    name = parts[0].lower()
    if name not in COMMANDS:
        return None
    return name, (parts[1].strip()[:40] if len(parts) > 1 else "")


def plan(body, speed="normal", loops=2):
    """[(text, pause_after)] to send, first replaces the typed command; None = not a command."""
    p = parse(body)
    if not p:
        return None
    name, arg = p
    kind, build, delay, _ = COMMANDS[name]
    d = delay * SPEED.get(speed, 1.0)
    frames = build(arg)
    if not frames:
        return None
    if name in ("gg", "ez", "nt", "wp", "ty", "big", "heart", "fire", "clutch", "sparkle") and loops > 1:
        frames = frames + frames[-3:] * (loops - 1)
    msgs = [pack(f) for f in frames] if kind == "grid" else [f[:480] for f in frames]
    msgs = msgs[:MAX_EDITS]
    steps = [(m, d) for m in msgs]
    if len(steps) > 1:
        steps.append((nudge(steps[-1][0]), 0.0))
    return steps


def catalog():
    return [{"name": n, "help": c[3]} for n, c in COMMANDS.items()]


def preview(name, arg=""):
    kind, build, delay, _ = COMMANDS[name]
    frames = build(arg)
    return {"kind": kind, "frames": frames if kind == "grid" else [[f] for f in frames], "delay": delay}


class Player:
    """Plays one animation at a time on a connection: same message id, new body each step."""
    GAP = 0.3

    def __init__(self):
        self.cur = None
        self.next_at = 0.0
        self.last = 0.0

    def start(self, room, mid, steps, kind="groupchat"):
        now = time.time()
        self.cur = {"room": room, "id": mid, "steps": steps[1:], "kind": kind}
        self.next_at = now + steps[0][1]
        self.last = now

    def due(self, now):
        if not self.cur or not self.cur["steps"]:
            return None
        return max(0.0, max(self.next_at, self.last + self.GAP) - now)

    def tick(self, now):
        d = self.due(now)
        if d is None or d > 0:
            return None
        text, delay = self.cur["steps"].pop(0)
        self.last = now
        self.next_at = now + delay
        out = (self.cur["room"], self.cur["id"], text, self.cur.get("kind", "groupchat"))
        if not self.cur["steps"]:
            self.cur = None
        return out
