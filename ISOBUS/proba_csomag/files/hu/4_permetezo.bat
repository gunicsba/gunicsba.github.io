@echo off
title 4 - Permetezo
cd /d "%~dp0"
Permetezo.exe --interface 127.0.0.1:30004 %*
pause
