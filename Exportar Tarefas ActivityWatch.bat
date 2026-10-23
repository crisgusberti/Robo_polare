@echo off
chcp 65001 > nul
title Exportar Tarefas - ActivityWatch

echo =======================================================
echo     ROBO POLARE - EXPORTAR TAREFAS DO ACTIVITYWATCH
echo =======================================================
echo.

node --version >nul 2>&1
if errorlevel 1 goto no_node

node exportar-semana.mjs
goto end

:no_node
echo [ERRO] Node.js nao foi encontrado no sistema!
echo Instale o Node.js para rodar a rotina de exportacao.
pause
exit /b

:end
echo.
echo =======================================================
echo Rotina concluida.
pause
