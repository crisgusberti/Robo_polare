"""Automação do Polare (IFRS) via Selenium 4.

Gerencia driver nativo (Chrome com fallback para Microsoft Edge), login SSO
com detecção de credenciais inválidas e pausa para 2FA, descoberta interativa
de vínculos/processos/atividades e lançamento automatizado de entregas.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlparse

from selenium import webdriver
import selenium.webdriver.chrome.service  # noqa: F401
import selenium.webdriver.chrome.webdriver  # noqa: F401
import selenium.webdriver.common.selenium_manager  # noqa: F401
import selenium.webdriver.edge.service  # noqa: F401
import selenium.webdriver.edge.webdriver  # noqa: F401
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from robo_polare.config import AppConfig

LogCallback = Callable[[str], None]
Aguardar2FACallback = Callable[[str], bool]
ConfirmarSalvarCallback = Callable[[int, int], bool]
ProgressoCallback = Callable[[int, int], None]

MENSAGEM_ERRO_CREDENCIAIS = (
    "Usuário ou senha do Polare incorretos. Confira seus dados de acesso."
)
MENSAGEM_2FA = (
    "O login do IFRS solicitou verificação adicional (2FA/código) no navegador. "
    "Conclua a verificação na janela aberta e clique em Continuar."
)
MENSAGEM_SEM_PLANO_ATIVO = (
    "Nenhum Plano Individual ativo com opção '+ Cadastrar entrega' foi encontrado "
    "no seu Polare. Verifique se o seu plano de trabalho atual já está "
    "homologado/em execução."
)
MENSAGEM_ERRO_SERVIDOR_SSO = (
    "O servidor de autenticação do IFRS (autenticacao.ifrs.edu.br) retornou "
    "Erro 500 interno da instituição. Sua senha foi aceita, mas o SSO do IFRS "
    "está temporariamente instável — aguarde a normalização e tente novamente."
)

_TERMOS_ERRO_SSO = ("inválid", "invalid", "incorret", "invalid credentials")
_TERMOS_ERRO_SERVIDOR = (
    "http status 500",
    "internal server error",
    "502 bad gateway",
    "503 service unavailable",
    "504 gateway time-out",
)


@dataclass
class OpcaoSelect:
    """Representa uma opção válida de um campo ``<select>`` do Polare."""

    valor: str
    texto: str


@dataclass
class VinculoPolare:
    """Representa um cartão/link de vínculo institucional no Polare."""

    texto: str
    href: str


@dataclass
class PlanoPolare:
    """Representa um Plano Individual disponível no Polare para o vínculo atual."""

    id_plano: str
    texto: str
    href: str
    status: str = ""


@dataclass
class ResultadoLoginPolare:
    """Resultado do login SSO indicando se há vínculo único ou múltiplos."""

    vinculo_unico: bool
    vinculos: list[VinculoPolare]


def _log(log_cb: LogCallback | None, mensagem: str) -> None:
    if log_cb is not None:
        log_cb(mensagem)


def _configurar_opcoes_navegador(options: ChromeOptions | EdgeOptions) -> None:
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)


def criar_driver(
    preferencia: str = "auto",
    log_cb: LogCallback | None = None,
) -> webdriver.Remote:
    """Cria uma instância do WebDriver usando o Selenium Manager nativo.

    Args:
        preferencia: ``"chrome"``, ``"edge"`` ou ``"auto"`` (tenta Chrome e
            faz fallback automático para Microsoft Edge em caso de erro).
        log_cb: Callback opcional para registrar mensagens de status.
    """
    pref = (preferencia or "auto").strip().lower()

    if pref == "edge":
        _log(log_cb, "Iniciando Microsoft Edge...")
        edge_opts = EdgeOptions()
        _configurar_opcoes_navegador(edge_opts)
        return webdriver.Edge(options=edge_opts)

    if pref == "chrome":
        _log(log_cb, "Iniciando Google Chrome...")
        chrome_opts = ChromeOptions()
        _configurar_opcoes_navegador(chrome_opts)
        return webdriver.Chrome(options=chrome_opts)

    # Modo automático: tenta Chrome primeiro e faz fallback para Edge
    _log(log_cb, "Iniciando Google Chrome...")
    chrome_opts = ChromeOptions()
    _configurar_opcoes_navegador(chrome_opts)
    try:
        return webdriver.Chrome(options=chrome_opts)
    except WebDriverException as exc:
        _log(
            log_cb,
            f"Google Chrome indisponível ({exc.__class__.__name__}). "
            "Iniciando Microsoft Edge automaticamente...",
        )
        edge_opts = EdgeOptions()
        _configurar_opcoes_navegador(edge_opts)
        return webdriver.Edge(options=edge_opts)
    except Exception as exc:
        _log(
            log_cb,
            f"Não foi possível abrir o Google Chrome ({exc}). "
            "Tentando Microsoft Edge automaticamente...",
        )
        edge_opts = EdgeOptions()
        _configurar_opcoes_navegador(edge_opts)
        return webdriver.Edge(options=edge_opts)


def _esta_no_polare(url: str) -> bool:
    url_lower = (url or "").lower()
    if "polare" not in url_lower:
        return False
    return (
        "oauth" not in url_lower
        and "sso" not in url_lower
        and "/login" not in url_lower
        and "auth" not in urlparse(url_lower).path
    )


def _detectar_erro_login_sso(driver: Any) -> bool:
    """Verifica banners ou mensagens de erro de credenciais na tela de SSO."""
    try:
        encontrado = driver.execute_script(
            """
            const seletores = ['.alert-danger', '.kc-feedback-text', '#input-error'];
            for (const sel of seletores) {
                const els = document.querySelectorAll(sel);
                for (const el of els) {
                    const txt = (el.textContent || el.innerText || '').trim().toLowerCase();
                    if (txt.length > 0) return true;
                }
            }
            const bodyTxt = (document.body ? (document.body.innerText || document.body.textContent || '') : '').toLowerCase();
            const termos = ['inválid', 'incorret', 'invalid credentials'];
            return termos.some(t => bodyTxt.includes(t));
            """
        )
        return bool(encontrado)
    except Exception:
        pass

    try:
        page_source = (getattr(driver, "page_source", "") or "").lower()
        return any(termo in page_source for termo in _TERMOS_ERRO_SSO)
    except Exception:
        return False


def _detectar_erro_servidor_sso(driver: Any) -> bool:
    """Detecta páginas de erro 500/502/503/504 do Tomcat/proxy no SSO do IFRS."""
    try:
        titulo = (getattr(driver, "title", "") or "").lower()
        if isinstance(titulo, str) and any(t in titulo for t in _TERMOS_ERRO_SERVIDOR):
            return True
    except Exception:
        pass

    try:
        page_source = (getattr(driver, "page_source", "") or "")
        if isinstance(page_source, str):
            ps_lower = page_source.lower()
            return any(t in ps_lower for t in _TERMOS_ERRO_SERVIDOR)
    except Exception:
        pass
    return False


def _extrair_vinculos(driver: Any) -> list[VinculoPolare]:
    """Extrai vínculos disponíveis a partir dos links ``/polare/vinculos/``."""
    try:
        brutos = driver.execute_script(
            """
            const links = Array.from(document.querySelectorAll('a[href*="/polare/vinculos/"]'));
            return links.map(a => {
                const card = a.closest('[role="radio"], .card, li') || a.parentElement || a;
                const raw = (card.innerText || card.textContent || a.innerText || a.textContent || '');
                const texto = raw.replace(/\\s+/g, ' ').trim();
                return { texto: texto || a.href, href: a.href || a.getAttribute('href') || '' };
            });
            """
        )
    except Exception:
        brutos = None

    if isinstance(brutos, list):
        resultado: list[VinculoPolare] = []
        for item in brutos:
            if isinstance(item, dict):
                href = str(item.get("href", "")).strip()
                texto = re.sub(r"\s+", " ", str(item.get("texto", ""))).strip()
                if href:
                    resultado.append(VinculoPolare(texto=texto or href, href=href))
        if resultado:
            return resultado

    # Fallback via Selenium find_elements (útil também se execute_script não retornar lista)
    try:
        elementos = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/polare/vinculos/"]')
    except Exception:
        elementos = []

    vinculos: list[VinculoPolare] = []
    for el in elementos:
        href = (el.get_attribute("href") or "").strip()
        if not href:
            continue
        raw = getattr(el, "text", "") or ""
        texto = re.sub(r"\s+", " ", raw).strip() or href
        vinculos.append(VinculoPolare(texto=texto, href=href))
    return vinculos


def _esta_no_dashboard_polare(driver: Any) -> bool:
    """Detecta se o Polare já abriu no painel principal sem tela de vínculos."""
    try:
        url = (getattr(driver, "current_url", "") or "").lower()
        if "vinculos" in url:
            return False
        if any(p in url for p in ("entregas", "meus-planos", "planos-individuais")):
            return True
        tem_indicador = driver.execute_script(
            """
            if (document.querySelector('a[href*="/polare/vinculos/"]')) return false;
            return Boolean(
                document.querySelector('a[href*="/entregas"]') ||
                document.querySelector('a[href*="meus-planos"]') ||
                document.querySelector('a[href*="planos-individuais"]') ||
                document.querySelector('nav, .navbar, .sidebar')
            );
            """
        )
        return bool(tem_indicador)
    except Exception:
        return False


def fazer_login_sso(
    driver: Any,
    url_polare: str,
    usuario: str,
    senha: str,
    log_cb: LogCallback | None = None,
    aguardar_2fa_cb: Aguardar2FACallback | None = None,
) -> ResultadoLoginPolare:
    """Realiza login SSO no Polare, detecta senha inválida, pausa para 2FA e identifica vínculos."""
    wait = WebDriverWait(driver, 15)

    _log(log_cb, f"Acessando {url_polare}...")
    driver.get(url_polare)

    _log(log_cb, "Clicando em 'Logar Com'...")
    try:
        btn_logar = wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, "a.link-auth, a[href*='/oauth2/authorization']")
            )
        )
        btn_logar.click()
    except Exception:
        driver.execute_script(
            """
            const btn = document.querySelector("a.link-auth, a[href*='/oauth2/authorization']");
            if (btn) btn.click();
            """
        )

    _log(log_cb, "Preenchendo usuário e senha no SSO...")
    input_user = wait.until(EC.presence_of_element_located((By.ID, "username")))
    input_pass = wait.until(EC.presence_of_element_located((By.ID, "password")))
    input_user.clear()
    input_user.send_keys(usuario)
    input_pass.clear()
    input_pass.send_keys(senha)

    btn_entrar = driver.find_element(
        By.CSS_SELECTOR, "button.btn-login, button[name='submit']"
    )
    btn_entrar.click()
    _log(log_cb, "Credenciais enviadas. Aguardando retorno do SSO...")

    autenticado = False
    retentou_500 = False
    for _ in range(20):  # ~10 segundos
        url_atual = getattr(driver, "current_url", "") or ""
        if _esta_no_polare(url_atual):
            autenticado = True
            break
        if _detectar_erro_login_sso(driver):
            raise RuntimeError(MENSAGEM_ERRO_CREDENCIAIS)
        if _detectar_erro_servidor_sso(driver):
            if not retentou_500:
                retentou_500 = True
                _log(
                    log_cb,
                    "Servidor SSO retornou Erro 500. Tentando reconexão automática...",
                )
                try:
                    driver.get(url_polare)
                    btn_retry = wait.until(
                        EC.element_to_be_clickable(
                            (
                                By.CSS_SELECTOR,
                                "a.link-auth, a[href*='/oauth2/authorization']",
                            )
                        )
                    )
                    btn_retry.click()
                    time.sleep(1.5)
                    continue
                except Exception:
                    pass
            raise RuntimeError(MENSAGEM_ERRO_SERVIDOR_SSO)
        time.sleep(0.5)

    if not autenticado:
        if _detectar_erro_login_sso(driver):
            raise RuntimeError(MENSAGEM_ERRO_CREDENCIAIS)

        if aguardar_2fa_cb is None:
            raise RuntimeError(
                "Não foi possível concluir o login no Polare dentro do tempo limite. "
                "Verifique se há etapa de 2FA/captcha ativa no navegador."
            )

        _log(log_cb, "Aguardando conclusão da verificação adicional (2FA/código)...")
        continuar = aguardar_2fa_cb(MENSAGEM_2FA)
        if not continuar:
            raise RuntimeError("Verificação adicional (2FA) cancelada pelo usuário.")

        for _ in range(60):  # ~30 segundos após confirmação
            url_atual = getattr(driver, "current_url", "") or ""
            if _esta_no_polare(url_atual):
                autenticado = True
                break
            if _detectar_erro_login_sso(driver):
                raise RuntimeError(MENSAGEM_ERRO_CREDENCIAIS)
            time.sleep(0.5)

        if not autenticado:
            raise RuntimeError(
                "O navegador não retornou ao Polare após a verificação adicional. "
                "Tente novamente."
            )

    _log(log_cb, "Login confirmado. Verificando vínculos disponíveis...")

    for _ in range(12):  # até ~6 segundos
        vinculos = _extrair_vinculos(driver)
        if vinculos:
            _log(log_cb, f"{len(vinculos)} vínculo(s) encontrado(s) no Polare.")
            return ResultadoLoginPolare(vinculo_unico=False, vinculos=vinculos)
        if _esta_no_dashboard_polare(driver):
            _log(log_cb, "Vínculo único detectado (acesso direto ao painel).")
            return ResultadoLoginPolare(vinculo_unico=True, vinculos=[])
        time.sleep(0.5)

    # Última verificação antes de assumir vínculo único no painel
    vinculos = _extrair_vinculos(driver)
    if vinculos:
        return ResultadoLoginPolare(vinculo_unico=False, vinculos=vinculos)

    _log(log_cb, "Nenhum seletor de vínculo exibido; seguindo no painel principal.")
    return ResultadoLoginPolare(vinculo_unico=True, vinculos=[])


def _resolver_base_polare(driver: Any, fallback_url: str = "https://polare.ifrs.edu.br/polare") -> str:
    """Extrai a URL base ``https://<host>/polare`` a partir da sessão atual."""
    url_atual = getattr(driver, "current_url", "")
    if not isinstance(url_atual, str) or not url_atual.startswith(("http://", "https://")):
        url_atual = fallback_url
    parsed = urlparse(url_atual)
    if not parsed.scheme or not parsed.netloc:
        return fallback_url.rstrip("/")
    partes = [p for p in parsed.path.split("/") if p]
    prefixo = f"/{partes[0]}" if partes and "polare" in partes[0].lower() else "/polare"
    return f"{parsed.scheme}://{parsed.netloc}{prefixo}"


