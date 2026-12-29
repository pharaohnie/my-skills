---
disable-model-invocation: true
name: openviking-development
description: OpenViking 官方文档路由器（docs.openviking.ai 中文文档，113 页全量索引）。用于部署安装与配置 OpenViking、把 Claude Code / Codex / Cursor / pi / LangChain 等 Agent 接入、使用 OpenViking 上下文 API（原网关）与 SuperAgent、调用 SDK / HTTP / CLI / MCP、管理资源、会话、记忆、技能、快照、ACL 与多租户、排障与调优等任务；凡结论依赖 OpenViking 官方规范，即使用户未要求查文档，也使用本技能。
compatibility: 需要能够读取本技能的 references 文件，访问 docs.openviking.ai，并能提取页面正文（web-extract 技能）。
---

# OpenViking 开发

先用本地索引定位最具体的官方页面，再依据页面正文完成部署、接入、开发或排错。

## 文档边界

只把以下 OpenViking 中文文档树作为规范来源：

- 快速上手（产品概览、快速开始、CLI 入门、Web Studio）
- 概念与原理（架构与存储、可靠性与恢复、上下文模型、Viking URI、上下文提取、检索机制、多租户与访问控制、安全与隐私）
- 功能与能力（资源、记忆与会话、技能、实时上下文、规则（Beta）、文件系统、快照与版本管理、OVPack、语义检索与过滤、关键词/正则/路径搜索、上下文组装与召回调优、上下文编译、知识编译场景、团队经验编译、记忆整理、多模态内容理解、租户与 Peer 隔离、访问控制与知识共享、隐私脱敏、Prompt 与记忆 Schema 自定义）
- Agent 接入（接入引导、OpenViking Desktop、MCP 客户端、日志导入、插件开发、Claude Code / Codex / Cursor / TRAE / CodeBuddy / Qoder / Copilot / ZCode / Kimi Code / Antigravity / MiniMax Code / OpenCode / DeepSeek Harness、OpenClaw / Hermes / QwenPaw / pi / LangChain / 社区插件、VikingBot）
- OpenViking 上下文 API（原网关：原理、接入客户端与内置工具、Studio 管理、运维与排障、配置参考、管理接口）
- SuperAgent（安装与配置、聊天渠道、群聊行为与边界、记忆、定时器/会议纪要与邮件、运维、设计与实现）
- 部署与运维（自建部署、企业私有化部署、云服务接入、升级与迁移、身份认证、OAuth 2.1、加密与公网访问、向量后端、存储/缓存/队列、备份与恢复、监控、FAQ）
- 参考与配置（服务端配置、客户端配置、上下文 API 配置、ov CLI、openviking-server CLI、CLI 配置、HTTP API 与 SDK 约定、资源与 Watch / 内容 / 文件系统与 WebDAV / 检索 / 会话 / 记忆与 Agent 进化 / 技能 / MCP 与实时上下文 / 规则 / 快照 / OVPack 与 Assets / 管理 / ACL / 隐私 / 系统状态任务与可观测 / 上下文 API 管理 / Agent Runtime 与 VikingBot API）
- 关于（团队、研究论文、社区）

把用户项目中的代码、配置和运行结果作为待分析事实；从上述文档树取证接口行为、配置项含义和部署步骤。索引没有相关页面时，将问题标记为文档范围外，不用其他网站或记忆补齐规范。

## 路由

根据任务读取一份或多份索引，直到抵达最具体的 OpenViking 官方页面。索引的标题链接指向官方分支概览，列表中每个条目都是官方叶子页面。

