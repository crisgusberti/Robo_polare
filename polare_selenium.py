"""
Robô Polare - Automação de Entregas (Selenium)
Autor: Cristian Gusberti (IFRS)

Atualizações:
- Resolve o erro 'element not interactable' em selects estilizados pelo Bootstrap / Cosmos
- Disparo de eventos nativos e jQuery para carregar opções AJAX da atividade
- Seleção direta do Processo 5438 e Atividade 21127 (Assessoria, Apoio ou Atendimento Técnico)
- Login manual no Polare sem criar perfil separado
- Logs no console em tempo real: [x/total] Inserindo: ... ✅ Feito
"""

import os
import sys
import time
from datetime import datetime, timedelta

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

# ================= CONFIGURAÇÕES =================
ARQUIVO_TAREFAS = "Tarefas da Semana.txt"
URL_INICIAL_POLARE = "https://polare.ifrs.edu.br/polare/"

PROCESSO_VALOR = "5438"
ATIVIDADE_VALOR = "21127"
ATIVIDADE_TEXTO_BUSCA = "Assessoria"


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


def aguardar_tela_cadastro(driver):
    """
    Aguarda o usuário fazer login e navegar até a tela de cadastro.
    Se o usuário pressionar Enter na tela errada, orienta e repete sem quebrar.
    """
    print("\n" + "=" * 58, flush=True)
    print("🚨 AGUARDANDO AÇÃO DO USUÁRIO NO POLARE 🚨", flush=True)
    print("1. O navegador foi aberto.")
    print("2. Faça seu LOGIN no Polare normalmente.")
    print("3. Navegue até a tela do formulário 'Cadastro de entrega'")
    print("   (onde aparecem os campos de Processo, Título e Subtarefas).")
    print("=" * 58, flush=True)

    while True:
        input("👉 Quando estiver visualizando a página de CADASTRO, pressione ENTER aqui...")

        # Se houver mais de uma aba aberta pelo login, alterna para a última ativa
        try:
            abas = driver.window_handles
            if abas:
                driver.switch_to.window(abas[-1])
        except Exception:
            pass

        print("Verificando se os campos da tela de cadastro estão presentes...", flush=True)

        encontrou = driver.execute_script("""
            return !!(document.querySelector('#input-new-subtarefa') || 
                      document.querySelector('#tituloEntrega') || 
                      document.querySelector('#select-processos'));
        """)

        if encontrou:
            print("✅ Tela de Cadastro de Entrega localizada com sucesso! Iniciando automação...\n", flush=True)
            return True
        else:
            print("\n⚠️ AVISO: Não localizei os campos de cadastro nesta aba do navegador.", flush=True)
            print("Certifique-se de que navegou até a tela 'Cadastro de entrega'.")
            resposta = input("Deseja tentar novamente? (Pressione ENTER para tentar ou 's' para sair): ")
            if resposta.lower() == 's':
                return False


def selecionar_processo(driver, valor_processo):
    """
    Seleciona o Processo contornando o erro de 'element not interactable'
    causado pela estilização customizada de dropdowns do Polare (Bootstrap-select/Cosmos).
    """
    sucesso = driver.execute_script("""
        const sel = document.querySelector('#select-processos');
        if (!sel) return false;

        sel.value = arguments[0];
        sel.dispatchEvent(new Event('input', { bubbles: true }));
        sel.dispatchEvent(new Event('change', { bubbles: true }));

        // Dispara via jQuery para acionar os ouvintes do Polare e carregar Atividade via AJAX
        if (window.jQuery) {
            window.jQuery(sel).val(arguments[0]).trigger('change');
            if (window.jQuery.fn.selectpicker) {
                try {
                    window.jQuery(sel).selectpicker('val', arguments[0]);
                    window.jQuery(sel).selectpicker('refresh');
                } catch(e) {}
            }
        }
        return true;
    """, valor_processo)
    return sucesso


