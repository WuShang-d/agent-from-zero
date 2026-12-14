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
- `context.py`：上下文的**免费压缩层**——不花 API 调用，所以每轮都跑。

  - `tool_result_budget()`（L3）：统计最后一条消息里所有 `tool_result` 的总字符数，超过 `TOOL_RESULT_BUDGET_BYTES`（200000）就按大小从大到小落盘到 `.task_outputs/tool-results/<tool_use_id>.txt`，上下文里只留 `<persisted-output>` 标记加前 `PREVIEW_CHARS`（2000）字符预览。路径相对 env workdir，模型可以用 `read_file` 读回全文。已经落盘的块会跳过，重复运行不会产生副本。
  - `snip_compact()`（L1）：消息数超过 `MAX_MESSAGES`（50）时保留头部 `HEAD_MESSAGES`（3）条和尾部，中间换成一条 `[snipped N messages ...]` 占位。切口处不会把 `assistant(tool_use)` 和应答它的 `user(tool_result)` 拆开，代价是最终条数可能比预算多一两条。
  - `micro_compact()`（L2）：只保留最近 `KEEP_RECENT_TOOL_RESULTS`（3）条 `tool_result` 的完整内容，更早且超过 120 字符的换成 `[Earlier tool result compacted. Re-run if needed.]`。
  - `preprocess_context()`：三层的固定顺序，**不可调换**——`tool_result_budget` → `snip_compact` → `micro_compact`。budget 必须在 micro 之前，因为 micro 会把旧的大结果变成一行占位符，之后再落盘就只剩占位符了。
  - `estimate_token_count()`：`字符数 // 4 + 4 × 消息数`，免费且方向性准确，只用来判断是否触发 LLM 摘要。
  - `write_transcript()`：把完整对话按 JSONL 写入 `.transcripts/`，摘要之外的原始记录仍然可查。

  这一层不依赖 `agent/`。需要模型调用的 L4 摘要放在 `agent/compact.py`。

`tools/` 只把工具名绑定到这些函数，不再持有工作目录或执行逻辑。
