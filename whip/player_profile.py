"""Player profile: recent-match analysis for any player (opened from a lobby card)."""
import time

from common import HttpError, log

WEAPON_GROUPS = {
    "Operator": {"a03b24d3-4319-996d-0f8c-94bbfba1dfc7"},
    "Outlaw": {"5f0aaf7a-4289-3998-d5ff-eb9a5cf7ef5c"},
    "Marshal": {"c4883e50-4494-202c-3ec3-6b8a9284f00b"},
    "Shotguns": {"910be174-449b-c412-ab22-d0873436b21b", "ec845bf4-4f79-ddda-a3da-0db3774b2794",
                 "42da8ccc-40d5-affc-beec-15aa47b42eda"},
    "Odin/Ares": {"63e6c2b6-4a8e-869c-3d4c-e38355226584", "55d8a0f4-4274-ca67-fe2c-06ab45efdf58"},
}
HALF = {"spikerush": 3, "swiftplay": 4}


def _attacker(i, half):
    if i < 2 * half:
        return "Red" if i < half else "Blue"
    return "Red" if (i - 2 * half) % 2 == 0 else "Blue"


def history(val, puuid, n, queue=None):
    """The newest n match ids, and how many Riot has in all. More than 20 per request is rejected
    (MATCH_HISTORY_INVALID_INDICES), so page."""
    out, total = [], 0
    for start in range(0, n, 20):
        end = min(n, start + 20)
        try:
            res = val.req("GET", "pd", "/match-history/v1/history/%s?startIndex=%d&endIndex=%d%s"
                          % (puuid, start, end, ("&queue=" + queue) if queue else ""))
        except HttpError:
            if not start:
                raise
            break                                   # fewer matches than asked: keep what we have
        page = res.get("History") or []
        out += page
        total = res.get("Total") or len(out)
        if len(page) < end - start:
            break
    return out, total


def _details(val, mid):
    """One match, waiting a little when Riot says we ask too fast (loading a whole history does that)."""
    for wait in (3, 8, 15, 30, None):
        try:
            return val.match_details(mid)
        except HttpError as e:
            if e.status != 429 or wait is None:
                log("profile match failed", e.status)
                return None
            time.sleep(wait)


