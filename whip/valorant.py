"""VALORANT client: local Riot Client auth + remote PVP endpoints."""
import base64
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import urllib.parse

import encounters
import playstyle

from common import HttpError, TTLCache, b64json, basic_auth, http, log, pid_alive

LOCKFILE = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Riot Games\Riot Client\Config\lockfile")
SHOOTER_LOG = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"VALORANT\Saved\Logs\ShooterGame.log")

CLIENT_PLATFORM = base64.b64encode(json.dumps({
    "platformType": "PC", "platformOS": "Windows",
    "platformOSVersion": "10.0.19042.1.256.64bit", "platformChipset": "Unknown",
}).encode()).decode()

SHARD_OF_REGION = {"na": "na", "latam": "na", "br": "na", "eu": "eu", "ap": "ap", "kr": "kr", "pbe": "pbe"}

VP = "85ad13f7-3d1b-5128-9eb2-7cd8ee0b5741"
RAD = "e59aa87c-4cbf-517a-5983-6e81511be9b7"
KC = "85ca954a-41f2-ce94-9b45-8ca3dd39a00d"


class NotRunning(Exception):
    pass


class Valorant:
    def __init__(self):
        self.lock = threading.RLock()
        self.local = None          # (port, password)
        self.auth = None           # dict(access, ent, puuid, at)
        self.region = None
        self.shard = None
        self.version = None
        self.cache = TTLCache()

    # ------------------------------------------------------------ local client
    def _read_lockfile(self):
        try:
            with open(LOCKFILE, "r", encoding="utf-8") as f:
                parts = f.read().strip().split(":")
            if len(parts) < 5 or not parts[2].isdigit():
                return None                       # being written / unexpected format
            if parts[1].isdigit() and not pid_alive(parts[1]):
                return None                       # stale lockfile: the client isn't running
            return parts[2], parts[3]
        except (OSError, IndexError):
            return None

    def local_req(self, method, path, body=None):
        lf = self._read_lockfile()
        if not lf:
            raise NotRunning("Riot Client is not running")
        port, pw = lf
        try:
            return http(method, "https://127.0.0.1:%s%s" % (port, path),
                        {"Authorization": basic_auth("riot", pw)}, body, local=True, timeout=4)
        except OSError as e:
            raise NotRunning("Riot Client not reachable: %s" % e) from None

    def ensure_auth(self, force=False):
        with self.lock:
            if not force and self.auth and time.time() - self.auth["at"] < 240:
                return self.auth
            try:
                tok = self.local_req("GET", "/entitlements/v1/token")
            except HttpError:
                # Riot Client idling in the background without a logged-in session serves almost nothing
                raise NotRunning("Riot Client is idle - open it and log in") from None
            if not isinstance(tok, dict) or not tok.get("accessToken"):
                raise NotRunning("Not logged in to Riot Client")
            puuid = tok.get("subject")
            if self.auth and self.auth.get("puuid") != puuid:
                self.cache.clear()     # account switched
            self.auth = {"access": tok["accessToken"], "ent": tok["token"], "puuid": puuid, "at": time.time()}
            if not self.region:
                self._detect_region()
            if not self.version:
                self._detect_version()
            return self.auth

    def _detect_region(self):
        # 1) VALORANT log, 2) launch args of the running product session
        try:
            with open(SHOOTER_LOG, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
            m = re.search(r"https://glz-([a-z]+)-1\.([a-z]+)\.a\.pvp\.net", text)
            if m:
                self.region, self.shard = m.group(1), m.group(2)
                return
        except OSError:
            pass
        try:
            sessions = self.local_req("GET", "/product-session/v1/external-sessions") or {}
            for s in sessions.values():
                args = " ".join(s.get("launchConfiguration", {}).get("arguments", []))
                m = re.search(r"-ares-deployment=([a-z]+)", args)
                if m:
                    self.region = m.group(1)
                    self.shard = SHARD_OF_REGION.get(self.region, self.region)
                    return
        except Exception:
            pass
        try:
            # Riot Client knows the account's region even before VALORANT ever launched
            r = self.local_req("GET", "/riotclient/region-locale") or {}
            reg = str(r.get("region", "")).lower()
            reg = {"na": "na", "euw": "eu", "eune": "eu", "tr": "eu", "ru": "eu", "kr": "kr",
                   "jp": "ap", "oce": "ap", "sg": "ap", "ph": "ap", "tw": "ap", "vn": "ap", "th": "ap",
                   "br": "br", "lan": "latam", "las": "latam"}.get(reg)
            if reg:
                self.region, self.shard = reg, SHARD_OF_REGION[reg]
        except Exception:
            pass

    def _detect_version(self):
        try:
            self.version = http("GET", "https://valorant-api.com/v1/version")["data"]["riotClientVersion"]
            return
        except Exception:
            pass
        try:
            with open(SHOOTER_LOG, "r", encoding="utf-8", errors="ignore") as f:
                m = re.search(r"CI server version: (release-[\w.-]+)", f.read())
            if m:
                self.version = m.group(1)
        except OSError:
            pass

    # ------------------------------------------------------------ remote
    @property
    def puuid(self):
        return self.ensure_auth()["puuid"]

    def _base(self, kind):
        if not self.region:
            raise NotRunning("Region unknown - start VALORANT once")
        if kind == "pd":
            return "https://pd.%s.a.pvp.net" % self.shard
        if kind == "glz":
            return "https://glz-%s-1.%s.a.pvp.net" % (self.region, self.shard)
        return "https://shared.%s.a.pvp.net" % self.shard

    def req(self, method, kind, path, body=None, retry=True):
        a = self.ensure_auth()
        headers = {
            "Authorization": "Bearer " + a["access"],
            "X-Riot-Entitlements-JWT": a["ent"],
            "X-Riot-ClientPlatform": CLIENT_PLATFORM,
            "X-Riot-ClientVersion": self.version or "",
        }
        try:
            return http(method, self._base(kind) + path, headers, body)
        except HttpError as e:
            if retry and e.status in (400, 401):
                self.ensure_auth(force=True)
                return self.req(method, kind, path, body, retry=False)
            raise

    # ------------------------------------------------------------ presence / state
    def presences(self):
        data = self.local_req("GET", "/chat/v4/presences") or {}
        out = {}
        for p in data.get("presences", []):
            if p.get("product") != "valorant" or not p.get("private"):
                continue
            priv = b64json(p["private"])
            match = priv.get("matchPresenceData") or {}
            party = priv.get("partyPresenceData") or {}
            out[p["puuid"]] = {
                "state": match.get("sessionLoopState") or priv.get("sessionLoopState"),
                "partyId": party.get("partyId") or priv.get("partyId"),
                "partySize": party.get("partySize") or priv.get("partySize"),
                "queueId": match.get("queueId") or priv.get("queueId"),
                "map": match.get("matchMap") or priv.get("matchMap"),
            }
        return out

    def game_state(self):
        """CLOSED / MENUS / PREGAME / INGAME. The chat presence is a hint only (it can be missing or stale,
        e.g. right after the Riot Client restarts) - the match endpoints are the source of truth."""
        hit = self.cache.get("state", 1.5)
        if hit:
            return hit
        me = self.puuid
        pres = self.presences().get(me) or {}
        hint = pres.get("state")
        checks = [("INGAME", "/core-game/v1/players/%s"), ("PREGAME", "/pregame/v1/players/%s")]
        if hint == "PREGAME":
            checks.reverse()                              # check the likelier one first
        for kind, path in checks:
            try:
                if (self.req("GET", "glz", path % me) or {}).get("MatchID"):
                    return self.cache.put("state", kind)
            except HttpError:
                pass                                      # 404 = not in that phase
        state = "MENUS" if (pres or self._valorant_running()) else "CLOSED"
        return self.cache.put("state", state)

    def _valorant_running(self):
        try:
            sessions = self.local_req("GET", "/product-session/v1/external-sessions") or {}
            return any(s.get("productId") == "valorant" for s in sessions.values())
        except Exception:
            return False

    # ------------------------------------------------------------ players
    def names(self, puuids):
        out, missing = {}, []
        for p in puuids:
            hit = self.cache.get(("name", p), 3600)
            if hit is not None:
                out[p] = hit
            else:
                missing.append(p)
        if missing:
            try:
                for n in self.req("PUT", "pd", "/name-service/v2/players", missing) or []:
                    name = "%s#%s" % (n["GameName"], n["TagLine"]) if n.get("GameName") else ""
                    out[n["Subject"]] = self.cache.put(("name", n["Subject"]), name)
            except HttpError as e:
                log("names failed", e)
        return out

    def lookup(self, riot_id):
        """Riot ID ("name#tag") -> player, asked from the Riot Client on this PC."""
        name, _, tag = str(riot_id or "").strip().rpartition("#")
        name, tag = name.strip(), tag.strip()
        if not name or not tag:
            return {"notFound": True}
        try:
            res = self.local_req("GET", "/player-account/aliases/v1/lookup?gameName=%s&tagLine=%s"
                                 % (urllib.parse.quote(name), urllib.parse.quote(tag)))
        except HttpError as e:
            if e.status in (400, 404) and "RESOURCE_NOT_FOUND" not in (e.body or ""):
                log("lookup unavailable", e.status, (e.body or "")[:200])
            return {"notFound": True, "status": e.status}
        hit = (res[0] if isinstance(res, list) and res else res if isinstance(res, dict) else None) or {}
        puuid = hit.get("puuid")
        if not puuid:
            return {"notFound": True}
        al = hit.get("alias") or hit
        full = "%s#%s" % (al.get("game_name") or al.get("gameName") or name, al.get("tag_line") or al.get("tagLine") or tag)
        return {"puuid": puuid, "name": self.cache.put(("name", puuid), full)}

    def current_act(self):
        hit = self.cache.get("act", 3600)
        if hit:
            return hit
        content = self.req("GET", "shared", "/content-service/v3/content")
        for s in content.get("Seasons", []):
            if s.get("IsActive") and s.get("Type") == "act":
                return self.cache.put("act", s["ID"])
        return None

    def rank(self, puuid):
        hit = self.cache.get(("mmr", puuid), 600)
        if hit:
            return hit
        res = {"tier": 0, "rr": 0, "peak": 0, "peakAct": None, "wins": 0, "games": 0, "leaderboard": 0}
        try:
            mmr = self.req("GET", "pd", "/mmr/v1/players/%s" % puuid)
            act = self.current_act()
            seasons = ((mmr.get("QueueSkills") or {}).get("competitive") or {}).get("SeasonalInfoBySeasonID") or {}
            cur = seasons.get(act) or {}
            res["tier"] = cur.get("CompetitiveTier", 0)
            res["rr"] = cur.get("RankedRating", 0)
            res["wins"] = cur.get("NumberOfWinsWithPlacements", 0)
            res["games"] = cur.get("NumberOfGames", 0)
            res["leaderboard"] = cur.get("LeaderboardRank", 0)
            for sid, info in seasons.items():
                for tier in (info.get("WinsByTier") or {}):
                    if int(tier) > res["peak"]:
                        res["peak"], res["peakAct"] = int(tier), sid
        except HttpError as e:
            log("mmr failed", puuid[:8], e.status)
        return self.cache.put(("mmr", puuid), res)

    # ------------------------------------------------------------ pregame / coregame
    def pregame_match(self):
        try:
            mid = self.req("GET", "glz", "/pregame/v1/players/%s" % self.puuid)["MatchID"]
        except HttpError:
            return None
        return self.req("GET", "glz", "/pregame/v1/matches/%s" % mid)

    def select_agent(self, match_id, agent_id):
        return self.req("POST", "glz", "/pregame/v1/matches/%s/select/%s" % (match_id, agent_id))

    def lock_agent(self, match_id, agent_id):
        return self.req("POST", "glz", "/pregame/v1/matches/%s/lock/%s" % (match_id, agent_id))

    def dodge(self, match_id):
        return self.req("POST", "glz", "/pregame/v1/matches/%s/quit" % match_id)

    def coregame_match(self):
        try:
            mid = self.req("GET", "glz", "/core-game/v1/players/%s" % self.puuid)["MatchID"]
        except HttpError:
            return None
        hit = self.cache.get(("core", mid), 20)      # roster/loadouts don't change; UI + overlay both poll
        if hit:
            return hit
        match = self.req("GET", "glz", "/core-game/v1/matches/%s" % mid)
        try:
            match["_loadouts"] = self.req("GET", "glz", "/core-game/v1/matches/%s/loadouts" % mid).get("Loadouts", [])
        except HttpError:
            match["_loadouts"] = []
        return self.cache.put(("core", mid), match)

    _log_cache = {"size": -1, "text": ""}

    def current_round(self, match_id):
        """Round index now being played, from ShooterGame.log: rounds ended after the first line that
        mentions this match id. None when the log doesn't know the match."""
        try:
            size = os.path.getsize(SHOOTER_LOG)
            if size != self._log_cache["size"]:
                with open(SHOOTER_LOG, "r", encoding="utf-8", errors="ignore") as f:
                    self._log_cache.update(size=size, text=f.read())
        except OSError:
            return None
        text = self._log_cache["text"]
        i = text.find(match_id)
        if i < 0:
            return None
        # loading screen = the last game-flow change after this match is "... to TransitionToInGame"
        flows = re.findall(r"Transitioning from \w+ to (\w+)", text[i:])
        self._log_cache["loading"] = (match_id, bool(flows) and flows[-1] == "TransitionToInGame")
        ended = [int(n) for n in re.findall(r"OnRoundEnded for round '(\d+)'", text[i:])]
        return (max(ended) + 1) if ended else 0

    @staticmethod
    def attacker_team(round_idx, queue):
        half = {"spikerush": 3, "swiftplay": 4}.get(queue or "", 12)
        if round_idx < 2 * half:
            return "Red" if round_idx < half else "Blue"
        return "Red" if (round_idx - 2 * half) % 2 == 0 else "Blue"

    def minimap_settings(self):
        """Minimap options from the game's own settings (Riot Client player preferences). Only the
        minimap-related values; None when unavailable."""
        hit = self.cache.get("minimapcfg", 60)
        if hit is not None:
            return hit
        out = None
        try:
            d = self.local_req("GET", "/player-preferences/v1/data-json/Ares.PlayerSettings") or {}
            d = d.get("data", d)
            vals = {}
            for group in ("floatSettings", "boolSettings", "intSettings", "stringSettings"):
                for it in d.get(group) or []:
                    name = str(it.get("settingEnum", ""))
                    if "inimap" in name:
                        vals[name.split("::")[-1]] = it.get("value")
            out = {"raw": vals,
                   "rotate": next((v for k, v in vals.items() if "Rotat" in k), None),
                   "centered": next((v for k, v in vals.items() if "Center" in k), None),
                   "size": next((v for k, v in vals.items() if k.endswith("Size") or k == "MinimapSize"), None),
                   "zoom": next((v for k, v in vals.items() if "Zoom" in k), None)}
        except Exception as e:
            log("minimap settings unavailable:", repr(e))
        return self.cache.put("minimapcfg", out if out is not None else {})

    def pregame_loadouts(self, match_id):
        hit = self.cache.get(("preload", match_id), 8)
        if hit is not None:
            return hit
        try:
            data = self.req("GET", "glz", "/pregame/v1/matches/%s/loadouts" % match_id) or {}
            return self.cache.put(("preload", match_id), data.get("Loadouts") or [])
        except HttpError:
            return self.cache.get(("preload", match_id), 120) or []

    _pool = None
    _pending = set()

    def _bg(self, key, fn, *args):
        """Run fn(*args) once in the background (results land in the TTL cache)."""
        if key in self._pending:
            return
        if Valorant._pool is None:
            Valorant._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="bg")
        self._pending.add(key)

        def run():
            try:
                fn(*args)
            except Exception as e:
                log("background", key[0], repr(e))
            finally:
                self._pending.discard(key)
        Valorant._pool.submit(run)

    def _prefetch_ranks(self, puuids):
        missing = [p for p in puuids if not self.cache.get(("mmr", p), 600)]
        if len(missing) > 1:
            with ThreadPoolExecutor(max_workers=5) as ex:
                list(ex.map(self.rank, missing))

    def _player_card(self, puuid, team, agent, identity, lock_state=None):
        r = self.rank(puuid)
        return {
            "puuid": puuid, "team": team, "agent": agent, "locked": lock_state,
            "level": (identity or {}).get("AccountLevel", 0),
            "hidden": bool((identity or {}).get("Incognito")),
            "card": (identity or {}).get("PlayerCardID"),
            **r,
        }

    def live(self, weapon="9c82e19d-4575-0200-1a81-3eacf00cf872"):
        """Everything the UI needs for the current state. `weapon`: whose skin to show on player cards."""
        state = self.game_state()
        out = {"state": state, "me": self.puuid, "players": []}
        if state == "PREGAME":
            m = self.pregame_match()
            if m:
                out.update(matchId=m["ID"], map=m.get("MapID"), queue=m.get("QueueID"),
                           mode=m.get("Mode"), side=(m.get("AllyTeam") or {}).get("TeamID"),
                           phaseLeft=m.get("PhaseTimeRemainingNS", 0) / 1e9)
                allies = (m.get("AllyTeam") or {}).get("Players", [])
                ally_ids = {p["Subject"] for p in allies}
                # The pregame loadouts endpoint lists all ten players (the client needs every skin for the
                # kill feed), so the other team is known during agent select too.
                enemies = [lo for lo in self.pregame_loadouts(m["ID"]) if lo.get("Subject") and lo["Subject"] not in ally_ids]
                self._prefetch_ranks(list(ally_ids) + [lo["Subject"] for lo in enemies])
                for p in allies:
                    out["players"].append(self._player_card(
                        p["Subject"], "ally", p.get("CharacterID"), p.get("PlayerIdentity"),
                        p.get("CharacterSelectionState")))
                for lo in enemies:
                    card = self._player_card(lo["Subject"], "enemy", lo.get("CharacterID"), None)
                    card["hidden"] = None                  # unknown for the other team
                    out["players"].append(card)
        elif state == "INGAME":
            m = self.coregame_match()
            if m:
                my_team = next((p["TeamID"] for p in m["Players"] if p["Subject"] == self.puuid), None)
                out.update(matchId=m["MatchID"], map=m.get("MapID"), queue=(m.get("MatchmakingData") or {}).get("QueueID"),
                           mode=m.get("ModeID"))
                rnd = self.current_round(m["MatchID"])
                if rnd is not None and my_team in ("Red", "Blue"):
                    out["round"] = rnd
                    out["side"] = "attack" if self.attacker_team(rnd, out["queue"]) == my_team else "defense"
                    ld = self._log_cache.get("loading")
                    out["loading"] = bool(ld and ld[0] == m["MatchID"] and ld[1])
                skins = {}
                for lo in m.get("_loadouts", []):
                    items = (lo.get("Loadout") or {}).get("Items") or {}
                    vandal = items.get(weapon) or {}
                    skins[lo.get("Subject") or (lo.get("Loadout") or {}).get("Subject")] = (
                        ((vandal.get("Sockets") or {}).get("3ad1b2b2-acdb-4524-852f-954a76ddae0a") or {}).get("Item") or {}).get("ID")
                self._prefetch_ranks([p["Subject"] for p in m["Players"]])
                for p in m["Players"]:
                    card = self._player_card(p["Subject"], "ally" if p["TeamID"] == my_team else "enemy",
                                             p.get("CharacterID"), p.get("PlayerIdentity"))
                    card["vandal"] = skins.get(p["Subject"])
                    out["players"].append(card)
        if out["players"]:
            ids = [p["puuid"] for p in out["players"]]
            names = self.names(ids)
            pres = self.presences()
            parties = {}
            for p in out["players"]:
                p["name"] = names.get(p["puuid"], "")
                pid = (pres.get(p["puuid"]) or {}).get("partyId")
                p["partyId"] = pid
                if pid:
                    parties.setdefault(pid, []).append(p["puuid"])
            # recent form: from cache, computed in the background the first time (never blocks the live poll)
            q = out.get("queue") if isinstance(out.get("queue"), str) and out.get("queue") else None
            for p in out["players"]:
                rc = self.cache.get(("recent", p["puuid"], q), 300)
                if rc:
                    p["recent"] = {"games": [g["won"] for g in rc["games"]], "agents": [g["agent"] for g in rc["games"]],
                                   "wins": rc["wins"], "losses": rc["losses"], "hs": rc["hs"], "winRate": rc["winRate"], "kd": rc["kd"],
                                   "hsp": rc.get("hsp", rc["hs"]), "adr": rc.get("adr"), "acs": rc.get("acs")}
                else:
                    self._bg(("recent", p["puuid"], q), self.recent, p["puuid"], 5, q)
                    continue                      # play style waits for the recent form so both share the match downloads
                st = self.cache.get(("style", p["puuid"], q), 600)
                if st:
                    p["style"] = st
                else:
                    self._bg(("style", p["puuid"], q), playstyle.analyse, self, p["puuid"], q)
            # rematch memory: how often I met these players in earlier matches
            met = encounters.stats("val", ids, self.puuid, out.get("matchId"))
            for p in out["players"]:
                if p["puuid"] in met:
                    p["met"] = met[p["puuid"]]
            self._bg(("enc",), self.scan_encounters)
            # number parties that have 2+ members in this match
            n = 0
            for pid, members in parties.items():
                if len(members) > 1:
                    n += 1
                    for p in out["players"]:
                        if p["partyId"] == pid:
                            p["party"] = n
        return out

    # ------------------------------------------------------------ party / queue
    def party(self):
        pid = self.req("GET", "glz", "/parties/v1/players/%s" % self.puuid)["CurrentPartyID"]
        party = self.req("GET", "glz", "/parties/v1/parties/%s" % pid)
        raw = party.get("Members", [])
        names = self.names([m["Subject"] for m in raw])
        members = []
        for m in raw:
            ident = m.get("PlayerIdentity") or {}
            members.append({"puuid": m["Subject"], "name": names.get(m["Subject"], ""), "owner": bool(m.get("IsOwner")),
                            "ready": bool(m.get("IsReady")), "card": ident.get("PlayerCardID"),
                            "level": ident.get("AccountLevel", 0), **self.rank(m["Subject"])})
        mine = next((m for m in members if m["puuid"] == self.puuid), {})
        return {
            "id": pid, "state": party.get("State"), "queue": (party.get("MatchmakingData") or {}).get("QueueID"),
            "queues": party.get("EligibleQueues") or [], "members": members,
            "open": party.get("Accessibility") == "OPEN", "ready": mine.get("ready", False),
            "owner": mine.get("owner", False),
        }

    def scan_encounters(self):
        """Remember everyone in my recent matches (background, only matches not seen yet)."""
        if self.cache.get("enc-scan", 120):
            return
        self.cache.put("enc-scan", True)
        hist = self.req("GET", "pd", "/match-history/v1/history/%s?startIndex=0&endIndex=25" % self.puuid).get("History") or []
        for x in hist:
            mid = x["MatchID"]
            if encounters.known("val", mid):
                continue
            try:
                det = self.match_details(mid)
            except HttpError:
                continue
            info = det.get("matchInfo") or {}
            if str(info.get("queueID") or "") in ("deathmatch", "ggteam", ""):
                continue
            pl = {p["subject"]: p.get("teamId") for p in det.get("players") or []}
            mine = pl.get(self.puuid)
            if mine is None or len(pl) < 4:
                continue
            encounters.add("val", mid, info.get("gameStartMillis"), mine, pl)

    def recent(self, puuid, count=5, queue=None):
        """Last few matches of any player (of one queue when given: competitive, unrated, ...): agent, result,
        and HS% / win% / K/D over them."""
        queue = queue if isinstance(queue, str) and queue.replace("_", "").isalnum() else None
        ck = ("recent", puuid, queue)
        hit = self.cache.get(ck, 300)
        if hit:
            return hit
        hist = self.req("GET", "pd", "/match-history/v1/history/%s?startIndex=0&endIndex=%d%s"
                        % (puuid, count, ("&queue=" + queue) if queue else "")).get("History") or []
        games, k, d, h, b, l, w = [], 0, 0, 0, 0, 0, 0
        dmg = score = rounds = 0
        for x in hist:
            try:
                det = self.match_details(x["MatchID"])
            except HttpError:
                continue
            p = next((p for p in det["players"] if p["subject"] == puuid), None)
            if not p:
                continue
            teams = {t["teamId"]: t for t in det.get("teams") or []}
            team = teams.get(p["teamId"]) or {}
            won = team.get("won") if len(teams) == 2 else None
            draw = len(teams) == 2 and all(t.get("roundsWon") == team.get("roundsWon") for t in teams.values())
            st = p.get("stats") or {}
            score += st.get("score", 0)
            rounds += len(det.get("roundResults") or [])
            k += st.get("kills", 0)
            d += st.get("deaths", 0)
            for r in det.get("roundResults") or []:
                for ps in r.get("playerStats") or []:
                    if ps["subject"] == puuid:
                        for dm in ps.get("damage") or []:
                            h += dm.get("headshots", 0)
                            b += dm.get("bodyshots", 0)
                            l += dm.get("legshots", 0)
                            dmg += dm.get("damage", 0)
            w += won is True
            games.append({"agent": p.get("characterId"), "won": None if draw else won,
                          "queue": det["matchInfo"].get("queueID")})
        n = len(games)
        out = {"games": games, "wins": sum(g["won"] is True for g in games), "losses": sum(g["won"] is False for g in games),
               "draws": sum(g["won"] is None for g in games),
               "hs": round(100 * h / (h + b + l)) if (h + b + l) else 0,
               "winRate": round(100 * w / n) if n else 0, "kd": round(k / max(1, d), 2),
               "hsp": round(100 * h / (h + b + l), 1) if (h + b + l) else 0,
               "adr": round(dmg / rounds) if rounds else 0, "acs": round(score / rounds) if rounds else 0}
        return self.cache.put(ck, out)

    def today(self):
        """Today's competitive record (local day): wins, losses, RR sum."""
        hit = self.cache.get("today", 60)
        if hit:
            return hit
        cu = self.req("GET", "pd", "/mmr/v1/players/%s/competitiveupdates?startIndex=0&endIndex=20&queue=competitive" % self.puuid)
        start = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        w = l = rr = 0
        for m in cu.get("Matches", []):
            if m.get("MatchStartTime", 0) / 1000 < start:
                continue
            e = m.get("RankedRatingEarned", 0)
            rr += e
            w += e > 0
            l += e < 0
        return self.cache.put("today", {"wins": w, "losses": l, "rr": rr})

    def session(self, gap_hours=3):
        """Current play session: matches back from the latest one while the gaps stay under 3 h.
        A session ends once no match was played for 3 h."""
        hit = self.cache.get("session", 45)
        if hit:
            return hit
        me = self.puuid
        hist = self.req("GET", "pd", "/match-history/v1/history/%s?startIndex=0&endIndex=15" % me).get("History") or []
        rr = {}
        try:
            cu = self.req("GET", "pd", "/mmr/v1/players/%s/competitiveupdates?startIndex=0&endIndex=10&queue=competitive" % me)
            rr = {m["MatchID"]: m.get("RankedRatingEarned") for m in cu.get("Matches", [])}
        except HttpError:
            pass
        gap = gap_hours * 3600 * 1000
        games, last_start = [], None
        now = time.time() * 1000
        for h in hist:
            try:
                d = self.match_details(h["MatchID"])
            except HttpError:
                continue
            info = d["matchInfo"]
            start = info.get("gameStartMillis", 0)
            end = start + (info.get("gameLengthMillis") or 0)
            if last_start is None and now - end > gap:
                break                                   # nothing in the last 3 h -> no session
            if last_start is not None and last_start - end > gap:
                break
            last_start = start
            p = next((p for p in d["players"] if p["subject"] == me), None)
            if not p:
                continue
            teams = {t["teamId"]: t for t in d.get("teams") or []}
            st = p.get("stats") or {}
            g = {"id": h["MatchID"], "map": info.get("mapId"), "queue": info.get("queueID"), "start": start,
                 "agent": p.get("characterId"), "k": st.get("kills", 0), "d": st.get("deaths", 0), "a": st.get("assists", 0),
                 "rr": rr.get(h["MatchID"])}
            if len(teams) == 2:
                mine = teams.get(p["teamId"]) or {}
                other = next((t for tid, t in teams.items() if tid != p["teamId"]), {})
                g["score"] = [mine.get("roundsWon"), other.get("roundsWon")]
                g["result"] = "D" if mine.get("roundsWon") == other.get("roundsWon") else ("W" if mine.get("won") else "L")
            else:
                kills = sorted(((x.get("stats") or {}).get("kills", 0) for x in d["players"]), reverse=True)
                g["result"] = "#%d" % (kills.index(st.get("kills", 0)) + 1)
            games.append(g)
        streak = 0
        decided = [g["result"] for g in games if g["result"] in ("W", "L")]
        if decided:
            for r in decided:
                if r != decided[0]:
                    break
                streak += 1
        out = {"games": games, "wins": sum(g["result"] == "W" for g in games), "losses": sum(g["result"] == "L" for g in games),
               "rr": sum(g["rr"] or 0 for g in games), "hasRR": any(g["rr"] is not None for g in games),
               "since": games[-1]["start"] if games else None,
               "streak": {"kind": decided[0], "n": streak} if streak >= 2 else None}
        return self.cache.put("session", out)

    def queue_action(self, action, queue_id=None, value=None):
        pid = self.req("GET", "glz", "/parties/v1/players/%s" % self.puuid)["CurrentPartyID"]
        if action == "ready":
            return self.req("POST", "glz", "/parties/v1/parties/%s/members/%s/setReady" % (pid, self.puuid),
                            {"ready": bool(value)})
        if action == "access":
            return self.req("POST", "glz", "/parties/v1/parties/%s/accessibility" % pid,
                            {"accessibility": "OPEN" if value else "CLOSED"})
        if action == "set" and queue_id:
            return self.req("POST", "glz", "/parties/v1/parties/%s/queue" % pid, {"queueID": queue_id})
        if action == "join":
            return self.req("POST", "glz", "/parties/v1/parties/%s/matchmaking/join" % pid)
        if action == "leave":
            return self.req("POST", "glz", "/parties/v1/parties/%s/matchmaking/leave" % pid)
        raise ValueError("unknown queue action")

    # ------------------------------------------------------------ history
    def history(self, count=10):
        me = self.puuid
        hist = self.req("GET", "pd", "/match-history/v1/history/%s?startIndex=0&endIndex=%d&queue=competitive" % (me, count))
        comp = {}
        try:
            cu = self.req("GET", "pd", "/mmr/v1/players/%s/competitiveupdates?startIndex=0&endIndex=%d&queue=competitive" % (me, count))
            for u in cu.get("Matches", []):
                comp[u["MatchID"]] = {"rr": u.get("RankedRatingEarned"), "tier": u.get("TierAfterUpdate"),
                                      "rrAfter": u.get("RankedRatingAfterUpdate")}
        except HttpError:
            pass
        out = []
        for h in hist.get("History", []):
            mid = h["MatchID"]
            try:
                out.append(self.match_summary(mid, comp.get(mid)))
            except HttpError as e:
                log("match details failed", mid, e.status)
        return out

    def last_match(self):
        """Compact result of the most recent match (for the post-match overlay)."""
        me = self.puuid
        hist = self.req("GET", "pd", "/match-history/v1/history/%s?startIndex=0&endIndex=1" % me).get("History") or []
        if not hist:
            return None
        mid = hist[0]["MatchID"]
        a = self.match_analysis(mid)
        mine = next((p for p in a["players"] if p["puuid"] == me), None)
        if not mine:
            return None
        teams = {t["teamId"]: t for t in a["teams"]}
        my_team = teams.get(mine["team"]) or {}
        other = next((t for tid, t in teams.items() if tid != mine["team"]), {})
        rr = None
        try:
            cu = self.req("GET", "pd", "/mmr/v1/players/%s/competitiveupdates?startIndex=0&endIndex=1&queue=competitive" % me)
            m = (cu.get("Matches") or [{}])[0]
            if m.get("MatchID") == mid:
                rr = m.get("RankedRatingEarned")
        except HttpError:
            pass
        ranked = sorted(a["players"], key=lambda p: -p["acs"])
        place = ranked.index(mine) + 1
        team_best = max((p for p in a["players"] if p["team"] == mine["team"]), key=lambda p: p["acs"])
        n = max(1, len(a["players"]))
        avg = {k: sum(p[k] for p in a["players"]) / n for k in ("acs", "adr", "hs")}
        return {"id": mid, "map": a["map"], "queue": a["queue"], "start": a["start"], "length": a["length"],
                "mvp": "match" if place == 1 else "team" if team_best is mine else None,
                "delta": {k: round(mine[k] - avg[k], 1 if k == "hs" else None) for k in avg},
                "fk": mine["fk"], "kd": round(mine["kills"] / max(1, mine["deaths"]), 2),
                "won": my_team.get("won") if len(teams) == 2 else None,
                "score": [my_team.get("roundsWon"), other.get("roundsWon")] if len(teams) == 2 else None,
                "agent": mine["agent"], "kills": mine["kills"], "deaths": mine["deaths"], "assists": mine["assists"],
                "acs": mine["acs"], "adr": mine["adr"], "hs": mine["hs"], "vsLobby": mine["vsLobby"],
                "place": place, "of": len(a["players"]), "rr": rr}

    def match_details(self, mid):
        hit = self.cache.get(("match", mid), 86400)
        if hit:
            return hit
        return self.cache.put(("match", mid), self.req("GET", "pd", "/match-details/v1/matches/%s" % mid))

    def match_summary(self, mid, comp=None):
        d = self.match_details(mid)
        me = self.puuid
        info = d["matchInfo"]
        teams = {t["teamId"]: t for t in d.get("teams") or []}
        mine = next(p for p in d["players"] if p["subject"] == me)
        my_team = teams.get(mine["teamId"]) or {}
        others = [t for tid, t in teams.items() if tid != mine["teamId"]]
        st = mine.get("stats") or {}
        ffa = info.get("queueID") == "deathmatch" or len(teams) > 2
        place = None
        if ffa:
            kills = sorted(((p.get("stats") or {}).get("kills", 0) for p in d["players"]), reverse=True)
            place = kills.index(st.get("kills", 0)) + 1
        return {
            "id": mid, "map": info.get("mapId"), "queue": info.get("queueID"), "mode": info.get("gameMode"),
            "start": info.get("gameStartMillis"), "length": info.get("gameLengthMillis"),
            "agent": mine.get("characterId"), "won": None if ffa else my_team.get("won"),
            "place": place, "players": len(d["players"]),
            "score": [None, None] if ffa else [my_team.get("roundsWon"), others[0].get("roundsWon") if others else None],
            "kills": st.get("kills"), "deaths": st.get("deaths"), "assists": st.get("assists"),
            "acs": round(st["score"] / st["roundsPlayed"]) if st.get("roundsPlayed") else 0,
            "comp": comp,
        }

    def match_analysis(self, mid, who=None):
        """Per-player stats for one match: ACS, KDA, ADR, HS%, first kills/deaths, rating vs lobby."""
        d = self.match_details(mid)
        info = d["matchInfo"]
        players = {p["subject"]: p for p in d["players"]}
        me = who if who in players else self.puuid          # "who": a searched player's point of view
        team_of = {s: p.get("teamId") for s, p in players.items()}
        rounds = d.get("roundResults") or []
        nrounds = max(1, len(rounds))
        queue = info.get("queueID") or ""
        half = {"spikerush": 3, "swiftplay": 4}.get(queue, 12)
        z = lambda: {s: 0 for s in players}
        dmg, fk, fd, kast, spent = z(), z(), z(), z(), z()
        shots = {s: [0, 0, 0] for s in players}          # head, body, legs
        multi = {s: {3: 0, 4: 0, 5: 0} for s in players}
        clutch = []                                       # (round, vs) for me
        timeline = []
        my_team = team_of.get(me)
        sides = {"attack": [0, 0], "defense": [0, 0]}     # [won, played] for my team
        buys = {k: [0, 0] for k in ("Pistol", "Eco", "Half Buy", "Full Buy")}

        def attacker(i):
            if i < 2 * half:
                return "Red" if i < half else "Blue"
            return "Red" if (i - 2 * half) % 2 == 0 else "Blue"   # overtime alternates

        score_me = score_them = 0
        for i, r in enumerate(rounds):
            kills = []
            first = None
            loadout = {"Red": [], "Blue": []}
            for ps in r.get("playerStats") or []:
                s = ps["subject"]
                eco = ps.get("economy") or {}
                spent[s] = spent.get(s, 0) + eco.get("spent", 0)
                if team_of.get(s) in loadout:
                    loadout[team_of[s]].append(eco.get("loadoutValue", 0))
                for dm in ps.get("damage") or []:
                    dmg[s] = dmg.get(s, 0) + dm.get("damage", 0)
                    sh = shots.setdefault(s, [0, 0, 0])
                    sh[0] += dm.get("headshots", 0)
                    sh[1] += dm.get("bodyshots", 0)
                    sh[2] += dm.get("legshots", 0)
                for k in ps.get("kills") or []:
                    t = k.get("roundTime", k.get("timeSinceRoundStartMillis", 0))
                    kills.append((t, k.get("killer"), k.get("victim"), k.get("assistants") or []))
            kills.sort(key=lambda k: k[0])
            if kills:
                fk[kills[0][1]] = fk.get(kills[0][1], 0) + 1
                fd[kills[0][2]] = fd.get(kills[0][2], 0) + 1
            # KAST + multikills
            per = {}
            for t, killer, victim, assists in kills:
                per[killer] = per.get(killer, 0) + 1
            victims = {k[2] for k in kills}
            for s in players:
                got = per.get(s, 0) > 0 or any(s in k[3] for k in kills) or s not in victims
                if not got:   # traded: own killer died to a teammate within 5 s
                    death = next((k for k in kills if k[2] == s), None)
                    if death:
                        got = any(k[2] == death[1] and team_of.get(k[1]) == team_of.get(s) and 0 <= k[0] - death[0] <= 5000
                                  for k in kills)
                if got:
                    kast[s] += 1
                n = per.get(s, 0)
                if n >= 3:
                    multi[s][min(n, 5)] += 1
            winner = r.get("winningTeam")
            # clutch: my team won, I was the last one alive on my team at some point and enemies were alive then
            if my_team and winner == my_team:
                alive_my = {s for s in players if team_of[s] == my_team}
                alive_en = {s for s in players if team_of[s] != my_team}
                for t, killer, victim, _ in kills:
                    alive_my.discard(victim)
                    alive_en.discard(victim)
                    if alive_my == {me} and alive_en:
                        clutch.append((r.get("roundNum", i), len(alive_en)))
                        break
            def buy_kind(team):
                vals = loadout.get(team) or [0]
                avg = sum(vals) / len(vals)
                return "Pistol" if i in (0, half) else "Eco" if avg < 2000 else "Half Buy" if avg < 3900 else "Full Buy"
            buy_mine = buy_their = None
            if my_team in ("Red", "Blue"):
                side = "attack" if attacker(i) == my_team else "defense"
                sides[side][1] += 1
                sides[side][0] += winner == my_team
                buy_mine, buy_their = buy_kind(my_team), buy_kind("Blue" if my_team == "Red" else "Red")
                buys[buy_mine][1] += 1
                buys[buy_mine][0] += winner == my_team
            score_me += winner == my_team
            score_them += bool(winner) and winner != my_team
            timeline.append({"n": r.get("roundNum", i), "winner": winner, "result": r.get("roundResult"),
                             "ceremony": r.get("roundCeremony"), "myKills": per.get(me, 0),
                             "side": attacker(i) == my_team and "attack" or "defense",
                             "half": 0 if i < half else 1 if i < 2 * half else 2,
                             "died": me in victims, "buy": [buy_mine, buy_their], "score": [score_me, score_them],
                             "planter": r.get("bombPlanter") == me, "defuser": r.get("bombDefuser") == me})
        names = self.names(list(players))
        rows = []
        for s, p in players.items():
            st = p.get("stats") or {}
            h, b, l = shots.get(s, [0, 0, 0])
            rows.append({
                "puuid": s, "name": names.get(s) or "%s#%s" % (p.get("gameName", ""), p.get("tagLine", "")),
                "team": p.get("teamId"), "agent": p.get("characterId"), "tier": p.get("competitiveTier", 0),
                "party": p.get("partyId"),
                "kills": st.get("kills", 0), "deaths": st.get("deaths", 0), "assists": st.get("assists", 0),
                "kd": round(st.get("kills", 0) / max(1, st.get("deaths", 0)), 2),
                "acs": round(st.get("score", 0) / nrounds), "adr": round(dmg.get(s, 0) / nrounds),
                "hs": round(100 * h / (h + b + l), 1) if (h + b + l) else 0,
                "kast": round(100 * kast.get(s, 0) / nrounds),
                "econ": round(1000 * dmg.get(s, 0) / spent[s]) if spent.get(s) else 0,
                "multi": multi.get(s), "fk": fk.get(s, 0), "fd": fd.get(s, 0),
            })
        n = max(1, len(rows))
        lobby = {k: sum(r[k] for r in rows) / n for k in ("acs", "adr", "hs", "kd", "kast")}
        for r in rows:
            r["vsLobby"] = round(100 * (r["acs"] - lobby["acs"]) / lobby["acs"]) if lobby["acs"] else 0
        ranked = sorted(rows, key=lambda x: -x["acs"])
        for i, r in enumerate(ranked):
            r["place"] = i + 1
        for team in {r["team"] for r in rows}:
            best = max((r for r in rows if r["team"] == team), key=lambda x: x["acs"])
            best["teamMvp"] = True
        ranked[0]["matchMvp"] = True
        mine = next((r for r in rows if r["puuid"] == me), None)
        highlights = []
        if mine:
            if mine.get("matchMvp"):
                highlights.append({"kind": "mvp", "text": "매치 MVP"})
            elif mine.get("teamMvp"):
                highlights.append({"kind": "mvp", "text": "팀 MVP"})
            for t in timeline:
                if t["myKills"] >= 5:
                    highlights.append({"kind": "ace", "text": "%d라운드 에이스" % (t["n"] + 1)})
                elif t["myKills"] == 4:
                    highlights.append({"kind": "4k", "text": "%d라운드 4킬" % (t["n"] + 1)})
            for rn, vs in clutch:
                highlights.append({"kind": "clutch", "text": "%d라운드 1대%d 클러치" % (rn + 1, vs)})
            if mine["fk"] >= 3:
                highlights.append({"kind": "fk", "text": "퍼스트 킬 %d" % mine["fk"]})
        rows.sort(key=lambda x: (x["team"], -x["acs"]))
        return {"id": mid, "map": info.get("mapId"), "queue": queue,
                "start": info.get("gameStartMillis"), "length": info.get("gameLengthMillis"),
                "me": me, "teams": d.get("teams") or [], "players": rows, "rounds": timeline,
                "lobby": {k: round(v, 2) for k, v in lobby.items()}, "highlights": highlights,
                "sides": sides if my_team in ("Red", "Blue") else None,
                "buys": buys if my_team in ("Red", "Blue") else None}

    # ------------------------------------------------------------ store / loadout
    def store(self):
        me = self.puuid
        front = self.req("POST", "pd", "/store/v3/storefront/%s" % me, {})
        wallet = self.req("GET", "pd", "/store/v1/wallet/%s" % me).get("Balances", {})
        panel = front.get("SkinsPanelLayout") or {}
        daily = []
        for off in panel.get("SingleItemStoreOffers") or []:
            daily.append({"id": off["Rewards"][0]["ItemID"], "cost": off["Cost"].get(VP)})
        bundles = []
        for b in (front.get("FeaturedBundle") or {}).get("Bundles") or []:
            bundles.append({
                "id": b.get("DataAssetID"), "left": b.get("DurationRemainingInSeconds"),
                "total": b.get("TotalDiscountedCost", {}).get(VP), "base": b.get("TotalBaseCost", {}).get(VP),
                "items": [{"id": i["Item"]["ItemID"], "type": i["Item"]["ItemTypeID"], "amount": i["Item"].get("Amount", 1),
                           "cost": i.get("DiscountedPrice")} for i in b.get("Items") or []],
            })
        night = []
        bonus = front.get("BonusStore") or {}
        for off in bonus.get("BonusStoreOffers") or []:
            o = off["Offer"]
            night.append({"id": o["Rewards"][0]["ItemID"], "base": o["Cost"].get(VP),
                          "cost": (off.get("DiscountCosts") or {}).get(VP), "pct": off.get("DiscountPercent")})
        return {
            "wallet": {"vp": wallet.get(VP, 0), "rad": wallet.get(RAD, 0), "kc": wallet.get(KC, 0)},
            "daily": daily, "dailyLeft": panel.get("SingleItemOffersRemainingDurationInSeconds"),
            "bundles": bundles, "night": night, "nightLeft": bonus.get("BonusStoreRemainingDurationInSeconds"),
        }

    def loadout(self):
        return self.req("GET", "pd", "/personalization/v3/players/%s/playerloadout" % self.puuid)

    def set_loadout(self, loadout):
        # send back exactly what GET returned (field names changed across patches), minus read-only keys
        body = {k: v for k, v in loadout.items() if k not in ("Subject", "Version")}
        return self.req("PUT", "pd", "/personalization/v3/players/%s/playerloadout" % self.puuid, body)

    STARTER_AGENTS = ("add6443a-41bd-e414-f6ad-e58d267f4e95", "eb93336a-449b-9c1b-0a54-a891f7921d69",
                      "569fdd95-4d10-43ab-ca70-79becc718b46", "320b2a48-4d9b-a075-30f1-1f93a9b638fa",
                      "9f0d8ba9-4140-b941-57d3-a7ad57c6b417")   # Jett, Phoenix, Sage, Sova, Brimstone

    def owned_agents(self):
        return sorted(set(self.owned("01bb38e1-da47-4e6a-9b3d-945fe4655707")) | set(self.STARTER_AGENTS))

    def owned(self, item_type):
        hit = self.cache.get(("owned", item_type), 300)
        if hit is not None:
            return hit
        ents = self.req("GET", "pd", "/store/v1/entitlements/%s/%s" % (self.puuid, item_type))
        return self.cache.put(("owned", item_type), [e["ItemID"] for e in ents.get("Entitlements", [])])
