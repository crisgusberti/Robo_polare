# Regras de Desenvolvimento e Publicação — Robô Polare

## Publicação Automática de Releases no GitHub

Sempre que houver alterações no código do **Robô Polare** que impactem o aplicativo ou o instalador (`src/`, `build/`, `assets/`, `Robo_Polare.py` ou `requirements*.txt`):

1. Execute a suíte de testes unitários antes de finalizar:
   ```powershell
   $env:PYTHONPATH = "src"
   python -m unittest discover -s tests -v
   ```
2. Faça o `git commit` das alterações (garantindo que nenhum dado pessoal, `config_acesso.json`, `Tarefas da Semana.txt` ou `dist/` entre no commit).
3. **Publique/atualize automaticamente a Release no GitHub** executando:
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build\publicar_release.ps1 -Modo Nuvem -Tag v<VERSAO>
   ```
   *(onde `v<VERSAO>` corresponde a `__version__` em `src/robo_polare/__init__.py`, ou incrementando a versão patch/minor quando for uma nova entrega).*
   - Esse comando faz push de `main` e da tag `v<VERSAO>`, disparando automaticamente `.github/workflows/release.yml` nos servidores Windows do GitHub Actions para compilar o PyInstaller + ActivityWatch + Inno Setup e criar/sobrescrever o anexo `Instalador_RoboPolare.exe` na Release.
   - Link permanente de download direto para os usuários finais:
     `https://github.com/crisgusberti/Robo_polare/releases/latest/download/Instalador_RoboPolare.exe`
   - Caso também seja necessário atualizar o instalador local na máquina de desenvolvimento (`dist\Instalador_RoboPolare.exe`), execute `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build\build_all.ps1`.
