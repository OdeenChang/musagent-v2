@echo off
rem MusAgent 生成网页 — 朋友机启动器
rem 用前：把下面 PYTHON 改成你自己环境的 python.exe 路径
set PYTHON=D:\conda-envs\diffrhythm\python.exe

cd /d %~dp0
set MUSAGENT_DIFFRHYTHM_PYTHON=%PYTHON%
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
set PATH=%~dp0tools\ffmpeg\bin;%PATH%
%PYTHON% -m musagent.ui.app
pause
