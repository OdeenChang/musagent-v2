# install.ps1 — MusAgent 本地版一键安装（2026-08-26）
# 由「安装-点我.bat」以 Bypass 策略调起。全流程中文交互，出错给大白话。
# 装机口径来自队友 Windows 实测（README-给朋友.md）：单 venv + python 3.10 + requirements-diffrhythm.txt
#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$PkgDir = Split-Path -Parent $PSScriptRoot          # 安装包根目录
$Log = Join-Path $PkgDir 'install.log'
Start-Transcript -Path $Log -Append | Out-Null

function Say($msg)  { Write-Host $msg -ForegroundColor Cyan }
function Ok($msg)   { Write-Host "  ✅ $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "  ⚠️  $msg" -ForegroundColor Yellow }
function Die($msg)  { Write-Host "`n❌ $msg`n" -ForegroundColor Red; Stop-Transcript | Out-Null; Read-Host '按回车退出'; exit 1 }

Clear-Host
Say '=================================================='
Say '   MusAgent 音乐工坊 · 本地版一键安装'
Say '   一句话 → AI 生成 95 秒纯音乐（本机推理）'
Say '=================================================='
Write-Host ''
Write-Host '  这个脚本会做：装 Python 环境 → 装依赖（几个 GB，要走流量）'
Write-Host '  → 放 ffmpeg → 检查权重 → 配大脑 key → 建桌面快捷方式'
Write-Host ''

# ---------- 0. 联网检查 ----------
Say '[0/8] 检查网络（装依赖要联网）……'
try {
    Invoke-WebRequest 'https://mirrors.aliyun.com' -UseBasicParsing -TimeoutSec 8 | Out-Null
    Ok '网络正常'
} catch { Die '连不上网。装依赖必须联网，检查网络后重新双击「安装-点我.bat」。' }

# ---------- 1. 安装位置 ----------
Say '[1/8] 安装到哪里？'
$default = if (Test-Path 'D:\') { 'D:\MusAgent' } else { Join-Path $env:USERPROFILE 'MusAgent' }
$Dir = Read-Host "  回车用默认 [$default]，或输入其它路径（别带中文和空格）"
if ([string]::IsNullOrWhiteSpace($Dir)) { $Dir = $default }
if ($Dir -match '[^\x20-\x7E]' -or $Dir -match ' ') {
    Warn "路径「$Dir」带中文或空格，上游建议纯英文路径。强行继续可能踩坑。"
    if ((Read-Host '  继续吗？(y/n)') -ne 'y') { Die '已取消，重新双击换个路径。' }
}
New-Item -ItemType Directory -Force -Path $Dir | Out-Null
Ok "安装目录：$Dir"

# ---------- 2. 解压代码 ----------
Say '[2/8] 解压代码包……'
if (Test-Path (Join-Path $Dir 'musagent')) {
    Ok '代码已在（上次装过，跳过解压）'
} else {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    # zip 内是 UTF-8 文件名（含中文），必须显式按 UTF-8 解，否则中文名乱码
    [System.IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $PkgDir 'installer\musagent-code.zip'), $Dir, [Text.Encoding]::UTF8)
    Ok '代码就位'
}

# ---------- 3. ffmpeg ----------
Say '[3/8] 放 ffmpeg……'
$ffBin = Join-Path $Dir 'tools\ffmpeg\bin'
New-Item -ItemType Directory -Force -Path $ffBin | Out-Null
Copy-Item (Join-Path $PkgDir 'installer\ffmpeg\*.exe') $ffBin -Force
Ok 'ffmpeg 就位'

# ---------- 4. 检测显卡，定 torch 版本 ----------
Say '[4/8] 检测显卡……'
$gpuNames = (Get-CimInstance Win32_VideoController | ForEach-Object Name) -join ' / '
Write-Host "  检测到显示设备：$gpuNames"
$torchMode = 'cpu'
if ($gpuNames -match 'NVIDIA') {
    if ($gpuNames -match 'RTX\s*50') { $torchMode = 'cu130'; Ok '50 系 N 卡 → 用 cu130 版 torch（最匹配）' }
    else { $torchMode = 'cu121'; Ok 'N 卡（40 系或更老）→ 用 cu121 版 torch' }
} else {
    Warn '没检测到 NVIDIA 显卡！'
    Warn '没有 N 卡也能装完，但生成会走 CPU——一首曲子可能要 30 分钟以上，'
    Warn '且 CPU 路径从未实测过，可能直接报错。界面、试听、历史回放不受影响。'
    if ((Read-Host '  明白，继续装？(y/n)') -ne 'y') { Die '已取消。建议改用「B 机当服务器 + 客户端」方案。' }
}

# ---------- 5. Python 环境 ----------
Say '[5/8] 装 Python 3.10 并建环境……'
$Uv = Join-Path $PkgDir 'installer\uv.exe'
& $Uv python install 3.10 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) { Die 'uv 装 Python 3.10 失败，看 install.log' }
& $Uv venv (Join-Path $Dir '.venv') --python 3.10 --allow-existing
if ($LASTEXITCODE -ne 0) { Die '建虚拟环境失败，看 install.log' }
$Py = Join-Path $Dir '.venv\Scripts\python.exe'
Ok "Python 环境就位（$Py）"

