@echo off
rem MusAgent 新网页（ChatGPT 风）— 朋友机启动器
rem 与 7860 版并存：这个是新版界面（8000 端口），旧 Gradio 版留着兜底
rem !!! 用前把下一行 PYTHON 改成你自己环境里的 python.exe（见 README 装机第 2 步）!!!
set PYTHON=D:\conda-envs\diffrhythm\python.exe

cd /d %~dp0
set MUSAGENT_DIFFRHYTHM_PYTHON=%PYTHON%
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
set PATH=%~dp0tools\ffmpeg\bin;%PATH%
start "" http://127.0.0.1:8000
%PYTHON% -m musagent.web_api
pause
