@echo off
title 5 - Seeder
cd /d "%~dp0"
Seeder.exe --interface 127.0.0.1:30004 %*
pause
