# 人才需求分析报告

围绕**低空经济 / 无人机产业**的人才需求分析报告。Vue 单页前端 + Python 标准库后端 + 本地 MariaDB,以 BOSS 招聘数据(11580 条)为底盘,叠加权威文件做语义分析。

项目根:`E:\WorkSpace\workspace\人才需求分析报告`(**不是 git 仓库**)

---

## 1. 技术栈与端口

| 组件 | 版本/路径 | 端口 |
|---|---|---|
| MariaDB | `.localdb/mariadb-10.11.16-winx64/bin/mysqld.exe`,库 `lengjing` | **3307** |
| Python 后端 | `source/scripts/policy_content_server.py`,stdlib 无第三方依赖 | **8765** |
| Vite 前端 | `source/`,Vue 3 + TS | **5173** |
| team-mode MCP | codex CLI worker 编排 | 8786 / 8787 |

环境:Node 18+,Python 3.10+,Windows 11 + PowerShell + bash。

---

## 2. 启动

### 一键启动
```powershell
.\scripts\start.ps1
```

### 单独启动
```powershell
# 数据库(必须通过 junction 路径,mariadbd 有路径截断 bug)
powershell -NoProfile -ExecutionPolicy Bypass -File .localdb/start-mariadb-3307.ps1

# 后端 (port 8765)
python source/scripts/policy_content_server.py

# 前端 (port 5173)
cd source && npm run dev
```

### 主要入口
```
http://127.0.0.1:5173/                       首页
http://127.0.0.1:5173/talent-demand-report   报告主页
http://127.0.0.1:5173/admin/script-dashboard 脚本管理后台
http://127.0.0.1:8765/health                 后端健康
```

---

## 3. 数据架构

### 源表(只读)
- `lengjing.ylt_claw_jobs` — BOSS 抓取岗位,11580 条,**SELECT-only,严禁写**
- 筛选条件统一:`status=1 AND delete_time=0 AND source='boss'`

### 分析结果表(读写,JSON 列模式)
统一结构:`metric_key VARCHAR + metric_value JSON + updated_at DATETIME`,UPSERT 入库。

| 表名 | API | 章节 |
|---|---|---|
| `ylt_recruitment_painpoint` | `GET /api/recruitment-painpoint` | (四)1.企业招聘痛点 |
| `ylt_graduate_skill_gap` | `GET /api/graduate-skill-gap` | (四)2.毕业生能力短板 |
| `ylt_urgent_talent_types` | `GET /api/urgent-talent-types` | (四)3.急需紧缺人才类型 |
| `ylt_policy_content`(老) | `GET /api/policy-workflow/*` | 政策内容工作流 |

### 数据分析脚本(自动注册到 admin)
`source/scripts/policy_content_server.py` 顶部 `ADMIN_SCRIPT_REGISTRY` 列出所有可被后台管理的脚本:

```
policy_content_workflow            政策内容工作流
recruitment_painpoint_analysis     企业招聘痛点分析
graduate_skill_gap_analysis        毕业生能力短板分析
urgent_talent_types_analysis       急需紧缺人才类型分析
```

后台页面(`/admin/script-dashboard`)支持:看运行状态、手动触发、配置定时任务、查日志。

---

## 4. 报告章节渲染模式(关键约定)

每个新章节固定走三段式:

```
researcher (调研 PDF + BOSS + 联网)
   ↓ 产出 .plans/talent-demand-report/researcher/<topic>/findings.md
backend-dev (离线分析脚本 + 新表 + API)
   ↓ 产出 source/scripts/<topic>_analysis.py + 注册到 ADMIN_SCRIPT_REGISTRY + 后端重启
frontend-dev (Vue 渲染 + API 调用 + fallback 兜底)
   ↓ 改 source/src/app/views/drone_data_platform/talent_demand_report.vue
```

前端渲染统一参照 `enterprise-recruitment-pain` section 模板(`talent_demand_report.vue` line ~203):

- `interface XxxData / XxxViewData` + `fallbackXxx` 兜底常量(用真实测出来的数值,不写空)
- `normalizeXxxData()` 把 API 字段映射成视图字段,字段缺失时回落 fallback
- `loadXxx()` async loader + `onMounted` 里 invoke
- 模板里 `<section v-if="topic.id === 'xxx'"><article v-for="...">{{ title }}<p v-html="..."></p></article></section>`,关键数据用 `<strong>` 加粗

---

## 5. 团队协作 (team-mode)

### Team
`talent-demand-report`,5 个 codex worker + 1 个 lead(Claude Code 主对话):

| Worker | 职责 |
|---|---|
| researcher | 调研:PDF + BOSS DB + 联网,产 findings.md |
| backend-dev | Python 离线分析脚本 + DB 入库 + API |
| frontend-dev | Vue 渲染 + 可视化 |
| writer | 写作分析(待激活) |
| reviewer | 评审(待激活) |

