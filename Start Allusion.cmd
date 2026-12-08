@echo off
setlocal
cd /d "%~dp0"
title Allusion - Setup and Launch
echo Allusion will create a private Python environment in this folder.
echo First launch needs internet access to install its research dependencies.
echo.
:detect
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; sys.exit(not(sys.version_info >= (3,11,5)))" >nul 2>nul
    if not errorlevel 1 goto run_environment
)
py -3 -c "import sys; sys.exit(not(sys.version_info >= (3,11,5)))" >nul 2>nul
if not errorlevel 1 goto run_py
python -c "import sys; sys.exit(not(sys.version_info >= (3,11,5)))" >nul 2>nul
if not errorlevel 1 goto run_python
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto run_installed
echo Python 3.11.5 or newer is needed.
where winget >nul 2>nul
if errorlevel 1 goto manual
choice /C YN /N /M "Install Python 3.12 using Windows Package Manager? [Y/N] "
if errorlevel 2 goto manual
winget install --id Python.Python.3.12 --exact --source winget --scope user
if errorlevel 1 goto manual
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto run_installed
echo Python was installed. Close this window and open Start Allusion again.
pause
exit /b 0
:run_py
py -3 bootstrap.py %*
goto finish
:run_python
python bootstrap.py %*
goto finish
:run_installed
"%LocalAppData%\Programs\Python\Python312\python.exe" bootstrap.py %*
goto finish
:run_environment
".venv\Scripts\python.exe" bootstrap.py %*
goto finish
:manual
echo Install Python from https://www.python.org/downloads/windows/
echo Then double-click Start Allusion again. Nothing else was installed.
pause
exit /b 1
:finish
if not errorlevel 1 exit /b 0
echo.
echo Setup could not finish. Read the error above, then try again.
pause
exit /b 1
