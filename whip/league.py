"""League of Legends client (LCU) + Live Client Data API."""
import json
import os
import re
import urllib.request
import subprocess
import threading
import time

import encounters
from common import DATA_DIR, HttpError, TTLCache, basic_auth, http, log, pid_alive

DEFAULT_DIRS = [r"C:\Riot Games\League of Legends", r"D:\Riot Games\League of Legends"]
PRODUCT_SETTINGS = r"C:\ProgramData\Riot Games\Metadata\league_of_legends.live\league_of_legends.live.product_settings.yaml"


class NotRunning(Exception):
    pass


class League:
    def __init__(self):
        self.lock = threading.Lock()
        self.conn = None             # (port, password)
        self.install_dir = None
        self.last_probe = 0
        self.cache = TTLCache()
        self.played = []             # ids of the games seen in progress, newest last

    # ------------------------------------------------------------ connection
    def _find_dirs(self):
        dirs = list(DEFAULT_DIRS)
        try:
            with open(PRODUCT_SETTINGS, "r", encoding="utf-8", errors="ignore") as f:
                m = re.search(r'product_install_full_path:\s*"?([^"\r\n]+)"?', f.read())
            if m:
                dirs.insert(0, m.group(1).strip())
        except OSError:
            pass
        return dirs

    def _from_lockfile(self):
        for d in self._find_dirs():
            try:
                with open(os.path.join(d, "lockfile"), "r", encoding="utf-8") as f:
                    parts = f.read().strip().split(":")
                if len(parts) < 5 or not parts[2].isdigit():
                    continue
                if parts[1].isdigit() and not pid_alive(parts[1]):
                    continue                      # stale lockfile left by a closed client
                return parts[2], parts[3]
            except (OSError, IndexError):
                continue
        return None

    def _from_process(self):
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_Process -Filter \"name='LeagueClientUx.exe'\").CommandLine"],
                capture_output=True, text=True, timeout=8, creationflags=0x08000000)
            cmd = out.stdout
            port = re.search(r"--app-port=(\d+)", cmd)
            token = re.search(r"--remoting-auth-token=([\w-]+)", cmd)
            if port and token:
                return port.group(1), token.group(1)
        except Exception:
            pass
        return None

    def _connect(self):
        with self.lock:
            lf = self._from_lockfile()
            if lf:
                self.conn = lf
                return lf
            # process lookup is slow - at most every 15 s
            if time.time() - self.last_probe < 15:
                return self.conn
            self.last_probe = time.time()
            self.conn = self._from_process()
            return self.conn

    def req(self, method, path, body=None, retry=True):
        conn = self.conn or self._connect()
        if not conn:
            raise NotRunning("League client is not running")
        try:
            return http(method, "https://127.0.0.1:%s%s" % (conn[0], path), {"Authorization": basic_auth("riot", conn[1])},
                        body, local=True, timeout=4)
        except OSError:
            self.conn = None
            if retry and self._connect():
                return self.req(method, path, body, retry=False)
            raise NotRunning("League client is not running") from None

    def running(self):
        try:
            self.req("GET", "/lol-gameflow/v1/gameflow-phase")
            return True
        except (NotRunning, HttpError):
            return False

    # ------------------------------------------------------------ data
    def phase(self):
        return self.req("GET", "/lol-gameflow/v1/gameflow-phase")

    def me(self):
        return self.req("GET", "/lol-summoner/v1/current-summoner")

    def rank(self, puuid):
        if not puuid:
            return {}
        hit = self.cache.get(("rank", puuid), 60)     # short: a placement or promotion must show by the next pick
        if hit is not None:
            return hit
        res = {}
        try:
            stats = self.req("GET", "/lol-ranked/v1/ranked-stats/%s" % puuid) or {}
            for q in stats.get("queues") or []:
                if q.get("queueType") in ("RANKED_SOLO_5x5", "RANKED_FLEX_SR"):
                    res[q["queueType"]] = {"tier": q.get("tier"), "div": q.get("division"), "lp": q.get("leaguePoints"),
                                           "wins": q.get("wins"), "losses": q.get("losses"),
                                           "peak": q.get("highestTier"), "prev": q.get("previousSeasonEndTier"),
                                           "placing": bool(q.get("isProvisional"))}
        except (HttpError, NotRunning):
            pass
        return self.cache.put(("rank", puuid), res)

    def summoner(self, puuid):
        hit = self.cache.get(("sum", puuid), 3600)
        if hit is not None:
            return hit
        try:
            s = self.req("GET", "/lol-summoner/v2/summoners/puuid/%s" % puuid) or {}
            name = "%s#%s" % (s.get("gameName"), s.get("tagLine")) if s.get("gameName") else s.get("displayName", "")
            return self.cache.put(("sum", puuid), {"name": name, "level": s.get("summonerLevel")})
        except (HttpError, NotRunning):
            return {"name": "", "level": None}

    def champ_select(self):
        try:
            return self.req("GET", "/lol-champ-select/v1/session")
        except HttpError:
            return None

    def pickable(self):
        try:
            return set(self.req("GET", "/lol-champ-select/v1/pickable-champion-ids") or [])
        except HttpError:
            return set()

    def bannable(self):
        try:
            return set(self.req("GET", "/lol-champ-select/v1/bannable-champion-ids") or [])
        except HttpError:
            return set()

    def act(self, action_id, champ_id, complete=True):
        return self.req("PATCH", "/lol-champ-select/v1/session/actions/%d" % action_id,
                        {"championId": champ_id, "completed": complete})

    def accept(self):
        return self.req("POST", "/lol-matchmaking/v1/ready-check/accept")

    def live_game(self):
        try:
            return http("GET", "https://127.0.0.1:2999/liveclientdata/allgamedata", local=True, timeout=2)
        except Exception:
            return None

    def game_session(self):
        try:
            return self.req("GET", "/lol-gameflow/v1/session")
        except HttpError:
            return None

    POSITIONS = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY", "FILL", "UNSELECTED")
    COMMON_QUEUES = [(420, "솔로 랭크"), (440, "자유 랭크"), (490, "빠른 대전"), (400, "일반 (교차 선택)"), (450, "칼바람 나락")]

    def queues(self):
        """Queues that can be opened right now, as the client itself names them."""
        hit = self.cache.get("queues", 300)
        if hit:
            return hit
        out = []
        try:
            for q in self.req("GET", "/lol-game-queues/v1/queues") or []:
                if q.get("queueAvailability") != "Available" or q.get("isCustom") or q.get("category") != "PvP":
                    continue
                if q.get("isVisible") is False or "TUTORIAL" in str(q.get("gameMode")):
                    continue
                out.append({"id": q["id"], "name": q.get("name") or q.get("shortName") or str(q["id"]),
                            "positions": bool(q.get("showPositionSelector"))})
        except (HttpError, KeyError):
            pass
        order = [i for i, _ in self.COMMON_QUEUES]
        out.sort(key=lambda q: (order.index(q["id"]) if q["id"] in order else 99, q["id"]))
        if not out:
            out = [{"id": i, "name": n, "positions": i in (420, 440, 490, 400)} for i, n in self.COMMON_QUEUES]
        return self.cache.put("queues", out)

    LANE_DATA = "https://cdn.merakianalytics.com/riot/lol/resources/latest/en-US/champions.json"

    def lanes(self):
        """{championId: [lanes]} from the public Meraki data; the big file is boiled down and kept a week."""
        hit = self.cache.get("lanes", 3600)
        if hit:
            return hit
        path = os.path.join(DATA_DIR, "lanes.json")
        try:
            if time.time() - os.path.getmtime(path) < 7 * 86400:
                with open(path, encoding="utf-8") as f:
                    return self.cache.put("lanes", json.load(f))
        except (OSError, ValueError):
            pass
        try:
            with urllib.request.urlopen(urllib.request.Request(self.LANE_DATA, headers={"User-Agent": "Whip"}), timeout=60) as r:
                data = json.loads(r.read())
            out = {str(v["id"]): v.get("positions") or [] for v in data.values()}
            with open(path, "w", encoding="utf-8") as f:
                json.dump(out, f)
            return self.cache.put("lanes", out)
        except Exception as e:
            log("lane data unavailable", repr(e)[:120])
            try:                                                  # an old copy is better than nothing
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                return {}

    def most_played(self, puuid):
        """The champion a player used most in their last 10 games (newest wins a tie)."""
        if not puuid:
            return None
        hit = self.cache.get(("most", puuid), 300)
        if hit is not None:
            return hit or None
        counts = {}
        try:
            data = self.req("GET", "/lol-match-history/v1/products/lol/%s/matches?begIndex=0&endIndex=19" % puuid) or {}
            games = sorted((data.get("games") or {}).get("games") or [], key=lambda g: g.get("gameCreation") or 0, reverse=True)
            for g in games[:10]:
                champ = ((g.get("participants") or [{}])[0]).get("championId")
                if champ:
                    counts[champ] = counts.get(champ, 0) + 1
        except HttpError:
            pass
        best = max(counts, key=counts.get) if counts else 0
        self.cache.put(("most", puuid), best)
        return best or None

    def set_queue(self, queue_id):
        return self.req("POST", "/lol-lobby/v2/lobby", {"queueId": int(queue_id)})

    def set_positions(self, first, second):
        if first not in self.POSITIONS or second not in self.POSITIONS:
            raise ValueError("unknown position")
        return self.req("PUT", "/lol-lobby/v2/lobby/members/localMember/position-preferences",
                        {"firstPreference": first, "secondPreference": second})

    def note_game(self):
        """Remember the game being played, so the profile can show it as soon as it ends."""
        gid = (((self.game_session() or {}).get("gameData")) or {}).get("gameId")
        if gid and gid not in self.played:
            self.played = (self.played + [gid])[-5:]

    @staticmethod
    def _game_row(g, p):
        st = p.get("stats") or {}
        return {"id": g.get("gameId"), "queue": g.get("queueId"), "time": g.get("gameCreation"),
                "length": g.get("gameDuration"), "champ": p.get("championId"), "win": bool(st.get("win")),
                "remake": (g.get("gameDuration") or 0) < 300, "k": st.get("kills", 0), "d": st.get("deaths", 0),
                "a": st.get("assists", 0), "cs": st.get("totalMinionsKilled", 0) + st.get("neutralMinionsKilled", 0),
                "gold": st.get("goldEarned", 0), "vision": st.get("visionScore", 0), "level": st.get("champLevel")}

    def _unlisted_games(self, puuid, listed):
        """Just-ended games. The history list gets them late (minutes, sometimes); asked for by id they are there at once."""
        rows = []
        for gid in self.played:
            if gid in listed:
                continue
            try:
                g = self.req("GET", "/lol-match-history/v1/games/%s" % gid) or {}
            except HttpError:
                continue                 # still being played
            mine = {i.get("participantId") for i in g.get("participantIdentities") or []
                    if (i.get("player") or {}).get("puuid") == puuid}
            p = next((p for p in g.get("participants") or [] if p.get("participantId") in mine), None)
            if p and g.get("gameDuration"):
                rows.append(self._game_row(g, p))
        return rows

    def profile(self, count=20):
        me = self.me() or {}
        puuid = me.get("puuid")
        games = []
        try:
            data = self.req("GET", "/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=%d" % (count - 1)) or {}
            for g in ((data.get("games") or {}).get("games") or []):
                games.append(self._game_row(g, (g.get("participants") or [{}])[0]))
        except HttpError as e:
            log("lol history failed", e.status)
        games += self._unlisted_games(puuid, {g["id"] for g in games})
        games.sort(key=lambda g: g.get("time") or 0, reverse=True)
        games = games[:count]
        return {"name": me.get("gameName") or me.get("displayName") or "", "tag": me.get("tagLine") or "",
                "level": me.get("summonerLevel"), "icon": me.get("profileIconId"), "rank": self.rank(puuid), "games": games}

    def lobby_action(self, action):
        if action == "search":
            return self.req("POST", "/lol-lobby/v2/lobby/matchmaking/search")
        if action == "cancel":
            return self.req("DELETE", "/lol-lobby/v2/lobby/matchmaking/search")
        raise ValueError("unknown lobby action")

    # ------------------------------------------------------------ views
    def view(self):
        phase = self.phase()
        out = {"phase": phase}
        if phase == "ChampSelect":
            s = self.champ_select()
            if s:
                out["champSelect"] = self._cs_view(s)
        elif phase in ("EndOfGame", "PreEndOfGame", "WaitingForStats"):
            try:
                import league_match
                league_match.capture_grade(self)
            except Exception as e:
                log("lol grade", repr(e))
        elif phase in ("InProgress", "GameStart", "Reconnect"):
            out["game"] = self._game_view()
            sess = self.game_session() or {}
            out["gameId"] = (sess.get("gameData") or {}).get("gameId")
        elif phase in ("Lobby", "Matchmaking", "ReadyCheck"):
            try:
                lobby = self.req("GET", "/lol-lobby/v2/lobby")
                mine = lobby.get("localMember") or {}
                out["lobby"] = {"queue": (lobby.get("gameConfig") or {}).get("queueId"),
                                "positions": bool((lobby.get("gameConfig") or {}).get("showPositionSelector")),
                                "leader": bool(mine.get("isLeader")), "max": (lobby.get("gameConfig") or {}).get("maxLobbySize") or 5,
                                "mine": [mine.get("firstPositionPreference"), mine.get("secondPositionPreference")],
                                "members": [{"champ": self.most_played(m.get("puuid")), "leader": bool(m.get("isLeader")),
                                             "me": bool(m.get("puuid")) and m.get("puuid") == mine.get("puuid"),
                                             "name": self.summoner(m.get("puuid")).get("name"),
                                             "rank": self.rank(m.get("puuid")),
                                             "pos": [m.get("firstPositionPreference"), m.get("secondPositionPreference")]}
                                            for m in lobby.get("members") or []]}
            except HttpError:
                pass
            if phase == "Matchmaking":
                try:
                    q = self.req("GET", "/lol-matchmaking/v1/search")
                    out["search"] = {"time": q.get("timeInQueue"), "estimate": q.get("estimatedQueueTime")}
                except HttpError:
                    pass
        return out

    def _cs_view(self, s):
        me_cell = s.get("localPlayerCellId")
        team = []
        for m in s.get("myTeam") or []:
            info = self.summoner(m.get("puuid")) if m.get("puuid") else {"name": ""}
            team.append({"cell": m["cellId"], "me": m["cellId"] == me_cell, "pos": m.get("assignedPosition"),
                         "champ": m.get("championId") or m.get("championPickIntent"), "locked": bool(m.get("championId")),
                         "name": info.get("name"), "rank": self.rank(m.get("puuid")),
                         "hidden": m.get("nameVisibilityType") == "HIDDEN"})
        enemies = [{"cell": m["cellId"], "champ": m.get("championId"), "pos": m.get("assignedPosition")}
                   for m in s.get("theirTeam") or []]
        bans = s.get("bans") or {}
        my_cells = {m["cellId"] for m in s.get("myTeam") or []}
        my_bans, their_bans = list(bans.get("myTeamBans") or []), list(bans.get("theirTeamBans") or [])
        current = None
        anyone = False
        for group in s.get("actions") or []:
            for a in group:
                if a.get("isInProgress") and not a.get("completed"):
                    anyone = True
                    if a.get("actorCellId") == me_cell:
                        current = {"id": a["id"], "type": a["type"], "champ": a.get("championId")}
                # newer clients keep bans only in the actions list
                if a.get("type") == "ban" and a.get("completed") and a.get("championId") and not bans.get("myTeamBans"):
                    (my_bans if a.get("actorCellId") in my_cells else their_bans).append(a["championId"])
        t = s.get("timer") or {}
        mine = next((m for m in team if m["me"]), {})
        opp, _ = self.guess_opponent(s)
        return {"team": team, "enemies": enemies, "myBans": my_bans, "theirBans": their_bans, "current": current,
                "opponentGuess": opp, "gameId": s.get("gameId"),
                "othersTurn": anyone and not current, "me": mine,
                "timer": {"phase": t.get("phase"), "left": (t.get("adjustedTimeLeftInPhase") or 0) / 1000}}

    def scan_encounters(self):
        """Remember everyone in my recent games (background, only games not seen yet)."""
        if self.cache.get("enc-scan", 120):
            return
        self.cache.put("enc-scan", True)
        me = (self.me() or {}).get("puuid")
        j = self.req("GET", "/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=19") or {}
        for gm in ((j.get("games") or {}).get("games")) or []:
            gid = gm.get("gameId")
            if not gid or encounters.known("lol", gid):
                continue
            try:
                g = self.req("GET", "/lol-match-history/v1/games/%s" % gid) or {}
            except HttpError:
                continue
            idents = {i["participantId"]: (i.get("player") or {}).get("puuid") for i in g.get("participantIdentities") or []}
            pl = {idents.get(p["participantId"]): p.get("teamId") for p in g.get("participants") or [] if idents.get(p["participantId"])}
            if me not in pl or len(pl) < 4:
                continue
            encounters.add("lol", gid, g.get("gameCreation"), pl[me], pl)

    def _safe_scan(self):
        try:
            self.scan_encounters()
        except Exception as e:
            log("lol encounters", repr(e))

    def _game_view(self):
        live = self.live_game() or {}
        sess = self.game_session() or {}
        gd = sess.get("gameData") or {}
        puuid_of = {}
        for p in (gd.get("teamOne") or []) + (gd.get("teamTwo") or []):
            if p.get("puuid") and p.get("championId"):
                puuid_of[p["championId"]] = p["puuid"]
        players = []
        for p in live.get("allPlayers") or []:
            sc = p.get("scores") or {}
            raw = (p.get("rawChampionName") or "").replace("game_character_displayname_", "")
            players.append({"name": p.get("riotId") or p.get("summonerName"), "champ": p.get("championName"), "alias": raw,
                            "team": p.get("team"), "pos": p.get("position"), "level": p.get("level"),
                            "k": sc.get("kills"), "d": sc.get("deaths"), "a": sc.get("assists"), "cs": sc.get("creepScore")})
        # ranks by puuid from the LCU session (champion ids there, names in live data)
        me_pu = self.cache.get("mepu", 3600) or self.cache.put("mepu", (self.me() or {}).get("puuid"))
        met = encounters.stats("lol", list(puuid_of.values()), me_pu, sess.get("gameData", {}).get("gameId"))
        ranks = [{"champId": cid, "rank": self.rank(pu), "name": self.summoner(pu).get("name"), "met": met.get(pu)}
                 for cid, pu in puuid_of.items()]
        threading.Thread(target=self._safe_scan, daemon=True).start()
        gdata = live.get("gameData") or {}
        return {"time": gdata.get("gameTime"), "mode": gdata.get("gameMode"), "players": players, "ranks": ranks,
                "active": (live.get("activePlayer") or {}).get("riotId") or (live.get("activePlayer") or {}).get("summonerName")}

    # ------------------------------------------------------------ build apply
    def apply_build(self, champ_id, b, title):
        """Runes + summoner spells + an item set for this champion. Only touches pages/sets Whip made itself."""
        done = []
        r = b.get("rune") or {}
        perks = list(r.get("primaryIds") or []) + list(r.get("secondaryIds") or []) + list(r.get("shards") or [])
        if r.get("primary") and len(perks) >= 9:
            pages = self.req("GET", "/lol-perks/v1/pages") or []
            for p in pages:                               # replace our previous page
                if str(p.get("name", "")).startswith("Whip") and p.get("isDeletable", True):
                    try:
                        self.req("DELETE", "/lol-perks/v1/pages/%s" % p["id"])
                    except HttpError:
                        pass
            page = {"name": ("Whip " + title)[:25], "primaryStyleId": r["primary"], "subStyleId": r["secondary"],
                    "selectedPerkIds": perks[:9], "current": True}
            try:
                self.req("POST", "/lol-perks/v1/pages", page)
                done.append("룬")
            except HttpError as e:
                if e.status in (400, 500):                # page limit: replace the current editable page
                    cur = self.req("GET", "/lol-perks/v1/currentpage") or {}
                    if cur.get("isEditable") and cur.get("isDeletable", True):
                        self.req("DELETE", "/lol-perks/v1/pages/%s" % cur["id"])
                        self.req("POST", "/lol-perks/v1/pages", page)
                        done.append("룬")
                else:
                    raise
        sp = b.get("spells") or []
        if len(sp) == 2:
            try:
                self.req("PATCH", "/lol-champ-select/v1/session/my-selection", {"spell1Id": sp[0], "spell2Id": sp[1]})
                done.append("주문")
            except HttpError:
                pass
        me = self.me() or {}
        sid = me.get("summonerId")
        if sid:
            try:
                sets = self.req("GET", "/lol-item-sets/v1/item-sets/%s/sets" % sid) or {}
                blocks = []
                for label, ids in (("시작", b.get("start")), ("신발", b.get("boots")), ("핵심", b.get("core")),
                                   ("상황별", b.get("situational"))):
                    if ids:
                        blocks.append({"type": label, "items": [{"id": str(i), "count": 1} for i in ids]})
                keep = [s for s in sets.get("itemSets") or [] if not str(s.get("title", "")).startswith("Whip")]
                keep.append({"title": ("Whip " + title)[:40], "type": "custom", "map": "any", "mode": "any",
                             "associatedChampions": [int(champ_id)], "associatedMaps": [11], "blocks": blocks,
                             "sortrank": 0, "startedFrom": "blank", "uid": "whip-%s" % champ_id})
                sets["itemSets"] = keep
                sets.setdefault("accountId", me.get("accountId"))
                self.req("PUT", "/lol-item-sets/v1/item-sets/%s/sets" % sid, sets)
                done.append("아이템")
            except HttpError as e:
                log("item set failed", e.status)
        return done

    def guess_opponent(self, s):
        """Lane opponent: the enemy with my assigned position, else the first enemy who has picked."""
        me = next((m for m in s.get("myTeam") or [] if m["cellId"] == s.get("localPlayerCellId")), {})
        pos = me.get("assignedPosition")
        enemies = [m for m in s.get("theirTeam") or [] if m.get("championId")]
        same = [m for m in enemies if pos and m.get("assignedPosition") == pos]
        pick = (same or enemies or [None])[0]
        return (pick or {}).get("championId"), pos
