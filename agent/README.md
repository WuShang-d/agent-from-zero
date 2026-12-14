# agent

负责 Agent 如何推进任务：组织上下文、请求模型、处理模型回复，并决定继续调用工具还是结束。

实现相关功能时，将以下代码放在这里：

- Agent Loop：协调模型调用、工具调用和下一轮对话。
- 模型交互：发送请求，读取模型回复。
- 上下文组织：维护传给模型的消息和工具结果。

Agent 通过 `tools/` 调用工具；Shell 和文件读写的实际操作放在 `environment/`。命令行输入输出和程序启动放在根目录的 `main.py`。

## 实现

- `agent.py`：`agent_loop()` 负责模型流式输出、收集 `tool_use` 块、执行工具并回填 `tool_result`。

  循环内还带一个教学版的 **nag reminder**：`rounds_since_todo` 统计连续多少轮没有调用 `todo_write`，达到 `NAG_AFTER_ROUNDS`（3）时，在下一次模型调用前追加一条 `{"role": "user", "content": "<reminder>Update your todos.</reminder>"}` 并清零。真实的 Claude Code 没有固定轮数逻辑，这里只为演示机制。
- `build_system()`：把 `list_skills()` 生成的技能目录拼进 `SYSTEM`。目录只有名字和一句话描述，全文等模型调 `load_skill` 时才进上下文。
- `llm.py`：`client` 与 `MODEL`。放在独立模块里，主循环和子 Agent 共用同一份配置，同时避免 `agent/subagent.py` 反向导入 `agent/agent.py` 造成循环导入。
- `subagent.py`：`task` 工具的实现。`spawn_subagent()` 用 `description` 构造全新的 `messages[]`，跑最多 `MAX_ROUNDS`（30）轮 `client.messages.create()`，只把最后一轮的文本块经 `extract_text()` 拼成结论返回。`SUB_TOOLS` 从 `BASE_TOOLS` 中筛出 bash、read_file、write_file、edit_file、glob 五个工具。`task` 不在其中，所以子 Agent 不能再委派；`todo_write` 和 `change_workdir` 也不在其中，因为 `CURRENT_TODOS` 和主 Agent 的工作目录都属于进程级状态，被子 Agent 覆盖会打断主循环。子 Agent 仍然走同一套 `PreToolUse` / `PostToolUse`——上下文隔离不等于权限隔离。

  `task` 的处理函数在 `agent.py` 导入时绑定到 `TOOL_HANDLERS`，dispatch 机制不变。
- `permission.py`：工具执行前的三道闸门。`check_deny_list()` 硬拒绝灾难性命令；`PERMISSION_RULES` + `check_rules()` 判断哪些调用需要询问用户；`ask_user()` 暂停等待 y/N；`permission_reason(block)` 返回拒绝原因或 `None`，`check_permission(block)` 是它的布尔形式。

字符串匹配不是可靠的安全边界，命令变体和 shell 展开可以绕过，这里展示的是机制而非沙箱。

- `hook.py`（位于 `environment/`）：hook 注册表。`HOOKS` 把四个事件映射到回调列表，`register_hook()` / `unregister_hook()` / `clear_hooks()` 管理注册，`trigger_hooks()` 按注册顺序执行，遇到第一个非 `None` 返回值立即返回并跳过后续回调——注册顺序即优先级。
- `hooks.py`：默认 hook 实现。`permission_hook()` 直接返回 `permission_reason()`，把闸门包装成 `PreToolUse`；`log_hook()` 记录工具名；`large_output_hook()` 在输出超过 100000 字符时提醒；`context_inject_hook()` 打印当前工作目录；`summary_hook()` 在退出前统计 `tool_result` 数量。`register_default_hooks()` 幂等注册全部默认 hook。

`agent_loop` 不再直接调用 `check_permission`：`PreToolUse` 的返回值替代它，`Stop` 的非 `None` 返回值会作为用户消息注入并继续循环。`main.py` 在把输入加入历史前触发 `UserPromptSubmit`。

后续按实际功能添加 Python 文件，不预先建立通用基类或复杂的模块层级。
