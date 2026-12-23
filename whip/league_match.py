"""League of Legends post-game analysis from the League client's own match history (LCU)."""
import json
import os

from common import DATA_DIR, HttpError, log

POS = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "MID": "middle", "BOTTOM": "bottom", "UTILITY": "utility",
       "SUPPORT": "utility", "NONE": "", "": ""}
QUEUES = {420: "솔로 랭크", 440: "자유 랭크", 400: "일반", 430: "일반", 450: "칼바람", 490: "빠른 대전", 1700: "아레나",
          1900: "U.R.F.", 900: "U.R.F.", 0: "사용자 설정"}


def last_game_id(lol):
    j = lol.req("GET", "/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=19") or {}   # 20: the client caches the first range asked
    games = ((j.get("games") or {}).get("games")) or []
    return games[0]["gameId"] if games else None


def analyze(lol, game_id):
    hit = lol.cache.get(("lolmatch", game_id), 86400)
    if hit:
        return hit
    g = lol.req("GET", "/lol-match-history/v1/games/%s" % game_id)
    try:
        tl = lol.req("GET", "/lol-match-history/v1/game-timelines/%s" % game_id) or {}
    except HttpError:
        tl = {}
    me_puuid = (lol.me() or {}).get("puuid")
    idents = {i["participantId"]: (i.get("player") or {}) for i in g.get("participantIdentities") or []}
    dur_min = max(1, (g.get("gameDuration") or 0) / 60)
    parts = []
    me_pid = None
    for p in g.get("participants") or []:
        pl = idents.get(p["participantId"], {})
        st = p.get("stats") or {}
        tl_role = (p.get("timeline") or {}).get("lane") or ""
        pos = POS.get((p.get("timeline") or {}).get("role") == "DUO_SUPPORT" and "UTILITY" or tl_role, "")
        name = "%s#%s" % (pl.get("gameName"), pl.get("tagLine")) if pl.get("gameName") else pl.get("summonerName", "")
        if pl.get("puuid") == me_puuid:
            me_pid = p["participantId"]
        parts.append({
            "pid": p["participantId"], "team": p.get("teamId"), "puuid": pl.get("puuid"), "name": name,
            "champ": p.get("championId"), "level": st.get("champLevel"), "pos": pos,
            "spells": [p.get("spell1Id"), p.get("spell2Id")], "rune": st.get("perk0"),
            "k": st.get("kills", 0), "d": st.get("deaths", 0), "a": st.get("assists", 0),
            "cs": st.get("totalMinionsKilled", 0) + st.get("neutralMinionsKilled", 0),
            "gold": st.get("goldEarned", 0), "dmg": st.get("totalDamageDealtToChampions", 0),
            "taken": st.get("totalDamageTaken", 0), "vision": st.get("visionScore", 0),
            "items": [st.get("item%d" % i, 0) for i in range(7)], "win": bool(st.get("win")),
            "multi": st.get("largestMultiKill", 0), "firstBlood": bool(st.get("firstBloodKill")),
        })
    teams = {t["teamId"]: t for t in g.get("teams") or []}
    team_kills = {}
    team_dmg = {}
    for p in parts:
        team_kills[p["team"]] = team_kills.get(p["team"], 0) + p["k"]
        team_dmg[p["team"]] = team_dmg.get(p["team"], 0) + p["dmg"]
    # performance score vs lobby: KDA, kill participation, damage, gold, CS, vision (supports: vision/KP weigh more)
    for p in parts:
        kp = (p["k"] + p["a"]) / max(1, team_kills.get(p["team"], 0))
        p["kp"] = round(100 * kp)
        p["kda"] = round((p["k"] + p["a"]) / max(1, p["d"]), 2)
        p["dmgShare"] = round(100 * p["dmg"] / max(1, team_dmg.get(p["team"], 0)))
    avg = {k: sum(p[k] for p in parts) / max(1, len(parts)) for k in ("kda", "kp", "dmg", "gold", "cs", "vision")}
    for p in parts:
        sup = p["pos"] == "utility"
        w = {"kda": 1.2, "kp": 1.4 if sup else 1, "dmg": .6 if sup else 1.2, "gold": .8, "cs": .3 if sup else 1, "vision": 1.4 if sup else .5}
        score = sum(w[k] * (p[k] / avg[k] if avg[k] else 1) for k in w) / sum(w.values())
        p["vsLobby"] = round(100 * (score - 1))
    for i, p in enumerate(sorted(parts, key=lambda x: -x["vsLobby"])):
        p["place"] = i + 1
    for tid in teams:
        best = max((p for p in parts if p["team"] == tid), key=lambda x: x["vsLobby"], default=None)
        if best:
            best["teamMvp"] = True
    top = min(parts, key=lambda x: x["place"])
    top["matchMvp"] = True
    me = next((p for p in parts if p["pid"] == me_pid), parts[0] if parts else {})
    my_team = me.get("team")
    other = next((t for t in teams if t != my_team), None)

    # objectives
    def obj(t):
        t = teams.get(t) or {}
        return {"tower": t.get("towerKills", 0), "dragon": t.get("dragonKills", 0), "baron": t.get("baronKills", 0),
                "herald": t.get("riftHeraldKills", 0), "grubs": t.get("hordeKills", 0), "inhib": t.get("inhibitorKills", 0)}

    # timeline: gold difference per minute + my state + events
    frames = tl.get("frames") or []
    my_ids = {p["pid"] for p in parts if p["team"] == my_team}
    minutes = []
    k = d = a = 0
    for i, f in enumerate(frames):
        pf = f.get("participantFrames") or {}
        gold_me = sum((pf.get(str(pid)) or {}).get("totalGold", 0) for pid in my_ids)
        gold_them = sum((v or {}).get("totalGold", 0) for key, v in pf.items() if int(key) not in my_ids)
        mine = pf.get(str(me_pid)) or {}
        events = []
        for e in f.get("events") or []:
            t = e.get("type")
            if t == "CHAMPION_KILL":
                if e.get("killerId") == me_pid:
                    k += 1
                    events.append("kill")
                elif e.get("victimId") == me_pid:
                    d += 1
                    events.append("death")
                elif me_pid in (e.get("assistingParticipantIds") or []):
                    a += 1
                    events.append("assist")
            elif t == "ELITE_MONSTER_KILL":
                ours = e.get("killerId") in my_ids
                events.append(("our_" if ours else "their_") + (e.get("monsterType") or "monster").lower())
            elif t == "BUILDING_KILL":
                ours = e.get("killerId") in my_ids or (e.get("teamId") and e.get("teamId") != my_team)
                events.append(("our_" if ours else "their_") + "tower")
        minutes.append({"m": i, "diff": gold_me - gold_them, "gold": mine.get("totalGold", 0),
                        "cs": mine.get("minionsKilled", 0) + mine.get("jungleMinionsKilled", 0),
                        "level": mine.get("level", 1), "kda": [k, d, a], "events": events})

    highlights = []
    if me.get("matchMvp"):
        highlights.append({"kind": "mvp", "text": "매치 MVP"})
    elif me.get("teamMvp"):
        highlights.append({"kind": "mvp", "text": "팀 MVP"})
    if me.get("multi", 0) >= 3:
        highlights.append({"kind": "ace", "text": {3: "트리플 킬", 4: "쿼드라 킬", 5: "펜타 킬"}.get(min(me["multi"], 5))})
    if me.get("firstBlood"):
        highlights.append({"kind": "fk", "text": "퍼스트 블러드"})

    out = {"gameId": game_id, "queue": QUEUES.get(g.get("queueId"), g.get("gameMode", "")), "map": "Summoner's Rift" if g.get("mapId") == 11 else
           "칼바람 나락" if g.get("mapId") == 12 else g.get("gameMode", ""), "start": g.get("gameCreation"),
           "duration": g.get("gameDuration"), "me": me_pid, "myTeam": my_team, "won": me.get("win"),
           "score": [team_kills.get(my_team, 0), team_kills.get(other, 0)], "players": parts,
           "objectives": {"ours": obj(my_team), "theirs": obj(other)}, "minutes": minutes, "highlights": highlights,
           "perMin": {"dmg": round(me.get("dmg", 0) / dur_min), "gold": round(me.get("gold", 0) / dur_min),
                      "cs": round(me.get("cs", 0) / dur_min, 1)}}
    for p in parts:
        p["rank"] = lol.rank(p["puuid"]) if p.get("puuid") else {}
    return lol.cache.put(("lolmatch", game_id), out)


# ---- Riot's own end-of-game grade (S, A+, B-, ...). The client only offers it for your last game while its
# end-of-game screen is up, so it is saved to disk the moment it shows.
GRADES = os.path.join(DATA_DIR, "lol_grades.json")


def _load_grades():
    try:
        with open(GRADES, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def capture_grade(lol):
    """Save the grade of the game that just ended (call while the end-of-game screen is up)."""
    if lol.cache.get("grade-poll", 4):
        return
    lol.cache.put("grade-poll", True)
    try:
        u = lol.req("GET", "/lol-end-of-game/v1/champion-mastery-updates") or {}
    except HttpError:
        return
    gid, grade = u.get("gameId"), u.get("grade")
    if not gid or not grade:
        return
    d = _load_grades()
    if d.get(str(gid)) != grade:
        d[str(gid)] = grade
        if len(d) > 200:
            for k in sorted(d)[:len(d) - 200]:
                d.pop(k, None)
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(GRADES, "w", encoding="utf-8") as f:
                json.dump(d, f)
        except OSError as e:
            log("lol grade save failed", repr(e))


def riot_grade(lol, game_id):
    capture_grade(lol)
    return _load_grades().get(str(game_id))
