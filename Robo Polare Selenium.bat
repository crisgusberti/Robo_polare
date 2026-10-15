@echo off
chcp 65001 > nul
title Robo Polare - Automacao IFRS

echo =======================================================
echo          ROBO POLARE - AUTOMACAO DE ENTREGAS
echo =======================================================
echo.

python --version >nul 2>&1
if errorlevel 1 goto no_python

python -c "import selenium, webdriver_manager" >nul 2>&1
if errorlevel 1 goto install_deps

:run_bot
python polare_selenium.py
goto end

:install_deps
echo [INSTALANDO] Instalando dependencias leves (Selenium e WebDriver Manager)...
python -m pip install -r requirements.txt
echo.
goto run_bot

:no_python
echo [ERRO] Python nao foi encontrado no sistema!
echo Instale o Python marcando a opcao "Add Python to PATH".
pause
exit /b

:end
echo.
echo =======================================================
echo Execucao finalizada.
pause
