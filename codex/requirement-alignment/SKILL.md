---
name: requirement-alignment
description: >-
  Align product requirements and scope before implementation through read-only
  inspection and focused questions. Use for “对齐需求”, “对齐口径”, “先问清楚再改”,
  “只问功能或 UI 问题”, or unresolved choices about historical data, merged rules,
  defaults, automation, UI copy, cross-view behavior or user roles. Skip routine
  fixes and behavior-preserving refactors unless alignment is explicitly requested.
---

# 需求口径对齐

先查清现状，再和用户确定功能规则、界面、文案和操作结果。对齐期间只读，禁止新建、修改或删除项目文件，避免会写入缓存、生成文件或改变外部状态的操作。

## 查清现状

遵循项目适用的 AGENTS.md。用只读搜索和文件查看工具检查相关源码、配置、文档、脚本与测试，沿用户操作路径核对以下内容。

- 列表、卡片、图表、搜索、筛选、弹窗、明细、导出及通知分别展示什么。
- 如何分组、计算、排序及告警，什么操作会自动建项或触发提醒。
- 历史记录如何处理，默认值、冲突优先级和兜底规则是什么。
- 哪些同级对象、共享入口或其他角色会受影响。

区分代码能证明的行为和实际线上状态。没有项目或证据不足时说明未知范围，先利用用户已有材料，必要时只索取缺少的信息。

## 只问影响用户结果的问题

按需查阅[六维检查清单与问题示例](references/question-checklist.md)。排除已知事实、用户已决定的事项和纯技术选择。表结构、迁移方案、接口拆分与状态管理由 Codex 负责。例如，询问历史报表是否按新规则合并，避免要求用户选择数据迁移方式。

先用两到四行概括相关现状和取舍，不贴代码或内部标识。首轮优先问影响范围最大的决定，通常三到六题，有几项就问几项，无分歧直接整理清单。

- 当前会话提供 request_user_input_async 或 request_user_input 时，使用可用工具并遵守其题数限制。否则在对话回复中用编号问题和简短选项提问。
- 每题只问一个决定。选项互斥，推荐项置顶并标注“推荐”，简述依据。需要精确文案时允许自由回答。预选项和未回复均不代表确认。
- 等待回答期间只做不依赖答案的只读核查。收到回答后检查字面名称、辅助信息、同级对象、跨视图一致性和例外。有实质歧义时每轮追问一到两项，直到收口。
- 必须由用户现场核实的事实单列为“待用户确认阻塞项”，说明影响哪个决定，不猜测结论。

## 总结并等待确认

参考[最终清单模板](references/question-checklist.md)，只保留适用条目。用产品语言列明改什么、哪些保持不变、历史与未来规则、各界面的精确文案及操作结果。仍有阻塞项时标为草案，分别列出已确定和待核实内容。

提交清单后停下，等用户确认或明确要求转入规划或实施。仅要求对齐时不自行改代码。用户已经明确批准同一份清单并要求执行时，直接按批准范围继续，无需重复确认。
