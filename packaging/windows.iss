#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif
#ifndef MyAppSourceDir
  #define MyAppSourceDir "..\dist\desktop"
#endif

[Setup]
AppId={{A49A0D0F-BBB6-4A89-8613-AE4A558B9AE4}
AppName=COMPTA PRO MAROC
AppVersion={#MyAppVersion}
AppPublisher=COMPTA PRO MAROC
DefaultDirName={localappdata}\Programs\COMPTA PRO MAROC
DefaultGroupName=COMPTA PRO MAROC
OutputBaseFilename=COMPTA-PRO-MAROC-Setup
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
CloseApplications=yes
RestartApplications=yes
UninstallDisplayIcon={app}\COMPTA-PRO-MAROC.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked
Name: "autostart"; Description: "Start COMPTA PRO MAROC when I sign in"; GroupDescription: "Startup:"

[Files]
Source: "{#MyAppSourceDir}\COMPTA-PRO-MAROC.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\COMPTA PRO MAROC"; Filename: "{app}\COMPTA-PRO-MAROC.exe"
Name: "{autodesktop}\COMPTA PRO MAROC"; Filename: "{app}\COMPTA-PRO-MAROC.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "COMPTA PRO MAROC"; ValueData: """{app}\COMPTA-PRO-MAROC.exe"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\COMPTA-PRO-MAROC.exe"; Description: "Launch COMPTA PRO MAROC"; Flags: nowait postinstall skipifsilent
