@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ====================================================
echo       INICIANDO NEURODATAR - MODO LOCAL (SIN DOCKER)
echo ====================================================
echo.

where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python no esta instalado o no esta en el PATH.
    pause
    exit /b 1
)

where npm >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js / npm no esta instalado o no esta en el PATH.
    pause
    exit /b 1
)

echo [1/4] Verificando entorno virtual del Backend...
if not exist "backend\venv\Scripts\python.exe" (
    echo       Creando entorno virtual Python e instalando dependencias...
    pushd backend
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] No se pudo crear el entorno virtual en backend\venv.
        popd
        pause
        exit /b 1
    )
    venv\Scripts\pip.exe install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [ERROR] Fallo la instalacion de dependencias de Python.
        popd
        pause
        exit /b 1
    )
    popd
) else (
    echo       OK: backend\venv encontrado.
)

echo [2/4] Verificando dependencias del Frontend...
if not exist "frontend\medical-system\node_modules" (
    echo       Instalando paquetes npm en frontend\medical-system...
    pushd "frontend\medical-system"
    call npm install
    if %errorlevel% neq 0 (
        echo [ERROR] Fallo npm install en el frontend.
        popd
        pause
        exit /b 1
    )
    popd
) else (
    echo       OK: node_modules encontrado.
)

echo [3/4] Iniciando Backend FastAPI (puerto 8000)...
start "NeuroDatAR - Backend (FastAPI)" cmd /k "cd /d ""%~dp0backend"" && venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

echo [4/4] Iniciando Frontend Next.js (puerto 3000)...
start "NeuroDatAR - Frontend (Next.js)" cmd /k "cd /d ""%~dp0frontend\medical-system"" && npm run dev"

echo.
echo ====================================================
echo   NeuroDatAR iniciado en modo local:
echo     - Aplicacion Web: http://localhost:3000
echo     - API Backend:    http://localhost:8000
echo     - Swagger Docs:   http://localhost:8000/docs
echo.
echo   Para detener el sistema, cerra las dos ventanas
echo   de consola (Backend y Frontend).
echo ====================================================
echo.
echo Abriendo navegador en 4 segundos...
timeout /t 4 /nobreak >nul
start "" http://localhost:3000

endlocal
exit /b 0
