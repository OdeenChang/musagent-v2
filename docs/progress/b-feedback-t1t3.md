# B 机实测问题反馈（T1 → T3 全程）

> 机器：Windows 11 Home China · 32GB 内存 · Python 3.13.9 (Anaconda) · CPU 推理 · 无镜像网络
> 阶段：T1 环境搭建 → L1 MusicGen-small 复现 → T2 MusicGen-medium 五风格 30s → T3 V1 基线 20 条
> 撰写时间：2026-07-21

---

## 一、环境搭建问题

### 1.1 numpy 三向版本冲突（严重，耗时最久）

**现象**：
- numpy 1.26.4（Anaconda 自带）：`import torch` 直接崩溃，报 `OverflowError: cannot convert longdouble infinity to integer`
- 升级到 numpy 2.5.1：torch 正常，但 `import laion_clap` 触发 `numba → librosa.filters → ImportError: Numba needs NumPy 2.3 or less`
- laion-clap 1.1.7 的 `setup.py` 写死 `numpy<2.0.0,>=1.23.5`，但实测 **numpy 2.3.5 完全可用**

**根因**：
- Python 3.13 改变了 `longdouble` 表示，numpy 1.26.x 的 `getlimits.py` 未适配
- numba 0.62.1 声明 numpy≤2.3，但上游更新慢于 numpy 发版节奏
- laion-clap 的元数据约束过于保守（`<2.0.0` 是安装时检查，运行时实际兼容 2.x）

**最终锁定版本**：`numpy==2.3.5`

**修复建议**：
```bash
# requirements.txt 中锁死
numpy==2.3.5
```
并在 `docs/teammate-onboarding.md` 环境一节增加：
> ⚠️ Python 3.13 用户注意：numpy 必须 2.3.x（不要用 Anaconda 默认的 1.26.x，也不要追新到 2.5.x）

---

### 1.2 laion_clap 权重路径硬编码

**现象**：`assets/v3-check/clap_smoke_test.py` 第 9 行写死 Mac 路径：
```python
model.load_ckpt(ckpt="/Users/Admin/.cache/huggingface/hub/models--lukewys--laion_clap/...")
```
每台新机器必须手动改为自己的 HF cache 路径。

**对比**：`t3_baseline.py` 已使用 `hf_hub_download("lukewys/laion_clap", "630k-audioset-best.pt")` 自动获取——同一仓库内两种写法不一致。

**修复建议**：统一改为 `hf_hub_download`，删除硬编码：
```python
from huggingface_hub import hf_hub_download
ckpt = hf_hub_download("lukewys/laion_clap", "630k-audioset-best.pt")
model.load_ckpt(ckpt=ckpt)
```
`t2_eval.py` 同样有此问题。

---

### 1.3 Windows 终端 GBK 编码导致 score 崩溃

**现象**：`t3_baseline.py score` 运行到第 5 条时崩溃：
```
UnicodeEncodeError: 'gbk' codec can't encode character '⚠' in position 69
```
原因是脚本的 log 函数中打印了 `⚠`（U+26A0 WARNING SIGN），而 PowerShell 默认编码为 GBK。

**触发条件**：`peak > -1.0` 的条目在日志末尾拼接 `⚠CLIP` 标记时触发。

**临时修复**：`$env:PYTHONIOENCODING='utf-8'` 后重跑通过。

**永久修复建议**：在 `t3_baseline.py` 的 `main()` 或 `log()` 函数开头加：
```python
import sys
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
```
或把 `⚠` 替换为 ASCII 替代字符 `[CLIP]`，彻底避免编码问题。

---

### 1.4 hf_hub_download symlink 警告

**现象**：每次 HF 下载均出现：
```
UserWarning: `huggingface_hub` cache-system uses symlinks by default but your machine
does not support them in C:\Users\15007\.cache\huggingface\hub\...
```

**原因**：Windows 未开启 Developer Mode，无法创建符号链接。HF Hub 自动退化为副本模式，无功能影响，但每次打印冗长警告。

**修复建议**：在环境变量中禁用警告：
```powershell
setx HF_HUB_DISABLE_SYMLINKS_WARNING 1
```
或在 `teammate-onboarding.md` 中加一行说明，队友不会误以为出错。

