; Inno Setup 6 - PrintStudio v0.3.0
; Compiler depuis la racine : make installer
#define MyAppName "PrintStudio"
#define MyAppVersion "0.3.0"
#define MyAppExeName "PrintStudio.exe"

[Setup]
AppId={{6E34DDA6-5963-49B4-9CB5-14703637A156}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=release
OutputBaseFilename=PrintStudio_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le Bureau"; GroupDescription: "Raccourcis supplémentaires :"; Flags: unchecked

[Files]
Source: "dist\PrintStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\PrintStudio"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\PrintStudio"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer PrintStudio"; Flags: nowait postinstall skipifsilent
Filename: "https://www.naps2.com/download"; Description: "Ouvrir le site officiel de NAPS2 (nécessaire pour numériser si non installé)"; Flags: shellexec nowait postinstall skipifsilent unchecked
