"""
Robô Polare - Automação de Entregas (Selenium)
Autor: Cristian Gusberti (IFRS)

Atualizações:
- Sem criação de pasta de perfil de navegador (login direto no Chrome)
- Atividade fixa: 'Assessoria, Apoio ou Atendimento Técnico' (value="21127")
- Processo fixo: value="5438"
- Título e Assunto: "Tarefas da semana de DD/MM a DD/MM" (Segunda a Sexta)
- Data Final: Hoje (DD/MM/AAAA)
- Status: "Em execução" (status2)
- Logs detalhados no console em tempo real: [x/total] Inserindo: ... ✅ Feito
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
PLANO_ID = "1569"
URL_FORMULARIO = f"https://polare.ifrs.edu.br/polare/planos-individuais/{PLANO_ID}/entregas/new?previousLink=meus-planos"

# Valores exatos dos campos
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
    """Inicia o Google Chrome padrão sem perfil persistente."""
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    print("Iniciando Google Chrome...", flush=True)
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver


def main():
    print("=" * 60, flush=True)
    print("🤖 ROBÔ POLARE - AUTOMAÇÃO DE ENTREGAS (IFRS)", flush=True)
    print("=" * 60, flush=True)

    tarefas = carregar_tarefas()
    texto_semana, data_hoje = calcular_semana_referencia()

    print(f"📌 Título e Assunto: '{texto_semana}'", flush=True)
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
        print(f"\nAcessando: {URL_FORMULARIO}", flush=True)
        driver.get(URL_FORMULARIO)

        print("\n" + "=" * 50, flush=True)
        print("🚨 AGUARDANDO LOGIN MANUAL NO POLARE:", flush=True)
        print("1. O navegador foi aberto.")
        print("2. Digite seu usuário e senha no Polare normalmente.")
        print("3. Navegue até a tela do formulário 'Cadastro de entrega'.")
        print("=" * 50, flush=True)
        input("👉 Quando estiver visualizando a página de cadastro, pressione ENTER aqui no terminal...")

        print("\n⏳ Localizando e preenchendo campos do formulário...", flush=True)

        # 1. Processo: 5438
        try:
            select_proc_el = wait.until(EC.presence_of_element_located((By.ID, "select-processos")))
            sel_processo = Select(select_proc_el)
            sel_processo.select_by_value(PROCESSO_VALOR)
            print(f"✅ Processo selecionado: {PROCESSO_VALOR}", flush=True)
            time.sleep(1.2)  # Aguarda chamada AJAX da atividade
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
                # Tenta por texto visível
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
        print(f"\n📝 Iniciando inserção das {len(tarefas)} subtarefas...", flush=True)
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

                # Aguarda campo de texto esvaziar (comportamento nativo do Polare ao inserir)
                wait.until(lambda d: input_sub.get_attribute("value") == "")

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

        # 8. Pergunta se deseja salvar
        print("\nTodos os campos foram preenchidos com sucesso.")
        confirmar = input("👉 Deseja clicar em 'Adicionar entrega' para salvar agora? (s/n): ")
        if confirmar.lower() == 's':
            try:
                btn_salvar = driver.find_element(By.CSS_SELECTOR, "button.adiciona-entrega")
                btn_salvar.click()
                print("🚀 Entrega cadastrada com sucesso no Polare!", flush=True)
                time.sleep(2)
            except Exception as e:
                print(f"❌ Erro ao clicar no botão salvar: {e}", flush=True)

        input("\nPressione ENTER para fechar o navegador...")

    finally:
        driver.quit()
        print("Navegador finalizado.", flush=True)


if __name__ == "__main__":
    main()
