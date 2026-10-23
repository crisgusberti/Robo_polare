@echo off
chcp 65001 > nul
title Exportar Tarefas - ActivityWatch

echo =======================================================
echo     ROBO POLARE - EXPORTAR TAREFAS DO ACTIVITYWATCH
echo =======================================================
echo.

:: Tenta executar com Python primeiro (zero dependencias externas)
python --version >nul 2>&1
if not errorlevel 1 (
    python Exportar_Tarefas_ActivityWatch.py
    goto end
)

:: Fallback para Node.js
node --version >nul 2>&1
if not errorlevel 1 (
    node exportar-semana.mjs
    goto end
)

echo [ERRO] Nem Python nem Node.js foram encontrados no seu sistema!
echo Instale o Python ou o Node.js para rodar a rotina.
pause
exit /b

:end
echo.
echo =======================================================
echo Rotina concluida.
pause