# ---------- 6. 装依赖（大头，几个 GB） ----------
Say '[6/8] 装依赖（3-4 GB，10-40 分钟，泡杯茶）……'
$env:UV_DEFAULT_INDEX = 'https://mirrors.aliyun.com/pypi/simple/'
$reqAll = Get-Content (Join-Path $Dir 'requirements-diffrhythm.txt')
if ($torchMode -eq 'cu130') {
    # 清单自带钉死的 cu130 轮子（阿里云镜像），原样装
    & $Uv pip install --python $Py -r (Join-Path $Dir 'requirements-diffrhythm.txt')
    if ($LASTEXITCODE -ne 0) { Die '装依赖失败，看 install.log（多半是网络抽风，重跑本脚本会接着装）' }
} else {
    # 剔掉 torch/torchaudio/torchvision 三行，其余照装，torch 单独换源装
    $skip = '^torch(vision|audio)?\s*@'
    if ($torchMode -eq 'cpu') { $skip = '^(torch(vision|audio)?\s*@|bitsandbytes==)' }  # CPU 模式 bitsandbytes 用不上
    $reqAll | Where-Object { $_ -notmatch $skip } | Set-Content (Join-Path $Dir 'requirements-win-filtered.txt') -Encoding UTF8
    & $Uv pip install --python $Py -r (Join-Path $Dir 'requirements-win-filtered.txt')
    if ($LASTEXITCODE -ne 0) { Die '装依赖失败，看 install.log（多半是网络抽风，重跑本脚本会接着装）' }
    Say "  换装 $torchMode 版 torch……"
    & $Uv pip install --python $Py torch==2.5.1 torchaudio==2.5.1 torchvision==0.20.1 --index-url "https://download.pytorch.org/whl/$torchMode"
}
if ($LASTEXITCODE -ne 0) { Die "装 torch ($torchMode) 失败，看 install.log；老显卡可手动试 cu118" }
Ok '依赖装完'

# ---------- 7. 权重（13.5GB，不在这个小安装包里） ----------
Say '[7/8] 检查模型权重……'
$need = @(
    (Join-Path $Dir 'vendor\DiffRhythm\pretrained'),
    (Join-Path $Dir 'assets\models\MuQ-MuLan-large'),
    (Join-Path $Dir 'assets\models\MuQ-large-msd-iter'),
    (Join-Path $Dir 'assets\models\xlm-roberta-base')
)
$weightsOk = ($need | Where-Object { Test-Path $_ }).Count -eq $need.Count
if (-not $weightsOk) {
    # 找安装包旁边的「权重包」文件夹
    $wsrc = @((Join-Path $PkgDir '权重包'), (Join-Path (Split-Path -Parent $PkgDir) '权重包')) | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($wsrc) {
        Say "  发现权重包：$wsrc，拷贝中（13.5GB，几分钟到十几分钟）……"
        foreach ($sub in @('vendor', 'assets')) {
            $src = Join-Path $wsrc $sub
            if (Test-Path $src) {
                robocopy $src (Join-Path $Dir $sub) /E /NFL /NDL /NJH /NP | Out-Null  # robocopy 退出码 0-7 都算成功
            }
        }
        $weightsOk = ($need | Where-Object { Test-Path $_ }).Count -eq $need.Count
    }
}
if ($weightsOk) { Ok '权重就位' } else {
    Warn '权重没到位——界面能开，但点生成会报「模型目录缺失」。'
    @'
模型权重（13.5GB）怎么放：
1. 找项目主人要「权重包」（网盘或 U 盘），里面是两个文件夹：vendor\ 和 assets\
2. 把这两个文件夹原样拷进本安装目录（和 musagent 文件夹并排）
3. 目录对的标准长相：
     安装目录\vendor\DiffRhythm\pretrained\（一堆 .safetensors）
     安装目录\assets\models\MuQ-MuLan-large\
     安装目录\assets\models\MuQ-large-msd-iter\
     安装目录\assets\models\xlm-roberta-base\
4. 放好直接双击「启动音乐工坊.bat」即可，不用重装
'@ | Set-Content (Join-Path $Dir '权重待补-看这里.txt') -Encoding UTF8
}

