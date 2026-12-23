"""Matchup builds from OP.GG's public MCP API (https://mcp-api.op.gg/mcp, tool lol_get_lane_matchup_guide).
Only champion names and positions are sent - nothing about the user."""
import json
import re
import threading
import urllib.request

from common import APP_NAME, APP_VERSION, TTLCache, http, log

MCP_URL = "https://mcp-api.op.gg/mcp"
POS = {"top": "top", "jungle": "jungle", "middle": "mid", "mid": "mid", "bottom": "adc", "adc": "adc", "utility": "support",
       "support": "support"}
_cache = TTLCache()
_names = {}             # champion id -> English display name
_names_lock = threading.Lock()


def _mcp(tool, args):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}
    req = urllib.request.Request(MCP_URL, data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
        "User-Agent": "%s/%s" % (APP_NAME, APP_VERSION)})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode("utf-8")
    m = re.search(r"\{.*\}", raw, re.S)                 # plain JSON or an SSE "data:" line
    d = json.loads(m.group(0))
    if d.get("error"):
        raise ValueError(d["error"].get("message", "op.gg error"))
    text = d["result"]["content"][0]["text"]
    return json.loads(text)


def _mcp_text(tool, args):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}
    req = urllib.request.Request(MCP_URL, data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
        "User-Agent": "%s/%s" % (APP_NAME, APP_VERSION)})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode("utf-8")
    d = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
    if d.get("error"):
        raise ValueError(d["error"].get("message", "op.gg error"))
    return d["result"]["content"][0]["text"]


def _english_names():
    with _names_lock:
        if not _names:
            data = http("GET", "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/en_gb/v1/champion-summary.json")
            for c in data:
                if c.get("id", -1) > 0:
                    _names[c["id"]] = c["name"]
    return _names


def _variants(champ_id):
    name = _english_names().get(int(champ_id), "")
    base = re.sub(r"[^A-Za-z ]", "", name.replace("&", " ")).strip().upper()
    out = [base.replace(" ", "_"), base.replace(" ", ""), base.split(" ")[0]]
    return [v for i, v in enumerate(out) if v and v not in out[:i]]


def matchup(my_id, opp_id, position, lang="ko_KR"):
    pos = POS.get(position or "", "")
    if not pos:
        raise ValueError("position unknown")
    key = (int(my_id), int(opp_id), pos)
    hit = _cache.get(key, 6 * 3600)
    if hit:
        return hit
    last = None
    for me in _variants(my_id):
        for opp in _variants(opp_id):
            try:
                j = _mcp("lol_get_lane_matchup_guide", {"my_champion": me, "opponent_champion": opp, "position": pos,
                                                         "lang": lang, "client_app": "%s %s" % (APP_NAME, APP_VERSION)})
                return _cache.put(key, _shape(j, int(opp_id)))
            except ValueError as e:
                last = e
    raise ValueError("op.gg: %s" % last)


# ---- build against "everyone": OP.GG's champion analysis answers in a compact ClassName(args) text, not JSON
_TOKEN = re.compile(r'\s*(?:("(?:[^"\\]|\\.)*")|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|([A-Za-z_]\w*)|([()\[\],]))')


def _parse_compact(text):
    schema = {m.group(1): [f.strip() for f in m.group(2).split(",")]
              for m in re.finditer(r"^class (\w+): ([\w, ]+)$", text, re.M)}
    body = text[re.search(r"^\w+\(", text, re.M).start():]
    toks = [(m.lastindex, m.group(m.lastindex)) for m in _TOKEN.finditer(body)]
    pos = 0

    def value():
        nonlocal pos
        kind, tok = toks[pos]
        pos += 1
        if kind == 1:
            return json.loads(tok)
        if kind == 2:
            return float(tok) if re.search(r"[.eE]", tok) else int(tok)
        if kind == 3:
            if pos < len(toks) and toks[pos][1] == "(":
                pos += 1
                args = items(")")
                return dict(zip(schema.get(tok, []), args)) if tok in schema else args
            return {"true": True, "false": False}.get(tok)
        if tok == "[":
            return items("]")
        raise ValueError("unexpected " + tok)

    def items(close):
        nonlocal pos
        out = []
        while toks[pos][1] != close:
            out.append(value())
            if toks[pos][1] == ",":
                pos += 1
        pos += 1
        return out
    return value()


def overall(my_id, position, lang="ko_KR"):
    """Most common build for a champion in a lane, against nobody in particular. Shaped like matchup()."""
    pos = POS.get(position or "", "")
    if not pos:
        raise ValueError("position unknown")
    key = ("all", int(my_id), pos)
    hit = _cache.get(key, 6 * 3600)
    if hit:
        return hit
    last = None
    for me in _variants(my_id):
        try:
            text = _mcp_text("lol_get_champion_analysis", {"game_mode": "ranked", "champion": me, "position": pos,
                                                          "lang": lang, "client_app": "%s %s" % (APP_NAME, APP_VERSION)})
            top = _parse_compact(text)
            d = top["data"]
            one = lambda v: [v] if isinstance(v, dict) and v else []
            late = [(v[0] if isinstance(v, list) and v else None) for v in (d.get("fourth_items"), d.get("fifth_items"), d.get("sixth_items"))]
            j = {"my_champion": top.get("champion"), "position": top.get("position"), "data": {
                "runes": one(d.get("runes")), "summoner_spells": one(d.get("summoner_spells")), "skills": one(d.get("skills")),
                "skill_masteries": one(d.get("skill_masteries")), "core_items": one(d.get("core_items")),
                "boots": one(d.get("boots")), "starter_items": one(d.get("starter_items")),
                "last_items": [x for x in late if x]}}
            if not j["data"]["runes"]:
                raise ValueError("no build data")
            out = _shape(j, 0)
            out["overall"] = True
            out["opponent"] = "전체"
            return _cache.put(key, out)
        except (ValueError, KeyError, IndexError, TypeError) as e:
            last = e
    raise ValueError("op.gg: %s" % last)


