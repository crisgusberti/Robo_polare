"""Utilitários leves de notificação nativa sem criação de subprocessos do sistema.

Evita chamadas ocultas a ``schtasks.exe`` ou ``powershell.exe -ExecutionPolicy Bypass``
que disparam falsos positivos comportamentais (``Behavior:Win32/Persistence.A!ml``)
no Microsoft Defender em executáveis PyInstaller não assinados com certificado EV.
"""

from __future__ import annotations

import ctypes

from .paths import registrar_log

TASK_NAME = "RoboPolare_ColetaSemanal"

DIAS_SEMANA_PT: dict[str, str] = {
    "MON": "Segunda-feira",
    "TUE": "Terça-feira",
    "WED": "Quarta-feira",
    "THU": "Quinta-feira",
    "FRI": "Sexta-feira",
    "SAT": "Sábado",
    "SUN": "Domingo",
}


def enviar_notificacao_windows(titulo: str, mensagem: str) -> None:
    """Registra o aviso no log e emite sinal sonoro suave via API Win32 nativa."""
    registrar_log(f"[Notificação] {titulo}: {mensagem}")
    try:
        if hasattr(ctypes, "windll") and hasattr(ctypes.windll, "user32"):
            ctypes.windll.user32.MessageBeep(0x00000040)  # MB_ICONINFORMATION
    except Exception:
        pass


def ativar_agendamento(dia_semana: str = "FRI", hora: str = "16:30") -> tuple[bool, str]:
    """Compatibilidade interna sem registrar persistência no Task Scheduler do Windows."""
    _ = (dia_semana, hora)
    return True, "Coleta automática ao abrir o aplicativo ativada."


def desativar_agendamento() -> tuple[bool, str]:
    """Compatibilidade interna sem invocar schtasks.exe."""
    return True, "Coleta automática ao abrir o aplicativo desativada."


def consultar_agendamento() -> bool:
    """Retorna False pois o modo v2.0.1+ utiliza coleta automática ao abrir sem schtasks."""
    return False
