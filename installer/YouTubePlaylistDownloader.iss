; Inno Setup script
; Build EXE first: dist\YouTube Playlist Downloader.exe

#define AppName "YouTube Playlist Downloader"
#define AppVersion "1.0.0"
#define AppPublisher "hmaru"
#define AppExeName "YouTube Playlist Downloader.exe"
#define AppDistDir "..\\dist"
#define OptionalIcon "..\\assets\\app.ico"

[Setup]
AppId={{6BA5E8C8-2A67-4E7A-8EA8-F4FFED60F56A}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=YouTubePlaylistDownloader-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#AppExeName}
#ifexist "{#OptionalIcon}"
SetupIconFile={#OptionalIcon}
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"; GroupDescription: "Additional icons:"; Flags: unchecked

[Files]
Source: "{#AppDistDir}\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#AppDistDir}\ffmpeg\bin\*"; DestDir: "{app}\ffmpeg\bin"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
