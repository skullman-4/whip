"""Make site/Whip-Setup.exe (and whip.zip) from ../whip (program files only; user data lives in %LOCALAPPDATA%, never here).

What people see after unzipping, inside the Whip folder: the launcher, a short guide, and app/ (the program).
"""
import base64
import json
import os
import shutil
import hashlib
import sys
import time
import zipfile

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "..", "whip")
KEEP = (".py", ".bat", ".vbs", ".ps1", ".md", ".ico", ".png", ".html", ".js", ".css", ".txt")

# the update signing key lives outside the repository; without it there is no build (the apps would refuse the update)
sys.path.insert(0, src)
import pyrsa
import update_key
KEY_PATH = os.environ.get("WHIP_SIGN_KEY") or os.path.join(os.path.expanduser("~"), ".whip-sign", "update-key.pem")
try:
    with open(KEY_PATH, encoding="ascii") as f:
        key = pyrsa.from_pem(f.read())
except (OSError, ValueError):
    raise SystemExit("서명 키가 없거나 읽을 수 없어요: %s (WHIP_SIGN_KEY로 위치를 바꿀 수 있어요)" % KEY_PATH)
if key["n"] != update_key.N:
    raise SystemExit("서명 키가 앱에 들어 있는 공개 키(whip/update_key.py)와 달라요")

# the number that tells a running Whip whether the site has something newer
BUILD = str(int(time.time()))
with open(os.path.join(src, "build.txt"), "w") as f:
    f.write(BUILD)

LAUNCHER = """' Double-click this to start Whip. The program itself is in the app folder.
Option Explicit
Dim sh, fso, target
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
target = fso.GetParentFolderName(WScript.ScriptFullName) & "\\app\\Whip.vbs"
If Not fso.FileExists(target) Then
  MsgBox "Please unzip the whole folder first, then run this file.", 48, "Whip"
  WScript.Quit 1
End If
sh.Run "wscript.exe \"\"\" & target & \"\"\"", 1, False
"""

GUIDE = """Whip 사용 방법

1. 압축을 먼저 풀어 주세요. (압축 파일 안에서 바로 실행하면 안 돼요)
2. "Whip 실행" 파일을 더블클릭하세요. 브라우저에 화면이 열려요.
   처음 실행할 때 필요한 구성 요소가 없으면 설치할지 물어봐요.
3. 처음 실행하면 바탕화면에 Whip 아이콘이 생겨요. 다음부터는 그 아이콘만 누르면 돼요.

(선택) 로그인할 때 자동으로 실행하려면  app 폴더의 install.bat
       되돌리려면                        app 폴더의 uninstall.bat

app 폴더는 프로그램 본체예요. 안의 파일을 지우거나 옮기지 마세요.
"""

with zipfile.ZipFile(os.path.join(here, "whip.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("Whip/Whip 실행.vbs", LAUNCHER.replace("\n", "\r\n").encode("ascii"))
    z.writestr("Whip/설명서.txt", GUIDE.replace("\n", "\r\n").encode("utf-8-sig"))
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
        for f in files:
            if f.lower().endswith(KEEP):
                p = os.path.join(root, f)
                z.write(p, os.path.join("Whip", "app", os.path.relpath(p, src)))
    print(len(z.namelist()), "files")

# the update package the running programs fetch (program files only, no launcher)
pub = os.path.join(here, "public")
os.makedirs(pub, exist_ok=True)
with zipfile.ZipFile(os.path.join(pub, "whip-app.zip"), "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
        for f in files:
            if f.lower().endswith(KEEP):
                p = os.path.join(root, f)
                z.write(p, os.path.relpath(p, src))
with open(os.path.join(pub, "whip-app.zip"), "rb") as f:
    digest = hashlib.sha256(f.read()).hexdigest()
sig = base64.b64encode(pyrsa.sign(key, ("%s:%s" % (BUILD, digest)).encode())).decode()
with open(os.path.join(pub, "version.json"), "w") as f:
    f.write('{"build": %s, "file": "whip-app.zip", "sha256": "%s", "sig": "%s"}' % (BUILD, digest, sig))
print("update build", BUILD)

# the setup program offered on the site
import subprocess
iscc = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe")
r = subprocess.run([iscc, "/Qp", os.path.join(here, "installer.iss")], capture_output=True, text=True, errors="replace")
print((r.stdout + r.stderr).strip()[-600:])
if r.returncode:
    raise SystemExit(r.returncode)
with open(os.path.join(here, "Whip-Setup.exe"), "rb") as f:
    exe = f.read()
shutil.copyfile(os.path.join(here, "Whip-Setup.exe"), os.path.join(pub, "Whip-Setup.exe"))
# signed as well, so a running Whip can fetch and run the setup program itself
setup_digest = hashlib.sha256(exe).hexdigest()
with open(os.path.join(pub, "version.json")) as f:
    info = json.load(f)
info["setup_sha256"] = setup_digest
info["setup_sig"] = base64.b64encode(pyrsa.sign(key, ("setup:%s:%s" % (BUILD, setup_digest)).encode())).decode()
with open(os.path.join(pub, "version.json"), "w") as f:
    json.dump(info, f)
print("Whip-Setup.exe", len(exe), "bytes")
