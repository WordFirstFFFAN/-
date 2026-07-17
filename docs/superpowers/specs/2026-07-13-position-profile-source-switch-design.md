# 岗位能力数据源切换设计

## 背景

人才需求分析报告当前从 `lengjing.ylt_claw_position_capability_descriptions` 读取岗位职责、知识、技能、素养和证书信息。线上 `lengjing.ylt_claw_positions` 已具备同一组能力字段，可作为岗位树与能力描述的统一运行时数据源。

本次将报告运行时的数据源直接切换到 `lengjing.ylt_claw_positions`。旧表不删除、不改写，保留为只读回滚备份。

## 目标

- 所有岗位能力运行时查询改读 `ylt_claw_positions`。
- 只返回有效三级岗位：`level = 3` 且 `COALESCE(delete_time, 0) = 0`。
- 保持现有 API 字段、前端数据结构和快照结构不变。
- API 中的数据源元信息改为 `ylt_claw_positions`。
- 先在本地数据库完成同步和验证，未取得明确授权前不写线上库、不部署。

## 已确认的数据条件

- 线上有效三级岗位共 98 条。
- 98 条有效三级岗位均具备岗位能力数据。
- `嵌入式软件工程师` 的 `position_title` 与 `job_duty_short` 为空，但同一行的 `title` 与 `job_duty_points[0]` 完整；运行时分别使用这两个字段回退，不读取旧表。
- 有效三级岗位中 `id = position_id`，可保持现有 ID 语义。
- `ylt_claw_positions` 同时包含一级、二级岗位，因此不能仅替换表名，所有能力查询必须添加级别和删除状态过滤。

## 实现方案

### 数据库访问

将运行时表常量改为 `ylt_claw_positions`，并集中定义有效岗位过滤条件。以下查询入口统一应用过滤：

- 按岗位 ID 批量读取能力信息。
- 读取全部岗位能力信息。
- 按岗位名称匹配能力信息。
- 根据岗位选择读取能力信息。
- 岗位能力列表 API。

查询条件固定为：

```sql
level = 3
AND COALESCE(delete_time, 0) = 0
```

查询必须显式选择岗位能力 API 所需字段，不使用 `SELECT *`。新表还包含带物理换行的旧版技能文本字段，在 MySQL `--raw` 批处理输出中会破坏按行解析；显式字段列表同时减少传输量并隔离该兼容问题。

现有返回转换逻辑继续使用 `position_id`、`position_title`、`position_type` 及能力字段，不改变调用方契约。为覆盖新表内的字段归并缺口，转换时使用以下同表回退：

- `position_id` 为空时使用 `id`。
- `position_title` 为空时使用 `title`。
- `position_type` 为空时使用 `type`。
- `job_duty_short` 为空时使用 `job_duty_points[0]`。

### 本地数据同步

1. 备份本地 `lengjing.ylt_claw_positions`，备份文件带时间戳。
2. 使用线上只读连接导出 `ylt_claw_positions` 的表结构和数据。
3. 将导出结果导入本地 MariaDB `127.0.0.1:3307`。
4. 校验本地有效三级岗位数量、能力字段完整性及抽样内容。
5. 不同步、不删除本地旧能力表。

### 兼容性

- `/api/position-capability-profiles` 的响应数据结构保持不变。
- 报告任务、报告快照和前端继续消费既有字段名。
- `positionProfileTable`、`profileTable` 等元信息值改为 `ylt_claw_positions`。
- 不增加双读、视图或旧表兜底，避免线上实际来源不明确。

## 验证标准

- 单元测试证明所有能力查询都包含三级岗位和未删除过滤。
- 本地 API 返回 98 个有效岗位能力档案，不混入一级、二级或已删除岗位。
- 已知岗位按 ID、名称和选择条件均能读取完整职责、知识、技能、素养及证书字段。
- 本地报告快照能够写入并回读岗位能力数据，来源元信息为 `ylt_claw_positions`。
- 前端构建通过，现有 API 消费代码无需字段迁移。

## 部署与回滚

部署前再次只读校验线上表结构和有效三级岗位数量。部署仅更新应用代码，不执行线上数据库写入。

如需回滚，只需将运行时表常量及查询恢复为旧表版本并重新部署。`ylt_claw_position_capability_descriptions` 在整个过程中保持原样，因此不需要数据恢复操作。

## 非目标

- 不删除或重命名旧能力表。
- 不修改岗位树内容或能力描述内容。
- 不调整 API 返回字段和前端展示逻辑。
- 不在本次改动中引入多租户岗位能力表结构。
