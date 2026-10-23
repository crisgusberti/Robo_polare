# 🤖 Robô Polare & ActivityWatch - Automação End-to-End (IFRS)

Solução integrada para servidores do IFRS (Reitoria / Coordenadoria de Registros Acadêmicos):
1. **Coleta e Consolidação com IA:** Extrai os logs do **ActivityWatch**, limpa ruídos, formata com **Gemini 3.8 Flash** e grava em `Tarefas da Semana.txt`, emitindo notificação nativa no Windows 11.
2. **Lançamento Automático no Polare:** Lê `Tarefas da Semana.txt`, faz login via SSO, seleciona o vínculo (`servidor | 2011656`), preenche o formulário e lança as entregas no Polare via **Selenium**.

---

## 📁 Estrutura de Arquivos do Projeto

| Arquivo | Descrição |
| :--- | :--- |
| **`Exportar_Tarefas_ActivityWatch.py`** | Consulta a API local do ActivityWatch, consolida as tarefas com a IA Gemini (gemini-3.8-flash) e salva no TXT emitindo notificação nativa no Windows 11. |
| **`Exportar_Tarefas_ActivityWatch.bat`** | Executa a rotina de exportação do ActivityWatch com dois cliques. |
| **`Robo_Polare.py`** | Interface Desktop gráfica em Tkinter: permite configurar credenciais, disparar a extração do ActivityWatch e lançar no Polare com console ao vivo. |
| **`Robo_Polare.bat`** | Script batch para executar a automação do Polare com dois cliques no Windows. |
| **`polare_selenium.py`** | Script de automação para execução direta via terminal texto. |
| **`Tarefas da Semana.txt`** | Arquivo de texto com a lista de entregas consolidadas pronta para revisão e importação. |
| **`config_acesso.json`** | Armazenamento local das credenciais e chave Gemini *(protegido no `.gitignore`)*. |
| **`requirements.txt`** | Dependências leves (`selenium` e `webdriver-manager`). |
| **`Como Utilizar.txt`** | Manual de uso e detalhes do passo a passo. |

---

## ⚡ 1. Extração Semanal via ActivityWatch

- **Origem dos dados:** API local do ActivityWatch (`http://localhost:5600/api/0`).
- **Filtro:** Janelas com duração >= 60 segundos nos últimos 7 dias.
- **Processamento:** O modelo `gemini-3.8-flash` consolida pautas de e-mails institucionais, chamados GLPI, documentos/PPCs, reuniões Meet e o totalizador do Google Chat.
- **Notificação:** Emite um alerta sonoro e visual nativo no Windows 11 informando a conclusão.
- **Agendamento no Windows (Execução Silenciosa toda Sexta-feira às 17h):**
  Abra o PowerShell na pasta do projeto e execute:
  ```powershell
  $pythonExe = (Get-Command python).Source
  $pythonwExe = $pythonExe -replace 'python\.exe$', 'pythonw.exe'
  if (-not (Test-Path $pythonwExe)) { $pythonwExe = $pythonExe }
  $acao = New-ScheduledTaskAction -Execute $pythonwExe -Argument "Exportar_Tarefas_ActivityWatch.py" -WorkingDirectory "$PWD"
  $gatilho = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At 5pm
  Register-ScheduledTask -TaskName "RoboPolare_ActivityWatch" -Action $acao -Trigger $gatilho -Description "Exporta tarefas do ActivityWatch com Gemini silenciosamente toda sexta-feira às 17h" -Force
  ```
- **Log de execução:** A execução roda 100% silenciosa em segundo plano (sem janelas do DOS). O histórico detalhado (data, hora, status e erros) é gravado automaticamente em `execucao_activitywatch.log`.

---

## 🚀 2. Lançamento Automático no Polare

1. **Acesso e Autenticação:** Clica em "Logar Com" e preenche usuário e senha no SSO.
2. **Seleção de Vínculo:** Clica dinamicamente no vínculo de servidor associado à matrícula `2011656` (*Coord. de Registros Acadêmicos*).
3. **Preenchimento dos Campos:**
   - **Processo:** `5438`.
   - **Atividade:** `21127` (*Assessoria, Apoio ou Atendimento Técnico*).
   - **Título e Assunto:** `"Tarefas da semana de DD/MM a DD/MM"` (segunda a sexta).
   - **Prazo:** Data de hoje com fechamento automático do popup do calendário.
   - **Status:** `Em execução`.
   - **Subtarefas:** Inserção sequencial com logs em tempo real.

---

## 🔒 Segurança de Senha e Git

O seu usuário, senha do Polare e chave Gemini ficam armazenados **apenas no seu computador** no arquivo local **`config_acesso.json`**. 
O arquivo `.gitignore` foi configurado para ignorar `config_acesso.json`, garantindo que suas credenciais **nunca** sejam enviadas ao GitHub.
