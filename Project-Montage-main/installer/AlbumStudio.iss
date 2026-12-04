; Inno Setup script -> AlbumStudio-Setup.exe
; Built automatically by .github/workflows/build-installer.yml, or by installer\build_installer.bat
; on a Windows PC that has Inno Setup (free, jrsoftware.org/isinfo.php).
;
; What the installer does, with no manual steps:
;   1. copies the app into the folder you choose (all its data folders are created inside it)
;   2. installs a private copy of Python inside that folder (does not touch your own Python)
;   3. right away runs the first-time setup: packages + AI tools download (install.py)
;   4. puts an Album Studio icon on the Desktop and in the Start Menu

#define AppName "Album Studio"
#define AppVersion "1.0.0"
#define PyInstallerFile "python-3.12.10-amd64.exe"

#if !FileExists(SourcePath + "payload/" + PyInstallerFile)
  #error The bundled Python installer is missing: installer\payload\python-3.12.10-amd64.exe
#endif

[Setup]
AppId={{B2C6A1D0-7E4F-4A59-9D31-5A1B7C0E2F44}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Album Studio
DefaultDirName={autopf}\AlbumStudio
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DirExistsWarning=no
OutputDir=Output
OutputBaseFilename=AlbumStudio-Setup
#if FileExists(SourcePath + "AlbumStudio.ico")
SetupIconFile=AlbumStudio.ico
#endif
UninstallDisplayIcon={app}\installer\AlbumStudio.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DiskSpaceMBRequired=8000

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop icon"; GroupDescription: "Shortcuts:"

[Dirs]
; every working folder exists from the first second, inside the install folder
Name: "{app}\models"
Name: "{app}\cache"
Name: "{app}\exports"
Name: "{app}\exports\rendered_spreads"
Name: "{app}\Photos"

[Files]
Source: "..\*"; DestDir: "{app}"; Excludes: ".git\*,.github\*,installer\Output\*,installer\payload\*"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "payload\{#PyInstallerFile}"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\AlbumStudio.cmd"; WorkingDir: "{app}"; IconFilename: "{app}\installer\AlbumStudio.ico"; Tasks: desktopicon; Flags: runminimized
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\AlbumStudio.cmd"; WorkingDir: "{app}"; IconFilename: "{app}\installer\AlbumStudio.ico"; Flags: runminimized

[Run]
; 1) private Python (with the folder-picker support the app needs), only if not already there
Filename: "{tmp}\{#PyInstallerFile}"; Parameters: "/quiet InstallAllUsers=0 TargetDir=""{app}\python"" Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0 PrependPath=0 AssociateFiles=0 Include_tcltk=1 Include_pip=1"; StatusMsg: "Installing Python (private copy)..."; Flags: waituntilterminated; Check: not FileExists(ExpandConstant('{app}\python\python.exe'))
; 2) first-time setup: packages + AI tools download (a console window shows the progress)
Filename: "{app}\python\python.exe"; Parameters: """{app}\install.py"""; WorkingDir: "{app}"; StatusMsg: "Downloading the AI tools - this can take a while..."; Flags: waituntilterminated
; 3) optional: open the app when finished
Filename: "{app}\AlbumStudio.cmd"; WorkingDir: "{app}"; Description: "Start {#AppName} now"; Flags: postinstall nowait skipifsilent runminimized

[UninstallDelete]
; remove the heavy tooling; your photos' project data (cache, exports) is left in place
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\models"
