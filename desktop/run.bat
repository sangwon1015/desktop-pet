@echo off
cd /d "%~dp0"
set PY=
py -3 -c "import sys" >nul 2>nul && set PY=py -3&& set PYW=pyw -3
if not defined PY python -c "import sys" >nul 2>nul && set PY=python&& set PYW=pythonw
if not defined PY goto nopy
%PY% -m pip install -r requirements.txt
if errorlevel 1 (pause & exit /b 1)
start "" %PYW% nyangmeong_desktop.py
exit /b 0
:nopy
echo Python is not installed. https://www.python.org/downloads/
start https://www.python.org/downloads/
pause
exit /b 1
