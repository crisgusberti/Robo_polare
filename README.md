# Robô Polare (IFRS) — v2.0.1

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
1. **Monitoramento (ActivityWatch):** verifica se o ActivityWatch está ativo (e permite iniciá-lo com 1 clique).
2. **Conta Polare (Descoberta Automática):** faz login no Polare e descobre automaticamente seu **Vínculo**, **Processo** e **Atividade** reais.
3. **Resumo das Tarefas (IA ou Local):** escolha entre **IA Gemini** (com guia rápido e botão de teste da chave) ou **Resumo Local Automático (Sem IA)** e informe seu setor e e-mails institucionais.
4. **Coleta Automática ao Abrir:** opção para já coletar e resumir suas tarefas automaticamente na primeira abertura do dia (sem criar tarefas em segundo plano no Windows, evitando alertas do Windows Defender).

### 3. Rotina Semanal (Coleta e Lançamento)
1. Selecione o período (*Semana atual* ou *Semana passada* — sugerida automaticamente às segundas e terças) e clique em **1. Coletar Tarefas do ActivityWatch** (ou deixe a coleta automática de abertura preencher).
2. Revise a lista no editor visual integrado (adicione, edite ou exclua linhas livremente).
3. Clique em **2. Lançar Entrega no Polare** para preencher tudo no Chrome ou Edge e confirmar o envio.

### Perguntas Frequentes (FAQ)
- **Onde ficam minhas senhas?**
  Apenas no seu computador, em `%APPDATA%\RoboPolare\config.json`, criptografadas com **Windows DPAPI** (vinculadas ao seu login do Windows).
- **O ActivityWatch não está rodando. O que fazer?**
  Clique no botão **Iniciar** ao lado do indicador no topo do próprio Robô Polare.
- **Como desinstalar?**
  Pelo Painel de Controle / Configurações do Windows → Aplicativos → **Robô Polare**.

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
