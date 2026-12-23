; Whip setup (Inno Setup 6). Built by build.py. /DTEST makes a per-user variant without icons for testing.
#define AppVer "0.1.0"
[Setup]
AppId={{8C4B6C1E-6E4B-4F2A-9D55-57B1C0A7E9D1}
AppName=Whip
AppVersion={#AppVer}
AppPublisher=Whip
AppPublisherURL=https://whipgg.com
DefaultDirName={autopf}\Whip
; install into the real Program Files on 64-bit Windows, and remember the folder of an older install only if it still fits
ArchitecturesInstallIn64BitMode=x64compatible
UsePreviousAppDir=no
DisableDirPage=no
DisableProgramGroupPage=yes
DefaultGroupName=Whip
SetupIconFile=..\whip\whip.ico
UninstallDisplayIcon={app}\app\whip.ico
OutputDir=.
#ifndef TEST
OutputBaseFilename=Whip-Setup
#endif
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
#ifdef TEST
PrivilegesRequired=lowest
OutputBaseFilename=Whip-Setup-test
#endif

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
#ifndef TEST
Name: "autostart"; Description: "컴퓨터를 켜면 Whip 자동 실행 (관리자 권한 · Python이 없으면 함께 설치, 약 29MB)"; GroupDescription: "자동 실행"
#endif

[Files]
Source: "..\whip\*.py"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\*.bat"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\*.vbs"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\*.ps1"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\build.txt"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\README.md"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\whip.ico"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\whip.png"; DestDir: "{app}\app"; Flags: ignoreversion
Source: "..\whip\web\*"; DestDir: "{app}\app\web"; Flags: ignoreversion recursesubdirs

#ifndef TEST
[Icons]
Name: "{autodesktop}\Whip"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\app\Whip.vbs"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\whip.ico"; Tasks: desktopicon
Name: "{group}\Whip"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\app\Whip.vbs"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\whip.ico"
Name: "{group}\Whip 제거"; Filename: "{uninstallexe}"

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\app\autostart.ps1"""; Tasks: autostart; StatusMsg: "자동 실행을 설정하는 중이에요. Python 설치에 몇 분 걸릴 수 있어요..."; Flags: runhidden waituntilterminated
; a silent install (started by Whip's own button) skips the finish page: start Whip again as the signed-in user
Filename: "{sys}\wscript.exe"; Parameters: """{app}\app\Whip.vbs"""; WorkingDir: "{app}\app"; Flags: nowait runasoriginaluser; Check: WizardSilent
Filename: "{sys}\wscript.exe"; Parameters: """{app}\app\Whip.vbs"""; WorkingDir: "{app}\app"; Description: "Whip 실행"; Flags: postinstall nowait skipifsilent

[UninstallRun]
; remove the optional logon task (made by install.bat)
Filename: "{sys}\schtasks.exe"; Parameters: "/end /tn Whip"; Flags: runhidden; RunOnceId: "stop"
Filename: "{sys}\schtasks.exe"; Parameters: "/delete /tn Whip /f"; Flags: runhidden; RunOnceId: "task"
#endif

#ifndef TEST
[Code]
{ An autostart task made by an older install.bat runs with admin rights from files normal programs can change.
  Remove it; install.bat registers a safe one again. Safe tasks start Python with -I. }
procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Xml: AnsiString;
  Dump: String;
begin
  if CurStep <> ssInstall then exit;
  Dump := ExpandConstant('{tmp}\whip_task.xml');
  if not Exec(ExpandConstant('{cmd}'), '/c ""' + ExpandConstant('{sys}\schtasks.exe') + '" /query /tn Whip /xml > "' + Dump + '""', '', SW_HIDE, ewWaitUntilTerminated, Code) then exit;
  if (Code <> 0) or not LoadStringFromFile(Dump, Xml) then exit;
  if (Pos('HighestAvailable', String(Xml)) = 0) or (Pos('<Arguments>-I ', String(Xml)) > 0) then exit;
  Exec(ExpandConstant('{sys}\schtasks.exe'), '/end /tn Whip', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Exec(ExpandConstant('{sys}\schtasks.exe'), '/delete /tn Whip /f', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;
#endif

[INI]
; tells Whip.vbs the installer already made the desktop icon
Filename: "{app}\app\installed.ini"; Section: "Whip"; Key: "installer"; String: "1"

[UninstallDelete]
Type: files; Name: "{app}\app\installed.ini"
Type: filesandordirs; Name: "{app}\app\__pycache__"
; builds an elevated Whip downloaded
Type: filesandordirs; Name: "{app}\update"
