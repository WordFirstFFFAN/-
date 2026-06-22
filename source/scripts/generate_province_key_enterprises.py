#!/usr/bin/env python3
"""Generate fixed province-level key enterprise samples from the local enterprise table."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from subprocess import TimeoutExpired
from datetime import datetime
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_OUTPUT = SCRIPT_DIR / "data" / "province_key_enterprises.json"
DEFAULT_MYSQL_CANDIDATES = (
    PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
    PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
)
PROVINCES_31 = (
    "北京市",
    "天津市",
    "河北省",
    "山西省",
    "内蒙古自治区",
    "辽宁省",
    "吉林省",
    "黑龙江省",
    "上海市",
    "江苏省",
    "浙江省",
    "安徽省",
    "福建省",
    "江西省",
    "山东省",
    "河南省",
    "湖北省",
    "湖南省",
    "广东省",
    "广西壮族自治区",
    "海南省",
    "重庆市",
    "四川省",
    "贵州省",
    "云南省",
    "西藏自治区",
    "陕西省",
    "甘肃省",
    "青海省",
    "宁夏回族自治区",
    "新疆维吾尔自治区",
)
BUSINESS_RULES: tuple[dict[str, Any], ...] = (
    {
        "keywords": ("飞控", "控制系统", "自动驾驶", "导航", "北斗", "惯导", "航电"),
        "summary": "低空飞行器飞控导航、自动驾驶控制与航电系统支撑",
        "jobs": ("飞控算法工程师", "导航控制工程师", "嵌入式软件工程师", "系统测试工程师"),
        "weight": 95,
    },
    {
        "keywords": ("测绘", "遥感", "地理信息", "三维", "航测", "倾斜摄影", "空间信息"),
        "summary": "无人机航测遥感、地理信息采集、三维建模与数据处理服务",
        "jobs": ("航测遥感工程师", "GIS数据工程师", "三维建模工程师", "无人机航测员"),
        "weight": 90,
    },
    {
        "keywords": ("通用航空", "通航", "航空服务", "机场", "起降", "航空运营", "航务"),
        "summary": "通用航空运行、低空起降保障、航务调度与安全运行服务",
        "jobs": ("通航运行经理", "航务调度员", "适航合规工程师", "安全运行专员"),
        "weight": 88,
    },
    {
        "keywords": ("无人机应用", "低空应用", "飞行服务", "无人机作业", "低空作业", "行业应用"),
        "summary": "无人机行业应用、低空作业服务、项目交付与现场运维支撑",
        "jobs": ("无人机应用工程师", "低空飞行运营专员", "项目交付工程师", "现场运维工程师"),
        "weight": 86,
    },
    {
        "keywords": ("电力", "巡检", "管线", "输电", "变电", "能源运维"),
        "summary": "面向低空电力巡检场景的设备、数据采集与巡检系统支撑",
        "jobs": ("无人机巡检工程师", "电力巡检数据分析员", "现场运维工程师", "行业解决方案经理"),
        "weight": 82,
    },
    {
        "keywords": ("植保", "农业", "农林", "病虫害", "喷洒", "农机"),
        "summary": "农林植保无人机作业、农业低空应用与飞防服务支撑",
        "jobs": ("植保无人机飞手", "农业应用工程师", "飞防作业调度员", "售后技术支持"),
        "weight": 82,
    },
    {
        "keywords": ("应急", "消防", "救援", "安防", "监测", "安全防范"),
        "summary": "应急救援、消防安防和低空巡查场景的无人机应用服务支撑",
        "jobs": ("应急救援无人机操作员", "无人机巡检工程师", "数据分析工程师", "现场运维工程师"),
        "weight": 80,
    },
    {
        "keywords": ("通信", "5G", "物联网", "智联网", "雷达", "链路", "基站", "网络"),
        "summary": "低空通信链路、感知监测、导航通信和低空智联网设备支撑",
        "jobs": ("通信链路工程师", "低空智联网工程师", "嵌入式开发工程师", "硬件测试工程师"),
        "weight": 78,
    },
    {
        "keywords": ("软件", "人工智能", "AI", "视觉", "图像", "数据处理", "平台", "算法", "信息系统"),
        "summary": "低空作业数据处理、行业应用平台、视觉算法与系统运维服务支撑",
        "jobs": ("AI视觉工程师", "数据平台工程师", "后端开发工程师", "平台运维工程师"),
        "weight": 76,
    },
    {
        "keywords": ("电池", "电机", "动力", "电源", "储能", "新能源"),
        "summary": "无人机动力系统、电池电源、电机控制与低空装备能源支撑",
        "jobs": ("动力系统工程师", "电池测试工程师", "硬件研发工程师", "供应链质量工程师"),
        "weight": 74,
    },
    {
        "keywords": ("复合材料", "碳纤维", "玻璃纤维", "材料", "零部件", "传感器", "电子器件", "精密", "机械", "金属加工"),
        "summary": "无人机结构件、低空装备零部件、复合材料与精密制造支撑",
        "jobs": ("结构工艺工程师", "无人机装配调试员", "供应链质量工程师", "测试工程师"),
        "weight": 70,
    },
    {
        "keywords": ("物流", "运输", "配送", "仓储", "货运", "航空货运"),
        "summary": "低空物流运输、航线调度、末端配送和航空货运运营支撑",
        "jobs": ("低空物流运营经理", "航线规划工程师", "调度系统工程师", "无人机飞手"),
        "weight": 68,
    },
    {
        "keywords": ("培训", "教育", "职业技能", "考证", "实训"),
        "summary": "无人机操控培训、考证服务、低空实训课程与校企合作支撑",
        "jobs": ("无人机教员", "实训指导教师", "课程研发专员", "培训项目运营专员"),
        "weight": 64,
    },
    {
        "keywords": ("无人机", "无人飞行器", "无人驾驶航空器", "飞行器", "航空器", "通用飞机", "直升机"),
        "summary": "无人机及低空飞行器研发制造、系统集成与试飞测试服务",
        "jobs": ("无人机总体设计工程师", "飞控算法工程师", "结构设计工程师", "试飞测试工程师"),
        "weight": 72,
    },
)
CHAIN_FALLBACKS: dict[str, tuple[str, tuple[str, ...], int]] = {
    "上游": (
        "无人机结构件、核心零部件、材料和低空装备供应链支撑",
        ("结构工艺工程师", "无人机装配调试员", "供应链质量工程师"),
        45,
    ),
    "中游": (
        "低空装备研发制造、系统集成、测试验证和项目交付支撑",
        ("无人机系统工程师", "嵌入式软件工程师", "系统测试工程师"),
        48,
    ),
    "下游": (
        "低空运营服务、行业应用场景落地和无人机项目实施支撑",
        ("低空飞行运营专员", "无人机应用工程师", "项目交付工程师"),
        42,
    ),
}
DEFAULT_SUMMARY = "低空经济相关装备、数据服务和行业应用项目支撑"
DEFAULT_JOBS = ("低空业务产品经理", "无人机应用工程师", "项目交付工程师")
RELATED_TERMS = (
    "低空",
    "无人机",
    "无人飞行器",
    "无人驾驶航空器",
    "航空",
    "飞行",
    "巡检",
    "遥感",
    "测绘",
    "航测",
    "飞控",
    "导航",
    "通信",
    "结构件",
    "雷达",
    "载荷",
    "通航",
    "植保",
    "飞防",
)
BROAD_RELATED_TERMS = ("装备", "材料", "运营", "保障")
SPECIFIC_MATERIAL_TERMS = ("航空材料", "民用航空材料", "复合材料", "碳纤维", "结构件")
GENERIC_SCOPE_PREFIXES = (
    "一般项目：",
    "许可项目：",
    "项目：",
)
SCOPE_NOISE_PATTERNS = (
    r"依法须经批准的项目[^；。]*",
    r"经相关部门批准后方可开展经营活动[^；。]*",
    r"除依法须经批准的项目外[^；。]*",
    r"凭营业执照依法自主开展经营活动[^；。]*",
)
SUPPORT_RULES: tuple[dict[str, Any], ...] = (
    {
        "keywords": ("电力", "输电", "变电", "能源", "巡检"),
        "business": "电力设备与能源运维企业，支撑无人机输变电巡检、线路巡查和现场数据回传",
        "jobs": ("无人机巡检工程师", "电力数据分析员", "现场运维工程师", "行业解决方案经理"),
        "score": 58,
    },
    {
        "keywords": ("软件", "信息", "平台", "算法", "智能", "数据", "视觉", "人工智能"),
        "business": "软件算法与数据平台企业，支撑低空作业识别、任务调度和行业应用系统运维",
        "jobs": ("AI视觉工程师", "数据平台工程师", "调度平台后端工程师", "平台运维工程师"),
        "score": 56,
    },
    {
        "keywords": ("通信", "5G", "物联网", "网络", "链路", "基站", "导航", "北斗"),
        "business": "通信链路与导航网络企业，支撑低空飞行通信、定位导航和空地数据传输",
        "jobs": ("通信链路工程师", "导航定位工程师", "网络运维工程师", "硬件测试工程师"),
        "score": 55,
    },
    {
        "keywords": ("航空维修", "维修", "通用航空", "通航", "机场", "航务"),
        "business": "航空运行与维修保障企业，支撑通航飞行服务、航务调度和机务安全保障",
        "jobs": ("航务调度员", "机务维修工程师", "适航合规工程师", "安全运行专员"),
        "score": 54,
    },
    {
        "keywords": ("材料", "复合材料", "碳纤维", "玻璃纤维", "结构件", "零部件"),
        "business": "材料部件企业，支撑无人机机体结构件、复合材料部件和低空装备供应链",
        "jobs": ("结构工艺工程师", "材料测试工程师", "供应链质量工程师", "无人机装配调试员"),
        "score": 53,
    },
    {
        "keywords": ("精密", "机械", "电子", "器件", "制造", "设备", "仪器", "传感器"),
        "business": "精密制造与电子设备企业，支撑无人机传感器、任务载荷和低空装备装调测试",
        "jobs": ("精密制造工艺工程师", "任务载荷工程师", "硬件测试工程师", "装配调试员"),
        "score": 52,
    },
    {
        "keywords": ("物流", "运输", "配送", "仓储", "货运", "交通"),
        "business": "交通物流企业，支撑低空物流航线组织、末端配送试点和运输调度系统",
        "jobs": ("低空物流运营经理", "航线规划工程师", "调度系统工程师", "无人机飞手"),
        "score": 51,
    },
    {
        "keywords": ("农业", "农林", "植保", "农机", "喷洒", "病虫害"),
        "business": "农林服务企业，支撑植保无人机飞防作业、农情巡查和农业低空应用推广",
        "jobs": ("植保无人机飞手", "农业应用工程师", "飞防作业调度员", "售后技术支持"),
        "score": 50,
    },
)


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def sql_literal(value: Any) -> str:
    text = "" if value is None else str(value)
    return "_utf8mb4 0x" + text.encode("utf-8").hex().upper()


def resolve_mysql(explicit: str = "") -> Path:
    candidates = [Path(explicit)] if explicit else []
    env_mysql = os.getenv("SAMPLE_DB_MYSQL") or os.getenv("LENGJING_MYSQL")
    if env_mysql:
        candidates.append(Path(env_mysql))
    candidates.extend(DEFAULT_MYSQL_CANDIDATES)
    for candidate in candidates:
        if candidate and candidate.exists():
            return candidate.resolve()
    raise SystemExit("找不到 mysql.exe；请设置 SAMPLE_DB_MYSQL 或 LENGJING_MYSQL。")


def mysql_command(mysql: Path, args: argparse.Namespace) -> list[str]:
    return [
        str(mysql),
        "--protocol=tcp",
        f"--host={args.host}",
        f"--port={args.port}",
        f"--user={args.user}",
        f"--password={args.password}",
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
        args.database,
    ]


def run_sql(mysql: Path, args: argparse.Namespace, sql: str) -> str:
    try:
        completed = subprocess.run(
            mysql_command(mysql, args),
            input=sql.encode("utf-8"),
            capture_output=True,
            timeout=args.timeout,
            check=False,
        )
    except TimeoutExpired as exc:
        raise RuntimeError(f"MySQL query timed out after {args.timeout}s") from exc
    stdout = completed.stdout.decode("utf-8", errors="replace")
    stderr = completed.stderr.decode("utf-8", errors="replace")
    if completed.returncode != 0:
        raise RuntimeError(stderr.strip() or stdout.strip())
    return stdout


def parse_table(output: str) -> list[dict[str, str]]:
    lines = [line for line in output.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        values = line.split("\t")
        values.extend([""] * (len(headers) - len(values)))
        rows.append(dict(zip(headers, values, strict=False)))
    return rows


def reg_cap_score(value: str) -> float:
    text = (value or "").replace(",", "").strip()
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", text)
    if not match:
        return 0.0
    amount = float(match.group(1))
    if "万美元" in text or "美元" in text:
        amount *= 7.0
    if "亿" in text:
        amount *= 10000.0
    return amount


def clean_scope_fragment(fragment: str) -> str:
    text = re.sub(r"\s+", "", fragment or "")
    for prefix in GENERIC_SCOPE_PREFIXES:
        if text.startswith(prefix):
            text = text[len(prefix) :]
    for pattern in SCOPE_NOISE_PATTERNS:
        text = re.sub(pattern, "", text)
    text = re.sub(r"（[^）]{0,80}）", "", text)
    text = re.sub(r"\([^)]{0,80}\)", "", text)
    text = text.replace("（", "").replace("）", "").replace("(", "").replace(")", "")
    text = re.sub(r"^包括[:：]", "", text)
    text = text.strip("；;，,。、 ")
    return text


def relevant_scope_fragments(bus_scope: str, limit: int = 3) -> list[str]:
    parts = re.split(r"[；;。]\s*|(?<=服务)、|(?<=制造)、|(?<=销售)、", bus_scope or "")
    scored: list[tuple[int, int, str]] = []
    for index, raw in enumerate(parts):
        fragment = clean_scope_fragment(raw)
        if not fragment or len(fragment) < 3:
            continue
        strong_hits = sum(1 for term in RELATED_TERMS if term in fragment)
        broad_hits = sum(1 for term in BROAD_RELATED_TERMS if term in fragment)
        material_hit = any(term in fragment for term in SPECIFIC_MATERIAL_TERMS)
        hits = strong_hits + broad_hits
        if not hits:
            continue
        if not strong_hits and not material_hit:
            continue
        if re.search(r"校车运营|建筑装饰材料|金属材料销售|包装材料|装饰材料", fragment):
            continue
        if len(fragment) > 34:
            fragment = fragment[:34].rstrip("，,、") + "等"
        scored.append((-hits, index, fragment))
    result: list[str] = []
    for _, _, fragment in sorted(scored):
        if fragment not in result:
            result.append(fragment)
        if len(result) >= limit:
            break
    return result


def jobs_from_business_text(business: str, fallback_jobs: list[str]) -> list[str]:
    matches: list[dict[str, Any]] = []
    for rule in BUSINESS_RULES:
        hit_count = sum(1 for keyword in rule["keywords"] if keyword and keyword in business)
        if hit_count:
            matches.append({**rule, "hitCount": hit_count})
    if matches:
        best = sorted(matches, key=lambda item: (-int(item["weight"]), -int(item["hitCount"])))[0]
        return list(best["jobs"])[:4]
    return fallback_jobs[:4]


def support_profile(name: str, industry: str, bus_scope: str, chain: str) -> dict[str, Any] | None:
    text = f"{name}{industry}{bus_scope}{chain}"
    for rule in SUPPORT_RULES:
        if any(keyword in text for keyword in rule["keywords"]):
            return {
                "business": rule["business"],
                "jobs": list(rule["jobs"]),
                "score": int(rule["score"]),
                "matched": False,
            }
    chain_parts = [part for part in re.split(r"[、,，/ ]+", chain or "") if part]
    for part in chain_parts:
        if part in CHAIN_FALLBACKS:
            summary, jobs, score = CHAIN_FALLBACKS[part]
            return {"business": summary, "jobs": list(jobs), "score": score, "matched": False}
    return None


def low_altitude_profile(name: str, industry: str, bus_scope: str, chain: str) -> dict[str, Any]:
    name_text = re.sub(r"\s+", "", name or "")
    industry_text = re.sub(r"\s+", "", industry or "")
    scope_text = re.sub(r"\s+", "", bus_scope or "")
    text = f"{name_text}\n{industry_text}\n{scope_text}\n{chain}"
    fragments = relevant_scope_fragments(bus_scope)
    if fragments:
        base_profile = support_profile(name_text, industry_text, scope_text, chain) or {}
        fallback_jobs = list(base_profile.get("jobs") or DEFAULT_JOBS)
        business = "、".join(fragments)
        jobs = jobs_from_business_text(business, fallback_jobs)
        return {
            "business": business,
            "jobs": jobs[:4],
            "score": max(92, int(base_profile.get("score") or 0) + 40 + len(fragments) * 3),
            "matched": True,
        }
    if "低空" in name_text and re.search(r"物流|运输|交通|配送|货运", name_text + industry_text):
        return {
            "business": "低空物流航线组织、运输调度、末端配送和飞行保障服务",
            "jobs": ["低空物流运营经理", "航线规划工程师", "调度系统工程师", "无人机飞手"],
            "score": 116,
            "matched": True,
        }
    if "低空" in name_text and re.search(r"智能|数智|网信|科技|平台", name_text):
        return {
            "business": "低空数字平台、飞行任务调度、空地数据接入和应用系统运维",
            "jobs": ["低空平台产品经理", "调度平台后端工程师", "数据平台工程师", "系统运维工程师"],
            "score": 115,
            "matched": True,
        }
    if "低空" in name_text and re.search(r"产业|发展|综合|服务|运营|管理", name_text):
        return {
            "business": "低空场景项目运营、飞行服务组织、起降协同和综合保障",
            "jobs": ["低空运营经理", "航线规划工程师", "飞行安全管理员", "项目交付工程师"],
            "score": 118,
            "matched": True,
        }
    if re.search(r"交通运输|物流|配送|货运", name_text + industry_text):
        return {
            "business": "低空物流运输、交通场景巡检、航线调度与运输保障支撑",
            "jobs": ["低空物流运营经理", "航线规划工程师", "调度系统工程师", "无人机飞手"],
            "score": 112,
            "matched": True,
        }
    if re.search(r"激光|雷达|感知", name_text + industry_text):
        return {
            "business": "低空感知监测、激光雷达载荷、导航避障与数据采集支撑",
            "jobs": ["激光雷达算法工程师", "感知系统测试工程师", "硬件研发工程师", "数据采集工程师"],
            "score": 110,
            "matched": True,
        }
    if re.search(r"智能|云瞳|视觉|算法|数据", name_text):
        return {
            "business": "低空作业数据处理、智能识别算法、行业应用平台与运维支撑",
            "jobs": ["AI视觉工程师", "数据平台工程师", "算法工程师", "平台运维工程师"],
            "score": 106,
            "matched": True,
        }
    if re.search(r"特种装备|装备", name_text):
        return {
            "business": "无人机任务载荷、低空特种装备、现场装调与测试保障支撑",
            "jobs": ["任务载荷工程师", "无人机装配调试员", "系统测试工程师", "现场运维工程师"],
            "score": 104,
            "matched": True,
        }
    if re.search(r"航测|遥感|华遥|测绘", name_text + industry_text):
        return {
            "business": "无人机航测遥感、空间数据采集、三维建模与行业数据服务",
            "jobs": ["航测遥感工程师", "GIS数据工程师", "三维建模工程师", "无人机航测员"],
            "score": 108,
            "matched": True,
        }
    if re.search(r"通航|航空", name_text) and not re.search(r"制造|装备", name_text):
        return {
            "business": "通用航空运行、低空飞行服务、航务调度与安全保障支撑",
            "jobs": ["通航运行经理", "航务调度员", "适航合规工程师", "安全运行专员"],
            "score": 105,
            "matched": True,
        }
    matches: list[dict[str, Any]] = []
    for rule in BUSINESS_RULES:
        keywords = tuple(rule["keywords"])
        hit_count = sum(1 for keyword in keywords if keyword and keyword in text)
        if hit_count:
            matches.append({**rule, "hitCount": hit_count})
    if matches:
        best = sorted(matches, key=lambda item: (-int(item["weight"]), -int(item["hitCount"]), str(item["summary"])))[0]
        return {
            "business": best["summary"],
            "jobs": list(best["jobs"])[:4],
            "score": int(best["weight"]) + int(best["hitCount"]) * 3,
            "matched": True,
        }
    support = support_profile(name_text, industry_text, scope_text, chain)
    if support:
        return support
    if industry:
        support_industries = ("技术", "软件", "信息", "制造", "设备", "航空", "测绘", "运输", "农业", "电力", "材料", "机械", "电子")
        if any(token in industry for token in support_industries):
            return {"business": DEFAULT_SUMMARY, "jobs": list(DEFAULT_JOBS), "score": 30, "matched": False}
    return {"business": "", "jobs": [], "score": 0, "matched": False}


def short_business(name: str, industry: str, bus_scope: str, chain: str) -> str:
    return str(low_altitude_profile(name, industry, bus_scope, chain)["business"] or "未披露")


def infer_demand_jobs(name: str, industry: str, bus_scope: str, chain: str) -> list[str]:
    jobs = list(low_altitude_profile(name, industry, bus_scope, chain)["jobs"])
    if not jobs:
        jobs = list(DEFAULT_JOBS)
    deduped: list[str] = []
    for job in jobs:
        if job not in deduped:
            deduped.append(job)
    return deduped[:4] if len(deduped) >= 2 else (deduped + list(DEFAULT_JOBS))[:3]


def scale_text(reg_cap: str, comp_type: str, listed: str) -> str:
    parts: list[str] = []
    if reg_cap and reg_cap.upper() != "NULL":
        parts.append(f"注册资本{format_reg_cap(reg_cap)}")
    if comp_type and comp_type.upper() != "NULL":
        parts.append(comp_type)
    if listed == "是":
        parts.append("上市企业")
    return "；".join(parts) if parts else "未披露"


def format_reg_cap(reg_cap: str) -> str:
    text = (reg_cap or "").strip()
    if not text or text.upper() == "NULL":
        return text
    match = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)", text)
    if not match:
        return text
    raw_number = match.group(1)
    number_text = raw_number.replace(",", "")
    try:
        amount = float(number_text)
    except ValueError:
        return text
    if amount.is_integer():
        formatted = f"{int(amount):,}"
    else:
        formatted = f"{amount:,.4f}".rstrip("0").rstrip(".")
    return f"{text[:match.start()]}{formatted}{text[match.end():]}"


def chain_text(chain: str) -> str:
    text = (chain or "").strip()
    if not text or text.upper() == "NULL" or text == "[NULL]":
        return "未标注"
    return text


def query_rows(mysql: Path, args: argparse.Namespace) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for province in PROVINCES_31:
        sql = f"""
