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

## vendor/DiffRhythm/infer/infer_utils.py

**prepare_model 的 MuQ 加载**：`MuQMuLan.from_pretrained("OpenMuQ/MuQ-MuLan-large",
cache_dir="./pretrained")` → 本地路径 `E:\MusAgent-v2\assets\models\MuQ-MuLan-large`。
原因：hf-mirror 对该仓库的 API/LFS 接口 308 失效（hf CLI、Invoke-WebRequest、git-lfs 全挂），
只有 git smart-HTTP 与 curl 直连 resolve URL 可用；权重经 curl 下载落本地。

## 网络环境备忘（2026-07-28 实测）

| 通道 | 状态 |
|---|---|
| github.com 直连 | 断（connection reset） |
| gitclone.com 镜像 | 可用（clone GitHub） |
| huggingface.co 直连 | 断 |
| hf-mirror.com API（hf CLI / Invoke-WebRequest） | 部分仓库可用（ACE-Step、DiffRhythm 成功过），部分 308（MuQ）；不稳定会中途断流 |
| hf-mirror.com curl 直连 resolve URL | 可用（307→200），推荐兜底 |
| modelscope.cn | 可用（ACE-Step 7.7GB 全程稳定）；无 MuQ-MuLan |
