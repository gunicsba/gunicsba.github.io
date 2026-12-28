@echo off
title 7 - Relay block
cd /d "%~dp0"
RelayBlock.exe --interface 127.0.0.1:30004 %*
pause
