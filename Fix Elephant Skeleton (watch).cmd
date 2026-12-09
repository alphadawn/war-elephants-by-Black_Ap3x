@echo off
REM Double-click this before you start working in the Modding Kit.
REM It watches war_elephant_body_geo.tpac and re-applies the skeleton
REM transplant every time the Kit saves over it. Close the window to stop.
title Elephant skeleton auto-fix
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\Watch-ElephantSkeleton.ps1"
echo.
echo (watcher stopped)
pause
