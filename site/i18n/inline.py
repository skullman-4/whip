"""Build site/public/{index,privacy}.html from site/{index,privacy}.html with i18n.js inlined.
(Cloudflare Pages dashboard uploads serve .js as application/octet-stream + nosniff, which browsers refuse to run.)"""
import os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
js = open(os.path.join(root, "public", "i18n.js"), encoding="utf-8").read()
for n in ("index", "privacy"):
    s = open(os.path.join(root, n + ".html"), encoding="utf-8").read()
    s = s.replace('<script src="i18n.js"></script>', "<script>\n" + js + "\n</script>")
    open(os.path.join(root, "public", n + ".html"), "w", encoding="utf-8").write(s)
print("ok")
