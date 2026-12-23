"""Register Whip as a Windows logon task that runs with highest privileges.

One UAC prompt when installing; afterwards Whip starts elevated at every logon (and via
run.bat) without asking again. That's needed because when VALORANT runs elevated,
Windows won't let a normal-rights program read keys over it (the overlay's table key).

  python setup_task.py install     (asks for admin once)
  python setup_task.py uninstall
  python setup_task.py status
  python setup_task.py start       (start the task now - no prompt)
"""
import ctypes
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trust

TASK = "Whip"
HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "server.py")


def pythonw():
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return pyw if os.path.exists(pyw) else exe


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def task_exists():
    return subprocess.run(["schtasks", "/query", "/tn", TASK], capture_output=True).returncode == 0


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def desktop_user():
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; (Get-CimInstance Win32_ComputerSystem).UserName"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return r.stdout.strip()


def install():
    if not is_admin():
        # relaunch this script elevated: the one UAC prompt
        params = '"%s" install' % os.path.abspath(__file__)
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, HERE, 1)
        print("UAC prompt opened" if rc > 32 else "could not elevate (rc=%s)" % rc)
        return
    user = os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "")
    if "--auto" in sys.argv:                  # from the setup program: the person at the screen, not who typed the UAC password
        user = desktop_user() or user
    # admin rights only for files that normal programs cannot change (see trust.py)
    safe = trust.safe_to_elevate(HERE)
    level = "HighestAvailable" if safe else "LeastPrivilege"
    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Author>Whip</Author><Description>Whip companion for VALORANT / League (runs elevated so the overlay can read its hotkey over an elevated game). Remove with: python setup_task.py uninstall</Description></RegistrationInfo>
  <Triggers><LogonTrigger><Enabled>true</Enabled><UserId>{esc(user)}</UserId></LogonTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>{esc(user)}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>{level}</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author"><Exec>
    <Command>{esc(pythonw())}</Command>
    <Arguments>-I "{esc(SERVER)}" --no-browser</Arguments>
    <WorkingDirectory>{esc(HERE)}</WorkingDirectory>
  </Exec></Actions>
</Task>"""
    path = os.path.join(tempfile.gettempdir(), "whip_task.xml")
    with open(path, "w", encoding="utf-16") as f:
        f.write(xml)
    r = subprocess.run(["schtasks", "/create", "/tn", TASK, "/xml", path, "/f"], capture_output=True, text=True)
    os.remove(path)
    print(r.stdout or r.stderr)
    if r.returncode == 0:
        stop_running()
        subprocess.run(["schtasks", "/run", "/tn", TASK], capture_output=True)
        print("Whip task installed and started")
        if not safe:
            print("Registered with NORMAL rights: Python or the Whip folder can be changed by normal programs.")
            print("For admin rights, install Whip under Program Files and let install.bat install Python for all users.")


def stop_running():
    """Stop Whip server/overlay processes started outside the task (they'd hold the port)."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'whip(\\\\update)?(\\\\app)?\\\\(server|overlay|lol_overlay)\\.py' "
          "-and $_.ProcessId -ne %d } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" % os.getpid())
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)


def uninstall():
    if not is_admin():
        params = '"%s" uninstall' % os.path.abspath(__file__)
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, HERE, 1)
        return
    if task_exists():
        r = subprocess.run(["schtasks", "/delete", "/tn", TASK, "/f"], capture_output=True, text=True)
        print(r.stdout or r.stderr)
    subprocess.run(["schtasks", "/end", "/tn", TASK], capture_output=True)
    stop_running()
    print("Whip task removed and stopped")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "install":
        install()
    elif cmd == "uninstall":
        uninstall()
    elif cmd == "start":
        print(subprocess.run(["schtasks", "/run", "/tn", TASK], capture_output=True, text=True).stdout)
    else:
        print("installed" if task_exists() else "not installed")


if __name__ == "__main__":
    main()
