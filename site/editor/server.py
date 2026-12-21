"""Local helper for the mouse UI editor (site/editor/editor.html).

  python site/editor/server.py     ->  http://127.0.0.1:8765/__editor/editor.html

Serves site/public/ (the landing page) and the editor, and saves edits into the
`<script id="ui-edits-data">` block of site/index.html and site/public/index.html.
Only listens on 127.0.0.1.
"""
import http.server
import json
import os
import re
import socketserver
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
PUBLIC = os.path.join(SITE, "public")
PORT = 8765
BLOCK = re.compile(r'(<script type="application/json" id="ui-edits-data">)(.*?)(</script>)', re.S)


def read_data():
    with open(os.path.join(SITE, "index.html"), encoding="utf-8") as f:
        m = BLOCK.search(f.read())
    return json.loads(m.group(2)) if m else {"css": {}, "text": {}}


def save_data(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    os.makedirs(os.path.join(HERE, "backup"), exist_ok=True)
    with open(os.path.join(HERE, "backup", "ui-edits-%d.json" % time.time()), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    for p in (os.path.join(SITE, "index.html"), os.path.join(PUBLIC, "index.html")):
        with open(p, encoding="utf-8") as f:
            s = f.read()
        if not BLOCK.search(s):
            raise RuntimeError("ui-edits-data block missing in " + p)
        s = BLOCK.sub(lambda m: m.group(1) + payload + m.group(3), s, count=1)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(s)


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=PUBLIC, **k)

    def translate_path(self, path):
        path = path.split("?", 1)[0]
        if path.startswith("/__editor/") and path.endswith((".html", ".js")):
            return os.path.join(HERE, os.path.basename(path))
        return super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.split("?")[0] == "/__editor/data":
            return self._json(read_data())
        return super().do_GET()

    def do_POST(self):
        if self.path != "/__editor/save":
            return self._json({"error": "not found"}, 404)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("css"), dict) or not isinstance(data.get("text"), dict):
                raise ValueError("bad shape")
            save_data(data)
            self._json({"ok": True})
        except Exception as e:
            self._json({"error": str(e)}, 400)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), H) as srv:
        print("editor: http://127.0.0.1:%d/__editor/editor.html" % PORT, flush=True)
        srv.serve_forever()
