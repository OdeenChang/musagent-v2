# MusAgent 生成最小包 — 朋友装机指南（2026-08-08 打）

一句话需求 → AI 生成 95 秒纯音乐（本地 GPU 推理）。这个包是去掉了历史数据、备用引擎和打分模型的**最小可生成集**（约 13.5 GB）。

## 你需要什么

- **NVIDIA 显卡，显存 ≥ 8GB**（16GB 舒服；8GB 能跑，装载慢些）
- Windows 10/11
- [Miniconda](https://docs.conda.io/) 或 Anaconda
- 一个 DeepSeek API key（https://platform.deepseek.com 注册充值，几块钱能玩很久）

## 装机四步

### 1. 解压

解压到任意位置，**路径不要有中文和空格**（比如 `D:\musagent\`）。
> 注意：原包主人在 `D:\桌面\...` 下也能跑，但保险起见别学他。

### 2. 建 Python 环境（一次性，约 10 分钟）

```bat
conda create -n diffrhythm python=3.10 -y
conda activate diffrhythm
cd /d <解压后的目录>
pip install -r requirements-diffrhythm.txt
```

依赖清单里 torch 已钉死阿里云镜像（cu130, 适配 50 系新卡），国内直接装不用翻墙。

**如果你的显卡是 40 系或更老**，cu130 轮子可能不认，改装 cu121 版：
```bat
pip install torch==2.5.1 torchaudio torchvision --index-url https://download.pytorch.org/whl/cu121
```

### 3. 配大脑 API key

新建文件 `C:\Users\<你的用户名>\.config\musagent\brain.json`：

```json
{
  "base_url": "https://api.deepseek.com/anthropic",
  "model": "deepseek-chat",
  "token": "sk-你的key"
}
```

### 4. 启动（新网页，主界面）

改一下 `启动-新网页-8000.bat` 第一行的 `PYTHON=` 指向你刚建的环境
（比如 `C:\Users\<你>\miniconda3\envs\diffrhythm\python.exe`），然后双击它。

浏览器自动打开 http://127.0.0.1:8000 → 对话式界面：① 说一句话 → 大脑出简报（可改 prompt/换格/定抽数）→ ② 开抽 → 试听 → ③ 拍板交付 → 起个歌名下载 MP3。
> 双击后浏览器可能先于服务就绪打开，看到"无法连接"**等 5 秒 F5 刷新**即可（服务启动要约 1-2 秒）。
> 左下角 ⚙ 可以改大脑配置（Kimi/DeepSeek/GLM 预设都有），左下角还能看到历史会话，点进去完整回放。
> 旧版 Gradio 界面（`启动-生成网页-7860.bat`，http://localhost:7860）留着兜底，功能一样，不用管。

## 体感预期

| 环节 | 耗时 |
|---|---|
| 首次生成（装模型） | 单首 ~1-2 分钟 |
| 之后每首 | ~40 秒 |
| 默认一炉 3 首（新网页） | ~2 分钟 |

## 常见问题

- **点按钮没反应** → 服务重启过的话，浏览器标签页必须 **F5 刷新**（旧页面连的是死服务）。
- **生成期间没进度条** → 正常现象，看页面上"⏳ 候选 i/N 生成中"那行字在动就是活着。
- **报错找不到 ffmpeg** → 启动 bat 已内置 `tools\ffmpeg\bin`，别绕过 bat 直接敲 python。
- **报错"模型目录缺失"** → 包里 `assets\models\` 下应有 MuQ-MuLan-large、MuQ-large-msd-iter、xlm-roberta-base 三个目录，缺哪个找原包主人补。
- **8010 端口管理台**（查历史生成记录的 API）：`python -m musagent.admin_api` → http://127.0.0.1:8010/api/sessions
  （启动时自动把 outputs\sessions 的历史记录回填进数据库；图形界面版找原包主人要。注意 8000 是新网页主界面，俩端口不是一回事。）

## 包里有什么 / 没什么

有：全部代码、DiffRhythm 推理引擎+权重、MuQ 三件套模型（MuLan 文本编码+音频编码+XLM-R）、ffmpeg、依赖清单。
没有：ACE-Step 备用引擎（7.8G）、CLAP 打分模型（2.9G）、历史生成记录、管理台图形前端。要哪个找原包主人补。
