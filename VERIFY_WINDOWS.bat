@echo off
setlocal
set "PYTHONDONTWRITEBYTECODE=1"
pushd "%~dp0" || exit /b 1
echo Windows installation test. Use a disposable test account.
echo This will install, run, update and uninstall TextEditor 4.3.
echo Use build_installer.bat first. An existing installation blocks this check.
choice /c YN /n /m "Run the installation test? [Y/N] "
if errorlevel 2 goto cancel
if not exist ".venv-build\Scripts\python.exe" goto missing
".venv-build\Scripts\python.exe" -X utf8 verify_windows.py --clean-account
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
:missing
echo Run build_installer.bat first.
pause
:cancel
popd
exit /b 1
