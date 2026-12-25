@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Seven VTuber Studio
where py >nul 2>nul && (
  py -3 server.py --port 8765
) || (
  python server.py --port 8765
)
pause