def selecionar_atividade(driver, valor_atividade, texto_busca):
    """
    Aguarda a requisição AJAX carregar as opções de Atividade e seleciona a opção 21127.
    """
    print("Aguardando carregamento das atividades via AJAX...", flush=True)
    
    # Aguarda até 15 segundos para que a opção apareça no select
    for _ in range(30):
        tem_opcoes = driver.execute_script("""
            const sel = document.querySelector('#select-atividade');
            if (!sel) return false;
            for (let i = 0; i < sel.options.length; i++) {
                if (sel.options[i].value === arguments[0] || sel.options[i].text.includes(arguments[1])) {
                    return true;
                }
            }
            return false;
        """, valor_atividade, texto_busca)

        if tem_opcoes:
            break
        time.sleep(0.5)

    # Executa a seleção via JavaScript
    texto_selecionado = driver.execute_script("""
        const sel = document.querySelector('#select-atividade');
        if (!sel) return null;

        let indexEscolhido = -1;
        for (let i = 0; i < sel.options.length; i++) {
            if (sel.options[i].value === arguments[0] || sel.options[i].text.includes(arguments[1])) {
                indexEscolhido = i;
                break;
            }
        }

        if (indexEscolhido >= 0) {
            sel.selectedIndex = indexEscolhido;
            sel.value = sel.options[indexEscolhido].value;

            sel.dispatchEvent(new Event('input', { bubbles: true }));
            sel.dispatchEvent(new Event('change', { bubbles: true }));

            if (window.jQuery) {
                window.jQuery(sel).val(sel.value).trigger('change');
                if (window.jQuery.fn.selectpicker) {
                    try {
                        window.jQuery(sel).selectpicker('val', sel.value);
                        window.jQuery(sel).selectpicker('refresh');
                    } catch(e) {}
                }
            }

            // Atualiza campos ocultos vinculados que o Polare utiliza
            const hiddenAtiv = document.querySelector('#input-atividade-entrega');
            if (hiddenAtiv) hiddenAtiv.value = sel.value;

            return sel.options[indexEscolhido].text;
        }
        return null;
    """, valor_atividade, texto_busca)

    return texto_selecionado


def preencher_campo_texto(driver, seletor_id, valor):
    """Preenche campo de texto com suporte a inputs normais e com máscaras."""
    driver.execute_script("""
        const el = document.querySelector('#' + arguments[0]);
        if (el) {
            el.focus();
            el.value = arguments[1];
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            if (window.jQuery) {
                window.jQuery(el).val(arguments[1]).trigger('change');
            }
        }
    """, seletor_id, valor)


