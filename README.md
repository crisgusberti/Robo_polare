# 🤖 Robô Polare - Automação End-to-End (IFRS)

Automação completa e leve desenvolvida para realizar o fluxo de ponta a ponta: login no SSO, seleção de vínculo, navegação, preenchimento e lançamento semanal de entregas e subtarefas no sistema **Polare** (IFRS).

---

## 📁 Estrutura de Arquivos do Projeto

| Arquivo | Descrição |
| :--- | :--- |
| **`polare_selenium.py`** | Script de automação completo em Python usando Selenium (executa login, vínculo, formulário e subtarefas). |
| **`app_polare.py`** | Aplicação Desktop gráfica em Tkinter com botão para configurar usuário/senha e terminal de logs em tempo real. |
| **`Robo Polare Selenium.bat`** | Script batch para execução no Windows com dois cliques (instala dependências automaticamente). |
| **`Tarefas da Semana.txt`** | Lista das tarefas e entregas semanais lidas linha a linha pelo robô. |
| **`requirements.txt`** | Dependências leves (`selenium` e `webdriver-manager`). |
| **`Como Utilizar.txt`** | Manual de uso e detalhes do passo a passo. |

---

## ⚙️ Fluxo de Automação End-to-End

1. **Acesso e Autenticação**:
   - Acessa a tela inicial do Polare e clica em **"Logar Com"**.
   - Preenche **Usuário** e **Senha** na tela de Autenticação Integrada (DTI/SSO) e clica em **"ENTRAR"**.
2. **Seleção de Vínculo**:
   - Seleciona automaticamente o vínculo de **servidor** associado à matrícula **`2011656`** (*Coord. de Registros Acadêmicos - Reitoria*), independente de alterações de UUID da sessão.
3. **Navegação**:
   - Navega até **Minhas Entregas** e clica em **"+ Cadastrar entrega"**.
4. **Preenchimento dos Campos**:
   - **Processo**: Seleciona a opção `5438`.
   - **Atividade**: Seleciona a opção `21127` (*Assessoria, Apoio ou Atendimento Técnico*).
   - **Título e Assunto Detalhado**: `"Tarefas da semana de DD/MM a DD/MM"` (calculado automaticamente de segunda a sexta).
   - **Prazo (Data Final)**: Preenchido com a data de hoje e o popup de calendário é fechado automaticamente para não sobrepor a tela.
   - **Status**: Marcado como `Em execução` (`#status2`).
   - **Subtarefas**: Inseridas uma a uma do arquivo `Tarefas da Semana.txt` com log em tempo real.
5. **Finalização**:
   - O robô submete o formulário com o botão **"Adicionar entrega"**.

---

## 🔒 Segurança de Senha e Git

O seu usuário e senha ficam armazenados **apenas no seu computador** no arquivo local **`config_acesso.json`**. 
O arquivo `.gitignore` foi configurado para ignorar `config_acesso.json`, garantindo que suas credenciais **nunca** sejam enviadas ao GitHub.

---

## 🚀 Como Executar no seu Computador

### Opção 1: Dois cliques (Recomendado)
Dê dois cliques no arquivo **`Robo Polare Selenium.bat`**.

### Opção 2: Interface Gráfica Desktop
Execute no terminal:
```bash
python app_polare.py
```
*(Clique em "🔑 Definir Usuário / Senha" para informar seus dados uma única vez).*