# ---------- 8. 大脑 key + 启动器 + 快捷方式 ----------
Say '[8/8] 收尾：大脑 key、启动器、桌面快捷方式……'
$brainDir = Join-Path $env:USERPROFILE '.config\musagent'
New-Item -ItemType Directory -Force -Path $brainDir | Out-Null
if (-not (Test-Path (Join-Path $brainDir 'brain.json'))) {
    Write-Host ''
    Write-Host '  生成靠大脑（LLM）出简报，推荐 DeepSeek（几块钱玩很久）：'
    Write-Host '  https://platform.deepseek.com 注册 → API keys → 复制 sk- 开头那串'
    $key = Read-Host '  现在粘贴 key（回车跳过，之后也能在界面左下角 ⚙ 配）'
    if (-not [string]::IsNullOrWhiteSpace($key)) {
        @{ base_url = 'https://api.deepseek.com/anthropic'; model = 'deepseek-chat'; token = $key.Trim() } |
            ConvertTo-Json | Set-Content (Join-Path $brainDir 'brain.json') -Encoding UTF8
        Ok '大脑 key 已保存'
    } else { Warn '跳过——启动后在界面左下角 ⚙ 配 key 才能生成' }
}

# 启动器：路径全部自动写好（队友老版要手改 PYTHON=，这里免了）
$launcher = Join-Path $Dir '启动音乐工坊.bat'
$launcherBody = @"
@echo off
chcp 65001 >nul
cd /d %~dp0
set MUSAGENT_DIFFRHYTHM_PYTHON=%~dp0.venv\Scripts\python.exe
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
set PATH=%~dp0tools\ffmpeg\bin;%PATH%
start "MusAgent服务" /min %~dp0.venv\Scripts\python.exe -m musagent.web_api
timeout /t 6 /nobreak >nul
if exist "%~dp0音乐工坊.exe" (start "" "%~dp0音乐工坊.exe") else (start "" http://127.0.0.1:8000)
"@
[IO.File]::WriteAllText($launcher, $launcherBody, (New-Object Text.UTF8Encoding $false))
Ok '启动器已生成（路径自动写好，不用手改）'

# 客户端窗口（更像软件；没有它就退化为浏览器页面）
$exe = Get-ChildItem (Join-Path $PkgDir '音乐工坊*.exe') -ErrorAction SilentlyContinue | Select-Object -First 1
if ($exe) {
    Copy-Item $exe.FullName (Join-Path $Dir '音乐工坊.exe') -Force
    $cfgDir = Join-Path $env:APPDATA 'musagent-client'
    New-Item -ItemType Directory -Force -Path $cfgDir | Out-Null
    '{"serverUrl": "http://127.0.0.1:8000"}' | Set-Content (Join-Path $cfgDir 'server.json') -Encoding UTF8
    Ok '客户端窗口已就位'
}

# 桌面快捷方式
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) '音乐工坊.lnk'))
$sc.TargetPath = $launcher
$sc.WorkingDirectory = $Dir
$sc.Description = 'MusAgent 音乐工坊（本地生成）'
$sc.Save()
Ok '桌面快捷方式：音乐工坊'

# ---------- 自检 ----------
Say '自检……'
& $Py -c "import torch; print('  torch', torch.__version__, '| cuda可用:', torch.cuda.is_available())"
& (Join-Path $ffBin 'ffmpeg.exe') -version 2>$null | Select-Object -First 1

Write-Host ''
Say '=================================================='
Say '   装完了！双击桌面「音乐工坊」开玩'
if (-not $weightsOk) { Say '   （别忘了先放权重，看安装目录里的 权重待补-看这里.txt）' }
Say '=================================================='
Stop-Transcript | Out-Null
Read-Host '按回车退出'
