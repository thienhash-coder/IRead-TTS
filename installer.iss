; Inno Setup 6 - đóng gói thư mục dist\IReadTTS thành bộ cài
#define AppName "IRead TTS"
#define AppExe "IReadTTS.exe"
; Phiên bản lấy từ app\version.py (build.bat truyền /DAppVersion=...)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
; Build: ISCC /DVariant=cpu installer.iss   hoặc   ISCC /DVariant=gpu installer.iss
#ifndef Variant
  #define Variant "cpu"
#endif

[Setup]
AppId={{5E2F4C1A-8B67-4D93-A1C5-7F30B9D2E684}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\IReadTTS
DefaultGroupName={#AppName}
OutputDir=installer_output
OutputBaseFilename=IReadTTS-Setup-{#AppVersion}-{#Variant}
Compression=lzma2/ultra
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
#if Variant == "gpu"
ExtraDiskSpaceRequired=6000000000
#endif
UninstallDisplayIcon={app}\{#AppExe}
WizardStyle=modern
SetupIconFile=assets\app.ico
VersionInfoVersion={#AppVersion}.0
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} Setup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
; Muốn bộ cài tiếng Việt: tải Vietnamese.isl bỏ vào thư mục Inno Setup\Languages rồi bật dòng dưới
; Name: "vietnamese"; MessagesFile: "compiler:Languages\Vietnamese.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\IReadTTS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Model và file âm thanh nằm ở %LOCALAPPDATA%\IReadTTS, giữ lại khi gỡ để khỏi tải lại model.

[Code]
function WebView2Installed(): Boolean;
var v: string;
begin
  Result := RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v)
         or RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v);
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if not WebView2Installed() then
    if MsgBox('Microsoft Edge WebView2 Runtime was not found. The app needs it to display its window.' + #13#10 +
              'Windows 10/11 usually has it. Continue anyway?', mbConfirmation, MB_YESNO) = IDNO then
      Result := False;
end;
