# 🤖 Robô Polare & ActivityWatch - Automação End-to-End (IFRS)

Solução integrada para servidores do IFRS (Reitoria / Coordenadoria de Registros Acadêmicos):
1. **Coleta e Consolidação com IA:** Extrai os logs do **ActivityWatch**, limpa ruídos, formata com **Gemini 2.5 Flash** e grava em `Tarefas da Semana.txt`, emitindo notificação nativa no Windows 11.
2. **Lançamento Automático no Polare:** Lê `Tarefas da Semana.txt`, faz login via SSO, seleciona o vínculo (`servidor | 2011656`), preenche o formulário e lança as entregas no Polare via **Selenium**.

---

## 📁 Estrutura de Arquivos do Projeto

| Arquivo | Descrição |
| :--- | :--- |
| **`exportar-semana.mjs`** | Consulta a API local do ActivityWatch, consolida as tarefas com o Gemini e salva no TXT emitindo notificação no Windows 11. |
| **`Exportar Tarefas ActivityWatch.bat`** | Executa a extração e consolidação semanal com dois cliques. |
| **`polare_selenium.py`** | Script de automação completo em Python usando Selenium (executa login, vínculo, formulário e subtarefas). |
| **`app_polare.py`** | Interface Desktop gráfica em Tkinter: permite configurar credenciais, disparar a extração do ActivityWatch e lançar no Polare com console ao vivo. |
| **`Robo Polare Selenium.bat`** | Script batch para executar a automação do Polare com dois cliques no Windows. |
| **`Tarefas da Semana.txt`** | Arquivo de texto com a lista de entregas consolidadas pronta para revisão e importação. |
| **`config_acesso.json`** | Armazenamento local das credenciais e chave Gemini *(protegido no `.gitignore`)*. |
| **`requirements.txt`** | Dependências leves (`selenium` e `webdriver-manager`). |
| **`Como Utilizar.txt`** | Manual de uso e detalhes do passo a passo. |

---

## ⚡ 1. Extração Semanal via ActivityWatch

- **Origem dos dados:** API local do ActivityWatch (`http://localhost:5600/api/0`).
- **Filtro:** Janelas com duração >= 60 segundos nos últimos 7 dias.
- **Processamento:** O modelo `gemini-2.5-flash` consolida pautas de e-mails institucionais, chamados GLPI, documentos/PPCs, reuniões Meet e o totalizador do Google Chat.
- **Notificação:** Emite um alerta sonoro e visual nativo no Windows 11 informando a conclusão.
- **Agendamento no Windows (Sexta-feira às 17h):**
  ```powershell
  Register-ScheduledTask -TaskName "RoboPolare_ActivityWatch" -Action (New-ScheduledTaskAction -Execute "node" -Argument "exportar-semana.mjs" -WorkingDirectory "$PWD") -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At 5pm)
  ```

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
