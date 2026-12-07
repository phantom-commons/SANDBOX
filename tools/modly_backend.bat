@echo off
rem Starts the Modly FastAPI backend detached from any shell.
rem Launched via WMI so it survives the parent terminal being closed.
setlocal
set "MODELS_DIR=%APPDATA%\Modly\models"
set "WORKSPACE_DIR=%APPDATA%\Modly\workspace"
set "EXTENSIONS_DIR=%APPDATA%\Modly\extensions"
set "MODLY_LLM_DIR=%APPDATA%\Modly\agent"
set "MODLY_NODE_EXECUTABLE=%LOCALAPPDATA%\Programs\Modly\Modly.exe"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"

if not exist "%APPDATA%\Modly\models" mkdir "%APPDATA%\Modly\models"
if not exist "%APPDATA%\Modly\workspace" mkdir "%APPDATA%\Modly\workspace"
if not exist "%APPDATA%\Modly\extensions" mkdir "%APPDATA%\Modly\extensions"
if not exist "%APPDATA%\Modly\agent" mkdir "%APPDATA%\Modly\agent"

cd /d "%LOCALAPPDATA%\Programs\Modly\resources\api"
"%APPDATA%\Modly\dependencies\venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8765 >> "%TEMP%\opencode\modly_api.out" 2>> "%TEMP%\opencode\modly_api.err"
