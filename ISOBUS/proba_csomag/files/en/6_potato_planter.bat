@echo off
title 6 - Potato planter
cd /d "%~dp0"
PotatoPlanter.exe --interface 127.0.0.1:30004 %*
pause