def _extrair_id_plano(texto_ou_url: str) -> str:
    """Extrai o código numérico do Plano Individual a partir de URL ou string."""
    bruto = (texto_ou_url or "").strip()
    if not bruto:
        return ""
    if bruto.isdigit():
        return bruto
    m = re.search(
        r"/planos-individuais/(?:view/|edit/|impressao/|excel/|delete/)?(\d+)(?:/|\?|$)",
        bruto,
    )
    if m:
        return m.group(1)
    m_cod = re.search(r"(?:c[óo]digo|id|#)\s*(\d+)\b", bruto, flags=re.IGNORECASE)
    if m_cod:
        return m_cod.group(1)
    return ""


def _prioridade_status_plano(status_ou_texto: str) -> int:
    """Ordena planos Homologados / Em execução no topo da lista."""
    t = (status_ou_texto or "").lower()
    if "homologado" in t or "em execução" in t or "em execucao" in t or "vigente" in t:
        return 0
    if "elabora" in t or "pendente" in t or "aguardando" in t:
        return 1
    if "finalizado" in t or "encerrado" in t or "conclu" in t:
        return 2
    if "cancelado" in t or "exclu" in t:
        return 3
    return 1


def _extrair_planos_da_pagina(driver: Any, base_polare: str) -> list[PlanoPolare]:
    """Lê os cartões/linhas de Planos Individuais presentes no DOM atual."""
    try:
        brutos = driver.execute_script(
            """
            const resultados = [];
            const vistos = new Set();
            const links = Array.from(document.querySelectorAll('a[href*="/planos-individuais/"]'));

            for (const a of links) {
                const hrefRaw = a.href || a.getAttribute('href') || '';
                if (!hrefRaw || hrefRaw.includes('exibirAssinatura')) continue;

                let match = hrefRaw.match(/\\/planos-individuais\\/view\\/(\\d+)(?:\\/|\\?|$)/);
                if (!match) {
                    match = hrefRaw.match(/\\/planos-individuais\\/(\\d+)\\/entregas\\//);
                }
                if (!match) continue;

                const idPlano = match[1];
                if (vistos.has(idPlano)) continue;
                vistos.add(idPlano);

                const linkTxt = (a.innerText || a.textContent || '').replace(/\\s+/g, ' ').trim();

                let item = a.closest('.card-list-item, tr, .card, li');
                if (!item) {
                    let cur = a.parentElement;
                    while (
                        cur &&
                        cur.parentElement &&
                        !cur.parentElement.classList.contains('custom-scroll') &&
                        cur.tagName !== 'TBODY' &&
                        cur.tagName !== 'MAIN'
                    ) {
                        const t = (cur.innerText || '').replace(/\\s+/g, ' ').trim();
                        if (t.length > 0 && t.length <= 280) {
                            item = cur;
                        }
                        if (t.length > 280) break;
                        cur = cur.parentElement;
                    }
                }

                let cardTxt = '';
                let statusBadge = '';
                if (item) {
                    const clone = item.cloneNode(true);
                    clone.querySelectorAll('.modal, .dropdown-menu, script, style').forEach(el => el.remove());
                    const badgeEl = clone.querySelector('.badge, [class*="status"], [class*="situacao"], span');
                    if (badgeEl) {
                        const bTxt = (badgeEl.innerText || badgeEl.textContent || '').replace(/\\s+/g, ' ').trim();
                        if (bTxt && bTxt !== linkTxt && bTxt.length <= 40) {
                            statusBadge = bTxt;
                        }
                    }
                    cardTxt = (clone.innerText || clone.textContent || '').replace(/\\s+/g, ' ').trim();
                }

                resultados.push({
                    id_plano: idPlano,
                    href: hrefRaw,
                    link_txt: linkTxt,
                    card_txt: cardTxt,
                    status: statusBadge
                });
            }
            return resultados;
            """
        )
    except Exception:
        brutos = None

    if not isinstance(brutos, list):
        return []

    planos: list[PlanoPolare] = []
    termos_acao = (
        "editar",
        "excluir",
        "termo de ciência",
        "imprimir",
        "planilha",
        "sim, excluir",
        "não, cancelar",
    )

    for idx, item in enumerate(brutos):
        if not isinstance(item, dict):
            continue
        id_plano = str(item.get("id_plano", "")).strip()
        if not id_plano.isdigit():
            continue

        link_txt = re.sub(r"\s+", " ", str(item.get("link_txt", ""))).strip()
        card_txt = re.sub(r"\s+", " ", str(item.get("card_txt", ""))).strip()
        status = re.sub(r"\s+", " ", str(item.get("status", ""))).strip()

        # Limpa textos residuais de menus/ações se vieram via textContent
        for termo in termos_acao:
            card_txt = re.sub(rf"\b{re.escape(termo)}\b", " ", card_txt, flags=re.IGNORECASE)
        card_txt = re.sub(r"\s+", " ", card_txt).strip(" -|•")

        if not status and card_txt:
            m_st = re.search(
                r"\b(Homologado|Em execu[çc][ãa]o|Em elabora[çc][ãa]o|Finalizado|Pendente|Aguardando homologa[çc][ãa]o|Cancelado)\b",
                card_txt,
                flags=re.IGNORECASE,
            )
            if m_st:
                status = m_st.group(1)

        # Monta rótulo legível para o usuário escolher com clareza
        titulo_base = link_txt
        if not titulo_base or titulo_base.lower() in ("cadastrar entrega", "clique aqui para acessar", "visualizar"):
            titulo_base = card_txt or f"Plano {id_plano}"

        # Se o card tiver informações adicionais relevantes além do link_txt e do status
        extra = card_txt
        if link_txt:
            extra = re.sub(rf"\b{re.escape(link_txt)}\b", " ", extra, count=1, flags=re.IGNORECASE)
        if status:
            extra = re.sub(rf"\b{re.escape(status)}\b", " ", extra, count=1, flags=re.IGNORECASE)
        extra = re.sub(r"\s+", " ", extra).strip(" -|•:/")

        prefixo_plano = (
            titulo_base
            if titulo_base.lower().startswith("plano")
            else f"Plano {titulo_base}"
        )
        partes_label = [prefixo_plano]
        if status and status.lower() not in prefixo_plano.lower():
            partes_label.append(status)
        if extra and extra.lower() not in prefixo_plano.lower() and len(extra) <= 90:
            partes_label.append(extra)
        label = " — ".join(partes_label)

        href_nova_entrega = f"{base_polare}/planos-individuais/{id_plano}/entregas/new?previousLink=meus-planos"
        planos.append(
            PlanoPolare(
                id_plano=id_plano,
                texto=label,
                href=href_nova_entrega,
                status=status,
            )
        )

    # Ordena priorizando planos Homologados/Em execução, mantendo ordem original entre equivalentes
    planos_ordenados = [
        p
        for _, p in sorted(
            enumerate(planos),
            key=lambda par: (_prioridade_status_plano(par[1].status or par[1].texto), par[0]),
        )
    ]

    # Desambigua apenas se dois planos tiverem exatamente o mesmo rótulo
    contagem: dict[str, int] = {}
    for p in planos_ordenados:
        contagem[p.texto] = contagem.get(p.texto, 0) + 1
    if any(c > 1 for c in contagem.values()):
        vistos_txt: dict[str, int] = {}
        for p in planos_ordenados:
            if contagem[p.texto] > 1:
                idx_dup = vistos_txt.get(p.texto, 0) + 1
                vistos_txt[p.texto] = idx_dup
                if idx_dup > 1:
                    p.texto = f"{p.texto} ({idx_dup})"

    return planos_ordenados


