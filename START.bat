@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "EDITOR_OPTIONS="
if defined TEXTEDITOR_SAFE set "EDITOR_OPTIONS=--safe-mode"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "EDITOR_PY="
set "PIP_NO_INDEX=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
if not exist "main.py" goto incomplete
if defined VIRTUAL_ENV call :probe "%VIRTUAL_ENV%\Scripts\python.exe"
if defined EDITOR_PY goto launch
call :probe ".venv-build\Scripts\python.exe"
if defined EDITOR_PY goto launch
call :probe "venv\Scripts\python.exe"
if defined EDITOR_PY goto launch
call :probe ".venv\Scripts\python.exe"
if defined EDITOR_PY goto launch
if not exist "wheels\runtime.lock" goto incomplete
call build_windows.bat --run --no-pause
if errorlevel 1 goto failed
goto done

:probe
if not exist "%~1" exit /b 1
"%~1" -B -c "from app.texteditor import TextEditorApp; import cryptography, regex, pygments; from PyQt6.QtCore import QT_VERSION, PYQT_VERSION; assert QT_VERSION >= 0x060700 and PYQT_VERSION >= 0x060700" >nul 2>&1
if errorlevel 1 exit /b 1
set "EDITOR_PY=%~1"
exit /b 0

:launch
echo TextEditor 4.3 - using "%EDITOR_PY%"
"%EDITOR_PY%" -B main.py %EDITOR_OPTIONS%
if errorlevel 1 goto failed
:done
popd
exit /b 0
:incomplete
echo Extract the complete TextEditor-4.3-Offline.zip or activate a venv with PyQt6 6.7.
:failed
echo The editor could not start. See the error above.
popd
pause
exit /b 1
