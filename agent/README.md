# agent

负责 Agent 如何推进任务：组织上下文、请求模型、处理模型回复，并决定继续调用工具还是结束。

实现相关功能时，将以下代码放在这里：

- Agent Loop：协调模型调用、工具调用和下一轮对话。
- 模型交互：发送请求，读取模型回复。
- 上下文组织：维护传给模型的消息和工具结果。

Agent 通过 `tools/` 调用工具；Shell 和文件读写的实际操作放在 `environment/`。命令行输入输出和程序启动放在根目录的 `main.py`。

## 实现

- `agent.py`：`agent_loop()` 负责模型流式输出、收集 `tool_use` 块、执行工具并回填 `tool_result`。
- `permission.py`：工具执行前的三道闸门。`check_deny_list()` 硬拒绝灾难性命令；`PERMISSION_RULES` + `check_rules()` 判断哪些调用需要询问用户；`ask_user()` 暂停等待 y/N；`check_permission(block)` 把它们串起来，返回 `False` 时以 `Permission denied.` 作为工具结果回填。

闸门位于 `agent_loop` 中 `TOOL_HANDLERS[block.name](**block.input)` 之前。字符串匹配不是可靠的安全边界，命令变体和 shell 展开可以绕过，这里展示的是机制而非沙箱。

后续按实际功能添加 Python 文件，不预先建立通用基类或复杂的模块层级。
