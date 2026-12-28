@echo off
title 2 - Savos lazito
cd /d "%~dp0"
StripTill.exe --lang hu --interface 127.0.0.1:30002 %*
pause
