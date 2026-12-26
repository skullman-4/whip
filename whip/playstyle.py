"""Play-style tags for any player, from their last matches (shown on live cards, lobby cards and profiles).

Everything comes from Riot's match details: first duels, trades, clutches, weapon buys, and where the player was when
the first kill of a round happened (compared with site positions learned from every plant seen so far).
"""
import json
import math
import os
import threading

from common import DATA_DIR, HttpError, log
from player_profile import HALF, WEAPON_GROUPS, _attacker

N = 9
SITES_PATH = os.path.join(DATA_DIR, "sites.json")
_lock = threading.Lock()
_sites = None
LURK_DIST = 4500          # map units to the nearest teammate
WEAPON_TAG = {"Operator": ("OP 의존", 35), "Shotguns": ("SHOTGUN 의존", 25), "Odin/Ares": ("ODIN 의존", 25),
              "Outlaw": ("OUTLAW 의존", 35), "Marshal": ("MARSHAL 의존", 35)}


# ---------------------------------------------------------------- learned site centres
def _load_sites():
    global _sites
    if _sites is None:
        try:
            with open(SITES_PATH, encoding="utf-8") as f:
                _sites = json.load(f)
        except Exception:
            _sites = {}
    return _sites


def _learn(match_id, map_id, plants):
    """plants: [(site, x, y)] of one match. Each match is counted once."""
    with _lock:
        s = _load_sites()
        seen = s.setdefault("_seen", [])
        if match_id in seen or not map_id:
            return
        seen.append(match_id)
        del seen[:-300]
        m = s.setdefault(map_id, {})
        for site, x, y in plants:
            c = m.setdefault(site, [x, y, 0])
            n = min(c[2], 60)
            c[0] = (c[0] * n + x) / (n + 1)
            c[1] = (c[1] * n + y) / (n + 1)
            c[2] += 1
        try:
            with open(SITES_PATH, "w", encoding="utf-8") as f:
                json.dump(s, f)
        except OSError:
            pass


def _zones(map_id):
    with _lock:
        m = dict(_load_sites().get(map_id) or {})
    pts = {k: (v[0], v[1]) for k, v in m.items() if isinstance(v, list) and v[2] >= 3 and k in ("A", "B", "C")}
    if len(pts) < 2:
        return None
    names = sorted(pts)
    far = max(math.dist(pts[a], pts[b]) for a in names for b in names)
    if len(names) == 2:
        a, b = pts[names[0]], pts[names[1]]
        pts["MID"] = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return pts, far


def _zone(zones, loc):
    pts, far = zones
    best = min(pts, key=lambda k: math.dist(pts[k], (loc["x"], loc["y"])))
    return best if math.dist(pts[best], (loc["x"], loc["y"])) <= 0.8 * far else None


# ---------------------------------------------------------------- Whip grade
# The same four inputs Tracker Network names for its VALORANT score (win %, KAST, ACS, damage delta per round), each
# worth 250 points. Their weights and cut-offs are not published, so these ranges are ours: an average player lands
# near 500. Each range is (value worth 0, value worth 250).
SCORE_RANGE = {"win": (30, 70), "kast": (55, 85), "acs": (100, 340), "dd": (-60, 60)}
GRADES = ((750, "S"), (600, "A"), (450, "B"), (300, "C"), (0, "D"))


def grade(win, kast, acs, dd):
    vals = {"win": win, "kast": kast, "acs": acs, "dd": dd}
    value = round(sum(250 * min(1.0, max(0.0, (vals[k] - lo) / (hi - lo))) for k, (lo, hi) in SCORE_RANGE.items()))
    return {"value": value, "grade": next(g for need, g in GRADES if value >= need),
            "win": round(win), "kast": round(kast), "acs": round(acs), "dd": round(dd)}


def _kast(kills, puuid, team_of):
    """Kill, assist, survived or traded in this round."""
    if any(k.get("killer") == puuid or puuid in (k.get("assistants") or []) for k in kills):
        return True
    death = next((k for k in kills if k.get("victim") == puuid), None)
    if not death:
        return True
    return any(k.get("victim") == death.get("killer") and team_of.get(k.get("killer")) == team_of.get(puuid)
               and 0 <= _t(k) - _t(death) <= 5000 for k in kills)


# ---------------------------------------------------------------- analysis
def _t(k):
    return k.get("roundTime", k.get("timeSinceRoundStartMillis", 0))