def descobrir_planos_individuais(
    driver: Any,
    wait: WebDriverWait | None = None,
    log_cb: LogCallback | None = None,
) -> list[PlanoPolare]:
    """Navega até 'Meus Planos' e retorna todos os Planos Individuais do vínculo atual."""
    _ = wait
    base = _resolver_base_polare(driver)
    _log(log_cb, "Buscando Planos Individuais disponíveis no Polare...")

    # 1. Tenta a listagem completa em /planos-individuais/meus-planos
    url_atual = getattr(driver, "current_url", "")
    url_str = url_atual if isinstance(url_atual, str) else ""
    if "planos-individuais/meus-planos" not in url_str:
        clicou_menu = False
        try:
            links_mp = driver.find_elements(
                By.CSS_SELECTOR,
                "a[href*='/planos-individuais/meus-planos'], a[href*='meus-planos']",
            )
            if links_mp:
                try:
                    driver.execute_script("arguments[0].click();", links_mp[0])
                except Exception:
                    links_mp[0].click()
                clicou_menu = True
        except Exception:
            clicou_menu = False

        if not clicou_menu:
            try:
                driver.get(f"{base}/planos-individuais/meus-planos")
            except Exception:
                pass

    planos: list[PlanoPolare] = []
    for _ in range(10):
        planos = _extrair_planos_da_pagina(driver, base)
        if planos:
            break
        time.sleep(0.4)

    if planos:
        _log(log_cb, f"{len(planos)} Plano(s) Individual(is) encontrado(s).")
        return planos

    # 2. Fallback: verifica /entregas/current caso redirecione direto ao plano vigente
    try:
        driver.get(f"{base}/entregas/current")
        time.sleep(1.0)
    except Exception:
        pass

    planos = _extrair_planos_da_pagina(driver, base)
    if planos:
        _log(log_cb, f"{len(planos)} Plano(s) Individual(is) identificado(s) em Minhas Entregas.")
        return planos

    url_pos = getattr(driver, "current_url", "")
    if isinstance(url_pos, str):
        id_redirect = _extrair_id_plano(url_pos)
        if id_redirect:
            plano_unico = PlanoPolare(
                id_plano=id_redirect,
                texto="Plano Individual Vigente",
                href=f"{base}/planos-individuais/{id_redirect}/entregas/new?previousLink=meus-planos",
                status="Homologado",
            )
            _log(log_cb, f"Plano Individual vigente detectado: {plano_unico.texto}")
            return [plano_unico]

    _log(log_cb, "Nenhum Plano Individual encontrado para este vínculo.")
    return []