---

## 二、生成性能与资源

### 2.1 首条 warmup 显著慢于后续

**数据**：

| 条目 | 耗时 | 备注 |
|---|---|---|
| T3 #01（流行） | 1098s (18.3min) | 本批次首条 |
| T3 #02–20（平均） | 547s (9.1min) | 标准差 ~20s |
| T2 #01（pop） | 1098s | 另一个首条 |

**模式一致**：无论 T2 还是 T3，批次首条永远是后续的 **2 倍耗时**。

**原因推测**：PyTorch CPU 推理首次调用时触发 JIT 编译、内存分配、MKL/OpenMP 线程池初始化等一次性的 warmup 开销。后续推理复用已初始化的资源。

**建议**：
- 在任务文档中明确标注"首条约 18 分钟，非故障，不要杀进程"
- 或脚本在正式生成前跑一条 2s 的 dummy 预热，消化掉 warmup 开销

---

### 2.2 CPU 推理实际耗时与预估

| 预估 | 实测 | 偏差 |
|---|---|---|
| 50 min/批（5 条） | ~45 min/批（不含 warmup） | 偏保守，可接受 |
| 3.5 小时/20 条 | ~3 小时（不含休眠中断） | 基本准确 |

**建议**：文档保留"3.5 小时含余量"的表述，追加"实际约 3 小时，首条额外 +10min warmup"。

---

### 2.3 内存占用

- MusicGen-small：~4 GB
- MusicGen-medium：~8.4 GB（稳定，30s 推理全程）
- CLAP 打分：~2 GB（推理时）

32GB 机器绰绰有余。16GB Mac（A 机）跑 medium 会比较紧张但可行。建议 T3 brief 中加一句"确保 8GB 以上空闲内存"。

---

### 2.4 系统休眠导致任务中断

**现象**：B 机在 Batch 1 与 Batch 2 之间笔记本合盖休眠，Python 进程暂停，恢复后继续。时间线从 16:15 跳到 18:42，Batch 2 实际延迟数小时。

**影响**：`t3_baseline.py` 的断点续跑（`if not wav_path.exists()`）有效——已完成条目不会重跑。但休眠期间没有任何产出，总墙钟时间不可靠。

**建议**：
- T3 brief 加一句"建议关闭自动休眠：`powercfg /change standby-timeout-ac 0`"
- 或在脚本开始时打印系统电源配置警告

---

## 三、脚本与工具链

### 3.1 PowerShell 后台任务 stdout 全缓冲

**现象**：使用 `run_in_background` 时，Python 脚本的 stdout 在 task output 文件中几乎不出现。T2 的 `t2_musicgen_medium.py` 全程只有首 19 行输出（模型加载前的日志），后续所有 `print()` 都不见。

**对比**：T3 的 `t3_baseline.py` 全部加了 `flush=True`，但 **PowerShell 管道**（`2>&1`）本身在 PowerShell 5.1 中缓冲严重，Python 侧的 flush 无法穿透。

**实际使用的监控手段**：观察 `wav/` 目录下文件的新增时间，而非依赖 stdout。

**建议**：
- 用 `python -u` 启动（强制无缓冲）
- 或绕过 PowerShell，用 `cmd /c "python t3_baseline.py generate ... > log.txt 2>&1"`
- 或在脚本中把日志同时写文件（`logging.FileHandler`）
- PowerShell 5.1 的 `2>&1` 对 native exe 的 stderr 重定向有已知缺陷（见 Claude Code PowerShell 工具文档），考虑改用 `Start-Process -RedirectStandardOutput`

---

### 3.2 Monitor 工具超时限制

**现象**：Monitor 最长 timeout 为 10 分钟（600s），但每批生成需 45-50 分钟。一个 Monitor 周期内最多覆盖 1 首。

**实际做法**：反复重武装 Monitor（本次全程武装了约 10 个 Monitor），或在 Monitor 超时后手动检查、再重新武装。

**建议**：
- Monitor 内部 `while true` 循环不受工具 timeout 限制的前提是 Monitor 的 timeout_ms 覆盖整个周期——可设为 3600000（1h）
- 或改用 `CronCreate` 每 2 分钟检查一次 wav 数量
- 或写一个独立检查脚本：`watch -n 120 'ls .../wav/*.wav | wc -l'`

