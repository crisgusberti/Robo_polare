"""Resumo de atividades semanais via Google Gemini ou fallback local determinístico."""

from __future__ import annotations

from datetime import datetime
import json
import re
import time
from typing import Callable
import urllib.error
import urllib.parse
import urllib.request

from robo_polare.activitywatch import (
    PeriodoSemana,
    calcular_periodo,
    coletar_eventos_aw,
    iniciar_activitywatch,
    verificar_status_aw,
)
from robo_polare.config import AppConfig
from robo_polare.paths import get_raw_log_path, get_tasks_path, registrar_log

MODELOS_GEMINI = [
    "gemini-3.8-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
]

_SUFIXOS_NAVEGADOR_RE = re.compile(
    r"\s*[-–—]\s*(?:Google Chrome|Microsoft[\u200b\s]*Edge|Mozilla Firefox|Brave|Opera)\s*$",
    re.IGNORECASE,
)

_GLPI_RES = (
    re.compile(r"\bGLPI\s*(?:[-:#]?\s*)?(\d{3,})\s*[-–—:]?\s*(.*)", re.IGNORECASE),
    re.compile(r"\bID\s*(\d{3,})\b.*?\bGLPI\b\s*[-–—:]?\s*(.*)", re.IGNORECASE),
)

_MEET_RE = re.compile(
    r"\bMeet\s*:\s*(.+?)(?:\s*[-–—]\s*Google Chrome|\s*[-–—]\s*Microsoft[\u200b\s]*Edge|\s*[-–—]\s*Mozilla Firefox|$)",
    re.IGNORECASE,
)

_CHAT_RE = re.compile(
    r"(?:Google Chat|chat\.google\.com)\s*[-–—:]?\s*(.*)|^(.+?)\s*[-–—]\s*Google Chat",
    re.IGNORECASE,
)

_SISTEMAS_RELEVANTES = (
    "sigaa",
    "sipac",
    "sigadmin",
    "sigrh",
    "suap",
    "google docs",
    "documentos google",
    "google sheets",
    "planilhas google",
    "google slides",
    "apresentações google",
    "google drive",
    "moodle",
    "polare",
    "sei",
    "dbeaver",
    "libreoffice",
    "microsoft word",
    "microsoft excel",
    "excel",
    "word",
    "acrobat",
    "pdf",
    ".docx",
    ".xlsx",
    ".ods",
    ".odt",
    ".pdf",
    ".sql",
    "vs code",
    "visual studio code",
)

_APPS_DOCUMENTO = {
    "winword.exe",
    "excel.exe",
    "powerpnt.exe",
    "soffice.bin",
    "swriter.exe",
    "scalc.exe",
    "simpress.exe",
    "dbeaver.exe",
    "acrobat.exe",
    "acrord32.exe",
    "foxitreader.exe",
    "foxitpdfreader.exe",
    "code.exe",
}

_TERMOS_IGNORAR_LOCAL = (
    "robô polare",
    "robo polare",
    "nova guia",
    "new tab",
    "caixa de entrada",
    "inbox",
    "gmail",
    "webmail",
    "google chat",
    "meet:",
    "google meet",
    "configurações",
    "settings",
    "download",
    "histórico",
    "extensions",
    "extensões",
)


def _emitir_log(msg: str, log_cb: Callable[[str], None] | None = None) -> None:
    registrar_log(msg)
    if log_cb is not None:
        log_cb(msg)


def _limpar_titulo_janela(titulo: str) -> str:
    limpo = titulo.replace("\u200b", "").strip()
    limpo = _SUFIXOS_NAVEGADOR_RE.sub("", limpo).strip()
    # Remove prefixo de contagem não lida como "(3) "
    limpo = re.sub(r"^\(\d+\)\s*", "", limpo).strip()
    return limpo


def _normalizar_linhas_saida(texto: str) -> str:
    """Remove cercas de markdown e garante formato '- ...;' em todas as linhas não vazias."""
    linhas_limpas: list[str] = []
    for raw in texto.splitlines():
        linha = raw.strip()
        if not linha:
            continue
        if linha.startswith("```"):
            continue
        linha = re.sub(r"^(?:[-*•]+|\d+[.)])\s*", "", linha).strip()
        if not linha:
            continue
        linha = linha.rstrip(".,;:").strip()
        if not linha:
            continue
        linhas_limpas.append(f"- {linha};")
    return "\n".join(linhas_limpas)