def _clicar_nova_entrega_se_existir(driver: Any, plano_id: str = "") -> bool:
    seletor = (
        f"a[href*='/planos-individuais/{plano_id}/entregas/new']"
        if plano_id
        else "a[href*='/entregas/new']"
    )
    try:
        links = driver.find_elements(By.CSS_SELECTOR, seletor)
    except Exception:
        links = []

    if not links:
        return False

    try:
        driver.execute_script("arguments[0].click();", links[0])
    except Exception:
        links[0].click()
    return True


def _formulario_entrega_carregado(driver: Any) -> bool:
    try:
        return bool(
            driver.find_elements(By.ID, "tituloEntrega")
            or driver.find_elements(By.ID, "select-processos")
        )
    except Exception:
        return False


def navegar_para_nova_entrega(
    driver: Any,
    wait: WebDriverWait,
    log_cb: LogCallback | None = None,
    plano_id: str = "",
    plano_href: str = "",
    plano_texto: str = "",
) -> None:
    """Navega até o formulário '+ Cadastrar entrega' do Plano Individual escolhido (ou ativo)."""
    id_alvo = _extrair_id_plano(plano_id) or _extrair_id_plano(plano_href) or _extrair_id_plano(plano_texto)
    base = _resolver_base_polare(driver)

    if id_alvo:
        nome_exibicao = plano_texto or f"Código {id_alvo}"
        _log(log_cb, f"Abrindo formulário '+ Cadastrar entrega' do Plano Individual ({nome_exibicao})...")

        if not _clicar_nova_entrega_se_existir(driver, plano_id=id_alvo):
            url_direta = (
                plano_href
                if (plano_href and "/entregas/new" in plano_href and plano_href.startswith("http"))
                else f"{base}/planos-individuais/{id_alvo}/entregas/new?previousLink=meus-planos"
            )
            driver.get(url_direta)

        try:
            wait.until(_formulario_entrega_carregado)
            return
        except Exception:
            # Tenta abrir a visualização do plano e clicar no botão '+ Cadastrar entrega'
            try:
                driver.get(f"{base}/planos-individuais/view/{id_alvo}?previousLink=meus-planos")
                for _ in range(8):
                    time.sleep(0.4)
                    if _clicar_nova_entrega_se_existir(driver, plano_id=id_alvo):
                        wait.until(_formulario_entrega_carregado)
                        return
            except Exception:
                pass
            raise RuntimeError(
                f"O Plano Individual selecionado ({nome_exibicao}) não possui a opção "
                "'+ Cadastrar entrega' liberada no Polare. Verifique se ele está "
                "Homologado/Em execução ou escolha outro Plano Individual nas configurações."
            )

    _log(log_cb, "Procurando opção '+ Cadastrar entrega' no Polare...")

    encontrou = _clicar_nova_entrega_se_existir(driver)

    if not encontrou:
        seletores_navegacao = [
            "a[href*='/polare/entregas/current']",
            "a[href*='meus-planos']",
            "a[href*='planos-individuais']",
        ]
        for seletor in seletores_navegacao:
            try:
                candidatos = driver.find_elements(By.CSS_SELECTOR, seletor)
            except Exception:
                candidatos = []

            if not candidatos:
                continue

            _log(log_cb, f"Navegando pelo menu '{seletor}' para localizar o plano ativo...")
            try:
                driver.execute_script("arguments[0].click();", candidatos[0])
            except Exception:
                candidatos[0].click()

            for _ in range(8):
                time.sleep(0.4)
                if _clicar_nova_entrega_se_existir(driver):
                    encontrou = True
                    break
            if encontrou:
                break

    # Se meus-planos não tem link direto '/entregas/new', descobre o primeiro plano homologado
    if not encontrou:
        planos_descobertos = _extrair_planos_da_pagina(driver, base)
        if planos_descobertos:
            primeiro = planos_descobertos[0]
            _log(log_cb, f"Abrindo Plano Individual detectado: {primeiro.texto}...")
            driver.get(primeiro.href)
            encontrou = True

    if not encontrou:
        raise RuntimeError(MENSAGEM_SEM_PLANO_ATIVO)

    _log(log_cb, "Aguardando carregamento do formulário de entrega...")
    wait.until(_formulario_entrega_carregado)


