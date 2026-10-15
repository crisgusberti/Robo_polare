"""
Robô Polare - Automação de Entregas (Selenium)
Autor: Cristian Gusberti (IFRS)

Fluxo de Execução:
1. Abre o Google Chrome na página do Polare.
2. Aguarda você fazer o login manualmente e navegar até a tela de Cadastro de Entrega.
3. Você volta ao terminal e pressiona ENTER.
4. O robô valida se a tela correta está aberta (sem quebrar se você precisar tentar de novo).
5. Preenche automaticamente:
   - Processo: 5438
   - Atividade: 21127 (Assessoria, Apoio ou Atendimento Técnico)
   - Título e Assunto: "Tarefas da semana de DD/MM a DD/MM" (Segunda a Sexta)
   - Data Final: Data de hoje (DD/MM/AAAA)
   - Status: "Em execução"
   - Subtarefas: lê o TXT com log detalhado de progresso item a item
"""

import os
import sys
import time
from datetime import datetime, timedelta

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait, Select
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
ATIVIDADE_TEXTO = "Assessoria, Apoio ou Atendimento Técnico"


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

        print("Verificando se os campos da tela de cadastro estão visíveis...", flush=True)

        # Procura por elementos característicos da tela de cadastro
        encontrou = False
        try:
            # Verifica se input-new-subtarefa ou tituloEntrega está presente
            elementos_sub = driver.find_elements(By.ID, "input-new-subtarefa")
            elementos_tit = driver.find_elements(By.ID, "tituloEntrega")
            if elementos_sub or elementos_tit:
                encontrou = True
        except Exception:
            encontrou = False

        if encontrou:
            print("✅ Tela de Cadastro de Entrega localizada com sucesso! Iniciando automação...\n", flush=True)
            return True
        else:
            print("\n⚠️ AVISO: Não localizei os campos de cadastro nesta aba do navegador.", flush=True)
            print("Certifique-se de que navegou até a tela 'Cadastro de entrega'.")
            resposta = input("Deseja tentar novamente? (Pressione ENTER para tentar ou 's' para sair): ")
            if resposta.lower() == 's':
                return False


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
        try:
            select_proc_el = wait.until(EC.presence_of_element_located((By.ID, "select-processos")))
            sel_processo = Select(select_proc_el)
            sel_processo.select_by_value(PROCESSO_VALOR)
            print(f"✅ Processo selecionado: {PROCESSO_VALOR}", flush=True)
            time.sleep(1.5)  # Aguarda a requisição AJAX das atividades
        except Exception as e:
            print(f"⚠️ Erro ao selecionar processo: {e}", flush=True)

        # 2. Atividade: 21127 (Assessoria, Apoio ou Atendimento Técnico)
        try:
            select_ativ_el = wait.until(EC.presence_of_element_located((By.ID, "select-atividade")))
            sel_atividade = Select(select_ativ_el)

            # Aguarda carregar opções do AJAX
            for _ in range(12):
                if any(opt.get_attribute("value") == ATIVIDADE_VALOR for opt in sel_atividade.options):
                    break
                time.sleep(0.5)

            try:
                sel_atividade.select_by_value(ATIVIDADE_VALOR)
                print(f"✅ Atividade selecionada: '{ATIVIDADE_TEXTO}' (value={ATIVIDADE_VALOR})", flush=True)
            except Exception:
                sel_atividade.select_by_visible_text(ATIVIDADE_TEXTO)
                print(f"✅ Atividade selecionada por texto: '{ATIVIDADE_TEXTO}'", flush=True)
            time.sleep(0.5)
        except Exception as e:
            print(f"⚠️ Erro ao selecionar atividade ({ATIVIDADE_VALOR}): {e}", flush=True)

        # 3. Título da Entrega
        try:
            titulo_el = wait.until(EC.visibility_of_element_located((By.ID, "tituloEntrega")))
            titulo_el.clear()
            titulo_el.send_keys(texto_semana)
            print(f"✅ Título preenchido: '{texto_semana}'", flush=True)
        except Exception as e:
            print(f"❌ Erro no título: {e}", flush=True)

        # 4. Assunto Detalhado (Descrição)
        try:
            desc_el = wait.until(EC.visibility_of_element_located((By.ID, "descricaoEntrega")))
            desc_el.clear()
            desc_el.send_keys(texto_semana)
            print(f"✅ Assunto detalhado preenchido: '{texto_semana}'", flush=True)
        except Exception as e:
            print(f"❌ Erro na descrição: {e}", flush=True)

        # 5. Data Final (#dataFim) com a data de hoje
        try:
            data_fim_el = driver.find_element(By.ID, "dataFim")
            data_fim_el.clear()
            data_fim_el.send_keys(data_hoje)
            print(f"✅ Data final preenchida: {data_hoje}", flush=True)
        except Exception as e:
            print(f"⚠️ Erro na data final: {e}", flush=True)

        # 6. Status da Entrega: "Em execução" (#status2)
        try:
            status_em_execucao = driver.find_element(By.ID, "status2")
            if not status_em_execucao.is_selected():
                driver.execute_script("arguments[0].click();", status_em_execucao)
            print("✅ Status definido: 'Em execução'", flush=True)
        except Exception as e:
            print(f"⚠️ Erro no status: {e}", flush=True)

        # 7. Inserção das Subtarefas com Log Detalhado
        print(f"\n📝 Inserindo {len(tarefas)} subtarefas da entrega...", flush=True)
        input_sub = wait.until(EC.visibility_of_element_located((By.ID, "input-new-subtarefa")))
        btn_add = driver.find_element(By.ID, "btn-add-subtarefa")

        sucessos = 0
        falhas = 0

        for i, tarefa in enumerate(tarefas, 1):
            texto_resumido = tarefa[:45] + ("..." if len(tarefa) > 45 else "")
            print(f"[{i}/{len(tarefas)}] Inserindo: {texto_resumido}", end=" ", flush=True)

            try:
                # Foca e limpa
                driver.execute_script("arguments[0].value = '';", input_sub)
                input_sub.send_keys(tarefa)

                # Aguarda botão habilitar
                wait.until(lambda d: btn_add.is_enabled())

                # Clica em adicionar
                btn_add.click()

                # Aguarda o campo de texto esvaziar (comportamento nativo do Polare)
                wait.until(lambda d: input_sub.get_attribute("value") == "")

                print("✅ Feito", flush=True)
                sucessos += 1
                time.sleep(0.35)
            except Exception as err:
                print(f"❌ Erro ({err})", flush=True)
                falhas += 1

        # Relatório Final
        print("\n" + "=" * 45, flush=True)
        print(f"FIM! Sucessos: {sucessos} | Falhas: {falhas}", flush=True)
        print("=" * 45, flush=True)

        # 8. Pergunta antes de submeter
        print("\nTodos os campos foram preenchidos.")
        confirmar = input("👉 Deseja clicar em 'Adicionar entrega' para salvar agora? (s/n): ")
        if confirmar.lower() == 's':
            try:
                btn_salvar = driver.find_element(By.CSS_SELECTOR, "button.adiciona-entrega")
                btn_salvar.click()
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
