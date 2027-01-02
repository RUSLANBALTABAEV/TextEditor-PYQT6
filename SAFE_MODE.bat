@echo off
setlocal
set "TEXTEDITOR_SAFE=1"
call "%~dp0START.bat"
exit /b %errorlevel%
