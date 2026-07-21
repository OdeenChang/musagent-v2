# 接力指南（handoff）

> 任何新会话/新阶段按以下顺序读取即可无缝接手本项目。本文件是维护规范，不是评审材料——评审主文档是根目录 [README.md](../README.md)（Specs 提案正文）。

## 读取顺序

1. **根目录 [README.md](../README.md)** → 项目提案（Specs），知道项目是什么
2. **[PLAN.md](../PLAN.md)** → 总体规划、当前进度、开放问题、决策记录
3. **[progress/](.) 下最新的阶段日志** → 上一棒做了什么、下一步是什么
4. 按需深入：[evaluation.md](evaluation.md)（评测细则）、[toolset.md](toolset.md)（工具集）、[../skills/](../skills/)（五技能设计稿）

## 仓库结构

```
musagent/                      ← git 仓库根（推送至 synnovator.com/xuxuyang/1）
├── README.md                  ← ⭐ Specs 提案正文（评审主读，aipm 模板范式）
├── PLAN.md                    ← 总体规划（活文档，每阶段更新）
├── docs/
│   ├── evaluation.md          ← 评测细则：20 条测试集、M1–M6、记录表模板
│   ├── toolset.md             ← 第三方 AI 工具集与依赖状态
│   ├── teammate-onboarding.md ← 队友（Windows/32GB）上手文档，交接给队友 AI 读
│   ├── collab-workflow.md     ← 双人协作流程：分工、看板、git 纪律
│   ├── handoff.md             ← 本文件
│   └── progress/              ← 阶段全程记录（wave1-log.md 等，只追加不改写）
├── skills/                    ← 五技能：SKILL.md + scripts/（13 个可运行脚本）+ references/（6 份参考）
└── assets/                    ←（后续）样例音频、基线报告、封面、录屏
```

## 维护纪律

1. **阶段日志只追加、不改写**：每阶段结束在 `docs/progress/` 对应日志追加新记录（做了什么、产出文件、问题、下一步）；历史记录保持原样。
2. **PLAN.md 是活文档**：进度勾选、开放问题、决策记录随时更新，表头"最后更新"同步改日期。
3. **README.md 是对外门面**：即 Specs 提案，随轮次升级版本号（v1.0 Wave 1 → v2.0 Wave 2 → v3.0 Wave 3），内容保持提交级质量。
4. **测试集与阈值改动必须留痕**：evaluation.md 的测试集冻结后只可新增；任何阈值调整须记入阶段日志和 PLAN.md 决策记录。
5. **推送即提交**：平台规则"每轮截止前更新方案即进入评审"——每个里程碑完成后 commit 并 push 到 origin main。

## git 信息

- 远端：`https://www.synnovator.com/xuxuyang/1.git`（分支 main）
- 认证：平台 API 需要令牌（cookie 直连与匿名 push 均被拒绝）。当前有效方式：通过 kimi-webbridge 借用户浏览器会话，在 设置→应用 生成 write:repository 令牌后调用 ChangeFiles API 提交（详见 wave1-log.md 推送记录）。令牌不落盘，用完建议吊销，下次需要时重新生成。
