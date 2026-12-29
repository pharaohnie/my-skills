# [Reference](https://docs.pi.dev/latest/cli)

- [CLI](https://docs.pi.dev/latest/cli) — 全部命令行参数：调用与输出、模型、会话、工具（含 codemode 开关）、资源、提示词与进程、包命令
- [Codemode](https://docs.pi.dev/latest/codemode) — codemode 脚本：可用 globals、调用工具、存值、分类与图像模型、限制
- [Slash Commands](https://docs.pi.dev/latest/slash-commands) — 全部斜杠命令：模型与设置、会话与上下文、导出分享、运行时与项目、资源新增的命令
- [Settings](https://docs.pi.dev/latest/settings) — settings.json 全量字段：模型与 thinking、交互、工具、会话与上下文（compaction、分支摘要）、终端显示、网络重试、shell、资源
- [Environment Variables](https://docs.pi.dev/latest/environment-variables) — 环境变量：进程标记、shell 工具会话环境（含自定义 shell 工具）、pi 进程配置
- [Keybindings](https://docs.pi.dev/latest/keybindings) — 键位指派与键语法，按动作分组：TUI、应用、会话、模型与 thinking、显示与消息队列、树导航、scoped models 选择器
- [Providers](https://docs.pi.dev/latest/providers) — 各供应商认证方式：交互登录、环境变量 API key、命令加载 key、供应商专属配置（Bedrock、Vertex、Azure、Cloudflare 等）
- [Session File Format](https://docs.pi.dev/latest/session-format) — 会话文件位置与版本、entry 结构（SessionHeader、SessionMessageEntry、ModelChangeEntry 等）
- [Compaction and Branch Summaries](https://docs.pi.dev/latest/compaction) — 压缩触发时机与算法（溢出恢复顺序、切分点规则、CompactionEntry）与分支摘要
- [JSON Event Stream](https://docs.pi.dev/latest/json) — JSON 模式：帧与进程 IO、事件序列（agent/turn、消息流重建、工具执行、队列状态、压缩、重试）
- [RPC Protocol](https://docs.pi.dev/latest/rpc) — RPC 模式：启动、协议记录与命令/响应关联、帧格式、运行生命周期、错误、最小客户端
- [RPC Commands](https://docs.pi.dev/latest/rpc-commands) — RPC 命令全表：prompting（prompt/steer/follow_up/abort 等）、状态查询等
- [RPC Extension UI](https://docs.pi.dev/latest/rpc-extension-ui) — RPC 模式下扩展 UI 请求（select/confirm/input/editor/notify/setStatus/setWidget/setTitle）与限制
- [Message Types](https://docs.pi.dev/latest/message-types) — 消息与内容块类型：Text/Image/Thinking/ToolCall、usage、System/User/Assistant 消息结构
