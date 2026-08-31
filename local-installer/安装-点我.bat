@echo off
rem MusAgent 本地版安装入口 —— 双击我
rem 本体在 installer\install.ps1，这里只负责放开执行策略并转交
cd /d %~dp0
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\install.ps1"
pause
