<#
.SYNOPSIS
    Automatiza a publicação ou atualização do Instalador_RoboPolare.exe no GitHub Releases.

.DESCRIPTION
    Suporta dois modos:
    - Modo "Nuvem" (padrão): faz push do código e da tag vX.Y.Z para o GitHub, disparando o
      GitHub Actions (.github/workflows/release.yml) que compila o instalador nos servidores da
      Microsoft/GitHub e cria ou substitui automaticamente o Instalador_RoboPolare.exe na Release.
    - Modo "Local": usa o GitHub CLI (gh) para enviar/sobrescrever (--clobber) o arquivo local
      dist\Instalador_RoboPolare.exe diretamente na Release do GitHub (recompilando antes se
      -Recompilar for informado ou se o instalador ainda não existir).

.EXAMPLE
    .\build\publicar_release.ps1 -Tag v2.0.1
    # Sobe a tag v2.0.1 e deixa o GitHub Actions compilar e publicar na nuvem!

.EXAMPLE
    .\build\publicar_release.ps1 -Modo Local -Tag v2.0.0
    # Substitui imediatamente o Instalador_RoboPolare.exe da release v2.0.0 pelo arquivo local!
#>
param(
    [ValidateSet("Nuvem", "Local")]
    [string]$Modo = "Nuvem",
    [string]$Tag = "",
    [switch]$Recompilar
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..")
Set-Location $RepoRoot

function Get-AppVersionTag {
    $initFile = Join-Path $RepoRoot "src\robo_polare\__init__.py"
    $content = Get-Content $initFile -Raw -Encoding UTF8
    if ($content -match '__version__\s*=\s*"([^"]+)"') {
        return "v$($Matches[1])"
    }
    return "v2.0.0"
}

function Find-GitHubCLI {
    $cmd = Get-Command gh -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $candidates = @(
        "C:\Program Files\GitHub CLI\gh.exe",
        (Join-Path $env:LOCALAPPDATA "Programs\GitHub CLI\gh.exe")
    )
    foreach ($c in $candidates) {
        if ($c -and (Test-Path $c)) { return $c }
    }
    return $null
}

if (-not $Tag) {
    $Tag = Get-AppVersionTag
}
if (-not $Tag.StartsWith("v")) {
    $Tag = "v$Tag"
}

if ($Modo -eq "Nuvem") {
    Write-Host "==> Publicando $Tag via GitHub Actions (Nuvem)..." -ForegroundColor Cyan
    git push origin HEAD
    if ($LASTEXITCODE -ne 0) { throw "Falha ao enviar commits para origin." }

    # Cria ou move a tag para o commit atual e envia com --force para disparar o workflow
    git tag -f $Tag HEAD
    git push origin "refs/tags/$Tag" --force
    if ($LASTEXITCODE -ne 0) { throw "Falha ao enviar a tag $Tag para o GitHub." }

    Write-Host "✅ Tag $Tag enviada! O GitHub Actions já está compilando e atualizando a Release na nuvem." -ForegroundColor Green
    Write-Host "   Acompanhe em: https://github.com/crisgusberti/Robo_polare/actions" -ForegroundColor Cyan
    exit 0
}

# Modo Local (upload direto via GitHub CLI --clobber)
$InstallerExe = Join-Path $RepoRoot "dist\Instalador_RoboPolare.exe"
if ($Recompilar -or (-not (Test-Path $InstallerExe))) {
    Write-Host "==> Compilando instalador local antes do upload..." -ForegroundColor Cyan
    & (Join-Path $ScriptDir "build_all.ps1")
    if ($LASTEXITCODE -ne 0) { throw "Falha na compilação local." }
}

$GhExe = Find-GitHubCLI
if (-not $GhExe) {
    Write-Host "==> Instalando GitHub CLI (gh) via winget..." -ForegroundColor Yellow
    winget install --id GitHub.cli -e --accept-source-agreements --accept-package-agreements
    $GhExe = Find-GitHubCLI
    if (-not $GhExe) { throw "GitHub CLI (gh.exe) não encontrado." }
}

& $GhExe auth status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "==> Autenticando no GitHub CLI (necessário apenas na 1ª vez)..." -ForegroundColor Yellow
    & $GhExe auth login --hostname github.com --git-protocol https --web
    if ($LASTEXITCODE -ne 0) { throw "Autenticação no GitHub CLI não concluída." }
}

Write-Host "==> Verificando Release $Tag no GitHub..." -ForegroundColor Cyan
& $GhExe release view $Tag *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Host "    Release $Tag já existe — substituindo Instalador_RoboPolare.exe (--clobber)..." -ForegroundColor Cyan
    & $GhExe release upload $Tag $InstallerExe --clobber
    if ($LASTEXITCODE -ne 0) { throw "Falha ao atualizar anexo da Release $Tag." }
} else {
    Write-Host "    Criando nova Release $Tag e anexando Instalador_RoboPolare.exe..." -ForegroundColor Cyan
    & $GhExe release create $Tag $InstallerExe --title "Robô Polare $Tag" --generate-notes
    if ($LASTEXITCODE -ne 0) { throw "Falha ao criar a Release $Tag." }
}

Write-Host "✅ Release $Tag publicada/atualizada com sucesso!" -ForegroundColor Green
Write-Host "   Link direto do instalador: https://github.com/crisgusberti/Robo_polare/releases/latest/download/Instalador_RoboPolare.exe" -ForegroundColor Cyan
