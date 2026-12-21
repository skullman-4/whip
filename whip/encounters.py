"""Rematch memory: who was in my past matches (as teammate or opponent), kept on disk.

Per game ("val" / "lol") a record per match id: {"t": start time (ms), "me": my team id, "p": {puuid: team id}}.
The match list is filled in the background from my own match history; counts are computed on demand.
"""
import json
import os
import threading
import time

from common import DATA_DIR, log

PATH = os.path.join(DATA_DIR, "encounters.json")
MAX_PER_GAME = 400

_lock = threading.Lock()
_data = None


def _load():
    global _data
    if _data is None:
        try:
            with open(PATH, encoding="utf-8") as f:
                _data = json.load(f)
        except Exception:
            _data = {}
    return _data


def known(game, mid):
    with _lock:
        return str(mid) in _load().get(game, {})


def add(game, mid, start, my_team, players):
    """players: {puuid: team id} (everyone in the match, me included)."""
    with _lock:
        d = _load().setdefault(game, {})
        d[str(mid)] = {"t": start or 0, "me": my_team, "p": players}
        if len(d) > MAX_PER_GAME:
            for k in sorted(d, key=lambda k: d[k].get("t", 0))[:len(d) - MAX_PER_GAME]:
                d.pop(k, None)
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            tmp = PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_data, f)
            os.replace(tmp, PATH)
        except OSError as e:
            log("encounters save failed", repr(e))


def stats(game, puuids, me, skip=None):
    """{puuid: {"with": n, "against": n, "last": ms}} for puuids met before (never me, never `skip` match)."""
    want = {p for p in puuids if p and p != me}
    out = {}
    with _lock:
        for mid, rec in _load().get(game, {}).items():
            if skip and mid == str(skip):
                continue
            mine, pl = rec.get("me"), rec.get("p") or {}
            for p in want:
                if p in pl:
                    s = out.setdefault(p, {"with": 0, "against": 0, "last": 0})
                    s["with" if pl[p] == mine else "against"] += 1
                    s["last"] = max(s["last"], rec.get("t", 0))
    return out
