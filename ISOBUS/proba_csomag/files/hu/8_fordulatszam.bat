@echo off
title 8 - Fordulatszam-figyelo
cd /d "%~dp0"
Fordulatszam.exe --interface 127.0.0.1:30004 %*
pause
