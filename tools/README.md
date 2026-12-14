# tools

负责连接模型的工具调用与 `environment/` 中的实际执行能力。

实现相关功能时，将以下代码放在这里：

- 工具定义：名称、用途和参数格式，供模型选择工具。
- 工具注册：将工具名称关联到对应的处理函数；工具较少时使用简单字典即可。
- 工具分发：接收工具名称和参数，调用相应的环境能力，并将结果交回 Agent。

调用方向为 `agent → tools → environment`。这里不负责对话循环，也不直接实现 Shell 或文件读写；它负责把一次工具调用转换成具体操作。

## 实现

- `tools.py`：`TOOLS` 是发给模型的工具定义，`TOOL_HANDLERS` 把工具名映射到处理函数。
- `run_tools.py`：只做绑定，把工具名指向 `environment/` 中的操作函数（如 `run_read → environment.read_file`），不包含执行逻辑，也不持有工作目录。
- `todo.py`：`todo_write` 工具。`CURRENT_TODOS` 保存当前会话的任务列表（仅进程内存，不落盘），`run_todo_write()` 接收完整列表并打印带状态图标的进度。它不给 Agent 增加执行能力，增加的是规划能力。

`todo_write` 不访问 `environment/`：它管理的是模型自己的计划，不是环境状态。

等有实际需求时再扩展，不预先建立插件系统或工具基类。
