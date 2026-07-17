# Lead 根据任务范围、风险和并行价值，决定自行执行或交给对应 worker。

# 人才需求分析报告 — 项目协作说明

## 团队
team-mode MCP 团队 `talent-demand-report`,5 个 codex worker:
- `researcher` — 调研
- `backend-dev` — 后端/数据脚本
- `frontend-dev` — 前端/可视化
- `writer` — 写作分析
- `reviewer` — 评审

## 用户身份与路由 handle
- 称呼:**张总**(显示称谓)
- worker 汇报路由 handle:**`@lead`** (lead 即 Claude Code 主对话,稳定 alive)
- 写法:`@lead 张总,xxx`(lead 会把这条转给张总)
- 合法 handle 一览:`@lead` / `@user` / `@backend-dev` / `@frontend-dev` / `@researcher` / `@reviewer` / `@writer`
- `@user` 仅在张总实际打开 Web UI 时 alive,**worker 不要发这个 handle**

## Lead 工作模式 (重要)
本项目 lead (Claude Code) **既派发也中转**:
- 张总下任务 → lead 根据实际情况自行执行，或转交给对应 worker (`send_message @worker`)
- worker 完成 / 卡壳 / 提问 → `send_message @lead`,lead 把消息**原文+文件路径**贴回主聊天给张总,**不读内容、不评审、不决策**
- **Lead 自身硬约束**:worker 任何完成、阶段进展、卡壳、提问、测试结果,只要通过 `@lead` 汇报,lead 必须及时转发给张总;这条是主控 lead 的中转规则,不是 worker 额外任务。
- **Lead 不得截留汇报**:不得只记在 inbox 或自行消化;除张总明确要求 lead 自行判断外,默认原文摘要 + 路径同步给张总。
- 中转格式: lead 收到 worker 消息后,直接给张总:
  > **<worker> 汇报**:<worker 原文摘要 / 关键文件路径>
- lead 仅在张总明确指示时才读 worker 产出的具体内容
- **上线/上传规则**:张总明确说"上线"、"上传"、"全量上线"或同义部署指令后,lead 根据任务风险和执行条件决定自行处理或委派;未收到明确部署指令前不得上线。

为什么 @lead 而不 @user:`@user` 路由依赖 Web UI 在线,本项目张总不在 Web UI 里。`@lead` = Claude Code 主对话,稳定可达。

## 文件结构
```
.plans/talent-demand-report/
  task_plan.md           — 主计划
  team-snapshot.md       — 团队恢复缓存
  <worker>/              — 各 worker 工作目录
    task_plan.md / findings.md / progress.md
```

## Known Pitfalls
- **mention 路由限制**:team-mode 只认已注册 handle。`@张总` 会被拒绝路由。`@user` 依赖 Web UI 在线。本项目 **worker 一律 @lead**,lead 中转。
- **send_message 强制 mention**:不能发广播,必须 @ 至少一个 handle。
- **overwrite 被活进程锁住**:`worker_add on_existing=overwrite` 在 worker 进程还活着时会被拒(报 "Managed member already registered")。要换 onboarding 需先 `worker_remove`,但会丢失会话上下文。**实务做法**:派任务消息开头临时写"规则更新:...",worker 当场学习。
- **codex BUG-8 假象**:消息找不到合法 alive 接收方时,daemon 报 "completed turn without a routed team message",看起来像 worker 没回复,**实际是路由失败**。检查目标 handle 是否 alive。
- **codex config.toml duplicate key**:本机 `~/.codex/config.toml` 曾有手动添加的旧 `[mcp_servers."team-mode"]` (stdio) 与 agent-teams-mcp 自动管理的 (http) 同 key 冲突,导致 codex worker 起不来。已清理,只保留 managed 段。

## Lead 中转格式 (统一)
worker 通过 @lead 汇报后,lead 在主对话给张总:
```
**<worker> 汇报**: <worker 原文一段话摘要>
路径: <findings/output 文件路径>
```
不读详情、不评点,张总自己决定是否进文件细看。

## 失忆恢复
如果 compact 后 lead 糊涂,Read `.plans/talent-demand-report/team-snapshot.md`。
