@echo off
title 4 - Permetezo / Sprayer
cd /d "%~dp0"
Permetezo.exe --interface 127.0.0.1:30004 %*
pause
