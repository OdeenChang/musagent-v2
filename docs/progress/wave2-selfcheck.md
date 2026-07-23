# Wave 2 提交自检报告（方向一 · AI 智能体工具）

> 执行：A 机定时自检任务（用户 2026-07-22 安排）｜自检时间：**2026-07-23 09:12–09:40 CST**
> 方法：文档核对（README/evaluation/PLAN/skills）+ 轻量实测（CPU 脚本，**未运行任何 torch/MusicGen 生成任务**，生成链路证据引用 B 机实测记录）
> 评审重点（Wave 2 方向一）：*验证技术可行性，实现核心业务逻辑的功能闭环，包括关键技能或工作流（Skills），跑通产品原型（Prototype）；Skills 需完整、有效、可运行，按照 Specs 中评测标准经测试能够实现产品需求的核心功能。*

---

## 一、自检矩阵

状态图例：✅ 齐（证据在库）｜🟡 部分（有证据但有边界/待补强）｜❌ 缺（无证据）

| # | 评审点 | 要求（出处） | 仓库证据 | 状态 | 补缺方案 |
|---|---|---|---|---|---|
| 1 | **Skills 完整性** | 五个技能 SKILL.md + 可运行脚本（README 6.2） | 5 份 SKILL.md（81–92 行，frontmatter/输入输出契约/工作流程/自检齐全）；13+2 个脚本（skills/*/scripts/ 共 15 个：validate_brief、build_brief、rhyme_check、repetition_check、build_style_prompt、run_generator、run_fulltrack、audio_probe、loudness_fix、clap_score、run_qa、gen_cover、check_cover、validate_pack）；6 份参考文档 | ✅ | — |
| 2 | **Skills 可运行性** | "完整、有效、可运行" | 2026-07-21 冒烟 12/12 通过（wave1-log）；**2026-07-23 本机复测 15 项全过**（见第二节）：语法 25/25、--help/用法 14/14、押韵 0.8696 PASS、重复度 0.0 PASS、编译 OK、段计划 179.9s/8 段、响度补救 -9.8→-14.1 LUFS、封面/发布包双向校验正确 | ✅ | — |
| 3 | **T3 基线实测数据** | M3 比较基准（evaluation.md §3） | `assets/baseline/`：testset-v1.json（20 条冻结）、t3-results.json（20 条逐条）、baseline-report.md（数据表+归因）、t3_calibrate.py（复算脚本）。均值 **0.0991**、σ=0.1909（ddof=1）、判别 8/20、削波 13/20 —— 本机复算三处一致 | ✅ | — |
| 4 | **T2 实验组实测数据** | M3 实验组（编译后提示词） | 均值 **0.3242**、σ=0.0680、判别 5/5（B 机 2026-07-20 实测，wave1-log 数据表）；**本次自检补齐逐条 JSON：`assets/samples/l2/t2-results.json`**（誊录自日志实测表） | ✅ | n=5 小样本，正式确认并入缺口 G2（V2 全量） |
| 5 | **M3 通过线与阈值校准留痕** | 实验组均值 ≥ 基线均值+1σ（evaluation.md §2） | M3 线 = 0.0991+0.1909 = **0.2900**；T2 0.3242 ≥ 0.2900 → **M3 初步达成**。留痕链完整：baseline-report.md「M3 结论」节 + `skills/track-qa/references/baseline_clap.md` 校准节 + `run_qa.py:21` `CLAP_THRESHOLD = 0.29`（含校准注释） | ✅ | — |
| 6 | **run_fulltrack 整曲管线** | M2 时长项 120–240s 的实现路径 | `skills/style-prompt/scripts/run_fulltrack.py`：段计划（--plan-only 实测 179.9s/8 段）+ 等功率交叉淡化 + loudnorm 后处理 + stitch_report；**B 机 T5 R1 实测：8 段生成 → 整曲 184.1s，seed 链 20260722–29 全记录**（assets/track-ooden/t5-round1/stitch_report.json）；T6 --melody-chain 旋律接力模式已落地（plan 回归过） | ✅ | — |
| 7 | **run_qa 闭环与归因回环** | FR4.1–4.4：硬检测+CLAP+择优+归因 ≤3 轮 | T5 R1 真实闭环证据（t5-round1/qa_report.json）：时长 184.1s✓ / 峰值 -1.5 dBTP✓ / 响度经二次 loudnorm -14.5 LUFS✓ / CLAP 0.2441 < 0.29 → **verdict=fail，归因 prompt_weak → route style-prompt，fix_suggestion 具体可执行**；R2 已按归因产出 style_prompt_v2.json（单变量对照，seed 不动）→ 回环机制被真实使用而非摆设 | ✅ | 闭环尚未收敛到 pass（R2 在 B 机执行中），见缺口 G3 |
| 8 | **产品原型（Prototype）跑通** | Wave 2 交付"原型（CLI/最小界面）"（PLAN §3） | ① CLI 原型：五技能脚本链即 CLI 管线，全部可运行（本机复测）；② 最小界面：`web/showcase/`（React19+Vite+shadcn），**2026-07-23 本机 `npm run build` 复验通过**（284.68KB JS / 78.60KB CSS，1.32s），展示页已接 T5 真实数据（brief/lyrics/qa_report 全真实） | ✅ | — |
| 9 | **核心业务逻辑端到端闭环** | 3.2 流程：一句话→简报→歌词→提示词→生成→质检→归因回环 | T5《午夜关东煮》全链真实数据在库：brief.json（validate 过）→ lyrics.json（押韵 0.8696/重复度 0.0/主题 4.5）→ style_prompt.json（自检 PASS）→ 8 段生成 → stitch_report → qa_report（fail+归因）→ v2 提示词（回环执行中）。每环节产出物可逐环核对 | ✅ | — |
| 10 | **M1 端到端成功率 ≥70%** | 20 条测试集无人工干预跑通 ≥14/20（Wave 2 验收标准） | 目前仅有 T5 单曲整曲闭环（1/20，且 R1 verdict=fail）。**无 20 条全量证据** | ❌ | 缺口 G2：V2 全量 20 条 A/B（依赖 B 机算力，见第三节） |
| 11 | **M4 歌词查重** | "与常见歌词库做片段查重（Wave 2 实现）"（evaluation.md §2） | lyric-craft 现有押韵/重复度/主题三项自检，**无查重脚本** | ❌ | 缺口 G4：轻量查重脚本（A 机可做，半天） |
| 12 | **README 评审门面 Wave 2 口径** | 评审第一眼能核对 Wave 2 要求 | README 评审导航仍是 **Wave 1 要求对照表**；第九章进展停在 L1/L2，未反映 T3 基线、M3 初步达成、run_fulltrack、T5 闭环、web 原型 | ❌ | 缺口 G1：新增 Wave 2 对照表 + 进展刷新（大改动，建议优先，见第三节） |
| 13 | **PLAN.md 阶段状态** | 状态与事实一致 | Wave 1/Wave 2 行状态过期（"待跑基线"/"未开始"） | ✅ 已修 | 本次自检已同步（2026-07-23） |
| 14 | **CLAP anti 文本每风格定制** | T3 #12 暴露的已知局限（baseline_clap.md 留痕） | 行动项已留痕，未落地 | 🟡 | 缺口 G5：随 V2 全量一并改 run_qa/style_prompt |
| 15 | **依赖可复现** | requirements 锁版 | 根目录 requirements.txt 已锁 numpy==2.3.5 等 B 机实测兼容版本（07-22 P0）；ffmpeg 8.1.2 本机在役 | ✅ | — |

**小结**：评审点 15 项中 ✅ 10 项（含本次修复 1 项）、🟡 1 项、❌ 3 项（M1 全量、M4 查重、README 口径）、已转 ✅ 1 项。

---

## 二、轻量实测记录（2026-07-23 本机 · Mac · Python 3.12.13 · ffmpeg 8.1.2）

约束遵守：未运行 torch/MusicGen 生成任务；未修改 assets/track-ooden/ 下任何输入 JSON（全部只读，编译输出写入 /tmp 临时目录）。

| # | 实测项 | 命令（要点） | 结果 |
|---|---|---|---|
| 1 | 全脚本语法 | 内存 compile 25 个 .py（skills 15 + assets 10） | **25/25 OK** |
| 2 | CLI 可用性 | 12 个 argparse 脚本 --help + 2 个 sys.argv 脚本用法提示 | **14/14 OK**（validate_brief/loudness_fix 无 argparse 为设计使然：打印用法+exit 2） |
| 3 | brief 校验 | validate_brief.py assets/track-ooden/brief.json | **PASS**（T5 真实简报） |
| 4 | brief 构建 | build_brief.py "雨夜便利店里的孤独感，慢一点的中文流行歌" | 草稿 genre=pop → validate **PASS**（含占位字段提示） |
| 5 | 押韵检测 | rhyme_check.py assets/track-ooden/lyrics.json | **0.8696（20/23）≥0.6 PASS**，与 07-22 记录逐值一致 |
| 6 | 重复度检测 | repetition_check.py 同上 | **0.0 ≤0.15 PASS** |
| 7 | 提示词编译 | build_style_prompt.py brief+lyrics（输出 /tmp） | 编译 OK，char_count=169，五自检 PASS |
| 8 | 整曲段计划 | run_fulltrack.py --plan-only（T5 style_prompt） | **8 段 est_total=179.9s**，段 prompt 含场景词+105bpm+结构后缀 |
| 9 | 段计划回归 | 同上 + --melody-chain（T6 新模式） | **PASS**（计划一致，模式开关不影响计划） |
| 10 | 基线复算 | t3_calibrate.py | 均值 0.0991 / σ 0.1909 / **M3 线 0.2900** / 判别 8/20 / 削波 13/20，与 baseline-report.md 一致 |
| 11 | 音频探针 | audio_probe.py test_tone.wav | 3.0s / -6.0 dBTP / -9.8 LUFS，时长与响度判 fail 正确（exit 1 = 判定语义） |
| 12 | 响度补救闭环 | loudness_fix.py → audio_probe 复检 | **-9.8 → -14.1 LUFS PASS**（复现 07-21 冒烟） |
| 13 | 封面链 | gen_cover --from-file → check_cover | 3000×3000 合规 **PASS** |
| 14 | 发布包校验 | validate_pack.py 合规夹具 / 违规夹具（时长 90、响度 -10） | 合规 **PASS**；违规正确报 4 项错误；错误字段名（social vs social_media）也被正确拦截 |
| 15 | 原型构建 | cd web/showcase && npm run build | **通过**：dist 284.68KB JS / 78.60KB CSS，1.32s（browserslist 数据过期提示，仅警告） |

## 三、缺口清单与补齐建议（按优先级）

| 序 | 缺口 | 级别 | 建议动作 | 依赖 |
|---|---|---|---|---|
| G1 | **README 未切换 Wave 2 口径**：评审导航为 Wave 1 对照表，进展章停在 L1/L2，Wave 2 证据（T3/M3/整曲闭环/原型）在门面不可见 | 🔴 高 | 新增「Wave 2 提交要求对照表」（评审点→证据链接，可直接引用本报告矩阵）+ 第九章进展刷新。属大改动需仔细措辞，**建议最先做**——评审第一印象 | A 机，约半天，无算力依赖 |
| G2 | **M1 无 20 条全量证据**（Wave 2 验收核心指标 ≥70%） | 🔴 高 | T5 R2/T6 收敛后排 V2 全量：20 条测试集走完整编译管线（brief→style→fulltrack→qa）。整曲每条约 1–1.5h（B 机 CPU），总量大；可先跑「30s 片段版 M1-mini」快速摸底再决定整曲排期 | B 机大批算力，排期最长 |
| G3 | **闭环未收敛到 pass**：T5 R1 verdict=fail（0.2441 vs 0.29），R2（v2 提示词，seed 不变）执行中 | 🟡 中 | 等 B 机 R2 回传 → 归档 t5-round2；若仍 fail，按归因进 R3（段落级后缀杠杆已预留）；T6 旋律接力正交验证断点问题。**如实呈现迭代过程本身即是评审证据** | B 机，1.5–2h/轮 |
| G4 | **M4 歌词查重未实现**（evaluation.md 承诺 Wave 2 交付） | 🟡 中 | 轻量方案：lyric-craft 增 dedup_check.py——歌词 8–12 字滑窗片段，对常见歌词语料/搜索接口抽样比对，输出重复片段清单与比率；先出脚本+方法说明，阈值后校准 | A 机，约半天 |
| G5 | **CLAP anti 文本全局单条**（T3 #12 高能电子失效） | 🟡 中 | 每风格定制 anti（电子→slow acoustic folk，嘻哈→classical orchestral 等），落在 run_qa.py anti 参数与 style_prompt.json；随 V2 全量验证 | A 机改码，B 机验证 |
| G6 | T2 实验组此前无逐条 JSON | 🟢 低 | **本次已补齐**（assets/samples/l2/t2-results.json，誊录留痕） | — |
| G7 | release-pack 尚无真实 pass 案例端到端演练（verdict=pass 的 qa_report 还不存在） | 🟢 低 | G3 收敛后自然覆盖：用首个 pass 的 qa_report 驱动 release-pack 全流程并入库 | 随 G3 |
| G8 | 阶段日志拆分：Wave 2 内容目前都追加在 wave1-log.md | 🟢 低 | 下次里程碑新建 wave2-log.md 承接（handoff 约定只追加） | A 机，随时 |

**建议补齐顺序**：G1（门面，零算力）→ G3/G7（等 B 机回传，归档+收敛）→ G4（查重，零算力）→ G5（anti 定制）→ G2（V2 全量，压轴大工程）→ G8（随下一里程碑）。

## 四、本次自检顺带修复项（低风险小改动，留痕）

1. `PLAN.md`：Wave 1/Wave 2 行状态同步为事实（基线已完成 / Wave 2 进行中+自检链接），更新日期 → 2026-07-23；
2. `assets/samples/l2/t2-results.json`：新增——T2 五风格逐条数据机器可读版（誊录自 wave1-log 2026-07-20 B 机实测表，源出处与偏差声明写入 _meta）；
3. `docs/progress/wave2-selfcheck.md`：本报告；
4. `docs/progress/wave1-log.md`：追加本次自检记录。

## 五、验证边界声明（诚实记录）

- 本次为 **CPU 轻量复测**：clap_score.py / run_generator.py 仅验证到 --help 级；其真实打分/生成能力证据为 B 机实测记录（T1/T2/T3/T5，见 wave1-log 与 assets 数据），本机 torch 导入 >60s 未纳入本次验证。
- T5 R1 的 `verdict=fail` 是**真实未收敛状态**，非造假包装；闭环价值体现在归因→v2→R2 的迭代机制（R2 执行中）。
- M3「初步达成」的边界沿用 baseline-report.md 口径：T2 样本 n=5 每风格单点，正式确认待 V2 A/B 全量。
- assets/track-ooden/ 输入三件套（brief/lyrics/style_prompt v1+v2）全程只读，未做任何修改（B 机 T5 R2 正在使用）。
