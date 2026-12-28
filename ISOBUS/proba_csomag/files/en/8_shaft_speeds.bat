@echo off
title 8 - Shaft speed monitor
cd /d "%~dp0"
ShaftSpeeds.exe --interface 127.0.0.1:30004 %*
pause
