@echo off
setlocal

cd /d "%~dp0"
title GUI Adjuster Launcher

where pyw >nul 2>nul
if not errorlevel 1 (
    start "" pyw -3 app.py
    goto :eof
)

where pythonw >nul 2>nul
if not errorlevel 1 (
    start "" pythonw app.py
    goto :eof
)

py -3 app.py
if errorlevel 1 (
    echo.
    echo GUI Adjuster failed to start.
    echo Please confirm Python and project dependencies are installed.
    pause
)

endlocal
