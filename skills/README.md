# skills

技能是**按需加载的知识**，不是工具。每个技能一个子目录，内含 `SKILL.md`：

```text
skills/
  pdf/SKILL.md
  code-review/SKILL.md
```

## SKILL.md 格式

YAML frontmatter 提供 `name` 和 `description`，正文是给模型看的完整说明：

```markdown
---
name: pdf
description: Work with PDF files - inspect layout, extract text, generate documents.
---

# PDF
...instructions...
```

只需这个扁平子集：`key: value`、引号字符串、`|` 和 `>` 块。没有 YAML 依赖，
解析器在 `tools/skills.py` 里（`_parse_yaml_subset`）。

- 缺 `name` 时用目录名；缺 `description` 时取正文第一个标题，再退化为目录名。
- 没有 frontmatter 的文件仍然可用，整个文件都当正文。

## 两级加载

1. **启动时注入目录**：`scan_skills()` 扫描目录，只保留 `name` / `description` /
   `content`，存入 `SKILL_REGISTRY`。`list_skills()` 生成目录行，拼进 `SYSTEM`，
   每轮都能看到，不花额外 API 调用。启动后新增/修改技能需要 `reload_skills()`。
2. **按需加载全文**：模型调 `load_skill(name)`，`load_skill()` 通过注册表键查找
   （不走文件路径，无路径遍历风险），正文作为一次 `tool_result` 进入当前 messages。

正文**不是** system prompt 的一部分。它随历史一直携带，直到上下文压缩、截断或会话
结束。这就是“不该提前带的不要带”；什么时候丢是 compact 要解决的问题。

## 新增技能

建目录、写 `SKILL.md`，重启进程（或调用 `reload_skills()`）。`description` 决定模型
会不会在正确的时候选中它，写成“什么时候该用”比写成“里面有什么”更有用。
