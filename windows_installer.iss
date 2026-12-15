#define AppName "CNET WhatsApp Pro - Bulk Sender"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppPublisher "CNET Infosystem"
#define AppExeName "CNET-WhatsApp-Pro-Bulk-Sender-releases.exe"

[Setup]
AppId={{7E36D807-7135-43BC-B4A8-9501201C6B01}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL=https://www.cnetinfosystem.com/
AppSupportURL=https://www.cnetinfosystem.com/
AppUpdatesURL=https://www.cnetinfosystem.com/
DefaultDirName={autopf}\CNET Infosystem\CNET WhatsApp Pro - Bulk Sender
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=dist\installer
OutputBaseFilename=CNET-WhatsApp-Pro-Bulk-Sender-Setup-v{#AppVersion}
SetupIconFile=src\logo.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
; Inno Setup does not provide a dedicated author field. Publisher and copyright
; identify the organization; the developer name is included in executable metadata.

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\CNET-WhatsApp-Pro-Bulk-Sender-releases\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName}"; Flags: postinstall nowait skipifsilent
