"""Build site/public/ pages from the sources in site/: i18n.js from the template and dictionary, then the HTML and
script files copied over. No inline scripts (the CSP does not allow them); the worker serves .js with a JavaScript
Content-Type, because Cloudflare Pages dashboard uploads label them application/octet-stream."""
import hashlib
import json
import os
import shutil
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
pub = os.path.join(root, "public")
sys.path.insert(0, here)
import dict as words

with open(os.path.join(here, "tmpl.js"), encoding="utf-8") as f:
    js = f.read()
js = js.replace("/*DICT*/{}/*END*/", json.dumps(words.D, ensure_ascii=False))
js = js.replace("/*ATTR*/{}/*END*/", json.dumps(words.A, ensure_ascii=False))
with open(os.path.join(pub, "i18n.js"), "w", encoding="utf-8") as f:
    f.write(js)
FILES = ("index.html", "404.html", "privacy.html", "account.html", "flag.js", "home.js", "contact.js", "edits.js", "account.js")
for n in FILES:
    shutil.copyfile(os.path.join(root, n), os.path.join(pub, n))
shutil.copyfile(os.path.join(root, "server", "_worker.js"), os.path.join(pub, "_worker.js"))
# /demo: the app's own screen (whip/web) with made-up data. Flat file names, because the dashboard upload takes files only
web = os.path.join(root, "..", "whip", "web")
with open(os.path.join(web, "index.html"), encoding="utf-8") as f:
    page = f.read()
for a, b in (("<title>Whip</title>", '<title>Whip 체험해보기</title>\n<meta name="robots" content="noindex">'),
             ('href="/style.css">', 'href="/demo-style.css">\n<link rel="stylesheet" href="/demo.css">'),
             ('<script src="/app.js"></script>', '<script src="/demo.js"></script>\n<script src="/demo-app.js"></script>')):
    assert a in page, "demo: whip/web/index.html changed: " + a
    page = page.replace(a, b)
for src, name in ((os.path.join(web, "app.js"), "demo-app.js"), (os.path.join(web, "style.css"), "demo-style.css"),
                  (os.path.join(root, "demo", "demo.js"), "demo.js"), (os.path.join(root, "demo", "demo.css"), "demo.css")):
    shutil.copyfile(src, os.path.join(pub, name))
    # the address changes with the content, so no cache keeps an old copy (Cloudflare and browsers hold these for hours)
    with open(src, "rb") as f:
        page = page.replace('"/%s"' % name, '"/%s?v=%s"' % (name, hashlib.sha256(f.read()).hexdigest()[:10]))
with open(os.path.join(pub, "demo.html"), "w", encoding="utf-8") as f:
    f.write(page)
print("ok")
