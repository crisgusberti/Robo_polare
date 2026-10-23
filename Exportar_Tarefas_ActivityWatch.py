"""
Robô Polare - Exportação e Consolidação Semanal do ActivityWatch (Python Puro)
Autor: Cristian Gusberti (IFRS)

Zero dependências externas! Utiliza apenas a biblioteca padrão do Python:
- urllib.request para consultar o ActivityWatch e a API do Gemini
- PowerShell nativo para emitir notificações no Windows 11
- Grava diretamente em 'Tarefas da Semana.txt'
"""

import os
import sys
import json
import time
import traceback
import subprocess
from datetime import datetime, timedelta
import urllib.request
import urllib.error

# Força o diretório de trabalho a ser a pasta onde o script reside
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
if BASE_DIR:
    try:
        os.chdir(BASE_DIR)
    except Exception:
        pass

AW_URL = "http://localhost:5600/api/0"
ARQUIVO_SAIDA = "Tarefas da Semana.txt"
ARQUIVO_LOG_BRUTO = "resumo-semana.txt"
ARQUIVO_LOG_EXECUCAO = "execucao_activitywatch.log"
ARQUIVO_CONFIG = "config_acesso.json"


def registrar_log(msg):
    """Exibe no console e grava no arquivo 'execucao_activitywatch.log' para diagnóstico."""
    print(msg, flush=True)
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(ARQUIVO_LOG_EXECUCAO, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass


def obter_chave_gemini():
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key

    if os.path.exists(ARQUIVO_CONFIG):
        try:
            with open(ARQUIVO_CONFIG, "r", encoding="utf-8") as f:
                dados = json.load(f)
                key = dados.get("gemini_api_key", "").strip()
                if key:
                    return key
        except Exception:
            pass
    return ""


def obter_dados_activitywatch():
    try:
        req = urllib.request.Request(f"{AW_URL}/buckets/", headers={"User-Agent": "RoboPolare/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            buckets = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"Não foi possível conectar ao ActivityWatch em {AW_URL}. Verifique se o ActivityWatch está aberto e rodando no seu computador.") from e

    window_bucket_id = next((b for b in buckets.keys() if b.startswith("aw-watcher-window_")), None)
    if not window_bucket_id:
        raise RuntimeError("Bucket de janelas ativas (aw-watcher-window_*) não encontrado no ActivityWatch.")

    fim = datetime.now()
    inicio = fim - timedelta(days=7)
    timeperiod = f"{inicio.isoformat()}/{fim.isoformat()}"

    query = [
        f'events = query_bucket("{window_bucket_id}");',
        'merged = merge_events_by_keys(events, ["app", "title"]);',
        'RETURN = sort_by_duration(merged);'
    ]

    payload = json.dumps({"timeperiods": [timeperiod], "query": query}).encode("utf-8")
    req_query = urllib.request.Request(
        f"{AW_URL}/query/",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "RoboPolare/1.0"},
        method="POST"
    )

    with urllib.request.urlopen(req_query, timeout=20) as resp:
        resultado = json.loads(resp.read().decode("utf-8"))

    if not resultado or not isinstance(resultado, list):
        raise RuntimeError("Resposta inesperada da query do ActivityWatch.")

    itens = resultado[0] if isinstance(resultado[0], list) else resultado
    linhas = []
    for item in itens:
        duracao = item.get("duration", 0)
        if duracao >= 60:
            minutos = round(duracao / 60)
            data = item.get("data", {})
            app = data.get("app", "desconhecido")
            title = data.get("title", "")
            linhas.append(f"[{minutos} min] {app} - {title}")

    return "\n".join(linhas)


def gerar_relatorio_com_gemini(log_bruto, api_key):
    if not api_key:
        raise RuntimeError(
            "Chave de API do Gemini não informada! Configure sua chave no app_polare.py (botão '🔑 Definir Usuário / Senha') ou no arquivo 'config_acesso.json' ou na variável GEMINI_API_KEY."
        )

    prompt = f"""
Você é o assistente técnico de registros acadêmicos e TI do IFRS (Reitoria / Coordenadoria de Registros Acadêmicos).
Sua missão é ler o registro bruto de janelas ativas e tempo gasto na semana exportado do ActivityWatch e consolidar em um relatório de atividades semanal no padrão formal exigido pela instituição.

REGRAS RIGOROSAS DE FORMATAÇÃO E ESTILO:
1. FORMATO TEXTO PURO: Não utilize formatação Markdown (não use negrito com asteriscos, não use títulos com #, não use marcações de cabeçalho).
2. PONTUAÇÃO OBRIGATÓRIA: Toda linha DEVE iniciar exatamente com "- " e finalizar obrigatoriamente com ponto e vírgula ";".
3. DESCARTE DE RUÍDOS: Ignore completamente qualquer janela de uso pessoal ou do sistema operacional (como WhatsApp pessoal, LockApp.exe, Configurações do Windows, instaladores/atualizadores, YouTube/músicas, exames médicos, notícias pessoais, etc.). Considere apenas atividades de trabalho institucional do IFRS.

REGRAS DE CONSOLIDAÇÃO E AGRUPAMENTO:
- E-MAILS INSTITUCIONAIS:
  A primeira linha do relatório DEVE ser fixa consolidando os e-mails do servidor e do setor:
  "- Atendimento e encaminhamento das demandas recebidas pelos e-mails institucionais (cristian.gusberti@ifrs.edu.br e proen.registros@ifrs.edu.br);"
  Além disso, se houver pautas relevantes identificadas nos títulos dos e-mails (como inscrição ENEM, dúvidas acadêmicas, orientações curriculares, etc.), crie linhas específicas detalhando essas demandas.

- CHAMADOS GLPI:
  Identifique os números de chamados do GLPI no título da janela (ex: "ID 25526" ou "GLPI 25526") e formate estritamente como:
  "- GLPI [Número] - [Descrição resumida do chamado];"

- SISTEMAS, BANCO DE DADOS E DOCUMENTOS (Agrupar tarefas correlatas):
  Agrupe e resuma em itens claros as atividades técnicas, por exemplo:
  * Documentos e normas: Minutas de Instrução Normativa (ex: Critérios de Matrícula), Planos de Transição e Migração Curricular (ex: Letras), análise de PPCs de cursos técnicos/superiores dos campi, ofícios e pareceres.
  * Certificação digital: SafeID, e-CNPJ A3, Safeweb, RAPSign para diplomação digital.
  * Banco de Dados e Sistemas: Execução de scripts no banco de produção (SIG_PRODUÇÃO via DBeaver), gestão no SIGAA, SIGAdmin, SIPAC e planilhas de prioridades de customização.
  * Projetos de automação: Robô Polare (automação IFRS).

- REUNIÕES (GOOGLE MEET):
  Liste cada reunião de trabalho identificada na semana no padrão:
  "- Meet - [Nome ou código da reunião];"

- GOOGLE CHAT (ÚLTIMA LINHA OBRIGATÓRIA):
  Analise todas as ocorrências de "Google Chat - [Nome] - Chat" da semana. Contabilize as pessoas/salas únicas (mesmo se abertas em navegadores diferentes, conte apenas uma vez).
  A ÚLTIMA linha do relatório DEVE ser estritamente o totalizador no formato:
  "- Chat - Atendimentos na semana: [Total] ([X] conversas individuais e [Y] salas/grupos de setores);"

REGISTROS BRUTOS DO ACTIVITYWATCH DA SEMANA:
{log_bruto}
"""

    modelos = ["gemini-3.8-flash", "gemini-flash-latest", "gemini-3.5-flash", "gemini-3.1-flash-lite"]
    dados = None
    ultimo_erro = None

    for modelo in modelos:
        print(f"   -> Conectando ao modelo: {modelo}...", flush=True)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={api_key}"
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")

        for tentativa in range(1, 4):
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    dados = json.loads(resp.read().decode("utf-8"))
                    break
            except urllib.error.HTTPError as e:
                corpo = e.read().decode("utf-8")
                ultimo_erro = f"HTTP {e.code}: {corpo}"
                if e.code in (503, 429) and tentativa < 3:
                    tempo_espera = tentativa * 3
                    print(f"   ⚠️ Modelo {modelo} em alta demanda (503). Aguardando {tempo_espera}s para tentar novamente ({tentativa}/3)...", flush=True)
                    time.sleep(tempo_espera)
                    continue
                else:
                    break
            except Exception as e:
                ultimo_erro = str(e)
                break

        if dados and "candidates" in dados and len(dados["candidates"]) > 0:
            break

    if not dados or "candidates" not in dados:
        raise RuntimeError(
            f"Erro na API do Gemini: Os servidores do Google estão temporariamente sobrecarregados (alta demanda). "
            f"Detalhes: {ultimo_erro}\nPor favor, aguarde cerca de 1 ou 2 minutos e tente novamente."
        )

    texto = ""
    try:
        texto = dados["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        raise RuntimeError(f"Resposta inesperada do Gemini: {dados}")

    if texto.startswith("```"):
        linhas = texto.split("\n")
        if linhas[0].startswith("```"):
            linhas = linhas[1:]
        if linhas and linhas[-1].startswith("```"):
            linhas = linhas[:-1]
        texto = "\n".join(linhas).strip()

    return texto


def enviar_notificacao_windows(titulo, mensagem):
    script_ps = f"""
    try {{
        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;
        $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);
        $toastXml = [xml]$template.GetXml();
        $toastXml.GetElementsByTagName('text')[0].AppendChild($toastXml.CreateTextNode('{titulo.replace("'", "''")}')) > $null;
        $toastXml.GetElementsByTagName('text')[1].AppendChild($toastXml.CreateTextNode('{mensagem.replace("'", "''")}')) > $null;
        $xml = New-Object Windows.Data.Xml.Dom.XmlDocument;
        $xml.LoadXml($toastXml.OuterXml);
        $toast = [Windows.UI.Notifications.ToastNotification]::new($xml);
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Robô Polare').Show($toast);
    }} catch {{
        Add-Type -AssemblyName System.Windows.Forms;
        $notify = New-Object System.Windows.Forms.NotifyIcon;
        $notify.Icon = [System.Drawing.SystemIcons]::Information;
        $notify.BalloonTipTitle = '{titulo.replace("'", "''")}';
        $notify.BalloonTipText = '{mensagem.replace("'", "''")}';
        $notify.Visible = $True;
        $notify.ShowBalloonTip(5000);
    }}
    """.replace("\n", " ")

    try:
        subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script_ps], capture_output=True, text=True, timeout=10)
    except Exception:
        pass


def main():
    registrar_log("=" * 60)
    registrar_log("🤖 ROBÔ POLARE - EXPORTAÇÃO DO ACTIVITYWATCH (PYTHON PURO)")
    registrar_log(f"Início da execução: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    registrar_log(f"Pasta de trabalho: {os.getcwd()}")
    registrar_log("=" * 60)

    try:
        api_key = obter_chave_gemini()
        if not api_key:
            registrar_log("⚠️ Chave do Gemini não configurada!")
            registrar_log("   Dica: Configure no Robo_Polare.py ('🔑 Definir Usuário / Senha') ou no config_acesso.json.")

        registrar_log("\n1. Consultando ActivityWatch (últimos 7 dias)...")
        log_bruto = obter_dados_activitywatch()

        if not log_bruto.strip():
            registrar_log("⚠️ Nenhum registro com mais de 60 segundos foi encontrado nos últimos 7 dias.")
            return

        with open(ARQUIVO_LOG_BRUTO, "w", encoding="utf-8") as f:
            f.write(log_bruto)
        registrar_log(f"   ✅ Logs coletados com sucesso (backup em '{ARQUIVO_LOG_BRUTO}').")

        registrar_log("\n2. Consolidando tarefas com IA Gemini...")
        relatorio = gerar_relatorio_com_gemini(log_bruto, api_key)

        registrar_log(f"\n3. Salvando tarefas consolidadas em '{ARQUIVO_SAIDA}'...")
        with open(ARQUIVO_SAIDA, "w", encoding="utf-8") as f:
            f.write(relatorio + "\n")
        registrar_log(f"   ✅ Arquivo '{ARQUIVO_SAIDA}' atualizado com sucesso!")

        total_linhas = len([l for l in relatorio.split("\n") if l.strip().startswith("-")])
        registrar_log(f"   📊 Total de entregas/subtarefas geradas: {total_linhas}")

        registrar_log("\n4. Disparando notificação no Windows...")
        enviar_notificacao_windows(
            "Robô Polare - Tarefas da Semana Prontas!",
            f"{total_linhas} tarefas foram consolidadas do ActivityWatch e salvas no TXT. Abra para revisar!"
        )
        registrar_log("   ✅ Notificação emitida com sucesso.")

        registrar_log("\n" + "=" * 60)
        registrar_log("🎉 Rotina finalizada com sucesso!")
        registrar_log(f"👉 Próximo passo: Abra '{ARQUIVO_SAIDA}', revise e execute o Robô Polare.")
        registrar_log("=" * 60 + "\n")

    except Exception as e:
        registrar_log(f"\n❌ Erro ao executar a rotina: {e}")
        registrar_log(traceback.format_exc())
        enviar_notificacao_windows("Robô Polare - Erro na Exportação", str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
