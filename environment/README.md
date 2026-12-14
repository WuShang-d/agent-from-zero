# environment

负责与外部环境交互，执行具体操作，并返回执行结果。

实现相关功能时，将以下代码放在这里：

- Shell 命令执行，以及输出和退出码的收集。
- 文件读取、写入和目录操作。
- 上述操作实际需要的工作目录、超时和错误处理。

这些能力由 `tools/` 调用。环境层不依赖 `agent/` 或 `tools/`，也不处理模型消息、工具描述或对话历史。例如，“执行一条命令”属于这里，“让模型知道这个工具接受哪些参数”属于 `tools/`。

`hook.py` 是 hook 注册表（`HOOKS`、`register_hook()`、`trigger_hooks()` 等）。它只是通用机制，不含具体策略：具体回调放在 `agent/hooks.py`，由 `agent/agent.py` 的循环触发。

## 实现

- `state.py`：工作目录状态。`STATE.env_workdir` 是 shell 的 cwd 和文件工具的根目录，`change_workdir()` 移动它并写入 `.agent_state.json`，重启后仍生效；`STATE.tools_workdir` 固定为工具包位置，不随 `cd` 变化。`resolve_env_path()` 负责把路径限制在 env workdir 内。
- `operations.py`：`run_bash()`、`read_file()`、`write_file()`、`edit_file()`、`glob_files()` 的实际执行，包含超时、危险命令拦截和路径逃逸检查。

`tools/` 只把工具名绑定到这些函数，不再持有工作目录或执行逻辑。
