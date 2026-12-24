@echo off
title 1 - Hub
cd /d "%~dp0"
can-tcp-hub.exe %*
pause
