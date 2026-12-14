# tools

负责连接模型的工具调用与 `environment/` 中的实际执行能力。

实现相关功能时，将以下代码放在这里：

- 工具定义：名称、用途和参数格式，供模型选择工具。
- 工具注册：将工具名称关联到对应的处理函数；工具较少时使用简单字典即可。
- 工具分发：接收工具名称和参数，调用相应的环境能力，并将结果交回 Agent。

调用方向为 `agent → tools → environment`。这里不负责对话循环，也不直接实现 Shell 或文件读写；它负责把一次工具调用转换成具体操作。

## 实现

- `tools.py`：`BASE_TOOLS` / `BASE_HANDLERS` 是主 Agent 和子 Agent 共用的工具集（bash、文件、glob、change_workdir、todo_write、load_skill）。主 Agent 的 `TOOLS` 在此基础上追加 `task` 和 `compact`，`TOOL_HANDLERS` 把工具名映射到处理函数。
- `run_tools.py`：只做绑定，把工具名指向 `environment/` 中的操作函数（如 `run_read → environment.read_file`），不包含执行逻辑，也不持有工作目录。
- `skills.py`：技能注册表。`scan_skills()` 解析 `skills/*/SKILL.md` 的 YAML frontmatter，`SKILL_REGISTRY` 存 `name` / `description` / 正文；`list_skills()` 生成注入 system prompt 的目录；`load_skill(name)` 按注册表键返回正文，作为一次 `tool_result` 进入对话。两级加载的取舍见 `skills/README.md`。
- `todo.py`：`todo_write` 工具。`CURRENT_TODOS` 保存当前会话的任务列表（仅进程内存，不落盘），`run_todo_write()` 接收完整列表并打印带状态图标的进度。它不给 Agent 增加执行能力，增加的是规划能力。

`todo_write` 不访问 `environment/`：它管理的是模型自己的计划，不是环境状态。

`task` 只有定义在这里，没有对应处理函数：它的实现是一层嵌套 Agent 循环，需要模型 client，只能由 `agent/` 绑定（见 `agent/subagent.py`），否则 `tools/` 会反过来依赖 `agent/`。

`compact` 也只有一个定义。它的处理函数要替换整段 `messages`，无法用「传入参数、返回字符串」的工具签名表达，所以 `agent/agent.py` 在工具循环里特判这个工具名，不走 `TOOL_HANDLERS`。

`load_skill` 属于 `BASE_TOOLS`：它是知识而不是执行能力，子 Agent 也需要。`task` 才是不共享的那个。

`TOOL_HANDLERS` 是 `BASE_HANDLERS` 的副本，不是同一个对象。`agent/agent.py` 导入时会把 `task` 写进 `TOOL_HANDLERS`；`BASE_HANDLERS` 保持无 `task`，子 Agent 因此无法递归委派。

等有实际需求时再扩展，不预先建立插件系统或工具基类。