_ANALYSIS = TTLCache()


def _analysis(my_id, pos):
    """OP.GG's champion analysis (parsed, cached): items by stage, skill orders, counters, tier."""
    key = (int(my_id), pos)
    hit = _ANALYSIS.get(key, 6 * 3600)
    if hit:
        return hit
    last = None
    for me in _variants(my_id):
        try:
            text = _mcp_text("lol_get_champion_analysis", {"game_mode": "ranked", "champion": me, "position": pos,
                                                          "lang": "ko_KR", "client_app": "%s %s" % (APP_NAME, APP_VERSION)})
            return _ANALYSIS.put(key, _parse_compact(text))
        except (ValueError, KeyError, IndexError, TypeError) as e:
            last = e
    raise ValueError("op.gg: %s" % last)


def extra(my_id, position):
    """The details OP.GG's champion page shows besides the build itself."""
    pos = POS.get(position or "", "")
    if not pos:
        return None
    top = _analysis(my_id, pos)
    d = top.get("data") or {}
    rate = lambda w, p: round(100 * w / max(1, p), 1)
    item = lambda x: {"ids": x.get("ids") or [], "win": rate(x.get("win", 0), x.get("play", 0)), "play": x.get("play", 0),
                      "pick": round(100 * (x.get("pick_rate") or 0), 1)}
    stage = lambda v: [item(x) for x in (v or []) if isinstance(x, dict) and x.get("ids")][:3]
    counters = lambda v: [{"champ": c.get("champion_id"), "name": c.get("champion_name"), "win": round(100 * (c.get("my_win_rate") or 0), 1),
                           "play": c.get("play", 0)} for c in (v or []) if isinstance(c, dict)][:8]
    summ = (d.get("summary") or {})
    mine = next((p for p in summ.get("positions") or [] if str(p.get("name", "")).lower() == pos
                 or (pos == "mid" and str(p.get("name", "")).lower() == "middle")), None) or {}
    st = mine.get("stats") or summ.get("average_stats") or {}
    td = st.get("tier_data") or {}
    sk = d.get("skills") or {}
    return {
        "tier": td.get("tier"), "rank": td.get("rank"), "win": round(100 * (st.get("win_rate") or 0), 1),
        "pick": round(100 * (st.get("pick_rate") or 0), 1), "ban": round(100 * (st.get("ban_rate") or 0), 1),
        "kda": st.get("kda"), "play": st.get("play"),
        "skillOrder": sk.get("order") or [], "skillPlay": sk.get("play", 0), "skillWin": rate(sk.get("win", 0), sk.get("play", 0)),
        "core": item(d.get("core_items") or {}) if (d.get("core_items") or {}).get("ids") else None,
        "item4": stage(d.get("fourth_items")), "item5": stage(d.get("fifth_items")), "item6": stage(d.get("sixth_items")),
        "strong": counters(d.get("strong_counters")), "weak": counters(d.get("weak_counters")),
    }


def _best(rows, by):
    rows = [r for r in rows or [] if r.get("play", 0) >= 20] or list(rows or [])
    if not rows:
        return None
    if by == "win":
        return max(rows, key=lambda r: (r.get("win", 0) / max(1, r.get("play", 1)), r.get("play", 0)))
    return max(rows, key=lambda r: r.get("play", 0))


def _shape(j, opp_id):
    d = j.get("data") or {}
    vs = next((c for c in d.get("counters") or [] if c.get("champion_id") == opp_id), None)

    def build(by):
        rune = _best(d.get("runes"), by) or {}
        spells = _best(d.get("summoner_spells"), by) or {}
        skill = _best(d.get("skills"), by) or {}
        core = _best(d.get("core_items"), by) or {}
        boots = _best(d.get("boots"), by) or {}
        start = _best(d.get("starter_items"), by) or {}
        played = rune.get("play", 0)
        return {
            "rune": {"primary": rune.get("primary_page_id"), "primaryIds": rune.get("primary_rune_ids") or [],
                     "secondary": rune.get("secondary_page_id"), "secondaryIds": rune.get("secondary_rune_ids") or [],
                     "shards": rune.get("stat_mod_ids") or [], "primaryName": rune.get("primary_page_name"),
                     "secondaryName": rune.get("secondary_page_name"), "names": (rune.get("primary_rune_names") or [])[:1]},
            "spells": spells.get("ids") or [], "spellNames": spells.get("ids_names") or [],
            "skills": skill.get("order") or [], "mastery": ((_best(d.get("skill_masteries"), by) or {}).get("ids")) or [],
            "start": start.get("ids") or [], "boots": boots.get("ids") or [], "core": core.get("ids") or [],
            "situational": [x["ids"][0] for x in (d.get("last_items") or [])[:6] if x.get("ids")],
            "win": round(100 * rune.get("win", 0) / max(1, played), 1), "play": played,
        }
    return {"me": j.get("my_champion"), "opponent": j.get("opponent_champion"), "position": j.get("position"),
            "vs": {"win": round(100 * vs["win"] / max(1, vs["play"]), 1), "play": vs["play"]} if vs else None,
            "tip": d.get("opponent_champion_tip"), "style": d.get("recommended_play_style"),
            "laneAdvantage": d.get("lane_advantage_champion"),
            "popular": build("play"), "best": build("win"), "source": "OP.GG"}
