"""Background automation: VALORANT instalock, League auto accept / ban / pick."""
import collections
import random
import threading
import time

from common import HttpError, Store, log
import league as lol_mod
import valorant as val_mod

config = Store("config.json", {
    "instalock": {"enabled": False, "agents": [], "delay": 0.0, "lock": True, "random": False,
                  "favorites": [], "acknowledged": False},
    "overlay": {"enabled": True, "pregame": True, "table": True, "postmatch": True,
                "key": "TAB", "side": "right", "scale": 1.0, "admin": False,
                # place names on the minimap / the big map (M). Positions are fractions of the game window.
                "callouts": {"minimap": True, "bigmap": True, "mapKey": "M", "font": 1.0,
                             "minimapRect": None, "bigmapRect": None}},
    "ui": {"accent": "#ff4655", "perf": False, "sound": True, "volume": 60,
           "weapon": "9c82e19d-4575-0200-1a81-3eacf00cf872"},          # Vandal
    "translator": {"enabled": False, "target": "ko", "overlay": True, "dm": False},
    "chatfx": {"enabled": False, "speed": "normal", "loops": 2},
    "phone": {"enabled": False},
    "lol": {
        "autoAccept": False, "autoBan": False, "autoPick": False, "autoBuild": False, "delay": 0.0,
        "roles": {r: {"ban": [], "pick": []} for r in ("top", "jungle", "middle", "bottom", "utility", "default")},
    },
})
presets = Store("presets.json", {})

events = collections.deque(maxlen=50)


def event(kind, msg):
    events.appendleft({"t": time.time(), "kind": kind, "msg": msg})
    log("[%s] %s" % (kind, msg))


# ------------------------------------------------------------------ VALORANT
class Instalock(threading.Thread):
    daemon = True

    def __init__(self, val):
        super().__init__(name="instalock")
        self.val = val
        self.done = set()     # match ids already handled

    def run(self):
        while True:
            try:
                self.tick()
            except (val_mod.NotRunning, HttpError):
                time.sleep(3)
            except Exception as e:
                log("instalock error", repr(e))
                time.sleep(3)
            time.sleep(0.5)

    def tick(self):
        cfg = config.data["instalock"]
        if not cfg.get("enabled") or not (cfg.get("agents") or cfg.get("random")):
            time.sleep(1)
            return
        if self.val.game_state() != "PREGAME":
            return
        m = self.val.pregame_match()
        if not m or m["ID"] in self.done:
            return
        self.done.add(m["ID"])
        delay = max(0.0, float(cfg.get("delay") or 0))
        if delay:
            time.sleep(delay)
            m = self.val.pregame_match() or m
        me = self.val.puuid
        players = (m.get("AllyTeam") or {}).get("Players", [])
        mine = next((p for p in players if p["Subject"] == me), {})
        if mine.get("CharacterSelectionState") == "locked":
            return
        taken = {p.get("CharacterID") for p in players if p["Subject"] != me and p.get("CharacterSelectionState") == "locked"}
        order = list(cfg.get("agents") or [])
        if cfg.get("random"):
            try:
                pool = [a for a in self.val.owned_agents() if a not in taken]
                random.shuffle(pool)
                order = pool
            except HttpError:
                pass
        for agent in order:
            if agent in taken:
                continue
            try:
                self.val.select_agent(m["ID"], agent)
                if cfg.get("lock", True):
                    self.val.lock_agent(m["ID"], agent)
                event("instalock", "%s %s" % ("locked" if cfg.get("lock", True) else "hovered", agent))
                return
            except HttpError as e:
                event("instalock", "agent %s refused (%s), trying next" % (agent[:8], e.status))
        event("instalock", "no agent from the list was available")