def _selecionar_vinculo(
    driver: Any,
    vinculo_href: str = "",
    vinculo_texto: str = "",
    matricula: str = "",
    log_cb: LogCallback | None = None,
) -> bool:
    """Seleciona o cartão de vínculo no Polare por href, texto, matrícula ou fallback.

    Caso o navegador já tenha saído da tela ``/polare/vinculos`` (ex.: usuário
    trocou o vínculo no dropdown durante a configuração), retorna primeiro para
    a listagem de vínculos para efetivar a troca de contexto no Polare.
    """
    try:
        tem_links = bool(driver.find_elements(By.CSS_SELECTOR, 'a[href*="/polare/vinculos/"]'))
    except Exception:
        tem_links = False

    if not tem_links and (vinculo_href or vinculo_texto or matricula):
        base = _resolver_base_polare(driver)
        try:
            driver.get(f"{base}/vinculos")
            for _ in range(10):
                if driver.find_elements(By.CSS_SELECTOR, 'a[href*="/polare/vinculos/"]'):
                    break
                time.sleep(0.3)
        except Exception:
            pass

    escolhido = driver.execute_script(
        """
        const hrefAlvo = (arguments[0] || '').trim().toLowerCase();
        const textoAlvo = (arguments[1] || '').trim().toLowerCase();
        const matriculaAlvo = (arguments[2] || '').trim().toLowerCase();

        const links = Array.from(document.querySelectorAll('a[href*="/polare/vinculos/"]'));
        if (!links.length) return null;

        const textoDoLink = (a) => {
            const card = a.closest('[role="radio"], .card, li') || a.parentElement || a;
            return ((card.innerText || card.textContent || a.innerText || a.textContent || '')
                .replace(/\\s+/g, ' ').trim().toLowerCase());
        };

        let alvo = null;

        // 1. Correspondência exata ou por trecho de href (UUID/caminho)
        if (hrefAlvo) {
            const partes = hrefAlvo.split('/').filter(Boolean);
            const identificador = partes.length ? partes[partes.length - 1] : hrefAlvo;
            alvo = links.find(a => {
                const h = (a.href || a.getAttribute('href') || '').toLowerCase();
                return h === hrefAlvo || (identificador && h.includes(identificador));
            });
        }

        // 2. Correspondência por texto do vínculo salvo
        if (!alvo && textoAlvo) {
            alvo = links.find(a => textoDoLink(a).includes(textoAlvo));
        }

        // 3. Correspondência por matrícula
        if (!alvo && matriculaAlvo) {
            alvo = links.find(a => textoDoLink(a).includes(matriculaAlvo));
        }

        // 4. Fallback: primeiro vínculo contendo 'servidor'
        if (!alvo) {
            alvo = links.find(a => textoDoLink(a).includes('servidor'));
        }

        if (alvo) {
            alvo.click();
            return { href: alvo.href || alvo.getAttribute('href') || '', texto: textoDoLink(alvo) };
        }
        return null;
        """,
        vinculo_href,
        vinculo_texto,
        matricula,
    )

    if escolhido:
        _log(log_cb, f"Vínculo selecionado: {escolhido.get('texto') or escolhido.get('href')}")
        return True

    _log(log_cb, "Nenhum link de vínculo encontrado para seleção; seguindo.")
    return False


