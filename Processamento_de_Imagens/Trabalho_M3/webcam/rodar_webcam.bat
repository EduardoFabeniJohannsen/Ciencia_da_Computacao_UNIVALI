@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Primeira execucao: criando ambiente e instalando dependencias ^(pode levar alguns minutos^)...
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -r requirements.txt
)
.venv\Scripts\python.exe webcam.py %*
pause