# ------------------------------------------------------------------ League
class LeagueAuto(threading.Thread):
    daemon = True

    def __init__(self, lol):
        super().__init__(name="league-auto")
        self.lol = lol
        self.handled = set()     # (gameId-ish, actionId)
        self.acts_sent = {}      # (gameId, actionId) -> what was sent, checked a moment later
        self.accepted_at = 0

    def run(self):
        while True:
            try:
                self.tick()
            except (lol_mod.NotRunning, HttpError):
                time.sleep(3)
            except Exception as e:
                log("league auto error", repr(e))
                time.sleep(3)
            time.sleep(0.7)

    def tick(self):
        cfg = config.data["lol"]
        phase = self.lol.phase()
        if phase == "InProgress":
            self.lol.note_game()
        if not (cfg.get("autoAccept") or cfg.get("autoBan") or cfg.get("autoPick") or cfg.get("autoBuild")):
            time.sleep(1.5)
            return
        if phase == "ReadyCheck" and cfg.get("autoAccept") and time.time() - self.accepted_at > 5:
            rc = self.lol.req("GET", "/lol-matchmaking/v1/ready-check") or {}
            if rc.get("playerResponse") == "None":
                self.lol.accept()
                self.accepted_at = time.time()
                event("league", "ready check accepted")
        elif phase == "ChampSelect" and (cfg.get("autoBan") or cfg.get("autoPick") or cfg.get("autoBuild")):
            if cfg.get("autoBan") or cfg.get("autoPick"):
                self.champ_select(cfg)
            if cfg.get("autoBuild"):
                self.auto_build()
        elif phase not in ("ChampSelect",):
            self.handled.clear()

    def auto_build(self):
        """Once my champion is locked: fetch the OP.GG build against everyone ("vs 전체") and apply runes,
        spells and item set. No need to wait for the enemy picks; falls back to the matchup build if the
        general build is unavailable."""
        s = self.lol.champ_select()
        if not s:
            return
        me = next((m for m in s.get("myTeam") or [] if m["cellId"] == s.get("localPlayerCellId")), {})
        champ = me.get("championId")
        if not champ:
            return
        pos = (me.get("assignedPosition") or "").lower() or None
        opp = None
        if not pos:
            opp, pos = self.lol.guess_opponent(s)
        if not pos:
            return
        key = ("build", s.get("gameId"), champ)
        if key in self.handled:
            return
        self.handled.add(key)
        try:
            import opgg
            try:
                b = opgg.overall(champ, pos)
            except Exception:                       # no general data: head-to-head if an opponent is known
                opp = opp or self.lol.guess_opponent(s)[0]
                if not opp:
                    raise
                b = opgg.matchup(champ, opp, pos)
            done = self.lol.apply_build(champ, b["popular"], "%s vs %s" % (b.get("me") or "", b.get("opponent") or ""))
            event("league", "빌드 자동 적용: %s vs %s (%s)" % (b.get("me"), b.get("opponent"), ", ".join(done) or "변경 없음"))
        except Exception as e:
            event("league", "빌드 자동 적용 실패: %s" % e)

    def _verify_acts(self, s):
        """A ban/pick the client accepted (HTTP 2xx) can still not stick. Check a moment later and, if it did not,
        try again the other way (hover, then the separate 'complete' call) and log what the action looked like."""
        for key, p in list(self.acts_sent.items()):
            if key[0] != s.get("gameId"):
                self.acts_sent.pop(key, None)
                continue
            act = next((a for g in s.get("actions") or [] for a in g if a.get("id") == key[1]), None)
            if act is None or (act.get("completed") and act.get("championId") == p["champ"]):
                self.acts_sent.pop(key, None)
                continue
            if time.time() - p["t"] < 1.5 or not act.get("isInProgress"):
                continue
            label = "밴" if p["type"] == "ban" else "픽"
            event("league", "%s %d 반영 안 됨 (시도 %d) 상태: completed=%s champ=%s" % (label, p["champ"], p["tries"], act.get("completed"), act.get("championId")))
            if p["tries"] >= 8:
                log("act gave up: timer=%s actions=%s" % (s.get("timer"), s.get("actions")))
                self.acts_sent.pop(key, None)
                continue
            p["tries"] += 1
            p["t"] = time.time()
            try:
                self._lock_in(key[1], p["champ"])
                event("league", "%s %d 다시 확정 요청" % (label, p["champ"]))
            except HttpError as e:
                event("league", "%s %d 다시 확정 실패: %s %s" % (label, p["champ"], e.status, str(e.body)[:120]))

    def _lock_in(self, action_id, champ):
        """Show the champion on the slot first, then confirm it: the client can ignore both in one request."""
        self.lol.act(action_id, champ, False)
        time.sleep(0.8)
        self.lol.act(action_id, champ, True)

    def champ_select(self, cfg):
        s = self.lol.champ_select()
        if not s:
            return
        me_cell = s.get("localPlayerCellId")
        me = next((m for m in s.get("myTeam") or [] if m["cellId"] == me_cell), {})
        self._verify_acts(s)
        role = me.get("assignedPosition") or "default"
        roles = cfg.get("roles") or {}
        mine = roles.get(role) or {}
        fallback = roles.get("default") or {}

        unavailable = set()
        intents = set()
        for group in s.get("actions") or []:
            for a in group:
                if a.get("completed") and a.get("championId"):
                    unavailable.add(a["championId"])
        for m in (s.get("myTeam") or []) + (s.get("theirTeam") or []):
            if m.get("championId"):
                unavailable.add(m["championId"])
            if m.get("championPickIntent") and m["cellId"] != me_cell:
                intents.add(m["championPickIntent"])
        bans = s.get("bans") or {}
        unavailable.update(bans.get("myTeamBans") or [])
        unavailable.update(bans.get("theirTeamBans") or [])

        # pre-pick: hover my preferred champion on my own pick slot while the bans / other picks are still going
        my_ban_pending = any(a.get("actorCellId") == me_cell and a.get("type") == "ban" and not a.get("completed")
                             for g in s.get("actions") or [] for a in g)
        planning = (s.get("timer") or {}).get("phase") == "PLANNING"   # "declare your champion", before the bans
        # later, hovering a pick while my own ban is still open can swallow the ban
        if cfg.get("autoPick") and (planning or not my_ban_pending):
            wanted_pick = list(mine.get("pick") or []) + list(fallback.get("pick") or [])
            for group in s.get("actions") or []:
                for a in group:
                    if (a.get("actorCellId") != me_cell or a.get("type") != "pick" or a.get("completed")
                            or a.get("isInProgress")):
                        continue
                    cur = a.get("championId") or 0
                    allowed = self.lol.pickable()
                    pre = next((c for c in wanted_pick if c not in unavailable and (not allowed or c in allowed)), None)
                    seen = ("hover", s.get("gameId"), a["id"], pre, planning)   # hover again after the bans if it did not stay
                    if not pre or cur == pre or seen in self.handled:
                        continue
                    self.handled.add(seen)
                    try:
                        self.lol.act(a["id"], pre, False)
                        event("league", "미리 픽(호버) %d (%s)" % (pre, role))
                    except HttpError as e:
                        event("league", "미리 픽 %d 실패: %s" % (pre, e.status))

        if planning:
            return
        for group in s.get("actions") or []:
            for a in group:
                if a.get("actorCellId") != me_cell or not a.get("isInProgress") or a.get("completed"):
                    continue
                key = (s.get("gameId"), a["id"])
                if key in self.handled:
                    continue
                if a["type"] == "ban" and cfg.get("autoBan"):
                    allowed = self.lol.bannable()
                    wanted = list(mine.get("ban") or []) + list(fallback.get("ban") or [])
                    free = [c for c in wanted if c not in unavailable and c not in intents]
                    pick = next((c for c in free if not allowed or c in allowed), None)
                    if not pick and free:
                        # the client's "bannable" list can miss a champion that can be banned: try it and let the client decide
                        pick = free[0]
                        log("ban: %d is not in the bannable list (%d entries), trying anyway" % (pick, len(allowed)))
                elif a["type"] == "pick" and cfg.get("autoPick"):
                    allowed = self.lol.pickable()
                    wanted = list(mine.get("pick") or []) + list(fallback.get("pick") or [])
                    pick = next((c for c in wanted if c not in unavailable and (not allowed or c in allowed)), None)
                else:
                    continue
                if not pick:
                    # not final: a teammate's hover can change or the list can load late, so look again next tick
                    if ("warn", key) not in self.handled:
                        self.handled.add(("warn", key))
                        why = []
                        for c in wanted:
                            r = ("이미 밴/선택됨" if c in unavailable else "아군이 선택 예정" if c in intents and a["type"] == "ban"
                                 else "고를 수 없음" if allowed and c not in allowed else "?")
                            why.append("%d: %s" % (c, r))
                        event("league", "%s 대상 없음 (%s) %s" % ("밴" if a["type"] == "ban" else "픽", role,
                                                              ", ".join(why) if why else "- 이 라인에 지정한 챔피언이 없어요"))
                    continue
                self.handled.add(key)
                delay = max(0.0, float(cfg.get("delay") or 0))
                if delay:
                    time.sleep(delay)
                try:
                    self._lock_in(a["id"], pick)
                    event("league", "%s champion %d (%s)" % (a["type"], pick, role))
                    self.acts_sent[(s.get("gameId"), a["id"])] = {"t": time.time(), "champ": pick, "type": a["type"], "tries": 1}
                except HttpError as e:
                    event("league", "%s %d failed: %s" % (a["type"], pick, e.status))
                    self.handled.discard(key)
