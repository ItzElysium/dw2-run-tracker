@echo off
rem Ejecutar desde el codigo fuente (para desarrollo). Los jugadores usan el instalador de Releases.
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\listo.txt" goto correr
set "PY="
for %%v in (3.12 3.13 3.11 3.14) do (
  if not defined PY ( py -%%v -c "1" >nul 2>&1 && set "PY=py -%%v" )
)
if not defined PY ( python -c "1" >nul 2>&1 && set "PY=python" )
if not defined PY ( echo No encontre Python 3.11+. & pause & exit /b 1 )
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
".venv\Scripts\python" -m pip install --disable-pip-version-check --progress-bar on -r requirements.txt
if errorlevel 1 ( pause & exit /b 1 )
echo ok> ".venv\listo.txt"
:correr
start "" ".venv\Scripts\pythonw.exe" src\tracker.py
