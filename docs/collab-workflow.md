# 双人协作流程（MusAgent · Wave 1 起生效）

> 本文档约定两台机器、两个 AI 助手如何分工与同步，目标是**互不等待、互不覆盖**。
> 任何一方对流程有调整，改完本文档即 push，另一方下次 pull 时生效。

---

## 1. 硬件与角色

| | A 机（Mac，发起方） | B 机（Windows，队友） |
|---|---|---|
| 硬件 | 内存较小，CPU 生成慢 | **32GB 内存**，适合重活 |
| 角色 | 文档 / 评审材料 / 轻量任务 | **生成重活**（模型推理、批量产出） |
| AI 助手 | Kimi Work | 队友自选的 AI |
| 上手文档 | `docs/handoff.md` | `docs/teammate-onboarding.md` |

分工原则：**凡是"等得起"的活（生成音频、跑基线批量推理、下载大权重）都给 B 机；凡是"要写法"的活（README、spec、评测设计、提交材料）给 A 机。** 两边都能跑测试，但权重只需各自下载一次。

## 2. 任务看板（当前有效队列）

任务状态只改 `docs/PLAN.md` 与 `docs/progress/wave1-log.md`，谁在做什么写清楚，避免撞车。

| 编号 | 任务 | 负责方 | 状态 | 产出位置 |
|---|---|---|---|---|
| T1 | 环境搭建 + L1 复现（10s 器乐 + CLAP 判别） | B 机 | ✅ 完成（07-20：39s 生成，CLAP 判别 OK） | `docs/progress/wave1-log.md` B 机实测段 |
| T2 | MusicGen L2（medium 3.3GB，30s 五风格各 1 条） | B 机 | ✅ 完成（07-20：5/5 CLAP 判别 OK，均值 0.3242；hiphop/citypop 削波待 loudnorm） | `assets/samples/l2/`（wav 不入 git，指标见日志） |
| T3 | V1 基线：20 条裸提示词生成 + QA/CLAP 打分 | B 机执行 / A 机分析 | 🔵 进行中（07-21：套件已交付 `assets/baseline/`，任务书 `docs/t3-teammate-brief.md`，等 B 机回传 t3-results.json） | `assets/baseline/baseline-report.md`（模板已建） |
| T4 | 五风格目标描述定稿（替换 spec 默认假设） | 共同，用户拍板 | ⬜ 待用户答 Q3 | `spec.md` §评测方法 |
| T5 | 整曲拼接实测：`run_fulltrack.py` 跑 1 首 180s 整曲（8 段 ≈ 80min CPU）+ stitch_report | B 机 | ⬜ 待启动（管线已就绪并冒烟，建议 T3 之后） | `outputs/<brief_id>/stitch_report.json`（报告入库，wav 忽略） |
| — | Wave 1 提交材料维护（README/spec/handoff） | A 机 | ✅ 持续 | 仓库根目录 |

> 等用户回答 Q1（Wave 1 截止时间）后，把 T1–T4 排出具体日期。

## 3. Git 同步纪律

1. **仓库写权限只归 A 机**：平台令牌由 A 机持有，B 机不申请令牌、不 push；B 机产出通过 QQ/网盘回传文件，A 机统一入库。B 机本地仓库视为只读参考，以 A 机发的 zip 为准。
2. **A 机动手前先 `git pull`**；**完成一个里程碑就 push**，不要攒批。commit message 前缀：`docs:`（文档）/ `feat:`（代码）/ `eval:`（评测数据与报告）。
3. **大文件不进 git**：`*.wav`、模型权重、`__pycache__` 已被 `.gitignore` 排除。音频成果用日志记录指标 + 各自本地保留 wav；需要互听时走网盘/微信传文件，不走仓库。
4. **日志只追加、不改写**：`docs/progress/wave1-log.md` 按日期顺序在**文件末尾**加新条目，旧的段落一字不动。
5. **决策只记一处**：方案级变更写 `docs/PLAN.md`，执行记录写日志，README 只放对外评审看的稳定内容。

## 4. 文件分区（避免改同一行）

| 区域 | 主要维护方 | 另一方改动前 |
|---|---|---|
| `README.md`、`spec.md`、`docs/handoff.md` | A 机 | 先打招呼（issue/微信） |
| `docs/teammate-onboarding.md`、本文档 | A 机起草，B 机可补充 Windows 实测差异 | 直接在文末追加"实测补充"小节 |
| `assets/samples/` 及生成物 | B 机 | A 机不往里写 |
| `docs/eval/` 评测报告 | 谁跑评测谁写 | 文件名带日期，各写各的 |
| `src/` 代码（Wave 2 起） | 按模块在 PLAN.md 里认领 | 不跨模块改 |

## 5. 镜像与环境口诀（两台机器通用）

- pip 慢：`-i https://pypi.tuna.tsinghua.edu.cn/simple`
- HuggingFace 慢/断：设环境变量 `HF_ENDPOINT=https://hf-mirror.com`
- `laion_clap` 内部 urllib 直连会挂：把权重 URL 换成 `huggingface_hub.hf_hub_download("lukewys/laion_clap", "630k-audioset-best.pt")` 的本地路径
- 验收口径（L1）：10s 器乐可生成（Mac CPU ≈85s，32GB Windows 应更快）、CLAP 目标风格分 ≥0.4 且显著高于无关风格分

## 6. 节奏对齐（随赛程更新）

- **Wave 1（当前）**：A 机已交齐提案材料；B 机跑通 T1→T2，产出 L2 样本与首批指标。
- **Wave 2**：Skills 闭环 + 原型代码进 `src/`；B 机负责 skill 内生成模块的性能实测，A 机负责 skill.md 与 workflow 文档。
- **Wave 3**：可交互 agent + 录屏/截图；B 机出"重负载演示"（长时长、多风格批量），A 机出交互界面与说明。
- 交叉评审周：两边都停手大改，只修评审反馈，避免评审期间仓库漂移。

---

*流程版本：v1（2026-07-20）。修改即 push。*
