"""Chat translator: reads VALORANT chat through the Riot Client's local chat API (no proxy, read-only),
translates messages from other players that aren't in your language. Off by default: when on,
message text (never names) is sent to Google Translate."""
import collections
import json
import threading
import time
import urllib.parse

from common import HttpError, http, log

TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=%s&tl=%s&dt=t&q=%s"


def translate(text, target="ko", source="auto"):
    """-> (translated, detected_source_lang)"""
    url = TRANSLATE_URL % (urllib.parse.quote(source), urllib.parse.quote(target), urllib.parse.quote(text[:800]))
    data = http("GET", url, timeout=8)
    if isinstance(data, str):
        data = json.loads(data)
    out = "".join(part[0] for part in (data[0] or []) if part and part[0])
    return out, (data[2] if len(data) > 2 else source)


def chat_kind(cid):
    if "@ares-parties" in cid:
        return "party"
    if "@ares-pregame" in cid or "@ares-coregame" in cid:
        return "all" if "all" in cid.split("@")[0] else "team"
    return "dm"


class Translator(threading.Thread):
    daemon = True

    def __init__(self, val, config):
        super().__init__(name="chat-translator")
        self.val = val
        self.config = config
        self.seen = set()
        self.items = collections.deque(maxlen=40)
        self.version = 0
        self.started = time.time()

    def cfg(self):
        return self.config.data.get("translator") or {}

    def run(self):
        while True:
            try:
                if self.cfg().get("enabled"):
                    self.tick()
                    time.sleep(1.5)
                    continue
            except HttpError:
                pass
            except Exception as e:
                log("translator error", repr(e))
            time.sleep(3)

    def tick(self):
        me = self.val.puuid
        data = self.val.local_req("GET", "/chat/v6/messages") or {}
        target = self.cfg().get("target") or "ko"
        for m in data.get("messages", []):
            mid = m.get("id") or m.get("mid")
            if not mid or mid in self.seen:
                continue
            self.seen.add(mid)
            try:
                ts = int(m.get("time", 0)) / 1000
            except (TypeError, ValueError):
                ts = 0
            # only new messages from other players
            if m.get("puuid") == me or ts < self.started - 5 or not (m.get("body") or "").strip():
                continue
            kind = chat_kind(m.get("cid", ""))
            if kind == "dm" and not self.cfg().get("dm"):
                continue
            body = m["body"].strip()
            try:
                text, src = translate(body, target)
            except Exception as e:
                log("translate failed", repr(e))
                continue
            if not src or src.split("-")[0] == target.split("-")[0] or text.strip().lower() == body.lower():
                continue
            self.items.appendleft({"t": ts or time.time(), "from": m.get("game_name") or "", "kind": kind,
                                   "src": src, "orig": body, "text": text})
            self.version += 1

    def recent(self):
        return {"version": self.version, "items": list(self.items)}