---

### 3.3 t3_baseline.py 断点续跑验证

**结论**：✅ 可靠。机制是检查 `wav/baseline_XX.wav` 是否已存在，存在则跳过。

**测试**：Batch 2 在系统休眠后重启同一条命令，已完成的 5 条被正确跳过，从第 6 条继续。

**建议**：无修改必要。可在脚本 `log` 中追加一行"跳过原因：wav 已存在"以增加可观测性。

---

### 3.4 audio_probe.py 中的 true peak 正则有坑

**已知**（来自 A 机冒烟修复）：ffmpeg 8.x 输出格式与早期版本不同，原正则 `Peak:\s*(-?\d+\.?\d*)\s*dBFS` 可能不命中。A 机已修，B 机所用 T3 zip 已包含修复版。

**建议**：`audio_probe.py` 和 `t3_baseline.py` 的 true peak 解析分属两个文件，两处正则需保持同步。考虑抽取为共享函数或定期 diff 检查。

---

### 3.5 回传文件碎片化

**现象**：T3 完成后需要回传 4 类文件：
1. `t3-results.json`（直接发）
2. T2 3 个脚本（zip 打包）
3. 5 个代表性 wav（网盘）
4. 终端完整输出（复制为 txt）

多种渠道、多个步骤，容易遗漏。

**建议**：写一个 `pack_handoff.py` 一键打包脚本：
```python
# 自动收集所有回传物到一个 zip
# t3-results.json + T2 scripts + 每风格选一个 wav + 终端日志
```
放在 `assets/baseline/` 下，队友跑完 score 后一条命令收工。

---

## 四、数据质量观察

### 4.1 中文裸提示词 CLAP 极低

**数据**：
- CLAP 均值：**0.0991**（T2 英文 prompt 均值：**0.3242**）
- 12/20 条 CLAP target 为**负数**（音频与目标风格文本呈负相关）
- 最高：0.4122（#11 电子·漂浮梦境）
- 最低：-0.1562（#07 国风·节日喜庆）

**解读**：MusicGen-medium 对中文文本的语义理解极弱——这正是 V1 基线需要证明的核心结论。V2 的结构化 prompt（music-brief + style-prompt 翻译为英文风格描述）应能显著拉升 CLAP。

---

### 4.2 削波（clipping）严重

**数据**：13/20 削波（65%），peak 范围 -5.8 ~ +4.0 dBTP。

| 严重程度 | 条目 |
|---|---|
| peak > 3 dBTP（严重） | #08 边塞苍凉 (4.0), #13 街头态度 (3.2) |
| peak 1–3 dBTP（中等） | #05, #10, #14, #17, #18, #19 |
| peak 0–1 dBTP（轻微） | #07, #12, #16, #20 |

**解读**：MusicGen 裸输出的响度不可控，部分风格（国风、嘻哈）天然倾向高能输出。Wave 2 的 `loudness_fix`（ffmpeg loudnorm 两遍法）被验证为刚需。

---

### 4.3 风格差异明显

| 风格 | 判别 OK | CLAP 均值 | 削波率 | 评价 |
|---|---|---|---|---|
| 流行 | 0/4 | -0.0389 | 0/4 | ❌ 完全失败 |
| 国风 | 0/4 | -0.0694 | 3/4 | ❌ 最差 |
| 电子 | 3/4 | **0.2520** | 3/4 | ✅ 可用 |
| 嘻哈 | **4/4** | **0.3388** | 3/4 | ✅ 最佳 |
| City Pop | 1/4 | 0.0131 | 4/4 | ❌ 接近失败 |

**解读**：嘻哈和电子相对容易——MusicGen-medium 训练集中这类风格的英文描述较多，即使输入是中文，模型可能从韵律特征（"trap beat""EDM"等混合中英文词汇）中提取了部分信息。流行和国风的中文描述高度依赖语义理解，模型几乎完全无法映射。

**对 V2 的指导**：style-prompt 技能应优先为流行和国风生成更丰富的英文风格描述，把"慢一点的中文流行歌"展开为"slow emotional Chinese pop ballad, 80 bpm, gentle piano and strings, rainy night atmosphere"这类 MusicGen 能理解的语言。

