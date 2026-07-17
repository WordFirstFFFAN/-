import csv
import json
import re
from datetime import datetime
from pathlib import Path

import pymysql


ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
GEN = ROOT / "source" / "generated"
GEN.mkdir(parents=True, exist_ok=True)


def load_env(path):
    data = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip()
    return data


def clean_company(name):
    name = re.sub(r"\s+", "", name or "")
    return name[:18] if name else "用人单位"


def normalize_degree(value):
    value = (value or "").strip()
    if not value or value in {"学历不限", "不限"}:
        return "学历不限"
    return value if value.endswith("学历") else f"{value}及以上学历"


def normalize_exp(value):
    value = (value or "").strip()
    if not value or value in {"经验不限", "不限"}:
        return "经验不限"
    return f"具备{value}相关经验"


SCENES = {
    "农业植保飞手": ("农林植保作业", "航线规划、药剂或肥料喷洒参数设置、地块作业质量核验", "植保无人机操作、农情判断和现场安全管控"),
    "无人机教员": ("无人机教学培训", "理论授课、实操带飞、学员考核和训练安全管理", "航空法规、飞行原理、主流机型操作和教学表达"),
    "通用巡检飞手": ("通用巡检与外业飞行", "飞行任务执行、现场勘查、设备检查和作业数据回传", "无人机操控、巡检流程、风险识别和应急处置"),
    "通用无人机飞手": ("通用飞行作业", "飞行任务执行、现场勘查、设备检查和作业数据回传", "无人机操控、任务航线执行、风险识别和应急处置"),
    "物流配送飞手": ("低空物流配送", "配送航线执行、货物装载检查、起降点协同和异常回传", "无人机操控、物流交付流程和飞行安全规范"),
    "总体设计工程师": ("无人机总体设计", "整机方案论证、系统指标分解、跨专业接口协调和技术文档输出", "总体设计、系统集成、飞行性能评估和工程协同"),
    "飞控算法工程师": ("飞控算法研发", "控制律设计、仿真验证、飞行数据分析和算法迭代", "自动控制、飞行动力学、仿真工具和代码实现"),
    "售前与解决方案": ("低空场景解决方案", "客户需求调研、技术方案编制、演示验证和项目落地支持", "无人机应用场景、方案表达、技术沟通和项目协同"),
    "城市安防飞手": ("城市安防巡查", "安防巡逻飞行、目标观察、现场联动和风险信息回传", "无人机操控、安防巡查流程和应急处置"),
    "无人机维修工程师": ("无人机维修维护", "故障诊断、部件更换、调试测试和维修记录归档", "无人机结构、电气系统、常见故障排查和安全规范"),
    "穿越机/FPV飞手": ("FPV飞行与文旅展示", "穿越机飞行、活动现场配合、设备调试和素材采集", "FPV操控、航拍构图、现场安全和设备维护"),
    "结构设计工程师": ("无人机结构设计", "结构方案设计、三维建模、强度校核和样机试制跟进", "结构设计、材料工艺、CAD/CAE工具和工程验证"),
    "航拍飞手": ("航拍与影像采集", "航拍任务执行、航线设计、素材采集和现场安全管控", "无人机操控、镜头语言、影像采集和设备维护"),
    "航测飞手": ("无人机航测作业", "航测航线规划、像控配合、外业采集和数据交接", "无人机操控、测绘流程、航测数据质量控制"),
}


def first_title(value):
    return (value or "").split(" / ")[0].strip()


def make_requirements(row):
    l3_title = first_title(row.get("l3_titles")) or row.get("title") or "低空相关岗位"
    title = (row.get("title") or l3_title).strip()
    company = clean_company(row.get("company"))
    degree = normalize_degree(row.get("qualification"))
    exp = normalize_exp(row.get("experience"))
    scene, duty_focus, ability = SCENES.get(
        l3_title,
        ("低空经济相关业务", "任务执行、资料整理、客户沟通和现场问题处理", "无人机行业基础知识、岗位执行能力和安全规范"),
    )
    return (
        f"岗位职责：1. 围绕{company}{scene}业务，承担{title}岗位相关任务，按项目计划完成日常执行与交付；"
        f"2. 负责{duty_focus}，确保作业过程可追踪、结果可复核；"
        f"3. 配合团队完成设备检查、数据整理、客户沟通及异常情况上报，持续优化作业效率和服务质量。"
        f" 任职要求：1. {degree}，{exp}，熟悉{ability}；"
        f"2. 具备良好的安全意识、责任心和现场沟通能力，能适应低空经济项目的外业、测试或交付节奏；"
        f"3. 持有无人机操控、维修、测绘、培训等相关证书或有同类项目经验者优先。"
    )


def sql_quote(value):
    return "'" + (value or "").replace("\\", "\\\\").replace("'", "''") + "'"