def _ler_opcoes_select(driver: Any, seletor_css: str) -> list[OpcaoSelect]:
    """Lê opções não vazias (ignorando placeholders) de um ``<select>``."""
    brutas = driver.execute_script(
        """
        const sel = document.querySelector(arguments[0]);
        if (!sel || !sel.options) return [];
        const itens = [];
        for (let i = 0; i < sel.options.length; i++) {
            const opt = sel.options[i];
            const valor = (opt.value || '').trim();
            const texto = (opt.text || opt.textContent || '').replace(/\\s+/g, ' ').trim();
            if (!valor) continue;
            if (/^selecione\\b/i.test(texto)) continue;
            itens.push({ valor, texto: texto || valor });
        }
        return itens;
        """,
        seletor_css,
    )
    if not isinstance(brutas, list):
        return []
    return [
        OpcaoSelect(valor=str(item["valor"]), texto=str(item["texto"]))
        for item in brutas
        if isinstance(item, dict) and str(item.get("valor", "")).strip()
    ]


def _selecionar_processo(
    driver: Any,
    processo_valor: str,
    processo_texto: str = "",
) -> bool:
    """Seleciona um processo em ``#select-processos`` disparando eventos DOM/selectpicker."""
    selecionado = driver.execute_script(
        """
        const sel = document.querySelector('#select-processos');
        if (!sel) return false;
        const valorAlvo = (arguments[0] || '').trim();
        const textoAlvo = (arguments[1] || '').trim().toLowerCase();

        let indice = -1;
        for (let i = 0; i < sel.options.length; i++) {
            if (valorAlvo && sel.options[i].value === valorAlvo) {
                indice = i;
                break;
            }
        }
        if (indice === -1 && textoAlvo) {
            for (let i = 0; i < sel.options.length; i++) {
                const t = (sel.options[i].text || '').toLowerCase();
                if (t.includes(textoAlvo)) {
                    indice = i;
                    break;
                }
            }
        }
        if (indice === -1) return false;

        sel.selectedIndex = indice;
        sel.value = sel.options[indice].value;
        sel.dispatchEvent(new Event('input', { bubbles: true }));
        sel.dispatchEvent(new Event('change', { bubbles: true }));
        if (window.jQuery) {
            window.jQuery(sel).val(sel.value).trigger('change');
            if (window.jQuery.fn.selectpicker) {
                try {
                    window.jQuery(sel).selectpicker('val', sel.value);
                    window.jQuery(sel).selectpicker('refresh');
                } catch (e) {}
            }
        }
        return true;
        """,
        processo_valor,
        processo_texto,
    )
    return bool(selecionado)


def _aguardar_opcoes_atividade(
    driver: Any,
    atividade_valor: str = "",
    atividade_texto: str = "",
    timeout_s: float = 10.0,
) -> list[OpcaoSelect]:
    """Aguarda carregamento AJAX de ``#select-atividade`` e retorna as opções."""
    limite = time.monotonic() + timeout_s
    opcoes: list[OpcaoSelect] = []
    while time.monotonic() < limite:
        opcoes = _ler_opcoes_select(driver, "#select-atividade")
        if opcoes:
            if not atividade_valor and not atividade_texto:
                return opcoes
            texto_lower = atividade_texto.strip().lower()
            if any(
                (atividade_valor and opt.valor == atividade_valor)
                or (texto_lower and texto_lower in opt.texto.lower())
                for opt in opcoes
            ):
                return opcoes
        time.sleep(0.4)
    return opcoes


def _selecionar_atividade(
    driver: Any,
    atividade_valor: str,
    atividade_texto: str = "",
) -> bool:
    """Seleciona a atividade em ``#select-atividade`` e atualiza o campo oculto."""
    selecionado = driver.execute_script(
        """
        const sel = document.querySelector('#select-atividade');
        if (!sel) return false;
        const valorAlvo = (arguments[0] || '').trim();
        const textoAlvo = (arguments[1] || '').trim().toLowerCase();

        for (let i = 0; i < sel.options.length; i++) {
            const opt = sel.options[i];
            const bateValor = valorAlvo && opt.value === valorAlvo;
            const bateTexto = textoAlvo && (opt.text || '').toLowerCase().includes(textoAlvo);
            if (bateValor || bateTexto) {
                sel.selectedIndex = i;
                sel.value = opt.value;
                sel.dispatchEvent(new Event('input', { bubbles: true }));
                sel.dispatchEvent(new Event('change', { bubbles: true }));
                if (window.jQuery) {
                    window.jQuery(sel).val(sel.value).trigger('change');
                    if (window.jQuery.fn.selectpicker) {
                        try {
                            window.jQuery(sel).selectpicker('val', sel.value);
                            window.jQuery(sel).selectpicker('refresh');
                        } catch (e) {}
                    }
                }
                const hiddenAtiv = document.querySelector('#input-atividade-entrega');
                if (hiddenAtiv) hiddenAtiv.value = sel.value;
                return true;
            }
        }
        return false;
        """,
        atividade_valor,
        atividade_texto,
    )
    return bool(selecionado)


