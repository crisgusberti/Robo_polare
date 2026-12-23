# Robô Polare (IFRS) — v2.0

Aplicativo desktop para servidores do IFRS que automatiza duas etapas da rotina semanal:
1. **Coleta e consolidação inteligente:** lê as atividades da semana no **ActivityWatch** (`http://localhost:5600/api/0`), filtra ruídos, consolida com IA **Gemini** e salva em `Tarefas da Semana.txt`.
2. **Lançamento automático no Polare:** lê `Tarefas da Semana.txt`, autentica no Polare via SSO e lança a entrega com as subtarefas via **Selenium**.

---

## Para Colegas (Instalação e Uso)

### 1. Instalação
1. Execute o instalador **`Instalador_RoboPolare.exe`**.
2. Caso o Windows solicite permissão de administrador (UAC), peça apoio à TI — o instalador já configura o **ActivityWatch** em `HKLM` (todos os usuários) para funcionar corretamente no seu perfil.
3. Mantenha marcadas as opções:
   - **Criar atalho na Área de Trabalho**
   - **Iniciar o monitoramento ActivityWatch automaticamente com o Windows (Recomendado)**

### 2. Assistente de Primeira Execução (4 passos)
Ao abrir o **Robô Polare** pela primeira vez, siga o assistente:
1. **Credenciais do Polare:** informe seu usuário e senha institucional (salvos localmente).
2. **Chave da API Gemini:** informe sua chave para consolidação das tarefas.
3. **Parâmetros da Lotação:** revise/ajuste matrícula, processo e atividade.
4. **Agendamento Semanal (opcional):** ative a coleta automática silenciosa toda sexta-feira (`RoboPolare_ColetaSemanal`).

### 3. Rotina Semanal (Coleta e Lançamento)
1. Clique em **Gerar do ActivityWatch** para consolidar os últimos 7 dias em `Tarefas da Semana.txt`.
2. Revise o texto gerado (ajuste qualquer item se necessário).
3. Clique em **Iniciar Automação Completa** para lançar no Polare.

### Perguntas Frequentes (FAQ)
- **Onde ficam minhas senhas?**
  Apenas no seu computador, no arquivo local `config_acesso.json` (ignorado pelo Git).
- **O ActivityWatch não está rodando. O que fazer?**
  Abra `ActivityWatch` no Menu Iniciar ou reinicie o computador se a opção de início automático estiver marcada.
- **Como desinstalar?**
  Pelo Painel de Controle / Configurações do Windows → Aplicativos → **Robô Polare**. O desinstalador encerra o app e remove a tarefa agendada `RoboPolare_ColetaSemanal`.

---

## Para Desenvolvedores

### Estrutura do Projeto
```text
Robo_polare/
├── Robo_Polare.py            # Launcher fino na raiz (adiciona src/ ao sys.path)
├── src/
│   └── robo_polare/          # Pacote principal modularizado (UI, serviços, core, CLI)
├── tests/                    # Testes unitários (unittest)
├── assets/
│   └── icon.ico              # Ícone multi-resolução (16..256px)
├── build/
│   ├── robo_polare.spec      # Spec PyInstaller (--onedir)
│   ├── installer.iss         # Script Inno Setup 6 (com suporte a ActivityWatch offline)
│   └── build_all.ps1         # Pipeline completo de build em um comando
├── requirements.txt          # Dependências de execução
└── requirements-dev.txt      # Dependências de build (inclui PyInstaller)
```

### Ambiente de Desenvolvimento
```powershell
python -m pip install -r requirements-dev.txt
python Robo_Polare.py
```

### Build de Release e Publicação Automática no GitHub

Você tem **duas formas automatizadas** de publicar ou atualizar o `Instalador_RoboPolare.exe` nas Releases do GitHub (sem precisar apagar e anexar manualmente pelo navegador):

#### Opção 1: 100% na Nuvem via GitHub Actions (Recomendado — leva ~5s no seu PC)
O workflow [`.github/workflows/release.yml`](.github/workflows/release.yml) compila o PyInstaller + ActivityWatch + Inno Setup nos servidores Windows do GitHub e cria/sobrescreve o instalador na Release automaticamente:
```powershell
.\build\publicar_release.ps1 -Modo Nuvem -Tag v2.0.1
```

#### Opção 2: Compilação Local + Upload Direto (`--clobber` via GitHub CLI)
Para compilar localmente e já criar ou substituir o `.exe` da Release em um único comando:
```powershell
.\build\build_all.ps1 -PublishRelease -ReleaseTag v2.0.0
```
Ou, se o `dist\Instalador_RoboPolare.exe` já estiver compilado e você quiser apenas substituir o anexo da Release:
```powershell
.\build\publicar_release.ps1 -Modo Local -Tag v2.0.0
```

Opções úteis para desenvolvimento rápido:
```powershell
.\build\build_all.ps1 -SkipActivityWatchDownload -SkipInstaller
```
