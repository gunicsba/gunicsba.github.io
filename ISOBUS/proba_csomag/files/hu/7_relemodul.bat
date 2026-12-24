@echo off
title 7 - Relemodul
cd /d "%~dp0"
Relemodul.exe --interface 127.0.0.1:30004 %*
pause
