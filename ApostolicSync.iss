#define MyAppName "ApostolicSync"
#define MyAppVersion "1.0.2"
#define MyAppPublisher "Igreja Apostólica do Brasil"
#define MyAppExeName "ApostolicSync.exe"

[Setup]
SetupIconFile=branding\apostolicsync.ico
AppId={{D83C3E79-5F1B-4F48-A9B3-7A2B8B7E1010}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\ApostolicSync
DefaultGroupName=ApostolicSync
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64
OutputDir=dist\installer
OutputBaseFilename=ApostolicSync-Setup-v{#MyAppVersion}
UninstallDisplayIcon={app}\ApostolicSync.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
SetupLogging=yes
Uninstallable=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked

[Files]
Source: "dist\ApostolicSync\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ApostolicSync"; Filename: "{app}\ApostolicSync.exe"
Name: "{autodesktop}\ApostolicSync"; Filename: "{app}\ApostolicSync.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ApostolicSync.exe"; Description: "Abrir ApostolicSync"; Flags: postinstall nowait skipifsilent

