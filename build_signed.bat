@echo off
setlocal
set "TEXTEDITOR_SIGN=1"
call "%~dp0build_windows.bat" --installer %*
exit /b %errorlevel%
