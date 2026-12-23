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
  SuppressibleMsgBox('보안을 위해 예전 자동 실행 설정을 지웠어요.' + #13#10 +
    '다시 자동 실행하려면 설치한 폴더의 app\install.bat을 실행해 주세요.', mbInformation, MB_OK, IDOK);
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