def build(val, puuid, n=10, queue=None):
    import playstyle                                # imported here: playstyle imports this module
    queue = queue if isinstance(queue, str) and queue.replace("_", "").isalnum() else None
    hit = val.cache.get(("profile", puuid, n, queue), 300)
    if hit:
        return hit
    hist, total = history(val, puuid, n, queue)
    comp = {}
    rr_hist = []
    try:
        cu = val.req("GET", "pd", "/mmr/v1/players/%s/competitiveupdates?startIndex=0&endIndex=15&queue=competitive" % puuid)
        for u in cu.get("Matches", []):
            comp[u["MatchID"]] = u.get("RankedRatingEarned")
            rr_hist.append({"id": u["MatchID"], "tier": u.get("TierAfterUpdate"), "rr": u.get("RankedRatingAfterUpdate"),
                            "earned": u.get("RankedRatingEarned"), "map": u.get("MapID"), "t": u.get("MatchStartTime")})
    except HttpError:
        pass
    rr_hist.reverse()                               # oldest -> newest for the chart

    tot = dict(k=0, d=0, a=0, score=0, rounds=0, dmg=0, h=0, b=0, l=0, fk=0, fd=0, firstDuels=0, multi=0, plants=0,
               defuses=0, tradedDeaths=0, tradeKills=0, clutchTries=0, clutchWins=0, wins=0, losses=0, buyRounds=0,
               econRounds=0, pistolRounds=0, pistolShield=0, kast=0, taken=0, flawless=0, aces=0)
    wuuid = {}                                      # kills by exact weapon
    level, card = 0, None
    wkills = {g: 0 for g in WEAPON_GROUPS}
    wbuys = {g: 0 for g in WEAPON_GROUPS}
    pistol_weapons = {}
    matches, points, plants = [], [], []
    for x in hist:
        d = _details(val, x["MatchID"])
        if not d:
            continue
        info = d["matchInfo"]
        me = next((p for p in d["players"] if p["subject"] == puuid), None)
        if not me:
            continue
        team_of = {p["subject"]: p["teamId"] for p in d["players"]}
        my_team = me["teamId"]
        level = level or me.get("accountLevel") or 0        # history is newest first
        card = card or me.get("playerCard")
        teams = {t["teamId"]: t for t in d.get("teams") or []}
        team_mode = len(teams) == 2
        queue = info.get("queueID") or ""
        half = HALF.get(queue, 12)
        st = me.get("stats") or {}
        rounds = d.get("roundResults") or []
        if queue == "deathmatch" or not team_mode:
            # free-for-all: listed, but kept out of every average (its score/rounds would skew them)
            kills = sorted(((p.get("stats") or {}).get("kills", 0) for p in d["players"]), reverse=True)
            matches.append({"id": x["MatchID"], "map": info.get("mapId"), "queue": queue, "start": info.get("gameStartMillis"),
                            "won": None, "agent": me.get("characterId"), "tier": me.get("competitiveTier", 0),
                            "k": st.get("kills", 0), "d": st.get("deaths", 0), "a": st.get("assists", 0),
                            "adr": None, "acs": None, "hs": None, "rounds": None, "rr": None, "score": None,
                            "place": kills.index(st.get("kills", 0)) + 1, "of": len(d["players"])})
            continue
        m = dict(k=st.get("kills", 0), d=st.get("deaths", 0), a=st.get("assists", 0), dmg=0, h=0, b=0, l=0,
                 kast=0, taken=0, rw=0, fk=0, c=[], multi={3: 0, 4: 0, 5: 0})
        for i, r in enumerate(rounds):
            side = "attack" if _attacker(i, half) == my_team else "defense"
            kills = []
            mine_eco = None
            for ps in r.get("playerStats") or []:
                if ps["subject"] == puuid:
                    mine_eco = ps.get("economy") or {}
                    for dm in ps.get("damage") or []:
                        m["dmg"] += dm.get("damage", 0)
                        m["h"] += dm.get("headshots", 0)
                        m["b"] += dm.get("bodyshots", 0)
                        m["l"] += dm.get("legshots", 0)
                for k in ps.get("kills") or []:
                    kills.append(k)
                for dm in ps.get("damage") or []:
                    if dm.get("receiver") == puuid:
                        m["taken"] += dm.get("damage", 0)
            kills.sort(key=lambda k: k.get("roundTime", k.get("timeSinceRoundStartMillis", 0)))
            t_of = lambda k: k.get("roundTime", k.get("timeSinceRoundStartMillis", 0))
            my_kills = [k for k in kills if k.get("killer") == puuid]
            if len(my_kills) >= 3:
                tot["multi"] += 1
                m["multi"][min(len(my_kills), 5)] += 1
                tot["aces"] += len(my_kills) >= 5
            m["kast"] += playstyle._kast(kills, puuid, team_of)
            won_round = r.get("winningTeam") == my_team
            m["rw"] += won_round
            tot["flawless"] += won_round and not any(team_of.get(k.get("victim")) == my_team for k in kills)
            for k in my_kills:
                fd_ = k.get("finishingDamage") or {}
                item_ = fd_.get("damageItem", "").lower()
                if fd_.get("damageType") == "Weapon" and item_:
                    wuuid[item_] = wuuid.get(item_, 0) + 1
            # first duel
            if kills:
                f = kills[0]
                if puuid in (f.get("killer"), f.get("victim")):
                    tot["firstDuels"] += 1
                    tot["fk" if f.get("killer") == puuid else "fd"] += 1
                    m["fk"] += f.get("killer") == puuid
                # position of this player at the first kill of the round
                for pl in f.get("playerLocations") or []:
                    if pl.get("subject") == puuid and pl.get("location"):
                        points.append({"map": info.get("mapId"), "side": side, "kind": "first", **pl["location"]})
                if f.get("victim") == puuid and f.get("victimLocation"):
                    points.append({"map": info.get("mapId"), "side": side, "kind": "first", **f["victimLocation"]})
            for k in kills:
                item = (k.get("finishingDamage") or {}).get("damageItem", "").lower()
                if k.get("killer") == puuid:
                    for g, ids in WEAPON_GROUPS.items():
                        if item in ids:
                            wkills[g] += 1
                    loc = next((pl["location"] for pl in k.get("playerLocations") or [] if pl.get("subject") == puuid), None)
                    if loc:
                        points.append({"map": info.get("mapId"), "side": side,
                                       "kind": "op" if item in WEAPON_GROUPS["Operator"] else "kill", **loc})
                    # trade kill: my victim had killed one of my teammates within 5 s before
                    if any(o.get("killer") == k.get("victim") and team_of.get(o.get("victim")) == my_team and o.get("victim") != puuid
                           and 0 <= t_of(k) - t_of(o) <= 5000 for o in kills):
                        tot["tradeKills"] += 1
                if k.get("victim") == puuid:
                    if k.get("victimLocation"):
                        points.append({"map": info.get("mapId"), "side": side, "kind": "death", **k["victimLocation"]})
                    if any(o.get("victim") == k.get("killer") and team_of.get(o.get("killer")) == my_team
                           and 0 <= t_of(o) - t_of(k) <= 5000 for o in kills):
                        tot["tradedDeaths"] += 1
            # clutch: at some point I'm the last one alive on my team with enemies alive
            if team_mode:
                alive_my = {s for s, t in team_of.items() if t == my_team}
                alive_en = {s for s, t in team_of.items() if t != my_team}
                for k in kills:
                    alive_my.discard(k.get("victim"))
                    alive_en.discard(k.get("victim"))
                    if alive_my == {puuid} and alive_en:
                        tot["clutchTries"] += 1
                        tot["clutchWins"] += r.get("winningTeam") == my_team
                        if r.get("winningTeam") == my_team:
                            m["c"].append(len(alive_en))
                        break
            if r.get("bombPlanter") == puuid:
                tot["plants"] += 1
                plants.append({"map": info.get("mapId"), "site": r.get("plantSite")})
            if r.get("bombDefuser") == puuid:
                tot["defuses"] += 1
            # economy: what was bought
            if mine_eco is not None and queue not in ("deathmatch", "spikerush", "hurm"):
                w = (mine_eco.get("weapon") or "").lower()
                tot["econRounds"] += 1
                for g, ids in WEAPON_GROUPS.items():
                    if w in ids:
                        wbuys[g] += 1
                if i in (0, half):
                    tot["pistolRounds"] += 1
                    pistol_weapons[w] = pistol_weapons.get(w, 0) + 1
                    if mine_eco.get("armor"):
                        tot["pistolShield"] += 1
        nr = max(1, len(rounds))
        tot["rounds"] += len(rounds)
        for key in ("k", "d", "a", "dmg", "h", "b", "l", "kast", "taken"):
            tot[key] += m[key]
        tot["score"] += st.get("score", 0)
        won = teams.get(my_team, {}).get("won") if team_mode else None
        if won is True:
            tot["wins"] += 1
        elif won is False:
            tot["losses"] += 1
        shots = m["h"] + m["b"] + m["l"]
        matches.append({
            "id": x["MatchID"], "map": info.get("mapId"), "queue": queue, "start": info.get("gameStartMillis"),
            "won": won, "agent": me.get("characterId"), "tier": me.get("competitiveTier", 0),
            "k": m["k"], "d": m["d"], "a": m["a"], "adr": round(m["dmg"] / nr), "acs": round(st.get("score", 0) / nr),
            "hs": round(100 * m["h"] / shots) if shots else 0, "rounds": len(rounds), "rr": comp.get(x["MatchID"]),
            "score": [teams.get(my_team, {}).get("roundsWon"),
                      next((t.get("roundsWon") for tid, t in teams.items() if tid != my_team), None)] if team_mode else None,
            "kast": round(100 * m["kast"] / nr), "dd": round((m["dmg"] - m["taken"]) / nr), "fk": m["fk"],
            "multi": m["multi"], "clutches": m["c"],
            "place": sorted((((p.get("stats") or {}).get("score", 0)) for p in d["players"]), reverse=True).index(st.get("score", 0)) + 1,
            "grade": playstyle.grade(100 * m["rw"] / nr, 100 * m["kast"] / nr, st.get("score", 0) / nr,
                                     (m["dmg"] - m["taken"]) / nr) if rounds else None,
        })
    R = max(1, tot["rounds"])
    shots = tot["h"] + tot["b"] + tot["l"]
    k = max(1, tot["k"])
    counted = sum(1 for mm in matches if mm.get("rounds"))
    out = {
        "puuid": puuid, "n": n, "total": total, "count": len(matches), "counted": counted, "matches": matches, "rr": rr_hist,
        "totals": {"k": tot["k"], "d": tot["d"], "a": tot["a"], "wins": tot["wins"], "losses": tot["losses"],
                   "rounds": tot["rounds"], "fk": tot["fk"], "multi": tot["multi"], "plants": tot["plants"], "defuses": tot["defuses"]},
        "flow": {"kd": round(tot["k"] / max(1, tot["d"]), 2), "kda": round((tot["k"] + tot["a"]) / max(1, tot["d"]), 2),
                 "hs": round(100 * tot["h"] / shots, 1) if shots else 0, "adr": round(tot["dmg"] / R), "acs": round(tot["score"] / R)},
        "style": {"firstDuel": round(100 * tot["firstDuels"] / R), "firstDuelWin": round(100 * tot["fk"] / max(1, tot["firstDuels"])),
                  "firstDeath": round(100 * tot["fd"] / R), "tradedDeath": round(100 * tot["tradedDeaths"] / max(1, tot["d"])),
                  "tradeKill": round(100 * tot["tradeKills"] / k), "clutchWins": tot["clutchWins"], "clutchTries": tot["clutchTries"],
                  "killsPerRound": round(tot["k"] / R, 2)},
        "weapons": [{"name": g, "kill": round(100 * wkills[g] / k), "buy": round(100 * wbuys[g] / max(1, tot["econRounds"])),
                     "buyRounds": wbuys[g]} for g in WEAPON_GROUPS if wkills[g] or wbuys[g]],
        "econRounds": tot["econRounds"],
        "pistol": {"rounds": tot["pistolRounds"], "shield": round(100 * tot["pistolShield"] / max(1, tot["pistolRounds"])),
                   "weapon": max(pistol_weapons, key=pistol_weapons.get) if pistol_weapons else None,
                   "weaponCount": max(pistol_weapons.values()) if pistol_weapons else 0},
        "points": points[:1500], "plants": plants,
        "level": level, "card": card, "queue": queue,
        "detail": {"kast": round(100 * tot["kast"] / R, 1), "dd": round((tot["dmg"] - tot["taken"]) / R),
                   "flawless": tot["flawless"], "aces": tot["aces"], "head": tot["h"], "body": tot["b"], "legs": tot["l"]},
        "arms": sorted(([w, c] for w, c in wuuid.items()), key=lambda x: -x[1])[:3],
        "grade": playstyle.grade(100 * tot["wins"] / max(1, counted), 100 * tot["kast"] / R, tot["score"] / R,
                                 (tot["dmg"] - tot["taken"]) / R) if counted else None,
    }
    return val.cache.put(("profile", puuid, n, queue), out)