def analyse(val, puuid, queue=None):
    ck = ("style", puuid, queue)
    hit = val.cache.get(ck, 600)
    if hit:
        return hit
    qs = ("&queue=" + queue) if isinstance(queue, str) and queue.replace("_", "").isalnum() else ""
    hist = val.req("GET", "pd", "/match-history/v1/history/%s?startIndex=0&endIndex=%d%s" % (puuid, N, qs)).get("History") or []
    docs = []
    for x in hist:
        try:
            docs.append((x["MatchID"], val.match_details(x["MatchID"])))
        except HttpError:
            continue
    # learn site positions first so this player's own rounds can use them
    for mid, d in docs:
        plants = [(r["plantSite"], r["plantLocation"]["x"], r["plantLocation"]["y"]) for r in d.get("roundResults") or []
                  if r.get("plantSite") in ("A", "B", "C") and isinstance(r.get("plantLocation"), dict)
                  and "x" in r["plantLocation"] and "y" in r["plantLocation"]]
        _learn(mid, (d.get("matchInfo") or {}).get("mapId"), plants)

    t = dict(rounds=0, fd_part=0, fd_win=0, kills=0, tradek=0, c_try=0, c_win=0, buy=0, matches=0,
             won=0, score=0, kast=0, dealt=0, taken=0)
    wk = {g: 0 for g in WEAPON_GROUPS}
    wb = {g: 0 for g in WEAPON_GROUPS}
    pos = {}                                   # map -> {"attack"/"defense": [zone, ...]}
    lurk_n = lurk_far = 0
    for mid, d in docs:
        info = d.get("matchInfo") or {}
        me = next((p for p in d.get("players") or [] if p["subject"] == puuid), None)
        teams = d.get("teams") or []
        queue_id = info.get("queueID") or ""
        if not me or len(teams) != 2 or queue_id in ("deathmatch", "ggteam", "hurm"):
            continue
        rounds = d.get("roundResults") or []
        if not rounds:
            continue
        t["matches"] += 1
        half = HALF.get(queue_id, 12)
        team_of = {p["subject"]: p["teamId"] for p in d["players"]}
        mine = me["teamId"]
        t["won"] += any(tm.get("teamId") == mine and tm.get("won") for tm in teams)
        t["score"] += (me.get("stats") or {}).get("score", 0)
        map_id = info.get("mapId")
        zones = _zones(map_id)
        for i, r in enumerate(rounds):
            t["rounds"] += 1
            side = "attack" if _attacker(i, half) == mine else "defense"
            kills = sorted((k for ps in r.get("playerStats") or [] for k in ps.get("kills") or []), key=_t)
            t["kast"] += _kast(kills, puuid, team_of)
            for ps in r.get("playerStats") or []:
                for dm in ps.get("damage") or []:
                    if ps["subject"] == puuid:
                        t["dealt"] += dm.get("damage", 0)
                    if dm.get("receiver") == puuid:
                        t["taken"] += dm.get("damage", 0)
            eco = next((ps.get("economy") or {} for ps in r.get("playerStats") or [] if ps["subject"] == puuid), None)
            if eco is not None and queue_id not in ("spikerush",):
                w = (eco.get("weapon") or "").lower()
                t["buy"] += 1
                for g, ids in WEAPON_GROUPS.items():
                    if w in ids:
                        wb[g] += 1
            if kills:
                f = kills[0]
                if puuid in (f.get("killer"), f.get("victim")):
                    t["fd_part"] += 1
                    t["fd_win"] += f.get("killer") == puuid
            for k in kills:
                if k.get("killer") == puuid:
                    t["kills"] += 1
                    item = (k.get("finishingDamage") or {}).get("damageItem", "").lower()
                    for g, ids in WEAPON_GROUPS.items():
                        if item in ids:
                            wk[g] += 1
                    if any(o.get("killer") == k.get("victim") and team_of.get(o.get("victim")) == mine and o.get("victim") != puuid
                           and 0 <= _t(k) - _t(o) <= 5000 for o in kills):
                        t["tradek"] += 1
            alive_my = {s for s, tm in team_of.items() if tm == mine}
            alive_en = {s for s, tm in team_of.items() if tm != mine}
            for k in kills:
                alive_my.discard(k.get("victim"))
                alive_en.discard(k.get("victim"))
                if alive_my == {puuid} and alive_en:
                    t["c_try"] += 1
                    t["c_win"] += r.get("winningTeam") == mine
                    break
            # where was the player at their first kill/death of the round?
            ev = next((k for k in kills if puuid in (k.get("killer"), k.get("victim"))), None)
            if ev:
                locs = {pl.get("subject"): pl.get("location") for pl in ev.get("playerLocations") or []}
                loc = locs.get(puuid) or (ev.get("victimLocation") if ev.get("victim") == puuid else None)
                if loc and "x" in loc and "y" in loc:
                    if zones and map_id:
                        z = _zone(zones, loc)
                        if z:
                            pos.setdefault(map_id, {"attack": [], "defense": []})[side].append(z)
                    if side == "attack":
                        mates = [math.dist((l["x"], l["y"]), (loc["x"], loc["y"])) for s, l in locs.items()
                                 if l and s != puuid and team_of.get(s) == mine and "x" in l and "y" in l]
                        if mates:
                            lurk_n += 1
                            lurk_far += min(mates) > LURK_DIST
    return val.cache.put(ck, _tags(t, wk, wb, pos, lurk_n, lurk_far))


