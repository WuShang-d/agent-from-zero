# agent-from-zero

参考 [learn-claude-code](https://github.com/shareAI-lab/learn-claude-code) 学习 Agent Harness，在自己的 Python 工程中逐步实现核心机制。

当前只有可运行的工程入口，尚未实现 Agent Loop、模型调用或工具执行。不依赖第三方库，也不引入上层 Agent 框架。

## 运行

需要 Python 3.12 或更高版本。在仓库根目录执行：

```bash
python3 main.py
```

也可以使用 uv：

```bash
uv run python main.py
```

程序输出工程初始化提示后退出，不调用模型或执行外部命令。目前无需配置 `.env`。

## 文件结构与职责

```text
agent-from-zero/
├── agent/
│   ├── agent.py     # Agent 循环与模型交互
│   ├── llm.py       # 模型 client 与配置
│   ├── subagent.py  # task 工具：嵌套 Agent 循环
│   ├── permission.py # 权限闸门
│   ├── hooks.py     # 默认 hook 实现
│   └── README.md    # Agent 循环、模型交互与上下文的职责说明
├── environment/
│   ├── state.py     # 工作目录状态、路径解析与 change_workdir
│   ├── operations.py # Shell、文件读写和 glob 的实际执行
│   ├── hook.py      # hook 注册表（事件 → 回调列表）
│   └── README.md    # Shell、文件系统等实际操作的职责说明
├── skills/
│   ├── agent-builder/SKILL.md  # 技能：SKILL.md + YAML frontmatter
│   ├── code-review/SKILL.md
│   ├── mcp-builder/SKILL.md
│   ├── pdf/SKILL.md
│   └── README.md    # 技能目录格式与两级加载机制的说明
├── tools/
│   ├── tools.py     # 工具定义与注册（含 task）
│   ├── run_tools.py # 工具名到 environment 操作的绑定
│   ├── todo.py      # todo_write 任务列表工具
│   ├── skills.py    # 技能扫描、注册表与 load_skill
│   └── README.md    # 工具定义、注册与分发的职责说明
├── tests/
│   └── README.md    # 测试范围与编写方式
├── .gitignore       # 忽略虚拟环境、Python 缓存和本地配置
├── main.py          # 程序入口
├── pyproject.toml   # 项目信息、Python 版本和依赖声明
└── README.md
```

`main.py` 目前只使用 Python 内置功能，项目没有运行时依赖。

各目录按 `main → agent → tools → environment` 的方向组织调用：入口启动 Agent，Agent 发起工具调用，工具层把调用交给环境层执行并返回结果。工作目录等执行状态由 `environment/` 持有，`tools/` 只做定义与分发。`tests/` 验证这些模块的行为，业务代码不依赖测试代码。

配置随实际需求添加到 `config.py`。目录中的 README 说明了适合放入的代码；实现时只添加当下需要的模块。

当前工作区没有旧 Python 源码，因此本次未迁移或恢复历史示例。原有学习代码仍保留在 Git 历史中，可通过 `git show 08c1a86:agent_from_zero/loop.py` 查看。
