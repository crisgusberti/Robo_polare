; Script Inno Setup 6 para o instalador do Robô Polare (IFRS)
; Suporta compilação COM ActivityWatch embutido (build\deps\activitywatch\*)
; ou modo dev rápido sem ActivityWatch (quando build\deps\activitywatch não existe).

#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif

#ifndef BundleAW
  #if FileExists("deps\activitywatch\aw-qt.exe")
    #define BundleAW 1
  #else
    #define BundleAW 0
  #endif
#endif

[Setup]
AppId={{8F6C2B4D-9E71-4A3E-B52C-1D4E8F9A0C23}
AppName=Robô Polare
AppVersion={#AppVersion}
AppPublisher=IFRS - Automação Servidores
DefaultDirName={autopf}\Robo Polare
DefaultGroupName=Robô Polare
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Instalador_RoboPolare
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\RoboPolare.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "BrazilianPortuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: checkedonce
Name: "autostartaw"; Description: "Iniciar o monitoramento ActivityWatch automaticamente com o Windows (Recomendado)"; GroupDescription: "Monitoramento ActivityWatch:"; Flags: checkedonce

[Files]
Source: "..\dist\RoboPolare\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#if BundleAW == 1
Source: "deps\activitywatch\*"; DestDir: "{app}\activitywatch"; Flags: ignoreversion recursesubdirs createallsubdirs
#endif

[Registry]
; UAC-safe: grava em HKLM\...\Run (todos os usuários) para evitar que a instalação
; feita com senha de administrador de TI fique presa ao perfil HKCU do admin.
Root: HKLM; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ActivityWatch"; ValueData: """{app}\activitywatch\aw-qt.exe"""; Flags: uninsdeletevalue; Tasks: autostartaw; Check: ShouldRegisterBundledAW

[Icons]
Name: "{group}\Robô Polare"; Filename: "{app}\RoboPolare.exe"; IconFilename: "{app}\RoboPolare.exe"
Name: "{autodesktop}\Robô Polare"; Filename: "{app}\RoboPolare.exe"; IconFilename: "{app}\RoboPolare.exe"; Tasks: desktopicon

[Run]
; Remove automaticamente eventual tarefa legada da v1 (criada com privilégio de Admin)
Filename: "schtasks.exe"; Parameters: "/Delete /TN RoboPolare_ActivityWatch /F"; Flags: runhidden
Filename: "{app}\activitywatch\aw-qt.exe"; Flags: nowait runasoriginaluser skipifsilent; Check: ShouldStartBundledAW
Filename: "{app}\RoboPolare.exe"; Description: "Abrir o Robô Polare agora"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "taskkill.exe"; Parameters: "/F /IM RoboPolare.exe"; Flags: runhidden; RunOnceId: "KillRoboPolare"
Filename: "schtasks.exe"; Parameters: "/Delete /TN RoboPolare_ColetaSemanal /F"; Flags: runhidden; RunOnceId: "DeleteColetaTask"

[Code]
function IsSystemAWInstalled(): Boolean;
var
  ExistingRunValue: String;
begin
  Result := False;

  if FileExists(ExpandConstant('{commonpf}\ActivityWatch\aw-qt.exe')) or
     FileExists('C:\Program Files\ActivityWatch\aw-qt.exe') then
  begin
    Result := True;
    Exit;
  end;

  if RegQueryStringValue(HKLM, 'Software\Microsoft\Windows\CurrentVersion\Run', 'ActivityWatch', ExistingRunValue) then
  begin
    if (Trim(ExistingRunValue) <> '') and
       (Pos(LowerCase(ExpandConstant('{app}\activitywatch\aw-qt.exe')), LowerCase(ExistingRunValue)) = 0) then
    begin
      Result := True;
      Exit;
    end;
  end;
end;

function ShouldRegisterBundledAW(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\activitywatch\aw-qt.exe')) and (not IsSystemAWInstalled());
end;

function ShouldStartBundledAW(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\activitywatch\aw-qt.exe')) and (not IsSystemAWInstalled());
end;
