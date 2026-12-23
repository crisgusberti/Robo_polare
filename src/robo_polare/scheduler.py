"""Agendamento semanal no Task Scheduler do Windows e notificações Toast."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from .paths import get_app_data_dir, is_frozen

TASK_NAME = "RoboPolare_ColetaSemanal"
CREATE_NO_WINDOW = 0x08000000

DIAS_SEMANA_PT: dict[str, str] = {
    "MON": "Segunda-feira",
    "TUE": "Terça-feira",
    "WED": "Quarta-feira",
    "THU": "Quinta-feira",
    "FRI": "Sexta-feira",
    "SAT": "Sábado",
    "SUN": "Domingo",
}

_DIAS_SEMANA_XML: dict[str, str] = {
    "MON": "Monday",
    "TUE": "Tuesday",
    "WED": "Wednesday",
    "THU": "Thursday",
    "FRI": "Friday",
    "SAT": "Saturday",
    "SUN": "Sunday",
}


def _ps_escape(texto: str) -> str:
    return texto.replace("'", "''")


def enviar_notificacao_windows(titulo: str, mensagem: str) -> None:
    """Envia notificação Toast do Windows 10/11 com fallback para NotifyIcon."""
    titulo_xml = _ps_escape(xml_escape(str(titulo)))
    mensagem_xml = _ps_escape(xml_escape(str(mensagem)))
    titulo_ps = _ps_escape(str(titulo))
    mensagem_ps = _ps_escape(str(mensagem))

    script = f"""
$ErrorActionPreference = 'Stop'
try {{
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
    $template = @"
<toast>
  <visual>
    <binding template="ToastGeneric">
      <text>{titulo_xml}</text>
      <text>{mensagem_xml}</text>
    </binding>
  </visual>
</toast>
"@
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    $appId = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\\WindowsPowerShell\\v1.0\\powershell.exe'
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast)
}} catch {{
    try {{
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $notify = New-Object System.Windows.Forms.NotifyIcon
        $notify.Icon = [System.Drawing.SystemIcons]::Information
        $notify.Visible = $true
        $notify.ShowBalloonTip(5000, '{titulo_ps}', '{mensagem_ps}', [System.Windows.Forms.ToolTipIcon]::Info)
        Start-Sleep -Seconds 6
        $notify.Dispose()
    }} catch {{}}
}}
"""
    try:
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script,
            ],
            creationflags=CREATE_NO_WINDOW,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except Exception:
        pass


def _validar_hora(hora: str) -> bool:
    return bool(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", hora.strip()))


def _resolver_comando_exec() -> tuple[str, str]:
    if is_frozen():
        return sys.executable, "--exportar-silencioso"

    exe_path = Path(sys.executable)
    pythonw = exe_path.parent / "pythonw.exe"
    comando = str(pythonw if pythonw.exists() else exe_path)
    script_principal = Path(__file__).resolve().parents[2] / "Robo_Polare.py"
    argumentos = f'"{script_principal}" --exportar-silencioso'
    return comando, argumentos


def _gerar_xml_tarefa(dia_xml: str, hora: str, comando: str, argumentos: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Coleta semanal automática de tarefas do Robô Polare.</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>2026-01-01T{hora}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByWeek>
        <DaysOfWeek>
          <{dia_xml} />
        </DaysOfWeek>
        <WeeksInterval>1</WeeksInterval>
      </ScheduleByWeek>
    </CalendarTrigger>
  </Triggers>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{xml_escape(comando)}</Command>
      <Arguments>{xml_escape(argumentos)}</Arguments>
    </Exec>
  </Actions>
</Task>
"""


def ativar_agendamento(dia_semana: str = "FRI", hora: str = "16:30") -> tuple[bool, str]:
    """Cria ou atualiza a tarefa agendada semanal no Task Scheduler do Windows."""
    dia = (dia_semana or "").strip().upper()
    if dia not in _DIAS_SEMANA_XML:
        return False, f"Dia da semana inválido: {dia_semana}"

    hora_limpa = (hora or "").strip()
    if not _validar_hora(hora_limpa):
        return False, f"Horário inválido (use HH:MM): {hora}"

    comando, argumentos = _resolver_comando_exec()
    xml_conteudo = _gerar_xml_tarefa(
        _DIAS_SEMANA_XML[dia], hora_limpa, comando, argumentos
    )
    xml_path = get_app_data_dir() / "task_schedule.xml"
    xml_path.write_text(xml_conteudo, encoding="utf-16")

    try:
        proc = subprocess.run(
            [
                "schtasks.exe",
                "/Create",
                "/TN",
                TASK_NAME,
                "/XML",
                str(xml_path),
                "/F",
            ],
            creationflags=CREATE_NO_WINDOW,
            capture_output=True,
            text=True,
        )
    except Exception as exc:
        return False, f"Erro ao executar schtasks.exe: {exc}"

    if proc.returncode == 0:
        nome_dia = DIAS_SEMANA_PT.get(dia, dia)
        return True, f"Agendamento ativado para {nome_dia} às {hora_limpa}."

    detalhe = (proc.stderr or proc.stdout or "").strip()
    return False, detalhe or "Falha ao criar tarefa agendada."


def desativar_agendamento() -> tuple[bool, str]:
    """Remove a tarefa agendada do Task Scheduler do Windows."""
    try:
        proc = subprocess.run(
            ["schtasks.exe", "/Delete", "/TN", TASK_NAME, "/F"],
            creationflags=CREATE_NO_WINDOW,
            capture_output=True,
            text=True,
        )
    except Exception as exc:
        return False, f"Erro ao executar schtasks.exe: {exc}"

    if proc.returncode == 0:
        return True, "Agendamento desativado com sucesso."

    detalhe = (proc.stderr or proc.stdout or "").strip()
    return False, detalhe or "Falha ao remover tarefa agendada."


def consultar_agendamento() -> bool:
    """Retorna True se a tarefa agendada estiver registrada no Windows."""
    try:
        proc = subprocess.run(
            ["schtasks.exe", "/Query", "/TN", TASK_NAME],
            creationflags=CREATE_NO_WINDOW,
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0
    except Exception:
        return False
