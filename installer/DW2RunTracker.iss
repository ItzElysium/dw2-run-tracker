; Instalador de DW2 Run Tracker (Inno Setup 6). Lo compila GitHub Actions; ver .github/workflows/release.yml
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

[Setup]
AppId={{B6F2AFD2-6540-4B6F-A923-DCAFECAEB7D1}
AppName=DW2 Run Tracker
AppVersion={#AppVersion}
AppVerName=DW2 Run Tracker {#AppVersion}
AppPublisher=ItzElysium
AppPublisherURL=https://github.com/ItzElysium/dw2-run-tracker
AppSupportURL=https://github.com/ItzElysium/dw2-run-tracker/issues
AppUpdatesURL=https://github.com/ItzElysium/dw2-run-tracker/releases
; se instala solo para el usuario actual: no pide permisos de administrador
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\DW2RunTracker
DefaultGroupName=DW2 Run Tracker
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=DW2RunTracker-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\DW2RunTracker.exe
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
ShowLanguageDialog=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
spanish.Aviso=DW2 Run Tracker es una herramienta hecha por fans. Solo mira la ventana del juego (capturas de pantalla): no lee la memoria del juego, no modifica sus archivos y no envía nada al juego. Los precios vienen del sitio público dw2o.cc.
english.Aviso=DW2 Run Tracker is a fan-made tool. It only looks at the game window (screenshots): it does not read game memory, does not modify game files and sends nothing to the game. Prices come from the public dw2o.cc site.
spanish.Iniciar=Abrir DW2 Run Tracker
english.Iniciar=Launch DW2 Run Tracker

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\DW2RunTracker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\DW2 Run Tracker"; Filename: "{app}\DW2RunTracker.exe"
Name: "{autodesktop}\DW2 Run Tracker"; Filename: "{app}\DW2RunTracker.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\DW2RunTracker.exe"; Description: "{cm:Iniciar}"; Flags: nowait postinstall skipifsilent

[Code]
procedure InitializeWizard;
begin
  WizardForm.WelcomeLabel2.Caption := WizardForm.WelcomeLabel2.Caption + #13#10#13#10 + CustomMessage('Aviso');
end;
