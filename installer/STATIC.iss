#define AppName "STATIC"
#define AppVersion "0.9.0"

[Setup]
AppId={{6D1E6B32-4A65-4C58-8D5A-91D9C2A8E4F1}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=STATIC Project
DefaultDirName={localappdata}\Programs\STATIC
DefaultGroupName=STATIC
UninstallDisplayIcon={app}\STATIC.exe
OutputDir=..\dist
OutputBaseFilename=STATIC-Setup-{#AppVersion}-x64
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0.22000
PrivilegesRequired=lowest
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
DisableProgramGroupPage=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\STATIC.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\.env.example"; DestDir: "{app}"; DestName: ".env"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\dist\STATIC-support\README.md"; DestDir: "{app}\Support"; Flags: ignoreversion
Source: "..\dist\STATIC-support\SECURITY_MODEL.md"; DestDir: "{app}\Support"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\STATIC"; Filename: "{app}\STATIC.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\STATIC"; Filename: "{app}\STATIC.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\STATIC.exe"; Description: "Launch STATIC"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent
