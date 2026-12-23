"""Caminhos de dados, recursos e logging seguro para execução em janela."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

APP_NAME = "RoboPolare"
APP_VERSION = "2.0.0"


def is_frozen() -> bool:
    """Retorna True quando executado como executável empacotado (PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def get_app_data_dir() -> Path:
    """Retorna o diretório de dados do aplicativo e garante a existência de `logs`."""
    override = os.environ.get("ROBO_POLARE_APPDATA")
    if override:
        base = Path(override)
    else:
        appdata = os.environ.get("APPDATA", str(Path.home()))
        base = Path(appdata) / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    (base / "logs").mkdir(parents=True, exist_ok=True)
    return base


def get_config_path() -> Path:
    """Retorna o caminho do arquivo de configuração criptografado."""
    return get_app_data_dir() / "config.json"


def get_tasks_path() -> Path:
    """Retorna o caminho do arquivo de tarefas da semana."""
    return get_app_data_dir() / "tarefas_semana.txt"


def get_raw_log_path() -> Path:
    """Retorna o caminho do arquivo de resumo bruto."""
    return get_app_data_dir() / "resumo_bruto.txt"


def get_exec_log_path() -> Path:
    """Retorna o caminho do arquivo de log de execução."""
    return get_app_data_dir() / "logs" / "robo_polare.log"


def get_resource_path(rel_path: str) -> Path:
    """Resolve o caminho de um recurso em desenvolvimento ou empacotado via PyInstaller."""
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / rel_path
    return Path(__file__).resolve().parents[2] / rel_path


def registrar_log(msg: str) -> None:
    """Registra mensagem com timestamp no log em disco e no stdout se disponível."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linha = f"[{timestamp}] {msg}"

    if sys.stdout is not None:
        try:
            print(linha, flush=True)
        except Exception:
            pass

    try:
        log_path = get_exec_log_path()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(linha + "\n")
    except Exception:
        pass
