@echo off
chcp 65001 > nul
title Robô Polare - Automação IFRS (Selenium)

echo =======================================================
echo          ROBÔ POLARE - AUTOMAÇÃO DE ENTREGAS
echo =======================================================
echo.

:: Verifica se o Python está instalado
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRO] Python não foi encontrado no sistema!
    echo Instale o Python marcando a opção "Add Python to PATH".
    pause
    exit /b
)

:: Instala as dependências leves necessárias se ainda não estiverem presentes
python -c "import selenium, webdriver_manager" >nul 2>&1
if %errorlevel% neq 0 (
    echo [INSTALANDO] Instalando dependências (Selenium + WebDriver Manager)...
    python -m pip install -r requirements.txt
    echo.
)

:: Executa a automação
python polare_selenium.py

echo.
echo =======================================================
echo Execução concluída.
pause
