@echo off
title 2 - Implement
cd /d "%~dp0"
StripTill.exe --lang en --interface 127.0.0.1:30002 %*
pause
