@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=
py -3 -c "import sys" >nul 2>nul && set PY=py -3
if not defined PY python -c "import sys" >nul 2>nul && set PY=python
if not defined PY goto nopy
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
%PY% -m PyInstaller --noconfirm --noconsole --onefile --name NyangMeong --icon icon.ico --add-data "sprites;sprites" --add-data "ui;ui" nyangmeong_desktop.py
if errorlevel 1 goto fail
echo.
echo Done: dist\NyangMeong.exe  (이 exe 하나만 있으면 파이썬 없는 컴퓨터에서도 실행돼요)
explorer dist
pause
exit /b 0
:fail
echo.
echo Build FAILED. 위 메시지를 Claude에게 보내주세요.
pause
exit /b 1
:nopy
echo.
echo Python is not installed. (exe를 "만드는" 컴퓨터에만 한 번 필요해요)
echo https://www.python.org/downloads/ 에서 설치할 때 "Add python.exe to PATH" 체크
echo 또는:  winget install Python.Python.3.12
start https://www.python.org/downloads/
pause
exit /b 1
