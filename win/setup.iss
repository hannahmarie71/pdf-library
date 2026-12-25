; The installer for Windows. It installs for one person, without asking for an administrator.
[Setup]
AppId={{6E0B4C0E-7D3B-4B8E-9C55-3A1F0B7C2D11}
AppName=PDF Library
AppVersion=1.3
AppPublisher=PDF Library
AppPublisherURL=https://github.com/hannahmarie71/pdf-library
DefaultDirName={localappdata}\Programs\PDF Library
DefaultGroupName=PDF Library
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\build
OutputBaseFilename=PDF-Library-Windows
SetupIconFile=app.ico
UninstallDisplayIcon={app}\PDF Library.exe
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Files]
Source: "..\build\win\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[InstallDelete]
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\poppler"

[Tasks]
Name: desktop; Description: "Put an icon on the desktop"

[Icons]
Name: "{group}\PDF Library"; Filename: "{app}\PDF Library.exe"
Name: "{userdesktop}\PDF Library"; Filename: "{app}\PDF Library.exe"; Tasks: desktop

[Registry]
; offered under "Open with" for PDFs, without becoming the default
Root: HKCU; Subkey: "Software\Classes\Applications\PDF Library.exe\shell\open\command"; ValueType: string; ValueData: """{app}\PDF Library.exe"" ""%1"""; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Applications\PDF Library.exe\SupportedTypes"; ValueType: string; ValueName: ".pdf"; ValueData: ""; Flags: uninsdeletekey

[Run]
Filename: "{app}\PDF Library.exe"; Description: "Open PDF Library"; Flags: nowait postinstall skipifsilent
; Highlights, notes and the search index are in %LOCALAPPDATA%\PDF Library and stay when the program is removed.
