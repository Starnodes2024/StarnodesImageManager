; =============================================================================
;  SIM v2 - Starnodes Image Manager :: Inno Setup script
;  Builds a small "web installer" (SIM-v2-Setup-x.y.z.exe, only a few MB).
;  Python and AI packages are downloaded during installation by bootstrap.ps1.
;
;  Build with: build_installer.bat   (or: iscc setup.iss)
; =============================================================================

#define AppName      "SIM v2 - Starnodes Image Manager"
#define AppShortName "SIM v2"
#define AppVersion   "2.2.0"
#define AppPublisher "Starnodes2024"
#define AppURL       "https://github.com/Starnodes2024"

[Setup]
AppId={{B7E2A1C4-5D3F-4A8E-9C1B-2D6F0E8A7B55}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}
AppCopyright=Copyright (c) 2024-2026 {#AppPublisher} - All rights reserved
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} Setup
DefaultDirName={localappdata}\Programs\{#AppShortName}
DefaultGroupName={#AppShortName}
PrivilegesRequired=lowest
LicenseFile=LICENSE.txt
InfoAfterFile=THIRD-PARTY-LICENSES.txt
OutputDir=..\dist
OutputBaseFilename=SIM-v2-Setup-{#AppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\sim.ico
SetupIconFile=sim.ico
WizardImageFile=wizard.bmp
WizardSmallImageFile=wizard-small.bmp
CloseApplications=no
ChangesEnvironment=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startmenu"; Description: "Add to &Start Menu (program group with uninstaller)"; GroupDescription: "Shortcuts:"; Flags: checkedonce
Name: "ai"; Description: "Install AI captioning runtime (PyTorch, auto GPU/CPU; models download on first use)"; GroupDescription: "Components:"; Flags: checkedonce

[Files]
Source: "..\sim\*"; DestDir: "{app}\sim"; Flags: recursesubdirs ignoreversion; Excludes: "__pycache__\*,*.pyc"
Source: "..\run.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\desktop.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements-gpu.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "bootstrap.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "launch.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "sim.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD-PARTY-LICENSES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "IMAGEIO-FFMPEG-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "FFMPEG-GPL-3.0.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "SAGEATTENTION-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "TRITON-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppShortName}"; Filename: "wscript.exe"; Parameters: """{app}\launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\sim.ico"; Comment: "Start {#AppName}"; Tasks: startmenu
Name: "{group}\{#AppShortName} (Debug Console)"; Filename: "{app}\.venv\Scripts\python.exe"; Parameters: "desktop.py"; WorkingDir: "{app}"; IconFilename: "{app}\sim.ico"; Comment: "Start with a console window (for troubleshooting)"; Tasks: startmenu
Name: "{group}\Uninstall {#AppShortName}"; Filename: "{uninstallexe}"; IconFilename: "{app}\sim.ico"; Comment: "Remove {#AppName}"; Tasks: startmenu
Name: "{autodesktop}\{#AppShortName}"; Filename: "wscript.exe"; Parameters: """{app}\launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\sim.ico"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\bootstrap.ps1"" -Mode auto"; WorkingDir: "{app}"; Description: "Download and install runtime components (Python, PyTorch)"; StatusMsg: "Downloading runtime components - this can take a while on first install ..."; Flags: waituntilterminated; Tasks: ai
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\bootstrap.ps1"" -Mode core"; WorkingDir: "{app}"; Description: "Download and install runtime components (Python)"; StatusMsg: "Downloading runtime components ..."; Flags: waituntilterminated; Tasks: not ai

[UninstallDelete]
; remove what bootstrap.ps1 / python created (venv, bytecode, logs, info) -
; but never touch the user's library in {app}\data
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\sim\__pycache__"
Type: files; Name: "{app}\install.log"
Type: files; Name: "{app}\install-info.json"
Type: files; Name: "{app}\server*.log"

[Code]
// After a normal (non-silent) uninstall, ask whether the user's personal data
// should be deleted too. Default is NO - a library is precious, and an
// uninstall must never silently destroy it. In silent mode the prompt is
// suppressed automatically and the data is kept.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{app}\data');
    if DirExists(DataDir) then
    begin
      if MsgBox('SIM v2 has been removed from your computer.' + #13#10 + #13#10 +
                'Do you also want to delete ALL your personal SIM v2 data?' + #13#10 +
                '(library database, thumbnails and cached AI models in:' + #13#10 +
                DataDir + ')' + #13#10 + #13#10 +
                'Choose NO to keep your library for a future reinstall.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(DataDir, True, True, True);
      end;
    end;
  end;
end;
