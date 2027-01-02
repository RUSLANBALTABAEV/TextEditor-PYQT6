@echo off
setlocal
set "PYTHONDONTWRITEBYTECODE=1"
call "%~dp0build_windows.bat" --installer %1
exit /b %errorlevel%
