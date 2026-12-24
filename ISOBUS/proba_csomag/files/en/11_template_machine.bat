@echo off
title 11 - Template machine
cd /d "%~dp0"
TemplateMachine.exe 127.0.0.1:30004 %*
pause
