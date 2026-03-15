; Shield Desk Installer Script (Inno Setup)
; --------------------------------------
; Use this script with Inno Setup (Compiler) to create a professional PRO setup.exe

[Setup]
AppName=Shield Desk
AppVersion=1.0
DefaultDirName={autopf}\ShieldDesk
DefaultGroupName=Shield Desk
OutputBaseFilename=ShieldDesk_Setup
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest
OutputDir=dist-setup

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; IMPORTANT: Point this to your dist/ShieldDesk folder created by build_exe.py
Source: "dist\ShieldDesk\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Shield Desk"; Filename: "{app}\ShieldDesk.exe"
Name: "{autodesktop}\Shield Desk"; Filename: "{app}\ShieldDesk.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ShieldDesk.exe"; Description: "{cm:LaunchProgram,Shield Desk}"; Flags: nowait postinstall skipifsilent
