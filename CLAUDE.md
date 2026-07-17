# 任何更改完成后，必须先完成对应验证，再汇报结果或执行上线。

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
- **硬规则:所有 worker 的一切汇报(完成 / 卡壳 / 提问 / 确认收到)必须 `@lead`,不得发其它 handle。** 派任务时每次都在消息里重申这条。
- worker 汇报路由 handle:**`@lead`** (lead 即 Claude Code 主对话,稳定 alive)
- 写法:`@lead 张总,xxx`(lead 会把这条转给张总)
- 合法 handle 一览:`@lead` / `@user` / `@backend-dev` / `@frontend-dev` / `@researcher` / `@reviewer` / `@writer`
- `@user` 仅在张总实际打开 Web UI 时 alive,**worker 不要发这个 handle**

## Lead 工作模式 (重要)
本项目 lead (Claude Code) **既派发也中转**:
- 张总下任务 → lead 转交给对应 worker (`send_message @worker`)
- worker 完成 / 卡壳 / 提问 → `send_message @lead`,lead 把消息**原文+文件路径**贴回主聊天给张总,**不读内容、不评审、不决策**
- 中转格式: lead 收到 worker 消息后,直接给张总:
  > **<worker> 汇报**:<worker 原文摘要 / 关键文件路径>
- lead 仅在张总明确指示时才读 worker 产出的具体内容

为什么 @lead 而不 @user:`@user` 路由依赖 Web UI 在线,本项目张总不在 Web UI 里。`@lead` = Claude Code 主对话,稳定可达。

## 文件结构
```
.plans/talent-demand-report/
  task_plan.md           — 主计划
  team-snapshot.md       — 团队恢复缓存
  <worker>/              — 各 worker 工作目录
    task_plan.md / findings.md / progress.md
```

## Worker 拉起规程 (重要 — 每次 worker_add 都按此走)

team-mode 的 worker 是 **codex CLI managed worker**(`codex app-server` 子进程),adapter 只有 `codex`/`claude-code`/`gemini-cli` 三种 CLI 形态,**没有 VSCode 插件 worker**。codex CLI 是裸子进程,**只继承 `worker_add` 时显式传入 `env` 的变量** —— 不读 Windows 系统代理、不借 IDE 网络通道。

### 为什么必须配代理
本机用 Clash Verge 科学上网。codex worker 要连 `wss://chatgpt.com/backend-api/codex/responses`。Clash 的"系统代理"模式只改 Windows 系统设置,codex 裸进程不读 → 不注入代理 env 就 `os error 10054`(连接被重置)→ worker 反复 `Reconnecting` → 被 watchdog 判 `dead`。这是 worker"一直掉线"的根因。

### 正确步骤(不要写死端口 — 每次现查)
1. **查 Clash 当前代理端口**(Verge 设置里可改,不要假设):
   - `netstat -ano | grep LISTENING | grep -E ":78[0-9][0-9]|:1080"` 找 Clash Verge 进程在听的端口(常见混合口 `7897`,经典 HTTP 口 `7890`,以实测为准)。
2. **验证该端口能转发**(确认代理+节点正常):
   - `curl -s -x http://127.0.0.1:<PORT> --max-time 12 -o /dev/null -w "%{http_code}" https://chatgpt.com` —— 返回 `403` 即通(403 是 Cloudflare 对裸 curl 的正常拦截,代表连接已到达)。`000` 才是不通。
   - 进一步可 `codex exec --skip-git-repo-check -c model="gpt-5.5" "reply PONG"`,带 `HTTPS_PROXY` 跑,返回 `PONG` 即 codex 通路 OK。
3. **拉 worker 时把代理注入 `env`**(端口用第 1 步查到的实际值):
   ```
   worker_add(team=..., name=..., adapter=codex, model=gpt-5.5, env={
     "HTTPS_PROXY": "http://127.0.0.1:<PORT>",
     "HTTP_PROXY":  "http://127.0.0.1:<PORT>",
     "ALL_PROXY":   "http://127.0.0.1:<PORT>",
     "NO_PROXY":    "127.0.0.1,localhost",
     "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"
   })
   ```
   `NO_PROXY` 保证 worker 访问本地 8765 后端 / team-mode MCP 不走代理。`PYTHONUTF8`/`PYTHONIOENCODING` 缓解 Windows GBK 下 Python 子进程中文乱码。
