# agent-from-zero

参考 [learn-claude-code](https://github.com/shareAI-lab/learn-claude-code) 学习 Agent Harness，在自己的 Python 工程中逐步实现核心机制。

已实现 Agent 循环、工具执行、权限闸门、hook、任务列表、子 Agent、技能两级加载和四层上下文压缩。不依赖第三方库，也不引入上层 Agent 框架。

## 运行

需要 Python 3.12 或更高版本。在仓库根目录执行：

```bash
python3 main.py
```

也可以使用 uv：

```bash
uv run python main.py
```

启动后进入交互式循环，输入问题回车发送，输入 `q` 退出。需要在 `.env` 中配置模型 API key。

## 文件结构与职责

```text
agent-from-zero/
├── agent/
│   ├── agent.py     # Agent 循环与模型交互
│   ├── compact.py   # L4 摘要压缩、reactive 应急与熔断器
│   ├── llm.py       # 模型 client 与配置
│   ├── subagent.py  # task 工具：嵌套 Agent 循环
│   ├── permission.py # 权限闸门
│   ├── hooks.py     # 默认 hook 实现
│   └── README.md    # Agent 循环、模型交互与上下文的职责说明
├── environment/
│   ├── state.py     # 工作目录状态、路径解析与 change_workdir
│   ├── operations.py # Shell、文件读写和 glob 的实际执行
│   ├── hook.py      # hook 注册表（事件 → 回调列表）
│   ├── context.py   # L1-L3 免费压缩：落盘、裁剪、旧结果占位
│   └── README.md    # Shell、文件系统等实际操作的职责说明
├── skills/
│   ├── agent-builder/SKILL.md  # 技能：SKILL.md + YAML frontmatter
│   ├── code-review/SKILL.md
│   ├── mcp-builder/SKILL.md
│   ├── pdf/SKILL.md
│   └── README.md    # 技能目录格式与两级加载机制的说明
├── tools/
│   ├── tools.py     # 工具定义与注册（含 task、compact）
│   ├── run_tools.py # 工具名到 environment 操作的绑定
│   ├── todo.py      # todo_write 任务列表工具
│   ├── skills.py    # 技能扫描、注册表与 load_skill
│   └── README.md    # 工具定义、注册与分发的职责说明
├── .gitignore       # 忽略虚拟环境、Python 缓存、本地配置和压缩产物
├── main.py          # 程序入口
├── pyproject.toml   # 项目信息、Python 版本和依赖声明
└── README.md
```

`main.py` 目前只使用 Python 内置功能，项目没有运行时依赖。

各目录按 `main → agent → tools → environment` 的方向组织调用：入口启动 Agent，Agent 发起工具调用，工具层把调用交给环境层执行并返回结果。工作目录等执行状态由 `environment/` 持有，`tools/` 只做定义与分发。反向依赖被严格禁止：正因为要调模型，L4 摘要放在 `agent/compact.py`，而免费的 L1-L3 留在 `environment/context.py`。

## 上下文压缩

长会话靠四层管线把上下文压回窗口内，成本从低到高：

| 层 | 位置 | 动作 | 成本 |
| --- | --- | --- | --- |
| L1 `snip_compact` | `environment/context.py` | 超过 50 条消息时裁掉中间，保留头 3 条和当前工作 | 0 调用 |
| L2 `micro_compact` | `environment/context.py` | 只留最近 3 条 `tool_result` 全文，更旧的换成一行占位 | 0 调用 |
| L3 `tool_result_budget` | `environment/context.py` | 最后一条消息的 `tool_result` 总量超 200KB 时，从最大的开始落盘到 `.task_outputs/` | 0 调用 |
| L4 `compact_history` | `agent/compact.py` | 落盘 transcript 后让模型生成交接摘要，整段历史换成摘要 | 1 次调用 |

顺序固定为 **L3 → L1 → L2**，不能调换：L2 会把旧的大 `tool_result` 变成一行占位符，L3 必须在那之前把完整内容写进磁盘。

应急路径 `reactive_compact` 处理 API 返回 `prompt_too_long`（413）的情况：摘要加最近 5 条消息，比 L4 更激进；重试上限 1 次，再失败就抛出。摘要连续失败 3 次后熔断器打开，只剩免费的三层继续工作。

模型也可以主动调 `compact` 工具触发 L4。它是循环里的特判而不是普通 dispatch——它要替换整个 `messages`，返回值表达不了这件事。

配置随实际需求添加到 `config.py`。目录中的 README 说明了适合放入的代码；实现时只添加当下需要的模块。

当前工作区没有旧 Python 源码，因此本次未迁移或恢复历史示例。原有学习代码仍保留在 Git 历史中，可通过 `git show 08c1a86:agent_from_zero/loop.py` 查看。
