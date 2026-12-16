@echo off
chcp 65001 >nul
cd /d "%~dp0backend"

set "PY=venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

:menu
cls
echo ====================================================
echo        NEUROSOFT / NEURODATAR - MODO DEMO
echo ====================================================
echo.
"%PY%" scripts\modo_demo.py --estado
echo.
echo   [1] Activar MODO DEMO (resguarda tus datos reales)
echo   [2] Restaurar MODO REAL (vuelve a tus datos reales)
echo   [3] Regenerar dataset de demo y documentos .docx
echo   [4] Salir
echo.
set /p op="Elegi una opcion (1-4): "

if "%op%"=="1" (
    echo.
    "%PY%" scripts\modo_demo.py --activar
    echo.
    echo Recorda reiniciar el backend o recargar la pagina para ver el cambio.
    pause
    goto menu
)
if "%op%"=="2" (
    echo.
    "%PY%" scripts\modo_demo.py --restaurar
    echo.
    echo Recorda reiniciar el backend o recargar la pagina para ver el cambio.
    pause
    goto menu
)
if "%op%"=="3" (
    echo.
    "%PY%" scripts\generar_demo.py
    echo.
    pause
    goto menu
)
if "%op%"=="4" exit /b 0
goto menu
