@echo off
title 10 - Zongora
cd /d "%~dp0"
Zongora.exe --lang hu --interface 127.0.0.1:30004 %*
pause
