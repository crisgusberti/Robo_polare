"""Integração com ActivityWatch e cálculo de períodos semanais."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

AW_URL = "http://localhost:5600/api/0"

_APPS_IGNORADOS = {
    "lockapp.exe",
    "logonui.exe",
    "searchhost.exe",
    "shellexperiencehost.exe",
    "startmenuexperiencehost.exe",
    "zapfast.exe",
    "whatsapp.exe",
    "spotify.exe",
    "steam.exe",
}

_PADROES_TITULO_SENSIVEL = (
    re.compile(r"windows default lock screen", re.IGNORECASE),
    re.compile(r"@gmail\.com", re.IGNORECASE),
    re.compile(r"@hotmail\.com", re.IGNORECASE),
    re.compile(r"@outlook\.com", re.IGNORECASE),
    re.compile(r"@yahoo\.com", re.IGNORECASE),
    re.compile(r"\bwhatsapp\b", re.IGNORECASE),
    re.compile(r"google password manager", re.IGNORECASE),
    re.compile(r"gerenciador de senhas", re.IGNORECASE),
    re.compile(r"\bbitwarden\b", re.IGNORECASE),
    re.compile(r"\b1password\b", re.IGNORECASE),
    re.compile(r"\bkeepass\b", re.IGNORECASE),
    re.compile(r"youtube music", re.IGNORECASE),
    re.compile(r"\bnetflix\b", re.IGNORECASE),
    re.compile(r"prime video", re.IGNORECASE),
)

_CREATE_DETACHED_FLAGS = 0x00000008 | 0x00000200 | 0x08000000


@dataclass
class PeriodoSemana:
    chave: str  # "semana_atual" | "semana_passada" | "personalizado"
    inicio: datetime
    fim: datetime
    segunda_ref: datetime
    sexta_ref: datetime
    titulo_entrega: str  # e.g. "Tarefas da semana de 21/12 a 25/12"
    data_fim_str: str  # today's date "DD/MM/YYYY"


def sugerir_chave_periodo_padrao(ref: datetime | None = None) -> str:
    """Retorna 'semana_passada' na segunda/terça-feira e 'semana_atual' nos demais dias."""
    agora = ref or datetime.now()
    return "semana_passada" if agora.weekday() in (0, 1) else "semana_atual"


def calcular_periodo(
    chave: str = "auto",
    inicio_custom: datetime | None = None,
    fim_custom: datetime | None = None,
    ref: datetime | None = None,
) -> PeriodoSemana:
    """Calcula janela de coleta do ActivityWatch sincronizada com o título da entrega no Polare."""
    agora = ref or datetime.now()
    chave_resolvida = sugerir_chave_periodo_padrao(agora) if chave == "auto" else chave
    data_fim_str = agora.strftime("%d/%m/%Y")

    segunda_atual = (agora - timedelta(days=agora.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    if chave_resolvida == "semana_atual":
        segunda_ref = segunda_atual
        sexta_ref = segunda_ref + timedelta(days=4)
        inicio = segunda_ref
        fim = agora
        titulo = f"Tarefas da semana de {segunda_ref:%d/%m} a {sexta_ref:%d/%m}"
    elif chave_resolvida == "semana_passada":
        segunda_ref = segunda_atual - timedelta(days=7)
        sexta_ref = segunda_ref + timedelta(days=4)
        inicio = segunda_ref
        fim = (segunda_ref + timedelta(days=6)).replace(
            hour=23, minute=59, second=59, microsecond=0
        )
        titulo = f"Tarefas da semana de {segunda_ref:%d/%m} a {sexta_ref:%d/%m}"
    elif chave_resolvida == "personalizado":
        if inicio_custom is None or fim_custom is None:
            raise ValueError(
                "Para período 'personalizado', inicio_custom e fim_custom são obrigatórios."
            )
        inicio = inicio_custom
        fim = fim_custom
        if inicio > fim:
            raise ValueError("A data inicial não pode ser posterior à data final.")
        segunda_ref = inicio
        sexta_ref = fim
        titulo = f"Tarefas de {inicio:%d/%m} a {fim:%d/%m}"
    else:
        raise ValueError(f"Chave de período inválida: {chave_resolvida!r}")

    return PeriodoSemana(
        chave=chave_resolvida,
        inicio=inicio,
        fim=fim,
        segunda_ref=segunda_ref,
        sexta_ref=sexta_ref,
        titulo_entrega=titulo,
        data_fim_str=data_fim_str,
    )


def verificar_status_aw(timeout: float = 2.0) -> tuple[bool, str]:
    """Verifica se a API local do ActivityWatch está respondendo."""
    req = urllib.request.Request(f"{AW_URL}/buckets/", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return True, "ActivityWatch ativo e monitorando"
            return False, f"ActivityWatch respondeu com status HTTP {resp.status}"
    except urllib.error.URLError as exc:
        return False, f"ActivityWatch não está respondendo ({exc.reason})"
    except Exception as exc:
        return False, f"Erro ao consultar ActivityWatch: {exc}"


def localizar_executavel_aw() -> Path | None:
    """Procura o executável aw-qt.exe nos locais padrão e no bundle do instalador."""
    candidatos: list[Path] = [
        Path(sys.executable).resolve().parent / "activitywatch" / "aw-qt.exe",
        Path(r"C:\Program Files\Robo Polare\activitywatch\aw-qt.exe"),
        Path(r"C:\Program Files\ActivityWatch\aw-qt.exe"),
        Path(r"C:\Program Files (x86)\ActivityWatch\aw-qt.exe"),
    ]
    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        base = Path(local_app_data)
        candidatos.append(base / "Programs" / "activitywatch" / "aw-qt.exe")
        candidatos.append(base / "activitywatch" / "aw-qt.exe")

    for caminho in candidatos:
        if caminho.is_file():
            return caminho
    return None


def iniciar_activitywatch(aguardar_seg: float = 10.0) -> tuple[bool, str]:
    """Inicia o ActivityWatch em segundo plano se ainda não estiver ativo."""
    ativo, msg = verificar_status_aw()
    if ativo:
        return True, msg

    exe = localizar_executavel_aw()
    if exe is None:
        return (
            False,
            "Executável do ActivityWatch (aw-qt.exe) não encontrado no computador.",
        )

    try:
        kwargs: dict = {
            "cwd": str(exe.parent),
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
        }
        if os.name == "nt":
            kwargs["creationflags"] = _CREATE_DETACHED_FLAGS
        subprocess.Popen([str(exe)], **kwargs)
    except Exception as exc:
        return False, f"Falha ao iniciar o ActivityWatch ({exe}): {exc}"

    limite = time.monotonic() + max(0.5, aguardar_seg)
    while time.monotonic() < limite:
        ativo, msg = verificar_status_aw(timeout=1.5)
        if ativo:
            return True, "ActivityWatch iniciado com sucesso e monitorando"
        time.sleep(0.5)

    return (
        False,
        f"ActivityWatch foi iniciado, mas não respondeu em {aguardar_seg:.0f}s.",
    )


def filtrar_privacidade_eventos(eventos: list[dict]) -> list[dict]:
    """Remove ruídos de sistema e dados pessoais/sensíveis antes de salvar ou enviar à IA."""
    filtrados: list[dict] = []
    for ev in eventos:
        app = str(ev.get("app") or "").strip()
        title = str(ev.get("title") or "").strip()
        app_low = app.lower()

        if app_low in _APPS_IGNORADOS:
            continue
        if app_low == "explorer.exe" and not title:
            continue
        if any(padrao.search(title) for padrao in _PADROES_TITULO_SENSIVEL):
            continue

        filtrados.append(ev)
    return filtrados


def _formatar_iso_aw(dt: datetime) -> str:
    """Converte datetime em string ISO-8601 com fuso horário para a API do ActivityWatch."""
    if dt.tzinfo is None:
        return dt.astimezone().isoformat()
    return dt.isoformat()


def _executar_query_aw(query_lines: list[str], timeperiod: str, timeout: float = 30.0) -> list[dict]:
    """Executa uma query no endpoint /query/ do ActivityWatch."""
    payload = {
        "timeperiods": [timeperiod],
        "query": query_lines,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{AW_URL}/query/",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resultado = json.loads(resp.read().decode("utf-8"))
    if isinstance(resultado, list) and resultado and isinstance(resultado[0], list):
        return resultado[0]
    return []


def _buscar_buckets_aw(timeout: float = 10.0) -> dict:
    req = urllib.request.Request(f"{AW_URL}/buckets/", method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _normalizar_eventos_aw(itens: list[dict], duracao_min_seg: int) -> list[dict]:
    """Converte retorno bruto do ActivityWatch para estrutura padronizada e filtrada."""
    eventos: list[dict] = []
    for item in itens:
        dur = float(item.get("duration") or 0.0)
        if dur < duracao_min_seg:
            continue
        dados = item.get("data") or {}
        app = str(dados.get("app") or "").strip()
        title = str(dados.get("title") or "").strip()
        eventos.append(
            {
                "minutos": round(dur / 60.0),
                "duracao_seg": dur,
                "app": app,
                "title": title,
            }
        )
    return filtrar_privacidade_eventos(eventos)


def coletar_eventos_aw(
    periodo: PeriodoSemana, duracao_min_seg: int = 60
) -> tuple[list[dict], str]:
    """Coleta eventos de janela (interseccionados com não-AFK quando disponível)."""
    buckets = _buscar_buckets_aw()
    bucket_window = next(
        (b for b in buckets if b.startswith("aw-watcher-window_")), None
    )
    if not bucket_window:
        raise RuntimeError(
            "Nenhum bucket 'aw-watcher-window_*' encontrado no ActivityWatch."
        )
    bucket_afk = next((b for b in buckets if b.startswith("aw-watcher-afk_")), None)

    timeperiod = f"{_formatar_iso_aw(periodo.inicio)}/{_formatar_iso_aw(periodo.fim)}"

    itens: list[dict] = []
    if bucket_afk:
        query_afk = [
            f'events = query_bucket("{bucket_window}");',
            f'afk = query_bucket("{bucket_afk}");',
            'not_afk = filter_keyvals(afk, "status", ["not-afk"]);',
            "events = filter_period_intersect(events, not_afk);",
            'merged = merge_events_by_keys(events, ["app", "title"]);',
            "RETURN = sort_by_duration(merged);",
        ]
        try:
            itens = _executar_query_aw(query_afk, timeperiod)
        except Exception:
            itens = []

    if not itens:
        query_window = [
            f'events = query_bucket("{bucket_window}");',
            'merged = merge_events_by_keys(events, ["app", "title"]);',
            "RETURN = sort_by_duration(merged);",
        ]
        itens = _executar_query_aw(query_window, timeperiod)

    eventos_filtrados = _normalizar_eventos_aw(itens, duracao_min_seg)
    linhas_log = [
        f"[{ev['minutos']} min] {ev['app']} - {ev['title']}" for ev in eventos_filtrados
    ]
    return eventos_filtrados, "\n".join(linhas_log)
