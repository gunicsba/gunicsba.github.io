@echo off
title 5 - Vetogep
cd /d "%~dp0"
Vetogep.exe --interface 127.0.0.1:30004 %*
pause
