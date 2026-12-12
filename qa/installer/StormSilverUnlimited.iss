; Storm Silver Unlimited — Windows Offline Installer (Inno Setup 6)
; Compilado con pc/launcher/installer/build_installer.py

#ifndef SourceDir
  #define SourceDir "..\..\..\build\StormSilver-Unlimited-Final"
#endif
#ifndef OutputDir
  #define OutputDir "..\..\..\build\installer-out"
#endif
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8E9B7F5C-4D2A-4B8E-9C1F-5A3D6E7B8C90}
AppName=Storm Silver Unlimited
AppVersion={#AppVersion}
AppVerName=Storm Silver Unlimited {#AppVersion}
AppPublisher=Storm Silver Unlimited
DefaultDirName={autopf}\StormSilverUnlimited
DefaultGroupName=Storm Silver Unlimited
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=StormSilver-Unlimited-Setup
SetupIconFile=..\assets\storm_silver_unlimited.ico
UninstallDisplayIcon={app}\StormSilverUnlimited.exe
UninstallDisplayName=Storm Silver Unlimited
; Older installers recorded a recursive deletion of the player's save folder.
; Drop those entries when replacing the previous installation in place.
UninstallLogMode=overwrite
WizardStyle=modern
WizardImageFile=wizard_side.bmp
WizardSmallImageFile=wizard_small.bmp
Compression=lzma2/fast
SolidCompression=no
LZMADictionarySize=65536
LZMAUseSeparateProcess=yes
DisableProgramGroupPage=yes
DirExistsWarning=no
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el &Escritorio"; GroupDescription: "Accesos directos adicionales:"

[Dirs]
Name: "{app}\save"; Permissions: users-modify; Flags: uninsneveruninstall

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: "save\*,partida-unificada\*,engines\*,storm-update-*\*,release-manifest.json,*.upd-tmp,*.log,*.pdb"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Storm Silver Unlimited"; Filename: "{app}\StormSilverUnlimited.exe"; WorkingDir: "{app}"; IconFilename: "{app}\StormSilverUnlimited.exe"
Name: "{autodesktop}\Storm Silver Unlimited"; Filename: "{app}\StormSilverUnlimited.exe"; WorkingDir: "{app}"; IconFilename: "{app}\StormSilverUnlimited.exe"; Tasks: desktopicon
Name: "{autoprograms}\Desinstalar Storm Silver Unlimited"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\StormSilverUnlimited.exe"; Description: "Iniciar Storm Silver Unlimited ahora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\bin"
Type: filesandordirs; Name: "{app}\data"
Type: filesandordirs; Name: "{app}\ui"
Type: files; Name: "{app}\*.json"
Type: files; Name: "{app}\*.log"
Type: dirifempty; Name: "{app}"
