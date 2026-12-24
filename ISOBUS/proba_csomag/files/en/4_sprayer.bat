@echo off
title 4 - Sprayer
cd /d "%~dp0"
Sprayer.exe --interface 127.0.0.1:30004 %*
pause