def testar_chave_gemini(api_key: str) -> tuple[bool, str]:
    """Valida rapidamente uma chave de API do Google Gemini."""
    chave = (api_key or "").strip()
    if not chave:
        return False, "❌ Informe uma chave de API do Gemini antes de testar."

    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={urllib.parse.quote(chave)}"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                return True, "✅ Chave do Gemini válida e pronta para uso!"
            return (
                False,
                f"❌ Chave inválida ou sem permissão (HTTP {resp.status}).",
            )
    except urllib.error.HTTPError as exc:
        if exc.code in (400, 401, 403):
            return (
                False,
                "❌ Chave inválida ou sem permissão. Verifique se copiou a chave completa no Google AI Studio.",
            )
        return False, f"❌ Erro ao validar chave no Gemini (HTTP {exc.code})."
    except urllib.error.URLError as exc:
        return False, f"❌ Falha de conexão com a API do Gemini: {exc.reason}"
    except Exception as exc:
        return False, f"❌ Erro inesperado ao testar a chave do Gemini: {exc}"


def montar_prompt_gemini(log_bruto: str, cfg: AppConfig) -> str:
    """Monta prompt dinâmico e genérico para resumir atividades semanais sem dados fixos."""
    setor = (cfg.setor or "").strip() or "setor administrativo/acadêmico do IFRS"
    emails = [e.strip() for e in (cfg.emails_institucionais or []) if e.strip()]

    regras: list[str] = [
        "Retorne APENAS texto puro (sem markdown, sem blocos de código, sem títulos, sem introdução e sem conclusão).",
        "Cada linha deve começar com '- ' e terminar obrigatoriamente com ';'.",
        "Agrupe atividades repetidas e elimine ruídos pessoais, abas genéricas de navegador, telas de bloqueio e pausas.",
        "Escreva em português formal, objetivo e claro, adequado para prestação de contas semanal no Polare.",
    ]

    if emails:
        lista_emails = ", ".join(emails)
        regras.append(
            f"A PRIMEIRA linha do resumo deve ser exatamente: "
            f"- Atendimento e encaminhamento das demandas recebidas pelos e-mails institucionais ({lista_emails});"
        )
        regras.append(
            "Inclua também linhas específicas resumindo os assuntos/demandas de e-mail relevantes que aparecerem no log."
        )

    if cfg.usar_padrao_glpi:
        regras.append(
            "Para chamados GLPI identificados com número, padronize no formato: - GLPI <número> - <assunto resumido>; "
            "(sem duplicar o mesmo número)."
        )

    if cfg.usar_padrao_meet:
        regras.append(
            "Para reuniões no Google Meet, padronize no formato: - Meet - <nome da reunião ou pauta>; "
            "(sem duplicar a mesma reunião)."
        )

    if cfg.usar_padrao_chat:
        regras.append(
            "Se houver atendimentos via Google Chat, coloque como ÚLTIMA linha uma contagem única de conversas/salas "
            "institucionais distintas, no formato: - Chat - Atendimentos na semana: <N> conversas/salas institucionais;"
        )

    extras = (cfg.instrucoes_extras or "").strip()
    if extras:
        regras.append(f"Instruções adicionais do usuário: {extras}")

    regras_txt = "\n".join(f"- {r}" for r in regras)
    return (
        f"Você é um assistente que elabora o resumo semanal de atividades de um servidor "
        f"lotado em: {setor}.\n\n"
        f"Com base no registro de uso de computador abaixo (formato '[minutos] aplicativo - título da janela'), "
        f"produza uma lista objetiva das tarefas institucionais realizadas na semana.\n\n"
        f"Regras obrigatórias:\n{regras_txt}\n\n"
        f"Registro de atividades:\n{log_bruto}"
    )


