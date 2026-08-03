# vendor 补丁台账

vendor/ 目录被 .gitignore 排除（第三方源码+体积大），但我们在其上打过功能性补丁。
重拉 vendor 后必须按本台账重打，否则管线必炸。

## vendor/ACE-Step/acestep/pipeline_ace_step.py

**save_wav_file（约 line 1377）**：存 wav 从 `torchaudio.save(backend="soundfile")` 改为直接
`soundfile.write(path, tensor.cpu().numpy().T, samplerate)`。
原因：torchaudio 2.13 移除 soundfile 后端，强制 torchcodec；torchcodec（0.10/0.15 均试过）
在本机 DLL 加载失败（Windows wheel 不附带 FFmpeg）。

## vendor/DiffRhythm/infer/infer.py

1. **存 wav（文件尾部）**：`torchaudio.save` → `soundfile.write`（同上调原因；int16 张量先
   `.float().div(32767).clamp(-1,1)`）。
2. **新增 `--seed` 参数**：`torch.manual_seed / random.seed / cuda.manual_seed_all`，
   上游原本无种子控制，打擂台可复现性需要。
3. **放开 `--audio-length` 的 choices=[95,285] 限制**：中间时长按帧率换算
   `max_frames = round(audio_length * 2048 / 95.11)`（21.53fps）。
   原因：full 档（285s）经盲听裁决出局，v1.2 模型的中间时长（如 180s）是填补
   立项书 120-240s 时长缺口的攻关方向。
4. **恢复 `--repo-id` 参数**（2026-07-29 C 机报告）：上游更新把 `--repo-id` 注释掉了，
   需恢复以便显式指定 95s（v1.2）/full 仓库——95s 必须精确 2048 帧，否则
   prepare_model 会错选 full 仓库。
5. **存 wav 需 `.T` 转置**（2026-07-29 C 机报告）：`generated_song` 是 [ch, N]，
   soundfile 要 [N, ch]，直接写会被当成几百万声道报错。应为 `.numpy().T`。
   （补丁 1 的 sf.write 改造在 C 机实测补上了这一转置，B 机重打时一并带上。）
6. **MuQ 用后卸载 + VAE 延迟上卡**（2026-08-02 B 机，配套 infer_utils.py 6b）：
   style prompt 算完后 `muq.to("cpu")` + `empty_cache()`，VAE 此刻才 `.to(device)`。
   原因：B 机 8GB 卡上桌面环境（Wayland/Edge/Obsidian）常驻 ~2.4GB 显存，
   DiT+MuQ+VAE 同驻在 prepare_model 装载 VAE 时 OOM（实测缺口仅 ~50-130MB）。
   MuQ 之后不再使用，卸载无副作用；生成耗时不变（冒烟 15.3s/20.2s 达标）。

## C 机环境口径（2026-07-29 实测，RTX 5080 Laptop 16GB）

- **torch 统一按 2.11.0+cu130**：torchaudio cu130 最高只发布到 2.11.0，2.13 无配对。
  B 机若重装环境同样按此口径。
- **aliyun pypi 会把 CPU torch 顶掉 cu130 torch**（pytorch_lightning 等依赖声明 torch，
  解析到 CPU 版覆盖）。对策：装完依赖后 `pip install --force-reinstall --no-deps
  <torch cu130 轮子> <torchaudio 轮子>`。
- **soundfile 锁 0.13.1**：0.14.0 轮子的捆绑 libsndfile 缺 WAV 格式，写 wav 必炸。
- C 机网络通道与 B 机不同：gitclone.com 不可用（超时），codeload.github.com 可拉源码
  zip（免 git），pypi.tsinghua 403，aliyun 镜像+`--extra-index-url pypi.org` 兜底。

## vendor/DiffRhythm/infer/infer_utils.py

**prepare_model 的 MuQ 加载**：`MuQMuLan.from_pretrained("OpenMuQ/MuQ-MuLan-large",
cache_dir="./pretrained")` → 本地路径加载。2026-08-02 包装化：路径不再硬编码，
读环境变量 `MUSAGENT_MUQ_PATH`，缺省从 vendor 位置推导仓库根的
`assets/models/MuQ-MuLan-large`（engine.py 子进程 env 会显式传入）。
原因：hf-mirror 对该仓库的 API/LFS 接口 308 失效（hf CLI、Invoke-WebRequest、git-lfs 全挂），
只有 git smart-HTTP 与 curl 直连 resolve URL 可用；权重经 curl 下载落本地。