| 任务分支 | 读取的索引 |
| --- | --- |
| 第一次接触 OpenViking、快速开始、装 CLI、Web Studio | [references/getting-started.md](references/getting-started.md) |
| 架构与存储、可靠性、上下文模型、Viking URI、提取、检索、多租户与安全隐私 | [references/concepts.md](references/concepts.md) |
| 功能能力：资源/记忆/技能/实时上下文/规则、文件系统、快照、OVPack、检索与组装、上下文编译、多模态理解、租户权限隐私、Prompt 自定义 | [references/develop.md](references/develop.md) |
| Claude Code / Codex / Cursor / pi / OpenClaw / LangChain 等接入、MCP 客户端、插件开发、日志导入、Desktop、VikingBot | [references/agents.md](references/agents.md) |
| OpenViking 上下文 API（原网关，地址前缀 `/context`）：原理、客户端接入、Studio 管理、运维排障、配置与管理接口 | [references/gateway.md](references/gateway.md) |
| SuperAgent：安装配置、聊天渠道、群聊、记忆、定时器与邮件、运维、设计与实现 | [references/superagent.md](references/superagent.md) |
| 部署升级、认证与 OAuth、加密公网、存储/备份/向量后端、可观测与 FAQ | [references/deploy.md](references/deploy.md) |
| 各接口的路径、方法、参数与返回结构（资源、内容、文件系统、检索、会话、记忆、技能、MCP 与实时上下文、规则、快照、OVPack 与 Assets、管理、ACL、隐私、系统状态任务与可观测、上下文 API 管理、Agent Runtime 与 VikingBot） | [references/api.md](references/api.md) |
| 服务端/客户端/上下文 API 配置字段、ov 与 openviking-server CLI 命令 | [references/reference.md](references/reference.md) |
| 关于我们 | [references/about.md](references/about.md) |

跨分支任务同时读取相关索引。例如，Agent 接入通常同时涉及接入索引与部署索引（需要服务端地址、认证方式与模型配置）；网关问题同时涉及网关索引与 API 索引的网关管理接口；私有化部署同时涉及部署索引的概念页面（存储、队列、加密）与配置字段。

已知精确名称时，先在 `references/` 中搜索命令名、配置字段、接口路径或报错关键词，再读取命中的分支上下文，确认所属分组和同名条目的区别。

索引未覆盖的页面用 <https://docs.openviking.ai/sitemap.xml> 核对；站点为 VitePress，路径不带 `.md` 后缀，中英文分别是 `/zh/` 与 `/en/`。

## 工作流

1. **界定任务。** 检查用户项目与问题描述，列出需要确认的接口路径、配置字段、命令、功能行为或部署步骤。完成标准：每个待确认点都已分配到上表中的文档分支。
2. **定位页面。** 从索引沿条目直达最具体的官方叶子页面；已知精确名称时先搜索定位，再读取命中的分支上下文。需要理解层级时一并保留分支概览页。完成标准：每个规范性问题都有对应官方页面，或已标记为文档范围外。
3. **读取原文。** 用 web-extract 的 `webclaw -f llm "<页面 URL>"` 提取正文，核对与任务有关的路径、参数、字段名、默认值、限制、鉴权方式和示例；索引只用于路由，不作为规范依据。单页 HTML 约 80 KB 且正文由 JS 前端呈现，不要用 `curl` 读整页 HTML 进上下文。完成标准：每个待确认点都有页面正文证据，或已标记为页面无法访问。
4. **完成任务。** 结合官方约束与用户项目实施配置、代码或定位故障；明确区分文档规定、项目事实推断和建议性实现。完成标准：每项改动或结论均注明依据类型，且未把推断表述为官方规定。
5. **核验结果。** 对照已读取页面复查路径前缀、方法、字段名大小写、鉴权头、配置键名和版本适用条件（Beta 功能尤其注意）；能运行服务或客户端时再验证实际行为。完成标准：回答或改动中的每项 OpenViking 规范结论都可追溯到已读取的官方页面。

## 输出

- 给出可执行的配置、命令、代码或明确的诊断结论，并链接实际使用的官方页面。
- 标明 OpenViking 版本、部署形态（本地 / 私有化 / 上下文 API）和接入的客户端类型等适用条件。
- 页面无法访问、功能标记为 Beta、或索引未覆盖目标能力时，说明缺口和未确认部分。