4. **替代方案**:张总在 Clash Verge 开 **TUN 模式**,则所有进程(含 CLI worker)自动走代理,`worker_add` 可不带代理 env。但不开 TUN 时,第 3 步的 env 注入是必须的。

### 排查口诀
- worker `dead` + stderr 见 `os error 10054` / `failed to connect to websocket` → 代理没注入或端口错 → 回到步骤 1。
- `codex exec` 能起 session、识别模型,但 `Reconnecting 2/5...5/5` → 同上,网络层问题,不是 codex 版本/config 问题。
- 端口不是固定的:Verge 改过设置端口会变,**每次按步骤 1 现查,不要套用历史端口**。

## Known Pitfalls
- **mention 路由限制**:team-mode 只认已注册 handle。`@张总` 会被拒绝路由。`@user` 依赖 Web UI 在线。本项目 **worker 一律 @lead**,lead 中转。
- **send_message 强制 mention**:不能发广播,必须 @ 至少一个 handle。
- **overwrite 被活进程锁住**:`worker_add on_existing=overwrite` 在 worker 进程还活着时会被拒(报 "Managed member already registered")。要换 onboarding 需先 `worker_remove`,但会丢失会话上下文。**实务做法**:派任务消息开头临时写"规则更新:...",worker 当场学习。
- **codex BUG-8 假象**:消息找不到合法 alive 接收方时,daemon 报 "completed turn without a routed team message",看起来像 worker 没回复,**实际是路由失败**。检查目标 handle 是否 alive。
- **codex config.toml duplicate key**:本机 `~/.codex/config.toml` 曾有手动添加的旧 `[mcp_servers."team-mode"]` (stdio) 与 agent-teams-mcp 自动管理的 (http) 同 key 冲突,导致 codex worker 起不来。已清理,只保留 managed 段。
- **worker 形态只有 CLI**:team-mode worker = codex CLI(`codex app-server`),不存在"VSCode 插件 worker"。worker 网络/环境只来自 `worker_add` 的 `env`。详见上方「Worker 拉起规程」。
- **worker 必须配代理**:codex CLI worker 不继承系统代理,不注入 `HTTPS_PROXY` 就连不上 OpenAI 后端 → `dead`。每次 `worker_add` 按「Worker 拉起规程」注入。
- **中文文件 apply_patch 失败 → 永远不要整文件重写**:Windows GBK 代码页下,codex 改含大量中文的文件(如 `policy_content_server.py`/`*.vue`)时 apply_patch 校验可能乱码失败(`Failed to find expected lines`)。**严禁用「整文件重写 / full rewrite」兜底**——重写风险更大(覆盖无关内容、丢格式、超长文件被截断),是用更糟的方案掩盖根因。正确做法:① 缩小 patch 范围、逐块小步改,锚点取唯一且不含易乱码字符的行;② apply_patch 反复失败先停手 @lead,而不是升级成重写。根因是 Windows 编码/中文锚点匹配问题,已通过 UTF-8 beta + `PYTHONUTF8/PYTHONIOENCODING` env 缓解(测试 A/B/C 全过);仍失败则报 lead 排查环境,不要绕。
- **worker 别碰无关失败**:`source/tests/test_region_projects_query.py` 有预先存在、与当前任务无关的失败用例。派任务时明确"只跑 `py_compile` + 本任务相关验证,不跑全量 unittest,不修无关测试",否则 worker 会卡死在那里走不到汇报。
- **项目非 git 仓库 → worker 禁跑 git**:本项目根目录不是 git 仓库。codex worker 若执行任何 `git` 命令(status/diff/log/add…)会报 `fatal: not a git repository`,使其 tool router 退出 1,触发 codex BUG:仍上报 TurnComplete 但 `send_message` 静默失败 → 表现成"worker 完成了却没回报"。派任务时必须写明"本项目不是 git 仓库,不要执行任何 git 命令,看文件用读文件工具;改前备份用文件复制不用 git"。worker 出现"无回报"先查 `.agent-teams/runtime/codex-stderr-*.log` 是否有 `not a git repository`。

## Lead 中转格式 (统一)
worker 通过 @lead 汇报后,lead 在主对话给张总:
```
**<worker> 汇报**: <worker 原文一段话摘要>
路径: <findings/output 文件路径>
```
不读详情、不评点,张总自己决定是否进文件细看。

## 失忆恢复
如果 compact 后 lead 糊涂,Read `.plans/talent-demand-report/team-snapshot.md`。