---

### 4.4 单个异常值

**#12 电子·运动燃脂**：CLAP target 0.3265 但 CLAP anti 0.4276，判定 FAIL。
anti 文本是 "aggressive heavy metal with distorted electric guitars, double kick drums and screaming vocals"——而"高 BPM 运动燃脂"的电子音乐在频谱特征上恰好与 heavy metal 有重叠（高能、快节奏、强鼓点），导致 anti 得分异常高。

**建议**：考虑在 V2 中为每个风格定制 anti 文本（而非全局共用一条 metal），或至少记录此类 case 作为 CLAP 指标的已知局限性。

---

## 五、协作流程

### 5.1 git 写权限单向持有

**现状**：synnovator 平台要求 write:repository 令牌才能 push。B 机无令牌，本地 commit `5def7d2` 无法推送。

**A 机处理**：B 机日志已由 A 机合并入库（远端 `9e4c0c4`）。

**评价**：合理。令牌集中在 A 机降低了泄露面。但 B 机缺少与远端同步的机制——如果 A 机有大量提交（如 README 更新、report 回填），B 机本地仓库会过时。

**建议**：A 机每次里程碑完成后给 B 机发一个更新后的 zip，或开只读 git 访问（`git clone https://...` 只读不需要令牌）。

---

### 5.2 两个工作目录并存

**现状**：
- T1/T2 产出在 `E:\AI_Project`（原始 zip 解压）
- T3 产出在 `E:\musagent-t3`（T3 zip 单独解压，按 brief 要求）

**问题**：
- T2 的 3 个脚本在旧目录，T3 需要回传时要从旧目录翻找
- `clap_smoke_test.py` 的修改在两个目录间不同步
- `wave1-log.md` 旧目录有 B 机追加的内容，新目录的 zip 可能不含

**建议**：Wave 2 起统一到一个 git 仓库目录。或 T3 zip 直接包含完整仓库而非仅 `assets/baseline/`，让队友在仓库根目录执行。

---

### 5.3 任务书与实际执行有偏差

**偏差清单**：

| 项目 | 任务书 | 实际 |
|---|---|---|
| 每批耗时 | "约 50 分钟" | ~45 分钟（不含 warmup） |
| 首条 warmup | 未提及 | 1098s (18min)，是后续 2x |
| `PYTHONIOENCODING` | 仅 onboarding 提了一句 | score 直接崩溃 |
| numpy 版本 | onboarding 说"走清华镜像装 torch" | 默认 numpy 1.26.4 不可用 |
| Monitor / 后台任务 | 未提及 | 实际是主要监控手段 |

**建议**：任务书追加"已知问题"一节，把 warmup、GBK、numpy 等坑提前告知，避免队友重复踩。

---

## 六、改进优先级矩阵

| 优先级 | 改动 | 位置 | 工作量 |
|---|---|---|---|
| 🔴 P0 | `clap_smoke_test.py` 路径改 `hf_hub_download` | `assets/v3-check/` | 1 行 |
| 🔴 P0 | `t3_baseline.py` 加 UTF-8 强制 | `assets/baseline/t3_baseline.py` | 3 行 |
| 🔴 P0 | `requirements.txt` 锁 numpy==2.3.5 | 仓库根 | 1 行 |
| 🟡 P1 | 写 `pack_handoff.py` 一键打包 | `assets/baseline/` | ~30 行 |
| 🟡 P1 | `t3_baseline.py` 加 dummy warmup | 同上 | ~10 行 |
| 🟡 P1 | 任务书追加"已知问题"节 | `docs/t3-teammate-brief.md` | 文档 |
| 🟢 P2 | `audio_probe.py` 与 `t3_baseline.py` true peak 正则统一 | 两处 | 抽取函数 |
| 🟢 P2 | 关闭 HF symlink 警告 | 环境变量 | 1 行 |
| 🟢 P3 | CLI 日志双写（stdout + file） | 所有脚本 | ~20 行/脚本 |

---

*本文档随 T3 结果一起回传 A 机，供 Wave 2 迭代参考。*