**prepare_model 的 CNENTokenizer**：包 try/except RuntimeError，espeak 缺失时容忍为 None。
纯音乐模式 lrc="" 时 get_lrc_token 不触碰 tokenizer（已核实源码），无需装 espeak-ng。
要玩带歌词模式才需要装 espeak-ng + 设 PHONEMIZER_ESPEAK_* 环境变量。

**补丁 6b（2026-08-02 B 机）**：`torch.jit.load(...).to(device)` → 只 load 留 CPU，
VAE 上卡时机移到 infer.py 补丁 6（MuQ 卸载后）。配套关系见 infer.py 补丁 6。

## assets/models/ 权重备援（非 vendor 但同属重装必知）

- `MuQ-MuLan-large/`：config.json 已改——audio_model.name → 本地 `MuQ-large-msd-iter`，
  text_model.name → 本地 `xlm-roberta-base`（原版指向 HF 仓库名，镜像拉不动）。
- `MuQ-MuLan-large/model.safetensors` 是**本地转换产物**（805 tensors）：huggingface_hub 0.36
  的 PyTorchModelHubMixin 对本地目录**只认 model.safetensors**，不认 pytorch_model.bin。
- `MuQ-large-msd-iter/`、`xlm-roberta-base/`：curl 直连 hf-mirror resolve URL 下载。

## 网络环境备忘（2026-07-28 实测）

| 通道 | 状态 |
|---|---|
| github.com 直连 | 断（connection reset） |
| gitclone.com 镜像 | 可用（clone GitHub） |
| huggingface.co 直连 | 断 |
| hf-mirror.com API（hf CLI / Invoke-WebRequest） | 部分仓库可用（ACE-Step、DiffRhythm 成功过），部分 308（MuQ）；不稳定会中途断流 |
| hf-mirror.com curl 直连 resolve URL | 可用（307→200），推荐兜底 |
| modelscope.cn | 可用（ACE-Step 7.7GB 全程稳定）；无 MuQ-MuLan |

## B 机 Linux 重建实录（2026-08-02，RTX 5060 Laptop 8GB / Ubuntu / Python 3.13.14）

**双 venv 结构**（沿用原 Windows 的 conda 双环境架构，uv 管理）：
- `.venv/`：MusAgent 编排层（transformers 5.14.1、librosa 0.11.0、laion-clap 1.1.7、评审团依赖）
- `.venv-diffrhythm/`：DiffRhythm 推理专用，**transformers 必须 4.49.0**——5.x 的 LlamaRotaryEmbedding
  cos/sin 维度约定变了，vendor/model/dit.py 的 LlamaDecoderLayer 会炸
  `tensor a (32) must match b (64)`。其余按 vendor requirements.txt 上游锁定
  （x-transformers 2.1.2、librosa 0.10.2.post1 等），torch 仍统一 2.11.0+cu130。
- 冒烟：95s 直出 **16.7s/首**（5060 Laptop，chunked），与 C 机 5080 持平。

**网络新坑（Linux 特有）**：用户 shell 有 `ALL_PROXY=socks://127.0.0.1:10808`，
huggingface_hub 的 httpx **不认 socks:// scheme**（只认 socks5://），直接 ValueError。
对策：engines/diffrhythm/engine.py 子进程 env 已剥离 ALL_PROXY/FTP_PROXY（https_proxy 保留够用）。
手动跑 infer.py 时记得 `env -u ALL_PROXY -u all_proxy`。

**路径补丁**（备份里的 Windows 路径已全部改 Linux）：infer_utils.py MuQ 本地路径、
assets/models/MuQ-MuLan-large/config.json 两个模型路径、musagent 三个 engine.py/run_acestep.py。
其余五连补丁备份原样带过来了，无需重打。

**包管理**：无 sudo pip，用 uv（~/.local/bin/uv）+ Python 3.13.14（uv 自装，npmmirror 镜像）。
files.pythonhosted.org 直连超时，装包只走 aliyun 镜像，勿加 --extra-index-url pypi.org。