SELECT CompCd, CompNm, RegCap, CompType, Industry, Area, BusScop, Chain, LstFlg, ProvNm, CityNm
FROM resset_lecocompinduinfo
WHERE ProvNm = {sql_literal(province)}
  AND COALESCE(NULLIF(TRIM(CompNm), ''), '') <> ''
  AND COALESCE(NULLIF(TRIM(RegStatus), ''), '') NOT LIKE '%注销%'
  AND COALESCE(NULLIF(TRIM(RegStatus), ''), '') NOT LIKE '%吊销%'
ORDER BY
  CASE
    WHEN CONCAT_WS('', CompNm, Industry, BusScop, Chain) REGEXP '无人机|无人飞行器|无人驾驶航空器|低空|飞行器|飞控|航测|遥感|测绘|植保|巡检|通用航空|智联网' THEN 0
    WHEN CONCAT_WS('', Industry, BusScop, Chain) REGEXP '航空|电力|通信|导航|雷达|物联网|软件|人工智能|数据处理|平台|电池|电机|动力|复合材料|碳纤维|零部件|传感器|精密|机械|电子器件|物流|应急|消防|培训' THEN 1
    ELSE 2
  END,
  CHAR_LENGTH(COALESCE(Chain, '')) DESC,
  CHAR_LENGTH(COALESCE(BusScop, '')) DESC,
  CAST(RegCap AS DECIMAL(20, 4)) DESC,
  CASE WHEN LstFlg = '是' THEN 0 ELSE 1 END,
  CompNm ASC,
  CompCd ASC