def main():
    print("=" * 60, flush=True)
    print("🤖 ROBÔ POLARE - AUTOMAÇÃO DE ENTREGAS (IFRS)", flush=True)
    print("=" * 60, flush=True)

    tarefas = carregar_tarefas()
    texto_semana, data_hoje = calcular_semana_referencia()

    print(f"📌 Título e Assunto calculados: '{texto_semana}'", flush=True)
    print(f"📅 Data Final (hoje): {data_hoje}", flush=True)
    print(f"📋 Carregadas {len(tarefas)} tarefas de '{ARQUIVO_TAREFAS}'.", flush=True)

    if not tarefas:
        print(f"⚠️ Nenhuma tarefa encontrada no arquivo '{ARQUIVO_TAREFAS}'.", flush=True)
        continuar = input("Deseja continuar mesmo sem subtarefas? (s/n): ")
        if continuar.lower() != 's':
            return

    driver = iniciar_navegador()
    wait = WebDriverWait(driver, 15)

    try:
        print(f"\nAcessando o Polare: {URL_INICIAL_POLARE}", flush=True)
        driver.get(URL_INICIAL_POLARE)

        # Pausa para o usuário logar e navegar até a tela correta
        if not aguardar_tela_cadastro(driver):
            print("Operação cancelada pelo usuário.", flush=True)
            return

        print("⏳ Preenchendo campos do formulário...", flush=True)

        # 1. Processo: 5438
        if selecionar_processo(driver, PROCESSO_VALOR):
            print(f"✅ Processo selecionado: {PROCESSO_VALOR}", flush=True)
        else:
            print("⚠️ Campo #select-processos não encontrado.", flush=True)

        time.sleep(1.0)

        # 2. Atividade: 21127 (Assessoria, Apoio ou Atendimento Técnico)
        nome_atividade = selecionar_atividade(driver, ATIVIDADE_VALOR, ATIVIDADE_TEXTO_BUSCA)
        if nome_atividade:
            print(f"✅ Atividade selecionada: '{nome_atividade}' (value={ATIVIDADE_VALOR})", flush=True)
        else:
            print(f"⚠️ Atividade {ATIVIDADE_VALOR} não encontrada após aguardar carregamento AJAX.", flush=True)

        # 3. Título da Entrega
        preencher_campo_texto(driver, "tituloEntrega", texto_semana)
        print(f"✅ Título preenchido: '{texto_semana}'", flush=True)

        # 4. Assunto Detalhado (Descrição)
        preencher_campo_texto(driver, "descricaoEntrega", texto_semana)
        print(f"✅ Assunto detalhado preenchido: '{texto_semana}'", flush=True)

        # 5. Data Final (#dataFim) com a data de hoje
        preencher_campo_texto(driver, "dataFim", data_hoje)
        print(f"✅ Data final preenchida: {data_hoje}", flush=True)

        # 6. Status da Entrega: "Em execução" (#status2)
        driver.execute_script("""
            const r = document.querySelector('#status2');
            if (r) {
                r.checked = true;
                r.dispatchEvent(new Event('change', { bubbles: true }));
                if (window.jQuery) window.jQuery(r).trigger('change');
            }
        """)
        print("✅ Status definido: 'Em execução'", flush=True)

        # 7. Inserção das Subtarefas com Log Detalhado
        print(f"\n📝 Inserindo {len(tarefas)} subtarefas da entrega...", flush=True)

        # Localiza os elementos de subtarefa
        wait.until(EC.presence_of_element_located((By.ID, "input-new-subtarefa")))

        sucessos = 0
        falhas = 0

        for i, tarefa in enumerate(tarefas, 1):
            texto_resumido = tarefa[:45] + ("..." if len(tarefa) > 45 else "")
            print(f"[{i}/{len(tarefas)}] Inserindo: {texto_resumido}", end=" ", flush=True)

            try:
                # Digita no campo de texto e dispara eventos
                driver.execute_script("""
                    const input = document.querySelector('#input-new-subtarefa');
                    input.focus();
                    input.value = arguments[0];
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                    if (window.jQuery) window.jQuery(input).val(arguments[0]).trigger('input');
                """, tarefa)

                time.sleep(0.2)

                # Habilita e clica no botão "Adicionar"
                driver.execute_script("""
                    const btn = document.querySelector('#btn-add-subtarefa');
                    btn.removeAttribute('disabled');
                    btn.disabled = false;
                    btn.click();
                """)

                # Aguarda o campo de texto esvaziar (comportamento padrão após inserir)
                for _ in range(15):
                    limpo = driver.execute_script("""
                        const input = document.querySelector('#input-new-subtarefa');
                        return input ? (input.value === '') : false;
                    """)
                    if limpo:
                        break
                    time.sleep(0.1)

                print("✅ Feito", flush=True)
                sucessos += 1
                time.sleep(0.3)
            except Exception as err:
                print(f"❌ Erro ({err})", flush=True)
                falhas += 1

        # Relatório Final
        print("\n" + "=" * 45, flush=True)
        print(f"FIM! Sucessos: {sucessos} | Falhas: {falhas}", flush=True)
        print("=" * 45, flush=True)

        # 8. Pergunta antes de submeter
        print("\nTodos os campos foram preenchidos no Polare.")
        confirmar = input("👉 Deseja clicar em 'Adicionar entrega' para salvar agora? (s/n): ")
        if confirmar.lower() == 's':
            try:
                driver.execute_script("""
                    const btn = document.querySelector('button.adiciona-entrega');
                    if (btn) btn.click();
                """)
                print("🚀 Entrega adicionada com sucesso no Polare!", flush=True)
                time.sleep(2)
            except Exception as e:
                print(f"❌ Erro ao clicar no botão salvar: {e}", flush=True)

        input("\nPressione ENTER para fechar o navegador...")

    finally:
        driver.quit()
        print("Navegador finalizado.", flush=True)


if __name__ == "__main__":
    main()
