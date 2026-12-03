@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3.12 -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=py -3.12"
)
if not defined PY (
    python -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=python"
)
if not defined PY (
    echo Instale Python 3.12 de 64 bits e tente novamente.
    echo https://www.python.org/downloads/windows/
    pause
    exit /b 1
)
%PY% -c "import pygame" >nul 2>nul
if errorlevel 1 (
    echo Instalando Pygame...
    %PY% -m pip install pygame==2.6.1
    if errorlevel 1 goto erro
)
%PY% main.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo O jogo encontrou um erro. Envie uma captura desta janela.
pause
exit /b 1
