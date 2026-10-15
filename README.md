# 🤖 Robô Polare - Automação IFRS

Automação leve desenvolvida para preenchimento e lançamento semanal de entregas e subtarefas no sistema **Polare** (IFRS).

---

## 📁 Estrutura de Arquivos do Projeto

| Arquivo | Descrição |
| :--- | :--- |
| **`polare_selenium.py`** | Script de automação principal em Python usando Selenium (login direto no Chrome, sem salvar perfil de sessão). |
| **`app_polare.py`** | Aplicação Desktop gráfica em Tkinter com terminal de logs em tempo real integrado. |
| **`Robo Polare Selenium.bat`** | Script batch para execução no Windows com dois cliques (instala dependências automaticamente). |
| **`Tarefas da Semana.txt`** | Lista das tarefas e entregas semanais lidas linha a linha pelo robô. |
| **`injetor_polare.js`** | Injetor JavaScript para colar no console do Chrome (`F12`) sem precisar de Python. |
| **`requirements.txt`** | Dependências leves (`selenium` e `webdriver-manager`). |
| **`Como Utilizar.txt`** | Manual de uso e detalhes de execução. |

---

## ⚙️ Regras de Preenchimento Automático do Polare

1. **Processo**: Seleciona automaticamente o processo `5438` (*Coordenação, supervisão, análise e registro de ações referentes à emissão de documentação de certificação e diplomação...*).
2. **Atividade**: Seleciona a opção `21127` (*Assessoria, Apoio ou Atendimento Técnico*).
3. **Título da Entrega**: `"Tarefas da semana de DD/MM a DD/MM"` (calcula automaticamente a segunda e sexta-feira da semana).
4. **Assunto Detalhado**: `"Tarefas da semana de DD/MM a DD/MM"` (idêntico ao título).
5. **Prazo (Data Final)**: Preenchida com a data de hoje (`DD/MM/AAAA`).
6. **Status da Entrega**: Marcado como `Em execução` (`#status2`).
7. **Subtarefas com Log Detalhado**: Lidas linha por linha do `Tarefas da Semana.txt`, mostrando o progresso em tempo real no console:
   ```text
   [1/11] Inserindo: Atendimento e encaminhamento... ✅ Feito
   [2/11] Inserindo: GLPI 24190 - Solicitação de customização... ✅ Feito
   ...
   FIM! Sucessos: 11 | Falhas: 0
   ```

---

## 🚀 Como Executar no seu Computador

### Opção 1: Dois cliques (Recomendado)
Dê dois cliques no arquivo **`Robo Polare Selenium.bat`**.

### Opção 2: Interface Gráfica com Console Integrado
Execute no terminal:
```bash
python app_polare.py
```

### Opção 3: Direto no Navegador (0 MB)
1. Abra o Polare no Chrome na tela de cadastro de entrega.
2. Pressione `F12` > aba **Console**.
3. Cole o conteúdo de `injetor_polare.js` e pressione `Enter`.