class SessaoDescobertaPolare:
    """Mantém uma única sessão do navegador aberta durante o assistente de configuração."""

    def __init__(self, log_cb: LogCallback | None = None) -> None:
        self.log_cb = log_cb
        self.driver: Any = None
        self.wait: WebDriverWait | None = None
        self.resultado_login: ResultadoLoginPolare | None = None
        self._formulario_aberto = False
        self._vinculo_aplicado: str = ""
        self._plano_aplicado: str = ""

    def conectar(
        self,
        url_polare: str,
        usuario: str,
        senha: str,
        navegador: str = "auto",
        aguardar_2fa_cb: Aguardar2FACallback | None = None,
    ) -> ResultadoLoginPolare:
        """Abre o navegador e executa o login SSO mantendo a janela ativa."""
        if self.driver is not None:
            self.fechar()

        self.driver = criar_driver(preferencia=navegador, log_cb=self.log_cb)
        self.wait = WebDriverWait(self.driver, 15)
        self._formulario_aberto = False
        self._vinculo_aplicado = ""
        self._plano_aplicado = ""
        try:
            self.resultado_login = fazer_login_sso(
                self.driver,
                url_polare=url_polare,
                usuario=usuario,
                senha=senha,
                log_cb=self.log_cb,
                aguardar_2fa_cb=aguardar_2fa_cb,
            )
            return self.resultado_login
        except Exception:
            self.fechar()
            raise

    def _garantir_vinculo(self, vinculo_href: str = "", vinculo_texto: str = "") -> None:
        if self.driver is None:
            return
        if not (self.resultado_login and not self.resultado_login.vinculo_unico):
            return
        chave = f"{vinculo_href.strip()}|{vinculo_texto.strip()}"
        if chave and chave == self._vinculo_aplicado:
            return
        _selecionar_vinculo(
            self.driver,
            vinculo_href=vinculo_href,
            vinculo_texto=vinculo_texto,
            log_cb=self.log_cb,
        )
        self._vinculo_aplicado = chave
        self._plano_aplicado = ""
        self._formulario_aberto = False
        time.sleep(1.0)

    def carregar_planos(
        self,
        vinculo_href: str = "",
        vinculo_texto: str = "",
    ) -> list[PlanoPolare]:
        """Seleciona o vínculo (quando houver múltiplos) e lista os Planos Individuais."""
        if self.driver is None or self.wait is None:
            raise RuntimeError("Sessão do Polare não está conectada.")

        self._garantir_vinculo(vinculo_href=vinculo_href, vinculo_texto=vinculo_texto)
        self._formulario_aberto = False
        self._plano_aplicado = ""
        return descobrir_planos_individuais(self.driver, self.wait, log_cb=self.log_cb)

    def carregar_processos(
        self,
        vinculo_href: str = "",
        vinculo_texto: str = "",
        plano_id: str = "",
        plano_href: str = "",
        plano_texto: str = "",
    ) -> list[OpcaoSelect]:
        """Seleciona o vínculo/plano (se necessário), abre nova entrega e lista processos."""
        if self.driver is None or self.wait is None:
            raise RuntimeError("Sessão do Polare não está conectada.")

        if vinculo_href or vinculo_texto:
            self._garantir_vinculo(vinculo_href=vinculo_href, vinculo_texto=vinculo_texto)

        chave_plano = _extrair_id_plano(plano_id) or _extrair_id_plano(plano_href) or "auto"
        if not self._formulario_aberto or chave_plano != self._plano_aplicado:
            navegar_para_nova_entrega(
                self.driver,
                self.wait,
                log_cb=self.log_cb,
                plano_id=plano_id,
                plano_href=plano_href,
                plano_texto=plano_texto,
            )
            self._formulario_aberto = True
            self._plano_aplicado = chave_plano

        self.wait.until(EC.presence_of_element_located((By.ID, "select-processos")))
        opcoes = _ler_opcoes_select(self.driver, "#select-processos")
        _log(self.log_cb, f"{len(opcoes)} processo(s) carregado(s).")
        return opcoes

    def carregar_atividades(self, processo_valor: str) -> list[OpcaoSelect]:
        """Seleciona o processo e aguarda o AJAX preencher as atividades disponíveis."""
        if self.driver is None or self.wait is None:
            raise RuntimeError("Sessão do Polare não está conectada.")

        if not _selecionar_processo(self.driver, processo_valor):
            raise RuntimeError(
                f"Não foi possível selecionar o processo '{processo_valor}' no formulário."
            )

        _log(self.log_cb, "Aguardando carregamento das atividades via AJAX...")
        time.sleep(0.8)
        opcoes = _aguardar_opcoes_atividade(self.driver, timeout_s=10.0)
        _log(self.log_cb, f"{len(opcoes)} atividade(s) carregada(s).")
        return opcoes

    def fechar(self) -> None:
        """Fecha o navegador com segurança."""
        if self.driver is not None:
            try:
                self.driver.quit()
            except Exception:
                pass
            finally:
                self.driver = None
                self.wait = None
                self._formulario_aberto = False
                self._vinculo_aplicado = ""
                self._plano_aplicado = ""


