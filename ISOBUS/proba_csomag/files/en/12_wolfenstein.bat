@echo off
title 12 - Wolfenstein
rem The game reads wolf.iop from the current folder
cd /d "%~dp0pool"
..\Wolfenstein.exe --interface 127.0.0.1:30004 %*
pause