def _tags(t, wk, wb, pos, lurk_n, lurk_far):
    n, R = t["matches"], t["rounds"]
    out = {"matches": n, "tags": []}
    if n < 3 or R < 30:
        return out
    out["score"] = grade(100 * t["won"] / n, 100 * t["kast"] / R, t["score"] / R, (t["dealt"] - t["taken"]) / R)
    tags = out["tags"]
    head = "최근 %d경기 플레이 스타일:" % n
    out["head"] = head

    # positions on the most-played map
    best = max(pos.items(), key=lambda kv: len(kv[1]["attack"]) + len(kv[1]["defense"]), default=None)
    if best:
        map_id, sides = best
        name = map_id.rsplit("/", 1)[-1]
        out["mapId"] = map_id
        for side, key in (("defense", "수비"), ("attack", "공격")):
            zs = sides[side]
            if len(zs) < 6:
                continue
            top = max(set(zs), key=zs.count)
            share = round(100 * zs.count(top) / len(zs))
            if side == "defense" and share >= 60:
                if top == "MID":
                    tags.append({"id": "mid", "label": "미드 담당", "tone": "pos", "map": map_id,
                                 "tip": "{map}에서 주로 Mid 수비 (%d라운드 중 %d%%)" % (len(zs), share)})
                else:
                    tags.append({"id": "anchor", "label": "%s 앵커" % top, "tone": "pos", "map": map_id,
                                 "tip": "{map}에서 주로 %s 수비 (%d라운드 중 %d%%)" % (top, len(zs), share)})
            elif side == "attack" and share >= 50:
                lab = "MID" if top == "MID" else top
                tags.append({"id": "atk", "label": "%s 공격" % lab, "tone": "pos", "map": map_id,
                             "tip": "{map} 공격 시 주로 %s 방향 (%d라운드 중 %d%%)" % (lab, len(zs), share)})

    part = round(100 * t["fd_part"] / R)
    win = round(100 * t["fd_win"] / max(1, t["fd_part"]))
    if part >= 25 and win >= 50:
        tags.append({"id": "entry", "label": "엔트리", "tone": "good",
                     "tip": "%d%%의 라운드에서 첫 교전에 참여, 그중 %d%% 승리" % (part, win)})
    elif part >= 25 and win <= 40:
        tags.append({"id": "firstdeath", "label": "먼저 죽음", "tone": "bad",
                     "tip": "%d%%의 라운드에서 첫 교전에 참여하지만 %d%%만 승리" % (part, win)})
    elif part <= 13:
        tags.append({"id": "passive", "label": "소극적", "tone": "bad",
                     "tip": "첫 교전 참여 %d%%뿐 (평균: 20%%)" % part})
    if t["kills"] >= 10 and 100 * t["tradek"] / t["kills"] >= 30:
        tags.append({"id": "trader", "label": "트레이더", "tone": "good",
                     "tip": "킬의 %d%%가 방금 죽은 팀원의 복수" % round(100 * t["tradek"] / t["kills"])})
    if t["c_try"] >= 5 and t["c_win"] / t["c_try"] >= 0.5:
        tags.append({"id": "clutch", "label": "클러치", "tone": "good",
                     "tip": "팀의 마지막 생존자로 %d라운드 중 %d라운드 승리" % (t["c_try"], t["c_win"])})
    if lurk_n >= 8 and lurk_far / lurk_n >= 0.35:
        tags.append({"id": "lurk", "label": "러커", "tone": "neutral",
                     "tip": "공격 라운드의 %d%%에서 팀과 멀리 떨어짐 (%d라운드 중)" % (round(100 * lurk_far / lurk_n), lurk_n)})
    k = max(1, t["kills"])
    for g, (label, need) in WEAPON_TAG.items():
        buy = round(100 * wb[g] / max(1, t["buy"]))
        if buy >= need and wb[g] >= 8:
            tags.append({"id": "w_" + g, "label": label, "tone": "weapon",
                         "tip": "구매 단계가 있는 최근 %d경기의 무기 의존도: %s: 킬의 %d%%, 라운드의 %d%%에서 구매"
                         % (n, g, round(100 * wk[g] / k), buy)})
    return out
