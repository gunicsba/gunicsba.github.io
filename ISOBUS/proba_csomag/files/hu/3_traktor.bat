@echo off
title 3 - Traktor
cd /d "%~dp0"
StripTill.exe --tractor --interface 127.0.0.1:30003 %*
pause
