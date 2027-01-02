@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "EDITOR_OPTIONS="
if defined TEXTEDITOR_SAFE set "EDITOR_OPTIONS=--safe-mode"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "PIP_CONFIG_FILE=NUL"
set "PIP_NO_INDEX=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "TEXTEDITOR_OFFLINE=1"
set "ENV_DIR=.venv-build"
set "PY=%ENV_DIR%\Scripts\python.exe"
set "LOCK=wheels\build.lock"
if /i "%~1"=="--run" set "LOCK=wheels\runtime.lock"
echo TextEditor - Windows x64 - offline
if not exist "%LOCK%" goto missing
if exist "%PY%" goto check
if not defined VIRTUAL_ENV goto launcher
if not exist "%VIRTUAL_ENV%\Scripts\python.exe" goto launcher
"%VIRTUAL_ENV%\Scripts\python.exe" -c "import sys,sysconfig; sys.exit(sys.version_info[:2] != (3,12) or sysconfig.get_platform() != 'win-amd64')" >nul 2>&1
if errorlevel 1 goto launcher
"%VIRTUAL_ENV%\Scripts\python.exe" -m venv "%ENV_DIR%" || goto failed
goto check
:launcher
py -3.12 -c "import sys,sysconfig; sys.exit(sysconfig.get_platform() != 'win-amd64')" >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv "%ENV_DIR%" || goto failed
goto check
:fallback
python -c "import sys,sysconfig; sys.exit(sys.version_info[:2] != (3,12) or sysconfig.get_platform() != 'win-amd64')" >nul 2>&1
if errorlevel 1 goto python_needed
python -m venv "%ENV_DIR%" || goto failed
:check
"%PY%" -c "import sys,sysconfig; sys.exit(sys.version_info[:2] != (3,12) or sysconfig.get_platform() != 'win-amd64')" || goto python_needed
"%PY%" -m pip --version >nul 2>&1
if errorlevel 1 "%PY%" -m ensurepip --default-pip
if errorlevel 1 goto failed
"%PY%" -B preflight.py "%LOCK%" || goto failed
echo Installing from local wheels. No package index required.
"%PY%" -m pip --isolated install --no-index --no-cache-dir --no-compile --disable-pip-version-check --only-binary=:all: --find-links=wheels --require-hashes -r "%LOCK%" || goto failed
if /i "%~1"=="--prepare" goto prepared
if /i "%~1"=="--run" goto run_editor
if /i "%~1"=="--installer" goto setup
if /i "%~1"=="--test" goto test_editor
"%PY%" -B build_exe.py || goto failed
goto ready
:setup
"%PY%" -B build_exe.py --installer || goto failed
echo Ready: dist\TextEditor-*-x64-Setup.exe
:ready
echo Ready: dist\TextEditor.exe
popd
if /i not "%~1"=="--no-pause" if /i not "%~2"=="--no-pause" pause
exit /b 0
:test_editor
"%PY%" -B -m unittest discover -v || goto failed
"%PY%" -B main.py --smoke-test || goto failed
echo PASS: tests and application smoke test
popd
if /i not "%~2"=="--no-pause" pause
exit /b 0
:run_editor
"%PY%" -B main.py %EDITOR_OPTIONS% || goto failed
popd
exit /b 0
:prepared
popd
exit /b 0
:python_needed
echo Install CPython 3.12 x64. If .venv-build was copied from another folder, rename it and retry.
goto failed
:missing
echo Missing offline package list. Extract the complete offline ZIP.
:failed
echo Operation failed. Review the log above.
popd
if /i not "%~1"=="--no-pause" if /i not "%~2"=="--no-pause" pause
exit /b 1
