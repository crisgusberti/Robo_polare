"""Gerenciamento de configuração persistente e migração de arquivos legados."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .paths import get_config_path, get_tasks_path
from .security import desproteger_segredo, proteger_segredo


@dataclass
class AppConfig:
    """Configuração do aplicativo Robô Polare."""

    url_polare: str = "https://polare.ifrs.edu.br/polare/"
    usuario: str = ""
    senha: str = ""
    matricula: str = ""
    vinculo_unico: bool = False
    vinculo_texto: str = ""
    vinculo_href: str = ""
    plano_id: str = ""
    plano_texto: str = ""
    plano_href: str = ""
    processo_valor: str = ""
    processo_texto: str = ""
    atividade_valor: str = ""
    atividade_texto: str = ""
    status_padrao: str = "status2"  # "status2" = Em execução, "status3" = Concluída
    navegador_preferido: str = "auto"  # "auto" | "chrome" | "edge"
    modo_resumo: str = "gemini"  # "gemini" | "local"
    gemini_api_key: str = ""
    setor: str = ""
    emails_institucionais: list[str] = field(default_factory=list)
    usar_padrao_glpi: bool = True
    usar_padrao_meet: bool = True
    usar_padrao_chat: bool = True
    instrucoes_extras: str = ""
    coleta_automatica_ao_abrir: bool = True
    ultima_coleta_automatica: str = ""
    agendamento_ativo: bool = False
    agendamento_dia: str = "FRI"  # MON, TUE, WED, THU, FRI, SAT, SUN
    agendamento_hora: str = "16:30"
    onboarding_concluido: bool = False
    janela_largura: int = 940
    janela_altura: int = 780
    janela_maximizada: bool = False


def salvar_config(cfg: AppConfig, caminho: Path | None = None) -> Path:
    """Salva `AppConfig` em JSON UTF-8, criptografando `senha` e `gemini_api_key`."""
    destino = Path(caminho) if caminho is not None else get_config_path()
    destino.parent.mkdir(parents=True, exist_ok=True)

    dados = asdict(cfg)
    dados["senha"] = proteger_segredo(dados.get("senha") or "")
    dados["gemini_api_key"] = proteger_segredo(dados.get("gemini_api_key") or "")

    destino.write_text(
        json.dumps(dados, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return destino


def _migrar_tarefas_legadas() -> None:
    """Copia `Tarefas da Semana.txt` legado para o diretório de dados se ainda não existir."""
    origem = Path.cwd() / "Tarefas da Semana.txt"
    destino = get_tasks_path()
    if origem.exists() and not destino.exists():
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origem, destino)
        except Exception:
            pass


def carregar_config(
    caminho: Path | None = None,
    caminho_legado: Path | None = None,
) -> AppConfig:
    """Carrega configuração do disco, com descriptografia DPAPI e migração legada."""
    destino = Path(caminho) if caminho is not None else get_config_path()
    campos_validos = {f.name for f in fields(AppConfig)}

    if destino.exists():
        try:
            bruto = json.loads(destino.read_text(encoding="utf-8"))
        except Exception:
            return AppConfig()
        if not isinstance(bruto, dict):
            return AppConfig()

        filtrado = {k: v for k, v in bruto.items() if k in campos_validos}
        if "senha" in filtrado:
            filtrado["senha"] = desproteger_segredo(str(filtrado["senha"] or ""))
        if "gemini_api_key" in filtrado:
            filtrado["gemini_api_key"] = desproteger_segredo(
                str(filtrado["gemini_api_key"] or "")
            )
        if "emails_institucionais" in filtrado and not isinstance(
            filtrado["emails_institucionais"], list
        ):
            filtrado["emails_institucionais"] = []

        return AppConfig(**filtrado)

    appdata_override = bool(os.environ.get("ROBO_POLARE_APPDATA"))
    if caminho is None and not appdata_override:
        _migrar_tarefas_legadas()

    if caminho_legado is not None:
        legado = Path(caminho_legado)
    elif caminho is None and not appdata_override:
        legado = Path.cwd() / "config_acesso.json"
    else:
        legado = None

    if legado is not None and legado.exists():
        try:
            bruto_legado = json.loads(legado.read_text(encoding="utf-8"))
        except Exception:
            return AppConfig()
        if isinstance(bruto_legado, dict):
            cfg = AppConfig(
                usuario=str(bruto_legado.get("usuario") or ""),
                senha=str(bruto_legado.get("senha") or ""),
                gemini_api_key=str(bruto_legado.get("gemini_api_key") or ""),
                matricula=str(bruto_legado.get("matricula") or ""),
                onboarding_concluido=False,
            )
            salvar_config(cfg, caminho=destino)
            return cfg

    return AppConfig()