def resumir_com_gemini(
    log_bruto: str,
    cfg: AppConfig,
    log_cb: Callable[[str], None] | None = None,
) -> str:
    """Envia o log filtrado à API do Google Gemini com fallback entre modelos e retry em 429/503."""
    api_key = (cfg.gemini_api_key or "").strip()
    if not api_key:
        raise ValueError(
            "Chave da API do Gemini não configurada. Informe a chave nas configurações ou use o modo local."
        )

    prompt = montar_prompt_gemini(log_bruto, cfg)
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    body = json.dumps(payload).encode("utf-8")

    ultimo_erro = "Nenhum modelo Gemini respondeu."
    for modelo in MODELOS_GEMINI:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{modelo}:generateContent?key={urllib.parse.quote(api_key)}"
        )
        for tentativa in range(2):
            _emitir_log(
                f"Solicitando resumo ao Gemini ({modelo}, tentativa {tentativa + 1})...",
                log_cb,
            )
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    dados = json.loads(resp.read().decode("utf-8"))
                candidatos = dados.get("candidates") or []
                if not candidatos:
                    ultimo_erro = f"Modelo {modelo} retornou resposta vazia."
                    break
                partes = (candidatos[0].get("content") or {}).get("parts") or []
                texto = "".join(str(p.get("text") or "") for p in partes).strip()
                normalizado = _normalizar_linhas_saida(texto)
                if not normalizado:
                    ultimo_erro = f"Modelo {modelo} não retornou linhas válidas."
                    break
                return normalizado
            except urllib.error.HTTPError as exc:
                if exc.code in (400, 401, 403):
                    raise RuntimeError(
                        "Chave da API do Gemini inválida ou sem permissão. "
                        "Verifique sua chave no Google AI Studio ou altere para o modo local."
                    ) from exc
                if exc.code in (429, 503):
                    ultimo_erro = (
                        f"Modelo {modelo} temporariamente indisponível/limite atingido (HTTP {exc.code})."
                    )
                    if tentativa == 0:
                        time.sleep(2.0)
                        continue
                    break
                if exc.code == 404:
                    ultimo_erro = f"Modelo {modelo} não disponível nesta conta (HTTP 404)."
                    break
                ultimo_erro = f"Erro HTTP {exc.code} no modelo {modelo}."
                break
            except urllib.error.URLError as exc:
                ultimo_erro = f"Erro de conexão com Gemini ({modelo}): {exc.reason}"
                break
            except Exception as exc:
                ultimo_erro = f"Erro inesperado ao chamar {modelo}: {exc}"
                break

    raise RuntimeError(
        f"Não foi possível gerar o resumo com o Gemini. {ultimo_erro}"
    )


def _eh_atividade_relevante(app_low: str, titulo_limpo: str) -> bool:
    if not titulo_limpo or len(titulo_limpo) < 4:
        return False
    titulo_low = titulo_limpo.lower()
    if any(termo in titulo_low for termo in _TERMOS_IGNORAR_LOCAL):
        return False
    if app_low in _APPS_DOCUMENTO:
        return True
    return any(sist in titulo_low for sist in _SISTEMAS_RELEVANTES)


def _extrair_glpi(titulo_limpo: str) -> tuple[str, str] | None:
    for padrao in _GLPI_RES:
        match = padrao.search(titulo_limpo)
        if match:
            numero = match.group(1).strip()
            assunto = (match.group(2) or "").strip()
            assunto = re.sub(r"^\s*[-–—:|]+\s*", "", assunto)
            assunto = re.sub(r"\s*[-–—|]*\s*GLPI\s*$", "", assunto, flags=re.IGNORECASE).strip()
            if not assunto:
                assunto = "Atendimento de chamado"
            return numero, assunto
    return None


def _extrair_chat_contato(titulo_limpo: str) -> str | None:
    match = _CHAT_RE.search(titulo_limpo)
    if not match:
        return None
    contato = (match.group(1) or match.group(2) or "").strip()
    contato = re.sub(r"\s*[-–—|]*\s*(?:Google Chat|Chat)\s*$", "", contato, flags=re.IGNORECASE).strip()
    return contato or "Conversa institucional"


