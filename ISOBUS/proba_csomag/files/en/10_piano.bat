@echo off
title 10 - Piano
cd /d "%~dp0"
Piano.exe --lang en --interface 127.0.0.1:30004 %*
pause
