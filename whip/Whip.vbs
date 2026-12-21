' Whip launcher (desktop icon): starts Whip if it isn't running, then opens the page. No console window.
Option Explicit
Dim sh, fso, here, url, i
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
url = "http://localhost:7373"

Function Alive()
  On Error Resume Next
  Dim http
  Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
  http.setTimeouts 1000, 1000, 1500, 1500
  http.open "GET", url & "/api/info", False
  http.send
  Alive = (Err.Number = 0 And http.status = 200)
End Function

' Finds Python through ensure_python.ps1, which installs it first (after asking) if the PC has none.
Function PythonW()
  Dim ps, note, stream, exe
  ps = "powershell -NoProfile -ExecutionPolicy Bypass -File """ & here & "\ensure_python.ps1"""
  If sh.Run(ps & " -Check", 0, True) <> 0 Then
    If sh.Run(ps, 1, True) <> 0 Then WScript.Quit 1
  End If
  note = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Whip\python.txt"
  Set stream = CreateObject("ADODB.Stream")
  stream.Type = 2
  stream.Charset = "utf-8"
  stream.Open
  stream.LoadFromFile note
  exe = Trim(Replace(Replace(stream.ReadText, vbCr, ""), vbLf, ""))
  stream.Close
  PythonW = fso.BuildPath(fso.GetParentFolderName(exe), "pythonw.exe")
  If Not fso.FileExists(PythonW) Then PythonW = exe
End Function

If Not Alive() Then
  ' prefer the logon task (runs elevated without a prompt); fall back to a normal start
  If sh.Run("schtasks /run /tn Whip", 0, True) <> 0 Then
    sh.CurrentDirectory = here
    sh.Run """" & PythonW() & """ """ & here & "\server.py"" --no-browser", 0, False
  End If
  For i = 1 To 30
    WScript.Sleep 500
    If Alive() Then Exit For
  Next
End If
DesktopIcon sh.SpecialFolders("Desktop")
sh.Run url

' Puts a "Whip" icon on the desktop the first time, and keeps it pointing here if the folder moves.
' Deleted it? It stays deleted.
Sub DesktopIcon(desktop)
  On Error Resume Next
  If fso.FileExists(here & "\installed.ini") Then Exit Sub   ' the setup program made the icon
  Dim lnk, path, note, made
  path = fso.BuildPath(desktop, "Whip.lnk")
  note = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Whip"
  If Not fso.FolderExists(note) Then fso.CreateFolder note
  made = fso.FileExists(note & "\shortcut.done")
  If Not fso.FileExists(path) And made Then Exit Sub
  Set lnk = sh.CreateShortcut(path)
  If fso.FileExists(path) And InStr(1, lnk.Arguments, "Whip.vbs", 1) = 0 Then Exit Sub   ' someone else's Whip
  lnk.TargetPath = sh.ExpandEnvironmentStrings("%SystemRoot%") & "\System32\wscript.exe"
  lnk.Arguments = """" & WScript.ScriptFullName & """"
  lnk.WorkingDirectory = here
  lnk.IconLocation = here & "\whip.ico,0"
  lnk.Description = "Whip"
  lnk.Save
  fso.CreateTextFile(note & "\shortcut.done", True).Close
End Sub
