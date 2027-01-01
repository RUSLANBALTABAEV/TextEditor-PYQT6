@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "ENV_DIR=.venv-build"
set "PY=%ENV_DIR%\Scripts\python.exe"
echo TextEditor 3.5 - Windows x64
if exist "%PY%" goto check
py -3.12 -c "import sys" >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv "%ENV_DIR%" || goto failed
goto check
:fallback
python -c "import sys; sys.exit(sys.version_info[:2] != (3,12))" >nul 2>&1
if errorlevel 1 goto python_needed
python -m venv "%ENV_DIR%" || goto failed
:check
"%PY%" -c "import sys,struct; sys.exit(sys.version_info[:2] != (3,12) or struct.calcsize('P') != 8)" || goto python_needed
if /i "%~1"=="--run" goto run_editor
"%PY%" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements-build.txt || goto failed
if /i "%~1"=="--installer" goto setup
"%PY%" -B build_exe.py || goto failed
goto ready
:setup
"%PY%" -B build_exe.py --installer || goto failed
echo Ready: dist\TextEditor-3.5-x64-Setup.exe
:ready
echo Ready: dist\TextEditor.exe
popd
if /i not "%~1"=="--no-pause" if /i not "%~2"=="--no-pause" pause
exit /b 0
:run_editor
"%PY%" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt || goto failed
"%PY%" -B main.py || goto failed
popd
exit /b 0
:python_needed
echo Install Python 3.12 x64 and the Python launcher for Windows.
echo If .venv-build uses another Python version, rename that folder and retry.
:failed
echo Build failed. Review the log above.
popd
if /i not "%~1"=="--no-pause" if /i not "%~2"=="--no-pause" pause
exit /b 1
