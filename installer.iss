; Inno Setup Script for MIDI Generator
; This script creates a professional Windows installer
; Download Inno Setup from: https://jrsoftware.org/isdl.php

[Setup]
AppName=MIDI Generator
AppVersion=1.0.0
AppPublisher=Your Company Name
AppPublisherURL=https://yourwebsite.com
AppSupportURL=https://yourwebsite.com/support
AppUpdatesURL=https://yourwebsite.com/download
DefaultDirName={autopf}\MIDI Generator
DefaultGroupName=MIDI Generator
AllowNoIcons=yes
OutputDir=.\dist\installer
OutputBaseFilename=MIDI-Generator-Setup-1.0.0
SetupIconFile=.\icon.ico
WizardStyle=modern
Compression=lzma
SolidCompression=yes
VersionInfoVersion=1.0.0.0
VersionInfoCompany=Your Company
VersionInfoProductName=MIDI Generator
VersionInfoProductVersion=1.0.0
VersionInfoOriginalFilename=MIDI-Generator-Setup.exe
UninstallDisplayIcon={app}\MIDI-Generator.exe
LicenseFile=.\LICENSE.txt
InfoBeforeFile=.\README.md
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: ".\dist\MIDI-Generator\MIDI-Generator.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: ".\dist\MIDI-Generator\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: ".\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\MIDI Generator"; Filename: "{app}\MIDI-Generator.exe"; IconFilename: "{app}\MIDI-Generator.exe"
Name: "{group}\{cm:UninstallProgram,MIDI Generator}"; Filename: "{uninstallexe}"
Name: "{commondesktop}\MIDI Generator"; Filename: "{app}\MIDI-Generator.exe"; Tasks: desktopicon; IconFilename: "{app}\MIDI-Generator.exe"
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\MIDI Generator"; Filename: "{app}\MIDI-Generator.exe"; Tasks: quicklaunchicon

[Run]
Filename: "{app}\MIDI-Generator.exe"; Description: "{cm:LaunchProgram,MIDI Generator}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: dirifempty; Name: "{app}"
Type: filesandordirs; Name: "{userappdata}\midi-generator"