def resumir_localmente(eventos: list[dict], cfg: AppConfig) -> str:
    """Gera resumo determinístico em texto '- ...;' sem uso de IA externa."""
    linhas: list[str] = []

    emails = [e.strip() for e in (cfg.emails_institucionais or []) if e.strip()]
    if emails:
        linhas.append(
            f"- Atendimento e encaminhamento das demandas recebidas pelos e-mails institucionais ({', '.join(emails)});"
        )

    glpis: dict[str, str] = {}
    meets: dict[str, str] = {}
    chat_contatos: set[str] = set()
    documentos: list[str] = []
    documentos_vistos: set[str] = set()

    for ev in eventos:
        app_low = str(ev.get("app") or "").strip().lower()
        titulo_bruto = str(ev.get("title") or "").strip()
        titulo_limpo = _limpar_titulo_janela(titulo_bruto)
        if not titulo_limpo:
            continue

        # 1. GLPI
        if "glpi" in titulo_limpo.lower():
            if cfg.usar_padrao_glpi:
                info_glpi = _extrair_glpi(titulo_limpo)
                if info_glpi:
                    num, assunto = info_glpi
                    atual = glpis.get(num, "")
                    if not atual or (atual == "Atendimento de chamado" and assunto != "Atendimento de chamado"):
                        glpis[num] = assunto
            continue

        # 2. Google Meet
        if "meet:" in titulo_limpo.lower() or "meet.google.com" in titulo_limpo.lower():
            if cfg.usar_padrao_meet:
                match_meet = _MEET_RE.search(titulo_bruto)
                if match_meet:
                    nome_meet = _limpar_titulo_janela(match_meet.group(1))
                    if nome_meet and nome_meet.lower() not in meets:
                        meets[nome_meet.lower()] = nome_meet
            continue

        # 3. Google Chat
        if "google chat" in titulo_limpo.lower() or "chat.google.com" in titulo_limpo.lower():
            if cfg.usar_padrao_chat:
                contato = _extrair_chat_contato(titulo_limpo)
                if contato:
                    chat_contatos.add(contato.lower())
            continue

        # 4. Atividades/documentos relevantes
        if _eh_atividade_relevante(app_low, titulo_limpo):
            chave_doc = titulo_limpo.lower()
            if chave_doc not in documentos_vistos and len(documentos) < 15:
                documentos_vistos.add(chave_doc)
                documentos.append(titulo_limpo)

    for num, assunto in glpis.items():
        linhas.append(f"- GLPI {num} - {assunto};")

    for nome_meet in meets.values():
        linhas.append(f"- Meet - {nome_meet};")

    for doc in documentos:
        linhas.append(f"- Atividade/Documento: {doc};")

    if cfg.usar_padrao_chat and chat_contatos:
        total = len(chat_contatos)
        linhas.append(
            f"- Chat - Atendimentos na semana: {total} conversas/salas institucionais;"
        )

    if not linhas:
        linhas.append("- Atividades administrativas e atendimento institucional da semana;")

    return "\n".join(linhas)


def executar_coleta_e_resumo(
    cfg: AppConfig,
    chave_periodo: str = "auto",
    inicio_custom: datetime | None = None,
    fim_custom: datetime | None = None,
    log_cb: Callable[[str], None] | None = None,
) -> tuple[PeriodoSemana, list[str]]:
    """Orquestra verificação do ActivityWatch, coleta, resumo e gravação em disco."""
    ativo, msg_status = verificar_status_aw()
    if not ativo:
        _emitir_log(
            f"ActivityWatch não detectado ({msg_status}). Tentando iniciar automaticamente...",
            log_cb,
        )
        ok_inicio, msg_inicio = iniciar_activitywatch()
        if not ok_inicio:
            raise RuntimeError(msg_inicio)
        _emitir_log(msg_inicio, log_cb)

    periodo = calcular_periodo(
        chave=chave_periodo,
        inicio_custom=inicio_custom,
        fim_custom=fim_custom,
    )
    _emitir_log(
        f"Coletando eventos do período '{periodo.titulo_entrega}' "
        f"({periodo.inicio:%d/%m/%Y %H:%M} até {periodo.fim:%d/%m/%Y %H:%M})...",
        log_cb,
    )

    eventos, log_formatado = coletar_eventos_aw(periodo)
    raw_path = get_raw_log_path()
    raw_path.write_text(log_formatado, encoding="utf-8")
    _emitir_log(
        f"Coleta concluída: {len(eventos)} evento(s) filtrado(s) salvo(s) em {raw_path}.",
        log_cb,
    )

    modo = (cfg.modo_resumo or "gemini").strip().lower()
    if modo == "local":
        _emitir_log("Gerando resumo determinístico local (sem IA)...", log_cb)
        texto_resumo = resumir_localmente(eventos, cfg)
    else:
        _emitir_log("Gerando resumo inteligente via Google Gemini...", log_cb)
        texto_resumo = resumir_com_gemini(log_formatado, cfg, log_cb=log_cb)

    tasks_path = get_tasks_path()
    tasks_path.write_text(texto_resumo, encoding="utf-8")
    linhas_lista = [ln.strip() for ln in texto_resumo.splitlines() if ln.strip()]
    _emitir_log(
        f"Resumo salvo com {len(linhas_lista)} tarefa(s) em {tasks_path}.",
        log_cb,
    )
    return periodo, linhas_lista
