; ZETICUZ AI RGB SYNC installer (Inno Setup 6)
#define AppName "ZETICUZ AI RGB SYNC"
#define AppVer "1.1.0"
[Setup]
AppId={{7B1E2F4A-5C3D-4E6F-9A8B-5E71C0020001}
AppName={#AppName}
AppVersion={#AppVer}
AppPublisher=Sam Pangilinan (ZETICUZ)
AppPublisherURL=https://www.zeticuz.xyz/
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\ZETICUZ-AI-RGB-SYNC.exe
OutputDir=installer
OutputBaseFilename=ZETICUZ-AI-RGB-SYNC-Setup-v{#AppVer}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop launcher"; Flags: checkedonce
Name: "autostart"; Description: "Start ZETICUZ AI RGB SYNC with Windows (restores your last preset after restart)"; Flags: checkedonce

[Files]
Source: "dist\ZETICUZ-AI-RGB-SYNC.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\ZETICUZ-AI-RGB-SYNC.exe"; IconFilename: "{app}\icon.ico"; Tasks: desktopicon
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\ZETICUZ-AI-RGB-SYNC.exe"; IconFilename: "{app}\icon.ico"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "AlienRGBStudio"; ValueData: """{app}\ZETICUZ-AI-RGB-SYNC.exe"" --minimized"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\ZETICUZ-AI-RGB-SYNC.exe"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "taskkill"; Parameters: "/F /IM ZETICUZ-AI-RGB-SYNC.exe"; Flags: runhidden; RunOnceId: "killapp"
