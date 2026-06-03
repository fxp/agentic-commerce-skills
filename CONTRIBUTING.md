# Contributing / 贡献指南

Thanks for helping grow this library! / 感谢参与建设本库！

## Add a new skill / 新增一个 skill

1. **Pick the UCP stage** it belongs to (`01-discovery` … `05-orders`), or propose a new
   category for a new journey (Lodging, Food, ...). 选定它所属的 UCP 阶段，或为新行业旅程
   （住宿、餐饮…）提议新分类。
2. **Create the folder**: `skills/<NN-stage>/<skill-id>/SKILL.md`. The folder name **must**
   equal the frontmatter `name`. 目录名必须等于 frontmatter 的 `name`。
3. **Follow the section template** below. 按下面的模板写。
4. **Add a row** to [`SKILLS.md`](SKILLS.md) and, if it's a headline capability, to the
   table in [`README.md`](README.md). 在索引里加一行。
5. Open a PR. Keep PRs to one skill where possible. 一个 PR 尽量只动一个 skill。

## SKILL.md template / 模板

```markdown
---
name: my-skill-id
description: >-
  One or two sentences, written so an agent can decide WHEN to load this skill.
  Start with what it does, then trigger phrases. Mention UCP/AP2 where relevant.
license: MIT
metadata:
  ucp_stage: checkout          # discovery | cart | identity | checkout | payment | orders
  protocols: [UCP, AP2]        # which standards this touches
---

# Title

> **中文摘要**：一两句话说明这个 skill 干什么、什么时候用。

## When to use / 何时使用
## UCP mapping / UCP 映射
## Inputs & Outputs / 输入与输出
## Workflow / 工作流
## Edge cases & failure modes / 边界与失败处理
## Worked example / 示例
## References / 参考
```

## Quality bar / 质量标准

- **Executable, not vague.** A skill should let an agent *act*, not just read theory.
  能让 agent **行动**，而非只读理论。
- **Cite the protocol.** Link the relevant UCP / AP2 / A2A / MCP doc. 引用协议出处。
- **Mark uncertainty.** UCP is evolving; if a detail isn't confirmed on Google's surfaces,
  say so. 标注不确定项。
- **Bilingual where it helps.** Frontmatter `description` in English (agents match on it);
  a 中文摘要 line up top; body English-primary. 双语：description 英文，正文英文为主 + 中文摘要。

## Frontmatter rules / frontmatter 规则

- `name`: required, kebab-case, == folder name.
- `description`: required, third-person, includes trigger conditions.
- `license`, `metadata`: optional but encouraged.

Validation tip: keep frontmatter to valid YAML; no tabs. 保持合法 YAML，勿用 Tab。
