"""Build site/public/ pages from the sources in site/: i18n.js from the template and dictionary, then the HTML and
script files copied over. No inline scripts (the CSP does not allow them); the worker serves .js with a JavaScript
Content-Type, because Cloudflare Pages dashboard uploads label them application/octet-stream."""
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
print("ok")
