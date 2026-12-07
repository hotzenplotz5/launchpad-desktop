; Local per-user installer. No startup tasks and no removal of settings/cache.
#ifndef AppVersion
  #error AppVersion must be supplied by build_windows.py
#endif
#ifndef BundleDir
  #error BundleDir must be supplied by build_windows.py
#endif

#ifndef AppIcon
  #error AppIcon must be supplied by build_windows.py
#endif

[Setup]
AppId=LaunchpadDesktop
AppName=Launchpad App
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\LaunchpadDesktop
DefaultGroupName=Launchpad App
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\LaunchpadDesktop.exe
SetupIconFile={#AppIcon}
OutputBaseFilename=LaunchpadDesktop-{#AppVersion}-win-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Replace only the exact shortcut created by earlier installers.
[InstallDelete]
Type: files; Name: "{autoprograms}\Launchpad Desktop.lnk"

[Icons]
Name: "{autoprograms}\Launchpad App"; Filename: "{app}\LaunchpadDesktop.exe"

[Run]
Filename: "{app}\LaunchpadDesktop.exe"; Description: "Launchpad App starten"; Flags: nowait postinstall skipifsilent

; Only an explicitly requested in-app silent update starts the application.
Filename: "{app}\LaunchpadDesktop.exe"; Flags: nowait skipifnotsilent; Check: IsAppUpdate

[Code]
function IsAppUpdate: Boolean;
begin
  Result := ExpandConstant('{param:LPDUPDATE|0}') = '1';
end;