LIMIT {int(args.candidate_limit)};
"""
        rows.extend(parse_table(run_sql(mysql, args, sql)))
    return rows


def row_score(row: dict[str, str]) -> tuple[Any, ...]:
    scope = row.get("BusScop", "")
    chain = row.get("Chain", "")
    listed_score = 1 if row.get("LstFlg") == "是" else 0
    chain_score = len([part for part in re.split(r"[、,，/ ]+", chain or "") if part])
    name = row.get("CompNm", "")
    industry = row.get("Industry", "")
    profile = low_altitude_profile(name, industry, scope, chain)
    return (
        -int(profile["score"]),
        -chain_score,
        -(len(scope or "")),
        -listed_score,
        -reg_cap_score(row.get("RegCap", "")),
        row.get("CompNm", ""),
        row.get("CompCd", ""),
    )


def build_payload(rows: list[dict[str, str]]) -> dict[str, Any]:
    by_province: dict[str, list[dict[str, str]]] = {province: [] for province in PROVINCES_31}
    for row in rows:
        province = (row.get("ProvNm") or "").strip()
        if province in by_province:
            by_province[province].append(row)

    regions: dict[str, Any] = {}
    for province in PROVINCES_31:
        candidates = [
            row for row in by_province.get(province, [])
            if int(low_altitude_profile(row.get("CompNm", ""), row.get("Industry", ""), row.get("BusScop", ""), row.get("Chain", ""))["score"]) > 0
        ]
        ranked_candidates = sorted(candidates, key=row_score)
        selected: list[dict[str, str]] = []
        summary_counts: dict[str, int] = {}
        for row in ranked_candidates:
            summary = str(low_altitude_profile(row.get("CompNm", ""), row.get("Industry", ""), row.get("BusScop", ""), row.get("Chain", ""))["business"])
            if summary_counts.get(summary, 0) >= 4:
                continue
            selected.append(row)
            summary_counts[summary] = summary_counts.get(summary, 0) + 1
            if len(selected) >= 20:
                break
        selected_ids = {row.get("CompCd", "") for row in selected}
        for row in ranked_candidates:
            if len(selected) >= 20:
                break
            if row.get("CompCd", "") in selected_ids:
                continue
            selected.append(row)
            selected_ids.add(row.get("CompCd", ""))
        output_rows = []
        for index, row in enumerate(selected, start=1):
            name = (row.get("CompNm") or "").strip()
            industry = (row.get("Industry") or "").strip()
            business = short_business(name, industry, row.get("BusScop", ""), row.get("Chain", ""))
            jobs = infer_demand_jobs(name, industry, row.get("BusScop", ""), row.get("Chain", ""))
            chain = chain_text(row.get("Chain", ""))
            output_rows.append(
                {
                    "index": index,
                    "序号": index,
                    "name": name,
                    "企业名称": name,
                    "business": business,
                    "主营业务": business,
                    "Chain": chain,
                    "chain": chain,
                    "企业所处产业链环节": chain,
                    "scale": chain,
                    "demandJobs": jobs,
                    "需求岗位": "、".join(jobs),
                    "source": {
                        "table": "lengjing.resset_lecocompinduinfo",
                        "compCd": row.get("CompCd", ""),
                        "province": province,
                        "city": row.get("CityNm", ""),
                        "area": row.get("Area", ""),
                        "industry": industry,
                        "chain": chain,
                        "listed": row.get("LstFlg", ""),
                    },
                }
            )
        regions[province] = {
            "province": province,
            "total": len(output_rows),
            "rows": output_rows,
        }

    return {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "sourceTable": "lengjing.resset_lecocompinduinfo",
        "selectionRule": "province-only; deterministic order by low-altitude relevance score, chain coverage, business scope length, listed flag, registered capital, company name, CompCd; business-summary diversity capped before fill",
        "demandJobRule": "offline low-altitude business summary rules; jobs are derived from the rewritten UAV/low-altitude business summary and persisted in JSON; API does not call a model at runtime",
        "provinceCount": len(regions),
        "rowsPerProvince": 20,
        "regions": regions,
    }


def parse_args() -> argparse.Namespace:
    load_env(PROJECT_ROOT / ".env")
    load_env(PROJECT_ROOT / "source" / ".env")
    parser = argparse.ArgumentParser(description="Generate province key enterprise JSON.")
    parser.add_argument("--host", default=os.getenv("SAMPLE_DB_HOST") or os.getenv("LENGJING_DB_HOST") or "127.0.0.1")
    parser.add_argument("--port", default=os.getenv("SAMPLE_DB_PORT") or os.getenv("LENGJING_DB_PORT") or "3307")
    parser.add_argument("--user", default=os.getenv("SAMPLE_DB_USER") or os.getenv("LENGJING_DB_USER") or "root")
    parser.add_argument("--password", default=os.getenv("SAMPLE_DB_PASSWORD") or os.getenv("LENGJING_DB_PASSWORD") or "root")
    parser.add_argument("--database", default="lengjing")
    parser.add_argument("--mysql", default="")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--candidate-limit", type=int, default=120)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    mysql = resolve_mysql(args.mysql)
    rows = query_rows(mysql, args)
    payload = build_payload(rows)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    totals = {province: region["total"] for province, region in payload["regions"].items()}
    print(json.dumps({"ok": True, "output": str(output), "provinceCount": payload["provinceCount"], "totals": totals}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
