param(
    [switch]$SkipActivityWatchDownload,
    [switch]$SkipInstaller,
    [switch]$PublishRelease,
    [string]$ReleaseTag = ""
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..")
Set-Location $RepoRoot

$DepsDir = Join-Path $ScriptDir "deps"
$AwDir = Join-Path $DepsDir "activitywatch"
$AwExe = Join-Path $AwDir "aw-qt.exe"
$AwZip = Join-Path $DepsDir "activitywatch.zip"

# 1. Baixar e extrair ActivityWatch (Windows x86_64) para embutir offline
if (-not $SkipActivityWatchDownload) {
    if (-not (Test-Path $AwExe)) {
        Write-Host "==> Etapa 1/4: Baixando ActivityWatch (Windows x86_64)..." -ForegroundColor Cyan
        New-Item -ItemType Directory -Force -Path $DepsDir | Out-Null

        $FallbackUrl = "https://github.com/ActivityWatch/activitywatch/releases/download/v0.13.2/activitywatch-v0.13.2-windows-x86_64.zip"
        $DownloadUrl = $FallbackUrl

        try {
            $Headers = @{ "User-Agent" = "RoboPolare-BuildScript" }
            $Release = Invoke-RestMethod -Uri "https://api.github.com/repos/ActivityWatch/activitywatch/releases/latest" -Headers $Headers -TimeoutSec 20
            $Asset = $Release.assets | Where-Object { $_.name -match "^activitywatch-v.*-windows-x86_64\.zip$" } | Select-Object -First 1
            if ($Asset -and $Asset.browser_download_url) {
                $DownloadUrl = $Asset.browser_download_url
                Write-Host "    Release mais recente encontrada: $($Release.tag_name)"
            }
        } catch {
            Write-Warning "Não foi possível consultar a API do GitHub. Usando URL de fallback (v0.13.2)."
        }

        Write-Host "    Baixando de: $DownloadUrl"
        if (Test-Path $AwZip) { Remove-Item -Force $AwZip }
        $CurlExe = Get-Command curl.exe -ErrorAction SilentlyContinue
        if ($CurlExe) {
            & $CurlExe.Source -fL --retry 3 --silent --show-error -o $AwZip $DownloadUrl
            if ($LASTEXITCODE -ne 0) {
                throw "Falha ao baixar ActivityWatch via curl.exe (código $LASTEXITCODE)."
            }
        } else {
            $PrevProgress = $ProgressPreference
            $ProgressPreference = "SilentlyContinue"
            try {
                Invoke-WebRequest -Uri $DownloadUrl -OutFile $AwZip -UseBasicParsing -TimeoutSec 600
            } finally {
                $ProgressPreference = $PrevProgress
            }
        }

        Write-Host "    Extraindo ActivityWatch..."
        $ExtractTemp = Join-Path $DepsDir "_aw_extract"
        if (Test-Path $ExtractTemp) { Remove-Item -Recurse -Force $ExtractTemp }
        Expand-Archive -Path $AwZip -DestinationPath $ExtractTemp -Force

        $FoundExe = Get-ChildItem -Path $ExtractTemp -Recurse -Filter "aw-qt.exe" | Select-Object -First 1
        if (-not $FoundExe) {
            throw "Falha ao localizar aw-qt.exe dentro do pacote baixado."
        }

        if (Test-Path $AwDir) { Remove-Item -Recurse -Force $AwDir }
        New-Item -ItemType Directory -Force -Path $AwDir | Out-Null
        Copy-Item -Path (Join-Path $FoundExe.Directory.FullName "*") -Destination $AwDir -Recurse -Force
        Remove-Item -Recurse -Force $ExtractTemp
        Write-Host "    ActivityWatch pronto em: $AwDir" -ForegroundColor Green
    } else {
        Write-Host "==> Etapa 1/4: ActivityWatch já presente em $AwDir (pulando download)." -ForegroundColor Green
    }
} else {
    Write-Host "==> Etapa 1/4: Download do ActivityWatch ignorado (-SkipActivityWatchDownload)." -ForegroundColor Yellow
}

# 2. Executar testes unitários
Write-Host "==> Etapa 2/4: Executando testes unitários..." -ForegroundColor Cyan
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) {
    throw "Os testes unitários falharam (código $LASTEXITCODE). Build interrompido."
}

# 3. Empacotar com PyInstaller (--onedir)
Write-Host "==> Etapa 3/4: Gerando executável com PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller build/robo_polare.spec --noconfirm --distpath dist --workpath build/pyinstaller
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller falhou (código $LASTEXITCODE)."
}

# 4. Compilar instalador Inno Setup 6
if (-not $SkipInstaller) {
    Write-Host "==> Etapa 4/4: Localizando Inno Setup 6 (ISCC.exe)..." -ForegroundColor Cyan

    function Find-ISCC {
        $cmd = Get-Command iscc -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }

        $candidates = @(
            "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
            "C:\Program Files\Inno Setup 6\ISCC.exe",
            (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
        )
        foreach ($c in $candidates) {
            if ($c -and (Test-Path $c)) { return $c }
        }
        return $null
    }

    $IsccPath = Find-ISCC
    if (-not $IsccPath) {
        Write-Host "    ISCC.exe não encontrado. Instalando Inno Setup 6 via winget..." -ForegroundColor Yellow
        winget install --id JRSoftware.InnoSetup -e --accept-source-agreements --accept-package-agreements
        if ($LASTEXITCODE -ne 0) {
            throw "Falha ao instalar Inno Setup 6 via winget."
        }
        $IsccPath = Find-ISCC
        if (-not $IsccPath) {
            throw "ISCC.exe ainda não foi encontrado após a instalação."
        }
    }

    Write-Host "    Compilando instalador com: $IsccPath"
    & $IsccPath "build/installer.iss"
    if ($LASTEXITCODE -ne 0) {
        throw "ISCC.exe falhou ao compilar build/installer.iss (código $LASTEXITCODE)."
    }

    $InstallerExe = Join-Path $RepoRoot "dist\Instalador_RoboPolare.exe"
    Write-Host "==> Build concluído com sucesso: $InstallerExe" -ForegroundColor Green

    if ($PublishRelease) {
        $PubScript = Join-Path $ScriptDir "publicar_release.ps1"
        if ($ReleaseTag) {
            & $PubScript -Modo Local -Tag $ReleaseTag
        } else {
            & $PubScript -Modo Local
        }
    }
} else {
    Write-Host "==> Etapa 4/4: Compilação do instalador ignorada (-SkipInstaller)." -ForegroundColor Yellow
}