### 通信规则(硬规则)
- **所有 worker 汇报必须 `@lead`**,不发其它 handle。`@user` 仅 Web UI 在线时可达,本项目张总不在 Web UI。
- **lead 是中转**:worker 完成/卡壳/提问 `@lead` → lead 把"<worker> 汇报:摘要 + 文件路径"贴回主对话给张总,**不读详情、不评点、不决策**。
- send_message 强制 mention,不能广播。

### Worker 拉起规程(必读)
codex CLI worker 是裸子进程,**不继承 Windows 系统代理**。必须在 `worker_add` 时显式注入代理 env:

```
1. 查 Clash Verge 当前端口(每次现查,不要假设固定):
   netstat -ano | grep LISTENING | grep -E ":78[0-9][0-9]|:1080"

2. 验证端口能转发:
   curl -s -x http://127.0.0.1:<PORT> --max-time 12 -o /dev/null -w "%{http_code}" https://chatgpt.com
   (返回 403 = 通,000 = 不通)

3. worker_add 时注入 env:
   HTTPS_PROXY=http://127.0.0.1:<PORT>
   HTTP_PROXY=http://127.0.0.1:<PORT>
   ALL_PROXY=http://127.0.0.1:<PORT>
   NO_PROXY=127.0.0.1,localhost
   PYTHONUTF8=1
   PYTHONIOENCODING=utf-8
```

或:Clash Verge 开 **TUN 模式**,则所有进程自动走代理,worker_add 可不带代理 env。

### 派单清单(每次派 worker 必带)
- DB 连接信息(路径/端口/账号)
- API 服务地址
- 改动范围**严格限定区域**(精确文件路径 + 行号),不允许整项目重写
- 硬规则提醒(见下方"已知坑")
- 完成后回报到 `@lead`

---

## 6. 已知坑 & 排障

| 现象 | 原因 | 处理 |
|---|---|---|
| 任何 `git` 命令报 `fatal: not a git repository` | 本项目根目录**不是 git 仓库** | 派 worker 时禁止 git 命令(status/diff/log 都不行);改前备份用 `cp` |
| worker 改中文文件反复 apply_patch 失败 / `os error 232` worker 死 | Windows GBK 下 apply_patch 中文锚点校验易乱码,反复失败写崩 stdio 管道 | 派任务时写明"同一处 apply_patch 失败 2 次就整文件 Write 重写,不要反复 patch" |
| worker `dead` + stderr 见 `os error 10054` / `failed to refresh available models` | 代理 env 没注入,codex 连不上 OpenAI 后端 | 见上方 §5 Worker 拉起规程,重新 worker_remove + worker_add |
| worker "完成了却没回报",看到 `completed turn without a routed team message` | codex BUG-8:路由失败 / 目标 handle 不 alive | 检查目标 handle 是否 alive;**先验证实际文件状态**,不要凭报错断定没干活 |
| worker 装着 sessionState=running 但实际崩溃 | sessionState 只反映进程在不在,**不等于网络通道还活** | agent error 就当死,worker_remove 再 worker_add |
| 后端改了 API 但前端 404 | 老 Python 进程在 8765 上没换 | `taskkill /PID <old>` 再 `python source/scripts/policy_content_server.py` |
| `test_region_projects_query.py` 失败 | 预先存在,与当前任务无关 | 派任务时写明"只跑 `py_compile` + 本任务相关验证,不跑全量 unittest,不修无关失败" |
| MariaDB 启动失败 | `mariadbd.exe` 路径截断 bug | 必须通过 `C:\tdr-mariadb` junction 启动,见 `.localdb/start-mariadb-3307.ps1` |

---

## 7. 目录结构

```
source/
  src/app/views/
    drone_data_platform/talent_demand_report.vue   报告主页(单文件巨型 Vue)
    admin/ScriptDashboard.vue                      脚本管理后台
  scripts/
    policy_content_server.py                       后端 HTTP 服务 (port 8765)
    recruitment_painpoint_analysis.py              企业招聘痛点离线分析
    graduate_skill_gap_analysis.py                 毕业生能力短板分析
    urgent_talent_types_analysis.py                急需紧缺人才类型分析
    run_policy_content_workflow.ps1                政策内容工作流入口
  package.json
dist/dist-talent-demand-report/                    构建产物
.localdb/                                          本地 MariaDB
.plans/talent-demand-report/                       team-mode 工作目录
  task_plan.md / team-snapshot.md
  <worker>/findings.md                             各 worker 调研/交付文档
_backup/                                           改前手动备份(请勿乱动)
document/                                          报告内容标准文档
docs/                                              项目补充文档
```

---

## 8. 失忆恢复

lead(Claude Code 主对话)被 compact 后糊涂:

1. Read `.plans/talent-demand-report/team-snapshot.md`(团队恢复缓存)
2. Read `CLAUDE.md`(协作硬规则)
3. Read 本 README

详细 wiki:`E:\WorkSpace\wiki\人才需求分析报告\`(分章节深度文档)

---

*最后更新:2026-05-23*
