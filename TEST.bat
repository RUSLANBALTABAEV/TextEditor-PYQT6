@echo off
setlocal
call "%~dp0build_windows.bat" --test %*
exit /b %errorlevel%
