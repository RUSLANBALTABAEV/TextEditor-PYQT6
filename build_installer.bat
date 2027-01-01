@echo off
call "%~dp0build_windows.bat" --installer %1
exit /b %errorlevel%
