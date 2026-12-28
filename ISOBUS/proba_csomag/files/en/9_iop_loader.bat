@echo off
title 9 - IOP loader
if "%~1"=="" (
  echo Drop an .iop file on this bat file.
  echo Samples: https://github.com/gunicsba/AgIsoObjectPoolCollection
  pause
  exit /b
)
cd /d "%~dp0"
IopLoader.exe "%~1" --driver proemion --interface 127.0.0.1:30004
pause
