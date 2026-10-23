"""
Robô Polare - Automação Completa End-to-End (Selenium)
Autor: Cristian Gusberti (IFRS)

Fluxo 100% Automatizado:
1. Acessa o Polare e clica em 'Logar Com'
2. Preenche Usuário e Senha na Autenticação Integrada (DTI/SSO) e clica em Entrar
3. Seleciona dinamicamente o Vínculo de 'servidor' com a matrícula 2011656 (Coord. Registros Acadêmicos)
4. Navega até 'Minhas Entregas' e clica em '+ Cadastrar entrega'
5. Preenche Processo (5438) e Atividade (21127 - Assessoria, Apoio ou Atendimento Técnico)
6. Preenche Título e Assunto com a semana atual (Segunda a Sexta)
7. Preenche Data Final (Hoje) e fecha o popup de calendário sobreposto
8. Marca Status como 'Em execução'
9. Insere todas as subtarefas de 'Tarefas da Semana.txt' com log em tempo real
10. Finaliza o cadastro no Polare
"""

import os
import sys
import json
import time
import getpass
from datetime import datetime, timedelta

# Força o diretório de trabalho a ser a pasta do próprio script
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
if BASE_DIR:
    try:
        os.chdir(BASE_DIR)
    except Exception:
        pass

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from webdriver_manager.chrome import ChromeDriverManager
except ImportError:
    print("❌ Selenium ou webdriver-manager não instalados.", flush=True)
    print("Execute no terminal:", flush=True)
    print("  python -m pip install -r requirements.txt", flush=True)
    input("\nPressione ENTER para sair...")
    sys.exit(1)

# ================= ARQUIVOS E CONSTANTES =================
ARQUIVO_CONFIG = "config_acesso.json"
ARQUIVO_TAREFAS = "Tarefas da Semana.txt"

URL_INICIAL = "https://polare.ifrs.edu.br/polare/"
MATRICULA_SERVIDOR = "2011656"

PROCESSO_VALOR = "5438"
ATIVIDADE_VALOR = "21127"
ATIVIDADE_TEXTO_BUSCA = "Assessoria"