def lancar_entrega_polare(
    cfg: AppConfig,
    tarefas: list[str],
    titulo_entrega: str,
    data_fim: str,
    status_id: str | None = None,
    log_cb: LogCallback | None = None,
    aguardar_2fa_cb: Aguardar2FACallback | None = None,
    confirmar_salvar_cb: ConfirmarSalvarCallback | None = None,
    progresso_cb: ProgressoCallback | None = None,
) -> tuple[int, int, bool]:
    """Executa o fluxo completo de login, preenchimento e salvamento de uma entrega."""
    driver = criar_driver(preferencia=cfg.navegador_preferido, log_cb=log_cb)
    wait = WebDriverWait(driver, 15)
    fechar_ao_final = True

    try:
        resultado = fazer_login_sso(
            driver,
            url_polare=cfg.url_polare,
            usuario=cfg.usuario,
            senha=cfg.senha,
            log_cb=log_cb,
            aguardar_2fa_cb=aguardar_2fa_cb,
        )

        if not cfg.vinculo_unico and not resultado.vinculo_unico:
            _selecionar_vinculo(
                driver,
                vinculo_href=cfg.vinculo_href,
                vinculo_texto=cfg.vinculo_texto,
                matricula=cfg.matricula,
                log_cb=log_cb,
            )
            time.sleep(1.5)

        navegar_para_nova_entrega(
            driver,
            wait,
            log_cb=log_cb,
            plano_id=cfg.plano_id,
            plano_href=cfg.plano_href,
            plano_texto=cfg.plano_texto,
        )

        _log(log_cb, "Preenchendo campos do formulário...")
        wait.until(EC.presence_of_element_located((By.ID, "tituloEntrega")))
        time.sleep(0.8)

        # Processo
        if _selecionar_processo(driver, cfg.processo_valor, cfg.processo_texto):
            _log(
                log_cb,
                f"Processo selecionado: {cfg.processo_texto or cfg.processo_valor}",
            )
        else:
            raise RuntimeError(
                f"Processo configurado ('{cfg.processo_texto or cfg.processo_valor}') "
                "não foi encontrado no formulário do Polare."
            )

        # Atividade (aguarda AJAX)
        _log(log_cb, "Aguardando carregamento da atividade via AJAX...")
        time.sleep(1.0)
        _aguardar_opcoes_atividade(
            driver,
            atividade_valor=cfg.atividade_valor,
            atividade_texto=cfg.atividade_texto,
            timeout_s=10.0,
        )
        if _selecionar_atividade(driver, cfg.atividade_valor, cfg.atividade_texto):
            _log(
                log_cb,
                f"Atividade selecionada: {cfg.atividade_texto or cfg.atividade_valor}",
            )
        else:
            raise RuntimeError(
                f"Atividade configurada ('{cfg.atividade_texto or cfg.atividade_valor}') "
                "não foi encontrada no formulário do Polare."
            )

        # Título e Assunto Detalhado
        driver.execute_script(
            """
            const t = document.querySelector('#tituloEntrega');
            if (t) {
                t.value = arguments[0];
                t.dispatchEvent(new Event('input', { bubbles: true }));
                t.dispatchEvent(new Event('change', { bubbles: true }));
            }
            const d = document.querySelector('#descricaoEntrega');
            if (d) {
                d.value = arguments[0];
                d.dispatchEvent(new Event('input', { bubbles: true }));
                d.dispatchEvent(new Event('change', { bubbles: true }));
            }
            """,
            titulo_entrega,
        )
        _log(log_cb, f"Título e assunto preenchidos: '{titulo_entrega}'")

        # Data Final e fechamento do popup de calendário
        driver.execute_script(
            """
            const df = document.querySelector('#dataFim');
            if (df) {
                df.value = arguments[0];
                df.dispatchEvent(new Event('input', { bubbles: true }));
                df.dispatchEvent(new Event('change', { bubbles: true }));
                df.blur();
            }
            document.querySelectorAll('.datepicker, .datepicker-dropdown').forEach(el => {
                el.style.display = 'none';
            });
            """,
            data_fim,
        )
        _log(log_cb, f"Data final preenchida ({data_fim}) e calendário fechado.")

        # Status (#status2 ou #status3)
        status_alvo = (status_id or cfg.status_padrao or "status2").strip().lstrip("#")
        if status_alvo not in ("status2", "status3"):
            status_alvo = "status2"
        driver.execute_script(
            """
            const r = document.querySelector('#' + arguments[0]);
            if (r) {
                r.checked = true;
                r.dispatchEvent(new Event('change', { bubbles: true }));
            }
            """,
            status_alvo,
        )
        _log(log_cb, f"Status definido: '{status_alvo}'.")

        # Subtarefas
        total = len(tarefas)
        sucessos = 0
        falhas = 0
        _log(log_cb, f"Inserindo {total} subtarefa(s)...")

        for i, tarefa in enumerate(tarefas, 1):
            resumo = tarefa[:45] + ("..." if len(tarefa) > 45 else "")
            try:
                driver.execute_script(
                    """
                    const input = document.querySelector('#input-new-subtarefa');
                    input.focus();
                    input.value = arguments[0];
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                    """,
                    tarefa,
                )
                time.sleep(0.2)
                driver.execute_script(
                    """
                    const btn = document.querySelector('#btn-add-subtarefa');
                    btn.removeAttribute('disabled');
                    btn.disabled = false;
                    btn.click();
                    """
                )
                for _ in range(15):
                    limpo = driver.execute_script(
                        """
                        const input = document.querySelector('#input-new-subtarefa');
                        return input ? (input.value === '') : false;
                        """
                    )
                    if limpo:
                        break
                    time.sleep(0.1)

                sucessos += 1
                _log(log_cb, f"  [{i}/{total}] {resumo} - OK")
                time.sleep(0.3)
            except Exception as exc:
                falhas += 1
                _log(log_cb, f"  [{i}/{total}] {resumo} - Erro: {exc}")
            finally:
                if progresso_cb is not None:
                    progresso_cb(i, total)

        _log(log_cb, f"Subtarefas concluídas. Sucessos: {sucessos} | Falhas: {falhas}")

        deve_salvar = False
        if confirmar_salvar_cb is not None:
            deve_salvar = bool(confirmar_salvar_cb(sucessos, falhas))

        if deve_salvar:
            driver.execute_script(
                """
                const btn = document.querySelector('button.adiciona-entrega');
                if (btn) btn.click();
                """
            )
            _log(log_cb, "Entrega salva com sucesso no Polare!")
            time.sleep(2.0)
            return (sucessos, falhas, True)

        # Usuário preferiu conferir/salvar manualmente: mantém navegador aberto
        fechar_ao_final = False
        _log(log_cb, "Navegador mantido aberto para conferência manual.")
        return (sucessos, falhas, False)
    finally:
        if fechar_ao_final:
            try:
                driver.quit()
            except Exception:
                pass