def fetch_rows(conn, ids=None):
    base_sql = """
SELECT
  j.id,
  COALESCE(j.company,'') AS company,
  COALESCE(j.title,'') AS title,
  COALESCE(j.salary_raw,'') AS salary_raw,
  COALESCE(j.qualification,'') AS qualification,
  COALESCE(j.experience,'') AS experience,
  COALESCE(GROUP_CONCAT(DISTINCT p1.title ORDER BY p1.id SEPARATOR ' / '),'') AS l1_titles,
  COALESCE(GROUP_CONCAT(DISTINCT p2.title ORDER BY p2.id SEPARATOR ' / '),'') AS l2_titles,
  COALESCE(GROUP_CONCAT(DISTINCT p3.title ORDER BY p3.id SEPARATOR ' / '),'') AS l3_titles
FROM ylt_claw_jobs j
JOIN ylt_claw_job_position_relation rel ON rel.job_id=j.id
LEFT JOIN ylt_claw_positions p1 ON p1.id=rel.l1_position_id
LEFT JOIN ylt_claw_positions p2 ON p2.id=rel.l2_position_id
LEFT JOIN ylt_claw_positions p3 ON p3.id=rel.l3_position_id
WHERE j.status=1
  AND j.delete_time=0
  AND rel.match_confidence>0
"""
    params = []
    if ids:
        placeholders = ",".join(["%s"] * len(ids))
        base_sql += f"  AND j.id IN ({placeholders})\n"
        params.extend(ids)
    else:
        base_sql += "  AND COALESCE(NULLIF(TRIM(j.job_requirements),''), NULLIF(TRIM(j.description),'')) IS NULL\n"
    base_sql += "GROUP BY j.id,j.company,j.title,j.salary_raw,j.qualification,j.experience ORDER BY j.id"
    with conn.cursor(pymysql.cursors.DictCursor) as cur:
        cur.execute(base_sql, params)
        return list(cur.fetchall())


def count_remaining(conn):
    sql = """
SELECT COUNT(DISTINCT j.id) AS c
FROM ylt_claw_jobs j
JOIN ylt_claw_job_position_relation rel ON rel.job_id=j.id
WHERE j.status=1
  AND j.delete_time=0
  AND rel.match_confidence>0
  AND COALESCE(NULLIF(TRIM(j.job_requirements),''), NULLIF(TRIM(j.description),'')) IS NULL
"""
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def sample_rows(conn, ids):
    with conn.cursor(pymysql.cursors.DictCursor) as cur:
        placeholders = ",".join(["%s"] * len(ids[:10]))
        cur.execute(
            f"""
SELECT id, company, title, qualification, experience, LEFT(job_requirements, 180) AS excerpt
FROM ylt_claw_jobs
WHERE id IN ({placeholders})
ORDER BY id
""",
            ids[:10],
        )
        return list(cur.fetchall())


def main():
    env = load_env(ENV)
    conn = pymysql.connect(
        host=env["LENGJING_DB_HOST"],
        port=int(env["LENGJING_DB_PORT"]),
        user=env["LENGJING_DB_USER"],
        password=env["LENGJING_DB_PASSWORD"],
        database="lengjing",
        charset="utf8mb4",
        autocommit=False,
    )
    try:
        latest_json = max(GEN.glob("empty_job_duty_backfill_*.json"), key=lambda p: p.stat().st_mtime, default=None)
        ids = None
        if latest_json:
            try:
                old_records = json.loads(latest_json.read_text(encoding="utf-8"))
                if old_records:
                    ids = [int(row["id"]) for row in old_records]
            except Exception:
                ids = None

        rows = fetch_rows(conn, ids=ids)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = GEN / f"empty_job_duty_backfill_{timestamp}.json"
        sql_path = GEN / f"empty_job_duty_backfill_{timestamp}.sql"

        records = []
        updates = []
        update_payload = []
        for row in rows:
            generated = make_requirements(row)
            record = dict(row)
            record["generated_job_requirements"] = generated
            records.append(record)
            updates.append(
                "UPDATE ylt_claw_jobs SET job_requirements = {text}, update_time = UNIX_TIMESTAMP() "
                "WHERE id = {jid} AND status=1 AND delete_time=0;".format(
                    text=sql_quote(generated),
                    jid=int(row["id"]),
                )
            )
            update_payload.append((generated, int(row["id"])))

        json_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        sql_path.write_text(
            "-- Correct UTF-8 backfill for low-altitude job requirements\n"
            f"-- Generated: {timestamp}\n"
            f"-- Rows: {len(records)}\n"
            "SET NAMES utf8mb4;\nSTART TRANSACTION;\n"
            + "\n".join(updates)
            + "\nCOMMIT;\n",
            encoding="utf-8",
        )

        with conn.cursor() as cur:
            affected = 0
            for text, job_id in update_payload:
                affected += cur.execute(
                    """
UPDATE ylt_claw_jobs
SET job_requirements=%s, update_time=UNIX_TIMESTAMP()
WHERE id=%s AND status=1 AND delete_time=0
""",
                    (text, job_id),
                )
        conn.commit()

        remaining = count_remaining(conn)
        ids = [int(row["id"]) for row in records]
        samples = sample_rows(conn, ids)
        print(json_path)
        print(sql_path)
        print(f"rows={len(records)}")
        print(f"affected={affected}")
        print(f"remaining={remaining}")
        for row in samples:
            print(f"{row['id']}\t{row['title']}\t{row['excerpt']}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