def carregar_credenciais():
    """Carrega usuário e senha do arquivo local config_acesso.json (ignorado pelo git)."""
    credenciais = {
        "usuario": "",
        "senha": "",
        "matricula": MATRICULA_SERVIDOR
    }

    if os.path.exists(ARQUIVO_CONFIG):
        try:
            with open(ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
                dados = json.load(f)
                credenciais["usuario"] = dados.get("usuario", "").strip()
                credenciais["senha"] = dados.get("senha", "").strip()
                credenciais["matricula"] = dados.get("matricula", MATRICULA_SERVIDOR).strip()
        except Exception as e:
            print(f"⚠️ Erro ao ler '{ARQUIVO_CONFIG}': {e}", flush=True)

    if not credenciais["usuario"]:
        print("\n🔑 DADOS DE ACESSO AO POLARE (Salvos apenas na sua máquina):", flush=True)
        credenciais["usuario"] = input("Digite seu Nome de Usuário (login): ").strip()
    
    if not credenciais["senha"]:
        try:
            credenciais["senha"] = getpass.getpass("Digite sua Senha: ").strip()
        except Exception:
            credenciais["senha"] = input("Digite sua Senha: ").strip()

        salvar = input("Deseja salvar estes dados no 'config_acesso.json' para não digitar novamente? (s/n): ")
        if salvar.lower() == 's':
            salvar_credenciais(credenciais["usuario"], credenciais["senha"], credenciais["matricula"])

    return credenciais


def salvar_credenciais(usuario, senha, matricula=MATRICULA_SERVIDOR):
    """Salva credenciais no config_acesso.json local."""
    dados = {
        "usuario": usuario,
        "senha": senha,
        "matricula": matricula,
        "aviso": "Este arquivo fica armazenado somente na sua máquina e está no .gitignore para nunca ir ao GitHub."
    }
    with open(ARQUIVO_CONFIG, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)
    print(f"✅ Dados salvos com sucesso em '{ARQUIVO_CONFIG}'!", flush=True)


def calcular_semana_referencia():
    """Calcula a data da segunda e sexta-feira da semana atual."""
    hoje = datetime.now()
    dia_semana = hoje.weekday()  # Segunda = 0 ... Sexta = 4 ... Domingo = 6
    segunda = hoje - timedelta(days=dia_semana)
    sexta = segunda + timedelta(days=4)

    str_segunda = segunda.strftime("%d/%m")
    str_sexta = sexta.strftime("%d/%m")
    
    texto = f"Tarefas da semana de {str_segunda} a {str_sexta}"
    data_hoje_formatada = hoje.strftime("%d/%m/%Y")
    
    return texto, data_hoje_formatada


def carregar_tarefas():
    """Lê as tarefas do arquivo TXT e remove traços iniciais."""
    if not os.path.exists(ARQUIVO_TAREFAS):
        print(f"⚠️ Arquivo '{ARQUIVO_TAREFAS}' não encontrado.", flush=True)
        return []

    tarefas = []
    with open(ARQUIVO_TAREFAS, "r", encoding="utf-8") as f:
        for linha in f:
            texto = linha.strip()
            if not texto:
                continue
            if texto.startswith("- "):
                texto = texto[2:]
            elif texto.startswith("-"):
                texto = texto[1:]
            texto = texto.strip()
            if texto:
                tarefas.append(texto)
    return tarefas


def iniciar_navegador():
    """Inicia o Google Chrome padrão."""
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    print("Iniciando Google Chrome...", flush=True)
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver


def realizar_login_completo(driver, wait, credenciais):
    """Executa o login, SSO e escolha do vínculo dinâmico com base na matrícula."""
    print("\n--- PASSO 1: ACESSANDO O POLARE ---", flush=True)
    driver.get(URL_INICIAL)

    # 1. Clica em "Logar Com" na tela inicial
    print("Localizando botão 'Logar Com'...", flush=True)
    try:
        btn_logar_com = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.link-auth, a[href*='/oauth2/authorization']")))
        btn_logar_com.click()
        print("✅ Botão 'Logar Com' clicado.", flush=True)
    except Exception as e:
        print(f"⚠️ Tentando via JavaScript: {e}", flush=True)
        driver.execute_script("document.querySelector('a.link-auth, a[href*=\"/oauth2/authorization\"]').click();")

    # 2. Tela de Autenticação Integrada (DTI / SSO)
    print("\n--- PASSO 2: AUTENTICAÇÃO INTEGRADA (SSO) ---", flush=True)
    try:
        input_user = wait.until(EC.presence_of_element_located((By.ID, "username")))
        input_pass = wait.until(EC.presence_of_element_located((By.ID, "password")))

        input_user.clear()
        input_user.send_keys(credenciais["usuario"])
        input_pass.clear()
        input_pass.send_keys(credenciais["senha"])
        print(f"✅ Usuário '{credenciais['usuario']}' e senha preenchidos.", flush=True)

        btn_entrar = driver.find_element(By.CSS_SELECTOR, "button.btn-login, button[name='submit']")
        btn_entrar.click()
        print("✅ Botão 'ENTRAR' clicado. Aguardando autenticação...", flush=True)
    except Exception as e:
        print(f"❌ Erro na tela de login: {e}", flush=True)
        return False

    # 3. Tela de Seleção de Vínculo: servidor | 2011656
    print("\n--- PASSO 3: SELEÇÃO DO VÍNCULO (SERVIDOR | 2011656) ---", flush=True)
    time.sleep(2)
    matricula = credenciais.get("matricula", MATRICULA_SERVIDOR)

    try:
        # Aguarda a tela de vínculos aparecer ou verifica se já caiu na home
        for _ in range(20):
            if "vinculos" in driver.current_url or driver.execute_script("return !!document.querySelector('a[href*=\"/polare/vinculos/\"]');"):
                break
            time.sleep(0.5)

        # Seleciona dinamicamente o link que contém 'servidor' e a matrícula '2011656'
        url_vinculo = driver.execute_script("""
            const matricula = arguments[0];
            const links = Array.from(document.querySelectorAll('a[href*="/polare/vinculos/"]'));
            if (!links.length) return null;

            // 1. Prioridade: link com 'servidor', matrícula e 'registros' no container
            let linkEscolhido = links.find(a => {
                const card = a.closest('[role="radio"]') || a.parentElement.parentElement;
                const texto = (card ? card.textContent : a.textContent || '').toLowerCase();
                return texto.includes('servidor') && texto.includes(matricula) && (texto.includes('registros') || texto.includes('academicos'));
            });

            // 2. Fallback: qualquer link com 'servidor' e matrícula
            if (!linkEscolhido) {
                linkEscolhido = links.find(a => {
                    const t = (a.textContent || '').toLowerCase();
                    return t.includes('servidor') && t.includes(matricula);
                });
            }

            // 3. Fallback: qualquer link com 'servidor'
            if (!linkEscolhido) {
                linkEscolhido = links.find(a => (a.textContent || '').toLowerCase().includes('servidor'));
            }

            if (linkEscolhido) {
                linkEscolhido.click();
                return linkEscolhido.href;
            }
            return null;
        """, matricula)

        if url_vinculo:
            print(f"✅ Vínculo de servidor (matrícula {matricula}) selecionado!", flush=True)
        else:
            print(f"ℹ️ Seleção de vínculo não necessária ou já redirecionado.", flush=True)
    except Exception as e:
        print(f"⚠️ Aviso ao selecionar vínculo: {e}", flush=True)

    # 4. Navega até 'Minhas Entregas' e clica em '+ Cadastrar entrega'
    print("\n--- PASSO 4: NAVEGANDO ATÉ CADASTRO DE ENTREGA ---", flush=True)
    time.sleep(2)
    try:
        btns_cadastrar = driver.find_elements(By.CSS_SELECTOR, "a[href*='/entregas/new']")
        if btns_cadastrar:
            driver.execute_script("arguments[0].click();", btns_cadastrar[0])
            print("✅ Botão '+ Cadastrar entrega' clicado!", flush=True)
        else:
            link_entregas = driver.find_elements(By.CSS_SELECTOR, "a[href*='/polare/entregas/current']")
            if link_entregas:
                driver.execute_script("arguments[0].click();", link_entregas[0])
                time.sleep(1.5)
                wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a[href*='/entregas/new']"))).click()
                print("✅ Navegado para '+ Cadastrar entrega'!", flush=True)
            else:
                print("Navegando diretamente para a URL de cadastro...", flush=True)
                driver.get("https://polare.ifrs.edu.br/polare/planos-individuais/1569/entregas/new?previousLink=meus-planos")
    except Exception as e:
        print(f"Acessando tela de cadastro diretamente: {e}", flush=True)
        driver.get("https://polare.ifrs.edu.br/polare/planos-individuais/1569/entregas/new?previousLink=meus-planos")

    return True


def preencher_formulario(driver, wait, tarefas, texto_semana, data_hoje):
    """Preenche todos os campos do formulário de entrega."""
    print("\n--- PASSO 5: PREENCHENDO FORMULÁRIO DE ENTREGA ---", flush=True)

    wait.until(EC.presence_of_element_located((By.ID, "tituloEntrega")))
    time.sleep(1)

    # 1. Processo: 5438
    driver.execute_script("""
        const sel = document.querySelector('#select-processos');
        if (sel) {
            sel.value = arguments[0];
            sel.dispatchEvent(new Event('input', { bubbles: true }));
            sel.dispatchEvent(new Event('change', { bubbles: true }));
            if (window.jQuery) {
                window.jQuery(sel).val(arguments[0]).trigger('change');
                if (window.jQuery.fn.selectpicker) {
                    try { window.jQuery(sel).selectpicker('val', arguments[0]); window.jQuery(sel).selectpicker('refresh'); } catch(e) {}
                }
            }
        }
    """, PROCESSO_VALOR)
    print(f"✅ Processo selecionado: {PROCESSO_VALOR}", flush=True)

    # 2. Atividade: 21127 (aguarda AJAX)
    print("Aguardando carregamento da atividade (21127) via AJAX...", flush=True)
    time.sleep(1.2)
    for _ in range(25):
        tem_opcoes = driver.execute_script("""
            const sel = document.querySelector('#select-atividade');
            if (!sel) return false;
            for (let i = 0; i < sel.options.length; i++) {
                if (sel.options[i].value === arguments[0] || sel.options[i].text.includes(arguments[1])) {
                    return true;
                }
            }
            return false;
        """, ATIVIDADE_VALOR, ATIVIDADE_TEXTO_BUSCA)
        if tem_opcoes:
            break
        time.sleep(0.4)

    driver.execute_script("""
        const sel = document.querySelector('#select-atividade');
        if (sel) {
            for (let i = 0; i < sel.options.length; i++) {
                if (sel.options[i].value === arguments[0] || sel.options[i].text.includes(arguments[1])) {
                    sel.selectedIndex = i;
                    sel.value = sel.options[i].value;
                    sel.dispatchEvent(new Event('input', { bubbles: true }));
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                    if (window.jQuery) {
                        window.jQuery(sel).val(sel.value).trigger('change');
                        if (window.jQuery.fn.selectpicker) {
                            try { window.jQuery(sel).selectpicker('val', sel.value); window.jQuery(sel).selectpicker('refresh'); } catch(e) {}
                        }
                    }
                    const hiddenAtiv = document.querySelector('#input-atividade-entrega');
                    if (hiddenAtiv) hiddenAtiv.value = sel.value;
                    break;
                }
            }
        }
    """, ATIVIDADE_VALOR, ATIVIDADE_TEXTO_BUSCA)
    print(f"✅ Atividade selecionada: 21127 ({ATIVIDADE_TEXTO_BUSCA})", flush=True)

    # 3. Título e Assunto Detalhado
    driver.execute_script("""
        const t = document.querySelector('#tituloEntrega');
        if (t) { t.value = arguments[0]; t.dispatchEvent(new Event('input', { bubbles: true })); t.dispatchEvent(new Event('change', { bubbles: true })); }
        const d = document.querySelector('#descricaoEntrega');
        if (d) { d.value = arguments[0]; d.dispatchEvent(new Event('input', { bubbles: true })); d.dispatchEvent(new Event('change', { bubbles: true })); }
    """, texto_semana)
    print(f"✅ Título e Assunto preenchidos: '{texto_semana}'", flush=True)

    # 4. Data Final (Hoje) e Fechamento do Popup de Calendário
    driver.execute_script("""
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
    """, data_hoje)
    print(f"✅ Data final preenchida ({data_hoje}) e popup do calendário fechado com sucesso.", flush=True)

    # 5. Status: "Em execução" (#status2)
    driver.execute_script("""
        const r = document.querySelector('#status2');
        if (r) { r.checked = true; r.dispatchEvent(new Event('change', { bubbles: true })); }
    """)
    print("✅ Status definido: 'Em execução'", flush=True)

    # 6. Inserção das Subtarefas com Log Detalhado
    print(f"\n📝 Inserindo {len(tarefas)} subtarefas da entrega...", flush=True)
    sucessos = 0
    falhas = 0

    for i, tarefa in enumerate(tarefas, 1):
        resumo = tarefa[:45] + ("..." if len(tarefa) > 45 else "")
        print(f"[{i}/{len(tarefas)}] Inserindo: {resumo}", end=" ", flush=True)

        try:
            driver.execute_script("""
                const input = document.querySelector('#input-new-subtarefa');
                input.focus();
                input.value = arguments[0];
                input.dispatchEvent(new Event('input', { bubbles: true }));
                input.dispatchEvent(new Event('change', { bubbles: true }));
            """, tarefa)

            time.sleep(0.2)

            driver.execute_script("""
                const btn = document.querySelector('#btn-add-subtarefa');
                btn.removeAttribute('disabled');
                btn.disabled = false;
                btn.click();
            """)

            for _ in range(15):
                limpo = driver.execute_script("const input = document.querySelector('#input-new-subtarefa'); return input ? (input.value === '') : false;")
                if limpo:
                    break
                time.sleep(0.1)

            print("✅ Feito", flush=True)
            sucessos += 1
            time.sleep(0.3)
        except Exception as err:
            print(f"❌ Erro ({err})", flush=True)
            falhas += 1

    print("\n" + "=" * 45, flush=True)
    print(f"FIM! Sucessos: {sucessos} | Falhas: {falhas}", flush=True)
    print("=" * 45, flush=True)

    # 7. Salvar entrega
    print("\nTodos os campos foram preenchidos.", flush=True)
    confirmar = input("👉 Deseja clicar em 'Adicionar entrega' para salvar agora? (s/n): ")
    if confirmar.lower() == 's':
        try:
            driver.execute_script("const btn = document.querySelector('button.adiciona-entrega'); if (btn) btn.click();")
            print("🚀 Entrega salva com sucesso no Polare!", flush=True)
            time.sleep(2)
        except Exception as e:
            print(f"❌ Erro ao salvar: {e}", flush=True)


def main():
    print("=" * 60, flush=True)
    print("🤖 ROBÔ POLARE - AUTOMAÇÃO END-TO-END (IFRS)", flush=True)
    print("=" * 60, flush=True)

    credenciais = carregar_credenciais()
    tarefas = carregar_tarefas()
    texto_semana, data_hoje = calcular_semana_referencia()

    print(f"📌 Usuário: {credenciais['usuario']}", flush=True)
    print(f"📌 Matrícula: {credenciais['matricula']}", flush=True)
    print(f"📌 Título e Assunto: '{texto_semana}'", flush=True)
    print(f"📅 Data Final (hoje): {data_hoje}", flush=True)
    print(f"📋 Subtarefas carregadas: {len(tarefas)} itens de '{ARQUIVO_TAREFAS}'", flush=True)

    driver = iniciar_navegador()
    wait = WebDriverWait(driver, 15)

    try:
        sucesso_login = realizar_login_completo(driver, wait, credenciais)
        if sucesso_login:
            preencher_formulario(driver, wait, tarefas, texto_semana, data_hoje)
        else:
            print("Não foi possível prosseguir com o preenchimento automático.", flush=True)

        input("\nPressione ENTER para fechar o navegador...")
    finally:
        driver.quit()
        print("Navegador finalizado.", flush=True)


if __name__ == "__main__":
    main()
