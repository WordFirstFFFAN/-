#!/usr/bin/env python3
"""Local HTTP service for live macro-background policy generation.

Run this service beside the Vite preview/dev server. The browser calls this
service on page load; the service keeps the API key server-side, calls the
model, removes dead-link rows, and returns clean policy tables as JSON.
"""

from __future__ import annotations

import argparse
import gzip
import html
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote_plus, urlparse
from urllib.request import ProxyHandler, Request, build_opener, urlopen

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from report_snapshot_codec import (  # noqa: E402
    ReportSnapshotError,
    decode_report_snapshot,
    encode_report_snapshot,
)
from policy_content_workflow import (  # noqa: E402
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_POLICY_STORE,
    DEFAULT_PROMPT_PATH,
    POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT,
    POLICY_STORE_ROWS_PER_CATEGORY_LIMIT,
    call_openai_compatible_chat,
    canonical_search_url,
    extract_page_title,
    extract_publish_date,
    fetch_url_text,
    normalize_policy_store_payload,
    policy_date_score,
    read_text,
    run_policy_generation,
    strip_html_tags,
    strip_nav_noise,
    strip_policy_summary_noise,
)
from region_profile_query import (  # noqa: E402
    all_provinces_summary as region_profile_province_summaries,
    city_detail as region_profile_city_detail,
    city_rows as region_profile_city_rows,
    load_match as load_region_profile_match,
    normalize_city as normalize_region_profile_city,
    province_detail as region_profile_province_detail,
)

from region_projects_query import (  # noqa: E402
    CHINA_PROVINCES,
    DbConfig as RegionDbConfig,
    city_options as region_city_options,
    decode_mysql_output,
    district_options as region_district_options,
    projects as region_projects,
    province_options as region_province_options,
    region_summary as region_project_summary,
)

TALENT_DEMAND_PROVINCE_WHITELIST = frozenset(CHINA_PROVINCES)
SCRIPT_SCHEDULE_PATH = SCRIPT_DIR / "_script_schedule.json"
SCRIPT_LOG_TAIL_LIMIT = 500
ADMIN_SCRIPT_REGISTRY: list[dict[str, Any]] = [
    {
        "key": "policy_content_workflow",
        "displayName": "\u653f\u7b56\u5185\u5bb9\u5de5\u4f5c\u6d41",
        "scriptPath": SCRIPT_DIR / "policy_content_workflow.py",
        "description": "\u751f\u6210\u5e76\u6e05\u6d17\u62a5\u544a\u9875\u653f\u7b56\u5185\u5bb9\u3002",
    },
    {
        "key": "recruitment_painpoint_analysis",
        "displayName": "\u62db\u8058\u75db\u70b9\u5206\u6790",
        "scriptPath": SCRIPT_DIR / "recruitment_painpoint_analysis.py",
        "description": "\u57fa\u4e8e BOSS \u5c97\u4f4d\u6570\u636e\u805a\u5408\u62db\u8058\u75db\u70b9\u6307\u6807\u3002",
    },
    {
        "key": "graduate_skill_gap_analysis",
        "displayName": "\u6bd5\u4e1a\u751f\u80fd\u529b\u77ed\u677f\u5206\u6790",
        "scriptPath": SCRIPT_DIR / "graduate_skill_gap_analysis.py",
        "description": "\u57fa\u4e8e BOSS \u5e94\u5c4a\u53ef\u6295\u9012\u5c97\u4f4d\u805a\u5408\u80fd\u529b\u77ed\u677f\u6307\u6807\u3002",
    },
    {
        "key": "urgent_talent_types_analysis",
        "displayName": "\u6025\u9700\u7d27\u7f3a\u4eba\u624d\u7c7b\u578b\u5206\u6790",
        "scriptPath": SCRIPT_DIR / "urgent_talent_types_analysis.py",
        "description": "\u57fa\u4e8e BOSS \u5c97\u4f4d\u6876\u5206\u7c7b\u8ba1\u7b97\u6025\u9700\u7d27\u7f3a\u6307\u6570\u3002",
    },
]
ADMIN_SCRIPT_BY_KEY = {item["key"]: item for item in ADMIN_SCRIPT_REGISTRY}
POSITION_PROFILE_TABLE = "ylt_claw_positions"
POSITION_PROFILE_CAPABILITY_WHERE = "position_id IS NOT NULL"
POSITION_PROFILE_ID_SQL = "COALESCE(position_id, id)"
POSITION_PROFILE_TITLE_SQL = "COALESCE(NULLIF(TRIM(position_title), ''), title)"
POSITION_PROFILE_TEXT_FIELDS = (
    "position_title",
    "position_type",
    "job_duty_short",
    "job_duty_points",
    "knowledge_points",
    "skill_flight_points",
    "skill_maintenance_points",
    "skill_data_points",
    "skill_application_points",
    "skill_soft_points",
    "quality_safety_points",
    "quality_responsibility_points",
    "quality_rigor_points",
    "quality_resilience_points",
    "quality_teamwork_points",
    "certificate_text",
    "source_notes",
)
UAV_APPLICATION_MAJOR_ID = 1
UAV_APPLICATION_MAJOR_TITLE = "无人机应用技术"
UAV_SCHOOL_DETAIL_LIMIT = 10
UAV_SCHOOL_DETAIL_SOURCE_TABLE = "ylt_claw_school_field_sources"
UAV_SCHOOL_DETAIL_SOURCE_FILE = "0709汇总-全国高职院校无人机应用技术专业建设情况对比表.xlsx"
UAV_TEACHER_REMARK_START = "[Excel字段:教师团队建设]"
UAV_TEACHER_REMARK_END = "[/Excel字段:教师团队建设]"
POSITION_PROFILE_SELECT_SQL = f"""
    {POSITION_PROFILE_ID_SQL} AS position_id,
    HEX(COALESCE({POSITION_PROFILE_TITLE_SQL}, '')) AS position_title_hex,
    HEX(COALESCE(NULLIF(TRIM(position_type), ''), NULLIF(TRIM(type), ''), '')) AS position_type_hex,
    HEX(COALESCE(job_duty_short, '')) AS job_duty_short_hex,
    HEX(COALESCE(job_duty_points, '')) AS job_duty_points_hex,
    HEX(COALESCE(knowledge_points, '')) AS knowledge_points_hex,
    HEX(COALESCE(skill_flight_points, '')) AS skill_flight_points_hex,
    HEX(COALESCE(skill_maintenance_points, '')) AS skill_maintenance_points_hex,
    HEX(COALESCE(skill_data_points, '')) AS skill_data_points_hex,
    HEX(COALESCE(skill_application_points, '')) AS skill_application_points_hex,
    HEX(COALESCE(skill_soft_points, '')) AS skill_soft_points_hex,
    HEX(COALESCE(quality_safety_points, '')) AS quality_safety_points_hex,
    HEX(COALESCE(quality_responsibility_points, '')) AS quality_responsibility_points_hex,
    HEX(COALESCE(quality_rigor_points, '')) AS quality_rigor_points_hex,
    HEX(COALESCE(quality_resilience_points, '')) AS quality_resilience_points_hex,
    HEX(COALESCE(quality_teamwork_points, '')) AS quality_teamwork_points_hex,
    HEX(COALESCE(certificate_text, '')) AS certificate_text_hex,
    HEX(COALESCE(source_notes, '')) AS source_notes_hex,
    FROM_UNIXTIME(NULLIF(update_time, 0)) AS updated_at
""".strip()


def normalize_talent_demand_province(raw_province: str, raw_city: str) -> str:
    province = PROVINCE_SHORT_TO_FULL.get(raw_province, raw_province)
    if province in TALENT_DEMAND_PROVINCE_WHITELIST:
        return province
    city_province = CITY_TO_PROVINCE.get(raw_city, "")
    if city_province in TALENT_DEMAND_PROVINCE_WHITELIST:
        return city_province
    return ""


TALENT_DEMAND_CITY_SUFFIXES = ("特别行政区", "自治州", "地区", "盟", "州", "市", "县", "区")
TALENT_DEMAND_RANK_TOP_LIMIT = 30
TALENT_DEMAND_UNKNOWN_TITLE = "未命名职位"
EDUCATION_DISTRIBUTION_LEVELS = ("不限学历", "高中及以下", "大专", "本科", "硕士及上")
EXPERIENCE_DISTRIBUTION_LEVELS = ("无经验", "1-3年", "3-5年", "5-10年", "10年以上")
SALARY_DISTRIBUTION_LEVELS = ("2k以下", "2-4k", "4-6k", "6-8k", "8-10k", "10-15k", "15-20k", "20k以上")
REPORT_GRADE_LABELS = {
    "1": "本科",
    "2": "职本",
    "3": "高职",
    "4": "中职",
    "5": "技工",
}
KEY_ENTERPRISE_RECRUITMENT_CONFIGS = (
    {"id": "dji", "name": "大疆创新", "aliases": ("大疆", "DJI")},
    {"id": "jouav", "name": "成都纵横", "aliases": ("成都纵横", "纵横股份", "JOUAV")},
    {"id": "ehang", "name": "亿航", "aliases": ("亿航智能", "亿航科技", "EHang")},
    {"id": "xag", "name": "极飞", "aliases": ("极飞科技", "广州极飞", "XAG")},
    {"id": "autoflight", "name": "峰飞航空", "aliases": ("峰飞", "AutoFlight")},
)
REPORT_MACRO_REGIONS: dict[str, tuple[str, ...]] = {
    "华北": ("河北省", "山西省", "山东省", "内蒙古自治区", "北京市", "天津市"),
    "东北": ("黑龙江省", "吉林省", "辽宁省"),
    "华东": ("安徽省", "江苏省", "浙江省", "上海市"),
    "华中": ("河南省", "湖北省", "湖南省", "江西省"),
    "华南": ("福建省", "广东省", "广西壮族自治区", "海南省"),
    "西南": ("云南省", "贵州省", "四川省", "西藏自治区", "重庆市"),
    "西北": ("陕西省", "甘肃省", "青海省", "宁夏回族自治区", "新疆维吾尔自治区"),
    "中国港澳台": ("台湾省", "香港特别行政区", "澳门特别行政区"),
}
REPORT_REGION_ALL = "全国"


def normalize_talent_demand_city(raw_city: str) -> str:
    city = (raw_city or "").strip()
    if not city:
        return ""
    if city.endswith("市") and len(city) > 1:
        return city[:-1] or city
    return city


def format_talent_demand_city_scope(city: str) -> str:
    normalized = normalize_talent_demand_city(city)
    if not normalized:
        return ""
    if normalized.endswith(("特别行政区", "自治州", "地区", "盟", "市", "县", "区")):
        return normalized
    return f"{normalized}市"


def resolve_talent_demand_row_province(raw_province: str, raw_city: str) -> str:
    province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
    if province in TALENT_DEMAND_PROVINCE_WHITELIST:
        return province
    city = normalize_talent_demand_city(raw_city)
    city_province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
    if city_province in TALENT_DEMAND_PROVINCE_WHITELIST:
        return city_province
    return ""


def resolve_talent_demand_query_scope(raw_province: str, raw_city: str) -> tuple[str, str]:
    province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
    city = normalize_talent_demand_city(raw_city)
    if province not in TALENT_DEMAND_PROVINCE_WHITELIST:
        inferred = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
        if inferred in TALENT_DEMAND_PROVINCE_WHITELIST:
            province = inferred
    if province not in TALENT_DEMAND_PROVINCE_WHITELIST:
        province = ""
    return province, city


def rank_talent_demand_titles(title_counts: dict[str, int]) -> list[dict[str, Any]]:
    ranked = []
    for rank, (title, count) in enumerate(sorted(title_counts.items(), key=lambda item: (-item[1], item[0])), start=1):
        clean_title = clean_recruitment_job_name(title) or title
        ranked.append(
            {
                "title": clean_title,
                "jobName": clean_title,
                "cleanJobName": clean_title,
                "rawTitle": title,
                "rawJobName": title,
                "count": count,
                "rank": rank,
            }
        )
    return ranked


def normalize_education_level(raw_qualification: str) -> str:
    qualification = (raw_qualification or "").strip()
    if not qualification:
        return "不限学历"
    if "不限" in qualification or qualification in {"无学历要求", "学历不限"}:
        return "不限学历"
    if "博士" in qualification or "硕士" in qualification or "研究生" in qualification:
        return "硕士及上"
    if "本科" in qualification:
        return "本科"
    if "大专" in qualification or "专科" in qualification:
        return "大专"
    if "高中" in qualification or "中专" in qualification or "中技" in qualification or "初中" in qualification:
        return "高中及以下"
    return "不限学历"


def normalize_experience_level(raw_experience: str) -> str:
    experience = (raw_experience or "").strip()
    if not experience:
        return "无经验"
    if "不限" in experience or "应届" in experience or "在校" in experience or "无经验" in experience:
        return "无经验"
    if "5-10" in experience or "5～10" in experience or "5到10" in experience:
        return "5-10年"
    if "10年以上" in experience or "十年以上" in experience or "10年及以上" in experience:
        return "10年以上"
    if "3-5" in experience or "3～5" in experience or "3到5" in experience:
        return "3-5年"
    # "1年以内" / "1年以下" / "1-3年" 等初级经验归入 1-3 年档
    return "1-3年"

SURVEY_PURPOSE_CACHE = "survey_purpose.json"
SURVEY_PURPOSE_BACKGROUND_KEYWORDS = "低空经济、产教融合、区域产业升级"
SURVEY_PURPOSE_USE_CASES = "专业增设论证、人才培养方案调整、课程体系优化、实训条件建设、校企协同育人"
INDUSTRY_CHAIN_LAYERS = ("上游", "中游", "下游")
INDUSTRY_CHAIN_FIXED_LEADERS_BY_INDUSTRY = {
    "机械设备、五金产品及电子产品批发": ("深圳市大疆创新科技有限公司", "深圳市道通智能航空技术股份有限公司", "成都纵横自动化技术股份有限公司"),
    "矿产品、建材及化工产品批发": ("中复神鹰碳纤维股份有限公司", "威海光威复合材料股份有限公司", "吉林化纤股份有限公司"),
    "通用零部件制造": ("南昌三瑞智能科技股份有限公司", "深圳市好盈科技股份有限公司", "深圳市大疆创新科技有限公司"),
    "其他未列明制造业": ("深圳市大疆创新科技有限公司", "深圳市道通智能航空技术股份有限公司", "成都纵横自动化技术股份有限公司"),
    "金属加工机械制造": ("中航重机股份有限公司", "无锡派克新材料科技股份有限公司", "贵州航宇科技发展股份有限公司"),
    "汽车零部件及配件制造": ("亿航智能设备（广州）有限公司", "广东汇天航空航天科技有限公司", "上海峰飞航空科技有限公司"),
    "电子器件制造": ("舜宇光学科技（集团）有限公司", "北京经纬恒润科技股份有限公司", "深圳市大疆创新科技有限公司"),
    "其他通用设备制造业": ("威海广泰空港设备股份有限公司", "南昌三瑞智能科技股份有限公司", "深圳市好盈科技股份有限公司"),
    "环保、社会公共服务及其他专用设备制造": ("广州中科云图智能科技有限公司", "航天宏图信息技术股份有限公司", "深圳市大疆创新科技有限公司"),
    "五金、家具及室内装饰材料专门零售": ("深圳市大疆创新科技有限公司", "深圳市道通智能航空技术股份有限公司", "广州极飞科技股份有限公司"),
    "其他": ("深圳市大疆创新科技有限公司", "成都纵横自动化技术股份有限公司", "深圳市道通智能航空技术股份有限公司"),
    "汽车、摩托车、燃料及零配件专门零售": ("亿航智能设备（广州）有限公司", "广东汇天航空航天科技有限公司", "上海峰飞航空科技有限公司"),
    "技术推广服务": ("深圳市大疆创新科技有限公司", "成都纵横自动化技术股份有限公司", "广州极飞科技股份有限公司"),
    "其他科技推广和应用服务业": ("深圳市大疆创新科技有限公司", "成都纵横自动化技术股份有限公司", "广州极飞科技股份有限公司"),
    "软件开发": ("航天宏图信息技术股份有限公司", "中科星图股份有限公司", "广州中科云图智能科技有限公司"),
    "工程和技术研究和试验发展": ("成都纵横自动化技术股份有限公司", "中航（成都）无人机系统股份有限公司", "航天彩虹无人机股份有限公司"),
    "其他专业技术服务业": ("航天宏图信息技术股份有限公司", "上海华测导航技术股份有限公司", "深圳飞马机器人股份有限公司"),
    "其他信息技术服务业": ("广州中科云图智能科技有限公司", "航天宏图信息技术股份有限公司", "上海华测导航技术股份有限公司"),
    "信息技术咨询服务": ("航天宏图信息技术股份有限公司", "广州中科云图智能科技有限公司", "上海华测导航技术股份有限公司"),
    "航空、航天器及设备制造": ("中航（成都）无人机系统股份有限公司", "航天彩虹无人机股份有限公司", "成都纵横自动化技术股份有限公司"),
    "自然科学研究和试验发展": ("中航（成都）无人机系统股份有限公司", "航天彩虹无人机股份有限公司", "成都纵横自动化技术股份有限公司"),
    "工程技术": ("成都纵横自动化技术股份有限公司", "深圳市大疆创新科技有限公司", "深圳飞马机器人股份有限公司"),
    "农业科学研究和试验发展": ("广州极飞科技股份有限公司", "深圳市大疆创新科技有限公司", "丰疆智能科技股份有限公司"),
    "其他农业": ("广州极飞科技股份有限公司", "深圳市大疆创新科技有限公司", "丰疆智能科技股份有限公司"),
    "通用航空服务": ("中信海洋直升机股份有限公司", "中国通用航空有限责任公司", "南航通用航空股份有限公司"),
    "其他商务服务业": ("中信海洋直升机股份有限公司", "广州中科云图智能科技有限公司", "航天宏图信息技术股份有限公司"),
    "测绘服务": ("上海华测导航技术股份有限公司", "深圳飞马机器人股份有限公司", "航天宏图信息技术股份有限公司"),
    "企业管理服务": ("深圳市大疆创新科技有限公司", "亿航智能设备（广州）有限公司", "广州极飞科技股份有限公司"),
    "运输代理业": ("杭州迅蚁网络科技有限公司", "丰翼科技（深圳）有限公司", "京东物流股份有限公司"),
    "房屋建筑业": ("深圳市大疆创新科技有限公司", "上海华测导航技术股份有限公司", "深圳飞马机器人股份有限公司"),
    "咨询与调查": ("航天宏图信息技术股份有限公司", "广州中科云图智能科技有限公司", "上海华测导航技术股份有限公司"),
    "技能培训、教育辅助及其他教育": ("慧飞无人机应用技术培训中心", "极飞学园", "中国航空器拥有者及驾驶员协会"),
    "农业服务业": ("广州极飞科技股份有限公司", "深圳市大疆创新科技有限公司", "丰疆智能科技股份有限公司"),
    "广告业": ("深圳市高巨创新科技开发有限公司", "亿航白鹭传媒科技（广州）有限公司", "杭州千机创新文旅科技有限公司"),
    "航空运输辅助活动": ("中信海洋直升机股份有限公司", "威海广泰空港设备股份有限公司", "中国通用航空有限责任公司"),
    "谷物种植": ("广州极飞科技股份有限公司", "深圳市大疆创新科技有限公司", "丰疆智能科技股份有限公司"),
}
INDUSTRY_CHAIN_RANDOM_COMPANY_LIMIT = 3
INDUSTRY_CHAIN_FIXED_COMPANY_LIMIT = 3
INDUSTRY_CHAIN_COMPANY_LIMIT = INDUSTRY_CHAIN_FIXED_COMPANY_LIMIT + INDUSTRY_CHAIN_RANDOM_COMPANY_LIMIT

# 行业名 → 应归属的产业链层级(上/中/下游)。
# 数据库 Chain 字段允许一企多链(经营范围跨上中下),拼接出的行业列表里同名行业会出现在
# 多个层级,造成视觉上的重复。下表把这类"跨层通用辅助型"行业**强制只保留**指定主层,
# 其他层级删除该行业。表外的行业(只在一层出现,或属于该层独有)不受影响。
# 行业名本身已含「航空 / 航天 / 通航」等无人机相关关键字时,不需要在显示时加后缀。
# 其他行业(软件开发、技术推广服务等本身不直接体现无人机)统计的是经营范围含
# 无人机/低空/UAV/飞控/通用航空 等关键词的企业,展示时统一加「(无人机)」后缀,
# 让读者明确这里是子集,而非该国民经济行业大类的全部企业。
INDUSTRY_CHAIN_NAME_NEEDS_SUFFIX_EXEMPT = {
    "航空、航天器及设备制造",
    "通用航空服务",
    "航空运输辅助活动",
    "航空客货运输",
}


def decorate_industry_name(name: str) -> str:
    if not name or name == "未填写":
        return name
    if name in INDUSTRY_CHAIN_NAME_NEEDS_SUFFIX_EXEMPT:
        return name
    if "无人机" in name or "UAV" in name or "低空" in name:
        return name
    # 默认前置「无人机」更自然(如「无人机工程技术」「无人机软件开发」);
    # 但「其他XX」「其他XX业」这类名,前置后变成「无人机其他XX」很别扭,
    # 这种情况退回到后缀写法「其他XX（无人机）」。
    if name.startswith("其他"):
        return f"{name}（无人机）"
    return f"无人机{name}"


def build_industry_chain_company_samples(industry: str, random_companies: list[str]) -> list[str]:
    companies: list[str] = []
    fixed_companies = INDUSTRY_CHAIN_FIXED_LEADERS_BY_INDUSTRY.get(industry, ())
    for company in (*fixed_companies, *random_companies):
        clean_company = company.strip()
        if clean_company and clean_company not in companies:
            companies.append(clean_company)
        if len(companies) >= INDUSTRY_CHAIN_COMPANY_LIMIT:
            break
    return companies


INDUSTRY_CHAIN_FORCE_LAYER: dict[str, str] = {
    # 上游 = 严格的零部件 + 材料(可装到无人机上的物料,或制造它所需的原材料)
    "通用零部件制造": "上游",
    "汽车零部件及配件制造": "上游",  # 零部件
    "其他通用设备制造业": "上游",  # 通用零部件设备
    "金属加工机械制造": "上游",  # 加工零部件用的机械
    "环保、社会公共服务及其他专用设备制造": "上游",  # 专用零部件设备
    "机械设备、五金产品及电子产品批发": "上游",  # 零部件流通
    "矿产品、建材及化工产品批发": "上游",  # 原材料流通
    "电子器件制造": "上游",  # 电子元器件 = 零部件
    "其他未列明制造业": "上游",  # 兜底:其他制造业(多为零部件/配件)
    # 中游 = 研发 + 制造 + 生产(包括整机、系统、软件、技术研发服务)
    "航空、航天器及设备制造": "中游",  # 整机制造
    "工程和技术研究和试验发展": "中游",  # 研发
    "自然科学研究和试验发展": "中游",  # 研发
    "农业科学研究和试验发展": "中游",  # 研发
    "软件开发": "中游",  # 软件/飞控生产
    "技术推广服务": "中游",  # 技术研发推广
    "其他科技推广和应用服务业": "中游",
    "其他专业技术服务业": "中游",
    "其他信息技术服务业": "中游",
    "信息技术咨询服务": "中游",
    "工程技术": "中游",  # 工程技术研发与实施
    # 下游 = 行业运营 + 行业应用(把无人机用到具体场景里、运营服务、用户端流通、培训)
    "通用航空服务": "下游",  # 通航运营
    "航空运输辅助活动": "下游",  # 通航运营辅助
    "航空客货运输": "下游",  # 通航运营
    "测绘服务": "下游",  # 行业应用 - 测绘
    "农业服务业": "下游",  # 行业应用 - 农业
    "房屋建筑业": "下游",  # 行业应用 - 建筑/工程巡检
    "其他未列明建筑业": "下游",
    "其他商务服务业": "下游",  # 行业运营 - 商务服务
    "企业管理服务": "下游",  # 行业运营
    "运输代理业": "下游",  # 物流应用
    "咨询与调查": "下游",
    "技能培训、教育辅助及其他教育": "下游",  # 飞手培训等
    "广告业": "下游",  # 航拍商业应用
    "机械设备租赁": "下游",  # 无人机租赁运营
    "其他文化艺术业": "下游",  # 表演 / 航拍场景
    # 用户端零售/批发流通 → 下游(终端流通,贴近应用)
    "贸易经纪与代理": "下游",
    "其他批发业": "下游",
    "综合零售": "下游",
    "货摊、无店铺及其他零售业": "下游",
    "家用电器及电子产品专门零售": "下游",
    "纺织、服装及家庭用品批发": "下游",
    "农、林、牧产品批发": "下游",
    "海洋服务": "下游",  # 海事/海洋作业应用
    "道路货物运输": "下游",  # 物流运营
    "食品、饮料及烟草制品批发": "下游",
    "谷物种植": "下游",  # 农业应用场景
}
PROJECT_ROOT = SCRIPT_DIR.parent.parent
SAMPLE_DB_TABLE = "lengjing.resset_lecocompinduinfo"
REPORT_TASKS_TABLE = "lengjing.ylt_talent_report_tasks"
REPORT_TASK_ITEMS_TABLE = "lengjing.ylt_talent_report_task_items"
REPORT_TASK_PAYLOADS_TABLE = "lengjing.ylt_talent_report_task_payloads"
REPORT_TASK_DEFAULT_TENANT_ID = "default"
REPORT_TASK_SCOPE_ID_MAX_LENGTH = 128
REPORT_TASK_LOCK = threading.RLock()
REPORT_TASK_RUNNING: set[str] = set()
REPORT_SNAPSHOT_BUNDLE_VERSION = 1
REPORT_SNAPSHOT_BUNDLE_LOCK = threading.RLock()
REPORT_SNAPSHOT_BUNDLE_LOCKS: dict[str, threading.Lock] = {}


def load_dotenv_defaults(path: Path) -> None:
    if not path.exists():
        return
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue
        os.environ[key] = value.strip().strip('"').strip("'")


load_dotenv_defaults(PROJECT_ROOT / ".env")
load_dotenv_defaults(PROJECT_ROOT / "source" / ".env")
PROVINCE_SHORT_TO_FULL: dict[str, str] = {
    "北京": "北京市",
    "天津": "天津市",
    "上海": "上海市",
    "重庆": "重庆市",
    "河北": "河北省",
    "山西": "山西省",
    "辽宁": "辽宁省",
    "吉林": "吉林省",
    "黑龙江": "黑龙江省",
    "江苏": "江苏省",
    "浙江": "浙江省",
    "安徽": "安徽省",
    "福建": "福建省",
    "江西": "江西省",
    "山东": "山东省",
    "河南": "河南省",
    "湖北": "湖北省",
    "湖南": "湖南省",
    "广东": "广东省",
    "海南": "海南省",
    "四川": "四川省",
    "贵州": "贵州省",
    "云南": "云南省",
    "陕西": "陕西省",
    "甘肃": "甘肃省",
    "青海": "青海省",
    "台湾": "台湾省",
    "中国台湾": "台湾省",
    "内蒙古": "内蒙古自治区",
    "广西": "广西壮族自治区",
    "西藏": "西藏自治区",
    "宁夏": "宁夏回族自治区",
    "新疆": "新疆维吾尔自治区",
    "香港": "香港特别行政区",
    "中国香港": "香港特别行政区",
    "澳门": "澳门特别行政区",
    "中国澳门": "澳门特别行政区",
}
PROVINCE_SHORT_TO_FULL.update({full: full for full in (
    "北京市",
    "天津市",
    "上海市",
    "重庆市",
    "河北省",
    "山西省",
    "辽宁省",
    "吉林省",
    "黑龙江省",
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
    "海南省",
    "四川省",
    "贵州省",
    "云南省",
    "陕西省",
    "甘肃省",
    "青海省",
    "台湾省",
    "内蒙古自治区",
    "广西壮族自治区",
    "西藏自治区",
    "宁夏回族自治区",
    "新疆维吾尔自治区",
    "香港特别行政区",
    "澳门特别行政区",
)})
PROVINCE_ADCODE_MAP: dict[str, str] = {
    "北京市": "110000",
    "天津市": "120000",
    "河北省": "130000",
    "山西省": "140000",
    "内蒙古自治区": "150000",
    "辽宁省": "210000",
    "吉林省": "220000",
    "黑龙江省": "230000",
    "上海市": "310000",
    "江苏省": "320000",
    "浙江省": "330000",
    "安徽省": "340000",
    "福建省": "350000",
    "江西省": "360000",
    "山东省": "370000",
    "河南省": "410000",
    "湖北省": "420000",
    "湖南省": "430000",
    "广东省": "440000",
    "广西壮族自治区": "450000",
    "海南省": "460000",
    "重庆市": "500000",
    "四川省": "510000",
    "贵州省": "520000",
    "云南省": "530000",
    "西藏自治区": "540000",
    "陕西省": "610000",
    "甘肃省": "620000",
    "青海省": "630000",
    "宁夏回族自治区": "640000",
    "新疆维吾尔自治区": "650000",
    "香港特别行政区": "810000",
    "澳门特别行政区": "820000",
}
CITY_GEOJSON_USER_AGENT = "talent-demand-report/1.0"


def fetch_regional_industry_city_geo(raw_province: str) -> dict[str, Any]:
    province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
    if not province:
        raise ValueError("Missing province")
    adcode = PROVINCE_ADCODE_MAP.get(province)
    if not adcode:
        raise ValueError(f"{province}暂无省级行政区划代码")
    url = f"https://geo.datav.aliyun.com/areas_v3/bound/{adcode}_full.json"
    request = Request(url, headers={"User-Agent": CITY_GEOJSON_USER_AGENT})
    with urlopen(request, timeout=30) as response:
        raw = response.read()
    payload = json.loads(raw.decode("utf-8-sig"))
    features = payload.get("features")
    if not isinstance(features, list) or not features:
        raise ValueError(f"{province}市级地图数据为空")
    payload.setdefault("type", "FeatureCollection")
    return {
        "province": province,
        "adcode": adcode,
        "source": url,
        "featureCount": len(features),
        "geojson": payload,
    }
CITY_TO_PROVINCE: dict[str, str] = {
    "北京": "北京市",
    "北京市": "北京市",
    "上海": "上海市",
    "上海市": "上海市",
    "天津": "天津市",
    "天津市": "天津市",
    "重庆": "重庆市",
    "重庆市": "重庆市",
    "石家庄": "河北省",
    "太原": "山西省",
    "沈阳": "辽宁省",
    "长春": "吉林省",
    "哈尔滨": "黑龙江省",
    "南京": "江苏省",
    "杭州": "浙江省",
    "合肥": "安徽省",
    "福州": "福建省",
    "南昌": "江西省",
    "济南": "山东省",
    "郑州": "河南省",
    "武汉": "湖北省",
    "长沙": "湖南省",
    "广州": "广东省",
    "海口": "海南省",
    "成都": "四川省",
    "贵阳": "贵州省",
    "昆明": "云南省",
    "西安": "陕西省",
    "兰州": "甘肃省",
    "西宁": "青海省",
    "呼和浩特": "内蒙古自治区",
    "南宁": "广西壮族自治区",
    "拉萨": "西藏自治区",
    "银川": "宁夏回族自治区",
    "乌鲁木齐": "新疆维吾尔自治区",
    "台北": "台湾省",
    "香港": "香港特别行政区",
    "澳门": "澳门特别行政区",
    "厦门": "福建省",
    "佛山": "广东省",
    "咸阳": "陕西省",
    "东莞": "广东省",
    "丽水": "浙江省",
    "吴忠": "宁夏回族自治区",
    "南阳": "河南省",
    "九江": "江西省",
    "三亚": "海南省",
    "东营": "山东省",
    "十堰": "湖北省",
    "上饶": "江西省",
    "保定": "河北省",
    "临汾": "山西省",
    "临沂": "山东省",
    "周口": "河南省",
    "六安": "安徽省",
    "台州": "浙江省",
    "呼伦贝尔": "内蒙古自治区",
    "南通": "江苏省",
    "乐山": "四川省",
    "中山": "广东省",
    "吉安": "江西省",
    "双鸭山": "黑龙江省",
    "包头": "内蒙古自治区",
    "信阳": "河南省",
    "内江": "四川省",
    "凉山": "四川省",
    "凉山彝族自治州": "四川省",
    "南充": "四川省",
    "云浮": "广东省",
    "万宁": "海南省",
    "三明": "福建省",
    "三门峡": "河南省",
    "东港": "辽宁省",
    "中卫": "宁夏回族自治区",
    "临夏回族自治州": "甘肃省",
    "临沧": "云南省",
    "临高": "海南省",
    "丹东": "辽宁省",
    "丽江": "云南省",
    "乌兰察布": "内蒙古自治区",
    "乌海": "内蒙古自治区",
    "五家渠": "新疆维吾尔自治区",
    "亳州": "安徽省",
    "仙桃": "湖北省",
    "伊犁哈萨克自治州": "新疆维吾尔自治区",
    "佳木斯": "黑龙江省",
    "保山": "云南省",
    "儋州": "海南省",
    "克拉玛依": "新疆维吾尔自治区",
    "六盘水": "贵州省",
    "兴安盟": "内蒙古自治区",
    "咸宁": "湖北省",
    "哈密": "新疆维吾尔自治区",
    "城阳": "山东省",
    "太仓市": "江苏省",
}
ENTERPRISE_TYPE_COLORS = {
    "私营及个体企业": "#2678c4",
    "其他内资企业": "#42b7d6",
    "集体及合作组织": "#75d6a4",
    "国有及事业单位": "#f3b64b",
    "外商投资企业": "#8f7cf6",
    "社会组织": "#f06f8f",
    "港澳台投资企业": "#6aa3ff",
    "类型未登记": "#9aa7b6",
}
ENTERPRISE_TYPE_CASE_SQL = (
    "CASE "
    "WHEN CompType IS NULL OR TRIM(CompType) = '' THEN '类型未登记' "
    "WHEN CompType REGEXP '个体|个人独资|自然人|私营|合伙' THEN '私营及个体企业' "
    "WHEN CompType REGEXP '国有|全民所有制|事业单位|机关|部队' THEN '国有及事业单位' "
    "WHEN CompType REGEXP '外商|外国|中外|外资' THEN '外商投资企业' "
    "WHEN CompType REGEXP '港澳台|台港澳' THEN '港澳台投资企业' "
    "WHEN CompType REGEXP '集体|股份合作|联营|合作社|农民专业合作' THEN '集体及合作组织' "
    "WHEN CompType REGEXP '社会团体|民办非企业|基金会|民非' THEN '社会组织' "
    "ELSE '其他内资企业' END"
)
UAV_CHAIN_STAGE_RULES = {
    "研发": "BusScop REGEXP '研发|设计|研究|开发|研究院|实验'",
    "制造": "BusScop REGEXP '制造|生产|组装|装配|装调'",
    "加工/组装": "BusScop REGEXP '加工|组装'",
    "销售": "BusScop REGEXP '销售|批发|零售|贸易|经销'",
    "服务": "BusScop REGEXP '服务|维修|检测|测试|租赁'",
}
UAV_HARDWARE_CATEGORY_BASE_RULES = [
    ("电机", "BusScop LIKE '%电机%' OR BusScop LIKE '%电动机%' OR BusScop LIKE '%动力系统%'"),
    ("电池", "BusScop LIKE '%电池%'"),
    ("激光雷达", "BusScop LIKE '%激光雷达%' OR BusScop LIKE '%激光雷射%' OR BusScop LIKE '%LiDAR%'"),
    ("复合材料", "BusScop LIKE '%复合材料%' OR BusScop LIKE '%碳纤维%' OR BusScop LIKE '%玻璃纤维%' OR BusScop LIKE '%树脂基%' OR BusScop LIKE '%预浸料%'"),
    ("无人机组件", "BusScop LIKE '%飞控%' OR BusScop LIKE '%航电系统%' OR BusScop LIKE '%导航系统%' OR BusScop LIKE '%载荷%' OR BusScop LIKE '%吊舱%' OR BusScop LIKE '%云台%' OR BusScop LIKE '%螺旋桨%' OR BusScop LIKE '%机翼%'"),
]
UAV_INDUSTRY_CATEGORY_RULES = [
    (f"{label}-{stage}", f"({base_rule}) AND ({stage_rule})")
    for label, base_rule in UAV_HARDWARE_CATEGORY_BASE_RULES
    for stage, stage_rule in UAV_CHAIN_STAGE_RULES.items()
] + [
    ("民用无人机", "BusScop LIKE '%民用无人机%' OR (BusScop LIKE '%无人机%' AND (Industry LIKE '%民用%' OR BusScop LIKE '%消费%' OR BusScop LIKE '%民用%' OR BusScop LIKE '%商用%'))"),
    ("无人机培训", "BusScop LIKE '%无人机培训%' OR BusScop LIKE '%飞手培训%' OR BusScop LIKE '%驾驶员培训%' OR BusScop LIKE '%培训服务%'"),
    ("农林植保", "BusScop LIKE '%农林植保%' OR BusScop LIKE '%植保无人机%' OR BusScop LIKE '%植保%' OR (BusScop LIKE '%无人机%' AND (BusScop LIKE '%农业%' OR BusScop LIKE '%林业%' OR BusScop LIKE '%农药%' OR BusScop LIKE '%喷洒%'))"),
    ("电力巡检", "(BusScop LIKE '%电力%' AND (BusScop LIKE '%巡检%' OR BusScop LIKE '%检测%' OR BusScop LIKE '%运维%' OR BusScop LIKE '%无人机%')) OR (BusScop LIKE '%输电%' AND (BusScop LIKE '%巡检%' OR BusScop LIKE '%无人机%'))"),
    ("航测遥感", "BusScop LIKE '%航测%' OR BusScop LIKE '%遥感%' OR BusScop LIKE '%测绘%' OR BusScop LIKE '%地理信息%' OR (BusScop LIKE '%无人机%' AND (BusScop LIKE '%测量%' OR BusScop LIKE '%测绘%' OR BusScop LIKE '%遥感%'))"),
]
UAV_STAGE_COLOR_STOPS = {
    "研发": 0,
    "制造": 1,
    "加工/组装": 2,
    "销售": 3,
    "服务": 4,
}
UAV_HARDWARE_CATEGORY_COLOR_GROUPS = {
    "电机": ["#1d4ed8", "#2563eb", "#3b82f6", "#60a5fa", "#93c5fd"],
    "电池": ["#c2410c", "#ea580c", "#f97316", "#fb923c", "#fdba74"],
    "激光雷达": ["#6d28d9", "#7c3aed", "#8b5cf6", "#a78bfa", "#c4b5fd"],
    "复合材料": ["#15803d", "#16a34a", "#22c55e", "#4ade80", "#86efac"],
    "无人机组件": ["#0369a1", "#0284c7", "#0ea5e9", "#38bdf8", "#7dd3fc"],
}
UAV_INDUSTRY_CATEGORY_COLORS = {
    **{
        f"{label}-{stage}": colors[UAV_STAGE_COLOR_STOPS[stage]]
        for label, colors in UAV_HARDWARE_CATEGORY_COLOR_GROUPS.items()
        for stage in UAV_CHAIN_STAGE_RULES
    },
    "民用无人机": "#38bdf8",
    "无人机培训": "#f59e0b",
    "农林植保": "#16a34a",
    "电力巡检": "#64748b",
    "航测遥感": "#14b8a6",
}

# Dify chat proxy: token kept server-side, content cached to JSON so the
# browser does not pay the 1-2 min API cost on every reload.
DIFY_API_BASE = os.getenv("DIFY_API_BASE", "http://117.33.247.196:5300/v1")
DIFY_API_KEY = os.getenv("DIFY_API_KEY", "app-YVYhaJ4TgyZZKGtxMJMFzlqZ")
APPLICATION_FIELDS = (
    "农林植保",
    "物流配送",
    "工业巡检",
    "地理测绘",
    "安防监控",
    "应急救援",
    "文旅体育",
)
APPLICATION_FIELDS_CACHE_FILE = (
    PROJECT_ROOT / "source" / "generated" / "application_fields_cache.json"
)
APPLICATION_FIELDS_IMAGES_DIR = (
    PROJECT_ROOT / "source" / "generated" / "application_fields_images"
)
REPORT_SNAPSHOT_FILES_DIR = Path(
    os.getenv(
        "REPORT_SNAPSHOT_FILES_DIR",
        str(PROJECT_ROOT / "source" / "generated" / "talent_report_snapshot_files"),
    )
)

# Generic Dify section whitelist: maps a stable section_id to the query we
# actually send to Dify. The browser sends the section_id only; the server
# looks it up here. This avoids exposing free-form prompts as a public proxy.
DIFY_SECTIONS: dict[str, str] = {
    "fast-technology-iteration": "无人机产业人才挑战之技术迭代快",
    "complex-scenes": "无人机产业人才挑战之场景复杂化",
    "strict-safety-compliance": "无人机产业人才挑战之安全合规严",
}
DIFY_SECTIONS_CACHE_FILE = (
    PROJECT_ROOT / "source" / "generated" / "dify_sections_cache.json"
)
INDUSTRY_SCALE_CACHE_FILE = (
    PROJECT_ROOT / "source" / "generated" / "industry_scale_cache.json"
)
TALENT_DEMAND_NATIONAL_ANALYSIS_CACHE_FILE = (
    PROJECT_ROOT / "source" / "generated" / "talent_demand_national_analysis_cache.json"
)
PROVINCE_SCHOOL_DISTRIBUTION_ANALYSIS_CACHE_FILE = (
    PROJECT_ROOT / "source" / "generated" / "province_school_distribution_analysis_cache.json"
)
REGIONAL_POLICY_CACHE_FILE = (
    PROJECT_ROOT / "source" / "generated" / "policy_workflow" / "regional_policy_background_cache.json"
)
REGIONAL_POLICY_BACKGROUND_DATA_FILE = SCRIPT_DIR / "data" / "regional_policy_background.json"
PROVINCE_KEY_ENTERPRISES_DATA_FILE = SCRIPT_DIR / "data" / "province_key_enterprises.json"
PROVINCE_KEY_ENTERPRISES_TABLE = "ylt_province_key_enterprises"
PROVINCE_APPLICATION_SCENARIOS_DATA_FILE = SCRIPT_DIR / "data" / "province_application_scenarios.json"
PROVINCE_APPLICATION_SCENARIOS_TABLE = "ylt_province_application_scenarios"
REGIONAL_POLICY_SEARCH_RESULT_LIMIT = 6
REGIONAL_POLICY_SOURCE_LIMIT = 4
REGIONAL_POLICY_FORMAL_KEYWORDS = (
    "政策",
    "通知",
    "意见",
    "方案",
    "规划",
    "办法",
    "措施",
    "条例",
    "实施方案",
    "行动方案",
    "若干措施",
    "印发",
)
REGIONAL_POLICY_RELEVANCE_KEYWORDS = ("低空经济", "低空", "无人机", "通用航空", "航空器", "无人驾驶航空器")
REGIONAL_POLICY_NEGATIVE_KEYWORDS = (
    "新闻",
    "报道",
    "解读",
    "图解",
    "一图读懂",
    "访谈",
    "媒体",
    "招商",
    "签约",
    "开工",
    "论坛",
    "展会",
    "峰会",
    "企业",
    "公司",
    "协会",
    "学会",
    "学校",
    "学院",
    "大学",
    "培训",
    "市场规模",
    "产业基础",
    "企业集聚",
    "产业发展情况",
)
REGIONAL_POLICY_KNOWN_DISTRICTS: dict[str, tuple[str, ...]] = {
    "上海市": (
        "浦东新区",
        "黄浦区",
        "徐汇区",
        "长宁区",
        "静安区",
        "普陀区",
        "虹口区",
        "杨浦区",
        "闵行区",
        "宝山区",
        "嘉定区",
        "金山区",
        "松江区",
        "青浦区",
        "奉贤区",
        "崇明区",
    ),
}
REGIONAL_POLICY_DEPARTMENT_RE = re.compile(
    r"(?:发布部门|发文机关|发布机构|制定部门|印发部门|主办单位|发布单位|部门)\s*[:：]\s*([^。；;\n\r]{2,80})"
)
REGIONAL_POLICY_TITLE_DEPARTMENT_RE = re.compile(
    r"^([^《》]{2,60}?(?:人民政府办公厅|人民政府|发展改革委|发展改革委员会|工业和信息化厅|工业和信息化局|交通运输厅|交通运输局|财政厅|财政局|市场监管局|教育厅|教育局|民航|管委会|委员会|办公厅|办公室|厅|局|委))(?:关于|印发|发布)"
)
REGIONAL_POLICY_SEED_URLS: dict[str, tuple[str, ...]] = {
    "上海市::::": (
        "https://www.shanghai.gov.cn/nw12344/20240816/da714ee861614ef2abae9a2b7ca317b6.html",
        "https://www.shanghai.gov.cn/nw12344/20250113/2ee66eeb1de74208a604101ab98e15f0.html",
        "https://www.shanghai.gov.cn/nw12344/20241105/578203d59f604d799d538873ca839905.html",
        "https://sheitc.sh.gov.cn/cyfz/20240911/da640106cf3f4c49b8f6fb01caa66347.html",
    ),
}


def regional_policy_cache_key(province: str, city: str = "", district: str = "") -> str:
    return f"province-only-v2::{province or 'missing'}"


def normalize_regional_policy_region(raw_province: str, raw_city: str, raw_district: str = "") -> tuple[str, str, str]:
    province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
    city = normalize_talent_demand_city(raw_city)
    district = (raw_district or "").strip()
    if province == "全国":
        province = ""
    if city and province:
        city_province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
        if city_province and city_province != province:
            raise ValueError("city does not match the provided province")
    return province, city, district


def direct_admin_province_hint(raw_city: str) -> str:
    city = normalize_talent_demand_city(raw_city)
    province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
    if province in DIRECT_ADMIN_PROVINCES:
        return f"city={raw_city} 属于直辖市，区域背景接口仍需显式传 province={province}。"
    return ""


def infer_regional_policy_province(raw_city: str = "", raw_district: str = "", raw_region: str = "") -> str:
    city = normalize_talent_demand_city(raw_city)
    province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
    if province and province in PROVINCE_SHORT_TO_FULL.values():
        return province
    district = (raw_district or "").strip()
    if district:
        for known_province, districts in REGIONAL_POLICY_KNOWN_DISTRICTS.items():
            if district in districts:
                return known_province
    region_as_province = PROVINCE_SHORT_TO_FULL.get((raw_region or "").strip(), (raw_region or "").strip())
    if region_as_province in PROVINCE_SHORT_TO_FULL.values():
        return region_as_province
    return ""


def load_local_regional_policy_background_store() -> dict[str, Any]:
    if not REGIONAL_POLICY_BACKGROUND_DATA_FILE.exists():
        return {"count": 0, "regions": {}}
    try:
        payload = json.loads(REGIONAL_POLICY_BACKGROUND_DATA_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {"count": 0, "regions": {}}
    if not isinstance(payload, dict):
        return {"count": 0, "regions": {}}
    regions = payload.get("regions")
    if not isinstance(regions, dict):
        payload["regions"] = {}
    return payload


def local_regional_policy_background_entry(province: str) -> dict[str, Any] | None:
    normalized = PROVINCE_SHORT_TO_FULL.get((province or "").strip(), (province or "").strip())
    store = load_local_regional_policy_background_store()
    regions = store.get("regions") if isinstance(store.get("regions"), dict) else {}
    entry = regions.get(normalized)
    if isinstance(entry, dict):
        return {**entry, "_store": store, "_matchedProvince": normalized}
    for alias, full in PROVINCE_SHORT_TO_FULL.items():
        if full != normalized:
            continue
        entry = regions.get(alias)
        if isinstance(entry, dict):
            return {**entry, "_store": store, "_matchedProvince": full}
    return None


def load_province_key_enterprises_store() -> dict[str, Any]:
    if not PROVINCE_KEY_ENTERPRISES_DATA_FILE.exists():
        return {"provinceCount": 0, "regions": {}}
    try:
        payload = json.loads(PROVINCE_KEY_ENTERPRISES_DATA_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {"provinceCount": 0, "regions": {}}
    if not isinstance(payload, dict):
        return {"provinceCount": 0, "regions": {}}
    regions = payload.get("regions")
    if not isinstance(regions, dict):
        payload["regions"] = {}
    return payload


def province_key_enterprises_entry(province: str) -> dict[str, Any] | None:
    normalized = PROVINCE_SHORT_TO_FULL.get((province or "").strip(), (province or "").strip())
    store = load_province_key_enterprises_store()
    regions = store.get("regions") if isinstance(store.get("regions"), dict) else {}
    entry = regions.get(normalized)
    if isinstance(entry, dict):
        return {**entry, "_store": store, "_matchedProvince": normalized}
    for alias, full in PROVINCE_SHORT_TO_FULL.items():
        if full != normalized:
            continue
        entry = regions.get(alias)
        if isinstance(entry, dict):
            return {**entry, "_store": store, "_matchedProvince": full}
    return None


def normalize_province_key_enterprise_chain(value: Any) -> str:
    text = str(value or "").strip()
    if not text or text.upper() == "NULL" or text == "[NULL]":
        return "未注明"
    return text


def province_key_enterprise_business_text(row: dict[str, Any]) -> str:
    source = row.get("source") if isinstance(row.get("source"), dict) else {}
    values = (
        row.get("business"),
        row.get("主营业务"),
        row.get("businessSummary"),
        row.get("业务摘要"),
        source.get("business"),
        source.get("businessSummary"),
    )
    return "、".join(str(value or "").strip() for value in values if str(value or "").strip())


def split_province_key_enterprise_jobs(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item or "").strip()]
    text = str(value or "").strip()
    if not text:
        return []
    try:
        payload = json.loads(text)
    except ValueError:
        payload = None
    if isinstance(payload, list):
        return [str(item).strip() for item in payload if str(item or "").strip()]
    return [item.strip() for item in re.split(r"[、,，;；\n\r]+", text) if item.strip()]


def normalize_province_key_enterprise_db_row(row: dict[str, Any], index: int, province: str) -> dict[str, Any]:
    name = str(
        row.get("name")
        or row.get("enterprise_name")
        or row.get("company_name")
        or row.get("企业名称")
        or ""
    ).strip()
    business = str(
        row.get("business")
        or row.get("business_summary")
        or row.get("main_business")
        or row.get("主营业务")
        or ""
    ).strip()
    chain = normalize_province_key_enterprise_chain(
        row.get("chain")
        or row.get("chain_stage")
        or row.get("industry_chain_stage")
        or row.get("企业所处产业链环节")
    )
    jobs = split_province_key_enterprise_jobs(
        row.get("demand_jobs")
        or row.get("demandJobs")
        or row.get("jobs")
        or row.get("需求岗位")
    )
    source = {
        "table": f"lengjing.{PROVINCE_KEY_ENTERPRISES_TABLE}",
        "province": row.get("province") or province,
        "rankNo": row.get("rank_no") or row.get("rankNo") or index,
        "chain": chain,
    }
    for source_key, row_key in (
        ("compCd", "comp_cd"),
        ("city", "city"),
        ("area", "area"),
        ("industry", "industry"),
        ("listed", "listed"),
        ("selectedReason", "selected_reason"),
        ("sourceTable", "source_table"),
        ("batchId", "batch_id"),
        ("generatedAt", "generated_at"),
    ):
        value = row.get(row_key)
        if value is not None and str(value).strip():
            source[source_key] = value
    evidence_payload = parse_province_key_enterprise_json(row.get("evidence_json"), None)
    if evidence_payload is not None:
        source["evidence"] = evidence_payload
    return normalize_province_key_enterprise_row(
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
            "demandJobs": jobs,
            "需求岗位": "、".join(jobs),
            "source": source,
        }
    )


def infer_province_key_enterprise_chain(row: dict[str, Any]) -> str:
    text = province_key_enterprise_business_text(row)
    if not text:
        return ""
    layers: list[str] = []
    upstream_pattern = (
        r"芯片|传感器|雷达|导航|通信设备制造|通信系统|飞控|电池|电机|发动机|"
        r"零部件|关键部件|复合材料|航空材料|载荷|光电吊舱|测绘.*仪器制造|气象.*仪器制造|海洋.*仪器制造|"
        r"无线电导航设备|信号系统开发|系统开发|软件开发|技术研发|技术开发"
    )
    midstream_pattern = r"无人飞行器制造|无人机制造|航空器制造|飞行器制造|整机|装配|总装|智能装备制造"
    downstream_pattern = (
        r"销售|通用航空服务|航空运营|运营支持|测绘服务|飞行训练|驾驶员培训|签派员培训|"
        r"巡检|植保|物流|应急|航拍|摄影|数据处理|维修|修理|租赁|教育培训|咨询服务|品牌管理"
    )
    if re.search(upstream_pattern, text):
        layers.append("上游")
    if re.search(midstream_pattern, text):
        layers.append("中游")
    if re.search(downstream_pattern, text):
        layers.append("下游")
    return "、".join(layers)


def should_reinfer_province_key_enterprise_chain(chain: str) -> bool:
    normalized = re.sub(r"\s+", "", chain or "")
    return normalized in {
        "上游、中游、下游",
        "上游,中游,下游",
        "上游/中游/下游",
        "全产业链",
    }


def normalize_province_key_enterprise_row(row: dict[str, Any]) -> dict[str, Any]:
    source = row.get("source") if isinstance(row.get("source"), dict) else {}
    chain = normalize_province_key_enterprise_chain(
        row.get("chain")
        or row.get("产业链环节")
        or row.get("产业链")
        or source.get("chain")
    )
    inferred_chain = infer_province_key_enterprise_chain(row)
    if should_reinfer_province_key_enterprise_chain(chain) and inferred_chain:
        chain = inferred_chain
    elif chain == "未注明" and inferred_chain:
        chain = inferred_chain
    normalized = {**row}
    normalized.pop("产业链", None)
    normalized.pop("产业链环节", None)
    normalized.pop("企业规模", None)
    normalized["Chain"] = chain
    normalized["chain"] = chain
    normalized["企业所处产业链环节"] = chain
    normalized["scale"] = chain
    normalized["source"] = {**source, "chain": chain}
    return normalized


def parse_province_key_enterprise_json(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return value
    text = str(value or "").strip()
    if not text or text == r"\N" or text.lower() in {"null", "none"}:
        return default
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return default


def load_province_application_scenarios_store() -> dict[str, Any]:
    if not PROVINCE_APPLICATION_SCENARIOS_DATA_FILE.exists():
        return {"provinceCount": 0, "regions": {}}
    try:
        payload = json.loads(PROVINCE_APPLICATION_SCENARIOS_DATA_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {"provinceCount": 0, "regions": {}}
    if not isinstance(payload, dict):
        return {"provinceCount": 0, "regions": {}}
    regions = payload.get("regions")
    if not isinstance(regions, dict):
        payload["regions"] = {}
    return payload


def province_application_scenarios_entry(province: str) -> dict[str, Any] | None:
    normalized = PROVINCE_SHORT_TO_FULL.get((province or "").strip(), (province or "").strip())
    store = load_province_application_scenarios_store()
    regions = store.get("regions") if isinstance(store.get("regions"), dict) else {}
    entry = regions.get(normalized)
    if isinstance(entry, dict):
        return {**entry, "_store": store, "_matchedProvince": normalized}
    for alias, full in PROVINCE_SHORT_TO_FULL.items():
        if full != normalized:
            continue
        entry = regions.get(alias)
        if isinstance(entry, dict):
            return {**entry, "_store": store, "_matchedProvince": full}
    return None


def regional_policy_region_aliases(province: str, city: str, district: str = "") -> tuple[set[str], set[str], set[str]]:
    province_aliases = {province} if province else set()
    province_aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
    short_province = re.sub(r"(省|市|壮族自治区|回族自治区|维吾尔自治区|自治区|特别行政区)$", "", province)
    if short_province:
        province_aliases.add(short_province)
    city_aliases = {city, format_talent_demand_city_scope(city)} if city else set()
    city_aliases.update(alias for alias, full in CITY_TO_PROVINCE.items() if city and normalize_talent_demand_city(alias) == city and full == province)
    district_aliases = {district} if district else set()
    district_short = re.sub(r"(区|县|市)$", "", district)
    if district_short:
        district_aliases.add(district_short)
    return {item for item in province_aliases if item}, {item for item in city_aliases if item}, {item for item in district_aliases if item}


def regional_policy_mentions_other_subregion(text: str, province: str, city: str, district: str = "") -> bool:
    if not district:
        return False
    district_aliases = regional_policy_region_aliases(province, city, district)[2]
    known_districts = REGIONAL_POLICY_KNOWN_DISTRICTS.get(province, ())
    for known in known_districts:
        if known == district or known in district_aliases:
            continue
        known_short = re.sub(r"(区|县|市)$", "", known)
        if known in text or (known_short and known_short in text):
            return True
    return False


def is_regional_government_url(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    if not parsed.scheme.startswith("http") or not host.endswith(".gov.cn"):
        return False
    if any(part in path for part in ("/search", "/sousuo", "/index", "/node_", "/col/", "/hdjl/", "/zmhd/")):
        return False
    return len([part for part in path.split("/") if part]) >= 2


def regional_search_result_urls(query: str, timeout: int, limit: int = REGIONAL_POLICY_SEARCH_RESULT_LIMIT) -> list[str]:
    search_urls = [
        "https://www.bing.com/search?format=rss&q=" + quote_plus(query),
        "https://www.bing.com/search?q=" + quote_plus(query),
    ]
    urls: list[str] = []
    for search_url in search_urls:
        try:
            html_text = fetch_url_text(search_url, timeout=timeout, max_bytes=350000)
        except Exception:
            continue
        for match in re.finditer(r"(?is)<link>(?P<url>https?://.*?)</link>", html_text):
            urls.append(canonical_search_url(match.group("url")))
        for match in re.finditer(r"""href=(["'])(?P<url>.*?)(\1)""", html_text, re.I):
            raw_url = html.unescape(match.group("url"))
            if raw_url.startswith("/ck/a"):
                raw_url = "https://www.bing.com" + raw_url
            if raw_url.startswith(("http://", "https://")):
                urls.append(canonical_search_url(raw_url))
    deduped: list[str] = []
    seen: set[str] = set()
    for url in urls:
        url = html.unescape(url).rstrip(".,;，。；")
        key = re.sub(r"[?#].*$", "", url).rstrip("/").lower()
        if key in seen or not is_regional_government_url(url):
            continue
        seen.add(key)
        deduped.append(url)
        if len(deduped) >= limit:
            break
    return deduped


def regional_policy_seed_urls(province: str, city: str, district: str = "") -> list[str]:
    keys = [
        regional_policy_cache_key(province),
        f"{province}::::",
    ]
    urls: list[str] = []
    seen: set[str] = set()
    for key in keys:
        for url in REGIONAL_POLICY_SEED_URLS.get(key, ()):
            normalized = re.sub(r"[?#].*$", "", url).rstrip("/").lower()
            if normalized not in seen:
                seen.add(normalized)
                urls.append(url)
    return urls


def extract_regional_policy_department(title: str, text: str, province: str, city: str) -> tuple[str, str, str]:
    field_match = REGIONAL_POLICY_DEPARTMENT_RE.search(text)
    if field_match:
        department = re.sub(r"\s+", "", field_match.group(1)).strip("，,。；;：:")
        if department:
            return department[:80], "content", "medium"
    title_text = re.sub(r"\s+", "", title).strip("《》")
    title_match = REGIONAL_POLICY_TITLE_DEPARTMENT_RE.search(title_text)
    if title_match:
        return title_match.group(1)[:80], "title", "high"
    if city and city in title_text:
        return f"{format_talent_demand_city_scope(city)}人民政府", "region_fallback", "low"
    if province:
        return f"{province}人民政府", "region_fallback", "low"
    return "地方政府", "region_fallback", "low"


def regional_policy_level_for(title: str, text: str, province: str, city: str) -> str:
    if city:
        city_scope = format_talent_demand_city_scope(city)
        if city in title or city_scope in title or city in text[:1200] or city_scope in text[:1200]:
            return "city"
    return "province"


def is_municipal_regional_policy_source(title: str, department: str, province: str) -> bool:
    if province in DIRECT_ADMIN_PROVINCES:
        return False
    combined = re.sub(r"\s+", "", f"{title}\n{department}")
    return bool(
        re.search(
            r"[\u4e00-\u9fa5]{2,}市(?:人民政府|发展改革|发展和改革|工业和信息化|交通运输|财政|市场监管|教育|商务|科技|办公厅|办公室|委员会|管委会|局|委)",
            combined,
        )
    )


def is_valid_regional_policy_candidate(title: str, text: str, province: str, city: str, url: str, district: str = "") -> bool:
    combined = f"{title}\n{text[:4000]}"
    province_aliases, city_aliases, district_aliases = regional_policy_region_aliases(province, city, district)
    if regional_policy_mentions_other_subregion(combined, province, city, district):
        return False
    has_region = any(alias and alias in combined for alias in province_aliases)
    if city and not has_region:
        has_region = any(alias and alias in combined for alias in city_aliases)
    if district and not has_region:
        has_region = any(alias and alias in combined for alias in district_aliases)
    if province and not has_region:
        return False
    if not any(keyword in combined for keyword in REGIONAL_POLICY_RELEVANCE_KEYWORDS):
        return False
    normalized_title = re.sub(r"\s+", "", title)
    if not any(keyword in normalized_title for keyword in REGIONAL_POLICY_FORMAL_KEYWORDS):
        return False
    if any(keyword in normalized_title for keyword in REGIONAL_POLICY_NEGATIVE_KEYWORDS):
        return False
    if any(keyword in combined[:1200] for keyword in ("登录", "Languages English", "网站地图")) and len(text) < 500:
        return False
    if not is_regional_government_url(url):
        return False
    if city:
        level = regional_policy_level_for(title, combined, province, city)
        if level == "city" and not any(alias and alias in combined for alias in city_aliases):
            return False
    return True


def regional_policy_focus_content(text: str, max_chars: int = 150) -> str:
    cleaned = strip_policy_summary_noise(text)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    cleaned = re.sub(r"[ \t\r\f\v]+", " ", cleaned).strip(" ，,。；;")
    body_start = re.search(r"(?:^|\s)(一\s*[、.．]|第一条|总体要求|发展目标|重点任务|主要任务|支持方向|征集重点项目领域|保障措施)", cleaned)
    if body_start and body_start.start() > 0:
        cleaned = cleaned[body_start.start():].strip()
    cleaned = re.sub(r"^.*?(?:字号[:：]?\s*大\s*中\s*小)\s*", "", cleaned, flags=re.S)
    lines = [
        re.sub(r"\s+", " ", line).strip(" ，,。；;")
        for line in cleaned.splitlines()
        if line.strip()
    ]
    useful: list[str] = []
    skip_tokens = ("政务公开", "近期信息公开", "印发日期", "发布日期", "字号", "附件", "联系方式", "联系人", "电话")
    development_tokens = ("主要目标", "发展目标", "产业规模", "产业集聚", "创新高地", "商业应用高地", "领军企业", "集聚", "投资超", "产业链")
    for line in lines:
        if any(token in line for token in skip_tokens):
            continue
        if any(token in line for token in development_tokens):
            continue
        if line.startswith(("关于印发", "上海市人民政府", "杨浦区人民政府", "青浦区")) and len(line) < 80:
            continue
        if any(keyword in line for keyword in ("支持", "场景", "任务", "保障", "资金", "开放", "试点", "培育", "应用", "项目", "通用航空", "无人机")):
            if not any(bad in line for bad in ("新闻", "报道", "解读", "招商", "签约", "论坛", "展会")):
                useful.append(line)
    if not useful:
        sentences = re.split(r"(?<=[。！？；;])", re.sub(r"\s+", " ", cleaned))
        useful = [
            sentence.strip()
            for sentence in sentences
            if any(keyword in sentence for keyword in ("支持", "场景", "任务", "保障", "资金", "开放", "试点", "培育", "应用", "项目", "通用航空", "无人机"))
            and not any(token in sentence for token in development_tokens)
            and not any(bad in sentence for bad in ("新闻", "报道", "解读", "招商", "签约", "论坛", "展会"))
        ]
    summary = "".join(useful[:2]) or cleaned[:max_chars]
    summary = re.split(r"(?:联系方式|联系人|联系电话|附件|申报材料)", summary, maxsplit=1)[0].strip(" ，,。；;")
    if len(summary) > max_chars:
        summary = summary[:max_chars].rstrip("，；、,. ") + "。"
    return summary


def regional_policy_title_from_text(html_title: str, text: str) -> str:
    title_candidates: list[str] = []
    for line in text.splitlines()[:80]:
        line = re.sub(r"\s+", "", line).strip("《》")
        if 8 <= len(line) <= 90 and any(keyword in line for keyword in REGIONAL_POLICY_FORMAL_KEYWORDS):
            if any(keyword in line for keyword in REGIONAL_POLICY_RELEVANCE_KEYWORDS):
                title_candidates.append(line)
    title = title_candidates[0] if title_candidates else html_title
    title = re.sub(r"\s+", "", title).strip("《》 -_—政务公开")
    return title[:90]


def build_regional_policy_paragraph(province: str, city: str, sources: list[dict[str, Any]], district: str = "") -> str:
    region_name = province or "当前区域"
    if not sources:
        return f"暂未检索到{region_name or '当前区域'}低空经济相关的足够公开政策材料，区域背景不使用全国概述、产业发展现状或其他地区材料。"

    source_years = [
        int(match.group(1))
        for source in sources
        for match in [re.search(r"(\d{4})\s*年", str(source.get("publish_time") or ""))]
        if match
    ]
    start_year = min(source_years) if source_years else 2025
    facts: list[str] = [f"{start_year}年以来，{region_name}在低空经济领域持续推出相关支持政策。"]
    for source in sources[:3]:
        title = str(source.get("title") or "").strip("《》")
        department = str(source.get("department") or "").strip()
        focus = str(source.get("focus_content") or "").strip()
        publish_time = str(source.get("publish_time") or "").strip()
        time_prefix = ""
        year_match = re.search(r"(\d{4})\s*年", publish_time)
        if year_match:
            month_match = re.search(r"\d{4}\s*年\s*(\d{1,2})\s*月", publish_time)
            time_prefix = f"{year_match.group(1)}年{month_match.group(1)}月，" if month_match else f"{year_match.group(1)}年，"
        if title and department and focus:
            facts.append(f"{time_prefix}{department}发布《{title}》，提出{focus.strip('。')}。")
        elif title and department:
            facts.append(f"{time_prefix}{department}发布《{title}》，对低空经济相关任务作出部署。")
    if len(facts) == 1:
        return f"暂未检索到{region_name or '当前区域'}低空经济相关的足够公开政策材料，区域背景不使用全国概述、产业发展现状或其他地区材料。"
    first_paragraph = "".join(facts)
    second_paragraph = (
        f"因此，开展{region_name}低空产业人才需求调研，系统掌握产业规模、岗位结构、用人标准、人才缺口等第一手数据，"
        "对于优化院校专业布局、调整人才培养方案、完善产教融合机制具有重要的现实意义。"
    )
    return f"{first_paragraph}\n{second_paragraph}"


def survey_purpose_region_label(province: str, city: str, district: str, legacy_region: str = "") -> str:
    parts: list[str] = []
    for value in (province, city, district):
        item = (value or "").strip()
        if not item or item == "全国" or item in parts:
            continue
        parts.append(item)
    if parts:
        return "".join(parts)
    legacy = (legacy_region or "").strip()
    if legacy and legacy != "全国":
        return legacy
    return "所选区域"


def build_fixed_survey_purpose_text(region_label: str, grade_label: str, major_title: str) -> str:
    region = (region_label or "").strip() or "所选区域"
    grade = (grade_label or "").strip() or "相关层次"
    major = (major_title or "").strip() or "相关专业"
    return (
        "本次调研的核心目的在于，立足全国低空产业快速发展的宏观背景，"
        f"系统摸清{region}低空产业链相关企业的用人需求总量、紧缺岗位结构以及人才能力要求，"
        f"同时全面了解省内{grade}院校{major}的布局设置、课程体系与实训条件、就业去向等人才供给现状。"
        "从而摸清行业现状、精准定位岗位需求、科学构建人才培养方案，"
        "为专业增设、人才培养方案调整等提供客观、量化的数据支撑和决策参考。"
    )


def sample_db_port() -> str:
    return os.getenv("SAMPLE_DB_PORT", os.getenv("LENGJING_DB_PORT", "3307"))

def sample_db_host() -> str:
    return os.getenv("SAMPLE_DB_HOST", os.getenv("LENGJING_DB_HOST", "127.0.0.1"))

def sample_db_user() -> str:
    return os.getenv("SAMPLE_DB_USER", os.getenv("LENGJING_DB_USER", "root"))

def sample_db_password() -> str:
    return os.getenv("SAMPLE_DB_PASSWORD", os.getenv("LENGJING_DB_PASSWORD", "root"))

def build_mysql_base_command(mysql_client: Path | str) -> list[str]:
    command = [
        str(mysql_client),
        "--protocol=tcp",
        f"--host={sample_db_host()}",
        f"--port={sample_db_port()}",
        f"--user={sample_db_user()}",
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
    ]
    password = sample_db_password()
    if password:
        command.append(f"--password={password}")
    return command


def build_mysql_command(mysql_client: Path | str, query: str) -> list[str]:
    command = build_mysql_base_command(mysql_client)
    command.extend(["-e", query])
    return command


def unescape_mysql_batch_value(value: str) -> str:
    if value == r"\N":
        return ""
    result: list[str] = []
    escaped = False
    for char in value:
        if escaped:
            if char == "0":
                result.append("\0")
            elif char == "b":
                result.append("\b")
            elif char == "n":
                result.append("\n")
            elif char == "r":
                result.append("\r")
            elif char == "t":
                result.append("\t")
            elif char == "Z":
                result.append(chr(26))
            elif char in {"\\", "'", '"'}:
                result.append(char)
            else:
                result.append(char)
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        result.append(char)
    if escaped:
        result.append("\\")
    return "".join(result)

def sample_db_query_timeout() -> int:
    return int(os.getenv("SAMPLE_DB_QUERY_TIMEOUT", "90"))

def query_bool(query: dict[str, list[str]], name: str, default: bool) -> bool:
    raw = query.get(name, [None])[0]
    if raw is None or raw == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def query_optional_int(query: dict[str, list[str]], name: str, default: int | None) -> int | None:
    raw = query.get(name, [None])[0]
    if raw is None or raw == "":
        return default
    if str(raw).strip().lower() in {"none", "null", "all"}:
        return None
    return int(raw)


def query_position_ids(query: dict[str, list[str]]) -> str:
    for name in ("position_ids", "position_l3_ids", "ids", "id"):
        raw = query.get(name, [""])[0].strip()
        if raw:
            return raw
    return ""


INDUSTRY_SCALE_PROVINCE_ALIASES = {
    "jiangsu province": "江苏省",
    "jiangsu": "江苏省",
    "shaanxi province": "陕西省",
    "shaanxi": "陕西省",
    "shanxi province": "山西省",
    "national": "全国",
    "china": "全国",
    "nationwide": "全国",
}

INDUSTRY_SCALE_CITY_ALIASES = {
    "nantong city": "南通市",
    "nantong": "南通市",
    "xian city": "西安市",
    "xi'an city": "西安市",
    "xian": "西安市",
    "xi'an": "西安市",
}

INDUSTRY_SCALE_MAJOR_ALIASES = {
    "low-altitude technology and engineering": "低空技术与工程",
    "low altitude technology and engineering": "低空技术与工程",
    "uav application technology": "无人机应用技术",
    "drone application technology": "无人机应用技术",
}


def normalize_industry_scale_alias(raw: str, aliases: dict[str, str]) -> str:
    value = (raw or "").strip()
    if not value:
        return ""
    key = re.sub(r"\s+", " ", value.lower()).strip()
    return aliases.get(key, value)


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    text = str(value).strip()
    if not text or text.lower() in {"null", "none", "nan"}:
        return default
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return default


def mysql_string_literal(value: str) -> str:
    text = str(value or "")
    if any(ord(char) > 127 for char in text):
        return (
            f"CONVERT(0x{text.encode('utf-8').hex().upper()} USING utf8mb4) "
            "COLLATE utf8mb4_unicode_ci"
        )
    return "'" + text.replace("\\", "\\\\").replace("'", "''") + "'"


def mysql_utf8_hex_literal(value: str) -> str:
    return mysql_string_literal(str(value or "").encode("utf-8").hex().upper())


def mysql_json_literal(value: Any) -> str:
    return mysql_string_literal(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def normalize_report_task_scope_id(value: Any, *, default: str = "") -> str:
    text = str(value or "").strip() or default
    if len(text) > REPORT_TASK_SCOPE_ID_MAX_LENGTH:
        raise ValueError(f"Report task scope id exceeds {REPORT_TASK_SCOPE_ID_MAX_LENGTH} characters")
    return text


def resolve_report_task_scope() -> tuple[str, str]:
    tenant_id = normalize_report_task_scope_id(
        os.getenv("REPORT_TASK_TENANT_ID", REPORT_TASK_DEFAULT_TENANT_ID),
        default=REPORT_TASK_DEFAULT_TENANT_ID,
    )
    owner_id = normalize_report_task_scope_id(os.getenv("REPORT_TASK_OWNER_ID", ""))
    return tenant_id, owner_id


class ReportTaskLeaseLostError(RuntimeError):
    pass


def normalize_report_task_selection(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    normalized: dict[str, str] = {}
    allowed = {
        "major_id",
        "major_title",
        "region",
        "region_area",
        "province",
        "city",
        "district",
        "position_ids",
        "position_l3_ids",
        "position_titles",
        "grade",
        "grade_label",
    }
    for key in allowed:
        text = str(value.get(key) or "").strip()
        if text:
            normalized[key] = text
    return normalized


def stable_report_task_selection_key(selection: dict[str, str]) -> str:
    return json.dumps({key: selection[key] for key in sorted(selection) if selection.get(key)}, ensure_ascii=False, separators=(",", ":"))


def parse_report_task_selection(raw: str) -> dict[str, str]:
    try:
        payload = json.loads(raw or "{}")
    except json.JSONDecodeError:
        payload = {}
    return normalize_report_task_selection(payload)


def report_task_timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def report_task_title(selection: dict[str, str]) -> str:
    major = selection.get("major_title") or "未选择专业"
    return f"{major}专业人才需求调研报告"


def report_task_grade_label(selection: dict[str, str]) -> str:
    grade_map = {"1": "本科", "2": "职本", "3": "高职", "4": "中职", "5": "技工"}
    return selection.get("grade_label") or grade_map.get(selection.get("grade", ""), "未选择层级")


def report_task_region_label(selection: dict[str, str]) -> str:
    return selection.get("city") or selection.get("province") or selection.get("region_area") or selection.get("region") or "全国"


def report_task_position_label(selection: dict[str, str]) -> str:
    raw = selection.get("position_titles") or ""
    parts = [part.strip() for part in re.split(r"[、,，]", raw) if part.strip()]
    if not parts:
        return "未限定岗位"
    if len(parts) <= 3:
        return "、".join(parts)
    return f"{'、'.join(parts[:3])}等{len(parts)}个岗位"


REPORT_TASK_TEXT_COLUMNS = (
    "selection_json",
    "title",
    "major_label",
    "grade_label",
    "region_label",
    "position_label",
    "current_step",
    "error_message",
    "report_url",
)


def report_task_text_hex_select_sql(alias: str = "t") -> str:
    return ",\n                   ".join(
        f"HEX(COALESCE({alias}.{column}, '')) AS {column}_hex"
        for column in REPORT_TASK_TEXT_COLUMNS
    )


def report_task_text_value(row: dict[str, str], key: str) -> str:
    hex_key = f"{key}_hex"
    if hex_key in row:
        return decode_mysql_hex_utf8(row.get(hex_key, ""))
    return str(row.get(key) or "")


def report_task_row_payload(row: dict[str, str], items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    selection = parse_report_task_selection(report_task_text_value(row, "selection_json"))
    progress = _safe_int(row.get("progress"), 0)
    completed_steps = _safe_int(row.get("completed_steps"), 0)
    processed_steps = _safe_int(row.get("processed_steps"), completed_steps)
    total_steps = _safe_int(row.get("total_steps"), 0)
    report_id = str(row.get("report_id") or "").strip()
    return {
        "id": report_id,
        "reportId": report_id,
        "tenantId": str(row.get("tenant_id") or REPORT_TASK_DEFAULT_TENANT_ID).strip(),
        "ownerId": str(row.get("owner_id") or "").strip(),
        "selection": selection,
        "title": report_task_text_value(row, "title").strip() or report_task_title(selection),
        "regionLabel": report_task_text_value(row, "region_label").strip() or report_task_region_label(selection),
        "majorLabel": report_task_text_value(row, "major_label").strip() or selection.get("major_title") or "未选择专业",
        "gradeLabel": report_task_text_value(row, "grade_label").strip() or report_task_grade_label(selection),
        "positionLabel": report_task_text_value(row, "position_label").strip() or report_task_position_label(selection),
        "status": str(row.get("status") or "generating").strip(),
        "progress": progress,
        "completedSteps": completed_steps,
        "processedSteps": processed_steps,
        "totalSteps": total_steps,
        "currentStep": report_task_text_value(row, "current_step").strip(),
        "error": report_task_text_value(row, "error_message").strip(),
        "cacheKey": str(row.get("selection_key") or "").strip(),
        "reportUrl": report_task_text_value(row, "report_url").strip(),
        "reportPath": "/admin/drone_data_platform_talent_demand_report_keyjobs",
        "createdAt": str(row.get("created_at") or "").strip(),
        "updatedAt": str(row.get("updated_at") or "").strip(),
        "items": items or [],
    }


SECTION_UAV_BUS_SCOPE_RULE = (
    "BusScop REGEXP '无人机|UAV|低空|通用航空|航空器|飞行器|飞控|植保飞防|无人驾驶航空器'"
)
DIRECT_ADMIN_PROVINCES = {"北京市", "上海市", "天津市", "重庆市"}
MACRO_REGION_PROVINCES: dict[str, tuple[str, ...]] = {
    "华北": ("河北省", "山西省", "山东省", "内蒙古自治区", "北京市", "天津市"),
    "东北": ("黑龙江省", "吉林省", "辽宁省"),
    "华东": ("安徽省", "江苏省", "浙江省", "上海市"),
    "华中": ("河南省", "湖北省", "湖南省", "江西省"),
    "华南": ("福建省", "广东省", "广西壮族自治区", "海南省"),
    "西南": ("云南省", "贵州省", "四川省", "西藏自治区", "重庆市"),
    "西北": ("陕西省", "甘肃省", "青海省", "宁夏回族自治区", "新疆维吾尔自治区"),
    "中国港澳台": ("台湾省", "香港特别行政区", "澳门特别行政区"),
}
SECTION_CERTIFICATE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("CAAC", ("CAAC", "民航局", "民用无人机驾驶员")),
    ("AOPA", ("AOPA",)),
    ("UTC", ("UTC",)),
    ("1+X", ("1+X", "1+x")),
    ("ASFC", ("ASFC",)),
    ("驾驶员执照", ("驾驶员执照", "无人机驾驶证", "无人机证", "执照")),
    ("操作证/合格证", ("操作证", "合格证", "飞行证", "机长证", "操控员执照")),
)
SECTION_FRONTIER_COURSES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("集群控制", ("集群控制", "集群", "蜂群")),
    ("AI识别", ("AI识别", "人工智能识别", "图像识别", "智能识别", "目标识别")),
    ("5G", ("5G", "第五代移动通信")),
)
SECTION_MAJOR_JOB_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("无人驾驶航空器", ("无人机", "飞手", "驾驶", "操控", "飞控", "系统", "测试", "结构", "工程师", "教员")),
    ("系统工程", ("无人机", "飞控", "系统", "研发", "测试", "结构", "硬件", "嵌入式", "工程师")),
    ("测绘", ("测绘", "航测", "遥感", "GIS", "地理信息", "三维建模")),
    ("操控", ("飞手", "操控", "驾驶员", "飞行", "机长", "教员", "教练")),
    ("维护", ("维护", "维修", "装调", "检修", "技术支持", "售后")),
    ("装备", ("装配", "结构", "测试", "飞控", "硬件", "嵌入式")),
    ("智联网", ("智联网", "通信", "组网", "平台运维", "调度", "监管平台")),
    ("物流", ("物流", "配送", "航线运营", "仓配", "投送", "货运", "运输", "末端配送")),
    ("安全", ("安全", "空域", "合规", "监管", "适航", "风控")),
    ("经济", ("产品经理", "运营", "销售", "市场", "项目经理", "低空经济")),
)


def strip_html_text(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    text = re.sub(r"&nbsp;|&#160;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def clean_recruitment_job_name(value: str) -> str:
    text = str(value or "")
    previous = None
    while previous != text:
        previous = text
        text = re.sub(r"（[^（）]*）", "", text)
        text = re.sub(r"\([^()]*\)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def section_course_terms(text: str) -> list[str]:
    cleaned = strip_html_text(text)
    cleaned = re.sub(r"(主要包括|包括|核心课程|基础课程|拓展课程|主干课程|专业课程|课程设置|领域的内容|具体课程由学校根据实际情况.*)", " ", cleaned)
    terms: list[str] = []
    seen: set[str] = set()
    for raw in re.split(r"[、,，;；。:：\n\r]+", cleaned):
        item = raw.strip(" .:-—（）()[]【】")
        item = re.sub(r"^(专业|课程|和|及|与)", "", item).strip()
        if not (2 <= len(item) <= 32):
            continue
        if not re.search(r"无人机|低空|航空|飞行|飞控|导航|测绘|遥感|数据|智能|识别|控制|系统|电子|机械|植保|巡检|安全|维修|装调|实训|5G|AI", item, re.IGNORECASE):
            continue
        if item not in seen:
            seen.add(item)
            terms.append(item)
    return terms


def section_collect_texts(value: Any) -> list[tuple[str, str]]:
    texts: list[tuple[str, str]] = []
    if isinstance(value, dict):
        title = str(value.get("title") or value.get("chapter_title") or "")
        content = str(value.get("content") or value.get("chapter_content") or "")
        if content:
            texts.append((title, content))
        for child_key in ("sections", "children", "items"):
            child = value.get(child_key)
            if isinstance(child, list):
                for item in child:
                    texts.extend(section_collect_texts(item))
    elif isinstance(value, list):
        for item in value:
            texts.extend(section_collect_texts(item))
    elif isinstance(value, str):
        texts.append(("", value))
    return texts


def section_course_module(title: str) -> str:
    if "基础" in title or "公共" in title:
        return "基础"
    if "核心" in title:
        return "核心"
    if "拓展" in title or "扩展" in title:
        return "拓展"
    return "未分组"


def section_major_job_keywords(major: str) -> list[str]:
    title = (major or "").strip()
    keywords: set[str] = set()
    for marker, items in SECTION_MAJOR_JOB_KEYWORDS:
        if marker in title:
            keywords.update(items)
    if not title or title in {"全专业", "全部专业"}:
        return []
    keywords.add(title)
    for token in ("技术", "工程", "应用", "专业", "与", "及"):
        title = title.replace(token, "")
    if len(title) >= 2:
        keywords.add(title)
    return sorted(keywords)


def report_scope_label(province: str = "", city: str = "", district: str = "", region: str = "") -> str:
    for value in (district, city, province, region):
        text = (value or "").strip()
        if text and text != "全国":
            return text
    return "全国"


def normalize_macro_region(raw_region: str | None) -> str:
    region = (raw_region or "").strip()
    if not region or region == "全国":
        return ""
    if region not in MACRO_REGION_PROVINCES:
        raise ValueError("invalid region")
    return region


def resolve_region_alias_scope(raw_region: str | None, raw_province: str | None) -> tuple[str, str]:
    region = (raw_region or "").strip()
    province = (raw_province or "").strip()
    if region and region not in MACRO_REGION_PROVINCES and region != "全国":
        region_as_province = PROVINCE_SHORT_TO_FULL.get(region, region)
        if region_as_province in TALENT_DEMAND_PROVINCE_WHITELIST:
            return "", province or region_as_province
        if province:
            return "", province
    return region, province


def macro_region_province_aliases(provinces: tuple[str, ...]) -> set[str]:
    aliases: set[str] = set()
    for province in provinces:
        aliases.add(province)
        aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
    return aliases


def macro_region_for_province(province: str) -> tuple[str, tuple[str, ...]]:
    normalized = PROVINCE_SHORT_TO_FULL.get((province or "").strip(), (province or "").strip())
    for region, provinces in MACRO_REGION_PROVINCES.items():
        if normalized in provinces:
            return region, provinces
    return "", ()


def normalize_report_scope(
    raw_region: str | None = None,
    raw_province: str | None = None,
    raw_city: str | None = None,
    raw_district: str | None = None,
) -> dict[str, Any]:
    region = normalize_macro_region(raw_region)
    province, city, district = normalize_sample_scope(raw_province, raw_city, raw_district)
    region_provinces: tuple[str, ...] = ()
    if not province and region:
        region_provinces = MACRO_REGION_PROVINCES[region]
    return {
        "region": region or ("全国" if not province else ""),
        "province": province,
        "city": city,
        "district": district,
        "regionProvinces": region_provinces,
        "scopeLabel": report_scope_label(
            province,
            format_talent_demand_city_scope(city) if city else "",
            district,
            region or "全国",
        ),
    }


def normalize_talent_demand_scope(
    raw_region: str | None = None,
    raw_province: str | None = None,
    raw_city: str | None = None,
    raw_district: str | None = None,
) -> dict[str, Any]:
    raw_region_text = (raw_region or "").strip()
    region = raw_region_text if raw_region_text in MACRO_REGION_PROVINCES else ""
    if region:
        return {
            "region": region,
            "province": "",
            "city": "",
            "district": "",
            "regionProvinces": MACRO_REGION_PROVINCES[region],
            "scopeLabel": report_scope_label("", "", "", region),
        }
    raw_province_text = (raw_province or "").strip()
    province = PROVINCE_SHORT_TO_FULL.get(raw_province_text, raw_province_text)
    if province == "全国" or province not in TALENT_DEMAND_PROVINCE_WHITELIST:
        province = ""
    city = normalize_talent_demand_city(raw_city or "")
    district = (raw_district or "").strip()

    city_inferred_province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
    if city and not province:
        if city_inferred_province in TALENT_DEMAND_PROVINCE_WHITELIST:
            province = city_inferred_province
        else:
            city = ""
            district = ""
    elif province and city and city_inferred_province and city_inferred_province != province:
        city = ""
        district = ""
    if district and not province:
        district = ""

    region_provinces: tuple[str, ...] = ()
    if not province and region:
        region_provinces = MACRO_REGION_PROVINCES[region]
    return {
        "region": region or ("全国" if not province else ""),
        "province": province,
        "city": city,
        "district": district,
        "regionProvinces": region_provinces,
        "scopeLabel": report_scope_label(
            province,
            format_talent_demand_city_scope(city) if city else "",
            district,
            region or "全国",
        ),
    }


def normalize_sample_scope(raw_province: str | None, raw_city: str | None, raw_district: str | None = None) -> tuple[str, str, str]:
    province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
    if province == "全国":
        province = ""
    city = normalize_talent_demand_city(raw_city or "")
    district = (raw_district or "").strip()
    if city and not province:
        raise ValueError("city requires province")
    if district and not province:
        raise ValueError("district requires province")
    if province and city:
        inferred = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
        if inferred and inferred != province:
            raise ValueError("city does not match the provided province")
    return province, city, district


def enterprise_region_where(
    province: str = "",
    city: str = "",
    district: str = "",
    region_provinces: tuple[str, ...] = (),
) -> str:
    clauses: list[str] = []
    if province:
        aliases = {province}
        aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
        clauses.append("(" + " OR ".join(f"ProvNm = {mysql_string_literal(alias)}" for alias in sorted(aliases)) + ")")
    elif region_provinces:
        aliases = macro_region_province_aliases(region_provinces)
        clauses.append("(" + " OR ".join(f"ProvNm = {mysql_string_literal(alias)}" for alias in sorted(aliases)) + ")")
    if city:
        city_scope = format_talent_demand_city_scope(city)
        if province in DIRECT_ADMIN_PROVINCES:
            if district:
                clauses.append(
                    "("
                    f"CityNm = {mysql_string_literal(district)} OR Area = {mysql_string_literal(province + district)} OR Area LIKE {mysql_string_literal('%' + district + '%')}"
                    ")"
                )
        else:
            clauses.append("(" + " OR ".join(
                f"CityNm = {mysql_string_literal(value)}"
                for value in sorted({city, city_scope})
                if value
            ) + ")")
            if district:
                clauses.append(f"(Area LIKE {mysql_string_literal('%' + district + '%')})")
    elif district:
        clauses.append(f"(Area LIKE {mysql_string_literal('%' + district + '%')} OR CityNm = {mysql_string_literal(district)})")
    return "WHERE " + " AND ".join(clauses) if clauses else ""


def enterprise_count_path_specs(scope: dict[str, Any]) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = [
        {"label": "全国", "scopeType": "national", "province": "", "city": "", "district": "", "regionProvinces": ()}
    ]
    region = str(scope.get("region") or "")
    province = str(scope.get("province") or "")
    city = str(scope.get("city") or "")
    district = str(scope.get("district") or "")
    region_provinces = tuple(scope.get("regionProvinces") or ())
    if region and region != "全国":
        macro_provinces = region_provinces or MACRO_REGION_PROVINCES.get(region, ())
        if not macro_provinces:
            return specs
        specs.append(
            {
                "label": f"{region}大区",
                "scopeType": "macro_region",
                "province": "",
                "city": "",
                "district": "",
                "regionProvinces": macro_provinces,
            }
        )
    elif province:
        region_name, macro_provinces = macro_region_for_province(province)
        if region_name and macro_provinces:
            specs.append(
                {
                    "label": f"{region_name}大区",
                    "scopeType": "macro_region",
                    "province": "",
                    "city": "",
                    "district": "",
                    "regionProvinces": macro_provinces,
                }
            )
    if province:
        specs.append(
            {"label": province, "scopeType": "province", "province": province, "city": "", "district": "", "regionProvinces": ()}
        )
    if city:
        specs.append(
            {
                "label": city,
                "scopeType": "city",
                "province": province,
                "city": city,
                "district": "",
                "regionProvinces": (),
            }
        )
    if district:
        specs.append(
            {
                "label": district,
                "scopeType": "district",
                "province": province,
                "city": city,
                "district": district,
                "regionProvinces": (),
            }
        )
    return specs


def empty_sample_distribution_payload(scope: dict[str, Any], warning: str) -> dict[str, Any]:
    path_rows = [
        {"label": str(spec["label"]), "count": 0, "scopeType": str(spec["scopeType"]), "percent": 0}
        for spec in enterprise_count_path_specs(scope)
    ]
    return {
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "scope": {
            "region": scope["region"],
            "province": scope["province"] or None,
            "city": format_talent_demand_city_scope(str(scope["city"])) if scope["city"] else None,
            "district": scope["district"] or None,
            "regionProvinces": list(scope["regionProvinces"]),
        },
        "scopeLabel": scope["scopeLabel"],
        "source": {
            "database": "lengjing",
            "table": "resset_lecocompinduinfo",
            "warning": warning,
        },
        "total": 0,
        "enterpriseTotal": 0,
        "enterpriseTypeTotal": 0,
        "enterpriseTypeMatchesTotal": True,
        "chainDistributionTotal": 0,
        "chainTotal": 0,
        "chainUnclassifiedTotal": 0,
        "unknownChainCount": 0,
        "chainClassifiedTotal": 0,
        "chainMatchesEnterpriseTotal": True,
        "jobSampleCount": 0,
        "chartRows": path_rows,
        "detailRows": [],
        "chainDistribution": [],
        "industryChainRows": [],
        "chainIndustryRows": [],
        "categoryRows": [],
        "provinces": [],
        "enterpriseTypes": [],
        "warning": warning,
    }


def empty_regional_industry_map_payload(scope: dict[str, Any], warning: str) -> dict[str, Any]:
    path_rows = [
        {"label": str(spec["label"]), "count": 0, "scopeType": str(spec["scopeType"]), "percent": 0}
        for spec in enterprise_count_path_specs(scope)
    ]
    return {
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        "scope": {
            "region": scope["region"],
            "province": scope["province"] or None,
            "city": format_talent_demand_city_scope(str(scope["city"])) if scope["city"] else None,
            "district": scope["district"] or None,
            "regionProvinces": list(scope["regionProvinces"]),
        },
        "scopeLabel": scope["scopeLabel"],
        "source": {
            "database": "lengjing",
            "table": "resset_lecocompinduinfo",
            "warning": warning,
        },
        "total": 0,
        "enterpriseTotal": 0,
        "chartRows": path_rows,
        "selectionPathRows": path_rows,
        "provinces": [],
        "warning": warning,
    }


def job_row_matches_scope(
    row: dict[str, str],
    province: str = "",
    city: str = "",
    district: str = "",
    region_provinces: tuple[str, ...] = (),
) -> bool:
    if not province and not city and not district and not region_provinces:
        return True
    raw_province = row.get("raw_province", "")
    raw_city = row.get("raw_city", "")
    row_province = resolve_talent_demand_row_province(raw_province, raw_city)
    if province and row_province != province:
        return False
    if not province and region_provinces and row_province not in set(region_provinces):
        return False
    row_city = normalize_talent_demand_city(raw_city)
    if city and row_city != city:
        return False
    row_county = (row.get("raw_county") or "").strip()
    if district and row_county not in _region_aliases(district):
        return False
    return True


def talent_demand_scope_where_sql(
    table_alias: str,
    *,
    province: str = "",
    city: str = "",
    district: str = "",
    region_provinces: tuple[str, ...] = (),
) -> str:
    """Push the report region scope into SQL before Python fallback aggregation."""
    clauses: list[str] = []
    if province:
        province_aliases = sorted(_region_aliases(province))
        province_sql = [f"TRIM({table_alias}.province) IN ({', '.join(mysql_string_literal(item) for item in province_aliases)})"]
        province_city_aliases = sorted({
            city_name
            for city_name, mapped_province in CITY_TO_PROVINCE.items()
            if mapped_province == province and city_name
        })
        if province_city_aliases:
            province_sql.append(f"TRIM({table_alias}.city) IN ({', '.join(mysql_string_literal(item) for item in province_city_aliases)})")
        clauses.append("(" + " OR ".join(province_sql) + ")")
    elif region_provinces:
        region_aliases = sorted({
            alias
            for item in region_provinces
            for alias in _region_aliases(item)
        })
        region_city_aliases = sorted({
            city_name
            for city_name, mapped_province in CITY_TO_PROVINCE.items()
            if mapped_province in region_provinces and city_name
        })
        region_sql = []
        if region_aliases:
            region_sql.append(f"TRIM({table_alias}.province) IN ({', '.join(mysql_string_literal(item) for item in region_aliases)})")
        if region_city_aliases:
            region_sql.append(f"TRIM({table_alias}.city) IN ({', '.join(mysql_string_literal(item) for item in region_city_aliases)})")
        if region_sql:
            clauses.append("(" + " OR ".join(region_sql) + ")")
    if city:
        city_aliases = sorted(_region_aliases(format_talent_demand_city_scope(city)) | _region_aliases(city) | {normalize_talent_demand_city(city)})
        clauses.append(f"TRIM({table_alias}.city) IN ({', '.join(mysql_string_literal(item) for item in city_aliases if item)})")
    if district:
        district_aliases = sorted(_region_aliases(district))
        clauses.append(f"TRIM({table_alias}.county) IN ({', '.join(mysql_string_literal(item) for item in district_aliases if item)})")
    return (" AND " + " AND ".join(clauses)) if clauses else ""


def section_job_keyword_where(major: str, fields_sql: str) -> str:
    keywords = section_major_job_keywords(major)
    if not keywords:
        return ""
    clauses = [f"{fields_sql} LIKE {mysql_string_literal('%' + keyword + '%')}" for keyword in keywords]
    return " AND (" + " OR ".join(clauses) + ")"


def split_query_list(value: str | None) -> list[str]:
    items: list[str] = []
    seen: set[str] = set()
    for raw in re.split(r"[,，、;；\n\r]+", value or ""):
        item = raw.strip()
        if item and item not in seen:
            seen.add(item)
            items.append(item)
    return items


def split_query_ints(value: str | None) -> list[int]:
    ids: list[int] = []
    seen: set[int] = set()
    for item in split_query_list(value):
        try:
            number = int(item)
        except ValueError:
            continue
        if number > 0 and number not in seen:
            seen.add(number)
            ids.append(number)
    return ids


def sql_int_list(values: list[int]) -> str:
    return ", ".join(str(int(value)) for value in values if int(value) > 0)


def position_relation_filter_sql(
    position_ids: list[int] | None = None,
    l1_ids: list[int] | None = None,
    l2_ids: list[int] | None = None,
    l3_ids: list[int] | None = None,
) -> str:
    clauses: list[str] = ["match_confidence > 0"]
    all_position_ids = [*list(position_ids or ()), *list(l3_ids or ())]
    if all_position_ids:
        clauses.append(f"l3_position_id IN ({sql_int_list(all_position_ids)})")
    if l1_ids:
        clauses.append(f"l1_position_id IN ({sql_int_list(l1_ids)})")
    if l2_ids:
        clauses.append(f"l2_position_id IN ({sql_int_list(l2_ids)})")
    return " AND ".join(clauses)


def job_title_selection_filter_sql(raw_position_titles: str | None, field_sql: str) -> str:
    titles = [clean_recruitment_job_name(item) or item for item in split_query_list(raw_position_titles)]
    titles = [item for item in titles if item]
    if not titles:
        return ""
    clauses: list[str] = []
    for title in titles:
        literal = mysql_string_literal(title)
        like_literal = mysql_string_literal(f"%{title}%")
        clauses.append(f"(TRIM({field_sql}) = {literal} OR {field_sql} LIKE {like_literal})")
    return " AND (" + " OR ".join(clauses) + ")"


def has_structured_position_filter(
    position_ids: list[int] | None = None,
    l1_ids: list[int] | None = None,
    l2_ids: list[int] | None = None,
    l3_ids: list[int] | None = None,
) -> bool:
    return bool(position_ids or l1_ids or l2_ids or l3_ids)


def section_job_title_match_score(title: str, major: str) -> int:
    if not major:
        return 0
    title_text = (title or "").strip()
    if not title_text:
        return 0
    score = 0
    for keyword in section_major_job_keywords(major):
        if keyword and keyword in title_text:
            score += 10 + min(len(keyword), 6)
    if "物流" in major and re.search(r"物流|配送|投送|货运|运输|仓配|末端", title_text):
        score += 100
    if "测绘" in major and re.search(r"测绘|航测|遥感|GIS|地理信息|三维建模", title_text, re.IGNORECASE):
        score += 100
    if "安全" in major and re.search(r"安全|应急|救援|消防|监管|反制|适航|空域", title_text):
        score += 100
    if "智联网" in major and re.search(r"智联网|通信|组网|平台|调度|机库|运维", title_text):
        score += 100
    if ("装备" in major or "飞行器工程" in major or "工程技术" in major) and re.search(r"装配|装调|结构|测试|维修|维护|飞控|硬件|工程师", title_text):
        score += 100
    if ("操控" in major or "应用" in major) and re.search(r"飞手|驾驶|操控|教员|培训|植保|巡检|航拍|作业", title_text):
        score += 100
    if ("经济" in major or "管理" in major) and re.search(r"运营|产品|项目|市场|销售|园区|招商|低空经济", title_text):
        score += 100
    return score


def rank_talent_demand_titles_for_major(title_counts: dict[str, int], major: str) -> list[dict[str, Any]]:
    if not major:
        return rank_talent_demand_titles(title_counts)
    ranked = []
    matched_items = [
        (title, count, section_job_title_match_score(title, major))
        for title, count in title_counts.items()
    ]
    sorted_items = sorted(
        (item for item in matched_items if item[2] > 0),
        key=lambda item: (-item[1], item[0]),
    )
    for rank, (title, count, score) in enumerate(sorted_items, start=1):
        ranked.append(
            {
                "title": title,
                "jobName": title,
                "cleanJobName": title,
                "rawTitle": title,
                "rawJobName": title,
                "count": count,
                "rank": len(ranked) + 1,
                "score": score,
                "match_score": score,
            }
        )
    return ranked


def filter_zero_match_job_counts(title_counts: dict[str, int], major: str) -> dict[str, int]:
    if not (major or "").strip():
        return title_counts
    return {
        title: count
        for title, count in title_counts.items()
        if section_job_title_match_score(title, major) > 0
    }


def talent_rank_responsibility_from_title(title: str) -> str:
    text = (title or "").strip()
    if not text:
        return "负责岗位相关业务执行、过程协同与结果交付。"
    if re.search(r"飞手|驾驶|操控|飞行员|驾驶员", text):
        return "负责无人机飞行作业、航线执行、现场安全检查与飞行数据回收。"
    if re.search(r"教员|教练|教师|培训|老师", text):
        return "负责无人机课程教学、实操训练、学员考核与训练安全管理。"
    if re.search(r"测试|质检|检验|试验", text):
        return "负责无人机系统测试、故障复现、质量验证与测试报告输出。"
    if re.search(r"运维|维护|维修|售后|保障", text):
        return "负责设备巡检维护、故障处理、现场保障与运行记录整理。"
    if re.search(r"算法|视觉|感知|导航|控制|飞控", text):
        return "负责低空智能算法、飞控导航或感知模型研发、调试与性能优化。"
    if re.search(r"产品|经理|方案|售前", text):
        return "负责低空业务需求分析、产品方案设计、客户沟通与项目落地支持。"
    if re.search(r"销售|市场|商务|客户", text):
        return "负责客户拓展、低空业务商机跟进、方案推介与合同转化支持。"
    if re.search(r"研发|工程师|开发|架构|系统", text):
        return "负责低空相关系统研发、功能实现、技术联调与工程交付。"
    if re.search(r"测绘|遥感|巡检|航测|建模", text):
        return "负责无人机测绘巡检任务执行、数据采集处理与成果交付。"
    if re.search(r"运营|调度|指挥|服务中心", text):
        return "负责低空运营组织、任务调度、资源协调与运行数据跟踪。"
    return "负责岗位相关业务执行、过程协同与结果交付。"


def parse_position_profile_points(value: Any) -> list[str]:
    text = str(value or "").strip()
    if not text or text.upper() == "NULL":
        return []
    try:
        payload = json.loads(text)
        if isinstance(payload, list):
            return [str(item).strip() for item in payload if str(item or "").strip()]
    except Exception:
        pass
    return [item.strip() for item in re.split(r"[;\n；]+", text) if item.strip()]


def normalize_position_profile_title(title: str) -> str:
    return re.sub(r"\s+", "", clean_recruitment_job_name(title) or title or "").strip()


def position_profile_text(*values: Any) -> str:
    for value in values:
        text = str(value or "").strip()
        if text and text.upper() != "NULL":
            return text
    return ""


def position_profile_from_row(row: dict[str, str]) -> dict[str, Any]:
    decoded_row = dict(row)
    for field in POSITION_PROFILE_TEXT_FIELDS:
        hex_key = f"{field}_hex"
        if hex_key in row:
            decoded_row[field] = decode_mysql_hex_utf8(row.get(hex_key, ""))
    row = decoded_row
    job_duty_points = parse_position_profile_points(row.get("job_duty_points"))
    return {
        "positionId": _safe_int(position_profile_text(row.get("position_id"), row.get("id"))),
        "positionTitle": position_profile_text(row.get("position_title"), row.get("title")),
        "positionType": position_profile_text(row.get("position_type"), row.get("type"), row.get("category")),
        "jobDutyShort": (
            position_profile_text(row.get("job_duty_short"), row.get("responsibility"))
            or (job_duty_points[0] if job_duty_points else "")
        ),
        "jobDutyPoints": job_duty_points,
        "knowledgePoints": parse_position_profile_points(row.get("knowledge_points")),
        "skillFlightPoints": parse_position_profile_points(row.get("skill_flight_points")),
        "skillMaintenancePoints": parse_position_profile_points(row.get("skill_maintenance_points")),
        "skillDataPoints": parse_position_profile_points(row.get("skill_data_points")),
        "skillApplicationPoints": parse_position_profile_points(row.get("skill_application_points")),
        "skillSoftPoints": parse_position_profile_points(row.get("skill_soft_points")),
        "qualitySafetyPoints": parse_position_profile_points(row.get("quality_safety_points")),
        "qualityResponsibilityPoints": parse_position_profile_points(row.get("quality_responsibility_points")),
        "qualityRigorPoints": parse_position_profile_points(row.get("quality_rigor_points")),
        "qualityResiliencePoints": parse_position_profile_points(row.get("quality_resilience_points")),
        "qualityTeamworkPoints": parse_position_profile_points(row.get("quality_teamwork_points")),
        "certificateText": position_profile_text(row.get("certificate_text")),
        "sourceNotes": position_profile_text(row.get("source_notes")),
        "updatedAt": position_profile_text(row.get("updated_at")),
    }


def report_task_position_profile_expectations(step: dict[str, Any]) -> tuple[list[int], list[str]]:
    query = parse_qs(urlparse(str(step.get("url") or "")).query)
    body = step.get("body") if isinstance(step.get("body"), dict) else {}
    raw_ids = query_position_ids(query) or str(
        body.get("position_ids") or body.get("position_l3_ids") or ""
    ).strip()
    raw_titles = (
        query.get("position_titles", [""])[0].strip()
        or query.get("job_titles", [""])[0].strip()
        or query.get("jobs", [""])[0].strip()
        or str(body.get("position_titles") or body.get("job_titles") or body.get("jobs") or "").strip()
    )
    return split_query_ints(raw_ids), split_query_list(raw_titles)


def ensure_talent_demand_rank_totals(payload: dict[str, Any]) -> dict[str, Any]:
    if isinstance(payload.get("total"), dict):
        return payload
    national_total = sum(int(item.get("count") or 0) for item in payload.get("national", []) if isinstance(item, dict))
    national_total += sum(int(item.get("nationalCount") or 0) for item in payload.get("otherTitles", []) if isinstance(item, dict))
    regional_total = sum(int(item.get("count") or 0) for item in payload.get("regional", []) if isinstance(item, dict))
    payload["total"] = {
        "nationalJobCount": national_total,
        "regionalJobCount": regional_total,
    }
    return payload


def section_amount_display(amount: str | None, unit: str | None) -> str | None:
    amount_text = (amount or "").strip()
    unit_text = (unit or "").strip()
    if not amount_text or amount_text.upper() == "NULL":
        return None
    if "未披露" in amount_text:
        return "未披露"
    if unit_text and unit_text.upper() != "NULL" and unit_text not in amount_text:
        return f"{amount_text} {unit_text}"
    return amount_text


def section_null_if_blank(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text or text.upper() == "NULL":
        return None
    return text


def section_sample_limit(value: str | None, limit: int = 500) -> str | None:
    text = section_null_if_blank(value)
    if text is None:
        return None
    return text if len(text) <= limit else text[:limit] + "..."


def clean_school_sample_field(value: str) -> str:
    text = (value or "").strip()
    if not text or text.upper() == "NULL":
        return ""
    text = re.sub(r"【\s*来源[:：].*?】", "", text)
    text = re.sub(r"\s+", " ", text).strip(" ，,；;。")
    return text


def clean_uav_school_detail_field(value: Any) -> str:
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text or text.upper() == "NULL":
        return ""
    source_patterns = (
        r"(?:source\s*=\s*)?【\s*来源\s*[:：].*?】",
        r"(?:source\s*=\s*)?\[\s*来源\s*[:：].*?\]",
    )
    for pattern in source_patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"\bsource\s*=\s*(?=\s|[，,；;。]|$)", "", text, flags=re.IGNORECASE)
    lines = []
    for raw_line in text.split("\n"):
        line = re.sub(r"[\t\f\v ]+", " ", raw_line).strip(" ，,；;")
        if line:
            lines.append(line)
    return "\n".join(lines).strip()


def extract_uav_teacher_team(value: Any) -> str:
    text = str(value or "")
    pattern = re.compile(
        re.escape(UAV_TEACHER_REMARK_START)
        + r"\s*(.*?)\s*"
        + re.escape(UAV_TEACHER_REMARK_END),
        re.DOTALL,
    )
    match = pattern.search(text)
    return clean_uav_school_detail_field(match.group(1) if match else "")


def compose_uav_school_detail_text(parts: list[tuple[str, Any]]) -> str:
    rows: list[str] = []
    for label, value in parts:
        text = clean_uav_school_detail_field(value)
        if text:
            rows.append(f"{label}：{text}")
    return "\n".join(rows)


def talent_demand_province_where_clause(province: str) -> str:
    if not province:
        return ""
    province_aliases = {province}
    province_aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
    city_aliases = {city for city, full in CITY_TO_PROVINCE.items() if full == province}
    province_literals = ", ".join(mysql_string_literal(alias) for alias in sorted(province_aliases))
    clauses = [f"COALESCE(NULLIF(TRIM(province), ''), '') IN ({province_literals})"]
    if city_aliases:
        city_literals = ", ".join(mysql_string_literal(alias) for alias in sorted(city_aliases))
        clauses.append(f"COALESCE(NULLIF(TRIM(city), ''), '') IN ({city_literals})")
    return " AND (" + " OR ".join(clauses) + ")"


def selected_region_scope_label(province: str = "", city: str = "", district: str = "") -> str:
    parts: list[str] = []
    for value in (province, city, district):
        item = (value or "").strip()
        if not item or item == "全国" or item in parts:
            continue
        parts.append(item)
    return "".join(parts) if parts else "全国"


def _region_aliases(value: str) -> set[str]:
    text = (value or "").strip()
    if not text:
        return set()
    aliases = {text}
    short = re.sub(r"(省|市|壮族自治区|回族自治区|维吾尔自治区|自治区|特别行政区|区|县)$", "", text)
    if short:
        aliases.add(short)
        if text.endswith(("区", "县")):
            aliases.add(short + text[-1])
        else:
            aliases.add(short + "市")
    full = PROVINCE_SHORT_TO_FULL.get(text)
    if full:
        aliases.add(full)
    aliases.update(alias for alias, full_name in PROVINCE_SHORT_TO_FULL.items() if full_name == text)
    return {alias for alias in aliases if alias}


def _resolve_salary_province(raw_province: str | None) -> str:
    province, _city = resolve_talent_demand_query_scope(raw_province or "", "")
    if (raw_province or "").strip() and not province:
        raise ValueError("invalid province")
    return province


def decode_mysql_hex_utf8(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        return bytes.fromhex(raw).decode("utf-8")
    except ValueError:
        return ""


def resolve_mysql_client(candidates: list[Path]) -> Path | str:
    explicit = os.getenv("SAMPLE_DB_MYSQL") or os.getenv("LENGJING_MYSQL")
    if explicit:
        return Path(explicit)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    for executable in ("mysql", "mariadb"):
        found = shutil.which(executable)
        if found:
            return found
    raise FileNotFoundError("找不到 MySQL/MariaDB 客户端，请安装 mysql-client 或设置 SAMPLE_DB_MYSQL")


def load_application_fields_cache() -> dict[str, str]:
    if not APPLICATION_FIELDS_CACHE_FILE.exists():
        return {}
    try:
        data = json.loads(APPLICATION_FIELDS_CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if isinstance(v, str) and v.strip()}


def save_application_fields_cache(cache: dict[str, str]) -> None:
    APPLICATION_FIELDS_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    APPLICATION_FIELDS_CACHE_FILE.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_dify_sections_cache() -> dict[str, str]:
    if not DIFY_SECTIONS_CACHE_FILE.exists():
        return {}
    try:
        data = json.loads(DIFY_SECTIONS_CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if isinstance(v, str) and v.strip()}


def save_dify_sections_cache(cache: dict[str, str]) -> None:
    DIFY_SECTIONS_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    DIFY_SECTIONS_CACHE_FILE.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8"
    )


_MARKDOWN_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)")
_CONTENT_TYPE_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
    "image/bmp": ".bmp",
}


def _dify_image_public_url(filename: str) -> str:
    base = os.getenv("DIFY_IMAGE_PUBLIC_BASE", "http://127.0.0.1:8765").rstrip("/")
    return f"{base}/api/dify/image/{filename}"


def _dify_file_url(url: str) -> str:
    if not url.startswith("/"):
        return url
    api_base = DIFY_API_BASE.rstrip("/")
    if api_base.endswith("/v1"):
        api_base = api_base[:-3]
    return f"{api_base}{url}"


def _ascii_safe_url(url: str) -> str:
    """Percent-encode non-ASCII characters in URL path/query so urllib can send it."""
    from urllib.parse import quote, urlsplit, urlunsplit

    parts = urlsplit(url)
    safe_path = quote(parts.path, safe="/%")
    safe_query = quote(parts.query, safe="=&%")
    return urlunsplit((parts.scheme, parts.netloc, safe_path, safe_query, parts.fragment))


def _localize_image(url: str, timeout: float = 30.0) -> str | None:
    """Download a remote image and return its locally-served URL.

    Returns None when the download fails; caller keeps the original markdown intact.
    """
    import hashlib
    import urllib.request

    url = _dify_file_url(url)
    if not url.startswith(("http://", "https://")):
        return None
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:24]
    APPLICATION_FIELDS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    existing = list(APPLICATION_FIELDS_IMAGES_DIR.glob(f"{digest}.*"))
    if existing:
        return _dify_image_public_url(existing[0].name)
    try:
        req = urllib.request.Request(_ascii_safe_url(url), headers={"User-Agent": "talent-demand-report/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ct = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            data = resp.read()
    except Exception:  # noqa: BLE001 - image is optional, log and keep original URL.
        traceback.print_exc()
        return None
    ext = _CONTENT_TYPE_EXT.get(ct)
    if not ext:
        suffix = Path(urlparse(url).path).suffix.lower()
        ext = suffix if suffix in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp"} else ".bin"
    filename = f"{digest}{ext}"
    (APPLICATION_FIELDS_IMAGES_DIR / filename).write_bytes(data)
    return _dify_image_public_url(filename)


def localize_markdown_images(markdown: str) -> str:
    def repl(match: re.Match[str]) -> str:
        alt, url, title = match.group(1), match.group(2), match.group(3)
        local = _localize_image(url)
        if not local:
            if "117.33.247.196:5300/files/" in url or url.startswith("/files/"):
                caption = (alt or title or "图片").strip()
                return f"*图片说明：{caption}（原图链接已失效）*"
            return match.group(0)
        title_part = f' "{title}"' if title else ""
        return f"![{alt}]({local}{title_part})"

    return _MARKDOWN_IMAGE_RE.sub(repl, markdown)


def _report_snapshot_asset_component(value: str, label: str) -> str:
    text = str(value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", text):
        raise ReportSnapshotError(f"invalid report snapshot {label}")
    return text


def _dify_local_image_name(url: str) -> str | None:
    from urllib.parse import unquote

    path = unquote(urlparse(url).path)
    prefix = "/api/dify/image/"
    if not path.startswith(prefix):
        return None
    raw_name = path[len(prefix):]
    name = Path(raw_name).name
    if not name or raw_name != name or not re.fullmatch(r"[A-Za-z0-9._-]+", name):
        return None
    return name


def _report_snapshot_task_dir(report_id: str) -> Path:
    safe_report_id = _report_snapshot_asset_component(report_id, "report id")
    root = REPORT_SNAPSHOT_FILES_DIR.resolve()
    target = (root / safe_report_id).resolve()
    if root not in target.parents:
        raise ReportSnapshotError("report snapshot file path escaped its root")
    return target


def _report_snapshot_bundle_paths(report_id: str) -> tuple[Path, Path]:
    task_dir = _report_snapshot_task_dir(report_id)
    stem = f"snapshot-bundle.v{REPORT_SNAPSHOT_BUNDLE_VERSION}"
    return task_dir / f"{stem}.json.gz", task_dir / f"{stem}.meta.json"


def _report_snapshot_bundle_lock(report_id: str) -> threading.Lock:
    safe_report_id = _report_snapshot_asset_component(report_id, "report id")
    with REPORT_SNAPSHOT_BUNDLE_LOCK:
        return REPORT_SNAPSHOT_BUNDLE_LOCKS.setdefault(safe_report_id, threading.Lock())


def _report_snapshot_file_public_url(report_id: str, item_key: str, filename: str) -> str:
    from urllib.parse import quote

    base = os.getenv(
        "REPORT_SNAPSHOT_FILE_PUBLIC_BASE",
        os.getenv("DIFY_IMAGE_PUBLIC_BASE", "http://127.0.0.1:8765"),
    ).rstrip("/")
    parts = (report_id, item_key, filename)
    encoded_path = "/".join(quote(part, safe="") for part in parts)
    return f"{base}/api/talent-report/task/snapshot/file/{encoded_path}"


def snapshot_report_task_payload_assets(report_id: str, item_key: str, payload: Any) -> Any:
    if not item_key.startswith("dify-") or not isinstance(payload, dict):
        return payload
    answer = str(payload.get("answer") or "")
    if not answer or not _MARKDOWN_IMAGE_RE.search(answer):
        return payload

    safe_item_key = _report_snapshot_asset_component(item_key, "item key")
    target_dir = (_report_snapshot_task_dir(report_id) / safe_item_key).resolve()
    report_dir = _report_snapshot_task_dir(report_id)
    if report_dir not in target_dir.parents:
        raise ReportSnapshotError("report snapshot item path escaped its task directory")
    files: list[dict[str, Any]] = []

    def repl(match: re.Match[str]) -> str:
        alt, original_url, title = match.group(1), match.group(2), match.group(3)
        localized_url = original_url
        filename = _dify_local_image_name(localized_url)
        if not filename:
            localized_url = _localize_image(original_url) or ""
            filename = _dify_local_image_name(localized_url)
        if not filename:
            raise ReportSnapshotError(f"{item_key} image could not be localized: {original_url[:200]}")
        source_path = (APPLICATION_FIELDS_IMAGES_DIR / filename).resolve()
        if APPLICATION_FIELDS_IMAGES_DIR.resolve() not in source_path.parents or not source_path.is_file():
            raise ReportSnapshotError(f"{item_key} localized image is missing: {filename}")
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = (target_dir / filename).resolve()
        if target_dir not in target_path.parents:
            raise ReportSnapshotError(f"{item_key} image path escaped its snapshot directory")
        if not target_path.exists() or source_path.read_bytes() != target_path.read_bytes():
            shutil.copyfile(source_path, target_path)
        data = target_path.read_bytes()
        relative_path = target_path.relative_to(REPORT_SNAPSHOT_FILES_DIR.resolve()).as_posix()
        files.append(
            {
                "name": filename,
                "relativePath": relative_path,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            }
        )
        snapshot_url = _report_snapshot_file_public_url(report_id, item_key, filename)
        title_part = f' "{title}"' if title else ""
        return f"![{alt}]({snapshot_url}{title_part})"

    localized_answer = _MARKDOWN_IMAGE_RE.sub(repl, answer)
    result = dict(payload)
    result["answer"] = localized_answer
    result["snapshotFiles"] = files
    return result


def ensure_cached_markdown_images(cache: dict[str, str], save_cache: Any) -> dict[str, str]:
    changed = False
    normalized: dict[str, str] = {}
    for key, value in cache.items():
        localized = localize_markdown_images(value)
        normalized[key] = localized
        if localized != value:
            changed = True
    if changed:
        try:
            save_cache(normalized)
        except OSError:
            traceback.print_exc()
    return normalized


def call_dify_chat(query: str, timeout: float = 180.0) -> str:
    import urllib.request
    import urllib.error

    payload = json.dumps(
        {
            "inputs": {},
            "query": query,
            "response_mode": "blocking",
            "user": "talent-demand-report",
        },
        ensure_ascii=False,
    ).encode("utf-8")
    url = f"{DIFY_API_BASE.rstrip('/')}/chat-messages"
    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {DIFY_API_KEY}",
            "Content-Type": "application/json; charset=utf-8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
    parsed = json.loads(body)
    answer = parsed.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError(f"Dify 返回缺少 answer 字段: {body[:200]}")
    return localize_markdown_images(answer)


SURVEY_PURPOSE_PROMPT_TEMPLATE = """你是一名职业教育专业设置可行性研究报告撰写专家。请根据以下参数，为报告章节“1.1.3 调研目的”生成一段正式、严谨的中文段落。

【参数】
- 地区：{{region}}
- 专业名称：{{major_name}}
- 院校名称：{{school_name}}
- 调研背景关键词：{{background_keywords}}
- 成果用途：{{use_cases}}

【写作任务】
围绕 {{region}} 产业发展背景、低空经济布局和 {{major_name}} 专业建设需求，说明本次调研旨在系统摸清相关产业发展现状、区域低空经济布局、企业岗位需求和院校专业建设情况；岗位需求部分必须明确覆盖无人机飞行操控、装调检修、行业应用、数据处理、系统运维等具体岗位类型；成果用途需体现为 {{major_name}} 专业增设、人才培养方案优化、课程体系重构、实训条件建设和校企合作机制完善提供数据支撑。

【结构要求】
按“调研背景 → 调研目标 → 预期成果/用途”的顺序组织，但必须写成一个连贯自然段，不要分点。

【输出约束】
1. 只输出正文段落，不输出标题、引言、编号、Markdown 或解释说明。
2. 字数控制在 150-250 个中文字符。
3. 语体保持学术报告风格，正式、客观、严谨。
4. 不得编造具体数据、企业名称、政策名称或调研结果。
5. 如果 {{school_name}} 为空、null 或未提供，不要出现院校名称，也不要出现“某校”“本校”“该校”等占位表述；如果提供院校名称，可自然写作“结合{{school_name}}专业建设实际”。
6. 避免使用“赋能”“引领”“打造高地”“标杆”等宣传化表达。
"""


def build_survey_purpose_region_label(province: str = "", city: str = "", district: str = "", legacy_region: str = "") -> str:
    return survey_purpose_region_label(province, city, district, legacy_region)


def build_survey_purpose_text(region_label: str, grade_label: str, major_title: str) -> str:
    region = (region_label or "").strip() or "所选区域"
    grade = (grade_label or "").strip() or "相关层次"
    major = (major_title or "").strip() or "相关专业"
    return (
        "本次调研的核心目的在于，立足全国低空产业快速发展的宏观背景，"
        f"系统摸清{region}低空产业链相关企业的用人需求总量、紧缺岗位结构以及人才能力要求，"
        f"同时全面了解省内{grade}院校{major}的布局设置、课程体系与实训条件、就业去向等人才供给现状。"
        "从而摸清行业现状、精准定位岗位需求、科学构建人才培养方案，"
        "为专业增设、人才培养方案调整等提供客观、量化的数据支撑和决策参考。"
    )


ADMIN_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>政策内容工作流后台</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; background: #f5f7fb; color: #172033; font-family: "Microsoft YaHei", "PingFang SC", Arial, sans-serif; }
    header { position: sticky; top: 0; z-index: 4; display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 16px 24px; border-bottom: 1px solid #dce5f2; background: rgba(255,255,255,.96); backdrop-filter: blur(10px); }
    h1 { margin: 0; font-size: 20px; line-height: 1.25; }
    h2 { margin: 0 0 12px; font-size: 16px; }
    h3 { margin: 16px 0 8px; font-size: 14px; color: #26364f; }
    main { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(320px, .65fr); gap: 14px; padding: 16px 24px 28px; }
    section { border: 1px solid #dce5f2; border-radius: 8px; background: #fff; padding: 14px; box-shadow: 0 8px 20px rgba(27, 45, 78, .05); }
    button, select { height: 34px; border: 1px solid #98bee9; border-radius: 999px; background: #edf6ff; color: #0d5fb8; font: inherit; font-weight: 800; }
    button { padding: 0 13px; cursor: pointer; }
    button:hover { background: #e1f0ff; }
    button:disabled { opacity: .58; cursor: wait; }
    select { padding: 0 28px 0 12px; }
    .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
    .muted { color: #65758d; font-size: 13px; }
    .grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
    .stat { min-height: 72px; border: 1px solid #e1e9f4; border-radius: 8px; padding: 10px; background: #fbfdff; }
    .stat b { display: block; margin-bottom: 5px; font-size: 12px; color: #65758d; }
    .stat span { display: block; font-size: 14px; font-weight: 800; word-break: break-word; }
    .steps { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
    .step { min-height: 64px; border: 1px solid #dce5f2; border-radius: 8px; padding: 10px; background: #fbfdff; }
    .step.running, .step.queued { border-color: #86b9f1; background: #eef6ff; }
    .step.done { border-color: #8fd0ad; background: #f0fff6; }
    .step.error { border-color: #ee9a9a; background: #fff2f2; }
    .step strong { display: block; font-size: 14px; }
    .step small { display: block; margin-top: 5px; color: #65758d; line-height: 1.4; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { border-bottom: 1px solid #edf2f7; padding: 8px; text-align: left; vertical-align: top; }
    th { color: #65758d; font-weight: 800; white-space: nowrap; }
    td a { color: #0d5fb8; text-decoration: none; font-weight: 700; }
    td a:hover { text-decoration: underline; }
    pre { max-height: 420px; overflow: auto; margin: 0; padding: 10px; border-radius: 8px; background: #101827; color: #dbeafe; font-size: 12px; line-height: 1.5; white-space: pre-wrap; }
    .full { grid-column: 1 / -1; }
    .stack { display: grid; gap: 14px; align-content: start; }
    .pill { display: inline-flex; align-items: center; min-height: 24px; padding: 2px 9px; border-radius: 999px; background: #eef6ff; color: #0d5fb8; font-size: 12px; font-weight: 800; }
    .actions { justify-content: flex-end; }
    .empty { padding: 14px; border: 1px dashed #ccd8e6; border-radius: 8px; color: #65758d; background: #fbfdff; }
    @media (max-width: 1120px) { main { grid-template-columns: 1fr; } .grid, .steps { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 640px) { header { align-items: flex-start; flex-direction: column; } .grid, .steps { grid-template-columns: 1fr; } main { padding: 12px; } }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>政策内容工作流后台</h1>
      <div class="muted">管理大模型检索、死链清洗、政策库、排版产物和定时刷新</div>
    </div>
    <div class="row actions">
      <button id="refreshStatus">刷新状态</button>
      <button id="runWorkflow">手动重跑完整工作流</button>
    </div>
  </header>
  <main>
    <div class="stack">
      <section>
        <h2>服务状态</h2>
        <div id="statusGrid" class="grid"></div>
      </section>
      <section>
        <h2>工作流进度</h2>
        <div id="steps" class="steps"></div>
      </section>
      <section>
        <div class="row" style="justify-content:space-between;margin-bottom:8px">
          <h2 style="margin:0">政策库预览</h2>
          <span id="storeMeta" class="pill"></span>
        </div>
        <div id="storeTables"></div>
      </section>
    </div>
    <div class="stack">
      <section>
        <h2>脚本与路径</h2>
        <div id="scriptGrid" class="grid" style="grid-template-columns:1fr"></div>
      </section>
      <section>
        <h2>输出文件</h2>
        <div id="files"></div>
      </section>
      <section>
        <div class="row" style="justify-content:space-between;margin-bottom:8px">
          <h2 style="margin:0">日志</h2>
          <select id="logSelect" aria-label="选择日志">
            <option value="server.err.log">错误日志</option>
            <option value="server.out.log">输出日志</option>
          </select>
        </div>
        <pre id="logs"></pre>
      </section>
    </div>
  </main>
  <script>
    const adminParams = new URLSearchParams(location.search);
    const tokenFromUrl = adminParams.get('token') || '';
    const adminToken = tokenFromUrl || sessionStorage.getItem('POLICY_ADMIN_TOKEN') || '';
    if (adminToken) sessionStorage.setItem('POLICY_ADMIN_TOKEN', adminToken);
    if (tokenFromUrl) {
      adminParams.delete('token');
      const cleanQuery = adminParams.toString();
      history.replaceState(null, '', location.pathname + (cleanQuery ? `?${cleanQuery}` : '') + location.hash);
    }
    function adminFetch(url, options = {}) {
      const headers = new Headers(options.headers || {});
      if (adminToken) headers.set('X-Admin-Token', adminToken);
      return fetch(url, { ...options, headers });
    }
    const steps = [
      { key: 'generate', label: '内容生成', message: '等待启动', status: '' },
      { key: 'clean', label: '死链清洗', message: '等待生成结果', status: '' },
      { key: 'layout', label: '排版整理', message: '等待清洗结果', status: '' },
      { key: 'present', label: '页面呈现', message: '等待排版结果', status: '' },
    ];
    const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
    const fmtBytes = value => {
      const n = Number(value || 0);
      if (n > 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + ' MB';
      if (n > 1024) return (n / 1024).toFixed(1) + ' KB';
      return n + ' B';
    };
    function setStep(key, status, message) {
      const step = steps.find(item => item.key === key);
      if (!step) return;
      step.status = status || '';
      step.message = message || step.message;
      renderSteps();
    }
    function renderSteps() {
      document.querySelector('#steps').innerHTML = steps.map(step => `<div class="step ${esc(step.status)}"><strong>${esc(step.label)}</strong><small>${esc(step.message)}</small></div>`).join('');
    }
    async function loadStatus() {
      const status = await adminFetch('/api/admin/status').then(r => r.json());
      const svc = status.service || {};
      const store = status.store || {};
      const scripts = status.scripts || {};
      const nextMin = Math.round((svc.nextRunSeconds || 0) / 60);
      document.querySelector('#statusGrid').innerHTML = [
        ['服务地址', `http://${svc.host}:${svc.port}`],
        ['模型', svc.model || '-'],
        ['API Key', svc.apiKeyConfigured ? '已配置' : '未配置'],
        ['计划刷新', `每天 ${svc.scheduleHour}:00，约 ${nextMin} 分钟后`],
        ['政策库', svc.storeExists ? '已创建' : '未创建'],
        ['库更新时间', store.storeUpdatedAt || '-'],
        ['本次展示', `${store.policyCount || 0} 条（每类最多 ${svc.displayRowsPerCategory || 10} 条）`],
        ['分类库存', `${store.storePolicyCount || 0} 条（每类最多 ${svc.storeRowsPerCategory || 30} 条）`],
      ].map(([k,v]) => `<div class="stat"><b>${esc(k)}</b><span>${esc(v)}</span></div>`).join('');
      document.querySelector('#scriptGrid').innerHTML = [
        ['提示词', scripts.promptPath],
        ['工作流脚本', scripts.workflowScript],
        ['服务脚本', scripts.serverScript],
        ['启动脚本', scripts.startScript],
        ['输出目录', svc.outputDir],
        ['政策库文件', svc.storePath],
        ['接口地址', svc.baseUrl],
        ['小批量检索', svc.forceBatched ? '开启' : '关闭'],
      ].map(([k,v]) => `<div class="stat"><b>${esc(k)}</b><span>${esc(v || '-')}</span></div>`).join('');
    }
    async function loadStore() {
      const res = await adminFetch('/api/admin/store').then(r => r.json());
      const data = res.data || {};
      document.querySelector('#storeMeta').textContent = `展示 ${data.policyCount || 0} 条 / 库存 ${data.storePolicyCount || 0} 条`;
      const tables = data.storePolicyTables || data.policyTables || [];
      document.querySelector('#storeTables').innerHTML = tables.length ? tables.map(table => `
        <h3>${esc(table.title)} (${(table.rows || []).length})</h3>
        <table><thead><tr><th>发布时间</th><th>政策名称</th><th>摘要</th></tr></thead><tbody>
        ${(table.rows || []).map(row => `<tr><td>${esc(row.publishDate)}</td><td>${row.url ? `<a href="${esc(row.url)}" target="_blank" rel="noreferrer">${esc(row.title)}</a>` : esc(row.title)}</td><td>${esc(row.content)}</td></tr>`).join('')}
        </tbody></table>
      `).join('') : '<div class="empty">还没有可展示的政策数据，点击手动重跑完整工作流后会写入政策库。</div>';
    }
    async function openFile(name) {
      const res = await adminFetch(`/api/admin/file?name=${encodeURIComponent(name)}`).then(r => r.json());
      document.querySelector('#logs').textContent = res.ok ? (res.text || '文件为空') : (res.error || '文件读取失败');
      document.querySelector('#logSelect').value = 'server.err.log';
    }
    async function loadFiles() {
      const res = await adminFetch('/api/admin/files').then(r => r.json());
      const rows = res.files || [];
      document.querySelector('#files').innerHTML = rows.length ? `<table><thead><tr><th>文件</th><th>大小</th><th>修改时间</th></tr></thead><tbody>${rows.map(f => `<tr><td><button type="button" data-file="${esc(f.name)}">${esc(f.name)}</button></td><td>${fmtBytes(f.size)}</td><td>${esc(f.modifiedAt)}</td></tr>`).join('')}</tbody></table>` : '<div class="empty">输出目录暂无文件。</div>';
      document.querySelectorAll('[data-file]').forEach(btn => btn.onclick = () => openFile(btn.dataset.file));
    }
    async function loadLog(name = document.querySelector('#logSelect')?.value || 'server.err.log') {
      const res = await adminFetch(`/api/admin/logs?name=${encodeURIComponent(name)}`).then(r => r.json());
      document.querySelector('#logs').textContent = res.text || '暂无日志内容';
    }
    function runWorkflow() {
      const button = document.querySelector('#runWorkflow');
      button.disabled = true;
      steps.forEach(step => { step.status = ''; step.message = '等待'; });
      renderSteps();
      const source = new EventSource('/api/macro-background/stream?refresh=1&t=' + Date.now());
      source.onmessage = event => {
        const msg = JSON.parse(event.data);
        if (['generate','clean','layout','present'].includes(msg.step)) setStep(msg.step, msg.status, msg.message);
        if (msg.step === 'done') {
          source.close();
          button.disabled = false;
          Promise.all([loadStatus(), loadStore(), loadFiles(), loadLog()]);
        }
        if (msg.step === 'error') {
          steps.forEach(step => { if (step.status !== 'done') { step.status = 'error'; step.message = msg.message; } });
          renderSteps();
          source.close();
          button.disabled = false;
          loadLog();
        }
      };
      source.onerror = () => {
        setStep('generate', 'error', '流式连接失败，请查看日志');
        source.close();
        button.disabled = false;
        loadLog();
      };
    }
    document.querySelector('#refreshStatus').onclick = () => Promise.all([loadStatus(), loadStore(), loadFiles(), loadLog()]);
    document.querySelector('#runWorkflow').onclick = runWorkflow;
    document.querySelector('#logSelect').onchange = event => loadLog(event.target.value);
    renderSteps();
    Promise.all([loadStatus(), loadStore(), loadFiles(), loadLog()]);
  </script>
</body>
</html>"""


class PolicyContentState:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.lock = threading.Lock()
        self.workflow_state_lock = threading.Lock()
        self.cached_payload: dict[str, Any] | None = None
        self.cached_at = 0.0
        self.scheduler_started = False
        self.started_at = time.time()
        self.workflow_running = False
        self.workflow_job_id: str | None = None
        self.workflow_trigger: str | None = None
        self.workflow_started_at: float | None = None
        self.workflow_finished_at: float | None = None
        self.workflow_error: str | None = None
        self.workflow_steps: list[dict[str, Any]] = []
        self.report_task_tables_ready = False
        self.script_state_lock = threading.Lock()
        self.script_jobs: dict[str, dict[str, Any]] = {
            script["key"]: {
                "running": False,
                "jobId": None,
                "trigger": None,
                "startedAtTs": None,
                "finishedAtTs": None,
                "exitCode": None,
                "error": None,
            }
            for script in ADMIN_SCRIPT_REGISTRY
        }

    def format_time(self, timestamp: float | None) -> str | None:
        if timestamp is None:
            return None
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))

    def store_path(self) -> Path:
        return Path(self.args.output_dir) / DEFAULT_POLICY_STORE.name

    def survey_purpose_cache_path(self) -> Path:
        return Path(self.args.output_dir) / SURVEY_PURPOSE_CACHE

    def regional_policy_cache_path(self) -> Path:
        output_dir = Path(self.args.output_dir)
        return output_dir / REGIONAL_POLICY_CACHE_FILE.name

    def industry_scale_cache_path(self) -> Path:
        return Path(self.args.output_dir) / INDUSTRY_SCALE_CACHE_FILE.name

    def talent_demand_national_analysis_cache_path(self) -> Path:
        return Path(self.args.output_dir) / TALENT_DEMAND_NATIONAL_ANALYSIS_CACHE_FILE.name

    def script_log_path(self, script_key: str) -> Path:
        return Path(self.args.output_dir) / f"script-{script_key}.log"

    def script_schedule_path(self) -> Path:
        return SCRIPT_SCHEDULE_PATH

    def load_script_schedule_config(self) -> dict[str, Any]:
        path = self.script_schedule_path()
        if not path.exists():
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def save_script_schedule_config(self, config: dict[str, Any]) -> None:
        path = self.script_schedule_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    def normalize_script_schedule(self, raw: Any) -> dict[str, Any]:
        if not isinstance(raw, dict):
            raw = {}
        enabled = bool(raw.get("enabled", False))
        mode = str(raw.get("mode") or "daily").strip().lower()
        if mode not in {"daily", "cron"}:
            mode = "daily"
        daily_time = str(raw.get("dailyTime") or raw.get("time") or "03:00").strip()
        if not re.fullmatch(r"\d{2}:\d{2}", daily_time):
            daily_time = "03:00"
        cron = str(raw.get("cron") or "").strip()
        updated_at = raw.get("updatedAt") if isinstance(raw.get("updatedAt"), str) else None
        return {
            "enabled": enabled,
            "mode": mode,
            "dailyTime": daily_time,
            "cron": cron,
            "updatedAt": updated_at,
        }

    def windows_schedule_command(self, script_key: str, schedule: dict[str, Any]) -> str:
        script = ADMIN_SCRIPT_BY_KEY[script_key]
        task_name = f"TalentDemand-{script_key}"
        command = f'\\"{sys.executable}\\" \\"{script["scriptPath"]}\\"'
        if schedule.get("mode") == "daily":
            daily_time = schedule.get("dailyTime") or "03:00"
            return f'schtasks /Create /TN "{task_name}" /SC DAILY /ST {daily_time} /TR "{command}" /F'
        cron = schedule.get("cron") or "请按 cron 规则换算为 schtasks 参数"
        return f'cron: {cron}; Windows 请用 schtasks 创建 "{task_name}" 并执行 {command}'

    def get_script_schedule(self, script_key: str | None = None) -> dict[str, Any]:
        config = self.load_script_schedule_config()
        items: dict[str, Any] = {}
        for key in ADMIN_SCRIPT_BY_KEY:
            schedule = self.normalize_script_schedule(config.get(key))
            schedule["windowsTaskCommand"] = self.windows_schedule_command(key, schedule)
            items[key] = schedule
        if script_key:
            if script_key not in ADMIN_SCRIPT_BY_KEY:
                raise KeyError(script_key)
            return {script_key: items[script_key]}
        return items

    def update_script_schedule(self, script_key: str, schedule: dict[str, Any]) -> dict[str, Any]:
        if script_key not in ADMIN_SCRIPT_BY_KEY:
            raise KeyError(script_key)
        config = self.load_script_schedule_config()
        normalized = self.normalize_script_schedule(schedule)
        normalized["updatedAt"] = self.format_time(time.time())
        config[script_key] = normalized
        self.save_script_schedule_config(config)
        normalized["windowsTaskCommand"] = self.windows_schedule_command(script_key, normalized)
        return normalized

    def admin_script_command(self, script_key: str) -> list[str]:
        script_path = str(ADMIN_SCRIPT_BY_KEY[script_key]["scriptPath"])
        command = [sys.executable, script_path]
        if script_key == "policy_content_workflow":
            command.extend(
                [
                    "--prompt",
                    str(Path(self.args.prompt)),
                    "--base-url",
                    self.args.base_url,
                    "--model",
                    self.args.model,
                    "--api-key-env",
                    self.args.api_key_env,
                    "--output-dir",
                    str(Path(self.args.output_dir)),
                    "--llm-timeout",
                    str(self.args.llm_timeout),
                    "--link-timeout",
                    str(self.args.link_timeout),
                    "--retries",
                    str(self.args.retries),
                ]
            )
        return command

    def mysql_client_path(self) -> Path:
        mariadb_candidates = [
            PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
        ]
        mysql_candidates = [
            PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
        ]
        mysql_candidates.extend((PROJECT_ROOT / ".local-mysql").glob("mysql-*-winx64/bin/mysql.exe"))
        is_local_database = sample_db_host().strip().lower() in {"127.0.0.1", "localhost", "::1"}
        candidates = (
            [*mariadb_candidates, *mysql_candidates]
            if is_local_database
            else [*mysql_candidates, *mariadb_candidates]
        )
        return resolve_mysql_client(candidates)

    def run_lengjing_query(self, query: str) -> list[dict[str, str]]:
        try:
            return self.run_lengjing_driver(query)
        except ImportError:
            return self.run_lengjing_cli(query, "数据库查询失败")

    def run_lengjing_driver(self, query: str) -> list[dict[str, str]]:
        import pymysql
        from pymysql.constants import CLIENT

        connection = None
        try:
            connection = pymysql.connect(
                host=sample_db_host(),
                port=int(sample_db_port()),
                user=sample_db_user(),
                password=sample_db_password(),
                database=os.getenv("SAMPLE_DB_NAME", os.getenv("LENGJING_DB_NAME", "lengjing")),
                charset="utf8mb4",
                autocommit=True,
                cursorclass=pymysql.cursors.DictCursor,
                client_flag=CLIENT.MULTI_STATEMENTS,
            )
            rows: list[dict[str, str]] = []
            with connection.cursor() as cursor:
                cursor.execute(query)
                while True:
                    if cursor.description:
                        for row in cursor.fetchall():
                            normalized: dict[str, str] = {}
                            for key, value in row.items():
                                if value is None:
                                    normalized[str(key)] = ""
                                elif isinstance(value, bytes):
                                    try:
                                        normalized[str(key)] = value.decode("utf-8")
                                    except UnicodeDecodeError:
                                        normalized[str(key)] = value.hex().upper()
                                else:
                                    normalized[str(key)] = str(value)
                            rows.append(normalized)
                    if not cursor.nextset():
                        break
            return rows
        except pymysql.MySQLError as exc:
            raise RuntimeError(f"数据库查询失败：{exc}") from None
        finally:
            if connection is not None:
                connection.close()

    def run_lengjing_cli(self, query: str, error_prefix: str) -> list[dict[str, str]]:
        command = build_mysql_base_command(self.mysql_client_path())
        try:
            result = subprocess.run(
                command,
                input=query.encode("utf-8"),
                capture_output=True,
                timeout=sample_db_query_timeout(),
                check=True,
            )
        except subprocess.CalledProcessError as exc:
            detail = decode_mysql_output(exc.stderr or exc.stdout or b"").strip()
            raise RuntimeError(f"{error_prefix}：{detail}") from None
        return self.parse_lengjing_query_rows(result.stdout)

    def run_lengjing_script(self, query: str) -> list[dict[str, str]]:
        try:
            return self.run_lengjing_driver(query)
        except ImportError:
            return self.run_lengjing_cli(query, "数据库脚本执行失败")

    @staticmethod
    def parse_lengjing_query_rows(raw_stdout: bytes) -> list[dict[str, str]]:
        stdout = decode_mysql_output(raw_stdout)
        lines = [line for line in stdout.splitlines() if line.strip()]
        if not lines:
            return []
        headers = lines[0].split("\t")
        rows: list[dict[str, str]] = []
        for line in lines[1:]:
            values = [unescape_mysql_batch_value(value) for value in line.split("\t")]
            rows.append({header: values[index] if index < len(values) else "" for index, header in enumerate(headers)})
        return rows

    def ensure_report_task_tables(self) -> None:
        if self.report_task_tables_ready:
            return
        try:
            checks = (
                f"SELECT 1 AS ready, tenant_id, owner_id, run_token, run_lease_until FROM {REPORT_TASKS_TABLE} LIMIT 0",
                f"SELECT 1 AS ready, attempt_count FROM {REPORT_TASK_ITEMS_TABLE} LIMIT 0",
                f"SELECT 1 AS ready FROM {REPORT_TASK_PAYLOADS_TABLE} LIMIT 0",
            )
            for query in checks:
                self.run_lengjing_query(query)
        except RuntimeError as exc:
            raise RuntimeError(
                "报告快照表尚未迁移，请先执行 "
                "source/scripts/sql/create_talent_report_snapshot_tables.sql；"
                "已有任务表还需执行 source/scripts/sql/migrate_talent_report_tasks_tenant_scope.sql；"
                "并执行 source/scripts/sql/migrate_talent_report_task_execution_control.sql；"
                f"原始错误：{exc}"
            ) from exc
        self.report_task_tables_ready = True

    def insert_report_task_items(self, report_id: str, steps: list[dict[str, Any]]) -> None:
        if not steps:
            return
        self.ensure_report_task_tables()
        values: list[str] = []
        for step in steps:
            body = step.get("body")
            url_text = str(step.get("url") or "")
            if body:
                url_text = f"{url_text} body={json.dumps(body, ensure_ascii=False, separators=(',', ':'))}"
            values.append(
                "("
                f"{mysql_string_literal(report_id)}, "
                f"{mysql_string_literal(str(step.get('key') or ''))}, "
                f"{mysql_string_literal(str(step.get('label') or ''))}, "
                f"{mysql_string_literal(str(step.get('method') or 'GET'))}, "
                f"{mysql_string_literal(url_text)}, "
                "'pending', ''"
                ")"
            )
        self.run_lengjing_query(
            f"""
            INSERT INTO {REPORT_TASK_ITEMS_TABLE}
                (report_id, item_key, label, method, url, status, error_message)
            VALUES {', '.join(values)}
            ON DUPLICATE KEY UPDATE
                label = VALUES(label),
                method = VALUES(method),
                url = VALUES(url),
                status = VALUES(status),
                error_message = VALUES(error_message),
                started_at = NULL,
                finished_at = NULL,
                updated_at = NOW()
            """
        )

    def report_task_report_url(self, selection: dict[str, str], report_id: str) -> str:
        params = []
        for key, value in selection.items():
            if value:
                params.append(f"{quote_plus(key)}={quote_plus(value)}")
        params.append(f"task_id={quote_plus(report_id)}")
        return "/admin/drone_data_platform_talent_demand_report_keyjobs?" + "&".join(params)

    def build_report_task_step_specs(self, selection: dict[str, str]) -> list[dict[str, Any]]:
        def add_selection_params(params: dict[str, str], include_position: bool = True) -> dict[str, str]:
            next_params = dict(params)
            for key in ("major_id", "major_title", "region", "region_area", "province", "city", "district", "grade", "grade_label"):
                if selection.get(key):
                    next_params[key] = selection[key]
            if selection.get("major_title"):
                next_params.setdefault("major", selection["major_title"])
                next_params.setdefault("professional", selection["major_title"])
            if include_position:
                if selection.get("position_ids"):
                    next_params["position_ids"] = selection["position_ids"]
                    next_params.setdefault("position_l3_ids", selection["position_ids"])
                if selection.get("position_l3_ids"):
                    next_params["position_l3_ids"] = selection["position_l3_ids"]
                if selection.get("position_titles"):
                    next_params["position_titles"] = selection["position_titles"]
                    next_params["job_titles"] = selection["position_titles"]
                    next_params["jobs"] = selection["position_titles"]
            return next_params

        def url(path: str, params: dict[str, str] | None = None, include_position: bool = True) -> str:
            merged = add_selection_params(params or {}, include_position=include_position)
            query = "&".join(f"{quote_plus(str(key))}={quote_plus(str(value))}" for key, value in merged.items() if value is not None and str(value) != "")
            return f"{path}?{query}" if query else path

        def national(path: str, params: dict[str, str] | None = None) -> str:
            merged = {"scope": "national", **(params or {})}
            query = "&".join(f"{quote_plus(str(key))}={quote_plus(str(value))}" for key, value in merged.items())
            return f"{path}?{query}"

        def plain_url(path: str, params: dict[str, str] | None = None) -> str:
            query = "&".join(
                f"{quote_plus(str(key))}={quote_plus(str(value))}"
                for key, value in (params or {}).items()
                if value is not None and str(value) != ""
            )
            return f"{path}?{query}" if query else path

        region = selection.get("region_area") or selection.get("region") or ""
        position_ids = selection.get("position_l3_ids") or selection.get("position_ids") or ""
        position_titles = selection.get("position_titles") or ""
        province = selection.get("province") or ""
        selected_grade_label = report_task_grade_label(selection)
        school_level = {
            "本科": "普通本科",
            "职本": "职业本科",
            "高职": "高职专科",
            "中职": "中等职业学校",
        }.get(
            selected_grade_label,
            "" if selected_grade_label == "未选择层级" else selected_grade_label,
        )
        position_id_values = [
            _safe_int(item)
            for item in re.split(r"\s*,\s*", position_ids)
            if _safe_int(item) > 0
        ]
        position_label_values = [
            item.strip()
            for item in re.split(r"[、,，]", position_titles)
            if item.strip()
        ]
        selection_context = {
            "majorId": _safe_int(selection.get("major_id"), 0),
            "majorTitle": selection.get("major_title", ""),
            "grade": selection.get("grade", ""),
            "gradeLabel": report_task_grade_label(selection),
            "regionArea": region,
            "province": province,
            "city": selection.get("city", ""),
            "district": selection.get("district", ""),
            "regionLabel": report_task_region_label(selection),
            "positionL1Ids": [],
            "positionL2Ids": [],
            "positionL3Ids": position_id_values,
            "effectivePositionIds": position_id_values,
            "positionLabels": position_label_values,
            "positionLabel": "、".join(position_label_values),
            "hasPositionFilter": bool(position_id_values or position_label_values),
        }
        selection_context_json = json.dumps(selection_context, ensure_ascii=False, separators=(",", ":"))
        selection_context_text = "；".join(
            part
            for part in (
                f"专业：{selection_context['majorTitle']}" if selection_context["majorTitle"] else "",
                f"学历层次：{selection_context['gradeLabel']}" if selection_context["gradeLabel"] else "",
                f"大区：{region}" if region else "",
                f"地区：{selection_context['regionLabel']}",
                f"重点岗位：{selection_context['positionLabel']}" if selection_context["positionLabel"] else "",
                f"有效岗位三级ID：{','.join(str(item) for item in position_id_values)}" if position_id_values else "",
            )
            if part
        )
        major_params = {
            "major_id": selection.get("major_id", ""),
            "major_title": selection.get("major_title", ""),
            "major": selection.get("major_title", ""),
            "professional": selection.get("major_title", ""),
        }
        position_params = {
            "position_ids": selection.get("position_ids", ""),
            "position_l3_ids": position_ids,
            "position_titles": position_titles,
            "job_titles": position_titles,
            "jobs": position_titles,
        }
        capability_params = {
            "position_ids": ",".join(str(item) for item in position_id_values),
            "position_titles": "、".join(position_label_values),
            "job_titles": "、".join(position_label_values),
            "jobs": "、".join(position_label_values),
        }
        grade_params = {
            "grade": selection.get("grade", ""),
            "grade_label": selection.get("grade_label", ""),
        }
        macro_rank_scope = (
            {"region": region, "region_area": region}
            if region and region != "全国"
            else {
                "region": region,
                "region_area": region,
                "province": province,
                "city": selection.get("city", ""),
                "district": selection.get("district", ""),
            }
        )
        regional_job_scope = (
            {"region": region, "region_area": region}
            if region and region != "全国"
            else {
                "province": province,
                "city": selection.get("city", ""),
                "district": selection.get("district", ""),
            }
        )
        industry_distribution_scope = (
            {"region": region, "region_area": region}
            if region and region != "全国"
            else {}
        )
        selected_distribution_scope = {"region": region, "region_area": region} if region else {}
        if not region or region == "全国":
            selected_distribution_scope.update(
                {
                    "province": province,
                    "city": selection.get("city", ""),
                    "district": selection.get("district", ""),
                }
            )
        selected_distribution_params = {
            **major_params,
            **selected_distribution_scope,
            **position_params,
            **grade_params,
            "selection_context": selection_context_json,
        }
        sample_distribution_params = {
            "region": region,
            "region_area": region,
            "province": province,
            "city": selection.get("city", ""),
            "district": selection.get("district", ""),
        }
        scoped_map_params = {"province": province}
        if region:
            scoped_map_params["region"] = region
        elif province:
            scoped_map_params["region_area"] = province
        steps: list[dict[str, Any]] = [
            {"key": "regional-policy-background", "label": "区域背景", "url": url("/api/regional-policy-background")},
            {"key": "policy-store", "label": "政策库", "url": url("/api/policy-store", {}, include_position=False)},
            {"key": "survey-purpose", "label": "调研目的", "url": "/api/survey-purpose"},
            {"key": "sample-distribution", "label": "样本企业分布", "url": plain_url("/api/sample-distribution", sample_distribution_params)},
            {"key": "sample-distribution-province", "label": "省级企业类型", "url": plain_url("/api/sample-distribution", {"region": region, "region_area": region, "province": province})},
            {"key": "industry-scale", "label": "产业规模分析", "url": url("/api/industry-scale")},
            {"key": "national-demand-analysis", "label": "全国需求分析", "url": national("/api/talent-demand-national-analysis")},
            {"key": "talent-demand-map", "label": "全国岗位地图", "url": national("/api/talent-demand-map")},
            {"key": "national-rank", "label": "全国岗位需求", "url": national("/api/talent-demand-rank", {"limit": "20"})},
            {"key": "selected-job-rank", "label": "选中岗位需求", "url": plain_url("/api/talent-demand-rank", {"limit": "20", **macro_rank_scope, **position_params, **grade_params, "selection_context": selection_context_json})},
            {"key": "regional-all-job-rank", "label": "区域全部岗位", "url": plain_url("/api/talent-demand-rank", {"limit": "20", **macro_rank_scope, **grade_params})},
            {"key": "regional-job-scope", "label": "区域岗位分布", "url": plain_url("/api/regional-job-demand-scope", {"limit": "20", **major_params, **regional_job_scope})},
            {"key": "education-industry", "label": "学历层次结构", "url": plain_url("/api/education-distribution", industry_distribution_scope)},
            {"key": "education-selected", "label": "岗位学历分布", "url": plain_url("/api/education-distribution", selected_distribution_params)},
            {"key": "experience-industry", "label": "经验要求结构", "url": plain_url("/api/experience-distribution", industry_distribution_scope)},
            {"key": "experience-selected", "label": "岗位经验分布", "url": plain_url("/api/experience-distribution", selected_distribution_params)},
            {"key": "salary-industry", "label": "薪资待遇结构", "url": plain_url("/api/salary-distribution", industry_distribution_scope)},
            {"key": "salary-selected", "label": "岗位薪资分布", "url": plain_url("/api/salary-distribution", selected_distribution_params)},
            {"key": "province-key-enterprises", "label": "省级重点企业", "url": plain_url("/api/province-key-enterprises", {"province": province})},
            {"key": "province-application-scenarios", "label": "省级应用场景", "url": plain_url("/api/province-application-scenarios", {"province": province})},
            {"key": "key-enterprise-recruitment", "label": "重点企业招聘", "url": url("/api/key-enterprise-recruitment")},
            {"key": "regional-industry-map", "label": "区域产业地图", "url": url("/api/regional-industry-map")},
            {"key": "regional-industry-scoped-map", "label": "省级空间布局", "url": plain_url("/api/regional-industry-map", scoped_map_params)},
            {"key": "regional-industry-city-geo", "label": "省内市级底图", "url": plain_url("/api/regional-industry-city-geo", {"province": province})},
            {"key": "school-major-map", "label": "全国院校专业分布", "url": plain_url("/api/school-major-map", {"major_id": selection.get("major_id", ""), "region": region, "region_area": region, "province": province, "city": selection.get("city", ""), "district": selection.get("district", ""), **grade_params, "school_level": school_level})},
            {"key": "province-school-distribution", "label": "省域院校分布", "url": plain_url("/api/claw/school-distribution", {"major_id": selection.get("major_id", ""), "province": province, "school_level": school_level, "limit": "20000"})},
            {"key": "province-school-analysis", "label": "省域院校分析", "url": plain_url("/api/province-school-distribution-analysis/deepseek", {"major_id": selection.get("major_id", ""), "major_title": selection.get("major_title", ""), "province": province, "school_level": school_level})},
            {"key": "claw-positions", "label": "岗位分类树", "url": "/api/claw/positions"},
        ]
        for index, field in enumerate(APPLICATION_FIELDS, start=1):
            steps.append(
                {
                    "key": f"dify-application-field-{index}",
                    "label": f"Dify 应用领域：{field}",
                    "url": plain_url("/api/dify/application-field", {"query": field}),
                }
            )
        for section_id in DIFY_SECTIONS:
            steps.append(
                {
                    "key": f"dify-section-{section_id}",
                    "label": f"Dify 技术演进：{section_id}",
                    "url": plain_url("/api/dify/section", {"id": section_id}),
                }
            )
        if position_ids or position_titles:
            steps.append({"key": "position-capability-profiles", "label": "岗位能力画像", "url": plain_url("/api/position-capability-profiles", capability_params)})
        if report_task_grade_label(selection) == "高职" and re.sub(r"\s+", "", selection.get("major_title", "")) == "无人机应用技术":
            for section in range(1, 7):
                steps.append(
                    {
                        "key": f"section-analysis-{section}",
                        "label": f"省域专业建设分析 {section}",
                        "url": "/api/section-analysis",
                        "method": "POST",
                        "body": {
                            "section": section,
                            "province": province,
                            "major": selection.get("major_title", "") or "全专业",
                            "selection": selection_context,
                            "selectionContext": selection_context_text,
                        },
                    }
                )
        for section, key, label in (
            (101, "section-analysis-101", "结论：空间布局"),
            (102, "section-analysis-102", "结论：岗位需求"),
            (103, "section-analysis-103", "结论：学历经验"),
            (104, "section-analysis-104", "结论：岗位能力"),
        ):
            steps.append(
                {
                    "key": key,
                    "label": label,
                    "url": "/api/section-analysis",
                    "method": "POST",
                    "body": {
                        "section": section,
                        "province": selection.get("province", ""),
                        "region": region,
                        "city": selection.get("city", ""),
                        "district": selection.get("district", ""),
                        "major": selection.get("major_title", "") or "全专业",
                        "selection": selection_context,
                        "selectionContext": selection_context_text,
                        "position_ids": position_ids,
                        "position_l1_ids": "",
                        "position_l2_ids": "",
                        "position_l3_ids": position_ids,
                        "position_titles": position_titles,
                    },
                }
            )
        report_order = [
            "policy-store",
            "regional-policy-background",
            "survey-purpose",
            "sample-distribution",
            "sample-distribution-province",
            "industry-scale",
            "claw-positions",
            "key-enterprise-recruitment",
            "national-demand-analysis",
            "regional-industry-map",
            "regional-industry-scoped-map",
            "regional-industry-city-geo",
            "province-key-enterprises",
            "province-application-scenarios",
            *[f"dify-application-field-{index}" for index in range(1, len(APPLICATION_FIELDS) + 1)],
            "talent-demand-map",
            "national-rank",
            "selected-job-rank",
            "regional-all-job-rank",
            "regional-job-scope",
            "education-industry",
            "education-selected",
            "experience-industry",
            "experience-selected",
            "salary-industry",
            "salary-selected",
            "position-capability-profiles",
            "school-major-map",
            "province-school-distribution",
            "province-school-analysis",
            *[f"section-analysis-{section}" for section in range(1, 7)],
            "section-analysis-101",
            "section-analysis-102",
            "section-analysis-103",
            "section-analysis-104",
        ]
        report_order_index = {key: index for index, key in enumerate(report_order)}
        steps.sort(key=lambda step: report_order_index.get(str(step.get("key") or ""), len(report_order)))
        return steps

    def create_report_task(
        self,
        tenant_id: str,
        selection: dict[str, str],
        force_new: bool = False,
        *,
        owner_id: str = "",
    ) -> dict[str, Any]:
        self.ensure_report_task_tables()
        normalized_tenant_id = normalize_report_task_scope_id(tenant_id, default=REPORT_TASK_DEFAULT_TENANT_ID)
        normalized_owner_id = normalize_report_task_scope_id(owner_id)
        normalized_selection = normalize_report_task_selection(selection)
        selection_key = hashlib.sha256(stable_report_task_selection_key(normalized_selection).encode("utf-8")).hexdigest()
        if not force_new:
            rows = self.run_lengjing_query(
                f"""
                SELECT *
                FROM {REPORT_TASKS_TABLE}
                WHERE tenant_id = {mysql_string_literal(normalized_tenant_id)}
                  AND selection_key = {mysql_string_literal(selection_key)}
                ORDER BY updated_at DESC
                LIMIT 1
                """
            )
            if rows:
                task = self.get_report_task(normalized_tenant_id, rows[0]["report_id"])
                if task and task.get("status") != "completed":
                    self.start_report_task_async(task["reportId"])
                return task
        report_id = f"rpt-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"
        steps = self.build_report_task_step_specs(normalized_selection)
        report_url = self.report_task_report_url(normalized_selection, report_id)
        self.run_lengjing_query(
            f"""
            INSERT INTO {REPORT_TASKS_TABLE}
                (report_id, tenant_id, owner_id, user_id, selection_key, selection_json, title, major_label, grade_label, region_label,
                 position_label, status, progress, completed_steps, processed_steps, total_steps, current_step,
                 error_message, report_url)
            VALUES
                ({mysql_string_literal(report_id)}, {mysql_string_literal(normalized_tenant_id)},
                 {mysql_string_literal(normalized_owner_id)}, {mysql_string_literal(normalized_owner_id)},
                 {mysql_string_literal(selection_key)},
                 {mysql_json_literal(normalized_selection)}, {mysql_string_literal(report_task_title(normalized_selection))},
                 {mysql_string_literal(normalized_selection.get("major_title") or "未选择专业")},
                 {mysql_string_literal(report_task_grade_label(normalized_selection))},
                 {mysql_string_literal(report_task_region_label(normalized_selection))},
                 {mysql_string_literal(report_task_position_label(normalized_selection))},
                 'generating', 0, 0, 0, {len(steps)}, {mysql_string_literal("等待开始生成")}, '', {mysql_string_literal(report_url)})
            """
        )
        self.insert_report_task_items(report_id, steps)
        task = self.get_report_task(normalized_tenant_id, report_id) or {}
        self.start_report_task_async(report_id)
        return task

    def list_report_tasks(self, tenant_id: str, limit: int = 20) -> list[dict[str, Any]]:
        self.ensure_report_task_tables()
        normalized_tenant_id = normalize_report_task_scope_id(tenant_id, default=REPORT_TASK_DEFAULT_TENANT_ID)
        rows = self.run_lengjing_query(
            f"""
            SELECT t.*,
                   {report_task_text_hex_select_sql("t")}
            FROM {REPORT_TASKS_TABLE} t
            WHERE tenant_id = {mysql_string_literal(normalized_tenant_id)}
            ORDER BY updated_at DESC
            LIMIT {max(1, min(limit, 100))}
            """
        )
        return [report_task_row_payload(row) for row in rows]

    def get_report_task_items(self, report_id: str) -> list[dict[str, Any]]:
        self.ensure_report_task_tables()
        rows = self.run_lengjing_query(
            f"""
            SELECT i.item_key, i.label, i.method, i.url, i.status, i.attempt_count, i.error_message,
                   i.started_at, i.finished_at, i.updated_at,
                   CASE WHEN p.report_id IS NULL THEN 0 ELSE 1 END AS has_snapshot,
                   COALESCE(p.content_encoding, '') AS content_encoding,
                   COALESCE(p.content_type, '') AS content_type,
                   COALESCE(p.payload_sha256, '') AS payload_sha256,
                   COALESCE(p.uncompressed_bytes, 0) AS uncompressed_bytes,
                   COALESCE(p.compressed_bytes, 0) AS compressed_bytes,
                   COALESCE(p.schema_version, 1) AS schema_version
            FROM {REPORT_TASK_ITEMS_TABLE} i
            LEFT JOIN {REPORT_TASK_PAYLOADS_TABLE} p
              ON p.report_id = i.report_id AND p.item_key = i.item_key
            WHERE i.report_id = {mysql_string_literal(report_id)}
            ORDER BY i.id ASC
            """
        )
        return [
            {
                "key": row.get("item_key", ""),
                "label": row.get("label", ""),
                "method": row.get("method", "GET"),
                "url": row.get("url", ""),
                "status": row.get("status", ""),
                "attemptCount": _safe_int(row.get("attempt_count"), 0),
                "error": row.get("error_message", ""),
                "startedAt": row.get("started_at", ""),
                "finishedAt": row.get("finished_at", ""),
                "updatedAt": row.get("updated_at", ""),
                "hasSnapshot": _safe_int(row.get("has_snapshot"), 0) == 1,
                "contentEncoding": row.get("content_encoding", ""),
                "contentType": row.get("content_type", ""),
                "payloadSha256": row.get("payload_sha256", ""),
                "uncompressedBytes": _safe_int(row.get("uncompressed_bytes"), 0),
                "compressedBytes": _safe_int(row.get("compressed_bytes"), 0),
                "schemaVersion": _safe_int(row.get("schema_version"), 1),
                "priorityGroup": self.report_task_snapshot_priority(str(row.get("item_key") or "")),
            }
            for row in rows
        ]

    @staticmethod
    def report_task_snapshot_priority(item_key: str) -> str:
        if item_key in {
            "regional-policy-background",
            "industry-scale",
            "national-demand-analysis",
            "talent-demand-map",
            "national-rank",
            "selected-job-rank",
            "sample-distribution",
            "sample-distribution-province",
            "section-analysis-101",
            "section-analysis-102",
            "section-analysis-103",
            "section-analysis-104",
        }:
            return "critical"
        if item_key.startswith("dify-"):
            return "deferred"
        return "normal"

    @staticmethod
    def validate_report_task_payload(step: dict[str, Any], payload: Any) -> None:
        item_key = str(step.get("key") or "").strip()
        if not isinstance(payload, dict):
            raise ReportSnapshotError(f"{item_key or 'snapshot item'} did not return a JSON object")
        if payload.get("ok") is False or payload.get("success") is False:
            raise ReportSnapshotError(str(payload.get("error") or f"{item_key} returned a failure status"))
        if item_key.startswith("dify-"):
            if not str(payload.get("answer") or "").strip():
                raise ReportSnapshotError(f"{item_key} returned empty Dify content")
            return
        data = payload.get("data")
        if item_key == "position-capability-profiles":
            record = data if isinstance(data, dict) else {}
            items = record.get("items")
            if not isinstance(items, list) or not items:
                raise ReportSnapshotError("position-capability-profiles returned no position data")
            if _safe_int(record.get("count"), len(items)) != len(items):
                raise ReportSnapshotError("position-capability-profiles count does not match its items")
            expected_ids, expected_titles = report_task_position_profile_expectations(step)
            actual_ids = {
                _safe_int(item.get("positionId"))
                for item in items
                if isinstance(item, dict) and _safe_int(item.get("positionId")) > 0
            }
            missing_ids = [position_id for position_id in expected_ids if position_id not in actual_ids]
            if missing_ids:
                raise ReportSnapshotError(
                    "position-capability-profiles missing position ids: "
                    + ",".join(str(position_id) for position_id in missing_ids)
                )
            if not expected_ids and expected_titles:
                actual_titles = {
                    normalize_position_profile_title(str(item.get("positionTitle") or ""))
                    for item in items
                    if isinstance(item, dict)
                }
                missing_titles = [
                    title
                    for title in expected_titles
                    if normalize_position_profile_title(title) not in actual_titles
                ]
                if missing_titles:
                    raise ReportSnapshotError(
                        "position-capability-profiles missing position titles: " + "、".join(missing_titles)
                    )
            return
        if item_key == "province-school-distribution":
            record = data if isinstance(data, dict) else {}
            details = record.get("school_details")
            if not isinstance(details, list):
                raise ReportSnapshotError("province-school-distribution missing school_details")
            if "school_detail_total" not in record or "school_detail_limit" not in record:
                raise ReportSnapshotError("province-school-distribution missing school detail metadata")
            if len(details) > _safe_int(record.get("school_detail_limit"), UAV_SCHOOL_DETAIL_LIMIT):
                raise ReportSnapshotError("province-school-distribution exceeded school detail limit")
            return
        if item_key.startswith("section-analysis-"):
            record = data if isinstance(data, dict) else {}
            if not str(record.get("content") or "").strip():
                raise ReportSnapshotError(f"{item_key} returned empty analysis content")
            return
        if item_key in {"industry-scale", "national-demand-analysis", "province-school-analysis"}:
            record = data if isinstance(data, dict) else {}
            if not any(str(record.get(key) or "").strip() for key in ("content", "analysis", "summary", "dataDescription")):
                raise ReportSnapshotError(f"{item_key} returned no usable generated content")

    def read_report_task_payload(self, report_id: str, item_key: str) -> dict[str, Any]:
        rows = self.run_lengjing_query(
            f"""
            SELECT item_key, content_encoding, content_type, payload_sha256,
                   uncompressed_bytes, compressed_bytes, schema_version,
                   REPLACE(REPLACE(TO_BASE64(payload_blob), CHAR(10), ''), CHAR(13), '') AS payload_base64
            FROM {REPORT_TASK_PAYLOADS_TABLE}
            WHERE report_id = {mysql_string_literal(report_id)}
              AND item_key = {mysql_string_literal(item_key)}
            LIMIT 1
            """
        )
        if not rows:
            raise ReportSnapshotError(f"snapshot item was not stored: {item_key}")
        row = rows[0]
        payload = decode_report_snapshot(
            str(row.get("payload_base64") or ""),
            expected_sha256=str(row.get("payload_sha256") or ""),
            expected_uncompressed_bytes=_safe_int(row.get("uncompressed_bytes"), 0),
            content_encoding=str(row.get("content_encoding") or "zlib"),
        )
        return {
            "payload": payload,
            "payloadSha256": str(row.get("payload_sha256") or ""),
            "uncompressedBytes": _safe_int(row.get("uncompressed_bytes"), 0),
            "compressedBytes": _safe_int(row.get("compressed_bytes"), 0),
            "schemaVersion": _safe_int(row.get("schema_version"), 1),
        }

    def store_report_task_payload(self, report_id: str, step: dict[str, Any], payload: Any) -> dict[str, Any]:
        self.ensure_report_task_tables()
        item_key = str(step.get("key") or "").strip()
        if not item_key:
            raise ReportSnapshotError("snapshot item key is empty")
        payload = snapshot_report_task_payload_assets(report_id, item_key, payload)
        self.validate_report_task_payload(step, payload)
        max_bytes = max(1, int(os.getenv("REPORT_SNAPSHOT_MAX_ITEM_BYTES", str(16 * 1024 * 1024))))
        encoded = encode_report_snapshot(payload, max_uncompressed_bytes=max_bytes)
        max_total_bytes = max(1, int(os.getenv("REPORT_SNAPSHOT_MAX_TOTAL_BYTES", str(128 * 1024 * 1024))))
        size_rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(SUM(uncompressed_bytes), 0) AS total_bytes
            FROM {REPORT_TASK_PAYLOADS_TABLE}
            WHERE report_id = {mysql_string_literal(report_id)}
              AND item_key <> {mysql_string_literal(item_key)}
            """
        )
        current_total = _safe_int(size_rows[0].get("total_bytes"), 0) if size_rows else 0
        if current_total + encoded.uncompressed_bytes > max_total_bytes:
            raise ReportSnapshotError(
                f"report snapshot exceeds {max_total_bytes} bytes while storing {item_key}: "
                f"{current_total + encoded.uncompressed_bytes}"
            )
        schema_version = max(1, _safe_int(step.get("schemaVersion"), 1))
        self.run_lengjing_script(
            f"""
            INSERT INTO {REPORT_TASK_PAYLOADS_TABLE}
                (report_id, item_key, payload_blob, content_encoding, content_type, payload_sha256,
                 uncompressed_bytes, compressed_bytes, schema_version)
            VALUES
                ({mysql_string_literal(report_id)}, {mysql_string_literal(item_key)},
                 FROM_BASE64({mysql_string_literal(encoded.payload_base64)}),
                 {mysql_string_literal(encoded.content_encoding)}, {mysql_string_literal(encoded.content_type)},
                 {mysql_string_literal(encoded.payload_sha256)}, {encoded.uncompressed_bytes},
                 {encoded.compressed_bytes}, {schema_version})
            ON DUPLICATE KEY UPDATE
                payload_blob = VALUES(payload_blob),
                content_encoding = VALUES(content_encoding),
                content_type = VALUES(content_type),
                payload_sha256 = VALUES(payload_sha256),
                uncompressed_bytes = VALUES(uncompressed_bytes),
                compressed_bytes = VALUES(compressed_bytes),
                schema_version = VALUES(schema_version),
                updated_at = NOW();
            """
        )
        stored = self.read_report_task_payload(report_id, item_key)
        if stored["payloadSha256"] != encoded.payload_sha256:
            raise ReportSnapshotError(f"snapshot checksum changed after storing {item_key}")
        if stored["uncompressedBytes"] != encoded.uncompressed_bytes:
            raise ReportSnapshotError(f"snapshot byte count changed after storing {item_key}")
        self.validate_report_task_payload(step, stored["payload"])
        return {
            "itemKey": item_key,
            "payloadSha256": encoded.payload_sha256,
            "uncompressedBytes": encoded.uncompressed_bytes,
            "compressedBytes": encoded.compressed_bytes,
            "schemaVersion": schema_version,
        }

    def completed_report_task_snapshot_keys(self, report_id: str) -> set[str]:
        self.ensure_report_task_tables()
        rows = self.run_lengjing_query(
            f"""
            SELECT i.item_key
            FROM {REPORT_TASK_ITEMS_TABLE} i
            INNER JOIN {REPORT_TASK_PAYLOADS_TABLE} p
              ON p.report_id = i.report_id AND p.item_key = i.item_key
            WHERE i.report_id = {mysql_string_literal(report_id)}
              AND i.status = 'completed'
            """
        )
        return {str(row.get("item_key") or "").strip() for row in rows if str(row.get("item_key") or "").strip()}

    def get_report_task_snapshot_manifest(self, tenant_id: str, report_id: str) -> dict[str, Any] | None:
        task = self.get_report_task(tenant_id, report_id)
        if not task:
            return None
        items = list(task.get("items") or [])
        required_count = len(items)
        snapshot_count = sum(1 for item in items if item.get("status") == "completed" and item.get("hasSnapshot"))
        return {
            "reportId": report_id,
            "tenantId": task.get("tenantId"),
            "ownerId": task.get("ownerId"),
            "status": task.get("status"),
            "snapshotReady": task.get("status") == "completed" and snapshot_count == required_count,
            "snapshotCount": snapshot_count,
            "requiredCount": required_count,
            "totalUncompressedBytes": sum(_safe_int(item.get("uncompressedBytes"), 0) for item in items),
            "totalCompressedBytes": sum(_safe_int(item.get("compressedBytes"), 0) for item in items),
            "items": items,
            "updatedAt": task.get("updatedAt"),
        }

    def read_report_task_snapshot_payloads(
        self,
        report_id: str,
        item_keys: list[str],
    ) -> dict[str, Any]:
        normalized_keys = list(dict.fromkeys(str(key or "").strip() for key in item_keys if str(key or "").strip()))
        if not normalized_keys:
            return {"reportId": report_id, "items": {}, "errors": {}}
        if len(normalized_keys) > 100:
            raise ValueError("A snapshot batch may contain at most 100 item keys")
        key_sql = ", ".join(mysql_string_literal(key) for key in normalized_keys)
        rows = self.run_lengjing_query(
            f"""
            SELECT item_key, content_encoding, content_type, payload_sha256,
                   uncompressed_bytes, compressed_bytes, schema_version,
                   REPLACE(REPLACE(TO_BASE64(payload_blob), CHAR(10), ''), CHAR(13), '') AS payload_base64
            FROM {REPORT_TASK_PAYLOADS_TABLE}
            WHERE report_id = {mysql_string_literal(report_id)}
              AND item_key IN ({key_sql})
            """
        )
        items: dict[str, Any] = {}
        errors: dict[str, str] = {}
        for row in rows:
            item_key = str(row.get("item_key") or "").strip()
            try:
                items[item_key] = decode_report_snapshot(
                    str(row.get("payload_base64") or ""),
                    expected_sha256=str(row.get("payload_sha256") or ""),
                    expected_uncompressed_bytes=_safe_int(row.get("uncompressed_bytes"), 0),
                    content_encoding=str(row.get("content_encoding") or "zlib"),
                )
            except ReportSnapshotError as exc:
                errors[item_key] = str(exc)
        for item_key in normalized_keys:
            if item_key not in items and item_key not in errors:
                errors[item_key] = "snapshot item is missing"
        return {"reportId": report_id, "items": items, "errors": errors}

    def get_report_task_snapshot_items(
        self,
        tenant_id: str,
        report_id: str,
        item_keys: list[str],
    ) -> dict[str, Any] | None:
        if not self.get_report_task(tenant_id, report_id):
            return None
        return self.read_report_task_snapshot_payloads(report_id, item_keys)

    @staticmethod
    def _write_report_snapshot_bundle_file(path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_bytes(data)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def build_report_task_snapshot_bundle(
        self,
        tenant_id: str,
        report_id: str,
        *,
        force: bool = False,
    ) -> dict[str, Any] | None:
        bundle_path, metadata_path = _report_snapshot_bundle_paths(report_id)
        with _report_snapshot_bundle_lock(report_id):
            if not force and bundle_path.is_file() and metadata_path.is_file():
                try:
                    cached_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                    cached_bundle = bundle_path.read_bytes()
                except (OSError, json.JSONDecodeError):
                    cached_metadata = {}
                    cached_bundle = b""
                expected_bundle_sha256 = str(cached_metadata.get("bundleSha256") or "").strip().lower()
                if (
                    cached_metadata.get("reportId") == report_id
                    and cached_metadata.get("tenantId") == tenant_id
                    and _safe_int(cached_metadata.get("schemaVersion"), 0) == REPORT_SNAPSHOT_BUNDLE_VERSION
                    and _safe_int(cached_metadata.get("compressedBytes"), -1) == len(cached_bundle)
                    and len(expected_bundle_sha256) == 64
                    and hmac.compare_digest(
                        expected_bundle_sha256,
                        hashlib.sha256(cached_bundle).hexdigest(),
                    )
                ):
                    return {**cached_metadata, "path": str(bundle_path)}

            task = self.get_report_task(tenant_id, report_id)
            if not task:
                return None
            manifest = self.get_report_task_snapshot_manifest(tenant_id, report_id)
            if not manifest:
                return None
            if task.get("status") != "completed" or not manifest.get("snapshotReady"):
                raise ReportSnapshotError("report snapshot is not complete")
            manifest_items = list(manifest.get("items") or [])
            required_keys = [str(item.get("key") or "").strip() for item in manifest_items]
            required_keys = [key for key in required_keys if key]
            if not required_keys or len(required_keys) != _safe_int(manifest.get("requiredCount"), 0):
                raise ReportSnapshotError("report snapshot manifest is incomplete")
            snapshot = self.read_report_task_snapshot_payloads(report_id, required_keys)
            errors = dict(snapshot.get("errors") or {})
            payloads = dict(snapshot.get("items") or {})
            if errors:
                first_key, first_error = next(iter(errors.items()))
                raise ReportSnapshotError(f"snapshot item {first_key} cannot be bundled: {first_error}")
            if set(payloads) != set(required_keys):
                raise ReportSnapshotError(
                    f"report snapshot bundle is incomplete: {len(payloads)}/{len(required_keys)}"
                )
            task_summary = {key: value for key, value in task.items() if key != "items"}
            generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
            bundle = {
                "schemaVersion": REPORT_SNAPSHOT_BUNDLE_VERSION,
                "reportId": report_id,
                "tenantId": task.get("tenantId") or tenant_id,
                "generatedAt": generated_at,
                "task": task_summary,
                "manifest": manifest,
                "items": payloads,
            }
            raw = json.dumps(
                bundle,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
            compressed = gzip.compress(raw, compresslevel=6, mtime=0)
            metadata = {
                "schemaVersion": REPORT_SNAPSHOT_BUNDLE_VERSION,
                "reportId": report_id,
                "tenantId": task.get("tenantId") or tenant_id,
                "generatedAt": generated_at,
                "payloadSha256": hashlib.sha256(raw).hexdigest(),
                "bundleSha256": hashlib.sha256(compressed).hexdigest(),
                "uncompressedBytes": len(raw),
                "compressedBytes": len(compressed),
                "snapshotCount": len(payloads),
            }
            metadata_bytes = json.dumps(
                metadata,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
            self._write_report_snapshot_bundle_file(bundle_path, compressed)
            self._write_report_snapshot_bundle_file(metadata_path, metadata_bytes)
            return {**metadata, "path": str(bundle_path)}

    def get_report_task(self, tenant_id: str, report_id: str) -> dict[str, Any] | None:
        self.ensure_report_task_tables()
        normalized_tenant_id = normalize_report_task_scope_id(tenant_id, default=REPORT_TASK_DEFAULT_TENANT_ID)
        rows = self.run_lengjing_query(
            f"""
            SELECT t.*,
                   {report_task_text_hex_select_sql("t")}
            FROM {REPORT_TASKS_TABLE} t
            WHERE t.report_id = {mysql_string_literal(report_id)}
              AND t.tenant_id = {mysql_string_literal(normalized_tenant_id)}
            LIMIT 1
            """
        )
        if not rows:
            return None
        return report_task_row_payload(rows[0], self.get_report_task_items(report_id))

    def delete_report_task(self, tenant_id: str, report_id: str) -> bool:
        self.ensure_report_task_tables()
        normalized_tenant_id = normalize_report_task_scope_id(tenant_id, default=REPORT_TASK_DEFAULT_TENANT_ID)
        if not self.get_report_task(normalized_tenant_id, report_id):
            return False
        self.run_lengjing_query(
            f"""
            DELETE FROM {REPORT_TASK_ITEMS_TABLE}
            WHERE report_id IN (
                SELECT report_id FROM {REPORT_TASKS_TABLE}
                WHERE report_id = {mysql_string_literal(report_id)}
                  AND tenant_id = {mysql_string_literal(normalized_tenant_id)}
            );
            DELETE FROM {REPORT_TASKS_TABLE}
            WHERE report_id = {mysql_string_literal(report_id)}
              AND tenant_id = {mysql_string_literal(normalized_tenant_id)};
            """
        )
        task_files_dir = _report_snapshot_task_dir(report_id)
        if task_files_dir.exists():
            shutil.rmtree(task_files_dir)
        return True

    @staticmethod
    def report_task_generation_lease_seconds() -> int:
        configured = _safe_int(os.getenv("REPORT_TASK_LEASE_SECONDS", "300"), 300)
        return max(30, min(configured, 3600))

    @staticmethod
    def report_task_max_item_attempts() -> int:
        configured = _safe_int(os.getenv("REPORT_TASK_MAX_ITEM_ATTEMPTS", "3"), 3)
        return max(1, min(configured, 10))

    def claim_report_task_generation(self, report_id: str, run_token: str) -> bool:
        lease_seconds = self.report_task_generation_lease_seconds()
        rows = self.run_lengjing_query(
            f"""
            UPDATE {REPORT_TASKS_TABLE}
            SET run_token = {mysql_string_literal(run_token)},
                run_lease_until = DATE_ADD(NOW(), INTERVAL {lease_seconds} SECOND),
                updated_at = NOW()
            WHERE report_id = {mysql_string_literal(report_id)}
              AND status <> 'completed'
              AND (
                    run_token = ''
                 OR run_token = {mysql_string_literal(run_token)}
                 OR run_lease_until IS NULL
                 OR run_lease_until < NOW()
              );
            SELECT run_token, status
            FROM {REPORT_TASKS_TABLE}
            WHERE report_id = {mysql_string_literal(report_id)}
            LIMIT 1;
            """
        )
        return bool(rows) and str(rows[-1].get("run_token") or "") == run_token

    def renew_report_task_generation_claim(self, report_id: str, run_token: str) -> bool:
        lease_seconds = self.report_task_generation_lease_seconds()
        rows = self.run_lengjing_query(
            f"""
            UPDATE {REPORT_TASKS_TABLE}
            SET run_lease_until = DATE_ADD(NOW(), INTERVAL {lease_seconds} SECOND),
                updated_at = NOW()
            WHERE report_id = {mysql_string_literal(report_id)}
              AND run_token = {mysql_string_literal(run_token)};
            SELECT run_token
            FROM {REPORT_TASKS_TABLE}
            WHERE report_id = {mysql_string_literal(report_id)}
            LIMIT 1;
            """
        )
        return bool(rows) and str(rows[-1].get("run_token") or "") == run_token

    def release_report_task_generation_claim(self, report_id: str, run_token: str) -> None:
        self.run_lengjing_query(
            f"""
            UPDATE {REPORT_TASKS_TABLE}
            SET run_token = '', run_lease_until = NULL, updated_at = NOW()
            WHERE report_id = {mysql_string_literal(report_id)}
              AND run_token = {mysql_string_literal(run_token)}
            """
        )

    def update_report_task_progress(
        self,
        report_id: str,
        *,
        run_token: str,
        status: str | None = None,
        progress: int | None = None,
        completed_steps: int | None = None,
        processed_steps: int | None = None,
        total_steps: int | None = None,
        current_step: str | None = None,
        error_message: str | None = None,
        completed: bool = False,
    ) -> None:
        assignments = ["updated_at = NOW()"]
        if status is not None:
            assignments.append(f"status = {mysql_string_literal(status)}")
        if progress is not None:
            assignments.append(f"progress = {max(0, min(100, int(progress)))}")
        if completed_steps is not None:
            assignments.append(f"completed_steps = {max(0, int(completed_steps))}")
        if processed_steps is not None:
            assignments.append(f"processed_steps = {max(0, int(processed_steps))}")
        if total_steps is not None:
            assignments.append(f"total_steps = {max(0, int(total_steps))}")
        if current_step is not None:
            assignments.append(f"current_step = {mysql_string_literal(current_step[:250])}")
        if error_message is not None:
            assignments.append(f"error_message = {mysql_string_literal(error_message[:4000])}")
        if completed:
            assignments.append("completed_at = NOW()")
        self.run_lengjing_query(
            f"""
            UPDATE {REPORT_TASKS_TABLE}
            SET {', '.join(assignments)}
            WHERE report_id = {mysql_string_literal(report_id)}
              AND run_token = {mysql_string_literal(run_token)}
            """
        )

    def upsert_report_task_item(self, report_id: str, step: dict[str, Any], status: str, error_message: str) -> None:
        self.ensure_report_task_tables()
        body = step.get("body")
        url_text = str(step.get("url") or "")
        if body:
            url_text = f"{url_text} body={json.dumps(body, ensure_ascii=False, separators=(',', ':'))}"
        self.run_lengjing_query(
            f"""
            INSERT INTO {REPORT_TASK_ITEMS_TABLE}
                (report_id, item_key, label, method, url, status, attempt_count, error_message, started_at, finished_at)
            VALUES
                ({mysql_string_literal(report_id)}, {mysql_string_literal(str(step.get("key") or ""))},
                 {mysql_string_literal(str(step.get("label") or ""))}, {mysql_string_literal(str(step.get("method") or "GET"))},
                 {mysql_string_literal(url_text)}, {mysql_string_literal(status)}, {1 if status == 'running' else 0},
                 {mysql_string_literal(error_message[:4000])},
                 {'NOW()' if status == 'running' else 'NULL'}, {'NOW()' if status in {'completed', 'failed'} else 'NULL'})
            ON DUPLICATE KEY UPDATE
                label = VALUES(label),
                method = VALUES(method),
                url = VALUES(url),
                status = VALUES(status),
                attempt_count = attempt_count + IF(VALUES(status) = 'running', 1, 0),
                error_message = VALUES(error_message),
                started_at = IF(VALUES(status) = 'running', NOW(), started_at),
                finished_at = IF(VALUES(status) IN ('completed', 'failed'), NOW(), finished_at),
                updated_at = NOW()
            """
        )

    def report_task_base_url(self) -> str:
        host = "127.0.0.1" if str(self.args.host).strip() in {"0.0.0.0", ""} else str(self.args.host).strip()
        return f"http://{host}:{int(self.args.port)}"

    def call_report_task_step(self, step: dict[str, Any]) -> Any:
        method = str(step.get("method") or "GET").upper()
        endpoint = str(step.get("url") or "")
        full_url = endpoint if endpoint.startswith("http") else f"{self.report_task_base_url()}{endpoint}"
        if method == "POST":
            body = json.dumps(step.get("body") or {}, ensure_ascii=False).encode("utf-8")
            request = Request(full_url, data=body, method="POST", headers={"Content-Type": "application/json; charset=utf-8"})
        else:
            request = Request(full_url, method="GET")
        local_opener = build_opener(ProxyHandler({}))
        with local_opener.open(request, timeout=int(os.getenv("REPORT_TASK_STEP_TIMEOUT", "120"))) as response:
            payload = json.loads(response.read().decode("utf-8") or "{}")
        if isinstance(payload, dict) and (payload.get("ok") is False or payload.get("success") is False):
            raise RuntimeError(str(payload.get("error") or "接口返回失败状态"))
        return payload

    def run_report_task_generation(self, report_id: str) -> None:
        with REPORT_TASK_LOCK:
            if report_id in REPORT_TASK_RUNNING:
                return
            REPORT_TASK_RUNNING.add(report_id)
        run_token = uuid.uuid4().hex
        claimed = False
        try:
            if not self.claim_report_task_generation(report_id, run_token):
                return
            claimed = True
            rows = self.run_lengjing_query(
                f"""
                SELECT t.*,
                       {report_task_text_hex_select_sql("t")}
                FROM {REPORT_TASKS_TABLE} t
                WHERE t.report_id = {mysql_string_literal(report_id)}
                LIMIT 1
                """
            )
            if not rows:
                return
            task = report_task_row_payload(rows[0])
            selection = task.get("selection") or {}
            steps = self.build_report_task_step_specs(selection)
            total_steps = len(steps)
            completed_keys = self.completed_report_task_snapshot_keys(report_id)
            completed_keys.intersection_update(str(step.get("key") or "").strip() for step in steps)
            item_attempts = {
                str(item.get("key") or ""): _safe_int(item.get("attemptCount"), 0)
                for item in self.get_report_task_items(report_id)
            }
            max_attempts = self.report_task_max_item_attempts()
            completed = len(completed_keys)
            processed = completed
            self.update_report_task_progress(
                report_id,
                run_token=run_token,
                status="generating",
                progress=min(99, round((completed / max(total_steps, 1)) * 100)),
                completed_steps=completed,
                processed_steps=processed,
                total_steps=total_steps,
                current_step="继续生成报告快照" if completed else "开始生成报告快照",
                error_message="",
            )
            failed_errors: list[str] = []
            for step in steps:
                item_key = str(step.get("key") or "").strip()
                if item_key in completed_keys:
                    continue
                label = str(step.get("label") or step.get("key") or "报告数据")
                attempt_count = item_attempts.get(item_key, 0)
                if attempt_count >= max_attempts:
                    failed_errors.append(f"{label}: 已达到最大尝试次数 {max_attempts}")
                    processed += 1
                    self.update_report_task_progress(
                        report_id,
                        run_token=run_token,
                        status="generating",
                        processed_steps=processed,
                        completed_steps=completed,
                        progress=min(99, round((completed / max(total_steps, 1)) * 100)),
                        current_step=f"{label}已达到重试上限",
                    )
                    continue
                if not self.renew_report_task_generation_claim(report_id, run_token):
                    raise ReportTaskLeaseLostError("report task generation lease was lost")
                self.upsert_report_task_item(report_id, step, "running", "")
                self.update_report_task_progress(
                    report_id,
                    run_token=run_token,
                    status="generating",
                    processed_steps=processed,
                    completed_steps=completed,
                    progress=min(99, round((completed / max(total_steps, 1)) * 100)),
                    current_step=f"正在生成{label}",
                )
                try:
                    payload = self.call_report_task_step(step)
                    if not self.renew_report_task_generation_claim(report_id, run_token):
                        raise ReportTaskLeaseLostError("report task generation lease was lost")
                    self.store_report_task_payload(report_id, step, payload)
                    completed += 1
                    completed_keys.add(item_key)
                    self.upsert_report_task_item(report_id, step, "completed", "")
                except ReportTaskLeaseLostError:
                    raise
                except Exception as exc:  # noqa: BLE001 - keep progressing and record exact failed step.
                    message = str(exc)
                    failed_errors.append(f"{label}: {message}")
                    self.upsert_report_task_item(report_id, step, "failed", message)
                processed += 1
                self.update_report_task_progress(
                    report_id,
                    run_token=run_token,
                    status="generating",
                    processed_steps=processed,
                    completed_steps=completed,
                    progress=min(99, round((completed / max(total_steps, 1)) * 100)),
                    current_step=f"已处理{processed}/{total_steps}项",
                )
            if failed_errors:
                self.update_report_task_progress(
                    report_id,
                    run_token=run_token,
                    status="failed",
                    progress=min(99, round((completed / max(total_steps, 1)) * 100)),
                    completed_steps=completed,
                    processed_steps=processed,
                    total_steps=total_steps,
                    current_step=f"快照未完成，{len(failed_errors)}项待重试",
                    error_message="；".join(failed_errors[-8:]),
                )
            else:
                self.update_report_task_progress(
                    report_id,
                    run_token=run_token,
                    status="completed",
                    progress=100,
                    completed_steps=total_steps,
                    processed_steps=total_steps,
                    total_steps=total_steps,
                    current_step="报告快照生成完成",
                    error_message="",
                    completed=True,
                )
                try:
                    self.build_report_task_snapshot_bundle(
                        str(task.get("tenantId") or REPORT_TASK_DEFAULT_TENANT_ID),
                        report_id,
                        force=True,
                    )
                except Exception:  # noqa: BLE001 - complete item snapshots remain the read-only fallback.
                    traceback.print_exc()
        except ReportTaskLeaseLostError:
            return
        except Exception as exc:  # noqa: BLE001 - persist terminal task failures for the list page.
            traceback.print_exc()
            try:
                self.update_report_task_progress(
                    report_id,
                    run_token=run_token,
                    status="failed",
                    progress=99,
                    current_step="报告快照生成失败",
                    error_message=str(exc),
                )
            except Exception:  # noqa: BLE001 - the task may have been deleted while running.
                traceback.print_exc()
        finally:
            if claimed:
                try:
                    self.release_report_task_generation_claim(report_id, run_token)
                except Exception:  # noqa: BLE001 - a deleted task has nothing left to release.
                    traceback.print_exc()
            with REPORT_TASK_LOCK:
                REPORT_TASK_RUNNING.discard(report_id)

    def start_report_task_async(self, report_id: str) -> None:
        thread = threading.Thread(target=self.run_report_task_generation, args=(report_id,), daemon=True)
        thread.start()

    def get_position_profile_map(self, titles: list[str]) -> dict[str, dict[str, Any]]:
        unique_titles = []
        seen: set[str] = set()
        for title in titles:
            clean_title = (clean_recruitment_job_name(title) or title or "").strip()
            if not clean_title or clean_title in seen:
                continue
            seen.add(clean_title)
            unique_titles.append(clean_title)
        if not unique_titles:
            return {}
        title_sql = ", ".join(mysql_string_literal(title) for title in unique_titles)
        try:
            rows = self.run_lengjing_query(
                f"""
                SELECT {POSITION_PROFILE_SELECT_SQL}
                FROM lengjing.{POSITION_PROFILE_TABLE}
                WHERE {POSITION_PROFILE_CAPABILITY_WHERE}
                  AND {POSITION_PROFILE_TITLE_SQL} IN ({title_sql})
                """
            )
        except RuntimeError:
            return {}
        profile_map: dict[str, dict[str, Any]] = {}
        for row in rows:
            profile = position_profile_from_row(row)
            title = str(profile.get("positionTitle") or "").strip()
            if not title:
                continue
            profile_map[title] = profile
            profile_map[normalize_position_profile_title(title)] = profile
        missing_titles = [
            title
            for title in unique_titles
            if title not in profile_map and normalize_position_profile_title(title) not in profile_map
        ]
        if missing_titles:
            for title, profile in self.find_position_profiles_by_titles(missing_titles).items():
                profile_title = str(profile.get("positionTitle") or "").strip()
                if not profile_title:
                    continue
                profile_map[title] = profile
                profile_map[normalize_position_profile_title(title)] = profile
                profile_map[profile_title] = profile
                profile_map[normalize_position_profile_title(profile_title)] = profile
        return profile_map

    def get_all_position_profiles(self) -> list[dict[str, Any]]:
        try:
            rows = self.run_lengjing_query(
                f"""
                SELECT {POSITION_PROFILE_SELECT_SQL}
                FROM lengjing.{POSITION_PROFILE_TABLE}
                WHERE {POSITION_PROFILE_CAPABILITY_WHERE}
                ORDER BY {POSITION_PROFILE_ID_SQL} ASC
                """
            )
        except RuntimeError:
            return []
        return [position_profile_from_row(row) for row in rows]

    @staticmethod
    def position_profile_title_match_score(requested_title: str, profile_title: str) -> int:
        requested = normalize_position_profile_title(requested_title)
        profile = normalize_position_profile_title(profile_title)
        if not requested or not profile:
            return 1_000_000
        if requested == profile:
            return 0
        if requested in profile or profile in requested:
            return 10 + abs(len(requested) - len(profile))
        loose_requested = requested.replace("无人机", "").replace("低空", "").replace("岗位", "")
        loose_profile = profile.replace("无人机", "").replace("低空", "").replace("岗位", "")
        if len(loose_requested) >= 2 and len(loose_profile) >= 2:
            if loose_requested in {"飞手", "驾驶员", "操控员"} and "通用" in loose_profile:
                return 50 + abs(len(loose_requested) - len(loose_profile))
            if loose_requested == loose_profile:
                return 100 + abs(len(requested) - len(profile))
            if loose_requested in loose_profile or loose_profile in loose_requested:
                return 200 + abs(len(loose_requested) - len(loose_profile))
        return 1_000_000

    def find_position_profiles_by_titles(self, titles: list[str]) -> dict[str, dict[str, Any]]:
        profiles = self.get_all_position_profiles()
        matched: dict[str, dict[str, Any]] = {}
        used_ids: set[int] = set()
        for title in titles:
            clean_title = (clean_recruitment_job_name(title) or title or "").strip()
            if not clean_title:
                continue
            candidates = sorted(
                (
                    (self.position_profile_title_match_score(clean_title, str(profile.get("positionTitle") or "")), profile)
                    for profile in profiles
                ),
                key=lambda item: (
                    item[0],
                    int(item[1].get("positionId") or 0),
                ),
            )
            if not candidates or candidates[0][0] >= 1_000_000:
                continue
            profile = candidates[0][1]
            profile_id = int(profile.get("positionId") or 0)
            if profile_id and profile_id in used_ids:
                matched[clean_title] = profile
                continue
            if profile_id:
                used_ids.add(profile_id)
            matched[clean_title] = profile
        return matched

    def get_position_profiles_for_selection(
        self,
        position_ids: list[int],
        position_titles: list[str],
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        if position_ids:
            clauses.append(f"{POSITION_PROFILE_ID_SQL} IN ({sql_int_list(position_ids)})")
        clean_titles = [
            clean_recruitment_job_name(title) or title
            for title in position_titles
            if str(title or "").strip()
        ]
        if clean_titles:
            title_sql = ", ".join(mysql_string_literal(title) for title in clean_titles)
            clauses.append(f"{POSITION_PROFILE_TITLE_SQL} IN ({title_sql})")
        if not clauses:
            return []
        try:
            rows = self.run_lengjing_query(
                f"""
                SELECT {POSITION_PROFILE_SELECT_SQL}
                FROM lengjing.{POSITION_PROFILE_TABLE}
                WHERE {POSITION_PROFILE_CAPABILITY_WHERE}
                  AND ({" OR ".join(f"({clause})" for clause in clauses)})
                ORDER BY {POSITION_PROFILE_ID_SQL} ASC
                """
            )
        except RuntimeError:
            return []
        profiles = [position_profile_from_row(row) for row in rows]
        existing_ids = {int(profile.get("positionId") or 0) for profile in profiles}
        existing_titles = {
            normalize_position_profile_title(str(profile.get("positionTitle") or ""))
            for profile in profiles
        }
        missing_titles = [
            title
            for title in clean_titles
            if normalize_position_profile_title(title) not in existing_titles
        ]
        if missing_titles:
            for profile in self.find_position_profiles_by_titles(missing_titles).values():
                profile_id = int(profile.get("positionId") or 0)
                if profile_id and profile_id in existing_ids:
                    continue
                profiles.append(profile)
                if profile_id:
                    existing_ids.add(profile_id)
        order_by_id = {position_id: index for index, position_id in enumerate(position_ids)}
        order_by_title = {
            normalize_position_profile_title(title): index
            for index, title in enumerate(clean_titles)
        }
        def selected_title_order(profile: dict[str, Any]) -> tuple[int, int]:
            profile_title = str(profile.get("positionTitle") or "")
            normalized_title = normalize_position_profile_title(profile_title)
            if normalized_title in order_by_title:
                return (order_by_title[normalized_title], 0)
            scored = [
                (self.position_profile_title_match_score(title, profile_title), index)
                for index, title in enumerate(clean_titles)
            ]
            score, index = min(scored, default=(1_000_000, 10_000), key=lambda item: (item[0], item[1]))
            return (index if score < 1_000_000 else 10_000, score)
        return sorted(
            profiles,
            key=lambda profile: (
                order_by_id.get(int(profile.get("positionId") or 0), 10_000),
                selected_title_order(profile),
                int(profile.get("positionId") or 0),
            ),
        )

    def enrich_rank_items_with_position_profiles(
        self,
        items: list[dict[str, Any]],
        profile_map: dict[str, dict[str, Any]],
    ) -> None:
        for item in items:
            title = str(item.get("title") or "").strip()
            profile = profile_map.get(title) or profile_map.get(normalize_position_profile_title(title))
            if not profile:
                continue
            duty_short = str(profile.get("jobDutyShort") or "").strip()
            duty_points = profile.get("jobDutyPoints") if isinstance(profile.get("jobDutyPoints"), list) else []
            if duty_short:
                item["responsibility"] = duty_short
                item["jobDuty"] = duty_short
                item["responsibilityRequirement"] = duty_short
            if duty_points:
                item["responsibilities"] = duty_points
            item["positionProfile"] = profile

    def key_enterprise_requirement_text(self, row: dict[str, str]) -> str:
        parts: list[str] = []
        qualification = section_null_if_blank(row.get("qualification"))
        experience = section_null_if_blank(row.get("experience"))
        if qualification:
            parts.append(f"学历：{qualification}")
        if experience:
            parts.append(f"经验：{experience}")
        requirement = section_sample_limit(strip_html_text(row.get("requirement_text") or ""), 90)
        if requirement:
            parts.append(f"要求：{requirement}")
        return "；".join(parts) or "以岗位详情为准"

    def parse_recruitment_requirement_parts(
        self,
        qualification: str = "",
        experience: str = "",
        requirement_text: str = "",
    ) -> dict[str, str]:
        full_requirement = strip_html_text(requirement_text or "")
        clean_requirement = full_requirement

        def meaningful_part(value: str) -> str:
            text = (value or "").strip(" ；;。")
            text = re.split(
                r"[；;。\n\r]\s*(?:学历|学历要求|教育背景|经验|经验要求|工作经验|岗位要求|招聘要求|任职要求|要求|岗位职责|职责)\s*[:：]",
                text,
                maxsplit=1,
            )[0].strip(" ；;。")
            return "" if re.fullmatch(r"[\d\s.、,，;；:：)）(（\-]+", text) else text

        def extract(labels: tuple[str, ...]) -> str:
            for label in labels:
                pattern = rf"(?:^|[；;。\n\r\s]){re.escape(label)}\s*[:：]\s*(.*?)(?=[；;。\n\r]\s*(?:学历|学历要求|教育背景|经验|经验要求|工作经验|岗位要求|招聘要求|任职要求|要求|岗位职责|职责)\s*[:：]|$)"
                match = re.search(pattern, clean_requirement)
                if match:
                    part = meaningful_part(match.group(1))
                    if part:
                        return part
            return ""

        education = section_null_if_blank(qualification) or extract(("学历", "学历要求", "教育背景"))
        exp = section_null_if_blank(experience) or extract(("经验", "经验要求", "工作经验"))
        responsibility = (
            extract(("岗位职责", "职责"))
            or extract(("要求", "岗位要求", "招聘要求"))
            or clean_requirement
        )
        return {
            "educationRequirement": education or "",
            "experienceRequirement": exp or "",
            "responsibilityRequirement": section_sample_limit(responsibility, 180) or "",
        }

    def get_key_enterprise_recruitment(self, limit: int = 6) -> dict[str, Any]:
        row_limit = max(1, min(int(limit or 6), 12))
        enterprises: list[dict[str, Any]] = []
        for config in KEY_ENTERPRISE_RECRUITMENT_CONFIGS:
            aliases = tuple(str(alias) for alias in config["aliases"])
            alias_clauses = " OR ".join(
                f"j.company LIKE {mysql_string_literal('%' + alias + '%')}"
                for alias in aliases
            )
            rows = self.run_lengjing_query(
                f"""
                SELECT HEX(COALESCE(NULLIF(TRIM(j.company), ''), '未知企业')) AS company_hex,
                       HEX(COALESCE(NULLIF(TRIM(j.title), ''), '未命名职位')) AS title_hex,
                       COUNT(*) AS count,
                       MAX(rel.match_score) AS match_score,
                       HEX(COALESCE(NULLIF(MAX(j.salary_raw), ''), '面议')) AS salary_hex,
                       HEX(COALESCE(NULLIF(MAX(j.qualification), ''), '')) AS qualification_hex,
                       HEX(COALESCE(NULLIF(MAX(j.experience), ''), '')) AS experience_hex,
                       HEX(LEFT(
                           REPLACE(
                               REPLACE(
                                   REPLACE(COALESCE(NULLIF(MAX(j.job_requirements), ''), NULLIF(MAX(j.description), ''), ''), CHAR(13), ' '),
                                   CHAR(10),
                                   ' '
                               ),
                               CHAR(9),
                               ' '
                           ),
                           180
                       )) AS requirement_text_hex,
                       HEX(COALESCE(NULLIF(MAX(j.source), ''), '')) AS source_hex
                FROM lengjing.ylt_claw_jobs j
                JOIN (
                    SELECT job_id, MAX(match_confidence) AS match_score
                    FROM lengjing.ylt_claw_job_position_relation
                    WHERE match_confidence > 0
                    GROUP BY job_id
                ) rel ON rel.job_id = j.id
                WHERE j.status = 1
                  AND j.delete_time = 0
                  AND ({alias_clauses})
                GROUP BY j.company, j.title
                ORDER BY count DESC, j.company ASC, j.title ASC
                LIMIT {row_limit};
                """
            )
            enterprises.append(
                {
                    "id": config["id"],
                    "name": config["name"],
                    "aliases": list(aliases),
                    "rows": [
                        self.build_key_enterprise_recruitment_row(row, str(config["name"]))
                        for row in rows
                    ],
                }
            )
        return {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "source": {
                "database": "lengjing",
                "table": "ylt_claw_jobs",
                "matchTable": "ylt_claw_job_position_relation",
                "scoreField": "match_confidence",
                "scoreFilter": "match_confidence > 0",
                "matchFields": [
                    "company",
                    "title",
                    "salary_raw",
                    "qualification",
                    "experience",
                    "job_requirements",
                    "description",
                ],
            },
            "enterprises": enterprises,
        }

    def get_province_key_enterprises(self, raw_province: str, raw_city: str = "", raw_district: str = "") -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        if province == "全国":
            province = ""
        city = normalize_talent_demand_city(raw_city)
        district = (raw_district or "").strip()
        if not province and raw_city:
            province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
        if not province:
            return {
                "province": None,
                "total": 0,
                "rows": [],
                "missingProvince": True,
                "message": "重点企业未返回：请传入 province，或传入可识别的 city/district；后端不会回退其他地区。",
                "dataPath": str(PROVINCE_KEY_ENTERPRISES_DATA_FILE),
            }
        aliases = {province}
        aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
        alias_sql = ", ".join(mysql_string_literal(alias) for alias in sorted(aliases))
        db_error = ""
        try:
            db_rows = self.run_lengjing_query(
                f"""
                SELECT *
                FROM lengjing.{PROVINCE_KEY_ENTERPRISES_TABLE}
                WHERE province IN ({alias_sql})
                  AND is_active = 1
                ORDER BY rank_no ASC
                LIMIT 20;
                """
            )
        except Exception as exc:  # noqa: BLE001 - DB-first path must never break JSON fallback.
            db_rows = []
            db_error = str(exc)
        if db_rows:
            clean_rows = [
                normalize_province_key_enterprise_db_row(row, index, province)
                for index, row in enumerate(db_rows[:20], start=1)
            ]
            matched_province = str(db_rows[0].get("province") or province)
            message = None
            if city or district:
                message = "重点企业按省份固定返回 20 条；city/district 仅用于筛选上下文回显，不截断省级重点企业样本。"
            return {
                "province": matched_province,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "total": len(clean_rows),
                "rows": clean_rows,
                "message": message,
                "source": {
                    "type": "mysql",
                    "database": "lengjing",
                    "table": PROVINCE_KEY_ENTERPRISES_TABLE,
                    "selectionRule": "province + is_active=1; rank_no ASC; LIMIT 20",
                    "runtimeReadsDatabase": True,
                    "runtimeCallsModel": False,
                },
                "filter": {
                    "scope": "province-only",
                    "province": matched_province,
                    "cityContext": format_talent_demand_city_scope(city) if city else None,
                    "districtContext": district or None,
                },
            }
        entry = province_key_enterprises_entry(province)
        store = load_province_key_enterprises_store()
        if not entry:
            return {
                "province": province,
                "total": 0,
                "rows": [],
                "missingProvince": province,
                "message": f"重点企业未返回：本地重点企业数据未包含{province}，后端不会回退其他省份。",
                "dataPath": str(PROVINCE_KEY_ENTERPRISES_DATA_FILE),
                "source": {
                    "type": "db_fallback_json",
                    "path": str(PROVINCE_KEY_ENTERPRISES_DATA_FILE),
                    "sourceTable": store.get("sourceTable"),
                    "provinceCount": len(store.get("regions") or {}),
                    "database": "lengjing",
                    "table": PROVINCE_KEY_ENTERPRISES_TABLE,
                    "runtimeReadsDatabase": False,
                    "runtimeCallsModel": False,
                    "fallbackReason": db_error or "db_rows_empty",
                },
            }
        matched_province = str(entry.get("_matchedProvince") or province)
        rows = entry.get("rows") if isinstance(entry.get("rows"), list) else []
        clean_rows = [normalize_province_key_enterprise_row(row) for row in rows if isinstance(row, dict)]
        message = None
        if city or district:
            message = "重点企业按省份固定返回 20 条；city/district 仅用于筛选上下文回显，不截断省级重点企业样本。"
        return {
            "province": matched_province,
            "city": format_talent_demand_city_scope(city) if city else None,
            "district": district or None,
            "total": len(clean_rows),
            "rows": clean_rows,
            "message": message,
            "dataPath": str(PROVINCE_KEY_ENTERPRISES_DATA_FILE),
            "source": {
                "type": "db_fallback_json",
                "path": str(PROVINCE_KEY_ENTERPRISES_DATA_FILE),
                "sourceTable": store.get("sourceTable"),
                "selectionRule": store.get("selectionRule"),
                "demandJobRule": store.get("demandJobRule"),
                "provinceCount": len(store.get("regions") or {}),
                "rowsPerProvince": store.get("rowsPerProvince"),
                "database": "lengjing",
                "table": PROVINCE_KEY_ENTERPRISES_TABLE,
                "runtimeCallsModel": False,
                "runtimeReadsDatabase": False,
                "fallbackReason": db_error or "db_rows_empty",
            },
            "filter": {
                "province": matched_province,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "scope": "province-only",
            },
        }

    def get_province_application_scenarios(self, raw_province: str, raw_city: str = "", raw_district: str = "") -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        if province == "全国":
            province = ""
        city = normalize_talent_demand_city(raw_city)
        district = (raw_district or "").strip()
        if not province and raw_city:
            province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((raw_city or "").strip(), "")
        store = load_province_application_scenarios_store()
        if not province:
            return {
                "province": None,
                "content": "",
                "summary": "",
                "text": "",
                "paragraphs": [],
                "items": [],
                "scenarios": [],
                "rows": [],
                "total": 0,
                "missingProvince": True,
                "message": "应用场景未返回：请传入 province，city/district 仅作为上下文，不用于市县级筛选。",
                "source": {
                    "type": "local_json",
                    "path": str(PROVINCE_APPLICATION_SCENARIOS_DATA_FILE),
                    "sourceTextFile": store.get("sourceTextFile") or store.get("sourceText"),
                    "sourceText": store.get("sourceText") or store.get("sourceTextFile"),
                    "provinceCount": len(store.get("regions") or {}),
                },
                "filter": {"scope": "province-only", "province": None, "cityContext": format_talent_demand_city_scope(city) if city else None, "districtContext": district or None},
            }
        aliases = {province}
        aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
        alias_sql = ", ".join(mysql_string_literal(alias) for alias in sorted(aliases))
        try:
            db_rows = self.run_lengjing_query(
                f"""
                SELECT province, content, paragraphs_json, rows_json, row_count, source_pdf, generated_at
                FROM lengjing.{PROVINCE_APPLICATION_SCENARIOS_TABLE}
                WHERE province IN ({alias_sql})
                LIMIT 1;
                """
            )
        except RuntimeError:
            db_rows = []
        if db_rows:
            row = db_rows[0]
            matched_province = str(row.get("province") or province)
            content = str(row.get("content") or "").strip()
            try:
                paragraphs_payload = json.loads(row.get("paragraphs_json") or "[]")
            except ValueError:
                paragraphs_payload = []
            try:
                scenario_rows_payload = json.loads(row.get("rows_json") or "[]")
            except ValueError:
                scenario_rows_payload = []
            paragraphs = [str(item).strip() for item in paragraphs_payload if str(item or "").strip()] if isinstance(paragraphs_payload, list) else []
            scenario_rows = [item for item in scenario_rows_payload if isinstance(item, dict)] if isinstance(scenario_rows_payload, list) else []
            message = None
            if city or district:
                message = "应用场景按省级内容返回；city/district 仅作为选择上下文回显，不做市县级截断。"
            return {
                "province": matched_province,
                "cityContext": format_talent_demand_city_scope(city) if city else None,
                "districtContext": district or None,
                "content": content,
                "summary": content,
                "text": content,
                "paragraphs": paragraphs or ([content] if content else []),
                "items": scenario_rows,
                "scenarios": scenario_rows,
                "rows": scenario_rows,
                "total": len(scenario_rows),
                "missingProvince": False,
                "message": message,
                "source": {
                    "type": "mysql",
                    "database": "lengjing",
                    "table": PROVINCE_APPLICATION_SCENARIOS_TABLE,
                    "sourcePdf": row.get("source_pdf") or "",
                    "generatedAt": row.get("generated_at") or "",
                    "runtimeReadsDatabase": True,
                    "runtimeCallsModel": False,
                },
                "filter": {
                    "scope": "province-only",
                    "province": matched_province,
                    "cityContext": format_talent_demand_city_scope(city) if city else None,
                    "districtContext": district or None,
                },
            }
        entry = province_application_scenarios_entry(province)
        if not entry:
            return {
                "province": province,
                "content": "",
                "summary": "",
                "text": "",
                "paragraphs": [],
                "items": [],
                "scenarios": [],
                "rows": [],
                "total": 0,
                "missingProvince": province,
                "message": f"应用场景未返回：本地应用场景数据未包含{province}，后端不会回退其他省份。",
                "source": {
                    "type": "local_json",
                    "path": str(PROVINCE_APPLICATION_SCENARIOS_DATA_FILE),
                    "sourceTextFile": store.get("sourceTextFile") or store.get("sourceText"),
                    "sourceText": store.get("sourceText") or store.get("sourceTextFile"),
                    "provinceCount": len(store.get("regions") or {}),
                },
                "filter": {"scope": "province-only", "province": province, "cityContext": format_talent_demand_city_scope(city) if city else None, "districtContext": district or None},
            }
        matched_province = str(entry.get("_matchedProvince") or province)
        items = [item for item in entry.get("items", []) if isinstance(item, dict)] if isinstance(entry.get("items"), list) else []
        scenarios = [item for item in entry.get("scenarios", []) if isinstance(item, dict)] if isinstance(entry.get("scenarios"), list) else items
        rows = [item for item in entry.get("rows", []) if isinstance(item, dict)] if isinstance(entry.get("rows"), list) else scenarios
        paragraphs = [str(item) for item in entry.get("paragraphs", []) if str(item).strip()] if isinstance(entry.get("paragraphs"), list) else []
        content = str(entry.get("content") or (paragraphs[0] if paragraphs else "")).strip()
        summary = str(entry.get("summary") or content).strip()
        text = str(entry.get("text") or content).strip()
        message = None
        if city or district:
            message = "应用场景按省级内容返回；city/district 仅作为选择上下文回显，不做市县级截断。"
        return {
            "province": matched_province,
            "cityContext": format_talent_demand_city_scope(city) if city else None,
            "districtContext": district or None,
            "content": content,
            "summary": summary,
            "text": text,
            "paragraphs": paragraphs or ([content] if content else []),
            "items": items,
            "scenarios": scenarios,
            "rows": rows,
            "total": len(rows),
            "missingProvince": False,
            "message": message,
            "source": {
                "type": "local_json",
                "path": str(PROVINCE_APPLICATION_SCENARIOS_DATA_FILE),
                "sourceTextFile": store.get("sourceTextFile") or store.get("sourceText"),
                "sourceText": store.get("sourceText") or store.get("sourceTextFile"),
                "generatedAt": store.get("generatedAt"),
                "provinceCount": len(store.get("regions") or {}),
                "expectedProvinceCount": store.get("expectedProvinceCount"),
                "cleaningRule": store.get("cleaningRule"),
                "runtimeReadsDatabase": False,
                "runtimeCallsModel": False,
            },
            "filter": {
                "scope": "province-only",
                "province": matched_province,
                "cityContext": format_talent_demand_city_scope(city) if city else None,
                "districtContext": district or None,
            },
        }

    def industry_scale_cache_key(self, province: str, city: str, major: str) -> str:
        if province:
            return "||".join(("province-sample-v1", province or "-", major or "-"))
        return "||".join(("national-v1", major or "-"))

    def industry_scale_filter_payload(self, province: str, city: str, major: str) -> dict[str, Any]:
        city_label = format_talent_demand_city_scope(city) if city else ""
        return {
            "scope": "province" if province else "national",
            "province": province or "全国",
            "cityContext": city_label or None,
            "city": None,
            "major": major or None,
            "scopeLabel": " / ".join(part for part in ((province or "全国"), major) if part),
        }

    def load_industry_scale_cache(self) -> dict[str, Any]:
        path = self.industry_scale_cache_path()
        if not path.exists():
            return {"templateVersion": "industry-scale-web-v1", "items": {}}
        try:
            payload = json.loads(read_text(path))
        except (OSError, json.JSONDecodeError):
            return {"templateVersion": "industry-scale-web-v1", "items": {}}
        if not isinstance(payload, dict):
            return {"templateVersion": "industry-scale-web-v1", "items": {}}
        if not isinstance(payload.get("items"), dict):
            payload["items"] = {}
        payload.setdefault("templateVersion", "industry-scale-web-v1")
        return payload

    def save_industry_scale_cache(self, payload: dict[str, Any]) -> None:
        path = self.industry_scale_cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def prune_industry_scale_stale_city_cache(self, cache: dict[str, Any], province: str, major: str) -> int:
        items = cache.get("items")
        if not isinstance(items, dict) or not province:
            return 0
        removed = 0
        for key in list(items.keys()):
            parts = str(key).split("||")
            if len(parts) == 3 and parts[0] == province and parts[1] not in {"", "-"}:
                items.pop(key, None)
                removed += 1
        return removed

    def industry_scale_fallback_payload(
        self,
        province: str,
        city: str,
        major: str,
        reason: str,
        cached: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        scope_label = " / ".join(part for part in (province or "全国", major) if part)
        if cached:
            return {
                **cached,
                "fallback": True,
                "fallbackReason": reason,
                "cachePath": str(self.industry_scale_cache_path()),
                "filter": self.industry_scale_filter_payload(province, city, major),
            }
        local_payload = self.local_industry_scale_fallback_payload(province, city, major, reason)
        if local_payload:
            try:
                cache = self.load_industry_scale_cache()
                key = self.industry_scale_cache_key(province, city, major)
                local_payload["cacheKey"] = key
                cache.setdefault("items", {})[key] = local_payload
                cache["updatedAt"] = local_payload.get("generatedAt") or datetime.now().astimezone().isoformat(timespec="seconds")
                self.save_industry_scale_cache(cache)
            except Exception as exc:  # noqa: BLE001 - cache persistence must not block report rendering.
                print(f"industry scale local fallback cache save failed: {exc}", file=sys.stderr)
            return local_payload
        return {
            "content": (
                f"{scope_label or '所选区域与专业'}产业规模数据正在生成中。"
                "本次报告将优先采用省级公开资料与企业样本数据库交叉校验，待数据返回后自动更新。"
            ),
            "analysis": (
                f"从人才培养角度看，{major or '低空经济相关专业'}需要围绕低空制造、运行服务、数据处理和安全保障等环节，"
                "持续完善课程、实训与岗位能力标准。"
            ),
            "sources": [],
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "fallback": True,
            "fallbackReason": reason,
            "cachePath": str(self.industry_scale_cache_path()),
            "filter": self.industry_scale_filter_payload(province, city, major),
        }

    def local_industry_scale_fallback_payload(self, province: str, city: str, major: str, reason: str) -> dict[str, Any] | None:
        province_label = province or "全国"
        major_label = major or "低空经济相关专业"
        city_label = format_talent_demand_city_scope(city) if city else ""
        try:
            sample_data = self.get_sample_distribution(province, "", "", "")
        except Exception as exc:  # noqa: BLE001 - do not let fallback break the report.
            print(f"industry scale local fallback sample query failed: {exc}", file=sys.stderr)
            return None

        total = _safe_int(sample_data.get("enterpriseTotal", sample_data.get("total")))
        city_rows = [
            row for row in sample_data.get("detailRows", [])
            if _safe_int(row.get("count")) > 0
        ]
        city_rows = sorted(city_rows, key=lambda row: _safe_int(row.get("count")), reverse=True)
        top_cities = city_rows[:5]
        city_text = "、".join(
            f"{row.get('label') or row.get('region') or '未知'}({_safe_int(row.get('count')):,}家)"
            for row in top_cities
        )

        chain_rows = [
            row for row in sample_data.get("chainDistribution", [])
            if (row.get("layer") or "") != "未标注" and _safe_int(row.get("count")) > 0
        ]
        chain_total = sum(_safe_int(row.get("count")) for row in chain_rows)
        chain_text = "、".join(
            f"{row.get('layer')}环节{_safe_int(row.get('count')):,}家"
            for row in sorted(chain_rows, key=lambda row: _safe_int(row.get("count")), reverse=True)[:3]
        )
        category_rows = [
            row for row in sample_data.get("chainIndustryRows", [])
            if _safe_int(row.get("count")) > 0
        ]
        category_rows = sorted(category_rows, key=lambda row: _safe_int(row.get("count")), reverse=True)
        category_items: list[str] = []
        seen_categories: set[str] = set()
        for row in category_rows:
            category = str(row.get("name") or row.get("industry") or "").strip()
            if not category or category == "未标注品类" or category in seen_categories:
                continue
            seen_categories.add(category)
            category_items.append(f"{category}（{_safe_int(row.get('count')):,}家）")
            if len(category_items) >= 4:
                break
        category_text = "、".join(category_items)

        if not total:
            return None

        city_clause = f"，其中样本主要集中在{city_text}" if city_text else ""
        chain_clause = f"从产业链环节看，数据库已识别的企业主要分布在{chain_text}。" if chain_text else ""
        category_clause = f"细分业态中，{category_text}等方向较为突出。" if category_text else ""
        content = (
            f"从省级样本口径看，{province_label}低空经济相关企业样本共{total:,}家{city_clause}。"
            f"{chain_clause}{category_clause}"
        )
        analysis = (
            f"总体来看，{province_label}低空经济产业呈现“核心城市集聚、产业链多环节协同、应用服务与装备配套并进”的发展特征。"
            "企业分布向头部城市集中，说明产业发展对城市产业基础、配套资源和场景承载能力依赖较强；"
            "中游、下游与上游环节同步出现，表明区域低空经济正在由单一应用服务向装备配套、系统集成、运营保障和行业应用协同延伸。"
        )
        generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
        is_database_template = reason == "database-template"
        return {
            "content": content,
            "analysis": analysis,
            "sources": [
                {
                    "index": 1,
                    "title": "锐思数据库低空经济企业数据表 resset_lecocompinduinfo",
                    "url": "",
                }
            ],
            "generatedAt": generated_at,
            "fallback": not is_database_template,
            "fallbackReason": "" if is_database_template else reason,
            "cachePath": str(self.industry_scale_cache_path()),
            "filter": self.industry_scale_filter_payload(province, city, major),
            "scope": "province-sample-template" if is_database_template else "province-local-fallback",
            "localSample": {
                "enterpriseTotal": total,
                "topCities": top_cities,
                "chainTotal": chain_total,
            },
        }

    def national_industry_scale_payload(self, major: str = "") -> dict[str, Any]:
        major_label = major or "低空经济相关专业"
        generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
        content = (
            "全国低空经济已进入规模化发展阶段。赛迪顾问预估，2025 年我国低空经济整体市场规模将达到 "
            "8591.7 亿元，并有望在 2026 年突破万亿元[1]；国家发展改革委官网刊载的国家信息中心专家观点称，"
            "2023 年我国低空经济市场规模达到 5059.5 亿元，预计 2026 年将超过 1 万亿元，至 2035 年有望达到 "
            "3.5 万亿元[2]。从无人机运行基础看，中国民用航空局《2025 年民航行业发展统计公报》显示，"
            "截至 2025 年底，全行业注册无人机共 328.7 万架，无人机拥有者注册用户 237.8 万个，全年无人机累计飞行小时 "
            "4530.29 万小时，低空飞行活动和应用场景持续扩容[3]。"
        )
        analysis = (
            f"全国口径下，{major_label}对应的人才需求不只来自单一飞手岗位，而是由低空制造、低空运营、低空基建与信息服务、"
            "低空配套等环节共同拉动。市场规模从千亿级向万亿级扩张，叠加注册无人机、运行小时和运营主体快速增长，"
            "意味着院校专业建设需要同步强化飞控通信、装调维护、航线规划、数据处理、运行安全和行业应用交付等复合能力。"
        )
        return {
            "content": content,
            "analysis": analysis,
            "sources": [
                {
                    "index": 1,
                    "title": "新华网：《低空经济”乘势起飞催生万亿级市场》",
                    "url": "https://www.news.cn/tech/20241225/efddb8558640408483208b52eb168628/c.html",
                },
                {
                    "index": 2,
                    "title": "国家发展改革委官网：《【专家观点】我国低空经济发展面临的问题与政策建议》",
                    "url": "https://www.ndrc.gov.cn/wsdwhfz/202412/t20241230_1395328.html",
                },
                {
                    "index": 3,
                    "title": "中国民用航空局：《民航局发布〈2025年民航行业发展统计公报〉》",
                    "url": "https://www.caac.gov.cn/XWZX/MHYW/202604/t20260417_230603.html",
                },
            ],
            "generatedAt": generated_at,
            "fallback": False,
            "cached": False,
            "cachePath": str(self.industry_scale_cache_path()),
            "filter": self.industry_scale_filter_payload("", "", major),
            "scope": "national-fixed",
        }

    def parse_industry_scale_answer(self, answer: str) -> tuple[str, str]:
        text = (answer or "").strip()
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I | re.S).strip()
        json_candidates = [stripped]
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.I | re.S)
        if fenced:
            json_candidates.insert(0, fenced.group(1).strip())
        brace_start = stripped.find("{")
        brace_end = stripped.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            json_candidates.append(stripped[brace_start : brace_end + 1])
        for candidate in json_candidates:
            if not (candidate.startswith("{") and candidate.endswith("}")):
                continue
            try:
                payload = json.loads(candidate)
                content = str(payload.get("content") or "").strip()
                analysis = str(payload.get("analysis") or "").strip()
                if content or analysis:
                    return content or analysis, analysis or content
            except (TypeError, json.JSONDecodeError):
                pass
        parts = re.split(r"\n\s*(?:分析总结|分析|总结)[:：]\s*", text, maxsplit=1)
        if len(parts) == 2:
            return parts[0].strip(), parts[1].strip()
        paragraphs = [part.strip() for part in re.split(r"\n{2,}", text) if part.strip()]
        if len(paragraphs) >= 2:
            return paragraphs[0], "\n\n".join(paragraphs[1:])
        return text, text

    def build_industry_scale_question(self, province: str, city: str, major: str) -> str:
        city_label = format_talent_demand_city_scope(city) if city else ""
        major_label = major or "低空经济相关专业"
        city_context = f"用户选择城市上下文：{city_label}；城市只能作为省内核心城市或案例补充，不能作为主标题或主口径。" if city_label else ""
        return (
            f"请检索并生成“1.产业规模”报告段落，主口径必须是省级：{province}，专业/人才方向：{major_label}。"
            f"{city_context}"
            "必须写省级产业规模，不要以城市级表述开头，不要写成“某某市低空经济产业规模”。"
            "城市数据仅可作为省内核心城市或典型案例补充一句，不能替代省级结论。"
            "要求只使用公开资料中的省级产业规模、企业数量、产业链产值、政策定位、产量/增长率等事实；"
            "输出 JSON：{\"content\":\"数据段，含关键数字与引用编号\",\"analysis\":\"面向人才需求报告的分析总结\",\"confidence\":\"高/中/低\"}。"
            "不要使用全国数据替代地方数据；资料不足时说明不足。"
        )

    def industry_scale_seed_facts(self, province: str, city: str) -> str:
        if "陕西" in province:
            return (
                "张总指定的陕西省产业规模口径，生成时必须作为陕西省口径优先纳入并与来源材料对齐："
                "无人机产业是陕西省34条重点产业链之一；2025年民用无人机产量同比增长50.1%。"
                "西安是陕西省无人机产业核心城市，可作为省内案例补充：西安市无人机产业规模2019年33.4亿元、2023年332.6亿元；"
                "西安低空经济相关企业超650家；无人机产业链产值突破300亿元。"
            )
        return ""

    def industry_scale_search_queries(self, province: str, city: str, major: str) -> list[str]:
        base_parts = [province, major]
        base = " ".join(part for part in base_parts if part)
        if "陕西" in province:
            return [
                f"{base} 低空经济 产业规模 企业数量 无人机产业链",
                f"{province} 无人机产业链 34条重点产业链 民用无人机产量 同比增长50.1%",
                f"{province} 西安 无人机产业规模 2019 33.4 2023 332.6 省级",
            ]
        return [
            f"{base} 低空经济 产业规模 企业数量 产业链产值",
            f"{base} 无人机 产值 产量 同比增长 政策",
        ]

    def industry_scale_source_allowed(self, source: Any, province: str, city: str) -> bool:
        url = str(getattr(source, "url", "") or "")
        title = str(getattr(source, "title", "") or "")
        text = str(getattr(source, "text", "") or "")
        combined = f"{title}\n{url}\n{text[:1800]}"
        lowered_url = url.lower()
        if lowered_url.endswith(".pdf") or ".pdf" in lowered_url:
            return False
        blocked_hosts = (
            "zhihu.com",
            "hkexnews.hk",
            "gaokao.chsi.com.cn",
            "sneac.com",
            "szfla.org",
        )
        if any(host in lowered_url for host in blocked_hosts):
            return False
        if re.search(r"单位换算|换算器|股票|股吧|行情|港交所|阳光高考|知乎|招生考试|首页$|^时间轴$", title):
            return False
        if lowered_url.rstrip("/") in {"https://www.lowaltitude.cn", "https://www.shaanxi.gov.cn"}:
            return False
        province_short = province
        for suffix in ("壮族自治区", "回族自治区", "维吾尔自治区", "自治区", "省", "市"):
            if province_short.endswith(suffix):
                province_short = province_short[: -len(suffix)]
                break
        province_terms = [term for term in (province, province_short) if term]
        if province_terms and not any(term in combined for term in province_terms):
            return False
        if not re.search(r"低空|无人机|航空器|飞行器", combined):
            return False
        if not re.search(r"产业规模|规模|产值|企业|产业链|产量|同比|重点产业链|政策|方案|行动计划", combined):
            return False
        return True

    def industry_scale_sources_payload(self, sources: list[Any]) -> list[dict[str, Any]]:
        return [
            {
                "index": index,
                "title": str(getattr(source, "title", "") or ""),
                "url": str(getattr(source, "url", "") or ""),
            }
            for index, source in enumerate(sources, start=1)
        ]

    def dedupe_industry_scale_sources(self, sources: list[Any]) -> list[Any]:
        deduped: list[Any] = []
        seen: set[str] = set()
        for source in sources:
            url_key = re.sub(r"[?#].*$", "", str(getattr(source, "url", "") or "")).rstrip("/").lower()
            title_key = re.sub(r"\s+", "", str(getattr(source, "title", "") or "")).lower()
            key = url_key or title_key
            if title_key and title_key in seen:
                continue
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            if title_key:
                seen.add(title_key)
            deduped.append(source)
        return deduped

    def build_industry_scale_messages(self, question: str, seed_facts: str, sources_block: str) -> list[dict[str, str]]:
        return [
            {
                "role": "system",
                "content": (
                    "你是人才需求报告的数据分析师。只输出一个 JSON 对象，不要输出 Markdown 代码块。"
                    "content 写产业规模数据段，必须包含关键数字和引用编号；analysis 写产业规模分析总结，解释产业基础、区域集聚、产业链完整度和样本观察价值。"
                    "content 中每一个关键数字或政策定位句末都必须标注来源编号，如 [1][2]。"
                    "本任务主口径是省级。即使用户传入 city，也不得以城市作为产业规模主语或开头；城市只能作为省内案例。"
                    "analysis 不得重复 content 中已经出现的产业规模、企业数量、政策名称、城市布局和引用编号；"
                    "analysis 不要展开课程、实训、院校专业建设，不要出现“用户选定的分析城市”这类模板话。"
                    "不要把无关网页、股市信息、单位换算、招生网页作为依据。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"{question}\n\n"
                    f"{seed_facts}\n\n"
                    "以下为已过滤的联网资料，请优先使用与产业规模、企业数量、产业链产值、政策定位、产量增长直接相关的信息：\n\n"
                    f"{sources_block}\n\n"
                    "请输出严格 JSON：{\"content\":\"...\",\"analysis\":\"...\",\"confidence\":\"高/中/低\"}。"
                ),
            },
        ]

    def deterministic_industry_scale_talent_analysis(self, province: str, city: str, major: str) -> str:
        province_label = province or "全国"
        return (
            f"总体来看，{province_label}低空经济产业已形成从企业集聚、产业链环节和细分业态三个维度进行观察的基础。"
            "企业分布越集中，越能反映区域产业承载和场景落地的核心城市；产业链环节越完整，越能说明低空经济正在从单一应用向装备配套、系统集成、运营保障和行业服务协同延伸。"
            "这些结构性特征可作为后续判断区域产业成熟度、空间集聚水平和产业链支撑条件的重要依据。"
        )

    def sanitize_industry_scale_content(self, content: str) -> str:
        text = str(content or "").strip()
        if not text:
            return ""
        replacements = (
            ("企业样本基础", "产业基础"),
            ("样本基础", "产业基础"),
        )
        for source, target in replacements:
            text = text.replace(source, target)
        drop_patterns = (
            r"用户选定",
            r"后续报告",
            r"人才",
            r"岗位",
            r"需求",
            r"人才需求分析",
            r"人才培养",
            r"课程",
            r"实训",
            r"院校",
        )
        sentences = [
            item.strip()
            for item in re.split(r"(?<=[。！？；])", text)
            if item.strip()
        ]
        kept = [
            sentence
            for sentence in sentences
            if not any(re.search(pattern, sentence) for pattern in drop_patterns)
        ]
        return "".join(kept).strip() or text

    def sanitize_industry_scale_analysis(self, content: str, analysis: str, province: str, city: str, major: str) -> str:
        text = re.sub(r"\[\d+(?:\]\[\d+)*\]", "", str(analysis or "")).strip()
        if not text:
            return self.deterministic_industry_scale_talent_analysis(province, city, major)
        repeated_fact_patterns = (
            r"\d",
            r"产业规模",
            r"企业数量",
            r"集聚",
            r"综合实力",
            r"全国前列",
            r"政策支持力度",
            r"政策层面",
            r"产业链完整",
            r"完整产业链",
            r"布局",
            r"近\d+",
        )
        text = (
            text.replace("企业样本", "企业")
            .replace("产业样本", "产业")
            .replace("样本同步出现", "企业同步分布")
            .replace("样本", "")
        )
        industry_patterns = r"产业|企业|集聚|区域|城市|链|环节|业态|市场|规模|承载|应用|服务|装备|系统|运营"
        blocked_patterns = r"课程|实训|院校|专业建设|人才|岗位|需求|培养方案|用户选定|后续报告"
        sentences = [
            item.strip()
            for item in re.split(r"(?<=[。！？；])", text)
            if item.strip()
        ]
        kept: list[str] = []
        for sentence in sentences:
            has_industry_signal = re.search(industry_patterns, sentence)
            blocked = re.search(blocked_patterns, sentence)
            repeats_fact = any(re.search(pattern, sentence) for pattern in repeated_fact_patterns)
            if has_industry_signal and not blocked and not repeats_fact:
                kept.append(sentence)
        cleaned = "".join(kept).strip()
        if len(cleaned) >= 45:
            return cleaned
        return self.deterministic_industry_scale_talent_analysis(province, city, major)

    def sanitize_industry_scale_payload(self, payload: dict[str, Any], province: str, city: str, major: str) -> dict[str, Any]:
        content = str(payload.get("content") or "")
        analysis = str(payload.get("analysis") or "")
        cleaned_content = self.sanitize_industry_scale_content(content)
        cleaned = self.sanitize_industry_scale_analysis(content, analysis, province, city, major)
        cleaned_sources = []
        for source in payload.get("sources") or []:
            if isinstance(source, dict):
                title = str(source.get("title") or "").replace("企业样本表", "企业数据表").replace("样本表", "数据表")
                cleaned_sources.append({**source, "title": title})
            else:
                cleaned_sources.append(source)
        if cleaned == analysis and cleaned_content == content and cleaned_sources == (payload.get("sources") or []):
            return payload
        return {**payload, "content": cleaned_content, "analysis": cleaned, "sources": cleaned_sources}

    def get_industry_scale(self, raw_province: str, raw_city: str = "", raw_major: str = "", refresh: bool = False) -> dict[str, Any]:
        normalized_raw_province = normalize_industry_scale_alias(raw_province or "", INDUSTRY_SCALE_PROVINCE_ALIASES)
        normalized_raw_city = normalize_industry_scale_alias(raw_city or "", INDUSTRY_SCALE_CITY_ALIASES)
        normalized_raw_major = normalize_industry_scale_alias(raw_major or "", INDUSTRY_SCALE_MAJOR_ALIASES)
        province = PROVINCE_SHORT_TO_FULL.get((normalized_raw_province or "").strip(), (normalized_raw_province or "").strip())
        if province == "全国":
            province = ""
        city = normalize_talent_demand_city(normalized_raw_city)
        if not province and city:
            province = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get((normalized_raw_city or "").strip(), "")
        major = (normalized_raw_major or "").strip()
        if not province and not city:
            return self.national_industry_scale_payload(major)
        cache = self.load_industry_scale_cache()
        key = self.industry_scale_cache_key(province, city, major)
        stale_removed = self.prune_industry_scale_stale_city_cache(cache, province, major)
        if stale_removed:
            self.save_industry_scale_cache(cache)
        cached = cache.get("items", {}).get(key) if isinstance(cache.get("items"), dict) else None
        if cached and not refresh:
            sanitized_cached = self.sanitize_industry_scale_payload(cached, province, city, major) if isinstance(cached, dict) else cached
            if isinstance(sanitized_cached, dict) and sanitized_cached != cached:
                cache.setdefault("items", {})[key] = sanitized_cached
                cache["updatedAt"] = datetime.now().astimezone().isoformat(timespec="seconds")
                self.save_industry_scale_cache(cache)
            return {
                **sanitized_cached,
                "cached": True,
                "fallback": bool(sanitized_cached.get("fallback", False)),
                "filter": self.industry_scale_filter_payload(province, city, major),
                "scope": "province",
                "cacheKey": key,
            }

        local_payload = self.local_industry_scale_fallback_payload(province, city, major, "database-template")
        if local_payload:
            local_payload = {
                **local_payload,
                "cached": False,
                "filter": self.industry_scale_filter_payload(province, city, major),
                "cacheKey": key,
                "staleCacheRemoved": stale_removed,
            }
            cache.setdefault("items", {})[key] = local_payload
            cache["updatedAt"] = local_payload.get("generatedAt") or datetime.now().astimezone().isoformat(timespec="seconds")
            self.save_industry_scale_cache(cache)
            return local_payload

        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            return self.industry_scale_fallback_payload(province, city, major, "missing DEEPSEEK_API_KEY", cached if isinstance(cached, dict) else None)

        try:
            from deepseek_web_chat import DEFAULT_BASE_URL as DEEPSEEK_BASE_URL
            from deepseek_web_chat import DEFAULT_MODEL as DEEPSEEK_MODEL
            from deepseek_web_chat import DEFAULT_SEARXNG_URL
            from deepseek_web_chat import call_deepseek_chat
            from deepseek_web_chat import collect_web_sources
            from deepseek_web_chat import format_sources_block
        except Exception as exc:  # noqa: BLE001
            return self.industry_scale_fallback_payload(province, city, major, f"deepseek_web_chat import failed: {exc}", cached if isinstance(cached, dict) else None)

        question = self.build_industry_scale_question(province, city, major)
        try:
            raw_sources = collect_web_sources(
                self.industry_scale_search_queries(province, city, major),
                search_backend=os.getenv("DEEPSEEK_SEARCH_BACKEND", "searxng"),
                searxng_url=os.getenv("SEARXNG_URL", DEFAULT_SEARXNG_URL),
                timeout=20,
                results_per_query=8,
                max_sources=18,
                per_source_chars=3200,
                fetch_workers=8,
                verbose=False,
            )
            filtered_sources = [
                source for source in raw_sources
                if self.industry_scale_source_allowed(source, province, city)
            ]
            filtered_sources = self.dedupe_industry_scale_sources(filtered_sources)[:8]
            if not filtered_sources:
                raise RuntimeError("产业规模检索未获得通过过滤的相关来源")
            answer = call_deepseek_chat(
                self.build_industry_scale_messages(
                    question,
                    self.industry_scale_seed_facts(province, city),
                    format_sources_block(filtered_sources),
                ),
                base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
                api_key=api_key,
                model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
                timeout=120,
                temperature=0.2,
            )
        except Exception as exc:  # noqa: BLE001
            return self.industry_scale_fallback_payload(province, city, major, f"DeepSeek/SearXNG generation failed: {exc}", cached if isinstance(cached, dict) else None)

        content, analysis = self.parse_industry_scale_answer(str(answer or ""))
        analysis = self.sanitize_industry_scale_analysis(content, analysis, province, city, major)
        payload = {
            "content": content,
            "analysis": analysis,
            "sources": self.industry_scale_sources_payload(filtered_sources),
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "fallback": False,
            "cached": False,
            "cachePath": str(self.industry_scale_cache_path()),
            "filter": self.industry_scale_filter_payload(province, city, major),
            "scope": "province",
            "cacheKey": key,
            "staleCacheRemoved": stale_removed,
        }
        cache.setdefault("items", {})[key] = payload
        cache["updatedAt"] = payload["generatedAt"]
        self.save_industry_scale_cache(cache)
        return payload

    def build_key_enterprise_recruitment_row(self, row: dict[str, str], fallback_company: str) -> dict[str, Any]:
        qualification = decode_mysql_hex_utf8(row.get("qualification_hex", ""))
        experience = decode_mysql_hex_utf8(row.get("experience_hex", ""))
        requirement_text = decode_mysql_hex_utf8(row.get("requirement_text_hex", ""))
        derived = self.parse_recruitment_requirement_parts(qualification, experience, requirement_text)
        raw_title = decode_mysql_hex_utf8(row.get("title_hex", "")) or "未命名职位"
        clean_title = clean_recruitment_job_name(raw_title) or raw_title
        match_score = row.get("match_score", "")
        return {
            "company": decode_mysql_hex_utf8(row.get("company_hex", "")) or fallback_company,
            "post": clean_title,
            "jobTitle": clean_title,
            "jobName": clean_title,
            "cleanJobName": clean_title,
            "rawPost": raw_title,
            "rawTitle": raw_title,
            "rawJobName": raw_title,
            "requirement": self.key_enterprise_requirement_text(
                {
                    "qualification": qualification,
                    "experience": experience,
                    "requirement_text": requirement_text,
                }
            ),
            "rawRequirement": requirement_text,
            "educationRequirement": derived["educationRequirement"],
            "experienceRequirement": derived["experienceRequirement"],
            "responsibilityRequirement": derived["responsibilityRequirement"],
            "salary": decode_mysql_hex_utf8(row.get("salary_hex", "")) or "面议",
            "match_score": float(match_score) if match_score else None,
            "score": float(match_score) if match_score else None,
            "count": int(row.get("count", "0") or 0),
            "source": decode_mysql_hex_utf8(row.get("source_hex", "")),
        }

    def get_sample_distribution(
        self,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
    ) -> dict[str, Any]:
        scope = normalize_report_scope(raw_region, raw_province, raw_city, raw_district)
        scope_province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        scope_label = str(scope["scopeLabel"])
        where_clause = enterprise_region_where(scope_province, city, district, region_provinces)
        total_rows = self.run_lengjing_query(f"SELECT COUNT(*) AS total FROM {SAMPLE_DB_TABLE} {where_clause};")
        total = int(total_rows[0].get("total", "0")) if total_rows else 0
        if district:
            chart_select = "COALESCE(NULLIF(TRIM(Area), ''), COALESCE(NULLIF(TRIM(CityNm), ''), '未知')) AS label"
            chart_group = "label"
            chart_order = "count DESC, label ASC"
        elif scope_province:
            chart_select = "COALESCE(NULLIF(TRIM(CityNm), ''), '未知') AS label"
            chart_group = "label"
            chart_order = "count DESC, label ASC"
        else:
            chart_select = "COALESCE(NULLIF(TRIM(ProvNm), ''), '未知') AS label"
            chart_group = "label"
            chart_order = "count DESC, label ASC"
        province_rows = self.run_lengjing_query(
            f"""
            SELECT {chart_select},
                   COUNT(*) AS count
            FROM {SAMPLE_DB_TABLE}
            {where_clause}
            GROUP BY {chart_group}
            ORDER BY {chart_order};
            """
        )
        type_rows = self.run_lengjing_query(
            f"""
            SELECT category,
                   COUNT(*) AS count,
                   ROUND(COUNT(*) * 100 / {max(total, 1)}, 2) AS percent
            FROM (
                SELECT {ENTERPRISE_TYPE_CASE_SQL} AS category
                FROM {SAMPLE_DB_TABLE}
                {where_clause}
            ) t
            GROUP BY category
            ORDER BY count DESC;
            """
        )
        scoped_enterprises_sql = f"""
            SELECT Chain, Industry, CompNm
            FROM {SAMPLE_DB_TABLE}
            {where_clause}
        """
        chain_layers_sql = f"""
            SELECT '上游' AS layer, Industry, CompNm FROM ({scoped_enterprises_sql}) scoped WHERE Chain LIKE '%上游%'
            UNION ALL SELECT '中游' AS layer, Industry, CompNm FROM ({scoped_enterprises_sql}) scoped WHERE Chain LIKE '%中游%'
            UNION ALL SELECT '下游' AS layer, Industry, CompNm FROM ({scoped_enterprises_sql}) scoped WHERE Chain LIKE '%下游%'
            UNION ALL SELECT '未标注' AS layer, Industry, CompNm FROM ({scoped_enterprises_sql}) scoped WHERE Chain IS NULL OR TRIM(Chain) = ''
        """
        chain_rows = self.run_lengjing_query(
            f"""
            SELECT layer, COUNT(*) AS count
            FROM ({chain_layers_sql}) t
            GROUP BY layer
            ORDER BY FIELD(layer, '上游', '中游', '下游', '未标注'), layer;
            """
        )
        chain_item_rows = self.run_lengjing_query(
            f"""
            SELECT layer,
                   COALESCE(NULLIF(TRIM(Industry), ''), '未标注品类') AS industry,
                   COUNT(*) AS count
            FROM ({chain_layers_sql}) t
            GROUP BY layer, industry
            ORDER BY FIELD(layer, '上游', '中游', '下游', '未标注'), count DESC, industry ASC;
            """
        )
        chain_sample_rows = self.run_lengjing_query(
            f"""
            SELECT layer, industry, company
            FROM (
                SELECT layer,
                       COALESCE(NULLIF(TRIM(Industry), ''), '未标注品类') AS industry,
                       COALESCE(NULLIF(TRIM(CompNm), ''), '未命名企业') AS company,
                       ROW_NUMBER() OVER (
                           PARTITION BY layer, COALESCE(NULLIF(TRIM(Industry), ''), '未标注品类')
                           ORDER BY CompNm
                       ) AS rn
                FROM ({chain_layers_sql}) t
                WHERE CompNm IS NOT NULL AND TRIM(CompNm) <> ''
            ) ranked
            WHERE rn <= {INDUSTRY_CHAIN_RANDOM_COMPANY_LIMIT}
            ORDER BY FIELD(layer, '上游', '中游', '下游', '未标注'), industry, rn;
            """
        )
        job_rows = self.run_lengjing_query(
            """
            SELECT COALESCE(NULLIF(TRIM(province), ''), '') AS raw_province,
                   COALESCE(NULLIF(TRIM(city), ''), '') AS raw_city,
                   COALESCE(NULLIF(TRIM(county), ''), '') AS raw_county,
                   COUNT(*) AS cnt
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0
            GROUP BY raw_province, raw_city, raw_county;
            """
        )
        job_sample_count = sum(
            int(row.get("cnt", "0") or 0)
            for row in job_rows
            if job_row_matches_scope(row, scope_province, city, district, region_provinces)
        )
        chart_rows = [
            {
                "label": row.get("label") or "未知",
                "region": row.get("label") or "未知",
                "count": int(row.get("count", "0") or 0),
                "percent": round(int(row.get("count", "0") or 0) * 100 / total, 2) if total else 0,
            }
            for row in province_rows
        ]
        path_rows: list[dict[str, Any]] = []
        for spec in enterprise_count_path_specs(scope):
            spec_where = enterprise_region_where(
                str(spec.get("province") or ""),
                str(spec.get("city") or ""),
                str(spec.get("district") or ""),
                tuple(spec.get("regionProvinces") or ()),
            )
            count_rows = self.run_lengjing_query(f"SELECT COUNT(*) AS total FROM {SAMPLE_DB_TABLE} {spec_where};")
            count = int(count_rows[0].get("total", "0") or 0) if count_rows else 0
            path_rows.append(
                {
                    "label": spec["label"],
                    "count": count,
                    "scopeType": spec["scopeType"],
                    "percent": round(count * 100 / path_rows[0]["count"], 2) if path_rows and path_rows[0].get("count") else 100.0,
                }
            )
        chain_total = sum(_safe_int(row.get("count")) for row in chain_rows)
        chain_unclassified_total = sum(
            _safe_int(row.get("count"))
            for row in chain_rows
            if (row.get("layer") or "") == "未标注"
        )
        chain_samples: dict[tuple[str, str], list[str]] = {}
        for row in chain_sample_rows:
            layer = row.get("layer") or "未标注"
            industry = row.get("industry") or "未标注品类"
            company = (row.get("company") or "").strip()
            if not company:
                continue
            bucket = chain_samples.setdefault((layer, industry), [])
            if company not in bucket and len(bucket) < INDUSTRY_CHAIN_RANDOM_COMPANY_LIMIT:
                bucket.append(company)

        chain_items_by_layer: dict[str, list[dict[str, Any]]] = {}
        for row in chain_item_rows:
            layer = row.get("layer") or "未标注"
            industry = row.get("industry") or "未标注品类"
            chain_items_by_layer.setdefault(layer, []).append(
                {
                    "name": decorate_industry_name(industry) if industry != "未标注品类" else industry,
                    "industry": industry,
                    "count": _safe_int(row.get("count")),
                    "companies": chain_samples.get((layer, industry), []),
                }
            )

        chain_distribution = []
        for row in chain_rows:
            layer = row.get("layer") or "未标注"
            count = _safe_int(row.get("count"))
            chain_distribution.append(
                {
                    "layer": layer,
                    "count": count,
                    "percent": round(count * 100 / chain_total, 2) if chain_total else 0,
                    "items": chain_items_by_layer.get(layer, [])[:12],
                }
            )
        chain_industry_rows = [
            {
                "layer": layer,
                "industry": item["industry"],
                "name": item["name"],
                "count": item["count"],
                "companies": item["companies"],
            }
            for layer, items in chain_items_by_layer.items()
            for item in items
            if layer != "未标注"
        ]
        enterprise_types = [
            {
                    "category": row.get("category") or "类型未登记",
                "count": _safe_int(row.get("count")),
                "percent": float(row.get("percent", "0") or 0),
                "color": ENTERPRISE_TYPE_COLORS.get(row.get("category") or "", "#9aa7b6"),
            }
            for row in type_rows
        ]
        enterprise_type_total = sum(item["count"] for item in enterprise_types)
        return {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "scope": {
                "region": scope["region"],
                "province": scope_province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "regionProvinces": list(region_provinces),
            },
            "scopeLabel": scope_label,
            "source": {
                "host": "127.0.0.1",
                "port": int(sample_db_port()),
                "database": "lengjing",
                "table": "resset_lecocompinduinfo",
                "enterpriseFilter": where_clause or "national",
                "jobTable": "ylt_claw_jobs",
                "jobFilter": "status=1 AND delete_time=0 plus province/city/county scope in service",
            },
            "total": total,
            "enterpriseTotal": total,
            "enterpriseTypeTotal": enterprise_type_total,
            "enterpriseTypeMatchesTotal": enterprise_type_total == total,
            "chainDistributionTotal": chain_total,
            "chainTotal": chain_total,
            "chainUnclassifiedTotal": chain_unclassified_total,
            "unknownChainCount": chain_unclassified_total,
            "chainClassifiedTotal": chain_total - chain_unclassified_total,
            "chainMatchesEnterpriseTotal": chain_total == total,
            "jobSampleCount": job_sample_count,
            "chartRows": path_rows,
            "selectionPathRows": path_rows,
            "detailRows": chart_rows,
            "chainDistribution": chain_distribution,
            "industryChainRows": chain_distribution,
            "chainIndustryRows": chain_industry_rows,
            "categoryRows": chain_industry_rows,
            "provinces": [
                {"province": row["label"], "label": row["label"], "count": row["count"], "percent": row["percent"]}
                for row in chart_rows
            ],
            "enterpriseTypes": enterprise_types,
        }

    def parse_sample_situation_answer(self, answer: str) -> str:
        text = (answer or "").strip()
        if not text:
            return ""
        fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S | re.I)
        if fenced:
            text = fenced.group(1).strip()
        try:
            payload = json.loads(text)
            if isinstance(payload, dict):
                return str(payload.get("analysis") or payload.get("content") or "").strip()
        except ValueError:
            pass
        return text.strip().strip('"').strip()

    def build_sample_situation_fallback_analysis(
        self,
        sample_data: dict[str, Any],
        major: str = "",
        fallback_reason: str = "",
    ) -> str:
        scope_label = str(sample_data.get("scopeLabel") or "").strip() or "当前选择区域"
        total = int(float(sample_data.get("enterpriseTotal", sample_data.get("total", 0)) or 0))
        chart_rows = [
            row for row in (sample_data.get("chartRows") or [])
            if isinstance(row, dict) and str(row.get("label") or "").strip()
        ]
        path_rows = [
            {
                "label": str(row.get("label") or "").strip(),
                "count": int(float(row.get("count") or 0)),
            }
            for row in chart_rows
        ]
        visible_rows = [row for row in path_rows if row["count"] > 0]
        selected_row = visible_rows[-1] if visible_rows else (path_rows[-1] if path_rows else {"label": scope_label, "count": total})
        selected_count = int(selected_row.get("count") or total or 0)

        def percent_text(numerator: int, denominator: int) -> str:
            if denominator <= 0:
                return "0.00%"
            return f"{(numerator * 100 / denominator):.2f}%"

        if total > 0:
            base_rows = [row for row in visible_rows[:-1] if int(row.get("count") or 0) > 0]
            comparison_text = "".join(
                f"在{row['label']}{int(row['count']):,}家企业中占比{percent_text(selected_count, int(row['count']))}，"
                for row in base_rows
            ).rstrip("，")
            comparison_sentence = f"{comparison_text}。" if comparison_text else ""
            major_sentence = f"筛选专业为{major}。" if major else ""
            return (
                f"当前选择范围为{scope_label}，企业样本量为{selected_count:,}家。"
                f"{comparison_sentence}"
                f"{major_sentence}"
            )
        return (
            f"当前选择范围为{scope_label}，暂未查询到有效企业样本。"
            f"{f'筛选专业为{major}。' if major else ''}"
        )

    def get_sample_situation_analysis(
        self,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_major: str | None = None,
        sample_distribution: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        sample_data = sample_distribution if isinstance(sample_distribution, dict) and sample_distribution else self.get_sample_distribution(raw_province, raw_city, raw_district, raw_region)
        generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
        major = (raw_major or "").strip()
        prompt_data = {
            "selectedScope": sample_data.get("scope") or {},
            "scopeLabel": sample_data.get("scopeLabel") or "",
            "majorTitle": major or None,
            "source": {
                "database": "lengjing",
                "table": "resset_lecocompinduinfo",
                "generatedAt": sample_data.get("generatedAt"),
            },
            "enterpriseTotal": sample_data.get("enterpriseTotal", sample_data.get("total", 0)),
            "chartRows": sample_data.get("chartRows") or [],
            "detailRows": (sample_data.get("detailRows") or [])[:20],
        }
        analysis = self.build_sample_situation_fallback_analysis(sample_data, major)
        return {
            "content": analysis,
            "analysis": analysis,
            "generatedAt": generated_at,
            "fallback": False,
            "fallbackReason": None,
            "data": sample_data,
            "chartRows": sample_data.get("chartRows") or [],
            "filter": {
                "region": (sample_data.get("scope") or {}).get("region"),
                "province": (sample_data.get("scope") or {}).get("province"),
                "city": (sample_data.get("scope") or {}).get("city"),
                "district": (sample_data.get("scope") or {}).get("district"),
                "majorTitle": major or None,
            },
            "source": prompt_data["source"],
        }

    def get_regional_industry_map(
        self,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
    ) -> dict[str, Any]:
        scope = normalize_report_scope(raw_region, raw_province, raw_city, raw_district)
        province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        scope_label = str(scope["scopeLabel"])
        where_clause = enterprise_region_where(province, city, district, region_provinces)
        label_sql = (
            "COALESCE(NULLIF(TRIM(Area), ''), NULLIF(TRIM(CityNm), ''), NULLIF(TRIM(ProvNm), ''), '未知')"
            if city or district
            else "COALESCE(NULLIF(TRIM(CityNm), ''), NULLIF(TRIM(ProvNm), ''), '未知')"
            if province
            else "COALESCE(NULLIF(TRIM(ProvNm), ''), '未知')"
        )
        if not where_clause:
            metric_rows = self.run_lengjing_query(
                f"""
                SELECT {label_sql} AS label,
                       COUNT(*) AS province_total
                FROM {SAMPLE_DB_TABLE}
                GROUP BY label
                ORDER BY province_total DESC;
                """
            )
            include_category_metrics = False
        else:
            category_total_sql = ",\n                   ".join(
                f"SUM(CASE WHEN ({rule}) THEN 1 ELSE 0 END) AS `{label}`"
                for label, rule in UAV_INDUSTRY_CATEGORY_RULES
            )
            metric_rows = self.run_lengjing_query(
                f"""
                SELECT {label_sql} AS label,
                       COUNT(*) AS province_total,
                       {category_total_sql}
                FROM {SAMPLE_DB_TABLE}
                {where_clause}
                GROUP BY label
                ORDER BY province_total DESC;
                """
            )
            include_category_metrics = True
        total = sum(int(row.get("province_total", "0") or 0) for row in metric_rows)
        type_map: dict[str, list[dict[str, Any]]] = {}
        if include_category_metrics:
            for row in metric_rows:
                row_label = row.get("label") or "未知"
                province_total = int(row.get("province_total", "0") or 0)
                categories = []
                for category, _rule in UAV_INDUSTRY_CATEGORY_RULES:
                    count = int(row.get(category, "0") or 0)
                    if count <= 0:
                        continue
                    categories.append(
                        {
                            "category": category,
                            "name": category,
                            "label": category,
                            "type": category,
                            "count": count,
                            "percent": round(count * 100 / province_total, 2) if province_total else 0,
                            "color": UAV_INDUSTRY_CATEGORY_COLORS.get(category, "#9aa7b6"),
                        }
                    )
                type_map[row_label] = sorted(categories, key=lambda item: item["count"], reverse=True)

        provinces = []
        for row in metric_rows:
            row_label = row.get("label") or "未知"
            count = int(row.get("province_total", "0") or 0)
            row_province = province or row_label
            row_city = format_talent_demand_city_scope(city) if city else (row_label if province else None)
            row_district = row_label if city or district else None
            provinces.append(
                {
                    "label": row_label,
                    "region": row_label,
                    "province": row_province,
                    "city": row_city,
                    "district": row_district,
                    "count": count,
                    "percent": round(count * 100 / total, 2) if total else 0,
                    "enterpriseTypes": sorted(type_map.get(row_label, []), key=lambda item: item["count"], reverse=True),
                }
            )
        selection_path_rows: list[dict[str, Any]] = []
        for spec in enterprise_count_path_specs(scope):
            spec_where = enterprise_region_where(
                str(spec.get("province") or ""),
                str(spec.get("city") or ""),
                str(spec.get("district") or ""),
                tuple(spec.get("regionProvinces") or ()),
            )
            count_rows = self.run_lengjing_query(f"SELECT COUNT(*) AS total FROM {SAMPLE_DB_TABLE} {spec_where};")
            count = int(count_rows[0].get("total", "0") or 0) if count_rows else 0
            selection_path_rows.append(
                {
                    "label": spec["label"],
                    "count": count,
                    "scopeType": spec["scopeType"],
                    "percent": round(count * 100 / selection_path_rows[0]["count"], 2) if selection_path_rows and selection_path_rows[0].get("count") else 100.0,
                }
            )
        return {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "scope": {
                "region": scope["region"],
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "regionProvinces": list(region_provinces),
            },
            "scopeLabel": scope_label,
            "source": {
                "database": "lengjing",
                "table": "resset_lecocompinduinfo",
                "provinceField": "ProvNm",
                "cityField": "CityNm",
                "districtFields": ["Area", "RegLoca"],
                "categoryFields": ["BusScop", "Industry"],
                "categoryRule": "无人机强相关产业关键词，可重叠计数" if include_category_metrics else "national lightweight counts only",
                "enterpriseFilter": where_clause or "national",
                "groupBy": "district" if city or district else "city" if province else "province",
            },
            "total": total,
            "enterpriseTotal": total,
            "chartRows": provinces,
            "selectionPathRows": selection_path_rows,
            "provinces": provinces,
        }

    def get_talent_demand_map(
        self,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_major: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> dict[str, Any]:
        major = (raw_major or "").strip()
        scope = normalize_report_scope(raw_region, raw_province, raw_city, raw_district)
        province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        scope_label = str(scope["scopeLabel"])
        position_ids = split_query_ints(raw_position_ids)
        l1_ids = split_query_ints(raw_l1_ids)
        l2_ids = split_query_ints(raw_l2_ids)
        l3_ids = split_query_ints(raw_l3_ids)
        rel_filter = position_relation_filter_sql(position_ids, l1_ids, l2_ids, l3_ids)
        fields_sql = "CONCAT_WS(' ', j.title, j.description, j.job_requirements, j.job_tags)"
        # This chart describes the selected region's overall job demand pattern.
        # Do not apply the major keyword filter here; it makes regional totals
        # look artificially small and hides the full top-20 job structure.
        major_filter = ""
        title_filter_applied = not has_structured_position_filter(position_ids, l1_ids, l2_ids, l3_ids)
        title_filter = job_title_selection_filter_sql(raw_position_titles, "j.title") if title_filter_applied else ""
        rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(j.province), ''), '') AS raw_province,
                   COALESCE(NULLIF(TRIM(j.city), ''), '') AS raw_city,
                   COALESCE(NULLIF(TRIM(j.county), ''), '') AS raw_county,
                   TRIM(REPLACE(REPLACE(j.title, CHAR(13), ' '), CHAR(10), ' ')) AS title,
                   COUNT(*) AS cnt
            FROM lengjing.ylt_claw_jobs j
            JOIN (
                SELECT job_id, MAX(match_confidence) AS match_score
                FROM lengjing.ylt_claw_job_position_relation
                WHERE {rel_filter}
                GROUP BY job_id
            ) rel ON rel.job_id = j.id
            WHERE j.status = 1 AND j.delete_time = 0
              {major_filter}
              {title_filter}
            GROUP BY raw_province, raw_city, raw_county, title;
            """
        )
        total = 0
        unmapped_count = 0
        province_counts: dict[str, int] = {}
        province_title_counts: dict[str, dict[str, int]] = {}
        for row in rows:
            if not job_row_matches_scope(row, province, city, district, region_provinces):
                continue
            count = int(row.get("cnt", "0") or 0)
            total += count
            raw_province = (row.get("raw_province") or "").strip()
            raw_city = (row.get("raw_city") or "").strip()
            raw_county = (row.get("raw_county") or "").strip()
            title = (row.get("title") or "").strip() or "未命名职位"
            row_province = normalize_talent_demand_province(raw_province, raw_city)
            if not row_province:
                unmapped_count += count
                continue
            label = row_province
            if district:
                label = raw_county or district
            elif city:
                label = raw_county or format_talent_demand_city_scope(city)
            elif province:
                label = format_talent_demand_city_scope(raw_city) if raw_city else row_province
            province_counts[label] = province_counts.get(label, 0) + count
            title_counts = province_title_counts.setdefault(label, {})
            title_counts[title] = title_counts.get(title, 0) + count

        provinces = []
        for label, count in sorted(province_counts.items(), key=lambda item: (-item[1], item[0])):
            title_counts = province_title_counts.get(label, {})
            top_titles = [
                {
                    "title": title,
                    "count": title_count,
                    "percent": round(title_count * 100 / count, 2) if count else 0,
                }
                for title, title_count in sorted(title_counts.items(), key=lambda item: (-item[1], item[0]))[:8]
            ]
            provinces.append(
                {
                    "province": label,
                    "label": label,
                    "count": count,
                    "percent": round(count * 100 / total, 2) if total else 0,
                    "topTitles": top_titles,
                }
            )
        return {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "scope": {
                "region": scope["region"],
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "regionProvinces": list(region_provinces),
            },
            "scopeLabel": scope_label,
            "source": {
                "database": "lengjing",
                "table": "ylt_claw_jobs",
                "matchTable": "ylt_claw_job_position_relation",
                "scoreField": "match_confidence",
                "scoreFilter": "match_confidence > 0",
                "filter": "status=1 AND delete_time=0 AND match_confidence>0",
                "majorFilter": major or None,
                "majorFilterApplied": False,
                "scopeNote": "regional demand scope uses all matched low-altitude jobs; selected major is kept only for report wording",
                "positionFilter": {
                    "titles": split_query_list(raw_position_titles),
                    "positionIds": position_ids,
                    "l1Ids": l1_ids,
                    "l2Ids": l2_ids,
                    "l3Ids": l3_ids,
                },
                "pipelineVersion": "matched-jobs-v2",
                "provinceRule": "province 先映射到 34 省级行政区全称白名单；province 失配时按 city 反推；仍失配记为未知",
                "unmappedCount": unmapped_count,
                "note": f"{unmapped_count} 条记录无法映射到省份，已计入 total 但不进入 provinces 数组",
            },
            "total": total,
            "jobSampleCount": total,
            "chartRows": provinces,
            "provinces": provinces,
        }

    def build_talent_demand_national_source_data(self) -> dict[str, Any]:
        map_payload = self.get_talent_demand_map("", "", "", "")
        provinces = [
            {
                "province": str(item.get("province") or item.get("label") or ""),
                "count": int(item.get("count") or 0),
                "percent": float(item.get("percent") or 0),
                "topTitles": item.get("topTitles", [])[:3] if isinstance(item.get("topTitles"), list) else [],
            }
            for item in map_payload.get("provinces", [])
            if isinstance(item, dict) and int(item.get("count") or 0) > 0
        ]
        province_to_region = {
            province_name: region_name
            for region_name, province_names in REPORT_MACRO_REGIONS.items()
            for province_name in province_names
        }
        region_counts: dict[str, int] = {}
        for item in provinces:
            region_name = province_to_region.get(item["province"], "其他")
            region_counts[region_name] = region_counts.get(region_name, 0) + item["count"]
        total = int(map_payload.get("total") or 0)
        regions = [
            {
                "region": region_name,
                "count": count,
                "percent": round(count * 100 / total, 2) if total else 0,
            }
            for region_name, count in sorted(region_counts.items(), key=lambda pair: (-pair[1], pair[0]))
        ]
        return {
            "total": total,
            "mappedTotal": sum(item["count"] for item in provinces),
            "unmappedCount": int((map_payload.get("source") or {}).get("unmappedCount") or 0),
            "topProvinces": provinces[:10],
            "firstTier": provinces[:3],
            "secondTier": provinces[3:8],
            "regions": regions,
            "generatedAt": map_payload.get("generatedAt"),
            "source": {
                "endpoint": "/api/talent-demand-map",
                "database": (map_payload.get("source") or {}).get("database"),
                "table": (map_payload.get("source") or {}).get("table"),
                "filter": (map_payload.get("source") or {}).get("filter"),
                "provinceRule": (map_payload.get("source") or {}).get("provinceRule"),
            },
        }

    def talent_demand_national_analysis_cache_key(self, source_data: dict[str, Any]) -> str:
        stable = {
            "total": source_data.get("total"),
            "mappedTotal": source_data.get("mappedTotal"),
            "unmappedCount": source_data.get("unmappedCount"),
            "topProvinces": source_data.get("topProvinces"),
            "regions": source_data.get("regions"),
        }
        raw = json.dumps(stable, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def load_talent_demand_national_analysis_cache(self) -> dict[str, Any]:
        path = self.talent_demand_national_analysis_cache_path()
        if not path.exists():
            return {"templateVersion": "talent-demand-national-analysis-v2", "items": {}}
        try:
            payload = json.loads(read_text(path))
        except (OSError, json.JSONDecodeError):
            return {"templateVersion": "talent-demand-national-analysis-v2", "items": {}}
        if not isinstance(payload, dict):
            return {"templateVersion": "talent-demand-national-analysis-v2", "items": {}}
        if not isinstance(payload.get("items"), dict):
            payload["items"] = {}
        if payload.get("templateVersion") != "talent-demand-national-analysis-v2":
            return {"templateVersion": "talent-demand-national-analysis-v2", "items": {}}
        return payload

    def save_talent_demand_national_analysis_cache(self, payload: dict[str, Any]) -> None:
        path = self.talent_demand_national_analysis_cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def deterministic_talent_demand_national_analysis(self, source_data: dict[str, Any]) -> str:
        total = int(source_data.get("total") or 0)
        first_tier = source_data.get("firstTier") or []
        second_tier = source_data.get("secondTier") or []
        regions = source_data.get("regions") or []
        province_industry_examples = {
            "广东省": "广东的智能制造与低空应用服务",
            "江苏省": "江苏的航空装备制造与低空基础设施",
            "浙江省": "浙江的数字经济与低空物流场景",
            "山东省": "山东的通用航空装备",
            "四川省": "四川的无人机试飞基地",
            "河北省": "河北的低空制造配套",
            "河南省": "河南的航空港经济与物流应用",
            "陕西省": "陕西的航空军工衍生",
            "北京": "北京的科技创新与低空监管平台",
            "北京市": "北京的科技创新与低空监管平台",
            "湖北省": "湖北的光电子信息与应急应用",
            "安徽省": "安徽的新能源与智能网联产业",
            "福建省": "福建的海洋巡检与应急救援应用",
            "上海市": "上海的高端制造与城市空中交通场景",
            "湖南省": "湖南的通航制造和应急救援应用",
            "重庆市": "重庆的山地物流和低空交通场景",
        }

        def format_count(value: Any) -> str:
            try:
                return f"{int(value):,}"
            except (TypeError, ValueError):
                return "0"

        def display_province(name: Any) -> str:
            text = str(name or "").strip()
            return re.sub(r"(省|市|自治区|壮族自治区|回族自治区|维吾尔自治区)$", "", text)

        def format_region(item: dict[str, Any]) -> str:
            return f"{item.get('region')}地区以{format_count(item.get('count'))}个（占{float(item.get('percent') or 0):.2f}%）"

        first_text = "、".join(
            f"{display_province(item.get('province'))}（{format_count(item.get('count'))}个）"
            for item in first_tier
            if isinstance(item, dict)
        )
        second_text = "、".join(
            f"{display_province(item.get('province'))}（{format_count(item.get('count'))}个）"
            for item in second_tier
            if isinstance(item, dict)
        )
        region_leaders = [item for item in regions[:3] if isinstance(item, dict)]
        region_text = "，".join(format_region(item) for item in region_leaders)
        example_text = "、".join(
            province_industry_examples.get(str(item.get("province") or "").strip(), f"{display_province(item.get('province'))}的地方低空经济应用")
            for item in second_tier[:3]
            if isinstance(item, dict)
        )
        if total <= 0 or not first_text:
            return "全国低空经济与无人机相关岗位样本暂未形成可分析的省级分布，当前地图数据为空，建议先检查岗位采集、清洗和省份映射结果后再生成区域需求判断。"
        region_sentence = f"从地理分区看，{region_text}构成主要需求承接带。" if region_text else ""
        second_sentence = (
            f"第二梯队包括{second_text}，凭借特色产业集群"
            f"{f'（如{example_text}）' if example_text else ''}及地方政策倾斜，主要释放运维保障、应用服务及区域销售支持类岗位需求。"
            if second_text
            else ""
        )
        return (
            f"全国低空产业岗位需求总计{format_count(total)}个，空间分布呈“东部沿海高密度集聚、中西部重点省份局部突出”的格局，区域异质性显著。"
            f"{region_sentence}"
            f"省级层面，第一梯队为{first_text}，依托其雄厚的制造业基础、活跃的民营经济与完善的数字基础设施，对研发设计、智能制造及系统集成类岗位需求旺盛；"
            f"{second_sentence}"
            "总体而言，需求分布与区域经济发展水平及产业政策导向高度耦合：发达地区以技术创新驱动高附加值岗位，内陆地区则依托特色资源禀赋和政策试点形成差异化岗位需求。"
        )

    def parse_talent_demand_national_analysis_answer(self, answer: str) -> str:
        text = (answer or "").strip()
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I | re.S).strip()
        candidates = [stripped]
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.I | re.S)
        if fenced:
            candidates.insert(0, fenced.group(1).strip())
        brace_start = stripped.find("{")
        brace_end = stripped.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            candidates.append(stripped[brace_start : brace_end + 1])
        for candidate in candidates:
            if not (candidate.startswith("{") and candidate.endswith("}")):
                continue
            try:
                payload = json.loads(candidate)
            except (TypeError, json.JSONDecodeError):
                continue
            content = str(payload.get("content") or payload.get("paragraph") or "").strip()
            if content:
                return re.sub(r"\s+", "", content)
        lines = [re.sub(r"^\s*[-*•\d.、]+", "", line).strip() for line in text.splitlines()]
        return re.sub(r"\s+", "", "".join(line for line in lines if line))

    def fit_talent_demand_national_analysis_content(self, content: str) -> str:
        text = re.sub(r"\s+", "", (content or "").strip())
        if len(text) <= 700:
            return text
        sentences = [part for part in re.split(r"(?<=[。！？；])", text) if part]
        if not sentences:
            return text[:300].rstrip("，、；") + "。"
        selected: list[str] = []
        if sentences:
            selected.append(sentences[0])
        for pattern in (r"第一梯队|首位|位居", r"第二梯队", r"区域|华东|华南|华北|东部|中西部"):
            for sentence in sentences:
                if sentence in selected:
                    continue
                if re.search(pattern, sentence):
                    candidate = "".join(selected + [sentence])
                    if len(candidate) <= 650:
                        selected.append(sentence)
                    break
        fitted = "".join(selected).strip()
        if 120 <= len(fitted) <= 700:
            return fitted
        fitted = ""
        for sentence in sentences:
            if len(fitted + sentence) > 650:
                break
            fitted += sentence
        return fitted or (text[:650].rstrip("，、；") + "。")

    def get_talent_demand_national_analysis(self, refresh: bool = False) -> dict[str, Any]:
        source_data = self.build_talent_demand_national_source_data()
        cache_key = self.talent_demand_national_analysis_cache_key(source_data)
        cache = self.load_talent_demand_national_analysis_cache()
        cached = cache.get("items", {}).get(cache_key) if isinstance(cache.get("items"), dict) else None
        if cached and not refresh:
            return {**cached, "cached": True, "sourceData": source_data}

        content = self.deterministic_talent_demand_national_analysis(source_data)
        content = self.fit_talent_demand_national_analysis_content(content)
        payload = {
            "content": content,
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "fallback": False,
            "fallbackReason": None,
            "sourceData": source_data,
            "filter": {"scope": "national", "province": None, "city": None, "district": None},
            "source": source_data["source"],
            "cachePath": str(self.talent_demand_national_analysis_cache_path()),
        }
        cache.setdefault("items", {})[cache_key] = payload
        cache["templateVersion"] = "talent-demand-national-analysis-v2"
        cache["updatedAt"] = payload["generatedAt"]
        self.save_talent_demand_national_analysis_cache(cache)
        return payload

    def get_talent_demand_rank(
        self,
        raw_province: str | None,
        raw_city: str | None,
        limit: int = 20,
        raw_major: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> dict[str, Any]:
        limit = max(20, limit)
        major = (raw_major or "").strip()
        scope_warning = ""
        scope = normalize_talent_demand_scope(raw_region, raw_province, raw_city, raw_district)
        province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        regional_rank_city = city
        regional_rank_district = district
        position_ids = split_query_ints(raw_position_ids)
        l1_ids = split_query_ints(raw_l1_ids)
        l2_ids = split_query_ints(raw_l2_ids)
        l3_ids = split_query_ints(raw_l3_ids)
        position_titles = split_query_list(raw_position_titles)
        has_position_filter = has_structured_position_filter(position_ids, l1_ids, l2_ids, l3_ids)
        has_position_title_filter = bool(position_titles)
        applied_major = "" if (has_position_filter or has_position_title_filter) else major
        fields_sql = "CONCAT_WS(' ', j.title, j.description, j.job_requirements, j.job_tags)"
        major_filter = section_job_keyword_where(applied_major, fields_sql)
        title_filter_applied = False
        title_filter = ""
        if has_position_filter:
            rel_filter = position_relation_filter_sql(position_ids, l1_ids, l2_ids, l3_ids)
            relation_subquery = f"""
                SELECT job_id,
                       l1_position_id,
                       l2_position_id,
                       l3_position_id,
                       MAX(match_confidence) AS match_score
                FROM lengjing.ylt_claw_job_position_relation
                WHERE {rel_filter}
                  AND l3_position_id > 0
                GROUP BY job_id, l1_position_id, l2_position_id, l3_position_id
            """
            position_filter_mode = "structured"
        elif has_position_title_filter:
            title_clauses: list[str] = []
            for item in position_titles:
                clean_item = clean_recruitment_job_name(item) or item
                literal = mysql_string_literal(clean_item)
                like_literal = mysql_string_literal(f"%{clean_item}%")
                title_clauses.append(
                    f"(TRIM(p.title) = {literal} OR p.title LIKE {like_literal} "
                    f"OR TRIM(jp.title) = {literal} OR jp.title LIKE {like_literal})"
                )
            position_title_filter = " OR ".join(title_clauses) if title_clauses else "1=1"
            relation_subquery = f"""
                SELECT rel.job_id,
                       rel.l1_position_id,
                       rel.l2_position_id,
                       rel.l3_position_id,
                       MAX(rel.match_confidence) AS match_score
                FROM lengjing.ylt_claw_job_position_relation rel
                LEFT JOIN lengjing.ylt_claw_positions p
                  ON p.id IN (rel.l1_position_id, rel.l2_position_id, rel.l3_position_id)
                 AND COALESCE(p.delete_time, 0) = 0
                JOIN lengjing.ylt_claw_jobs jp
                  ON jp.id = rel.job_id
                WHERE rel.match_confidence > 0
                  AND rel.l3_position_id > 0
                  AND ({position_title_filter})
                GROUP BY rel.job_id, rel.l1_position_id, rel.l2_position_id, rel.l3_position_id
            """
            position_filter_mode = "positionTitle"
        else:
            relation_subquery = """
                SELECT job_id,
                       l1_position_id,
                       l2_position_id,
                       l3_position_id,
                       MAX(match_confidence) AS match_score
                FROM lengjing.ylt_claw_job_position_relation
                WHERE match_confidence > 0
                  AND l3_position_id > 0
                GROUP BY job_id, l1_position_id, l2_position_id, l3_position_id
            """
            position_filter_mode = "none"

        rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(j.province), ''), '') AS raw_province,
                   COALESCE(NULLIF(TRIM(j.city), ''), '') AS raw_city,
                   COALESCE(NULLIF(TRIM(j.county), ''), '') AS raw_county,
                   rel.l1_position_id AS l1_position_id,
                   rel.l2_position_id AS l2_position_id,
                   rel.l3_position_id AS l3_position_id,
                   COALESCE(
                       NULLIF(TRIM(p1.title), ''),
                       NULLIF(TRIM(p1_from_p2.title), ''),
                       NULLIF(TRIM(p1_from_p3_parent.title), ''),
                       ''
                   ) AS l1_title,
                   COALESCE(
                       NULLIF(TRIM(p2.title), ''),
                       NULLIF(TRIM(p2_from_p3.title), ''),
                       ''
                   ) AS l2_title,
                   COALESCE(NULLIF(TRIM(p3.title), ''), NULLIF(TRIM(REPLACE(REPLACE(j.title, CHAR(13), ' '), CHAR(10), ' ')), ''), '') AS title,
                   COUNT(DISTINCT j.id) AS cnt
            FROM lengjing.ylt_claw_jobs j
            JOIN (
                {relation_subquery}
            ) rel ON rel.job_id = j.id
            LEFT JOIN lengjing.ylt_claw_positions p1
              ON p1.id = rel.l1_position_id
             AND COALESCE(p1.delete_time, 0) = 0
            LEFT JOIN lengjing.ylt_claw_positions p2
              ON p2.id = rel.l2_position_id
             AND COALESCE(p2.delete_time, 0) = 0
            LEFT JOIN lengjing.ylt_claw_positions p3
              ON p3.id = rel.l3_position_id
             AND COALESCE(p3.delete_time, 0) = 0
            LEFT JOIN lengjing.ylt_claw_positions p2_from_p3
              ON p2_from_p3.id = p3.parent_id
             AND COALESCE(p2_from_p3.delete_time, 0) = 0
            LEFT JOIN lengjing.ylt_claw_positions p1_from_p2
              ON p1_from_p2.id = p2.parent_id
             AND COALESCE(p1_from_p2.delete_time, 0) = 0
            LEFT JOIN lengjing.ylt_claw_positions p1_from_p3_parent
              ON p1_from_p3_parent.id = p2_from_p3.parent_id
             AND COALESCE(p1_from_p3_parent.delete_time, 0) = 0
            WHERE j.status = 1 AND j.delete_time = 0
              {major_filter}
              {title_filter}
            GROUP BY raw_province, raw_city, raw_county, rel.l1_position_id, rel.l2_position_id, rel.l3_position_id, l1_title, l2_title, title;
            """
        )

        national_counts: dict[str, int] = {}
        regional_counts: dict[str, int] = {}
        national_category_counts: dict[str, dict[tuple[str, str], int]] = {}
        regional_category_counts: dict[str, dict[tuple[str, str], int]] = {}

        def add_position_category(
            target: dict[str, dict[tuple[str, str], int]],
            title: str,
            row: dict[str, str],
            count: int,
        ) -> None:
            l1_title = str(row.get("l1_title") or "").strip()
            l2_title = str(row.get("l2_title") or "").strip()
            if not (l1_title or l2_title):
                return
            bucket = target.setdefault(title, {})
            key = (l1_title, l2_title)
            bucket[key] = bucket.get(key, 0) + count

        def best_position_category(
            source: dict[str, dict[tuple[str, str], int]],
            title: str,
        ) -> dict[str, str]:
            bucket = source.get(title) or {}
            if not bucket:
                return {"positionCategoryL1": "", "positionCategoryL2": ""}
            (l1_title, l2_title), _count = sorted(
                bucket.items(),
                key=lambda item: (-item[1], item[0][0], item[0][1]),
            )[0]
            return {"positionCategoryL1": l1_title, "positionCategoryL2": l2_title}

        for row in rows:
            raw_title = (row.get("title") or "").strip() or TALENT_DEMAND_UNKNOWN_TITLE
            title = clean_recruitment_job_name(raw_title) or raw_title
            count = int(row.get("cnt", "0") or 0)
            national_counts[title] = national_counts.get(title, 0) + count
            add_position_category(national_category_counts, title, row, count)

            if not province and not regional_rank_district and not region_provinces:
                regional_counts[title] = regional_counts.get(title, 0) + count
                add_position_category(regional_category_counts, title, row, count)
                continue
            if not job_row_matches_scope(row, province, regional_rank_city, regional_rank_district, region_provinces):
                continue
            regional_counts[title] = regional_counts.get(title, 0) + count
            add_position_category(regional_category_counts, title, row, count)

        national_counts = filter_zero_match_job_counts(national_counts, applied_major)
        regional_counts = filter_zero_match_job_counts(regional_counts, applied_major)
        regional_fallback = ""
        regional_fallback_reason = ""
        if province and (city or district) and sum(regional_counts.values()) < 20:
            fallback_scopes: list[tuple[str, str, str]] = []
            if district and city:
                fallback_scopes.append(("city", city, "当前区县筛选下岗位样本为空，已回退到所选城市岗位排名。"))
            fallback_scopes.append(("province", "", "当前市/区县岗位样本不足，已回退到所选省份岗位排名。"))
            for fallback_scope, fallback_city, fallback_reason in fallback_scopes:
                fallback_counts: dict[str, int] = {}
                for row in rows:
                    if not job_row_matches_scope(row, province, fallback_city, "", ()):
                        continue
                    title = clean_recruitment_job_name(row.get("title") or "") or TALENT_DEMAND_UNKNOWN_TITLE
                    fallback_counts[title] = fallback_counts.get(title, 0) + _safe_int(row.get("cnt"))
                    add_position_category(regional_category_counts, title, row, _safe_int(row.get("cnt")))
                fallback_counts = filter_zero_match_job_counts(fallback_counts, applied_major)
                if sum(fallback_counts.values()) >= 20 or fallback_scope == "province":
                    regional_counts = fallback_counts
                    regional_fallback = fallback_scope
                    regional_fallback_reason = fallback_reason
                    break

        national_ranked = rank_talent_demand_titles_for_major(national_counts, applied_major)
        regional_ranked = rank_talent_demand_titles_for_major(regional_counts, applied_major)
        profile_lookup_limit = max(limit, 20) + 50
        profile_titles = [
            str(item.get("title") or "")
            for item in [*national_ranked[:profile_lookup_limit], *regional_ranked[:profile_lookup_limit]]
        ]
        position_profile_map = self.get_position_profile_map(profile_titles)
        selected_position_profiles = self.get_position_profiles_for_selection(position_ids, position_titles)
        for item in national_ranked:
            item.update(best_position_category(national_category_counts, str(item.get("title") or "")))
            item["position_category_l1"] = item.get("positionCategoryL1") or ""
            item["position_category_l2"] = item.get("positionCategoryL2") or ""
            responsibility = talent_rank_responsibility_from_title(item["title"])
            item["responsibility"] = responsibility
            item["jobDuty"] = responsibility
            item["responsibilityRequirement"] = responsibility
        for item in regional_ranked:
            item.update(best_position_category(regional_category_counts, str(item.get("title") or "")))
            item["position_category_l1"] = item.get("positionCategoryL1") or ""
            item["position_category_l2"] = item.get("positionCategoryL2") or ""
            responsibility = talent_rank_responsibility_from_title(item["title"])
            item["responsibility"] = responsibility
            item["jobDuty"] = responsibility
            item["responsibilityRequirement"] = responsibility
        self.enrich_rank_items_with_position_profiles(national_ranked, position_profile_map)
        self.enrich_rank_items_with_position_profiles(regional_ranked, position_profile_map)
        regional_by_title = {item["title"]: item for item in regional_ranked}

        national = national_ranked[:limit]
        national_comparison = [
            {
                "title": item["title"],
                "count": int(regional_by_title.get(item["title"], {}).get("count", 0) or 0),
                "rank": regional_by_title.get(item["title"], {}).get("rank"),
                "positionCategoryL1": regional_by_title.get(item["title"], {}).get("positionCategoryL1") or item.get("positionCategoryL1") or "",
                "positionCategoryL2": regional_by_title.get(item["title"], {}).get("positionCategoryL2") or item.get("positionCategoryL2") or "",
                "position_category_l1": regional_by_title.get(item["title"], {}).get("positionCategoryL1") or item.get("positionCategoryL1") or "",
                "position_category_l2": regional_by_title.get(item["title"], {}).get("positionCategoryL2") or item.get("positionCategoryL2") or "",
                "positionProfile": item.get("positionProfile") or regional_by_title.get(item["title"], {}).get("positionProfile"),
            }
            for item in national
        ]
        regional = regional_ranked[:limit]
        other_titles = [
            {
                "title": item["title"],
                "nationalCount": item["count"],
                "nationalRank": item["rank"],
                "positionCategoryL1": item.get("positionCategoryL1") or "",
                "positionCategoryL2": item.get("positionCategoryL2") or "",
                "position_category_l1": item.get("positionCategoryL1") or "",
                "position_category_l2": item.get("positionCategoryL2") or "",
                "responsibility": item.get("responsibility") or talent_rank_responsibility_from_title(str(item.get("title") or "")),
                "jobDuty": item.get("jobDuty") or talent_rank_responsibility_from_title(str(item.get("title") or "")),
                "responsibilityRequirement": item.get("responsibilityRequirement") or talent_rank_responsibility_from_title(str(item.get("title") or "")),
                "responsibilities": item.get("responsibilities") or [],
                "positionProfile": item.get("positionProfile"),
            }
            for item in national_ranked[limit : limit + 50]
        ]
        scope_label = str(scope["scopeLabel"])
        job_sample_count = sum(regional_counts.values())
        effective_rank_city = "" if regional_fallback == "province" else regional_rank_city
        effective_rank_district = "" if regional_fallback in {"province", "city"} else regional_rank_district
        chart_rows = [
            {
                "label": item["title"],
                "title": item["title"],
                "count": int(item.get("count", 0) or 0),
                "rank": item.get("rank"),
                "percent": round(int(item.get("count", 0) or 0) * 100 / job_sample_count, 2) if job_sample_count else 0,
                "positionCategoryL1": item.get("positionCategoryL1") or "",
                "positionCategoryL2": item.get("positionCategoryL2") or "",
                "position_category_l1": item.get("positionCategoryL1") or "",
                "position_category_l2": item.get("positionCategoryL2") or "",
                "responsibility": item.get("responsibility") or talent_rank_responsibility_from_title(str(item.get("title") or "")),
                "jobDuty": item.get("jobDuty") or talent_rank_responsibility_from_title(str(item.get("title") or "")),
                "responsibilityRequirement": item.get("responsibilityRequirement") or talent_rank_responsibility_from_title(str(item.get("title") or "")),
                "responsibilities": item.get("responsibilities") or [],
                "positionProfile": item.get("positionProfile"),
            }
            for item in regional_ranked[:limit]
        ]

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {
                "region": scope["region"],
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "regionProvinces": list(region_provinces),
                "scopeLabel": scope_label,
                "major": major or None,
                "jobMatchKeywords": section_major_job_keywords(major),
                "regionalFallback": regional_fallback or None,
                "regionalFallbackReason": regional_fallback_reason or None,
                "scopeWarning": scope_warning or None,
                "regionalRankScope": {
                    "province": province or None,
                    "city": format_talent_demand_city_scope(effective_rank_city) if effective_rank_city else None,
                    "district": effective_rank_district or None,
                    "note": "ranking uses selected region and structured position relation filter" if has_position_filter else None,
                },
            },
            "scopeLabel": scope_label,
            "fallback": regional_fallback,
            "fallbackReason": regional_fallback_reason,
            "jobSampleCount": job_sample_count,
            "chartRows": chart_rows,
            "total": {
                "nationalJobCount": sum(national_counts.values()),
                "regionalJobCount": job_sample_count,
                "jobSampleCount": job_sample_count,
            },
            "source": {
                "database": "lengjing",
                "table": "ylt_claw_jobs",
                "matchTable": "ylt_claw_job_position_relation",
                "scoreField": "match_confidence",
                "scoreFilter": "match_confidence > 0",
                "filter": "status=1 AND delete_time=0 AND match_confidence>0",
                "regionalRankFilter": {
                    "province": province or None,
                    "city": format_talent_demand_city_scope(effective_rank_city) if effective_rank_city else None,
                    "district": effective_rank_district or None,
                    "regionProvinces": list(region_provinces),
                },
                "majorFilter": major or None,
                "appliedMajorFilter": applied_major or None,
                "ignoredReportFilters": {
                    "major": major or None,
                    "reason": "position filters are applied through ylt_claw_job_position_relation; major text is not used as a title filter" if (has_position_filter or has_position_title_filter) else "province-level rank ignores major text filter unless a position filter is provided",
                } if ((has_position_filter or has_position_title_filter) and major) else None,
                "positionFilter": {
                    "titles": position_titles,
                    "positionIds": position_ids,
                    "l1Ids": l1_ids,
                    "l2Ids": l2_ids,
                    "l3Ids": l3_ids,
                    "mode": position_filter_mode,
                    "titleFilterApplied": title_filter_applied,
                },
                "pipelineVersion": "matched-jobs-v2",
                "positionProfileTable": POSITION_PROFILE_TABLE,
            },
            "national": national,
            "regional": regional,
            "nationalComparison": national_comparison,
            "otherTitles": other_titles,
            "selectedPositionProfiles": selected_position_profiles,
        }

    def get_conclusion_job_demand_data(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
    ) -> dict[str, Any]:
        rank_payload = self.get_talent_demand_rank(
            raw_province=raw_province,
            raw_city=raw_city,
            raw_district=raw_district,
            raw_region=raw_region,
            raw_major=raw_major,
            limit=20,
        )
        scope = rank_payload.get("scope") if isinstance(rank_payload.get("scope"), dict) else {}
        regional_rows = [
            item
            for item in (rank_payload.get("regional") or rank_payload.get("chartRows") or [])
            if isinstance(item, dict)
        ][:20]
        category_counts: dict[str, int] = {}
        for row in regional_rows:
            category = str(
                row.get("positionCategoryL2")
                or row.get("position_category_l2")
                or row.get("positionCategoryL1")
                or row.get("position_category_l1")
                or ""
            ).strip()
            if not category:
                continue
            category_counts[category] = category_counts.get(category, 0) + _safe_int(row.get("count"))
        low_demand_candidates = []
        tech_keywords = ("研发", "算法", "产品", "设计", "工程师", "测试", "结构", "硬件", "软件", "Slam", "SLAM")
        for row in reversed(regional_rows):
            title = str(row.get("title") or row.get("label") or "").strip()
            category_text = f"{row.get('positionCategoryL1') or ''}{row.get('positionCategoryL2') or ''}"
            if any(keyword in title or keyword in category_text for keyword in tech_keywords):
                low_demand_candidates.append(row)
            if len(low_demand_candidates) >= 2:
                break
        if len(low_demand_candidates) < 2:
            low_demand_candidates = regional_rows[-2:] if len(regional_rows) >= 2 else regional_rows
        return {
            "section": CONCLUSION_JOB_DEMAND_SECTION,
            "topic": "岗位需求",
            "scope": {
                "region": scope.get("region") or raw_region or None,
                "province": scope.get("province") or raw_province or None,
                "city": scope.get("city") or format_talent_demand_city_scope(raw_city or "") or None,
                "district": scope.get("district") or raw_district or None,
                "scopeLabel": scope.get("scopeLabel") or raw_region or raw_province or "全国",
                "major": raw_major or None,
                "rankScope": scope.get("regionalRankScope") or {},
            },
            "regionalJobTotal": _safe_int((rank_payload.get("total") or {}).get("regionalJobCount") or rank_payload.get("jobSampleCount")),
            "regionalTop20Jobs": regional_rows,
            "regionalTop5Jobs": regional_rows[:5],
            "lowDemandJobs": low_demand_candidates,
            "categoryDistribution": [
                {"category": key, "count": value}
                for key, value in sorted(category_counts.items(), key=lambda item: (-item[1], item[0]))[:8]
            ],
            "source": {
                "jobApi": "/api/talent-demand-rank",
                "jobTable": "ylt_claw_jobs",
                "jobMatchTable": "ylt_claw_job_position_relation",
                "rankScope": "current region all matched jobs top20",
                "positionFilter": "not applied for conclusion item 2",
            },
        }

    def build_conclusion_job_demand_messages(self, data: dict[str, Any]) -> list[dict[str, str]]:
        compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))[:12000]
        scope = data.get("scope") if isinstance(data.get("scope"), dict) else {}
        scope_label = str(scope.get("scopeLabel") or "所选区域")
        return [
            {
                "role": "system",
                "content": (
                    "你是低空经济人才需求调研报告编辑。只输出一个 JSON 对象，不要 Markdown。"
                    "必须严格基于用户提供的结构化数据库结果生成第五章调研结论第二条。"
                    "不能保留“老师选择的区域”等占位文字，不能编造数据库外的岗位、人数、比例。"
                    "正文只分析岗位需求结构，不写产业规模、样本覆盖或对策建议。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"当前区域：{scope_label}\n"
                    f"结构化数据：{compact}\n\n"
                    "请仿照以下结构生成，但全部变量必须来自结构化数据：\n"
                    "标题示例：岗位需求呈现“应用型人才主导、梯度化分布”格局，培训与作业执行类岗位需求最为迫切\n"
                    "正文句式示例：基于XX地区重点岗位招聘数据，需求量排名前20的岗位中，以A、B、C等岗位类别为主，前五位依次为岗位1（X人）、岗位2（X人）……。这表明……与此同时，岗位A（X人）、岗位B（X人）等研发设计类岗位需求较少，反映出XX地区……。\n\n"
                    "输出严格 JSON："
                    "{\"heading\":\"以2.开头的完整小标题，35-60字，必须根据数据概括岗位需求特征\","
                    "\"content\":\"一段正式报告文字，220-320字，必须包含当前区域、需求量排名前20口径、主导岗位类别、前五岗位及人数、低需求岗位或研发类岗位判断。不要出现英文键名，不要写来源编号。\","
                    "\"findings\":[{\"type\":\"数据特征\",\"point\":\"中文要点\",\"evidence\":[\"具体数据\"]}],"
                    "\"conclusions\":[{\"claim\":\"结论\",\"evidence\":[\"依据\"],\"risk\":\"\",\"recommendation\":\"\"}]}"
                ),
            },
        ]

    def conclusion_job_demand_fallback(self, data: dict[str, Any], error: Exception | None = None) -> dict[str, Any]:
        scope = data.get("scope") if isinstance(data.get("scope"), dict) else {}
        scope_label = str(scope.get("scopeLabel") or "所选区域")
        top5 = [item for item in data.get("regionalTop5Jobs") or [] if isinstance(item, dict)]
        low_jobs = [item for item in data.get("lowDemandJobs") or [] if isinstance(item, dict)]
        categories = [
            str(item.get("category") or "").strip()
            for item in data.get("categoryDistribution") or []
            if isinstance(item, dict) and str(item.get("category") or "").strip()
        ]
        category_text = "、".join(categories[:3]) or "应用服务类、作业执行类和市场销售类"
        top5_text = "、".join(
            f"{str(item.get('title') or item.get('label') or '').strip()}（{_safe_int(item.get('count'))}人）"
            for item in top5
            if str(item.get("title") or item.get("label") or "").strip()
        ) or "暂无有效岗位排名"
        low_text = "、".join(
            f"{str(item.get('title') or item.get('label') or '').strip()}（{_safe_int(item.get('count'))}人）"
            for item in low_jobs
            if str(item.get("title") or item.get("label") or "").strip()
        )
        low_sentence = (
            f"与此同时，{low_text}等研发设计或复合管理类岗位需求相对较少，"
            if low_text else
            "与此同时，研发设计或复合管理类岗位在前20中占比相对有限，"
        )
        heading = "2.岗位需求呈现“应用型人才主导、梯度化分布”格局，培训与作业执行类岗位需求最为迫切"
        content = (
            f"基于{scope_label}重点岗位招聘数据，需求量排名前20的岗位中，以{category_text}岗位为主，"
            f"前五位依次为{top5_text}。这表明当前低空经济产业对一线实操型、教学培训型和市场拓展型人才的需求更为迫切，"
            "企业用人重心集中在能够直接产生服务交付和业务收入的落地执行环节。"
            f"{low_sentence}反映出{scope_label}产业生态更偏向运营服务、集成应用和市场推广，"
            "高端研发岗位释放规模仍低于应用交付类岗位。"
        )
        return {
            "heading": heading,
            "content": content,
            "findings": [{"type": "数据特征", "point": f"{scope_label}岗位前20以{category_text}为主。", "evidence": [top5_text]}],
            "conclusions": [{"claim": "岗位需求以应用型、实操型和服务交付型人才为主。", "evidence": [top5_text], "risk": "", "recommendation": ""}],
            "fallback": True,
            "fallbackReason": str(error) if error else "",
        }

    def call_conclusion_job_demand_llm(self, data: dict[str, Any]) -> dict[str, Any]:
        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            raise RuntimeError("missing DEEPSEEK_API_KEY")
        try:
            from deepseek_web_chat import DEFAULT_BASE_URL as DEEPSEEK_BASE_URL
            from deepseek_web_chat import DEFAULT_MODEL as DEEPSEEK_MODEL
            from deepseek_web_chat import call_deepseek_chat
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"deepseek_web_chat import failed: {exc}") from exc
        answer = call_deepseek_chat(
            self.build_conclusion_job_demand_messages(data),
            base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
            api_key=api_key,
            model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
            timeout=90,
            temperature=0.2,
            attempts=2,
        )
        parsed = _parse_section_analysis_response(str(answer or ""))
        if not parsed.get("content"):
            raise RuntimeError("conclusion job demand content is empty")
        if not str(parsed.get("heading") or "").strip().startswith("2."):
            parsed["heading"] = "2." + str(parsed.get("heading") or "岗位需求呈现应用型人才主导特征").lstrip("1234567890.、 ")
        return parsed

    def get_conclusion_job_demand_analysis(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
    ) -> dict[str, Any]:
        data = self.get_conclusion_job_demand_data(raw_region, raw_province, raw_city, raw_district, raw_major)
        cache_key = hashlib.sha256(("conclusion-job-demand-v1|" + _stable_json(data.get("scope", {})) + "|" + str(data.get("regionalJobTotal") or 0)).encode("utf-8")).hexdigest()
        cached = _section_analysis_cache.get(cache_key)
        if cached:
            analysis = {**cached, "cached": True}
        else:
            try:
                analysis = self.call_conclusion_job_demand_llm(data)
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                analysis = self.conclusion_job_demand_fallback(data, exc)
            _section_analysis_cache[cache_key] = analysis
        return {
            "section": CONCLUSION_JOB_DEMAND_SECTION,
            "province": raw_province or None,
            "major": raw_major or None,
            "data": data,
            "heading": analysis["heading"],
            "findings": analysis.get("findings") or [],
            "conclusions": analysis.get("conclusions") or [],
            "content": analysis["content"],
            "sources": analysis.get("sources") or [],
            "cached": bool(analysis.get("cached")),
            "fallback": bool(analysis.get("fallback")),
            "fallbackReason": analysis.get("fallbackReason") or "",
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        }

    @staticmethod
    def conclusion_distribution_top_items(distribution: list[dict[str, Any]], limit: int = 3) -> list[dict[str, Any]]:
        rows = [item for item in distribution if isinstance(item, dict)]
        return sorted(
            [
                {
                    "label": str(item.get("label") or item.get("name") or item.get("level") or "").strip(),
                    "count": _safe_int(item.get("count")),
                    "percent": float(item.get("percent") or 0),
                }
                for item in rows
                if str(item.get("label") or item.get("name") or item.get("level") or "").strip()
            ],
            key=lambda item: (-item["count"], item["label"]),
        )[:limit]

    def get_conclusion_education_experience_data(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
    ) -> dict[str, Any]:
        education = self.get_education_distribution(
            raw_region=raw_region,
            raw_province=raw_province,
            raw_city=raw_city,
            raw_district=raw_district,
        )
        experience = self.get_experience_distribution(
            raw_region=raw_region,
            raw_province=raw_province,
            raw_city=raw_city,
            raw_district=raw_district,
        )
        scope = education.get("scope") if isinstance(education.get("scope"), dict) else {}
        education_distribution = [item for item in education.get("distribution") or [] if isinstance(item, dict)]
        experience_distribution = [item for item in experience.get("distribution") or [] if isinstance(item, dict)]
        edu_top = self.conclusion_distribution_top_items(education_distribution, 5)
        exp_top = self.conclusion_distribution_top_items(experience_distribution, 5)
        edu_pct = {str(item.get("label") or ""): float(item.get("percent") or 0) for item in education_distribution}
        exp_pct = {str(item.get("label") or ""): float(item.get("percent") or 0) for item in experience_distribution}
        college_bachelor_percent = round(edu_pct.get("大专", 0) + edu_pct.get("本科", 0), 2)
        entry_experience_percent = round(exp_pct.get("无经验", 0) + exp_pct.get("1-3年", 0), 2)
        senior_experience_percent = round(exp_pct.get("3-5年", 0) + exp_pct.get("5-10年", 0) + exp_pct.get("10年以上", 0), 2)
        return {
            "section": CONCLUSION_EDUCATION_EXPERIENCE_SECTION,
            "topic": "学历与经验要求",
            "scope": {
                "region": scope.get("region") or raw_region or None,
                "province": scope.get("province") or raw_province or None,
                "city": scope.get("city") or format_talent_demand_city_scope(raw_city or "") or None,
                "district": scope.get("district") or raw_district or None,
                "scopeLabel": scope.get("scopeLabel") or raw_region or raw_province or "全国",
                "major": raw_major or None,
            },
            "educationTotal": _safe_int(education.get("total")),
            "experienceTotal": _safe_int(experience.get("total")),
            "educationDistribution": education_distribution,
            "experienceDistribution": experience_distribution,
            "educationTop": edu_top,
            "experienceTop": exp_top,
            "collegeBachelorPercent": college_bachelor_percent,
            "entryExperiencePercent": entry_experience_percent,
            "seniorExperiencePercent": senior_experience_percent,
            "source": {
                "educationApi": "/api/education-distribution",
                "experienceApi": "/api/experience-distribution",
                "jobTable": "ylt_claw_jobs",
                "scope": "current region all low-altitude matched jobs",
            },
        }

    def build_conclusion_education_experience_messages(self, data: dict[str, Any]) -> list[dict[str, str]]:
        compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))[:12000]
        scope = data.get("scope") if isinstance(data.get("scope"), dict) else {}
        scope_label = str(scope.get("scopeLabel") or "所选区域")
        return [
            {
                "role": "system",
                "content": (
                    "你是低空经济人才需求调研报告编辑。只输出一个 JSON 对象，不要 Markdown。"
                    "必须严格基于结构化数据库结果生成第五章调研结论第三条。"
                    "不能编造比例，不能保留占位文字。正文只分析学历与经验要求。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"当前区域：{scope_label}\n"
                    f"结构化数据：{compact}\n\n"
                    "请仿照用户示例结构生成：先概括学历主导层级及合计占比，再说明不同学历对应岗位能力层级，最后分析经验主导层级和3年以上经验需求。"
                    "输出严格 JSON："
                    "{\"heading\":\"以3.开头的完整小标题，35-60字，必须根据学历和经验数据概括特征\","
                    "\"content\":\"一段正式报告文字，220-320字，必须包含区域名称、学历主导层级及比例、经验主导层级及比例、3年以上经验占比或变化判断。不要写来源编号。\","
                    "\"findings\":[{\"type\":\"数据特征\",\"point\":\"中文要点\",\"evidence\":[\"具体数据\"]}],"
                    "\"conclusions\":[{\"claim\":\"结论\",\"evidence\":[\"依据\"],\"risk\":\"\",\"recommendation\":\"\"}]}"
                ),
            },
        ]

    def conclusion_education_experience_fallback(self, data: dict[str, Any], error: Exception | None = None) -> dict[str, Any]:
        scope = data.get("scope") if isinstance(data.get("scope"), dict) else {}
        scope_label = str(scope.get("scopeLabel") or "所选区域")
        edu_top = [item for item in data.get("educationTop") or [] if isinstance(item, dict)]
        exp_top = [item for item in data.get("experienceTop") or [] if isinstance(item, dict)]
        edu_text = "和".join(str(item.get("label") or "") for item in edu_top[:2] if str(item.get("label") or "")) or "大专和本科"
        exp_text = "和".join(str(item.get("label") or "") for item in exp_top[:2] if str(item.get("label") or "")) or "无经验和1-3年"
        edu_detail = "、".join(f"{item.get('label')}（{float(item.get('percent') or 0):.2f}%）" for item in edu_top[:3])
        exp_detail = "、".join(f"{item.get('label')}（{float(item.get('percent') or 0):.2f}%）" for item in exp_top[:3])
        heading = "3.学历与经验要求呈现“大专本科为主体、实操与研发分层次”的用人特征"
        content = (
            f"综合{scope_label}招聘数据，低空产业企业岗位学历要求以{edu_text}为主，主要层级分布为{edu_detail}，"
            f"其中大专与本科合计占比为{float(data.get('collegeBachelorPercent') or 0):.2f}%。"
            "这说明企业既需要面向飞行操作、设备维护、现场作业等环节的实操型人才，也需要支撑技术研发、方案设计和项目管理的复合型人才。"
            f"在经验要求方面，{exp_text}岗位占据主体，主要分布为{exp_detail}，"
            f"无经验与1-3年合计占比为{float(data.get('entryExperiencePercent') or 0):.2f}%，"
            f"3年以上经验需求占比为{float(data.get('seniorExperiencePercent') or 0):.2f}%。"
            "整体看，行业仍具备较强新人吸纳能力，但技术服务、研发设计和管理类岗位对经验积累的依赖更高。"
        )
        return {
            "heading": heading,
            "content": content,
            "findings": [{"type": "数据特征", "point": f"{scope_label}学历以{edu_text}为主，经验以{exp_text}为主。", "evidence": [edu_detail, exp_detail]}],
            "conclusions": [{"claim": "学历与经验要求呈现实操型和研发型人才分层配置。", "evidence": [edu_detail, exp_detail], "risk": "", "recommendation": ""}],
            "fallback": True,
            "fallbackReason": str(error) if error else "",
        }

    def call_conclusion_education_experience_llm(self, data: dict[str, Any]) -> dict[str, Any]:
        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            raise RuntimeError("missing DEEPSEEK_API_KEY")
        try:
            from deepseek_web_chat import DEFAULT_BASE_URL as DEEPSEEK_BASE_URL
            from deepseek_web_chat import DEFAULT_MODEL as DEEPSEEK_MODEL
            from deepseek_web_chat import call_deepseek_chat
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"deepseek_web_chat import failed: {exc}") from exc
        answer = call_deepseek_chat(
            self.build_conclusion_education_experience_messages(data),
            base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
            api_key=api_key,
            model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
            timeout=90,
            temperature=0.2,
            attempts=2,
        )
        parsed = _parse_section_analysis_response(str(answer or ""))
        if not parsed.get("content"):
            raise RuntimeError("conclusion education experience content is empty")
        if not str(parsed.get("heading") or "").strip().startswith("3."):
            parsed["heading"] = "3." + str(parsed.get("heading") or "学历与经验要求呈现分层配置特征").lstrip("1234567890.、 ")
        return parsed

    def get_conclusion_education_experience_analysis(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
    ) -> dict[str, Any]:
        data = self.get_conclusion_education_experience_data(raw_region, raw_province, raw_city, raw_district, raw_major)
        cache_key = hashlib.sha256(("conclusion-education-experience-v1|" + _stable_json(data.get("scope", {})) + "|" + str(data.get("educationTotal") or 0) + "|" + str(data.get("experienceTotal") or 0)).encode("utf-8")).hexdigest()
        cached = _section_analysis_cache.get(cache_key)
        if cached:
            analysis = {**cached, "cached": True}
        else:
            try:
                analysis = self.call_conclusion_education_experience_llm(data)
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                analysis = self.conclusion_education_experience_fallback(data, exc)
            _section_analysis_cache[cache_key] = analysis
        return {
            "section": CONCLUSION_EDUCATION_EXPERIENCE_SECTION,
            "province": raw_province or None,
            "major": raw_major or None,
            "data": data,
            "heading": analysis["heading"],
            "findings": analysis.get("findings") or [],
            "conclusions": analysis.get("conclusions") or [],
            "content": analysis["content"],
            "sources": analysis.get("sources") or [],
            "cached": bool(analysis.get("cached")),
            "fallback": bool(analysis.get("fallback")),
            "fallbackReason": analysis.get("fallbackReason") or "",
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        }

    def get_selected_position_titles_for_conclusion(
        self,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> list[str]:
        specs = self.selected_position_row_specs(
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
        )
        titles: list[str] = []
        seen: set[str] = set()
        for spec in specs:
            title = str(spec.get("positionTitle") or spec.get("jobName") or "").strip()
            if title and title not in seen:
                seen.add(title)
                titles.append(title)
        for title in split_query_list(raw_position_titles):
            clean = clean_recruitment_job_name(title) or title
            if clean and clean not in seen:
                seen.add(clean)
                titles.append(clean)
        return titles[:10]

    @staticmethod
    def compact_position_profile(profile: dict[str, Any]) -> dict[str, Any]:
        skill_points: list[str] = []
        for key in ("skillFlightPoints", "skillMaintenancePoints", "skillDataPoints", "skillApplicationPoints", "skillSoftPoints"):
            values = profile.get(key)
            if isinstance(values, list):
                skill_points.extend(str(item).strip() for item in values if str(item or "").strip())
        quality_points: list[str] = []
        for key in ("qualitySafetyPoints", "qualityResponsibilityPoints", "qualityRigorPoints", "qualityResiliencePoints", "qualityTeamworkPoints"):
            values = profile.get(key)
            if isinstance(values, list):
                quality_points.extend(str(item).strip() for item in values if str(item or "").strip())
        return {
            "positionTitle": profile.get("positionTitle") or "",
            "positionType": profile.get("positionType") or "",
            "jobDutyShort": profile.get("jobDutyShort") or "",
            "knowledgePoints": (profile.get("knowledgePoints") or [])[:5] if isinstance(profile.get("knowledgePoints"), list) else [],
            "skillPoints": skill_points[:8],
            "qualityPoints": quality_points[:6],
            "certificateText": profile.get("certificateText") or "",
        }

    def get_conclusion_capability_data(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> dict[str, Any]:
        titles = self.get_selected_position_titles_for_conclusion(
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
        )
        if not titles:
            rank_payload = self.get_talent_demand_rank(
                raw_region=raw_region,
                raw_province=raw_province,
                raw_city=raw_city,
                raw_district=raw_district,
                raw_major=raw_major,
                limit=5,
            )
            titles = [
                str(item.get("title") or "").strip()
                for item in rank_payload.get("regional") or []
                if isinstance(item, dict) and str(item.get("title") or "").strip()
            ][:5]
        profile_map = self.get_position_profile_map(titles)
        profiles = []
        for title in titles:
            profile = profile_map.get(title) or profile_map.get(normalize_position_profile_title(title))
            if profile:
                profiles.append(self.compact_position_profile(profile))
            else:
                profiles.append({
                    "positionTitle": title,
                    "positionType": "",
                    "jobDutyShort": talent_rank_responsibility_from_title(title),
                    "knowledgePoints": ["航空法规与安全规范", "无人机系统构成与任务流程"],
                    "skillPoints": ["飞行操作", "技术支持", "数据采集与处理", "现场沟通与应急处置"],
                    "qualityPoints": ["安全意识", "责任意识", "团队协作", "持续学习"],
                    "certificateText": "结合岗位方向，优先具备CAAC无人机操控员执照、行业培训认证或相关职业技能等级证书。",
                })
        all_skills: dict[str, int] = {}
        all_quality: dict[str, int] = {}
        cert_texts: list[str] = []
        for profile in profiles:
            for item in profile.get("skillPoints") or []:
                all_skills[str(item)] = all_skills.get(str(item), 0) + 1
            for item in profile.get("qualityPoints") or []:
                all_quality[str(item)] = all_quality.get(str(item), 0) + 1
            cert = str(profile.get("certificateText") or "").strip()
            if cert:
                cert_texts.append(cert)
        return {
            "section": CONCLUSION_CAPABILITY_SECTION,
            "topic": "岗位能力要求",
            "scope": {
                "region": raw_region or None,
                "province": raw_province or None,
                "city": format_talent_demand_city_scope(raw_city or "") if raw_city else None,
                "district": raw_district or None,
                "scopeLabel": raw_region or raw_province or "全国",
                "major": raw_major or None,
            },
            "selectedPositions": titles,
            "profiles": profiles,
            "topSkillPoints": [
                {"name": key, "count": value}
                for key, value in sorted(all_skills.items(), key=lambda item: (-item[1], item[0]))[:8]
            ],
            "topQualityPoints": [
                {"name": key, "count": value}
                for key, value in sorted(all_quality.items(), key=lambda item: (-item[1], item[0]))[:6]
            ],
            "certificateTexts": cert_texts[:5],
            "source": {
                "profileTable": POSITION_PROFILE_TABLE,
                "fallbackRule": "missing profile uses title-based capability fallback",
            },
        }

    def build_conclusion_capability_messages(self, data: dict[str, Any]) -> list[dict[str, str]]:
        compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))[:12000]
        return [
            {
                "role": "system",
                "content": (
                    "你是低空经济人才需求调研报告编辑。只输出一个 JSON 对象，不要 Markdown。"
                    "必须严格基于结构化岗位能力画像生成第五章调研结论第四条。"
                    "不能编造证书或技能，不能保留占位文字。正文只分析岗位能力要求。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"结构化数据：{compact}\n\n"
                    "请仿照用户示例结构生成：先概括软硬兼修或复合型能力，再写知识、技能、工具/证书和职业素养，最后用一个选中岗位举例。"
                    "输出严格 JSON："
                    "{\"heading\":\"以4.开头的完整小标题，35-60字，必须根据能力画像概括特征\","
                    "\"content\":\"一段正式报告文字，220-320字，必须包含选中岗位、主要技能点、职业素养点、证书或工具要求，并以一个选中岗位为例。不要写来源编号。\","
                    "\"findings\":[{\"type\":\"数据特征\",\"point\":\"中文要点\",\"evidence\":[\"具体数据\"]}],"
                    "\"conclusions\":[{\"claim\":\"结论\",\"evidence\":[\"依据\"],\"risk\":\"\",\"recommendation\":\"\"}]}"
                ),
            },
        ]

    def conclusion_capability_fallback(self, data: dict[str, Any], error: Exception | None = None) -> dict[str, Any]:
        profiles = [item for item in data.get("profiles") or [] if isinstance(item, dict)]
        first = profiles[0] if profiles else {}
        positions = [str(item).strip() for item in data.get("selectedPositions") or [] if str(item).strip()]
        position_text = "、".join(positions[:3]) or "低空相关岗位"
        skills = [str(item.get("name") or "").strip() for item in data.get("topSkillPoints") or [] if isinstance(item, dict) and str(item.get("name") or "").strip()]
        qualities = [str(item.get("name") or "").strip() for item in data.get("topQualityPoints") or [] if isinstance(item, dict) and str(item.get("name") or "").strip()]
        cert = (data.get("certificateTexts") or ["结合岗位方向，优先具备CAAC无人机操控员执照或相关职业技能等级证书。"])[0]
        example_title = str(first.get("positionTitle") or (positions[0] if positions else "典型岗位"))
        heading = "4.岗位能力要求呈现“软硬兼修、术业专攻”的复合型特征"
        content = (
            f"围绕{position_text}等选中岗位，低空产业企业对人才能力的要求呈现知识、技能、素养和证书协同并重的特征。"
            f"技术技能方面，岗位普遍强调{ '、'.join(skills[:5]) or '飞行操作、技术支持、数据采集与处理' }等能力，"
            "既要求从业者能够完成现场任务交付，也要求具备设备调试、数据处理和异常处置能力。"
            f"职业素养方面，企业更关注{ '、'.join(qualities[:4]) or '安全意识、责任意识、团队协作和持续学习' }等表现。"
            f"工具与证书方面，{cert}"
            f"以{example_title}岗位为例，该岗位通常集任务执行、技术支持、安全管理和客户沟通于一体，对从业者的综合素养提出了较高要求。"
        )
        return {
            "heading": heading,
            "content": content,
            "findings": [{"type": "数据特征", "point": f"选中岗位能力要求集中于{ '、'.join(skills[:3]) or '飞行操作、技术支持、数据处理' }。", "evidence": [position_text]}],
            "conclusions": [{"claim": "岗位能力要求呈现技术技能与职业素养并重的复合型特征。", "evidence": [position_text], "risk": "", "recommendation": ""}],
            "fallback": True,
            "fallbackReason": str(error) if error else "",
        }

    def call_conclusion_capability_llm(self, data: dict[str, Any]) -> dict[str, Any]:
        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            raise RuntimeError("missing DEEPSEEK_API_KEY")
        try:
            from deepseek_web_chat import DEFAULT_BASE_URL as DEEPSEEK_BASE_URL
            from deepseek_web_chat import DEFAULT_MODEL as DEEPSEEK_MODEL
            from deepseek_web_chat import call_deepseek_chat
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"deepseek_web_chat import failed: {exc}") from exc
        answer = call_deepseek_chat(
            self.build_conclusion_capability_messages(data),
            base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
            api_key=api_key,
            model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
            timeout=90,
            temperature=0.2,
            attempts=2,
        )
        parsed = _parse_section_analysis_response(str(answer or ""))
        if not parsed.get("content"):
            raise RuntimeError("conclusion capability content is empty")
        if not str(parsed.get("heading") or "").strip().startswith("4."):
            parsed["heading"] = "4." + str(parsed.get("heading") or "岗位能力要求呈现复合型特征").lstrip("1234567890.、 ")
        return parsed

    def get_conclusion_capability_analysis(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> dict[str, Any]:
        data = self.get_conclusion_capability_data(
            raw_region,
            raw_province,
            raw_city,
            raw_district,
            raw_major,
            raw_position_titles,
            raw_position_ids,
            raw_l1_ids,
            raw_l2_ids,
            raw_l3_ids,
        )
        cache_key = hashlib.sha256(("conclusion-capability-v1|" + _stable_json(data.get("selectedPositions", [])) + "|" + _stable_json(data.get("scope", {}))).encode("utf-8")).hexdigest()
        cached = _section_analysis_cache.get(cache_key)
        if cached:
            analysis = {**cached, "cached": True}
        else:
            try:
                analysis = self.call_conclusion_capability_llm(data)
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                analysis = self.conclusion_capability_fallback(data, exc)
            _section_analysis_cache[cache_key] = analysis
        return {
            "section": CONCLUSION_CAPABILITY_SECTION,
            "province": raw_province or None,
            "major": raw_major or None,
            "data": data,
            "heading": analysis["heading"],
            "findings": analysis.get("findings") or [],
            "conclusions": analysis.get("conclusions") or [],
            "content": analysis["content"],
            "sources": analysis.get("sources") or [],
            "cached": bool(analysis.get("cached")),
            "fallback": bool(analysis.get("fallback")),
            "fallbackReason": analysis.get("fallbackReason") or "",
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        }

    def get_regional_job_demand_scope(
        self,
        raw_province: str | None,
        raw_city: str | None = None,
        raw_major: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
        limit: int = 20,
        min_city_rows: int = 3,
        min_total: int = 20,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit or 20), 50))
        major = (raw_major or "").strip()
        scope = normalize_talent_demand_scope(raw_region, raw_province, raw_city, "")
        province = str(scope["province"])
        city = str(scope["city"])
        region = str(scope["region"])
        ignored_location_params: dict[str, str] = {}
        if region and region != "全国" and (raw_province or raw_city):
            if raw_province:
                ignored_location_params["province"] = str(raw_province)
            if raw_city:
                ignored_location_params["city"] = str(raw_city)
            ignored_location_params["reason"] = "regional-job-demand-scope uses region_area as the chart scope; province/city are ignored when a macro region is selected"
        selected_titles = [clean_recruitment_job_name(item) or item for item in split_query_list(raw_position_titles)]
        selected_title_set = {item for item in selected_titles if item}
        position_ids = split_query_ints(raw_position_ids)
        l1_ids = split_query_ints(raw_l1_ids)
        l2_ids = split_query_ints(raw_l2_ids)
        l3_ids = split_query_ints(raw_l3_ids)
        rel_filter = position_relation_filter_sql(position_ids, l1_ids, l2_ids, l3_ids)
        fields_sql = "CONCAT_WS(' ', j.title, j.description, j.job_requirements, j.job_tags)"
        # Regional scope charts should reflect all matched low-altitude jobs in
        # the selected area. Applying the selected major as a keyword filter
        # makes the province/city totals look much smaller than the database
        # scope and was the cause of understated regional counts.
        major_filter = ""

        rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(j.province), ''), '') AS raw_province,
                   COALESCE(NULLIF(TRIM(j.city), ''), '') AS raw_city,
                   COALESCE(NULLIF(TRIM(j.county), ''), '') AS raw_county,
                   COALESCE(NULLIF(TRIM(REPLACE(REPLACE(j.title, CHAR(13), ' '), CHAR(10), ' ')), ''), '') AS title,
                   COUNT(*) AS cnt
            FROM lengjing.ylt_claw_jobs j
            JOIN (
                SELECT job_id, MAX(match_confidence) AS match_score
                FROM lengjing.ylt_claw_job_position_relation
                WHERE {rel_filter}
                GROUP BY job_id
            ) rel ON rel.job_id = j.id
            WHERE j.status = 1 AND j.delete_time = 0
              {major_filter}
            GROUP BY raw_province, raw_city, raw_county, title;
            """
        )

        if not province and city:
            inferred = CITY_TO_PROVINCE.get(city, "") or CITY_TO_PROVINCE.get(format_talent_demand_city_scope(city), "")
            if inferred:
                province = inferred
        region_name, region_provinces = macro_region_for_province(province)
        if not region_provinces and region and region != "全国":
            region_name = region
            region_provinces = MACRO_REGION_PROVINCES.get(region, ())

        scoped_rows = [
            row for row in rows
            if job_row_matches_scope(row, province, "", "", region_provinces if not province else ())
        ]
        province_rows = scoped_rows
        title_counts: dict[str, int] = {}
        for row in scoped_rows:
            title = clean_recruitment_job_name(row.get("title") or "") or TALENT_DEMAND_UNKNOWN_TITLE
            title_counts[title] = title_counts.get(title, 0) + _safe_int(row.get("cnt"))

        if selected_title_set:
            analysis_titles = sorted(selected_title_set)
            title_source = "explicit"
        else:
            title_counts = filter_zero_match_job_counts(title_counts, major)
            analysis_titles = [item["title"] for item in rank_talent_demand_titles_for_major(title_counts, major)[:limit]]
            if not analysis_titles and not major:
                analysis_titles = [item["title"] for item in rank_talent_demand_titles(title_counts)[:limit]]
            title_source = "auto_top"
        analysis_title_set = set(analysis_titles)

        def title_allowed(row: dict[str, str]) -> bool:
            title = clean_recruitment_job_name(row.get("title") or "") or TALENT_DEMAND_UNKNOWN_TITLE
            if not analysis_title_set:
                return True
            if title_source == "auto_top":
                return True
            if title in analysis_title_set:
                return True
            return any(title and selected and (title in selected or selected in title) for selected in analysis_title_set)

        def city_label_for(row: dict[str, str]) -> str:
            raw_city = normalize_talent_demand_city(row.get("raw_city") or "")
            return format_talent_demand_city_scope(raw_city) if raw_city else "未知城市"

        expected_city_labels: list[str] = []
        if province:
            try:
                expected_city_labels = [
                    format_talent_demand_city_scope(item)
                    for item in region_city_options(self.region_db_config(), province, exclude_overseas=True)
                    if format_talent_demand_city_scope(item)
                ]
            except Exception:
                expected_city_labels = [
                    format_talent_demand_city_scope(city_name)
                    for city_name, mapped_province in CITY_TO_PROVINCE.items()
                    if mapped_province == province and format_talent_demand_city_scope(city_name)
                ]
            expected_city_labels = list(dict.fromkeys(expected_city_labels))

        city_counts: dict[str, int] = {}
        city_title_counts: dict[str, dict[str, int]] = {}
        for row in province_rows:
            if not title_allowed(row):
                continue
            label = city_label_for(row)
            count = _safe_int(row.get("cnt"))
            city_counts[label] = city_counts.get(label, 0) + count
            title = clean_recruitment_job_name(row.get("title") or "") or TALENT_DEMAND_UNKNOWN_TITLE
            bucket = city_title_counts.setdefault(label, {})
            bucket[title] = bucket.get(title, 0) + count

        for label in expected_city_labels:
            city_counts.setdefault(label, 0)
            city_title_counts.setdefault(label, {})

        province_total = sum(city_counts.values())
        fallback = ""
        fallback_reason = ""
        rows_out: list[dict[str, Any]]
        if province and province_total > 0:
            rows_out = []
            for rank, (label, count) in enumerate(sorted(city_counts.items(), key=lambda item: (-item[1], item[0])), start=1):
                top_titles = [
                    {"title": title, "count": title_count}
                    for title, title_count in sorted(city_title_counts.get(label, {}).items(), key=lambda item: (-item[1], item[0]))[:5]
                ]
                rows_out.append(
                    {
                        "rank": rank,
                        "city": label,
                        "name": label,
                        "label": label,
                        "demandCount": count,
                        "需求人数": count,
                        "count": count,
                        "percent": round(count * 100 / province_total, 2) if province_total else 0,
                        "topTitles": top_titles,
                    }
                )
            total = province_total
            scope_type = "province-city"
        else:
            fallback = "region"
            fallback_reason = "" if not province and region_provinces else "省内城市岗位样本不足，回退到所属大区省份对比。"
            region_counts: dict[str, int] = {}
            region_title_counts: dict[str, dict[str, int]] = {}
            for row in rows:
                row_province = resolve_talent_demand_row_province(row.get("raw_province", ""), row.get("raw_city", ""))
                if not row_province or row_province not in set(region_provinces):
                    continue
                if not title_allowed(row):
                    continue
                count = _safe_int(row.get("cnt"))
                region_counts[row_province] = region_counts.get(row_province, 0) + count
                title = clean_recruitment_job_name(row.get("title") or "") or TALENT_DEMAND_UNKNOWN_TITLE
                bucket = region_title_counts.setdefault(row_province, {})
                bucket[title] = bucket.get(title, 0) + count
            for province_name in region_provinces:
                region_counts.setdefault(province_name, 0)
                region_title_counts.setdefault(province_name, {})
            total = sum(region_counts.values())
            rows_out = []
            region_order = {province_name: index for index, province_name in enumerate(region_provinces)}
            for rank, (label, count) in enumerate(sorted(region_counts.items(), key=lambda item: (-item[1], region_order.get(item[0], 999), item[0])), start=1):
                top_titles = [
                    {"title": title, "count": title_count}
                    for title, title_count in sorted(region_title_counts.get(label, {}).items(), key=lambda item: (-item[1], item[0]))[:5]
                ]
                rows_out.append(
                    {
                        "rank": rank,
                        "province": label,
                        "name": label,
                        "label": label,
                        "demandCount": count,
                        "需求人数": count,
                        "count": count,
                        "percent": round(count * 100 / total, 2) if total else 0,
                        "topTitles": top_titles,
                    }
                )
            scope_type = "region-province"

        message = ""
        if not rows_out:
            message = "区域范围岗位需求暂无可展示数据：当前省份、专业或重点岗位筛选下没有匹配度大于 0 的招聘样本。"
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {
                "region": region_name or region or None,
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "major": major or None,
                "scopeType": scope_type,
                "regionProvinces": list(region_provinces),
                "ignoredLocationParams": ignored_location_params or None,
            },
            "fallback": fallback,
            "fallbackReason": fallback_reason,
            "message": message,
            "totalDemand": total,
            "total": total,
            "rows": rows_out,
            "chartRows": rows_out,
            "analysisTitles": analysis_titles,
            "titleSource": title_source,
            "source": {
                "database": "lengjing",
                "jobTable": "ylt_claw_jobs",
                "matchTable": "ylt_claw_job_position_relation",
                "scoreField": "match_confidence",
                "scoreFilter": "match_confidence > 0",
                "filter": "status=1 AND delete_time=0 AND match_confidence>0",
                "majorFilter": major or None,
                "majorFilterApplied": False,
                "titleSubsetAppliedToTotals": title_source != "auto_top",
                "scopeNote": "regional demand scope totals use all matched low-altitude jobs; auto top-20 titles are analysis labels only",
                "positionFilter": {
                    "titles": selected_titles,
                    "positionIds": position_ids,
                    "l1Ids": l1_ids,
                    "l2Ids": l2_ids,
                    "l3Ids": l3_ids,
                },
                "pipelineVersion": "matched-jobs-v2",
            },
        }

    def get_conclusion_regional_layout_data(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
    ) -> dict[str, Any]:
        scope = normalize_talent_demand_scope(raw_region, raw_province, raw_city, raw_district)
        region = str(scope.get("region") or "")
        province = str(scope.get("province") or "")
        city = str(scope.get("city") or "")
        district = str(scope.get("district") or "")
        region_provinces = tuple(scope.get("regionProvinces") or ())
        scope_label = str(scope.get("scopeLabel") or "") or "全国"
        major = (raw_major or "").strip()
        rank_region = region if region and region != "全国" else ""

        national_sample = self.get_sample_distribution("", "", "", "")
        scoped_sample = self.get_sample_distribution(province, city, district, rank_region)
        rank_payload = self.get_talent_demand_rank(
            limit=20,
            raw_major="",
            raw_province=province,
            raw_city=city,
            raw_district=district,
            raw_region=rank_region,
            raw_position_titles="",
            raw_position_ids="",
            raw_l1_ids="",
            raw_l2_ids="",
            raw_l3_ids="",
        )
        regional_jobs = [
            {
                "rank": int(item.get("rank") or index + 1),
                "title": str(item.get("title") or "").strip(),
                "count": _safe_int(item.get("count")),
                "categoryL1": str(item.get("positionCategoryL1") or item.get("position_category_l1") or "").strip(),
                "categoryL2": str(item.get("positionCategoryL2") or item.get("position_category_l2") or "").strip(),
            }
            for index, item in enumerate(rank_payload.get("regional") or [])
            if isinstance(item, dict) and str(item.get("title") or "").strip()
        ][:20]
        category_counts: dict[str, int] = {}
        for item in regional_jobs:
            category = item.get("categoryL1") or "未标注分类"
            category_counts[category] = category_counts.get(category, 0) + _safe_int(item.get("count"))
        top_regions = [
            {
                "label": str(item.get("label") or item.get("region") or "").strip(),
                "count": _safe_int(item.get("count")),
                "percent": float(item.get("percent") or 0),
            }
            for item in (national_sample.get("detailRows") or [])[:10]
            if isinstance(item, dict)
        ]
        chain_rows = [
            {
                "layer": str(item.get("layer") or item.get("name") or "").strip(),
                "count": _safe_int(item.get("count")),
                "percent": float(item.get("percent") or 0),
            }
            for item in (scoped_sample.get("chainDistribution") or [])
            if isinstance(item, dict)
        ]
        return {
            "section": CONCLUSION_ANALYSIS_SECTION,
            "topic": "低空经济产业空间布局",
            "scope": {
                "region": region or None,
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "regionProvinces": list(region_provinces),
                "scopeLabel": scope_label,
                "major": major or None,
            },
            "nationalEnterpriseTotal": _safe_int(national_sample.get("enterpriseTotal") or national_sample.get("total")),
            "selectedEnterpriseTotal": _safe_int(scoped_sample.get("enterpriseTotal") or scoped_sample.get("total")),
            "nationalTopRegions": top_regions,
            "scopePath": scoped_sample.get("selectionPathRows") or scoped_sample.get("chartRows") or [],
            "chainDistribution": chain_rows,
            "regionalJobTotal": _safe_int((rank_payload.get("total") or {}).get("regionalJobCount") or rank_payload.get("jobSampleCount")),
            "regionalTop20Jobs": regional_jobs,
            "regionalTop3Jobs": regional_jobs[:3],
            "regionalJobCategoryDistribution": [
                {"category": key, "count": value}
                for key, value in sorted(category_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:8]
            ],
            "source": {
                "enterpriseDatabase": "lengjing",
                "enterpriseTable": "resset_lecocompinduinfo",
                "jobTable": "ylt_claw_jobs",
                "jobMatchTable": "ylt_claw_job_position_relation",
                "rankScope": "current region all matched jobs top20",
            },
        }

    def build_conclusion_regional_layout_messages(self, data: dict[str, Any]) -> list[dict[str, str]]:
        compact = json.dumps(data, ensure_ascii=False, separators=(",", ":"))[:12000]
        scope = data.get("scope") if isinstance(data.get("scope"), dict) else {}
        scope_label = str(scope.get("scopeLabel") or "所选区域")
        return [
            {
                "role": "system",
                "content": (
                    "你是低空经济人才需求调研报告编辑。只输出一个 JSON 对象，不要 Markdown。"
                    "必须严格基于用户提供的结构化数据库结果生成第五章调研结论第一条。"
                    "标题和正文都要根据数据补全，不能编造数据库外的数量、城市、岗位、比例。"
                    "如果结构化数据里的全国头部区域是省份，就必须称为重点省份或重点区域，不得称为城市。"
                    "正文只写产业空间布局和岗位结构结论，不写样本情况说明，不写建议。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"当前选择区域：{scope_label}\n"
                    f"结构化数据：{compact}\n\n"
                    "请仿照以下结构生成，但必须替换为结构化数据里的真实区域、数量、岗位和分类：\n"
                    "标题示例：低空经济产业空间布局呈现“区域集聚、梯度发展”特征，应用服务环节占据主体地位\n"
                    "正文句式示例：从全国样本来看，低空产业相关企业共计X家，空间分布高度集中于以A、B、C为代表的科技创新城市，形成“...”的格局。纵观XX地区，企业招聘需求前20的岗位中，XX类、XX类和XX类岗位占据主导，其中岗位1（X人）、岗位2（X人）和岗位3（X人）位列前三位，充分体现了当前产业以...为主体的业态特征。\n\n"
                    "输出严格 JSON："
                    "{\"heading\":\"以1.开头的完整小标题，35-55字，必须根据数据概括特征\","
                    "\"content\":\"一段正式报告文字，180-260字，必须包含全国企业总数、全国空间集聚判断、当前区域名称、区域招聘需求前20口径、前三岗位及人数、主导岗位分类或产业环节判断。不要出现英文键名，不要写来源编号。\","
                    "\"findings\":[{\"type\":\"数据特征\",\"point\":\"中文要点\",\"evidence\":[\"具体数据\"]}],"
                    "\"conclusions\":[{\"claim\":\"结论\",\"evidence\":[\"依据\"],\"risk\":\"\",\"recommendation\":\"\"}]}"
                ),
            },
        ]

    def conclusion_regional_layout_fallback(self, data: dict[str, Any], error: Exception | None = None) -> dict[str, Any]:
        scope = data.get("scope") if isinstance(data.get("scope"), dict) else {}
        scope_label = str(scope.get("scopeLabel") or "所选区域")
        national_total = _safe_int(data.get("nationalEnterpriseTotal"))
        regional_jobs = [item for item in data.get("regionalTop20Jobs") or [] if isinstance(item, dict)]
        top3 = regional_jobs[:3]
        job_text = "、".join(f"{item.get('title')}（{_safe_int(item.get('count'))}人）" for item in top3) or "暂无有效岗位排名"
        categories = [str(item.get("category") or "").strip() for item in data.get("regionalJobCategoryDistribution") or [] if isinstance(item, dict)]
        category_text = "、".join([item for item in categories if item][:3]) or "应用服务类、作业执行类和市场销售类"
        top_regions = [str(item.get("label") or item.get("city") or "").strip() for item in data.get("nationalTopRegions") or [] if isinstance(item, dict)]
        region_text = "、".join([item for item in top_regions if item][:3]) or "重点城市"
        heading = "1.低空经济产业空间布局呈现“区域集聚、梯度发展”特征，应用服务环节占据主体地位"
        content = (
            f"从全国样本来看，低空产业相关企业共计{national_total:,}家，空间分布主要集中于以{region_text}为代表的重点区域，"
            f"形成“核心城市集聚、区域节点承接”的格局。纵观{scope_label}，企业招聘需求前20的岗位中，{category_text}岗位占据主导，"
            f"其中{job_text}位列前三位，说明当前低空产业用人需求更多集中在培训服务、飞行作业、市场拓展和项目交付等落地环节，"
            "产业发展仍呈现应用牵引、服务先行、制造与研发协同推进的阶段性特征。"
        )
        return {
            "heading": heading,
            "content": content,
            "findings": [{"type": "数据特征", "point": f"{scope_label}岗位前20以{category_text}为主。", "evidence": [job_text]}],
            "conclusions": [{"claim": "低空经济产业空间布局和岗位需求均呈现明显集聚特征。", "evidence": [f"全国企业{national_total:,}家", job_text], "risk": "", "recommendation": ""}],
            "fallback": True,
            "fallbackReason": str(error) if error else "",
        }

    def call_conclusion_regional_layout_llm(self, data: dict[str, Any]) -> dict[str, Any]:
        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            raise RuntimeError("missing DEEPSEEK_API_KEY")
        try:
            from deepseek_web_chat import DEFAULT_BASE_URL as DEEPSEEK_BASE_URL
            from deepseek_web_chat import DEFAULT_MODEL as DEEPSEEK_MODEL
            from deepseek_web_chat import call_deepseek_chat
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"deepseek_web_chat import failed: {exc}") from exc
        answer = call_deepseek_chat(
            self.build_conclusion_regional_layout_messages(data),
            base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
            api_key=api_key,
            model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
            timeout=90,
            temperature=0.2,
            attempts=2,
        )
        parsed = _parse_section_analysis_response(str(answer or ""))
        if not parsed.get("content"):
            raise RuntimeError("conclusion regional layout content is empty")
        if not str(parsed.get("heading") or "").strip().startswith("1."):
            parsed["heading"] = "1." + str(parsed.get("heading") or "低空经济产业空间布局呈现集聚发展特征").lstrip("1234567890.、 ")
        return parsed

    def get_conclusion_regional_layout_analysis(
        self,
        raw_region: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_major: str | None = None,
    ) -> dict[str, Any]:
        data = self.get_conclusion_regional_layout_data(raw_region, raw_province, raw_city, raw_district, raw_major)
        cache_key = hashlib.sha256(("conclusion-regional-layout-v2|" + _stable_json(data.get("scope", {})) + "|" + str(data.get("regionalJobTotal") or 0)).encode("utf-8")).hexdigest()
        cached = _section_analysis_cache.get(cache_key)
        if cached:
            analysis = {**cached, "cached": True}
        else:
            try:
                analysis = self.call_conclusion_regional_layout_llm(data)
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                analysis = self.conclusion_regional_layout_fallback(data, exc)
            _section_analysis_cache[cache_key] = analysis
        return {
            "section": CONCLUSION_ANALYSIS_SECTION,
            "province": raw_province or None,
            "major": raw_major or None,
            "data": data,
            "heading": analysis["heading"],
            "findings": analysis.get("findings") or [],
            "conclusions": analysis.get("conclusions") or [],
            "content": analysis["content"],
            "sources": analysis.get("sources") or [],
            "cached": bool(analysis.get("cached")),
            "fallback": bool(analysis.get("fallback")),
            "fallbackReason": analysis.get("fallbackReason") or "",
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        }

    def get_section_curriculum(self, raw_province: str | None, raw_major: str | None) -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        if province == "全国":
            province = ""
        major = (raw_major or "").strip()
        major_filter = f" AND title = {mysql_string_literal(major)}" if major else ""
        standard_rows = self.run_lengjing_query(
            f"""
            SELECT title, HEX(curriculum_plan_json) AS curriculum_hex
            FROM lengjing.ylt_claw_major
            WHERE delete_time = 0
              AND curriculum_plan_json IS NOT NULL
              AND TRIM(curriculum_plan_json) <> ''
              {major_filter}
            ORDER BY title;
            """
        )
        module_terms: dict[str, set[str]] = {"基础": set(), "核心": set(), "拓展": set(), "未分组": set()}
        standard_courses: list[dict[str, Any]] = []
        for row in standard_rows:
            payload_text = decode_mysql_hex_utf8(row.get("curriculum_hex", ""))
            try:
                payload = json.loads(payload_text)
            except json.JSONDecodeError:
                continue
            for title, content in section_collect_texts(payload):
                module = section_course_module(title)
                terms = section_course_terms(content)
                if not terms:
                    continue
                module_terms.setdefault(module, set()).update(terms)
                standard_courses.append(
                    {
                        "major": row.get("title") or "",
                        "module": module,
                        "sectionTitle": title,
                        "courses": terms,
                    }
                )

        detail_major_filter = f" AND sm.major_name = {mysql_string_literal(major)}" if major else ""
        detail_province_filter = f" AND s.province = {mysql_string_literal(province)}" if province else ""
        school_course_rows = self.run_lengjing_query(
            f"""
            SELECT s.title AS school, s.province, s.city, sm.major_name, sm.courses, sm.data_year
            FROM lengjing.ylt_claw_school_major sm
            LEFT JOIN lengjing.ylt_claw_school s ON s.id = sm.school_id
            WHERE sm.courses IS NOT NULL
              AND TRIM(sm.courses) <> ''
              {detail_province_filter}
              {detail_major_filter};
            """
        )
        course_counts: dict[str, int] = {}
        for row in school_course_rows:
            for term in section_course_terms(row.get("courses") or ""):
                course_counts[term] = course_counts.get(term, 0) + 1

        school_course_total = len(school_course_rows)
        frontier = []
        for label, keywords in SECTION_FRONTIER_COURSES:
            count = sum(
                1
                for row in school_course_rows
                if any(keyword.lower() in (row.get("courses") or "").lower() for keyword in keywords)
            )
            frontier.append(
                {
                    "name": label,
                    "count": count if school_course_total else None,
                    "coveragePercent": round(count * 100 / school_course_total, 2) if school_course_total else None,
                    "keywords": list(keywords),
                }
            )

        module_distribution = [
            {"module": module, "courseCount": len(courses), "courses": sorted(courses)}
            for module, courses in module_terms.items()
            if courses
        ]
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "filter": {"province": province or None, "major": major or None},
            "source": {
                "standardTable": "ylt_claw_major.curriculum_plan_json",
                "schoolCourseTable": "ylt_claw_school_major.courses",
                "note": "国家标准课程来自专业标准 JSON；院校课程词频只统计有 courses 文本的院校专业详情。",
            },
            "standardMajorCount": len(standard_rows),
            "schoolCourseSampleCount": school_course_total,
            "moduleDistribution": module_distribution,
            "standardCourses": standard_courses,
            "topCourses": [
                {"name": name, "count": count, "coveragePercent": round(count * 100 / school_course_total, 2) if school_course_total else None}
                for name, count in sorted(course_counts.items(), key=lambda item: (-item[1], item[0]))[:20]
            ],
            "frontierCourseCoverage": frontier,
            "samples": [
                {
                    "school": row.get("school") or "",
                    "province": row.get("province") or "",
                    "city": row.get("city") or "",
                    "major": row.get("major_name") or "",
                    "courses": section_sample_limit(row.get("courses"), 600),
                    "dataYear": section_null_if_blank(row.get("data_year")),
                }
                for row in sorted(school_course_rows, key=lambda item: len(item.get("courses") or ""), reverse=True)[:30]
            ],
        }

    def get_section_industry_coop(self, raw_province: str | None) -> dict[str, Any]:
        raw = (raw_province or "").strip()
        province = PROVINCE_SHORT_TO_FULL.get(raw, raw)
        if province == "全国":
            province = ""
        province_filter = ""
        finance_location_filter = ""
        if province:
            aliases = {province}
            aliases.update(alias for alias, full in PROVINCE_SHORT_TO_FULL.items() if full == province)
            province_literals = ", ".join(mysql_string_literal(alias) for alias in sorted(aliases))
            province_filter = f" AND ProvNm IN ({province_literals})"
            finance_location_filter = " AND (" + " OR ".join(
                f"Location LIKE {mysql_string_literal(alias + '%')}" for alias in sorted(aliases)
            ) + ")"

        where_clause = f"WHERE {SECTION_UAV_BUS_SCOPE_RULE}{province_filter}"
        total_rows = self.run_lengjing_query(
            f"SELECT COUNT(*) AS total FROM lengjing.resset_lecocompinduinfo {where_clause};"
        )
        total = _safe_int((total_rows[0] if total_rows else {}).get("total"))
        layer_rows = self.run_lengjing_query(
            f"""
            SELECT '上游' AS layer, SUM(CASE WHEN Chain LIKE '%上游%' THEN 1 ELSE 0 END) AS count FROM lengjing.resset_lecocompinduinfo {where_clause}
            UNION ALL
            SELECT '中游' AS layer, SUM(CASE WHEN Chain LIKE '%中游%' THEN 1 ELSE 0 END) AS count FROM lengjing.resset_lecocompinduinfo {where_clause}
            UNION ALL
            SELECT '下游' AS layer, SUM(CASE WHEN Chain LIKE '%下游%' THEN 1 ELSE 0 END) AS count FROM lengjing.resset_lecocompinduinfo {where_clause}
            UNION ALL
            SELECT '未标注' AS layer, SUM(CASE WHEN Chain IS NULL OR TRIM(Chain) = '' THEN 1 ELSE 0 END) AS count FROM lengjing.resset_lecocompinduinfo {where_clause};
            """
        )
        city_rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(CityNm), ''), '未知') AS city, COUNT(*) AS count
            FROM lengjing.resset_lecocompinduinfo
            {where_clause}
            GROUP BY city
            ORDER BY count DESC, city ASC
            LIMIT 10;
            """
        )
        representative_rows = self.run_lengjing_query(
            f"""
            SELECT FullNmEnter AS name, Location AS location, Industry AS industry, InvAmount, Unit3, Yr
            FROM lengjing.resset_lecoinvfina
            WHERE BusScop REGEXP '无人机|UAV|低空|通用航空|航空器|飞行器|飞控|植保飞防|无人驾驶航空器'
              {finance_location_filter}
            ORDER BY COALESCE(Yr, 0) DESC, FullNmEnter ASC
            LIMIT 8;
            """
        )
        layer_total = sum(_safe_int(row.get("count")) for row in layer_rows)
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "filter": {"province": province or None},
            "source": {
                "enterpriseTable": "resset_lecocompinduinfo",
                "financeTable": "resset_lecoinvfina",
                "enterpriseRule": SECTION_UAV_BUS_SCOPE_RULE,
                "countingNote": "产业链层级按 Chain 中上游/中游/下游标签分别计数，可能大于企业物理记录数。",
            },
            "enterpriseTotal": total,
            "chainDistribution": [
                {
                    "layer": row.get("layer") or "",
                    "count": _safe_int(row.get("count")),
                    "percent": round(_safe_int(row.get("count")) * 100 / layer_total, 2) if layer_total else 0,
                }
                for row in layer_rows
            ],
            "topCities": [
                {
                    "city": row.get("city") or "未知",
                    "count": _safe_int(row.get("count")),
                    "percent": round(_safe_int(row.get("count")) * 100 / total, 2) if total else 0,
                }
                for row in city_rows
            ],
            "representativeEnterprises": [
                {
                    "name": row.get("name") or "",
                    "location": row.get("location") or "",
                    "industry": row.get("industry") or "",
                    "investment": section_amount_display(row.get("InvAmount"), row.get("Unit3")),
                    "year": int(row.get("Yr") or 0) if str(row.get("Yr") or "").isdigit() else None,
                }
                for row in representative_rows
            ],
        }

    def get_section_certificate(self, raw_major: str | None) -> dict[str, Any]:
        major = (raw_major or "").strip()
        major_filter = f" AND title = {mysql_string_literal(major)}" if major else ""
        credential_rows = self.run_lengjing_query(
            f"""
            SELECT title, credential
            FROM lengjing.ylt_claw_major
            WHERE delete_time = 0
              AND credential IS NOT NULL
              AND TRIM(credential) <> ''
              {major_filter}
            ORDER BY title;
            """
        )
        fields_sql = "CONCAT_WS(' ', title, description, job_requirements, job_tags)"
        keyword_filter = section_job_keyword_where(major, fields_sql)
        cert_selects = []
        for index, (_label, keywords) in enumerate(SECTION_CERTIFICATE_KEYWORDS):
            clauses = [f"{fields_sql} LIKE {mysql_string_literal('%' + keyword + '%')}" for keyword in keywords]
            cert_selects.append(f"SUM(CASE WHEN {' OR '.join(clauses)} THEN 1 ELSE 0 END) AS c{index}")
        count_rows = self.run_lengjing_query(
            f"""
            SELECT COUNT(*) AS total,
                   {', '.join(cert_selects)}
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0 AND source = 'boss'
              {keyword_filter};
            """
        )
        row = count_rows[0] if count_rows else {}
        total = _safe_int(row.get("total"))
        try:
            metric_rows = self.run_lengjing_query(
                """
                SELECT metric_value, updated_at
                FROM lengjing.ylt_recruitment_painpoint
                WHERE metric_key = 'certificate_requirement'
                LIMIT 1;
                """
            )
        except RuntimeError:
            metric_rows = []
        aggregate_metric: dict[str, Any] | None = None
        if metric_rows:
            try:
                aggregate_metric = json.loads(metric_rows[0].get("metric_value") or "{}")
            except json.JSONDecodeError:
                aggregate_metric = None
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "filter": {
                "major": major or None,
                "jobMatchKeywords": section_major_job_keywords(major),
                "jobSource": "boss",
            },
            "source": {
                "standardTable": "ylt_claw_major.credential",
                "jobTable": "ylt_claw_jobs.description/job_requirements/job_tags",
                "aggregateTable": "ylt_recruitment_painpoint.metric_key=certificate_requirement",
                "note": "专业相关岗位按专业名称和方向关键词匹配；无专业参数时统计全部 BOSS 岗位。",
            },
            "jobSampleCount": total,
            "standardCredentials": [
                {"major": row.get("title") or "", "credential": row.get("credential") or ""}
                for row in credential_rows
            ],
            "certificateRequirements": [
                {
                    "name": label,
                    "count": _safe_int(row.get(f"c{index}")),
                    "percent": round(_safe_int(row.get(f"c{index}")) * 100 / total, 2) if total else 0,
                    "keywords": list(keywords),
                }
                for index, (label, keywords) in enumerate(SECTION_CERTIFICATE_KEYWORDS)
            ],
            "aggregateMetric": aggregate_metric,
            "aggregateUpdatedAt": metric_rows[0].get("updated_at") if metric_rows else None,
        }

    def get_section_practice(self, raw_province: str | None, raw_major: str | None) -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        if province == "全国":
            province = ""
        major = (raw_major or "").strip()
        filters = ["sm.training_conditions IS NOT NULL", "TRIM(sm.training_conditions) <> ''"]
        if province:
            filters.append(f"s.province = {mysql_string_literal(province)}")
        if major:
            filters.append(f"sm.major_name = {mysql_string_literal(major)}")
        where_clause = " AND ".join(filters)
        rows = self.run_lengjing_query(
            f"""
            SELECT s.title AS school, s.province, s.city, sm.major_name,
                   sm.training_conditions, sm.has_industry_college, sm.has_apprenticeship, sm.data_year
            FROM lengjing.ylt_claw_school_major sm
            LEFT JOIN lengjing.ylt_claw_school s ON s.id = sm.school_id
            WHERE {where_clause}
            ORDER BY s.province, s.city, s.title
            LIMIT 30;
            """
        )
        total_rows = self.run_lengjing_query(
            f"""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN sm.training_conditions REGEXP '实训|基地|实验室|飞行|模拟|设备|机房|校内|校外' THEN 1 ELSE 0 END) AS facility_rows,
                   SUM(CASE WHEN sm.training_conditions REGEXP '企业|校企|合作|产业学院|订单|学徒' THEN 1 ELSE 0 END) AS coop_rows
            FROM lengjing.ylt_claw_school_major sm
            LEFT JOIN lengjing.ylt_claw_school s ON s.id = sm.school_id
            WHERE {where_clause};
            """
        )
        summary = total_rows[0] if total_rows else {}
        sample_count = _safe_int(summary.get("total"))
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "filter": {"province": province or None, "major": major or None},
            "source": {
                "table": "ylt_claw_school_major.training_conditions",
                "note": "院校实践教学数据覆盖有限；没有结构化经费、设备台套数时返回文本样本和 null。",
            },
            "sampleCount": sample_count,
            "facilityMentionCount": _safe_int(summary.get("facility_rows")),
            "coopMentionCount": _safe_int(summary.get("coop_rows")),
            "trainingFundAvg": None,
            "equipmentCount": None,
            "samples": [
                {
                    "school": row.get("school") or "",
                    "province": row.get("province") or "",
                    "city": row.get("city") or "",
                    "major": row.get("major_name") or "",
                    "trainingConditions": section_sample_limit(row.get("training_conditions")),
                    "hasIndustryCollege": section_null_if_blank(row.get("has_industry_college")),
                    "hasApprenticeship": section_null_if_blank(row.get("has_apprenticeship")),
                    "dataYear": section_null_if_blank(row.get("data_year")),
                }
                for row in rows
            ],
        }

    def get_section_faculty(self, raw_province: str | None, raw_major: str | None) -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        if province == "全国":
            province = ""
        major = (raw_major or "").strip()
        filters = [
            "("
            "COALESCE(NULLIF(TRIM(sm.full_time_teachers), ''), '') <> '' OR "
            "COALESCE(NULLIF(TRIM(sm.senior_title_count), ''), '') <> '' OR "
            "COALESCE(NULLIF(TRIM(sm.double_qualified_ratio), ''), '') <> '' OR "
            "COALESCE(NULLIF(TRIM(sm.enterprise_part_time_count), ''), '') <> '' OR "
            "COALESCE(NULLIF(TRIM(sm.leading_talent), ''), '') <> ''"
            ")"
        ]
        if province:
            filters.append(f"s.province = {mysql_string_literal(province)}")
        if major:
            filters.append(f"sm.major_name = {mysql_string_literal(major)}")
        where_clause = " AND ".join(filters)
        rows = self.run_lengjing_query(
            f"""
            SELECT s.title AS school, s.province, s.city, sm.major_name,
                   sm.full_time_teachers, sm.senior_title_count, sm.double_qualified_ratio,
                   sm.enterprise_part_time_count, sm.leading_talent,
                   sm.has_teaching_innovation_team, sm.teaching_competition_awards, sm.data_year
            FROM lengjing.ylt_claw_school_major sm
            LEFT JOIN lengjing.ylt_claw_school s ON s.id = sm.school_id
            WHERE {where_clause}
            ORDER BY s.province, s.city, s.title
            LIMIT 30;
            """
        )
        total_rows = self.run_lengjing_query(
            f"""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN COALESCE(NULLIF(TRIM(sm.full_time_teachers), ''), '') <> '' THEN 1 ELSE 0 END) AS full_time_rows,
                   SUM(CASE WHEN COALESCE(NULLIF(TRIM(sm.senior_title_count), ''), '') <> '' THEN 1 ELSE 0 END) AS senior_rows,
                   SUM(CASE WHEN COALESCE(NULLIF(TRIM(sm.double_qualified_ratio), ''), '') <> '' THEN 1 ELSE 0 END) AS double_rows,
                   SUM(CASE WHEN COALESCE(NULLIF(TRIM(sm.enterprise_part_time_count), ''), '') <> '' THEN 1 ELSE 0 END) AS enterprise_rows
            FROM lengjing.ylt_claw_school_major sm
            LEFT JOIN lengjing.ylt_claw_school s ON s.id = sm.school_id
            WHERE {where_clause};
            """
        )
        summary = total_rows[0] if total_rows else {}
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "filter": {"province": province or None, "major": major or None},
            "source": {
                "table": "ylt_claw_school_major",
                "fields": ["full_time_teachers", "senior_title_count", "double_qualified_ratio", "enterprise_part_time_count"],
                "note": "师资数据多为文本字段，覆盖有限；无法稳定计算生师比和均值时返回 null。",
            },
            "sampleCount": _safe_int(summary.get("total")),
            "fieldCoverage": {
                "fullTimeTeachersRows": _safe_int(summary.get("full_time_rows")),
                "seniorTitleRows": _safe_int(summary.get("senior_rows")),
                "doubleQualifiedRows": _safe_int(summary.get("double_rows")),
                "enterprisePartTimeRows": _safe_int(summary.get("enterprise_rows")),
            },
            "studentTeacherRatio": None,
            "doubleQualifiedAvg": None,
            "samples": [
                {
                    "school": row.get("school") or "",
                    "province": row.get("province") or "",
                    "city": row.get("city") or "",
                    "major": row.get("major_name") or "",
                    "fullTimeTeachers": section_null_if_blank(row.get("full_time_teachers")),
                    "seniorTitleCount": section_null_if_blank(row.get("senior_title_count")),
                    "doubleQualifiedRatio": section_null_if_blank(row.get("double_qualified_ratio")),
                    "enterprisePartTimeCount": section_null_if_blank(row.get("enterprise_part_time_count")),
                    "leadingTalent": section_sample_limit(row.get("leading_talent"), 240),
                    "hasTeachingInnovationTeam": section_null_if_blank(row.get("has_teaching_innovation_team")),
                    "teachingCompetitionAwards": section_sample_limit(row.get("teaching_competition_awards"), 240),
                    "dataYear": section_null_if_blank(row.get("data_year")),
                }
                for row in rows
            ],
        }

    def get_section_direction(self, raw_province: str | None, raw_major: str | None) -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        if province == "全国":
            province = ""
        major = (raw_major or "").strip()
        rank_payload = self.get_talent_demand_rank(province, None, limit=8, raw_major=major)
        school_map = self.get_school_major_map(raw_major_id=None, raw_school_level=None)
        school_count = _safe_int(school_map.get("national_total") or school_map.get("nationalTotal"))
        if province:
            for item in school_map.get("provinces", []):
                if item.get("province") == province:
                    school_count = _safe_int(item.get("total"))
                    break
        regional_total = _safe_int((rank_payload.get("total") or {}).get("regionalJobCount"))
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "filter": {"province": province or None, "major": major or None},
            "schoolSupply": {"schoolCount": school_count},
            "industryDemand": {
                "jobCount": regional_total,
                "topTitles": rank_payload.get("regional", []),
                "jobMatchKeywords": (rank_payload.get("scope") or {}).get("jobMatchKeywords", []),
            },
            "source": {"jobApi": "/api/talent-demand-rank", "schoolApi": "/api/school-major-map"},
        }

    def with_uav_school_detail_evidence(
        self,
        data: dict[str, Any],
        raw_province: str | None,
        raw_major: str | None,
    ) -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        major = re.sub(r"\s+", "", (raw_major or "").strip())
        if not province or major != UAV_APPLICATION_MAJOR_TITLE:
            return data
        details = self.get_uav_province_school_details(province, UAV_SCHOOL_DETAIL_LIMIT)
        return {
            **data,
            "schoolDetails": details["rows"],
            "schoolDetailSchoolIds": [row["schoolId"] for row in details["rows"]],
            "schoolDetailTotal": details["total"],
            "schoolDetailLimit": details["limit"],
            "schoolDetailSource": details["source"],
        }

    def get_section_data(self, section: int, province: str | None, major: str | None) -> dict[str, Any]:
        if section == 1:
            data = self.get_section_direction(province, major)
        elif section == 2:
            data = self.get_section_curriculum(province, major)
        elif section == 3:
            data = self.get_section_practice(province, major)
        elif section == 4:
            data = self.get_section_industry_coop(province)
        elif section == 5:
            data = self.get_section_certificate(major)
        elif section == 6:
            data = self.get_section_faculty(province, major)
        else:
            raise ValueError("section must be 1-6")
        return self.with_uav_school_detail_evidence(data, province, major)

    def build_section_analysis_prompt(self, section: int, province: str | None, major: str | None, data: dict[str, Any]) -> str:
        titles = {
            1: "专业方向",
            2: "课程体系",
            3: "实践教学",
            4: "校企合作",
            5: "证书体系",
            6: "师资队伍",
        }
        evidence = _section_analysis_input(section, province, major, data)
        compact = json.dumps(evidence, ensure_ascii=False, separators=(",", ":"))[:14000]
        return (
            f"你是职业教育与低空经济人才需求分析专家。请围绕省域报告第{section}段“{titles.get(section, '')}”做三步式数据驱动分析。\n"
            "第一步: 先阅读输入中的 schoolDetails 院校详情、metrics 统计指标，以及 headSamples/tailSamples 原文或样本字段，识别数据覆盖是否充分。\n"
            "第二步: 先提炼结构化 findings，不直接泛泛写报告。findings 要指出统计特征、头尾样本差异、内容同质化、空泛表述、数据缺失或能力覆盖短板。\n"
            "第三步: 基于 findings 匹配 2-4 条确定 conclusions；每条结论都要带 evidence，引用输入中的具体数字、学校/岗位/课程/证书/字段原文摘要，不能脱离数据编造。\n"
            "硬约束: 只能使用输入数据中的事实和数字；没有的指标不得补充；数据少时必须写“数据不足”或“现有样本有限”；不要编造政策、投入金额、面积、设备数量、就业率、薪酬、师生比、证书通过率。\n"
            "字段名约束: findings、conclusions、content 中的中文叙述禁止出现任何英文 JSON 字段名或 key，例如 metrics、headSamples、tailSamples、standardMajorCount、schoolCourseSampleCount、moduleDistribution、topCourses、coveragePercent、count、availableSampleCount、sampleCount、facilityMentionCount、coopMentionCount、enterpriseTotal、chainDistribution、topCities、jobSampleCount、certificateRequirements、fieldCoverage 等；必须改写为中文指标名，如统计指标、头部样本、尾部样本、标准专业数、院校课程样本数、模块分布、重点课程、覆盖率、样本数、可用样本数、实训设施提及数、校企合作提及数、企业总数、产业链分布、重点城市、岗位样本数、证书要求、字段覆盖情况。\n"
            "标题要求: heading 是一句12-30字的结论式小标题，只给结论，不带“1.”“一、”等序号或段落编号，必须由输入数据支撑，并与 conclusions 和 content 自洽；不能套用预设结论。只有数据确实显示明显分化时才可写“差距悬殊”或“马太效应”，数据普遍薄弱就写普遍薄弱，数据不足就写中性判断，如“实践教学条件样本有限，暂难定论”。heading 也禁止出现英文 JSON 字段名。\n"
            "JSON 合法性要求: 输出必须能被 Python json.loads 直接解析。heading 和 content 字符串内部如需引号，一律使用中文引号或不用引号，绝对不要写未转义的英文双引号；字符串内部不要写裸换行，必须使用 \\n；不要输出控制字符、尾随逗号或 JSON 外说明文字。\n"
            "输出必须是一个 JSON 对象，不要 Markdown，不要代码块。JSON 结构为: "
            "{\"heading\":\"\","
            "\"findings\":[{\"type\":\"\",\"point\":\"\",\"evidence\":[\"\"]}],"
            "\"conclusions\":[{\"claim\":\"\",\"evidence\":[\"\"],\"risk\":\"\",\"recommendation\":\"\"}],"
            "\"content\":\"2-3个自然段的正式报告文字，必须用具体数据或原文样本论证结论\"}。\n"
            f"输入证据包: {compact}"
        )

    def section_analysis_title(self, section: int) -> str:
        return {
            1: "专业方向",
            2: "课程体系",
            3: "实践教学",
            4: "校企合作",
            5: "证书体系",
            6: "师资队伍",
        }.get(section, "省域专业建设")

    def section_analysis_search_queries(self, section: int, province: str, major: str, data: dict[str, Any]) -> list[str]:
        title = self.section_analysis_title(section)
        province_label = province or "全国"
        major_label = major or "无人机应用技术"
        samples: list[str] = []
        for key in ("samples", "headSamples", "representativeEnterprises"):
            value = data.get(key)
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        name = str(item.get("school") or item.get("name") or item.get("title") or "").strip()
                        if name and name not in samples:
                            samples.append(name)
                    if len(samples) >= 4:
                        break
            if len(samples) >= 4:
                break
        school_query = " ".join(samples[:3])
        topic_terms = {
            1: "专业方向 岗位需求 产业需求 人才培养定位",
            2: "课程体系 人才培养方案 核心课程 课程标准",
            3: "实践教学 实训基地 无人机实训室 技能竞赛",
            4: "校企合作 产教融合 产业学院 订单培养 市域产教联合体",
            5: "证书体系 职业技能等级证书 CAAC 无人机驾驶员 职业资格",
            6: "师资队伍 双师型教师 教学团队 企业导师 教师能力",
        }.get(section, title)
        queries = [
            f"{province_label} {major_label} {title} {topic_terms}",
            f"{province_label} 职业院校 {major_label} {topic_terms}",
            f"{school_query} {major_label} {topic_terms}" if school_query else f"{province_label} {major_label} 专业建设 {topic_terms}",
        ]
        return [query for query in queries if query.strip()]

    def section_analysis_source_allowed(self, source: Any, province: str, major: str, section: int, data: dict[str, Any]) -> bool:
        url = str(getattr(source, "url", "") or "")
        title = str(getattr(source, "title", "") or "")
        text = str(getattr(source, "text", "") or "")
        lowered_url = url.lower()
        combined = f"{title}\n{url}\n{text[:2600]}"
        if lowered_url.endswith(".pdf") or ".pdf" in lowered_url:
            return False
        if any(host in lowered_url for host in ("zhihu.com", "baike.baidu.com", "sohu.com", "m.163.com", "stock", "guba")):
            return False
        province_short = province
        for suffix in ("壮族自治区", "回族自治区", "维吾尔自治区", "自治区", "省", "市"):
            if province_short.endswith(suffix):
                province_short = province_short[: -len(suffix)]
                break
        region_terms = [term for term in (province, province_short) if term]
        if section != 5 and region_terms and not any(term in combined for term in region_terms):
            return False
        if major and major != "全专业" and major not in combined and not re.search(r"无人机|低空|航空器|飞行器|通用航空", combined):
            return False
        topic_terms = {
            1: r"专业方向|岗位|人才培养|培养定位|产业需求|专业建设",
            2: r"课程|人才培养方案|课程体系|教学标准|核心课程",
            3: r"实训|实践|基地|实验室|技能竞赛|赛项",
            4: r"校企|产教|产业学院|联合体|订单|学徒|企业合作",
            5: r"证书|CAAC|执照|职业技能|职业资格|无人机驾驶员",
            6: r"师资|教师|双师|教学团队|企业导师|教师能力",
        }.get(section, r"专业|院校|人才培养|课程|实训|产教")
        return bool(re.search(topic_terms, combined))

    def build_section_analysis_web_messages(
        self,
        section: int,
        province: str,
        major: str,
        data: dict[str, Any],
        sources_block: str,
    ) -> list[dict[str, str]]:
        title = self.section_analysis_title(section)
        evidence = _section_analysis_input(section, province, major, data)
        compact = json.dumps(evidence, ensure_ascii=False, separators=(",", ":"))[:12000]
        return [
            {
                "role": "system",
                "content": (
                    "你是职业教育与低空经济人才需求分析专家。只输出一个 JSON 对象，不要 Markdown。"
                    "必须综合本地结构化数据和联网资料，生成省域报告正文。"
                    "本地结构化数据中的数量、地区、样本字段优先级最高；联网资料用于补充政策、院校案例、行业趋势和专业建设判断。"
                    "不得编造投入金额、设备数量、获奖、称号、证书通过率、就业率等未被资料支撑的信息。"
                    "正文约620-760个中文字符，2-3个自然段，语气正式，不能只写摘要；超过820字视为不合格。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"分析题材：{section}. {title}\n"
                    f"地区：{province or '全国'}\n"
                    f"专业：{major or '所选专业'}\n\n"
                    f"本地结构化证据：{compact}\n\n"
                    f"联网资料：\n{sources_block}\n\n"
                    "请输出严格 JSON："
                    "{\"heading\":\"12-30字结论式小标题，不带序号\","
                    "\"findings\":[{\"type\":\"数据特征/问题/机会\",\"point\":\"中文要点\",\"evidence\":[\"具体数据或资料依据\"]}],"
                    "\"conclusions\":[{\"claim\":\"结论\",\"evidence\":[\"依据\"],\"risk\":\"风险或局限\",\"recommendation\":\"建议\"}],"
                    "\"content\":\"约620-760个中文字符的正式报告正文，分2-3个自然段，围绕该题材展开分析，必须引用本地结构化数据中的关键指标，并结合联网资料给出判断和建设建议。正文不要出现英文键名，不要写来源编号；不要超过820字。\"}。"
                ),
            },
        ]

    def call_section_analysis_web_llm(self, section: int, province: str, major: str, data: dict[str, Any]) -> dict[str, Any]:
        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            raise RuntimeError("missing DEEPSEEK_API_KEY")
        try:
            from deepseek_web_chat import DEFAULT_BASE_URL as DEEPSEEK_BASE_URL
            from deepseek_web_chat import DEFAULT_MODEL as DEEPSEEK_MODEL
            from deepseek_web_chat import DEFAULT_SEARXNG_URL
            from deepseek_web_chat import call_deepseek_chat
            from deepseek_web_chat import collect_web_sources
            from deepseek_web_chat import format_sources_block
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"deepseek_web_chat import failed: {exc}") from exc
        raw_sources = collect_web_sources(
            self.section_analysis_search_queries(section, province, major, data),
            search_backend=os.getenv("DEEPSEEK_SEARCH_BACKEND", "searxng"),
            searxng_url=os.getenv("SEARXNG_URL", DEFAULT_SEARXNG_URL),
            timeout=18,
            results_per_query=8,
            max_sources=18,
            per_source_chars=3000,
            fetch_workers=8,
            verbose=False,
        )
        filtered_sources = [
            source for source in raw_sources
            if self.section_analysis_source_allowed(source, province, major, section, data)
        ]
        filtered_sources = self.dedupe_industry_scale_sources(filtered_sources)[:8]
        if not filtered_sources:
            raise RuntimeError("section web search returned no accepted sources")
        answer = call_deepseek_chat(
            self.build_section_analysis_web_messages(
                section,
                province,
                major,
                data,
                format_sources_block(filtered_sources),
            ),
            base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
            api_key=api_key,
            model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
            timeout=140,
            temperature=0.25,
        )
        parsed = _parse_section_analysis_response(str(answer or ""))
        if not parsed["content"]:
            raise RuntimeError("section analysis content is empty")
        content_length = len(str(parsed.get("content") or ""))
        if content_length < 600 or content_length > 850:
            try:
                evidence = _section_analysis_input(section, province, major, data)
                rewrite_answer = call_deepseek_chat(
                    [
                        {
                            "role": "system",
                            "content": (
                                "你是职业教育报告编辑。只输出一个 JSON 对象，不要 Markdown。"
                                "在不新增事实、不删除关键数据、不改变结论的前提下，把正文改写到650-760个中文字符。"
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"题材：{section}. {self.section_analysis_title(section)}\n"
                                f"地区：{province or '全国'}\n专业：{major or '所选专业'}\n"
                                f"结构化证据：{json.dumps(evidence, ensure_ascii=False, separators=(',', ':'))[:9000]}\n"
                                f"当前分析JSON：{json.dumps(parsed, ensure_ascii=False, separators=(',', ':'))[:9000]}\n"
                                "请输出同样结构的 JSON：heading、findings、conclusions 保持含义稳定，content 改写为650-760个中文字符，2-3段。"
                            ),
                        },
                    ],
                    base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
                    api_key=api_key,
                    model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
                    timeout=90,
                    temperature=0.2,
                    attempts=2,
                )
                rewritten = _parse_section_analysis_response(str(rewrite_answer or ""))
                rewritten_length = len(str(rewritten.get("content") or ""))
                if 600 <= rewritten_length <= 850:
                    parsed = rewritten
            except Exception:
                traceback.print_exc()
        parsed["sources"] = self.industry_scale_sources_payload(filtered_sources)
        return parsed

    def get_section_analysis(self, section: int, province: str | None, major: str | None) -> dict[str, Any]:
        data = self.get_section_data(section, province, major)
        normalized_province = PROVINCE_SHORT_TO_FULL.get((province or "").strip(), (province or "").strip())
        if normalized_province == "全国":
            normalized_province = ""
        normalized_major = (major or "").strip()
        prompt_pack = {
            "section": section,
            "province": normalized_province or "",
            "major": normalized_major or "",
            "data": data,
            "prompt": self.build_section_analysis_prompt(section, normalized_province, normalized_major, data),
        }
        cache_key = _section_analysis_cache_key(section, normalized_province, normalized_major)
        cached = _section_analysis_cache.get(cache_key)
        if cached:
            analysis = {**cached, "cached": True}
        else:
            try:
                analysis = self.call_section_analysis_web_llm(section, normalized_province, normalized_major, data)
            except Exception as exc:  # noqa: BLE001 - local fallback keeps the report usable.
                traceback.print_exc()
                analysis = _section_analysis_fallback(prompt_pack, exc)
            _section_analysis_cache[cache_key] = analysis
        return {
            "section": section,
            "province": province or None,
            "major": major or None,
            "data": data,
            "heading": analysis["heading"],
            "findings": analysis["findings"],
            "conclusions": analysis["conclusions"],
            "content": analysis["content"],
            "sources": analysis.get("sources") or [],
            "cached": bool(analysis.get("cached")),
            "fallback": bool(analysis.get("fallback")),
            "fallbackReason": analysis.get("fallbackReason") or "",
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        }

    def get_school_major_map(self, raw_major_id: str | int | None = None, raw_school_level: str | None = None) -> dict[str, Any]:
        grade_by_school_level = {
            "中等职业学校": "4",
            "职业本科": "2",
            "普通本科": "1",
            "高职专科": "3",
            "技工": "5",
            "技工学校": "5",
        }
        try:
            major_id = int(raw_major_id or 0)
        except ValueError:
            major_id = 0
        school_level = (raw_school_level or "").strip()
        grade_filter = grade_by_school_level.get(school_level, "")
        major_filter = f" AND m.id = {major_id}" if major_id > 0 else ""
        grade_where = f" AND m.grade = {mysql_string_literal(grade_filter)}" if grade_filter else ""
        grade_join = f" AND m.grade = {mysql_string_literal(grade_filter)}" if grade_filter else ""
        major_level_correction = (
            " AND NOT (m.grade = '5' AND (m.title = '无人机应用技术' OR m.code = '0439'))"
            if grade_filter == "5"
            else ""
        )
        rows = self.run_lengjing_query(
            f"""
            WITH school_grade AS (
              SELECT
                s.id AS school_id,
                HEX(s.province) AS province_hex,
                MIN(CASE m.grade
                  WHEN '4' THEN 1
                  WHEN '2' THEN 2
                  WHEN '1' THEN 3
                  WHEN '3' THEN 4
                  WHEN '5' THEN 5
                END) AS pri
              FROM lengjing.ylt_claw_school s
              JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
              JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
              WHERE s.province IS NOT NULL AND s.province != ''
                {major_filter}
                {grade_where}
                {major_level_correction}
              GROUP BY s.id, s.province
            )
            SELECT province_hex,
                   COUNT(*) AS total,
                   SUM(CASE WHEN pri = 1 THEN 1 ELSE 0 END) AS secondary_vocational,
                   SUM(CASE WHEN pri = 2 THEN 1 ELSE 0 END) AS vocational_undergraduate,
                   SUM(CASE WHEN pri = 3 THEN 1 ELSE 0 END) AS undergraduate,
                   SUM(CASE WHEN pri = 4 THEN 1 ELSE 0 END) AS higher_vocational,
                   SUM(CASE WHEN pri = 5 THEN 1 ELSE 0 END) AS skilled_worker
            FROM school_grade
            GROUP BY province_hex
            ORDER BY total DESC, province_hex ASC;
            """
        )
        total_rows = self.run_lengjing_query(
            f"""
            SELECT COUNT(DISTINCT s.id) AS national_total
            FROM lengjing.ylt_claw_school s
            JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
            JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
            WHERE s.province IS NOT NULL AND s.province != ''
              {major_filter}
              {grade_where}
              {major_level_correction};
            """
        )
        major_rows = self.run_lengjing_query(
            f"""
            SELECT m.id,
                   HEX(COALESCE(m.title, '')) AS title_hex,
                   HEX(COALESCE(m.code, '')) AS code_hex,
                   m.grade,
                   COUNT(DISTINCT ms.school_id) AS school_count
            FROM lengjing.ylt_claw_major m
            LEFT JOIN lengjing.ylt_claw_major_school ms ON ms.major_id = m.id
            WHERE m.id > 0
              {grade_where}
              {major_level_correction}
            GROUP BY m.id, m.title, m.code, m.grade
            ORDER BY FIELD(m.grade, '4', '2', '1', '3', '5'), m.id;
            """
        )
        unclassified_rows = self.run_lengjing_query(
            """
            SELECT COUNT(DISTINCT ms.school_id) AS unclassified_count
            FROM lengjing.ylt_claw_major_school ms
            LEFT JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id
            WHERE ms.major_id = 0 OR m.id IS NULL;
            """
        )
        provinces = []
        for row in rows:
            provinces.append(
                {
                    "province": decode_mysql_hex_utf8(row.get("province_hex", "")),
                    "total": int(row.get("total") or 0),
                    "breakdown": {
                        "中等职业学校": int(row.get("secondary_vocational") or 0),
                        "高职专科": int(row.get("higher_vocational") or 0),
                        "职业本科": int(row.get("vocational_undergraduate") or 0),
                        "普通本科": int(row.get("undergraduate") or 0),
                        "技工": int(row.get("skilled_worker") or 0),
                    },
                }
            )
        return {
            "success": True,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "filter": {
                "major_id": major_id,
                "major_title": "",
                "school_level": school_level,
            },
            "provinces": provinces,
            "national_total": int((total_rows[0] if total_rows else {}).get("national_total") or 0),
            "unclassified_count": int((unclassified_rows[0] if unclassified_rows else {}).get("unclassified_count") or 0),
            "majors": [
                {
                    "id": int(row.get("id") or 0),
                    "title": decode_mysql_hex_utf8(row.get("title_hex", "")),
                    "code": decode_mysql_hex_utf8(row.get("code_hex", "")),
                    "level": {
                        "4": "中职",
                        "2": "职本",
                        "1": "本科",
                        "3": "高职",
                        "5": "技工",
                    }.get(str(row.get("grade") or ""), ""),
                    "school_count": int(row.get("school_count") or 0),
                }
                for row in major_rows
            ],
        }

    def get_uav_province_school_details(
        self,
        raw_province: str | None,
        raw_limit: str | int | None = UAV_SCHOOL_DETAIL_LIMIT,
    ) -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        try:
            limit = max(1, min(int(raw_limit or UAV_SCHOOL_DETAIL_LIMIT), UAV_SCHOOL_DETAIL_LIMIT))
        except (TypeError, ValueError):
            limit = UAV_SCHOOL_DETAIL_LIMIT
        empty_source = {
            "table": UAV_SCHOOL_DETAIL_SOURCE_TABLE,
            "file": UAV_SCHOOL_DETAIL_SOURCE_FILE,
            "batchId": "",
            "fileSha256": "",
            "sheet": "",
            "updatedAt": "",
        }
        if not province:
            return {"rows": [], "total": 0, "limit": limit, "source": empty_source}

        source_file_hex_literal = mysql_utf8_hex_literal(UAV_SCHOOL_DETAIL_SOURCE_FILE)
        province_hex_literal = mysql_utf8_hex_literal(province)
        source_scope = (
            f"HEX(fs.source_file) = {source_file_hex_literal} "
            f"AND (fs.major_id = {UAV_APPLICATION_MAJOR_ID} OR fs.major_id IS NULL)"
        )
        summary_rows = self.run_lengjing_query(
            f"""
            SELECT COUNT(DISTINCT fs.school_id) AS school_detail_total,
                   HEX(COALESCE(MAX(fs.batch_id), '')) AS batch_id_hex,
                   HEX(COALESCE(MAX(fs.source_file_sha256), '')) AS source_file_sha256_hex,
                   HEX(COALESCE(MAX(fs.source_sheet), '')) AS source_sheet_hex,
                   COALESCE(DATE_FORMAT(MAX(fs.updated_at), '%Y-%m-%dT%H:%i:%s'), '') AS updated_at
            FROM lengjing.{UAV_SCHOOL_DETAIL_SOURCE_TABLE} fs
            JOIN lengjing.ylt_claw_school s ON s.id = fs.school_id
            JOIN lengjing.ylt_claw_school_major sm
              ON sm.school_id = s.id AND sm.major_id = {UAV_APPLICATION_MAJOR_ID}
            WHERE {source_scope}
              AND HEX(s.province) = {province_hex_literal}
              AND COALESCE(s.delete_time, 0) = 0
              AND COALESCE(sm.delete_time, 0) = 0;
            """
        )
        summary = summary_rows[0] if summary_rows else {}
        rows = self.run_lengjing_query(
            f"""
            SELECT s.id AS school_id,
                   sm.id AS school_major_id,
                   marked.source_field_count,
                   marked.source_row_number,
                   HEX(COALESCE(NULLIF(TRIM(s.title), ''), CONCAT('院校', s.id))) AS title_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.province), ''), '')) AS province_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.city), ''), '')) AS city_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.college), ''), '')) AS college_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.establish_date), ''), '')) AS establish_date_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.training_objective), ''), '')) AS training_objective_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.courses), ''), '')) AS courses_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.training_conditions), ''), '')) AS training_conditions_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.employment_direction), ''), '')) AS employment_direction_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.is_double_high), ''), '')) AS is_double_high_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.is_military_oriented), ''), '')) AS is_military_oriented_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.vocational_training), ''), '')) AS vocational_training_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.premium_courses), ''), '')) AS premium_courses_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.planning_textbooks), ''), '')) AS planning_textbooks_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.resource_database), ''), '')) AS resource_database_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.teaching_achievement_awards), ''), '')) AS teaching_achievement_awards_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.has_industry_college), ''), '')) AS has_industry_college_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.has_two_integration), ''), '')) AS has_two_integration_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.has_apprenticeship), ''), '')) AS has_apprenticeship_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.skill_competition_awards), ''), '')) AS skill_competition_awards_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.remark), ''), '')) AS remark_hex
            FROM lengjing.ylt_claw_school s
            JOIN lengjing.ylt_claw_school_major sm
              ON sm.school_id = s.id AND sm.major_id = {UAV_APPLICATION_MAJOR_ID}
            JOIN (
                SELECT fs.school_id,
                       COUNT(DISTINCT fs.field_name) AS source_field_count,
                       MIN(fs.source_row_number) AS source_row_number
                FROM lengjing.{UAV_SCHOOL_DETAIL_SOURCE_TABLE} fs
                WHERE {source_scope}
                GROUP BY fs.school_id
            ) marked ON marked.school_id = s.id
            WHERE HEX(s.province) = {province_hex_literal}
              AND COALESCE(s.delete_time, 0) = 0
              AND COALESCE(sm.delete_time, 0) = 0
            ORDER BY marked.source_field_count DESC, s.title ASC, s.id ASC
            LIMIT {limit};
            """
        )

        detail_rows: list[dict[str, Any]] = []
        for row in rows:
            decoded = {
                key.removesuffix("_hex"): clean_uav_school_detail_field(decode_mysql_hex_utf8(value))
                for key, value in row.items()
                if key.endswith("_hex")
            }
            teacher_team = extract_uav_teacher_team(decode_mysql_hex_utf8(row.get("remark_hex", "")))
            industry_cooperation = compose_uav_school_detail_text(
                [
                    ("产业学院", decoded.get("has_industry_college")),
                    ("职业技能培训", decoded.get("vocational_training")),
                    ("产教融合载体", decoded.get("has_two_integration")),
                    ("协同培养", decoded.get("has_apprenticeship")),
                ]
            )
            certificate_achievements = compose_uav_school_detail_text(
                [
                    ("双高/重点专业", decoded.get("is_double_high")),
                    ("定向/贯通培养", decoded.get("is_military_oriented")),
                    ("职业技能培训", decoded.get("vocational_training")),
                    ("精品课程", decoded.get("premium_courses")),
                    ("规划教材", decoded.get("planning_textbooks")),
                    ("教学资源库", decoded.get("resource_database")),
                    ("教学成果奖", decoded.get("teaching_achievement_awards")),
                    ("学生技能大赛", decoded.get("skill_competition_awards")),
                ]
            )
            detail_rows.append(
                {
                    "schoolId": _safe_int(row.get("school_id")),
                    "schoolMajorId": _safe_int(row.get("school_major_id")),
                    "sourceFieldCount": _safe_int(row.get("source_field_count")),
                    "sourceRowNumber": _safe_int(row.get("source_row_number")),
                    "schoolName": decoded.get("title", ""),
                    "province": decoded.get("province", ""),
                    "city": decoded.get("city", ""),
                    "college": decoded.get("college", ""),
                    "establishDate": decoded.get("establish_date", ""),
                    "trainingObjective": decoded.get("training_objective", ""),
                    "courses": decoded.get("courses", ""),
                    "trainingConditions": decoded.get("training_conditions", ""),
                    "schoolEnterpriseCooperation": industry_cooperation,
                    "certificateAchievements": certificate_achievements,
                    "teacherTeam": teacher_team,
                    "employmentDirection": decoded.get("employment_direction", ""),
                    "doubleHigh": decoded.get("is_double_high", ""),
                    "militaryOriented": decoded.get("is_military_oriented", ""),
                    "vocationalTraining": decoded.get("vocational_training", ""),
                    "premiumCourses": decoded.get("premium_courses", ""),
                    "planningTextbooks": decoded.get("planning_textbooks", ""),
                    "resourceDatabase": decoded.get("resource_database", ""),
                    "teachingAchievementAwards": decoded.get("teaching_achievement_awards", ""),
                    "industryCollege": decoded.get("has_industry_college", ""),
                    "twoIntegration": decoded.get("has_two_integration", ""),
                    "apprenticeship": decoded.get("has_apprenticeship", ""),
                    "skillCompetitionAwards": decoded.get("skill_competition_awards", ""),
                }
            )

        return {
            "rows": detail_rows,
            "total": _safe_int(summary.get("school_detail_total")),
            "limit": limit,
            "source": {
                **empty_source,
                "batchId": decode_mysql_hex_utf8(summary.get("batch_id_hex", "")),
                "fileSha256": decode_mysql_hex_utf8(summary.get("source_file_sha256_hex", "")),
                "sheet": decode_mysql_hex_utf8(summary.get("source_sheet_hex", "")),
                "updatedAt": str(summary.get("updated_at") or "").strip(),
            },
        }

    def get_claw_school_distribution(
        self,
        raw_major_id: str | int | None = None,
        raw_province: str | None = None,
        raw_limit: str | int | None = None,
        raw_school_level: str | None = None,
        raw_city: str | None = None,
        raw_county: str | None = None,
    ) -> dict[str, Any]:
        grade_by_school_level = {
            "中等职业学校": "4",
            "中职": "4",
            "职业本科": "2",
            "职本": "2",
            "普通本科": "1",
            "本科": "1",
            "高职专科": "3",
            "高职": "3",
            "技工": "5",
            "技工学校": "5",
        }
        try:
            major_id = int(raw_major_id or 0)
        except ValueError:
            major_id = 0
        try:
            limit = max(1, min(int(raw_limit or 10000), 20000))
        except ValueError:
            limit = 10000
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        city = (raw_city or "").strip()
        county = (raw_county or "").strip()
        school_level = (raw_school_level or "").strip()
        grade_filter = grade_by_school_level.get(school_level, "")
        major_filter = f" AND ms.major_id = {major_id}" if major_id > 0 else ""
        province_filter = f" AND HEX(s.province) = {mysql_utf8_hex_literal(province)}" if province else ""
        city_filter = f" AND HEX(s.city) = {mysql_utf8_hex_literal(city)}" if city else ""
        county_filter = f" AND HEX(s.county) = {mysql_utf8_hex_literal(county)}" if county else ""
        grade_where = f" AND m.grade = {mysql_string_literal(grade_filter)}" if grade_filter else ""
        major_level_correction = (
            " AND NOT (m.grade = '5' AND (m.title = '无人机应用技术' OR m.code = '0439'))"
            if grade_filter == "5"
            else ""
        )
        rows = self.run_lengjing_query(
            f"""
            SELECT s.id,
                   HEX(COALESCE(NULLIF(TRIM(s.title), ''), CONCAT('院校', s.id))) AS title_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.code), ''), '')) AS code_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.province), ''), '')) AS province_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.city), ''), '')) AS city_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.county), ''), '')) AS county_hex
            FROM lengjing.ylt_claw_school s
            JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
            JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
            WHERE COALESCE(s.delete_time, 0) = 0
              {major_filter}
              {province_filter}
              {city_filter}
              {county_filter}
              {grade_where}
              {major_level_correction}
            GROUP BY s.id, s.title, s.code, s.province, s.city, s.county
            ORDER BY s.province ASC, s.city ASC, s.title ASC
            LIMIT {limit};
            """
        )
        province_rows = self.run_lengjing_query(
            f"""
            SELECT HEX(COALESCE(NULLIF(TRIM(s.province), ''), '未知')) AS province_hex,
                   COUNT(DISTINCT s.id) AS count
            FROM lengjing.ylt_claw_school s
            JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
            JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
            WHERE COALESCE(s.delete_time, 0) = 0
              {major_filter}
              {grade_where}
              {major_level_correction}
            GROUP BY province_hex
            ORDER BY count DESC, province_hex ASC;
            """
        )
        include_uav_details = (
            major_id == UAV_APPLICATION_MAJOR_ID
            and bool(province)
            and grade_filter in {"", "3"}
        )
        school_detail_payload = (
            self.get_uav_province_school_details(province, UAV_SCHOOL_DETAIL_LIMIT)
            if include_uav_details
            else {"rows": [], "total": 0, "limit": UAV_SCHOOL_DETAIL_LIMIT, "source": {}}
        )
        return {
            "filter": {
                "major_id": major_id,
                "province": province,
                "city": city,
                "county": county,
                "school_level": school_level,
                "grade": grade_filter,
            },
            "list": [
                {
                    "id": int(row.get("id") or 0),
                    "title": decode_mysql_hex_utf8(row.get("title_hex", "")),
                    "code": decode_mysql_hex_utf8(row.get("code_hex", "")),
                    "province": decode_mysql_hex_utf8(row.get("province_hex", "")),
                    "city": decode_mysql_hex_utf8(row.get("city_hex", "")),
                    "county": decode_mysql_hex_utf8(row.get("county_hex", "")),
                }
                for row in rows
            ],
            "total": len(rows),
            "province_stats": [
                {
                    "province": decode_mysql_hex_utf8(row.get("province_hex", "")) or "未知",
                    "count": int(row.get("count") or 0),
                }
                for row in province_rows
            ],
            "school_details": school_detail_payload["rows"],
            "school_detail_total": school_detail_payload["total"],
            "school_detail_limit": school_detail_payload["limit"],
            "school_detail_source": school_detail_payload["source"],
        }

    def province_school_distribution_analysis_cache_path(self) -> Path:
        return PROVINCE_SCHOOL_DISTRIBUTION_ANALYSIS_CACHE_FILE

    def load_province_school_distribution_analysis_cache(self) -> dict[str, Any]:
        path = self.province_school_distribution_analysis_cache_path()
        if not path.exists():
            return {"templateVersion": "province-school-distribution-analysis-v3", "items": {}}
        try:
            payload = json.loads(read_text(path))
        except (OSError, json.JSONDecodeError):
            return {"templateVersion": "province-school-distribution-analysis-v3", "items": {}}
        if not isinstance(payload, dict):
            return {"templateVersion": "province-school-distribution-analysis-v3", "items": {}}
        if not isinstance(payload.get("items"), dict):
            payload["items"] = {}
        if payload.get("templateVersion") != "province-school-distribution-analysis-v3":
            payload = {"templateVersion": "province-school-distribution-analysis-v3", "items": {}}
        return payload

    def save_province_school_distribution_analysis_cache(self, payload: dict[str, Any]) -> None:
        path = self.province_school_distribution_analysis_cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def province_school_distribution_analysis_cache_key(self, province: str, major_id: int, major: str, school_level: str) -> str:
        return "||".join(("province-school-v3", province or "-", str(major_id or 0), major or "-", school_level or "-"))

    def province_school_city_rows(self, school_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        city_map: dict[str, dict[str, Any]] = {}
        for row in school_rows:
            city = str(row.get("city") or row.get("county") or "未标明城市").strip()
            entry = city_map.setdefault(city, {"city": city, "count": 0, "schools": []})
            entry["count"] += 1
            title = str(row.get("title") or "").strip()
            if title and title not in entry["schools"]:
                entry["schools"].append(title)
        return sorted(city_map.values(), key=lambda item: (-int(item.get("count") or 0), str(item.get("city") or "")))

    def province_school_distribution_fallback_text(self, province: str, major: str, school_level: str, school_rows: list[dict[str, Any]]) -> str:
        total = len(school_rows)
        city_rows = self.province_school_city_rows(school_rows)
        if total <= 0:
            return f"当前暂未查询到{province}{school_level or '所选层级'}{major or '所选专业'}院校布点数据，暂不生成省域院校建设特色判断。"
        city_text = "、".join(f"{row['city']}{row['count']}所" for row in city_rows[:5])
        school_names: list[str] = []
        for row in school_rows:
            title = str(row.get("title") or "").strip()
            if title and title not in school_names:
                school_names.append(title)
            if len(school_names) >= 4:
                break
        school_text = "、".join(school_names)
        return (
            f"从现有院校布点看，{province}{school_level or '所选层级'}{major or '所选专业'}已形成以{city_rows[0]['city']}等城市为主要承载的供给格局，"
            f"城市分布主要包括{city_text}。"
            f"{('代表院校包括' + school_text + '等。') if school_text else ''}"
            "由于联网资料暂未充分返回，本段先依据数据库布点情况作稳慎判断：后续应重点核验代表院校的实训基地、产教融合平台、技能竞赛成果和校企合作案例，再进一步判断省内专业建设特色。"
        )

    def province_school_analysis_search_queries(self, province: str, major: str, school_level: str, school_rows: list[dict[str, Any]]) -> list[str]:
        school_names: list[str] = []
        for row in school_rows:
            title = str(row.get("title") or "").strip()
            if title and title not in school_names:
                school_names.append(title)
            if len(school_names) >= 4:
                break
        school_query = " ".join(school_names[:3])
        major_label = major or "无人机应用技术"
        return [
            f"{province} {major_label} {school_level} 院校 专业建设 无人机 实训基地 产教融合",
            f"{province} {major_label} 职业院校 无人机 技能竞赛 校企合作",
            f"{school_query} {major_label} 无人机 专业建设" if school_query else f"{province} {major_label} 代表院校 专业建设",
        ]

    def province_school_source_allowed(self, source: Any, province: str, major: str, school_rows: list[dict[str, Any]]) -> bool:
        url = str(getattr(source, "url", "") or "")
        title = str(getattr(source, "title", "") or "")
        text = str(getattr(source, "text", "") or "")
        lowered_url = url.lower()
        combined = f"{title}\n{url}\n{text[:2400]}"
        if lowered_url.endswith(".pdf") or ".pdf" in lowered_url:
            return False
        if any(host in lowered_url for host in ("zhihu.com", "baike.baidu.com", "m.163.com", "sohu.com")):
            return False
        province_short = province
        for suffix in ("壮族自治区", "回族自治区", "维吾尔自治区", "自治区", "省", "市"):
            if province_short.endswith(suffix):
                province_short = province_short[: -len(suffix)]
                break
        school_names = [str(row.get("title") or "").strip() for row in school_rows if str(row.get("title") or "").strip()]
        has_region_or_school = any(term and term in combined for term in (province, province_short, *school_names[:10]))
        if not has_region_or_school:
            return False
        if major and major not in combined and not re.search(r"无人机|低空|航空器|飞行器", combined):
            return False
        if not re.search(r"专业|院校|学院|学校|实训|基地|产教|校企|竞赛|订单|产业学院|人才培养|课程", combined):
            return False
        return True

    def build_province_school_analysis_messages(
        self,
        province: str,
        major: str,
        school_level: str,
        city_rows: list[dict[str, Any]],
        school_rows: list[dict[str, Any]],
        sources_block: str,
    ) -> list[dict[str, str]]:
        total = len(school_rows)
        city_compact = [
            {
                "city": row.get("city"),
                "count": row.get("count"),
                "schools": row.get("schools", [])[:6],
            }
            for row in city_rows[:10]
        ]
        schools_compact = [
            {
                "title": row.get("title"),
                "city": row.get("city"),
                "county": row.get("county"),
            }
            for row in school_rows[:30]
        ]
        data_pack = {
            "province": province,
            "major": major,
            "schoolLevel": school_level,
            "totalSchools": total,
            "cityDistribution": city_compact,
            "schoolSamples": schools_compact,
        }
        return [
            {
                "role": "system",
                "content": (
                    "你是职业教育与低空经济专业建设分析专家。只输出一个 JSON 对象，不要 Markdown。"
                    "你需要基于数据库结构化布点数据和联网资料，生成省域院校专业建设分析。"
                    "数字、城市分布、院校名单必须以结构化数据为准，不得改写总数或城市数量。"
                    "联网资料只用于补充代表院校特色、产教融合、实训基地、技能竞赛、校企合作等判断。"
                    "资料不足时要稳慎表述，不得编造国家级基地、双高、资源库、获奖等称号。"
                    "正文要精炼，不要铺开罗列院校清单；需要体现分析、判断和对后续专业建设的启示。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"结构化数据：{json.dumps(data_pack, ensure_ascii=False, separators=(',', ':'))}\n\n"
                    f"联网资料：\n{sources_block}\n\n"
                    "请输出严格 JSON：{\"content\":\"正式报告文字，约220-330字，最多2个自然段。第一段写省域整体院校分布情况和城市格局，引用结构化数据中的总数、核心城市、梯队城市，但不要逐一罗列全部院校；第二段写2-3所代表院校的专业建设特色，并给出总体判断和建设启示。必须自然融入专业与学历层级，不要写来源编号，不要出现英文键名。\",\"confidence\":\"高/中/低\"}。"
                ),
            },
        ]

    def parse_province_school_analysis_answer(self, answer: str) -> dict[str, str]:
        content, _analysis = self.parse_industry_scale_answer(answer)
        confidence = ""
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(answer or "").strip(), flags=re.I | re.S).strip()
        brace_start = stripped.find("{")
        brace_end = stripped.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            try:
                payload = json.loads(stripped[brace_start : brace_end + 1])
                content = str(payload.get("content") or content or "").strip()
                confidence = str(payload.get("confidence") or "").strip()
            except (TypeError, json.JSONDecodeError):
                pass
        content = self.compact_province_school_analysis_content(content)
        return {"content": content.strip(), "confidence": confidence or "中"}

    def compact_province_school_analysis_content(self, content: str, max_chars: int = 360) -> str:
        text = re.sub(r"\s+", "", str(content or "")).strip()
        if len(text) <= max_chars:
            return text
        sentences = [item for item in re.split(r"(?<=[。！？；])", text) if item]
        kept: list[str] = []
        total = 0
        for sentence in sentences:
            if total + len(sentence) > max_chars and kept:
                break
            kept.append(sentence)
            total += len(sentence)
            if total >= max_chars:
                break
        compact = "".join(kept).strip()
        return compact or text[:max_chars].rstrip("，、；")

    def get_province_school_distribution_analysis(
        self,
        raw_major_id: str | int | None = None,
        raw_province: str | None = None,
        raw_major: str | None = None,
        raw_school_level: str | None = None,
        refresh: bool = False,
    ) -> dict[str, Any]:
        try:
            major_id = int(raw_major_id or 0)
        except ValueError:
            major_id = 0
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        major = (raw_major or "").strip() or "所选专业"
        school_level = (raw_school_level or "").strip()
        school_payload = self.get_claw_school_distribution(major_id, province, 20000, school_level)
        school_rows = list(school_payload.get("list") or [])
        city_rows = self.province_school_city_rows(school_rows)
        key = self.province_school_distribution_analysis_cache_key(province, major_id, major, school_level)
        cache = self.load_province_school_distribution_analysis_cache()
        cached = cache.get("items", {}).get(key) if isinstance(cache.get("items"), dict) else None
        if cached and not refresh:
            return {
                **cached,
                "cached": True,
                "fallback": bool(cached.get("fallback", False)),
                "cacheKey": key,
                "filter": {"province": province, "major_id": major_id, "major": major, "school_level": school_level},
            }

        fallback_content = self.province_school_distribution_fallback_text(province, major, school_level, school_rows)
        if not province or major_id <= 0 or not school_rows:
            return {
                "content": fallback_content,
                "sources": [],
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "fallback": True,
                "fallbackReason": "missing province/major_id or no school rows",
                "cacheKey": key,
                "filter": {"province": province, "major_id": major_id, "major": major, "school_level": school_level},
            }

        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            return {
                "content": fallback_content,
                "sources": [],
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "fallback": True,
                "fallbackReason": "missing DEEPSEEK_API_KEY",
                "cacheKey": key,
                "filter": {"province": province, "major_id": major_id, "major": major, "school_level": school_level},
            }

        try:
            from deepseek_web_chat import DEFAULT_BASE_URL as DEEPSEEK_BASE_URL
            from deepseek_web_chat import DEFAULT_MODEL as DEEPSEEK_MODEL
            from deepseek_web_chat import DEFAULT_SEARXNG_URL
            from deepseek_web_chat import call_deepseek_chat
            from deepseek_web_chat import collect_web_sources
            from deepseek_web_chat import format_sources_block
        except Exception as exc:  # noqa: BLE001
            return {
                "content": fallback_content,
                "sources": [],
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "fallback": True,
                "fallbackReason": f"deepseek_web_chat import failed: {exc}",
                "cacheKey": key,
                "filter": {"province": province, "major_id": major_id, "major": major, "school_level": school_level},
            }

        try:
            raw_sources = collect_web_sources(
                self.province_school_analysis_search_queries(province, major, school_level, school_rows),
                search_backend=os.getenv("DEEPSEEK_SEARCH_BACKEND", "searxng"),
                searxng_url=os.getenv("SEARXNG_URL", DEFAULT_SEARXNG_URL),
                timeout=18,
                results_per_query=8,
                max_sources=18,
                per_source_chars=2600,
                fetch_workers=8,
                verbose=False,
            )
            filtered_sources = [
                source for source in raw_sources
                if self.province_school_source_allowed(source, province, major, school_rows)
            ]
            filtered_sources = self.dedupe_industry_scale_sources(filtered_sources)[:8]
            if not filtered_sources:
                raise RuntimeError("院校专业建设检索未获得通过过滤的相关来源")
            answer = call_deepseek_chat(
                self.build_province_school_analysis_messages(
                    province,
                    major,
                    school_level,
                    city_rows,
                    school_rows,
                    format_sources_block(filtered_sources),
                ),
                base_url=os.getenv("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
                api_key=api_key,
                model=os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL),
                timeout=120,
                temperature=0.25,
            )
            parsed = self.parse_province_school_analysis_answer(str(answer or ""))
            if not parsed["content"]:
                raise RuntimeError("DeepSeek returned empty province school analysis")
            payload = {
                "content": parsed["content"],
                "confidence": parsed["confidence"],
                "sources": self.industry_scale_sources_payload(filtered_sources),
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "fallback": False,
                "cached": False,
                "cacheKey": key,
                "filter": {"province": province, "major_id": major_id, "major": major, "school_level": school_level},
            }
            cache.setdefault("items", {})[key] = payload
            cache["updatedAt"] = payload["generatedAt"]
            self.save_province_school_distribution_analysis_cache(cache)
            return payload
        except Exception as exc:  # noqa: BLE001
            payload = {
                "content": fallback_content,
                "sources": [],
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "fallback": True,
                "fallbackReason": f"DeepSeek/SearXNG generation failed: {exc}",
                "cacheKey": key,
                "filter": {"province": province, "major_id": major_id, "major": major, "school_level": school_level},
            }
            return payload

    def get_school_samples(
        self,
        raw_province: str | None = None,
        raw_major: str | None = None,
        raw_major_id: str | int | None = None,
        raw_limit: str | int | None = None,
    ) -> dict[str, Any]:
        province = PROVINCE_SHORT_TO_FULL.get((raw_province or "").strip(), (raw_province or "").strip())
        major = (raw_major or "").strip()
        try:
            major_id = int(raw_major_id or 0)
        except ValueError:
            major_id = 0
        try:
            limit = max(1, min(int(raw_limit or 5), 20))
        except ValueError:
            limit = 5
        if not province:
            raise ValueError("Missing province")
        if major_id <= 0 and not major:
            raise ValueError("Missing major")

        province_where = f"s.province = {mysql_string_literal(province)}"
        if major_id > 0:
            major_where = f"m.id = {major_id}"
        else:
            major_literal = mysql_string_literal(major)
            major_where = f"(m.title = {major_literal} OR m.code = {major_literal})"
        seed_literal = mysql_string_literal(f"{province}|{major_id or major}")
        rows = self.run_lengjing_query(
            f"""
            SELECT s.id AS school_id,
                   m.id AS major_id,
                   HEX(COALESCE(NULLIF(TRIM(s.title), ''), CONCAT('院校', s.id))) AS school_name_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.province), ''), '')) AS province_hex,
                   HEX(COALESCE(NULLIF(TRIM(m.title), ''), '')) AS major_name_hex,
                   HEX(COALESCE(NULLIF(TRIM(detail.college), ''), '')) AS college_hex,
                   HEX(COALESCE(NULLIF(TRIM(detail.establish_date), ''), '')) AS establish_date_hex
            FROM lengjing.ylt_claw_school s
            JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
            JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
            LEFT JOIN (
                SELECT school_id,
                       major_id,
                       MAX(NULLIF(TRIM(college), '')) AS college,
                       MAX(NULLIF(TRIM(establish_date), '')) AS establish_date
                FROM lengjing.ylt_claw_school_major
                WHERE COALESCE(delete_time, 0) = 0
                GROUP BY school_id, major_id
            ) detail ON detail.school_id = s.id AND detail.major_id = m.id
            WHERE COALESCE(s.delete_time, 0) = 0
              AND {province_where}
              AND {major_where}
            GROUP BY s.id, m.id, s.title, s.province, m.title, detail.college, detail.establish_date
            ORDER BY MD5(CONCAT(CAST(s.id AS CHAR), '|', CAST(m.id AS CHAR), '|', {seed_literal})) ASC
            LIMIT {limit};
            """
        )
        count_rows = self.run_lengjing_query(
            f"""
            SELECT COUNT(DISTINCT s.id) AS total
            FROM lengjing.ylt_claw_school s
            JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
            JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
            WHERE COALESCE(s.delete_time, 0) = 0
              AND {province_where}
              AND {major_where};
            """
        )
        samples = []
        for row in rows:
            school_name = decode_mysql_hex_utf8(row.get("school_name_hex", ""))
            college = decode_mysql_hex_utf8(row.get("college_hex", ""))
            establish_date = decode_mysql_hex_utf8(row.get("establish_date_hex", ""))
            major_name = decode_mysql_hex_utf8(row.get("major_name_hex", ""))
            samples.append(
                {
                    "schoolId": int(row.get("school_id") or 0),
                    "majorId": int(row.get("major_id") or 0),
                    "schoolName": school_name,
                    "school": school_name,
                    "province": decode_mysql_hex_utf8(row.get("province_hex", "")),
                    "major": major_name,
                    "majorName": major_name,
                    "collegeName": college or "暂无数据",
                    "secondaryCollege": college or "暂无数据",
                    "startYear": establish_date or "暂无数据",
                    "openTime": establish_date or "暂无数据",
                }
            )
        return {
            "generatedAt": datetime.now().isoformat(timespec="seconds"),
            "scope": {
                "province": province,
                "major": major or (samples[0]["majorName"] if samples else ""),
                "majorId": major_id or (samples[0]["majorId"] if samples else 0),
                "limit": limit,
            },
            "source": {
                "database": "lengjing",
                "tables": [
                    "ylt_claw_school",
                    "ylt_claw_major_school",
                    "ylt_claw_major",
                    "ylt_claw_school_major",
                ],
                "filter": "province + major only; city/county/district ignored",
                "detailFields": {
                    "collegeName": "ylt_claw_school_major.college",
                    "openTime": "ylt_claw_school_major.establish_date",
                },
                "sampling": "stable MD5 order by province+major+school_id",
            },
            "total": int((count_rows[0] if count_rows else {}).get("total") or 0),
            "items": samples,
        }

    def get_claw_school_compare(self, raw_ids: str | None = None, raw_major_id: str | int | None = None) -> list[dict[str, Any]]:
        ids: list[int] = []
        for item in (raw_ids or "").split(","):
            try:
                sid = int(item.strip())
            except ValueError:
                continue
            if sid > 0 and sid not in ids:
                ids.append(sid)
        ids = ids[:3]
        if not ids:
            return []
        try:
            major_id = int(raw_major_id or 0)
        except ValueError:
            major_id = 0
        id_literals = ", ".join(str(sid) for sid in ids)
        major_join_filter = f" AND sm.major_id = {major_id}" if major_id > 0 else ""
        rows = self.run_lengjing_query(
            f"""
            SELECT s.id,
                   HEX(COALESCE(NULLIF(TRIM(s.title), ''), CONCAT('院校', s.id))) AS title_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.code), ''), '')) AS code_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.province), ''), '')) AS province_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.city), ''), '')) AS city_hex,
                   HEX(COALESCE(NULLIF(TRIM(s.county), ''), '')) AS county_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.college), ''), '')) AS college_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.establish_date), ''), '')) AS establish_date_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.is_double_high), ''), '')) AS is_double_high_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.is_military_oriented), ''), '')) AS is_military_oriented_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.enrollment_scale), ''), '')) AS enrollment_scale_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.enrollment_trend), ''), '')) AS enrollment_trend_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.admission_score), ''), '')) AS admission_score_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.provincial_control_line), ''), '')) AS provincial_control_line_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.student_quality), ''), '')) AS student_quality_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.full_time_teachers), ''), '')) AS full_time_teachers_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.senior_title_count), ''), '')) AS senior_title_count_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.double_qualified_ratio), ''), '')) AS double_qualified_ratio_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.leading_talent), ''), '')) AS leading_talent_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.enterprise_part_time_count), ''), '')) AS enterprise_part_time_count_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.teaching_competition_awards), ''), '')) AS teaching_competition_awards_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.has_teaching_innovation_team), ''), '')) AS has_teaching_innovation_team_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.training_objective), ''), '')) AS training_objective_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.courses), ''), '')) AS courses_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.premium_courses), ''), '')) AS premium_courses_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.planning_textbooks), ''), '')) AS planning_textbooks_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.resource_database), ''), '')) AS resource_database_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.training_conditions), ''), '')) AS training_conditions_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.teaching_achievement_awards), ''), '')) AS teaching_achievement_awards_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.has_industry_college), ''), '')) AS has_industry_college_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.has_two_integration), ''), '')) AS has_two_integration_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.has_apprenticeship), ''), '')) AS has_apprenticeship_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.internationalization), ''), '')) AS internationalization_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.total_graduates), ''), '')) AS total_graduates_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.vocational_training), ''), '')) AS vocational_training_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.skill_competition_awards), ''), '')) AS skill_competition_awards_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.employment_direction), ''), '')) AS employment_direction_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.employment_status), ''), '')) AS employment_status_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.further_education), ''), '')) AS further_education_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.research_projects), ''), '')) AS research_projects_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.social_service), ''), '')) AS social_service_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.standard_setting), ''), '')) AS standard_setting_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.paper_count), ''), '')) AS paper_count_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.patent_count), ''), '')) AS patent_count_hex,
                   HEX(COALESCE(NULLIF(TRIM(sm.major_name), ''), '')) AS major_name_hex,
                   HEX(COALESCE(NULLIF(TRIM(m.code), ''), '')) AS major_code_hex,
                   HEX(COALESCE(NULLIF(TRIM(m.type), ''), '')) AS major_category_hex
            FROM lengjing.ylt_claw_school s
            LEFT JOIN lengjing.ylt_claw_school_major sm ON sm.school_id = s.id AND COALESCE(sm.delete_time, 0) = 0 {major_join_filter}
            LEFT JOIN lengjing.ylt_claw_major m ON m.id = sm.major_id
            WHERE s.id IN ({id_literals})
              AND COALESCE(s.delete_time, 0) = 0
            GROUP BY s.id
            ORDER BY FIELD(s.id, {id_literals});
            """
        )
        text_fields = [
            "title", "code", "province", "city", "county", "college", "establish_date", "is_double_high",
            "is_military_oriented", "enrollment_scale", "enrollment_trend", "admission_score",
            "provincial_control_line", "student_quality", "full_time_teachers", "senior_title_count",
            "double_qualified_ratio", "leading_talent", "enterprise_part_time_count", "teaching_competition_awards",
            "has_teaching_innovation_team", "training_objective", "courses", "premium_courses", "planning_textbooks",
            "resource_database", "training_conditions", "teaching_achievement_awards", "has_industry_college",
            "has_two_integration", "has_apprenticeship", "internationalization", "total_graduates",
            "vocational_training", "skill_competition_awards", "employment_direction", "employment_status",
            "further_education", "research_projects", "social_service", "standard_setting", "paper_count", "patent_count",
        ]
        output = []
        for row in rows:
            item: dict[str, Any] = {"id": int(row.get("id") or 0)}
            for field in text_fields:
                item[field] = decode_mysql_hex_utf8(row.get(f"{field}_hex", ""))
            major_name = decode_mysql_hex_utf8(row.get("major_name_hex", ""))
            if major_name:
                item["major_info"] = [
                    {
                        "major_name": major_name,
                        "major_code": decode_mysql_hex_utf8(row.get("major_code_hex", "")),
                        "major_category": decode_mysql_hex_utf8(row.get("major_category_hex", "")),
                    }
                ]
            else:
                item["major_info"] = []
            output.append(item)
        return output

    def get_claw_positions(self) -> dict[str, Any]:
        rows = self.run_lengjing_query(
            """
            SELECT id,
                   parent_id,
                   level,
                   HEX(COALESCE(NULLIF(TRIM(title), ''), '')) AS title_hex,
                   COALESCE(major_id, 0) AS major_id,
                   HEX(COALESCE(NULLIF(TRIM(type), ''), '')) AS type_hex
            FROM lengjing.ylt_claw_positions
            WHERE COALESCE(delete_time, 0) = 0
            ORDER BY level ASC, parent_id ASC, id ASC;
            """
        )
        items = [
            {
                "id": int(row.get("id") or 0),
                "parent_id": int(row.get("parent_id") or 0),
                "level": int(row.get("level") or 0),
                "title": decode_mysql_hex_utf8(row.get("title_hex", "")) or "未命名岗位",
                "major_id": int(row.get("major_id") or 0),
                "type": decode_mysql_hex_utf8(row.get("type_hex", "")),
            }
            for row in rows
            if int(row.get("id") or 0) > 0
        ]
        return {
            "items": items,
            "levels": {
                "l1": sum(1 for item in items if item["level"] == 1),
                "l2": sum(1 for item in items if item["level"] == 2),
                "l3": sum(1 for item in items if item["level"] == 3),
            },
        }

    def selected_position_row_specs(
        self,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
        raw_title: str | None = None,
    ) -> list[dict[str, Any]]:
        position_ids = split_query_ints(raw_position_ids)
        l1_ids = split_query_ints(raw_l1_ids)
        l2_ids = split_query_ints(raw_l2_ids)
        l3_ids = split_query_ints(raw_l3_ids)
        explicit_position_inputs: list[tuple[int, str | None]] = []
        if position_ids:
            explicit_position_inputs.extend((item, None) for item in position_ids)
        else:
            explicit_position_inputs.extend((item, "l1") for item in l1_ids)
            explicit_position_inputs.extend((item, "l2") for item in l2_ids)
            explicit_position_inputs.extend((item, None) for item in l3_ids)

        specs: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        if explicit_position_inputs:
            input_ids = sorted({item_id for item_id, _ in explicit_position_inputs if item_id > 0})
            position_rows: list[dict[str, Any]] = []
            if input_ids:
                position_rows = self.run_lengjing_query(
                    f"""
                    SELECT id,
                           HEX(COALESCE(NULLIF(TRIM(title), ''), '')) AS title_hex,
                           COALESCE(parent_id, 0) AS parent_id,
                           COALESCE(level, 0) AS level
                    FROM lengjing.ylt_claw_positions
                    WHERE COALESCE(delete_time, 0) = 0
                      AND (
                        id IN ({sql_int_list(input_ids)})
                        OR parent_id IN ({sql_int_list(input_ids)})
                        OR parent_id IN (
                            SELECT id
                            FROM lengjing.ylt_claw_positions
                            WHERE COALESCE(delete_time, 0) = 0
                              AND parent_id IN ({sql_int_list(input_ids)})
                        )
                      )
                    ORDER BY level ASC, parent_id ASC, id ASC;
                    """
                )
            position_by_id = {int(row.get("id") or 0): row for row in position_rows}
            children_by_parent: dict[int, list[dict[str, Any]]] = {}
            for row in position_rows:
                parent_id = int(row.get("parent_id") or 0)
                children_by_parent.setdefault(parent_id, []).append(row)

            def add_leaf_specs(position_id: int, forced_level: str | None = None) -> bool:
                row = position_by_id.get(position_id)
                actual_level = int(row.get("level") or 0) if row else 0
                if forced_level == "l1":
                    actual_level = 1
                elif forced_level == "l2":
                    actual_level = 2
                leaf_rows: list[dict[str, Any]] = []
                if actual_level == 3:
                    if row:
                        leaf_rows = [row]
                elif actual_level == 2:
                    leaf_rows = [
                        child
                        for child in children_by_parent.get(position_id, [])
                        if int(child.get("level") or 0) == 3
                    ]
                elif actual_level == 1:
                    for l2_row in children_by_parent.get(position_id, []):
                        if int(l2_row.get("level") or 0) != 2:
                            continue
                        leaf_rows.extend([
                            child
                            for child in children_by_parent.get(int(l2_row.get("id") or 0), [])
                            if int(child.get("level") or 0) == 3
                        ])
                if not leaf_rows and row and actual_level in {1, 2}:
                    leaf_rows = [row]
                if not leaf_rows and row:
                    leaf_rows = [row]
                if not leaf_rows:
                    return False
                for leaf in leaf_rows:
                    item_id = int(leaf.get("id") or 0)
                    if item_id <= 0:
                        continue
                    leaf_level = int(leaf.get("level") or 0)
                    relation_column = "l3_position_id" if leaf_level == 3 else ("l2_position_id" if leaf_level == 2 else "l1_position_id")
                    level_key = "l3" if leaf_level == 3 else ("l2" if leaf_level == 2 else "l1")
                    key = (relation_column, str(item_id))
                    if key in seen:
                        continue
                    seen.add(key)
                    title = decode_mysql_hex_utf8(leaf.get("title_hex", "")) or f"岗位ID {item_id}"
                    specs.append({
                        "key": f"{level_key}:{item_id}",
                        "jobName": title,
                        "positionTitle": title,
                        "mode": "structured",
                        "level": level_key,
                        "positionId": item_id,
                        "relationColumn": relation_column,
                        "relationFilterSql": f"rel.{relation_column} = {int(item_id)}",
                    })
                return True

            for item_id, forced_level in explicit_position_inputs:
                if item_id <= 0:
                    continue
                handled = add_leaf_specs(item_id, forced_level)
                if not handled:
                    key = ("l3_position_id", str(item_id))
                    if key in seen:
                        continue
                    seen.add(key)
                    title = f"岗位ID {item_id}"
                    specs.append({
                        "key": f"l3:{item_id}",
                        "jobName": title,
                        "positionTitle": title,
                        "mode": "structured",
                        "level": "l3",
                        "positionId": item_id,
                        "relationColumn": "l3_position_id",
                        "relationFilterSql": f"rel.l3_position_id = {int(item_id)}",
                    })
            if specs:
                return specs

            for item_id, forced_level in explicit_position_inputs:
                if item_id <= 0:
                    continue
                column = "l1_position_id" if forced_level == "l1" else ("l2_position_id" if forced_level == "l2" else "l3_position_id")
                level = "l1" if forced_level == "l1" else ("l2" if forced_level == "l2" else "l3")
                key = (column, str(item_id))
                if key in seen:
                    continue
                seen.add(key)
                title = f"岗位ID {item_id}"
                specs.append({
                    "key": f"{level}:{item_id}",
                    "jobName": title,
                    "positionTitle": title,
                    "mode": "structured",
                    "level": level,
                    "positionId": item_id,
                    "relationColumn": column,
                    "relationFilterSql": f"rel.{column} = {int(item_id)}",
                })
            return specs

        title_items = split_query_list(raw_position_titles) or split_query_list(raw_title)
        for item in title_items:
            clean_item = clean_recruitment_job_name(item) or item
            if not clean_item:
                continue
            key = ("title", clean_item)
            if key in seen:
                continue
            seen.add(key)
            literal = mysql_string_literal(clean_item)
            like_literal = mysql_string_literal(f"%{clean_item}%")
            position_rows = self.run_lengjing_query(
                f"""
                SELECT id
                FROM lengjing.ylt_claw_positions
                WHERE COALESCE(delete_time, 0) = 0
                  AND (TRIM(title) = {literal} OR title LIKE {like_literal});
                """
            )
            matched_position_ids = [
                int(row.get("id") or 0)
                for row in position_rows
                if int(row.get("id") or 0) > 0
            ]
            relation_position_filter = "0=1"
            if matched_position_ids:
                id_sql = sql_int_list(matched_position_ids)
                relation_position_filter = (
                    f"(rel.l1_position_id IN ({id_sql}) "
                    f"OR rel.l2_position_id IN ({id_sql}) "
                    f"OR rel.l3_position_id IN ({id_sql}))"
                )
            specs.append({
                "key": f"title:{clean_item}",
                "jobName": clean_item,
                "positionTitle": clean_item,
                "mode": "positionTitle",
                "positionId": None,
                "relationColumn": None,
                "relationFilterSql": (
                    f"(TRIM(p.title) = {literal} OR p.title LIKE {like_literal} "
                    f"OR TRIM(j2.title) = {literal} OR j2.title LIKE {like_literal})"
                ),
                "jobTitleFilterSql": f"(TRIM(j.title) = {literal} OR j.title LIKE {like_literal})",
                "jobTitleFilterSqlJ2": f"(TRIM(j2.title) = {literal} OR j2.title LIKE {like_literal})",
                "relationPositionFilterSql": relation_position_filter,
                "matchedPositionIds": matched_position_ids,
            })
        return specs

    def get_job_attribute_rows_by_position(
        self,
        *,
        raw_title: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
        field_name: str,
        levels: tuple[str, ...],
        normalizer: Callable[[str], str],
        row_label_map: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        scope = normalize_talent_demand_scope(raw_region, raw_province, raw_city, raw_district)
        province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        fallback_threshold = 5
        scope_candidates: list[tuple[str, str, str, tuple[str, ...], str, str]] = []
        if province and city and district:
            scope_candidates.append((province, city, district, (), "district", ""))
            scope_candidates.append((province, city, "", (), "city", "当前区县该岗位样本不足，已回退到所选城市口径。"))
            scope_candidates.append((province, "", "", (), "province", "当前区县/城市该岗位样本不足，已回退到所选省份口径。"))
        elif province and city:
            scope_candidates.append((province, city, "", (), "city", ""))
            scope_candidates.append((province, "", "", (), "province", "当前城市该岗位样本不足，已回退到所选省份口径。"))
        elif province:
            scope_candidates.append((province, "", "", (), "province", ""))
        elif region_provinces:
            scope_candidates.append(("", "", "", region_provinces, "region", ""))
        else:
            scope_candidates.append(("", "", "", (), "national", ""))
        specs = self.selected_position_row_specs(
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
            raw_title=raw_title,
        )
        row_scope_where = talent_demand_scope_where_sql("j", province=province, region_provinces=region_provinces)
        row_scope_where_j2 = talent_demand_scope_where_sql("j2", province=province, region_provinces=region_provinces)
        output: list[dict[str, Any]] = []
        for spec in specs:
            if spec["mode"] == "structured":
                relation_join = f"""
                JOIN (
                    SELECT DISTINCT rel.job_id
                    FROM lengjing.ylt_claw_job_position_relation rel
                    WHERE rel.match_confidence > 0
                      AND {spec["relationFilterSql"]}
                ) rel_filter ON rel_filter.job_id = j.id
                """
            else:
                relation_join = f"""
                JOIN (
                    SELECT j2.id AS job_id
                    FROM lengjing.ylt_claw_jobs j2
                    WHERE j2.status = 1 AND j2.delete_time = 0
                      {row_scope_where_j2}
                      AND {spec["jobTitleFilterSqlJ2"]}
                    UNION
                    SELECT rel.job_id
                    FROM lengjing.ylt_claw_job_position_relation rel
                    WHERE rel.match_confidence > 0
                      AND {spec["relationPositionFilterSql"]}
                ) rel_filter ON rel_filter.job_id = j.id
                """
            title_filter = ""
            rows = self.run_lengjing_query(
                f"""
                SELECT COALESCE(NULLIF(TRIM(j.{field_name}), ''), '') AS attr_value,
                       COALESCE(NULLIF(TRIM(j.province), ''), '') AS raw_province,
                       COALESCE(NULLIF(TRIM(j.city), ''), '') AS raw_city,
                       COALESCE(NULLIF(TRIM(j.county), ''), '') AS raw_county,
                       COUNT(*) AS count
                FROM lengjing.ylt_claw_jobs j
                {relation_join}
                WHERE j.status = 1 AND j.delete_time = 0
                  {row_scope_where}
                  {title_filter}
                GROUP BY raw_province, raw_city, raw_county, attr_value;
                """
            )
            original_total = 0
            selected_total = 0
            selected_buckets = {level: 0 for level in levels}
            selected_scope = scope_candidates[0]
            fallback_reason = ""
            for index, candidate in enumerate(scope_candidates):
                candidate_province, candidate_city, candidate_district, candidate_regions, _scope_type, reason = candidate
                buckets = {level: 0 for level in levels}
                total = 0
                for row in rows:
                    if not job_row_matches_scope(row, candidate_province, candidate_city, candidate_district, candidate_regions):
                        continue
                    count = int(row.get("count", "0") or 0)
                    level = normalizer(row.get("attr_value", ""))
                    buckets[level] = buckets.get(level, 0) + count
                    total += count
                if index == 0:
                    original_total = total
                if total >= fallback_threshold or index == len(scope_candidates) - 1:
                    selected_total = total
                    selected_buckets = buckets
                    selected_scope = candidate
                    fallback_reason = reason if index > 0 else ""
                    break
            selected_province, selected_city, selected_district, selected_regions, selected_scope_type, _ = selected_scope
            display_buckets = {
                (row_label_map or {}).get(level, level): selected_buckets[level]
                for level in levels
            }
            display_pct = {
                (row_label_map or {}).get(level, level): round(selected_buckets[level] * 100 / selected_total, 2) if selected_total else 0
                for level in levels
            }
            output.append({
                "jobName": spec["jobName"],
                "positionTitle": spec["positionTitle"],
                "positionId": spec.get("positionId"),
                "positionLevel": spec.get("level"),
                "total": selected_total,
                "originalTotal": original_total,
                "buckets": display_buckets,
                "pct": display_pct,
                "sampleTooSmall": selected_total < 20,
                "fallbackLevel": selected_scope_type,
                "fallbackReason": fallback_reason or None,
                "rowScope": {
                    "province": selected_province or None,
                    "city": format_talent_demand_city_scope(selected_city) if selected_city else None,
                    "district": selected_district or None,
                    "regionProvinces": list(selected_regions),
                },
                "matchMode": spec["mode"],
                "source": {
                    "mode": spec["mode"],
                    "positionId": spec.get("positionId"),
                    "level": spec.get("level"),
                },
            })
        return output

    def get_job_attribute_distribution(
        self,
        *,
        raw_title: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
        field_name: str,
        levels: tuple[str, ...],
        normalizer: Callable[[str], str],
        filter_name: str,
    ) -> dict[str, Any]:
        title = (raw_title or "").strip()
        scope = normalize_talent_demand_scope(raw_region, raw_province, raw_city, raw_district)
        province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        has_region_context = bool(province or city or district or region_provinces)
        position_ids = split_query_ints(raw_position_ids)
        l1_ids = split_query_ints(raw_l1_ids)
        l2_ids = split_query_ints(raw_l2_ids)
        l3_ids = split_query_ints(raw_l3_ids)
        position_titles = split_query_list(raw_position_titles)
        has_position_filter = has_structured_position_filter(position_ids, l1_ids, l2_ids, l3_ids)
        has_position_title_filter = bool(position_titles)
        has_context_filter = bool(has_region_context or has_position_filter or has_position_title_filter)
        ignore_title_filter = bool(title and has_context_filter)
        title_options_rows = self.run_lengjing_query(
            """
            SELECT COALESCE(NULLIF(TRIM(title), ''), '未命名职位') AS title,
                   COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0
            GROUP BY title
            ORDER BY count DESC, title ASC
            LIMIT 20;
            """
        )
        title_options = [
            {"title": row.get("title", "") or TALENT_DEMAND_UNKNOWN_TITLE, "count": int(row.get("count", "0") or 0)}
            for row in title_options_rows
        ]

        match_mode = "all"
        title_filter = ""
        if title and not ignore_title_filter:
            exact_literal = mysql_string_literal(title)
            exact_total_rows = self.run_lengjing_query(
                f"""
                SELECT COUNT(*) AS total
                FROM lengjing.ylt_claw_jobs
                WHERE status = 1 AND delete_time = 0
                  AND TRIM(title) = {exact_literal};
                """
            )
            exact_total = int(exact_total_rows[0].get("total", "0") or 0) if exact_total_rows else 0
            if exact_total > 0:
                title_filter = f" AND TRIM(j.title) = {exact_literal}"
                match_mode = "exact"
            else:
                like_literal = mysql_string_literal(f"%{title}%")
                title_filter = f" AND j.title LIKE {like_literal}"
                match_mode = "fuzzy"
        elif title and ignore_title_filter:
            match_mode = "ignored_context_title"
        if has_position_filter:
            rel_filter = position_relation_filter_sql(position_ids, l1_ids, l2_ids, l3_ids)
            relation_join = f"""
            JOIN (
                SELECT DISTINCT job_id
                FROM lengjing.ylt_claw_job_position_relation
                WHERE {rel_filter}
            ) rel_filter ON rel_filter.job_id = j.id
            """
            match_mode = "structured_position"
        elif has_position_title_filter:
            title_clauses: list[str] = []
            matched_position_ids: list[int] = []
            for item in position_titles:
                clean_item = clean_recruitment_job_name(item) or item
                literal = mysql_string_literal(clean_item)
                like_literal = mysql_string_literal(f"%{clean_item}%")
                title_clauses.append(f"(TRIM(j2.title) = {literal} OR j2.title LIKE {like_literal})")
                position_rows = self.run_lengjing_query(
                    f"""
                    SELECT id
                    FROM lengjing.ylt_claw_positions
                    WHERE COALESCE(delete_time, 0) = 0
                      AND (TRIM(title) = {literal} OR title LIKE {like_literal});
                    """
                )
                for row in position_rows:
                    position_id = int(row.get("id") or 0)
                    if position_id > 0 and position_id not in matched_position_ids:
                        matched_position_ids.append(position_id)
            position_title_filter = " OR ".join(title_clauses) if title_clauses else "1=0"
            relation_position_filter = "0=1"
            if matched_position_ids:
                id_sql = sql_int_list(matched_position_ids)
                relation_position_filter = (
                    f"(rel.l1_position_id IN ({id_sql}) "
                    f"OR rel.l2_position_id IN ({id_sql}) "
                    f"OR rel.l3_position_id IN ({id_sql}))"
                )
            relation_join = f"""
            JOIN (
                SELECT j2.id AS job_id
                FROM lengjing.ylt_claw_jobs j2
                WHERE j2.status = 1 AND j2.delete_time = 0
                  AND ({position_title_filter})
                UNION
                SELECT rel.job_id
                FROM lengjing.ylt_claw_job_position_relation rel
                WHERE rel.match_confidence > 0
                  AND {relation_position_filter}
            ) rel_filter ON rel_filter.job_id = j.id
            """
            match_mode = "position_title_relation"
        else:
            relation_join = ""

        distribution_scope_where = talent_demand_scope_where_sql("j", province=province, region_provinces=region_provinces)
        rows = self.run_lengjing_query(
            f"""
            SELECT raw_province, raw_city, raw_county, attr_value, SUM(count) AS count
            FROM (
            SELECT COALESCE(NULLIF(TRIM(j.{field_name}), ''), '') AS attr_value,
                   COALESCE(NULLIF(TRIM(j.province), ''), '') AS raw_province,
                   COALESCE(NULLIF(TRIM(j.city), ''), '') AS raw_city,
                   COALESCE(NULLIF(TRIM(j.county), ''), '') AS raw_county,
                   COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs j
            {relation_join}
            WHERE j.status = 1 AND j.delete_time = 0
              {distribution_scope_where}
              {title_filter}
            GROUP BY raw_province, raw_city, raw_county, attr_value
            ) t
            GROUP BY raw_province, raw_city, raw_county, attr_value;
            """
        )

        scope_candidates: list[tuple[str, str, str, tuple[str, ...], str, str]] = []
        if province and city and district:
            scope_candidates.append((province, city, district, (), "district", "当前区县岗位样本不足，已回退到所选城市统计。"))
            scope_candidates.append((province, city, "", (), "city", "当前区县岗位样本不足，已回退到所选城市统计。"))
            scope_candidates.append((province, "", "", (), "province", "当前区县/城市岗位样本不足，已回退到所选省份统计。"))
        elif province and city:
            scope_candidates.append((province, city, "", (), "city", "当前城市岗位样本不足，已回退到所选省份统计。"))
            scope_candidates.append((province, "", "", (), "province", "当前城市岗位样本不足，已回退到所选省份统计。"))
        elif province:
            scope_candidates.append((province, "", "", (), "province", ""))
        elif region_provinces:
            scope_candidates.append(("", "", "", region_provinces, "region", ""))
        else:
            scope_candidates.append(("", "", "", (), "national", ""))

        selected_counts = {level: 0 for level in levels}
        selected_total = 0
        selected_scope_type = scope_candidates[0][4] if scope_candidates else "national"
        selected_filter_province = scope_candidates[0][0] if scope_candidates else ""
        selected_filter_city = scope_candidates[0][1] if scope_candidates else ""
        selected_filter_district = scope_candidates[0][2] if scope_candidates else ""
        selected_filter_regions = scope_candidates[0][3] if scope_candidates else ()
        fallback = ""
        fallback_reason = ""

        for index, (candidate_province, candidate_city, candidate_district, candidate_regions, scope_type, reason) in enumerate(scope_candidates):
            counts = {level: 0 for level in levels}
            total = 0
            for row in rows:
                if not job_row_matches_scope(row, candidate_province, candidate_city, candidate_district, candidate_regions):
                    continue
                count = int(row.get("count", "0") or 0)
                level = normalizer(row.get("attr_value", ""))
                counts[level] = counts.get(level, 0) + count
                total += count
            if total >= 20 or index == len(scope_candidates) - 1:
                selected_counts = counts
                selected_total = total
                selected_scope_type = scope_type
                selected_filter_province = candidate_province
                selected_filter_city = candidate_city
                selected_filter_district = candidate_district
                selected_filter_regions = candidate_regions
                if index > 0:
                    fallback = scope_type
                    fallback_reason = reason
                break

        distribution = [
            {
                "level": level,
                "count": selected_counts[level],
                "percent": round(selected_counts[level] * 100 / selected_total, 2) if selected_total else 0,
            }
            for level in levels
        ]
        by_position_rows = self.get_job_attribute_rows_by_position(
            raw_title=raw_title,
            raw_province=raw_province,
            raw_city=raw_city,
            raw_district=raw_district,
            raw_region=raw_region,
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
            field_name=field_name,
            levels=levels,
            normalizer=normalizer,
            row_label_map={
                "高中及以下": "高中及中专技校",
                "硕士及上": "硕士及以上",
            } if field_name == "qualification" else None,
        )

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {
                "title": title or None,
                "matchMode": match_mode,
                "region": scope["region"],
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "fallback": fallback or None,
                "fallbackReason": fallback_reason or None,
                "scopeType": selected_scope_type,
                f"{filter_name}Filter": {
                    "province": selected_filter_province or None,
                    "city": format_talent_demand_city_scope(selected_filter_city) if selected_filter_city else None,
                    "district": selected_filter_district or None,
                    "regionProvinces": list(selected_filter_regions),
                },
                "ignoredReportFilters": {
                    "title": title or None,
                    "positionTitles": position_titles,
                    "positionIds": position_ids,
                    "l1Ids": l1_ids,
                    "l2Ids": l2_ids,
                    "l3Ids": l3_ids,
                    "reason": "distribution follows report region/position context; independent title dropdown is ignored" if ignore_title_filter else None,
                } if ignore_title_filter else None,
                "positionFilter": {
                    "titles": position_titles,
                    "positionIds": position_ids,
                    "l1Ids": l1_ids,
                    "l2Ids": l2_ids,
                    "l3Ids": l3_ids,
                    "mode": "structured" if has_position_filter else ("positionTitle" if has_position_title_filter else "none"),
                },
            },
            "total": selected_total,
            "distribution": distribution,
            "rows": by_position_rows,
            "titleOptions": title_options,
        }

    def get_education_distribution(
        self,
        raw_title: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> dict[str, Any]:
        return self.get_job_attribute_distribution(
            raw_title=raw_title,
            raw_province=raw_province,
            raw_city=raw_city,
            raw_district=raw_district,
            raw_region=raw_region,
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
            field_name="qualification",
            levels=EDUCATION_DISTRIBUTION_LEVELS,
            normalizer=normalize_education_level,
            filter_name="education",
        )

    def get_salary_rows_by_position(
        self,
        *,
        raw_title: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> list[dict[str, Any]]:
        scope = normalize_talent_demand_scope(raw_region, raw_province, raw_city, raw_district)
        province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        fallback_threshold = 5
        scope_candidates: list[tuple[str, str, str, tuple[str, ...], str, str]] = []
        if province and city and district:
            scope_candidates.append((province, city, district, (), "district", ""))
            scope_candidates.append((province, city, "", (), "city", "当前区县该岗位薪资样本不足，已回退到所选城市口径。"))
            scope_candidates.append((province, "", "", (), "province", "当前区县/城市该岗位薪资样本不足，已回退到所选省份口径。"))
        elif province and city:
            scope_candidates.append((province, city, "", (), "city", ""))
            scope_candidates.append((province, "", "", (), "province", "当前城市该岗位薪资样本不足，已回退到所选省份口径。"))
        elif province:
            scope_candidates.append((province, "", "", (), "province", ""))
        elif region_provinces:
            scope_candidates.append(("", "", "", region_provinces, "region", ""))
        else:
            scope_candidates.append(("", "", "", (), "national", ""))
        specs = self.selected_position_row_specs(
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
            raw_title=raw_title,
        )
        label_map = {
            "2k以下": "2000以下",
            "2-4k": "2000-4000",
            "4-6k": "4000-6000",
            "6-8k": "6000-8000",
            "8-10k": "8000-10000",
            "10-15k": "1.0-1.5万",
            "15-20k": "1.5-2.0万",
            "20k以上": "2.0万以上",
        }
        output: list[dict[str, Any]] = []
        for spec in specs:
            rel_filter_sql = spec["relationFilterSql"]
            if spec["mode"] == "structured":
                relation_join = f"""
                JOIN (
                    SELECT DISTINCT rel.job_id
                    FROM lengjing.ylt_claw_job_position_relation rel
                    WHERE rel.match_confidence > 0
                      AND {rel_filter_sql}
                ) rel_filter ON rel_filter.job_id = j.id
                """
            else:
                relation_join = f"""
                JOIN (
                    SELECT j2.id AS job_id
                    FROM lengjing.ylt_claw_jobs j2
                    WHERE j2.status = 1 AND j2.delete_time = 0
                      AND {spec["jobTitleFilterSqlJ2"]}
                    UNION
                    SELECT rel.job_id
                    FROM lengjing.ylt_claw_job_position_relation rel
                    WHERE rel.match_confidence > 0
                      AND {spec["relationPositionFilterSql"]}
                ) rel_filter ON rel_filter.job_id = j.id
                """
            title_filter = ""
            rows = self.run_lengjing_query(
                f"""
                SELECT raw_province, raw_city, raw_county, band, SUM(count) AS count
                FROM (
                  SELECT COALESCE(NULLIF(TRIM(j.province), ''), '') AS raw_province,
                         COALESCE(NULLIF(TRIM(j.city), ''), '') AS raw_city,
                         COALESCE(NULLIF(TRIM(j.county), ''), '') AS raw_county,
                         CASE
                           WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 2000 THEN '2k以下'
                           WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 4000 THEN '2-4k'
                           WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 6000 THEN '4-6k'
                           WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 8000 THEN '6-8k'
                           WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 10000 THEN '8-10k'
                           WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 15000 THEN '10-15k'
                           WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 20000 THEN '15-20k'
                           ELSE '20k以上'
                         END AS band,
                         COUNT(*) AS count
                  FROM lengjing.ylt_claw_jobs j
                  {relation_join}
                  WHERE j.status = 1 AND j.delete_time = 0
                    AND j.salary_min_yuan IS NOT NULL AND j.salary_min_yuan > 0
                    {title_filter}
                  GROUP BY raw_province, raw_city, raw_county, band
                ) t
                GROUP BY raw_province, raw_city, raw_county, band;
                """
            )
            original_total = 0
            selected_total = 0
            selected_counts = {level: 0 for level in SALARY_DISTRIBUTION_LEVELS}
            selected_scope = scope_candidates[0]
            fallback_reason = ""
            for index, candidate in enumerate(scope_candidates):
                candidate_province, candidate_city, candidate_district, candidate_regions, _scope_type, reason = candidate
                counts = {level: 0 for level in SALARY_DISTRIBUTION_LEVELS}
                total = 0
                for row in rows:
                    if not job_row_matches_scope(row, candidate_province, candidate_city, candidate_district, candidate_regions):
                        continue
                    count = int(row.get("count", "0") or 0)
                    band = (row.get("band", "") or "").strip()
                    if band in counts:
                        counts[band] += count
                    total += count
                if index == 0:
                    original_total = total
                if total >= fallback_threshold or index == len(scope_candidates) - 1:
                    selected_total = total
                    selected_counts = counts
                    selected_scope = candidate
                    fallback_reason = reason if index > 0 else ""
                    break
            selected_province, selected_city, selected_district, selected_regions, selected_scope_type, _ = selected_scope
            buckets = {label_map[level]: selected_counts[level] for level in SALARY_DISTRIBUTION_LEVELS}
            pct = {
                label_map[level]: round(selected_counts[level] * 100 / selected_total, 2) if selected_total else 0
                for level in SALARY_DISTRIBUTION_LEVELS
            }
            output.append({
                "jobName": spec["jobName"],
                "positionTitle": spec["positionTitle"],
                "positionId": spec.get("positionId"),
                "positionLevel": spec.get("level"),
                "total": selected_total,
                "originalTotal": original_total,
                "buckets": buckets,
                "pct": pct,
                "sampleTooSmall": selected_total < 20,
                "fallbackLevel": selected_scope_type,
                "fallbackReason": fallback_reason or None,
                "rowScope": {
                    "province": selected_province or None,
                    "city": format_talent_demand_city_scope(selected_city) if selected_city else None,
                    "district": selected_district or None,
                    "regionProvinces": list(selected_regions),
                },
                "matchMode": spec["mode"],
                "source": {
                    "mode": spec["mode"],
                    "positionId": spec.get("positionId"),
                    "level": spec.get("level"),
                },
            })
        return output

    def get_salary_distribution(
        self,
        raw_title: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> dict[str, Any]:
        title = (raw_title or "").strip()
        scope = normalize_talent_demand_scope(raw_region, raw_province, raw_city, raw_district)
        province = str(scope["province"])
        city = str(scope["city"])
        district = str(scope["district"])
        region_provinces = tuple(scope["regionProvinces"])
        scope_where = talent_demand_scope_where_sql(
            "j",
            province=province,
            city=city,
            district=district,
            region_provinces=region_provinces,
        )
        unknown_title = TALENT_DEMAND_UNKNOWN_TITLE
        position_ids = split_query_ints(raw_position_ids)
        l1_ids = split_query_ints(raw_l1_ids)
        l2_ids = split_query_ints(raw_l2_ids)
        l3_ids = split_query_ints(raw_l3_ids)
        position_titles = split_query_list(raw_position_titles)

        title_options_rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(title), ''), {mysql_string_literal(unknown_title)}) AS title,
                   COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs j
            WHERE j.status = 1 AND j.delete_time = 0{scope_where}
            GROUP BY title
            ORDER BY count DESC, title ASC
            LIMIT 20;
            """
        )
        title_options = [
            {"title": row.get("title", "") or unknown_title, "count": int(row.get("count", "0") or 0)}
            for row in title_options_rows
        ]

        match_mode = "all"
        where_clause = (
            "j.status = 1 AND j.delete_time = 0 "
            "AND j.salary_min_yuan IS NOT NULL AND j.salary_min_yuan > 0"
            f"{scope_where}"
        )
        if title or position_titles or position_ids or l1_ids or l2_ids or l3_ids:
            match_mode = "all_industry_ignored_position"

        rows = self.run_lengjing_query(
            f"""
            SELECT
              CASE
                WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 2000 THEN '2k以下'
                WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 4000 THEN '2-4k'
                WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 6000 THEN '4-6k'
                WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 8000 THEN '6-8k'
                WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 10000 THEN '8-10k'
                WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 15000 THEN '10-15k'
                WHEN (j.salary_min_yuan + IFNULL(j.salary_max_yuan, j.salary_min_yuan)) / 2 < 20000 THEN '15-20k'
                ELSE '20k以上'
              END AS band,
              COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs j
            WHERE {where_clause}
            GROUP BY band;
            """
        )
        counts = {level: 0 for level in SALARY_DISTRIBUTION_LEVELS}
        total = 0
        for row in rows:
            count = int(row.get("count", "0") or 0)
            band = (row.get("band", "") or "").strip()
            if band in counts:
                counts[band] += count
            total += count

        distribution = [
            {
                "level": level,
                "count": counts[level],
                "percent": round(counts[level] * 100 / total, 2) if total else 0,
            }
            for level in SALARY_DISTRIBUTION_LEVELS
        ]
        by_position_rows = self.get_salary_rows_by_position(
            raw_title=raw_title,
            raw_province=raw_province,
            raw_city=raw_city,
            raw_district=raw_district,
            raw_region=raw_region,
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
        )

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {
                "title": None,
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
                "district": district or None,
                "region": scope["region"],
                "matchMode": match_mode,
                "salaryFilter": {
                    "province": province or None,
                    "city": format_talent_demand_city_scope(city) if city else None,
                    "district": district or None,
                    "regionProvinces": list(region_provinces),
                    "policy": "selected_scope_all_industry",
                },
                "ignoredReportFilters": {
                    "title": title or None,
                    "positionTitles": position_titles,
                    "positionIds": position_ids,
                    "l1Ids": l1_ids,
                    "l2Ids": l2_ids,
                    "l3Ids": l3_ids,
                    "city": format_talent_demand_city_scope(str(scope["city"])) if scope["city"] else None,
                    "district": str(scope["district"]) or None,
                    "reason": "salary distribution follows selected region/province scope and all-industry scope; job and city/district filters are ignored",
                } if title or position_titles or position_ids or l1_ids or l2_ids or l3_ids or scope["city"] or scope["district"] else None,
            },
            "total": total,
            "distribution": distribution,
            "rows": by_position_rows,
            "titleOptions": title_options,
        }

    def get_salary_tier(self, raw_province: str | None = None) -> dict[str, Any]:
        province = _resolve_salary_province(raw_province)
        province_filter = talent_demand_province_where_clause(province)
        unknown_title = TALENT_DEMAND_UNKNOWN_TITLE
        title_rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(title), ''), {mysql_string_literal(unknown_title)}) AS title,
                   COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0{province_filter}
            GROUP BY title
            ORDER BY count DESC, title ASC
            LIMIT 20;
            """
        )
        title_options = [
            {"title": row.get("title", "") or unknown_title, "count": int(row.get("count", "0") or 0)}
            for row in title_rows
        ]

        def tier_of(exp: str) -> str:
            exp = (exp or "").strip()
            if not exp or "不限" in exp or "无经验" in exp or "应届" in exp:
                return "entry"
            if "5-10" in exp or "10年" in exp or "10年以上" in exp:
                return "senior"
            if "3-5" in exp:
                return "mid"
            return "entry"

        def fmt_wan(low: float, high: float) -> str:
            if low <= 0 and high <= 0:
                return "数据空白"
            lo = low * 12 / 10000.0
            hi = high * 12 / 10000.0
            return f"{lo:.0f}-{hi:.0f}万"

        def range_p15_p85(values: list[float]) -> tuple[float, float]:
            if not values:
                return (0.0, 0.0)
            ordered = sorted(values)
            n = len(ordered)
            lo_idx = max(0, int(n * 0.15))
            hi_idx = min(n - 1, int(n * 0.85))
            return (ordered[lo_idx], ordered[hi_idx])

        rows = []
        for opt in title_options:
            title = opt["title"]
            literal = mysql_string_literal(title)
            sal_rows = self.run_lengjing_query(
                f"""
                SELECT experience,
                       (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 AS avg_sal
                FROM lengjing.ylt_claw_jobs
                WHERE status = 1 AND delete_time = 0{province_filter}
                  AND TRIM(title) = {literal}
                  AND salary_min_yuan IS NOT NULL AND salary_min_yuan > 0;
                """
            )
            buckets: dict[str, list[float]] = {"entry": [], "mid": [], "senior": []}
            for r in sal_rows:
                try:
                    sal = float(r.get("avg_sal", 0) or 0)
                except (TypeError, ValueError):
                    sal = 0.0
                if sal > 0:
                    buckets[tier_of(r.get("experience", ""))].append(sal)

            entry_lo, entry_hi = range_p15_p85(buckets["entry"])
            mid_lo, mid_hi = range_p15_p85(buckets["mid"])
            senior_lo, senior_hi = range_p15_p85(buckets["senior"])
            growth = "3-5" if buckets["senior"] else ("4-6" if buckets["mid"] else "3-5")
            rows.append({
                "title": title,
                "count": opt["count"],
                "entrySalary": fmt_wan(entry_lo, entry_hi),
                "midSalary": fmt_wan(mid_lo, mid_hi) if buckets["mid"] else "数据空白",
                "seniorSalary": fmt_wan(senior_lo, senior_hi) if buckets["senior"] else "数据空白",
                "growthYears": growth,
            })

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {"province": province or None},
            "rows": rows,
            "titleOptions": title_options,
        }

    def get_experience_distribution(
        self,
        raw_title: str | None = None,
        raw_province: str | None = None,
        raw_city: str | None = None,
        raw_district: str | None = None,
        raw_region: str | None = None,
        raw_position_titles: str | None = None,
        raw_position_ids: str | None = None,
        raw_l1_ids: str | None = None,
        raw_l2_ids: str | None = None,
        raw_l3_ids: str | None = None,
    ) -> dict[str, Any]:
        return self.get_job_attribute_distribution(
            raw_title=raw_title,
            raw_province=raw_province,
            raw_city=raw_city,
            raw_district=raw_district,
            raw_region=raw_region,
            raw_position_titles=raw_position_titles,
            raw_position_ids=raw_position_ids,
            raw_l1_ids=raw_l1_ids,
            raw_l2_ids=raw_l2_ids,
            raw_l3_ids=raw_l3_ids,
            field_name="experience",
            levels=EXPERIENCE_DISTRIBUTION_LEVELS,
            normalizer=normalize_experience_level,
            filter_name="experience",
        )

    def get_recruitment_painpoint(self) -> dict[str, Any]:
        rows = self.run_lengjing_query(
            """
            SELECT metric_key,
                   JSON_UNQUOTE(JSON_EXTRACT(metric_value, '$')) AS metric_value,
                   DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i:%s') AS updated_at
            FROM lengjing.ylt_recruitment_painpoint
            ORDER BY metric_key;
            """
        )
        metrics: dict[str, Any] = {}
        updated_at = ""
        for row in rows:
            metric_key = row.get("metric_key", "")
            if not metric_key:
                continue
            try:
                metrics[metric_key] = json.loads(row.get("metric_value", "") or "{}")
            except ValueError:
                metrics[metric_key] = row.get("metric_value", "")
            row_updated_at = row.get("updated_at", "")
            if row_updated_at > updated_at:
                updated_at = row_updated_at
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "updatedAt": updated_at,
            "source": {
                "database": "lengjing",
                "table": "ylt_recruitment_painpoint",
            },
            "metrics": metrics,
        }

    def get_graduate_skill_gap(self) -> dict[str, Any]:
        rows = self.run_lengjing_query(
            """
            SELECT metric_key,
                   JSON_UNQUOTE(JSON_EXTRACT(metric_value, '$')) AS metric_value,
                   DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i:%s') AS updated_at
            FROM lengjing.ylt_graduate_skill_gap
            ORDER BY metric_key;
            """
        )
        metrics: dict[str, Any] = {}
        updated_at = ""
        for row in rows:
            metric_key = row.get("metric_key", "")
            if not metric_key:
                continue
            try:
                metrics[metric_key] = json.loads(row.get("metric_value", "") or "{}")
            except ValueError:
                metrics[metric_key] = row.get("metric_value", "")
            row_updated_at = row.get("updated_at", "")
            if row_updated_at > updated_at:
                updated_at = row_updated_at
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "updatedAt": updated_at,
            "source": {
                "database": "lengjing",
                "table": "ylt_graduate_skill_gap",
            },
            "metrics": metrics,
        }

    def get_urgent_talent_types(self) -> dict[str, Any]:
        rows = self.run_lengjing_query(
            """
            SELECT metric_key,
                   JSON_UNQUOTE(JSON_EXTRACT(metric_value, '$')) AS metric_value,
                   DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i:%s') AS updated_at
            FROM lengjing.ylt_urgent_talent_types
            ORDER BY metric_key;
            """
        )
        metrics: dict[str, Any] = {}
        updated_at = ""
        for row in rows:
            metric_key = row.get("metric_key", "")
            if not metric_key:
                continue
            try:
                metrics[metric_key] = json.loads(row.get("metric_value", "") or "{}")
            except ValueError:
                metrics[metric_key] = row.get("metric_value", "")
            row_updated_at = row.get("updated_at", "")
            if row_updated_at > updated_at:
                updated_at = row_updated_at
        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "updatedAt": updated_at,
            "source": {
                "database": "lengjing",
                "table": "ylt_urgent_talent_types",
            },
            "metrics": metrics,
        }

    def build_survey_purpose_prompt(self, region: str, major_name: str, school_name: str) -> str:
        replacements = {
            "{{region}}": region,
            "{{major_name}}": major_name,
            "{{school_name}}": school_name,
            "{{background_keywords}}": SURVEY_PURPOSE_BACKGROUND_KEYWORDS,
            "{{use_cases}}": SURVEY_PURPOSE_USE_CASES,
        }
        prompt = SURVEY_PURPOSE_PROMPT_TEMPLATE
        for key, value in replacements.items():
            prompt = prompt.replace(key, value)
        return prompt

    def load_survey_purpose_cache(
        self,
        region: str,
        major_name: str,
        grade_label: str,
        school_name: str,
        province: str = "",
        city: str = "",
        district: str = "",
    ) -> dict[str, Any] | None:
        cache_path = self.survey_purpose_cache_path()
        if not cache_path.exists():
            return None
        payload = json.loads(read_text(cache_path))
        if payload.get("templateVersion") != "fixed-2026-06-16":
            return None
        params = payload.get("params") or {}
        expected = {
            "region": region,
            "province": province,
            "city": city,
            "district": district,
            "gradeLabel": grade_label,
            "majorName": major_name,
            "schoolName": school_name,
        }
        if params != expected:
            return None
        payload["cacheHit"] = True
        payload["cachePath"] = str(cache_path)
        return payload

    def load_regional_policy_cache(self, province: str, city: str, district: str = "") -> dict[str, Any] | None:
        cache_path = self.regional_policy_cache_path()
        if not cache_path.exists():
            return None
        try:
            payload = json.loads(read_text(cache_path))
        except (OSError, json.JSONDecodeError):
            return None
        entries = payload.get("entries") if isinstance(payload, dict) else {}
        cached = entries.get(regional_policy_cache_key(province, city, district)) if isinstance(entries, dict) else None
        if not isinstance(cached, dict):
            return None
        cached["cacheHit"] = True
        cached["cachePath"] = str(cache_path)
        return cached

    def save_regional_policy_cache(self, province: str, city: str, district: str, payload: dict[str, Any]) -> None:
        cache_path = self.regional_policy_cache_path()
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            stored = json.loads(read_text(cache_path)) if cache_path.exists() else {}
        except (OSError, json.JSONDecodeError):
            stored = {}
        if not isinstance(stored, dict):
            stored = {}
        entries = stored.get("entries")
        if not isinstance(entries, dict):
            entries = {}
        entries[regional_policy_cache_key(province, city, district)] = payload
        stored["entries"] = entries
        stored["updatedAt"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        cache_path.write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")

    def regional_policy_queries(self, province: str, city: str, district: str = "") -> list[str]:
        province_short = re.sub(r"(省|市|壮族自治区|回族自治区|维吾尔自治区|自治区|特别行政区)$", "", province)
        region_terms = [province, province_short]
        if city:
            region_terms.extend([format_talent_demand_city_scope(city), city])
        if district:
            region_terms.append(district)
        queries: list[str] = []
        for region in [item for item in region_terms if item]:
            queries.extend(
                [
                    f"site:gov.cn {region} 低空经济 政策",
                    f"site:gov.cn {region} 低空经济 行动方案 通知",
                    f"site:gov.cn {region} 无人机 通用航空 政策",
                ]
            )
        deduped: list[str] = []
        seen: set[str] = set()
        for query in queries:
            if query not in seen:
                seen.add(query)
                deduped.append(query)
        return deduped[:8]

    def fetch_regional_policy_sources(self, province: str, city: str, district: str = "") -> list[dict[str, Any]]:
        urls: list[str] = []
        seen_urls: set[str] = set()
        for url in regional_policy_seed_urls(province, city, district):
            key = re.sub(r"[?#].*$", "", url).rstrip("/").lower()
            if key not in seen_urls:
                seen_urls.add(key)
                urls.append(url)
        for query in self.regional_policy_queries(province, city, district):
            for url in regional_search_result_urls(query, timeout=self.args.link_timeout):
                key = re.sub(r"[?#].*$", "", url).rstrip("/").lower()
                if key not in seen_urls:
                    seen_urls.add(key)
                    urls.append(url)
        sources: list[dict[str, Any]] = []
        seen_titles: set[str] = set()
        for url in urls[:24]:
            try:
                html_text = fetch_url_text(url, timeout=self.args.link_timeout, max_bytes=500000)
            except Exception:
                continue
            text = strip_nav_noise(strip_html_tags(html_text))
            if len(text) < 120:
                continue
            title = regional_policy_title_from_text(extract_page_title(html_text) or extract_page_title(text), text)
            if not title or not is_valid_regional_policy_candidate(title, text, province, city, url, district):
                continue
            title_key = re.sub(r"[《》〈〉「」『』“”\"'()\[\]（）\s，,。；;：:、·.!！?？\-－—_]", "", title)
            if title_key in seen_titles:
                continue
            seen_titles.add(title_key)
            department, department_source, department_confidence = extract_regional_policy_department(title, text, province, city)
            if not city and is_municipal_regional_policy_source(title, department, province):
                continue
            policy_level = regional_policy_level_for(title, text, province, city)
            source = {
                "title": title.strip("《》"),
                "department": department,
                "department_source": department_source,
                "department_confidence": department_confidence,
                "publish_time": extract_publish_date(text),
                "url": url,
                "region": district or (format_talent_demand_city_scope(city) if policy_level == "city" and city else province),
                "policy_level": policy_level,
                "focus_content": regional_policy_focus_content(text),
                "source_content": strip_policy_summary_noise(text[:1800]),
            }
            sources.append(source)
        return sorted(
            sources,
            key=lambda item: (
                0 if item.get("policy_level") == "province" else 1,
                -policy_date_score(str(item.get("publish_time") or "")),
                str(item.get("title") or ""),
            ),
            reverse=False,
        )[:REGIONAL_POLICY_SOURCE_LIMIT]

    def get_regional_policy_background(
        self,
        raw_province: str,
        raw_city: str,
        raw_district: str = "",
        refresh: bool = False,
        raw_region: str = "",
    ) -> dict[str, Any]:
        requested_province = raw_province
        inferred_province = ""
        if not (raw_province or "").strip():
            inferred_province = infer_regional_policy_province(raw_city, raw_district, raw_region)
            raw_province = inferred_province
        raw_region_for_scope = "" if inferred_province and PROVINCE_SHORT_TO_FULL.get((raw_region or "").strip(), (raw_region or "").strip()) == inferred_province else raw_region
        area_scope = normalize_report_scope(raw_region_for_scope, raw_province, raw_city, raw_district)
        if not area_scope["province"] and area_scope["regionProvinces"]:
            paragraph = f"{area_scope['scopeLabel']}区域政策背景暂未聚合到单段内容：后端已识别该大区包含省份，需选择具体省/市后抓取省市低空经济政策，避免把大区名误当作发文地区。"
            return {
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "acceptedParams": ["region", "region_area", "area", "province", "city", "district", "refresh"],
                "requiredParams": ["province"],
                "receivedParams": {
                    "region": raw_region or None,
                    "province": requested_province or None,
                    "city": raw_city or None,
                    "district": raw_district or None,
                    "inferredProvince": inferred_province or None,
                },
                "filter": {
                    "region": area_scope["region"],
                    "province": None,
                    "city": None,
                    "district": None,
                    "regionProvinces": list(area_scope["regionProvinces"]),
                    "scopeLabel": area_scope["scopeLabel"],
                },
                "regional_policy_background": paragraph,
                "regionalPolicyBackground": paragraph,
                "regional_policy_sources": [],
                "regionalPolicySources": [],
                "sourcePolicyCount": 0,
                "cacheHit": False,
                "cachePath": str(self.regional_policy_cache_path()),
                "rules": {
                    "scope": "region=七大区时只作为聚合区域，不把华北/华东等大区名当作省名；省市政策抓取需 province/city。",
                    "allowedSources": "选择具体省/市后抓取当地官方 .gov.cn 政策页。",
                    "excluded": "全国概述、其他大区、模型猜测、新闻、解读、招商和产业现状。",
                },
            }
        province, city, district = normalize_regional_policy_region(raw_province, raw_city, raw_district)
        if not province:
            region_label = area_scope["scopeLabel"] if area_scope["region"] == REPORT_REGION_ALL else "当前区域"
            paragraph = f"区域背景未生成：{region_label}口径未传入具体省份，后端不会回退到其他省市。"
            return {
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "acceptedParams": ["region", "region_area", "area", "province", "city", "district", "refresh"],
                "requiredParams": ["province"],
                "receivedParams": {
                    "region": raw_region or None,
                    "province": requested_province or None,
                    "city": raw_city or None,
                    "district": raw_district or None,
                    "inferredProvince": inferred_province or None,
                },
                "filter": {"region": area_scope["region"], "province": None, "city": city or None, "district": district or None, "scopeLabel": area_scope["scopeLabel"]},
                "regional_policy_background": paragraph,
                "regionalPolicyBackground": paragraph,
                "regional_policy_sources": [],
                "regionalPolicySources": [],
                "sourcePolicyCount": 0,
                "cacheHit": False,
                "cachePath": str(self.regional_policy_cache_path()),
                "rules": {
                    "scope": "只使用用户通过 API 传入的 province/city/district；province 缺失不回退。",
                    "allowedSources": "当前传入省市区相关官方 .gov.cn 政策页。",
                    "excluded": "全国概述、其他省市、院校默认地区、IP、历史缓存、模型猜测、新闻、解读、招商和产业现状。",
                },
            }
        entry = local_regional_policy_background_entry(province)
        store = load_local_regional_policy_background_store()
        if entry is None:
            paragraph = f"区域背景未生成：本地省级政策文本库未包含{province}，后端不会回退全国、不会现爬现写或编造内容。"
            return {
                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                "filter": {
                    "province": province,
                    "city": None,
                    "district": None,
                    "scopeLabel": province,
                },
                "regional_policy_background": paragraph,
                "regionalPolicyBackground": paragraph,
                "regional_policy_sources": [],
                "regionalPolicySources": [],
                "sourcePolicyCount": 0,
                "cacheHit": False,
                "cachePath": None,
                "missingProvince": province,
                "availableProvinceCount": len(store.get("regions") or {}),
                "dataPath": str(REGIONAL_POLICY_BACKGROUND_DATA_FILE),
                "source": {
                    "type": "local_txt_json",
                    "path": str(REGIONAL_POLICY_BACKGROUND_DATA_FILE),
                    "matchedProvince": None,
                },
                "rules": {
                    "scope": "区域背景固定按用户传入 province 的省级口径匹配本地 JSON；city/district 仅作为接收上下文，不参与政策内容匹配。",
                    "allowedSources": "仅使用项目内从区域政策 TXT 解析生成的省级政策背景 JSON。",
                    "excluded": "全国回退、实时爬取、缓存旧文案、模型生成、其他省市内容。",
                },
            }

        matched_province = str(entry.get("_matchedProvince") or province)
        paragraph = str(entry.get("content") or "").strip()
        paragraphs = entry.get("paragraphs") if isinstance(entry.get("paragraphs"), list) else []
        payload = {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "filter": {
                "province": matched_province,
                "city": None,
                "district": None,
                "scopeLabel": matched_province,
            },
            "regional_policy_background": paragraph,
            "regionalPolicyBackground": paragraph,
            "regionalPolicyParagraphs": [str(item) for item in paragraphs if str(item).strip()],
            "regional_policy_sources": [
                {
                    "title": f"{matched_province}区域政策背景",
                    "department": "本地政策文本库",
                    "publish_time": "",
                    "region": matched_province,
                    "policy_level": "province",
                    "focus_content": paragraph[:160],
                    "source_type": "local_txt_json",
                    "source_path": str(REGIONAL_POLICY_BACKGROUND_DATA_FILE),
                }
            ],
            "regionalPolicySources": [
                {
                    "title": f"{matched_province}区域政策背景",
                    "department": "本地政策文本库",
                    "publish_time": "",
                    "region": matched_province,
                    "policy_level": "province",
                    "focus_content": paragraph[:160],
                    "source_type": "local_txt_json",
                    "source_path": str(REGIONAL_POLICY_BACKGROUND_DATA_FILE),
                }
            ],
            "sourcePolicyCount": 1,
            "cacheHit": False,
            "cachePath": None,
            "dataPath": str(REGIONAL_POLICY_BACKGROUND_DATA_FILE),
            "source": {
                "type": "local_txt_json",
                "path": str(REGIONAL_POLICY_BACKGROUND_DATA_FILE),
                "matchedProvince": matched_province,
                "provinceCount": len(store.get("regions") or {}),
                "runtimeDependsOnDesktopPath": False,
            },
            "rules": {
                "scope": "区域背景固定按 province 省级口径从本地 JSON 精确匹配；city/district 仅作为接收上下文，不改变政策内容。",
                "allowedSources": "仅使用项目内从区域政策 TXT 解析生成的省级政策背景 JSON。",
                "excluded": "全国回退、实时爬取、缓存旧文案、模型生成、其他省市内容。",
            },
        }
        return payload

    def get_survey_purpose(
        self,
        region: str,
        major_name: str,
        school_name: str,
        refresh: bool,
        grade_label: str = "",
        province: str = "",
        city: str = "",
        district: str = "",
    ) -> dict[str, Any]:
        region_label = build_survey_purpose_region_label(province, city, district, region)
        major = (major_name or "").strip() or "相关专业"
        grade = (grade_label or "").strip() or "相关层次"
        if not refresh:
            cached = self.load_survey_purpose_cache(region_label, major, grade, school_name, province, city, district)
            if cached is not None:
                return cached

        with self.lock:
            if not refresh:
                cached = self.load_survey_purpose_cache(region_label, major, grade, school_name, province, city, district)
                if cached is not None:
                    return cached

            text = build_survey_purpose_text(region_label, grade, major)
            payload = {
                "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
                "templateVersion": "fixed-2026-06-16",
                "generatedBy": "fixed_template",
                "params": {
                    "region": region_label,
                    "province": province,
                    "city": city,
                    "district": district,
                    "gradeLabel": grade,
                    "majorName": major,
                    "schoolName": school_name,
                },
                "text": text,
                "paragraphs": [text],
                "cacheHit": False,
                "cachePath": str(self.survey_purpose_cache_path()),
            }
            cache_path = self.survey_purpose_cache_path()
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return payload

    def seconds_until_next_run(self) -> int:
        now = time.localtime()
        target = time.mktime((now.tm_year, now.tm_mon, now.tm_mday, self.args.schedule_hour, 0, 0, now.tm_wday, now.tm_yday, now.tm_isdst))
        if time.time() >= target:
            target += 24 * 60 * 60
        return max(0, int(target - time.time()))

    def next_run_at(self) -> str:
        return self.format_time(time.time() + self.seconds_until_next_run()) or ""

    def load_store_payload(self) -> dict[str, Any] | None:
        store_path = self.store_path()
        if not store_path.exists():
            return None
        payload = json.loads(read_text(store_path))
        payload["cacheHit"] = True
        payload["storePath"] = str(store_path)
        self.cached_payload = payload
        self.cached_at = time.time()
        return payload

    def attach_regional_policy_background(
        self,
        payload: dict[str, Any],
        raw_province: str = "",
        raw_city: str = "",
        raw_district: str = "",
        refresh: bool = False,
        raw_region: str = "",
    ) -> dict[str, Any]:
        if not (raw_province or raw_city or raw_district or raw_region):
            regional_payload = self.get_regional_policy_background("", "", "", refresh=False, raw_region="")
        else:
            regional_payload = self.get_regional_policy_background(raw_province, raw_city, raw_district, refresh=refresh, raw_region=raw_region)
        return {
            **payload,
            "regional_policy_background": regional_payload.get("regional_policy_background") or "",
            "regionalPolicyBackground": regional_payload.get("regionalPolicyBackground") or regional_payload.get("regional_policy_background") or "",
            "regional_policy_sources": regional_payload.get("regional_policy_sources") or [],
            "regionalPolicySources": regional_payload.get("regionalPolicySources") or regional_payload.get("regional_policy_sources") or [],
            "regionalPolicyFilter": regional_payload.get("filter") or {},
            "regionalPolicyRules": regional_payload.get("rules") or {},
            "regionalPolicyCacheHit": regional_payload.get("cacheHit", False),
            "regionalPolicyGeneratedAt": regional_payload.get("generatedAt"),
        }

    def get_public_policy_store(self, raw_province: str = "", raw_city: str = "", raw_district: str = "", refresh_regional: bool = False, raw_region: str = "") -> dict[str, Any]:
        payload = self.load_store_payload() or {}
        payload = normalize_policy_store_payload(payload) if payload else {}
        tables = payload.get("policyTables") or []
        if not tables:
            tables = payload.get("storePolicyTables") or []
        normalized_tables = []
        for table in tables:
            rows = []
            for row in table.get("rows", []):
                urls = row.get("urls") or []
                if isinstance(urls, str):
                    urls = [urls] if urls else []
                rows.append({**row, "urls": urls})
            normalized_tables.append({**table, "rows": rows})
        public_payload = {
            "paragraphs": payload.get("paragraphs") or [],
            "policyTables": normalized_tables,
            "tablePolicies": payload.get("tablePolicies") or normalized_tables,
            "normalizedPolicies": payload.get("normalizedPolicies") or [],
            "policyCount": sum(len(table.get("rows", [])) for table in normalized_tables),
            "storePolicyCount": payload.get("storePolicyCount", payload.get("policyCount", 0)),
            "generatedAt": payload.get("generatedAt"),
            "storeUpdatedAt": payload.get("storeUpdatedAt"),
            "dedupe": payload.get("dedupe") or {},
            "cacheHit": True,
        }
        return self.attach_regional_policy_background(public_payload, raw_province, raw_city, raw_district, refresh=refresh_regional, raw_region=raw_region)

    def get_admin_status(self) -> dict[str, Any]:
        store_path = self.store_path()
        payload = self.load_store_payload() if store_path.exists() else None
        table_counts = [
            {"title": table.get("title", ""), "count": len(table.get("rows", []))}
            for table in (payload or {}).get("storePolicyTables") or (payload or {}).get("policyTables", [])
        ]
        return {
            "ok": True,
            "service": {
                "host": self.args.host,
                "port": self.args.port,
                "startedAt": self.format_time(self.started_at),
                "uptimeSeconds": int(time.time() - self.started_at),
                "model": self.args.model,
                "baseUrl": self.args.base_url,
                "outputDir": str(Path(self.args.output_dir)),
                "storePath": str(store_path),
                "storeExists": store_path.exists(),
                "scheduleHour": self.args.schedule_hour,
                "nextRunSeconds": self.seconds_until_next_run(),
                "nextRunAt": self.next_run_at(),
                "displayRowsPerCategory": POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT,
                "storeRowsPerCategory": POLICY_STORE_ROWS_PER_CATEGORY_LIMIT,
                "forceBatched": os.getenv("POLICY_FORCE_BATCHED_LLM", "0") == "1",
                "apiKeyConfigured": bool(os.getenv(self.args.api_key_env)),
            },
            "store": {
                "generatedAt": (payload or {}).get("generatedAt"),
                "storeUpdatedAt": (payload or {}).get("storeUpdatedAt"),
                "policyCount": (payload or {}).get("policyCount", 0),
                "storePolicyCount": (payload or {}).get("storePolicyCount", 0),
                "tableCounts": table_counts,
            },
            "workflow": self.get_workflow_status()["workflow"],
            "scripts": {
                "promptPath": str(Path(self.args.prompt)),
                "workflowScript": str(SCRIPT_DIR / "policy_content_workflow.py"),
                "serverScript": str(SCRIPT_DIR / "policy_content_server.py"),
                "startScript": str(SCRIPT_DIR / "start_policy_content_server.ps1"),
            },
        }

    def get_workflow_status(self) -> dict[str, Any]:
        with self.workflow_state_lock:
            workflow = {
                "status": "running" if self.workflow_running else "idle",
                "running": self.workflow_running,
                "jobId": self.workflow_job_id,
                "trigger": self.workflow_trigger,
                "startedAt": self.format_time(self.workflow_started_at),
                "finishedAt": self.format_time(self.workflow_finished_at),
                "error": self.workflow_error,
                "steps": list(self.workflow_steps[-50:]),
            }
        return {"ok": True, "workflow": workflow}

    def begin_workflow_job(self, job_id: str, trigger: str) -> tuple[bool, str | None]:
        with self.workflow_state_lock:
            if self.workflow_running or self.lock.locked():
                return False, self.workflow_job_id
            now = time.time()
            self.workflow_running = True
            self.workflow_job_id = job_id
            self.workflow_trigger = trigger
            self.workflow_started_at = now
            self.workflow_finished_at = None
            self.workflow_error = None
            self.workflow_steps = [
                {
                    "step": "generate",
                    "status": "queued",
                    "message": "工作流已排队，准备生成政策内容",
                    "at": self.format_time(now),
                }
            ]
            return True, None

    def record_workflow_step(self, payload: dict[str, Any]) -> None:
        step = {
            "step": payload.get("step", "workflow"),
            "status": payload.get("status", "running"),
            "message": payload.get("message", ""),
            "at": self.format_time(time.time()),
        }
        for key in ("keptRows", "droppedRows"):
            if key in payload:
                step[key] = payload[key]
        with self.workflow_state_lock:
            self.workflow_steps.append(step)
            self.workflow_steps = self.workflow_steps[-100:]

    def finish_workflow_job(self, error: str | None = None) -> None:
        with self.workflow_state_lock:
            self.workflow_running = False
            self.workflow_finished_at = time.time()
            self.workflow_error = error

    def run_workflow_and_broadcast(self, job_id: str) -> None:
        def emit(payload: dict[str, Any]) -> None:
            self.record_workflow_step(payload)

        try:
            self.run_payload_with_progress(emit)
            self.record_workflow_step({"step": "present", "status": "done", "message": "工作流运行完成"})
            self.finish_workflow_job()
        except Exception as exc:  # noqa: BLE001 - async admin jobs expose errors via status API.
            traceback.print_exc()
            self.record_workflow_step({"step": "error", "status": "error", "message": str(exc)})
            self.finish_workflow_job(str(exc))

    def start_workflow_async(self, trigger: str = "manual") -> tuple[bool, str, str | None]:
        job_id = f"policy-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
        started, running_job_id = self.begin_workflow_job(job_id, trigger)
        if not started:
            return False, running_job_id or "", "Workflow is already running"
        thread = threading.Thread(target=self.run_workflow_and_broadcast, args=(job_id,), name=f"policy-workflow-{job_id}", daemon=True)
        thread.start()
        return True, job_id, None

    def script_public_payload(self, script_key: str) -> dict[str, Any]:
        script = ADMIN_SCRIPT_BY_KEY[script_key]
        with self.script_state_lock:
            state = dict(self.script_jobs[script_key])
        running = bool(state.get("running"))
        exit_code = state.get("exitCode")
        error = state.get("error")
        if running:
            last_status = "running"
            progress = {"status": "running", "message": "脚本正在运行"}
        elif state.get("finishedAtTs") is None:
            last_status = "never_run"
            progress = {"status": "never_run", "message": "脚本尚未运行"}
        elif exit_code == 0 and not error:
            last_status = "success"
            progress = {"status": "success", "message": "脚本运行成功"}
        else:
            last_status = "failed"
            progress = {"status": "failed", "message": error or "脚本运行失败"}
        return {
            "scriptKey": script_key,
            "displayName": script["displayName"],
            "description": script["description"],
            "scriptPath": str(script["scriptPath"]),
            "exists": script["scriptPath"].exists(),
            "running": running,
            "status": last_status,
            "jobId": state.get("jobId"),
            "trigger": state.get("trigger"),
            "startedAt": self.format_time(state.get("startedAtTs")),
            "finishedAt": self.format_time(state.get("finishedAtTs")),
            "lastRunAt": self.format_time(state.get("startedAtTs")),
            "exitCode": exit_code,
            "error": error,
            "progress": progress,
            "logPath": str(self.script_log_path(script_key)),
        }

    def get_admin_scripts(self) -> dict[str, Any]:
        schedules = self.get_script_schedule()
        scripts = []
        for script in ADMIN_SCRIPT_REGISTRY:
            payload = self.script_public_payload(script["key"])
            payload["schedule"] = schedules.get(script["key"], {})
            scripts.append(payload)
        return {"ok": True, "scripts": scripts}

    def get_admin_script_status(self, script_key: str) -> dict[str, Any]:
        if script_key not in ADMIN_SCRIPT_BY_KEY:
            return {"ok": False, "error": "Unknown scriptKey"}
        return {"ok": True, "script": self.script_public_payload(script_key)}

    def begin_admin_script_job(self, script_key: str, job_id: str, trigger: str) -> tuple[bool, str | None]:
        with self.script_state_lock:
            state = self.script_jobs[script_key]
            if state.get("running"):
                return False, state.get("jobId")
            now = time.time()
            state.update(
                {
                    "running": True,
                    "jobId": job_id,
                    "trigger": trigger,
                    "startedAtTs": now,
                    "finishedAtTs": None,
                    "exitCode": None,
                    "error": None,
                }
            )
            return True, None

    def finish_admin_script_job(self, script_key: str, exit_code: int | None, error: str | None = None) -> None:
        with self.script_state_lock:
            self.script_jobs[script_key].update(
                {
                    "running": False,
                    "finishedAtTs": time.time(),
                    "exitCode": exit_code,
                    "error": error,
                }
            )

    def append_admin_script_log(self, script_key: str, text: str) -> None:
        log_path = self.script_log_path(script_key)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8", errors="replace") as handle:
            handle.write(text)

    def run_admin_script_job(self, script_key: str, job_id: str) -> None:
        command = self.admin_script_command(script_key)
        started_at = self.format_time(time.time())
        self.append_admin_script_log(
            script_key,
            f"\n[{started_at}] job {job_id} started\ncommand: {' '.join(command)}\n",
        )
        try:
            completed = subprocess.run(
                command,
                cwd=str(SCRIPT_DIR),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if completed.stdout:
                self.append_admin_script_log(script_key, f"\n[stdout]\n{completed.stdout}")
            if completed.stderr:
                self.append_admin_script_log(script_key, f"\n[stderr]\n{completed.stderr}")
            error = None if completed.returncode == 0 else f"Script exited with code {completed.returncode}"
            self.append_admin_script_log(
                script_key,
                f"\n[{self.format_time(time.time())}] job {job_id} finished exitCode={completed.returncode}\n",
            )
            self.finish_admin_script_job(script_key, completed.returncode, error)
        except Exception as exc:  # noqa: BLE001 - async admin jobs expose errors via status API.
            traceback.print_exc()
            self.append_admin_script_log(script_key, f"\n[error]\n{traceback.format_exc()}\n")
            self.finish_admin_script_job(script_key, None, str(exc))

    def start_admin_script_async(self, script_key: str, trigger: str = "manual") -> tuple[bool, str, str | None]:
        if script_key not in ADMIN_SCRIPT_BY_KEY:
            return False, "", "Unknown scriptKey"
        script_path = ADMIN_SCRIPT_BY_KEY[script_key]["scriptPath"]
        if not script_path.exists():
            return False, "", f"Script file not found: {script_path}"
        job_id = f"{script_key}-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
        started, running_job_id = self.begin_admin_script_job(script_key, job_id, trigger)
        if not started:
            return False, running_job_id or "", "Script is already running"
        thread = threading.Thread(
            target=self.run_admin_script_job,
            args=(script_key, job_id),
            name=f"admin-script-{job_id}",
            daemon=True,
        )
        thread.start()
        return True, job_id, None

    def read_admin_script_log_tail(self, script_key: str, lines: int = 50) -> dict[str, Any]:
        if script_key not in ADMIN_SCRIPT_BY_KEY:
            return {"ok": False, "error": "Unknown scriptKey"}
        safe_lines = min(max(lines, 1), SCRIPT_LOG_TAIL_LIMIT)
        log_path = self.script_log_path(script_key)
        text = read_text(log_path) if log_path.exists() else ""
        tail_lines = text.splitlines()[-safe_lines:]
        return {
            "ok": True,
            "scriptKey": script_key,
            "logPath": str(log_path),
            "lines": tail_lines,
            "text": "\n".join(tail_lines),
        }

    def read_log_tail(self, name: str = "server.err.log", lines: int = 50) -> dict[str, Any]:
        if name not in {"server.err.log", "server.out.log"}:
            return {"ok": False, "error": "Invalid log name"}
        safe_lines = min(max(lines, 1), 500)
        log_path = Path(self.args.output_dir) / name
        text = read_text(log_path) if log_path.exists() else ""
        tail_lines = text.splitlines()[-safe_lines:]
        return {"ok": True, "name": name, "lines": tail_lines, "text": "\n".join(tail_lines)}

    def list_output_files(self) -> list[dict[str, Any]]:
        output_dir = Path(self.args.output_dir)
        if not output_dir.exists():
            return []
        files = sorted(output_dir.iterdir(), key=lambda item: item.stat().st_mtime, reverse=True)
        return [
            {
                "name": file.name,
                "size": file.stat().st_size,
                "modifiedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(file.stat().st_mtime)),
            }
            for file in files
            if file.is_file()
        ][:40]

    def mysql_client_path(self) -> Path:
        mariadb_candidates = [
            PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
        ]
        mysql_candidates = [
            PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
        ]
        mysql_candidates.extend((PROJECT_ROOT / ".local-mysql").glob("mysql-*-winx64/bin/mysql.exe"))
        is_local_database = sample_db_host().strip().lower() in {"127.0.0.1", "localhost", "::1"}
        candidates = (
            [*mariadb_candidates, *mysql_candidates]
            if is_local_database
            else [*mysql_candidates, *mariadb_candidates]
        )
        return resolve_mysql_client(candidates)

    def query_lengjing_rows(self, query: str) -> list[dict[str, str]]:
        mysql = self.mysql_client_path()
        if isinstance(mysql, Path) and not mysql.exists():
            raise RuntimeError(f"找不到本机数据库客户端: {mysql}")
        command = build_mysql_command(mysql, query)
        completed = subprocess.run(command, capture_output=True, timeout=30, check=True)
        stdout = decode_mysql_output(completed.stdout)
        lines = [line for line in stdout.splitlines() if line.strip()]
        if not lines:
            return []
        headers = lines[0].split("\t")
        rows: list[dict[str, str]] = []
        for line in lines[1:]:
            values = line.split("\t")
            rows.append({header: values[index] if index < len(values) else "" for index, header in enumerate(headers)})
        return rows

    def region_db_config(self) -> RegionDbConfig:
        return RegionDbConfig(
            host=sample_db_host(),
            port=int(sample_db_port()),
            user=sample_db_user(),
            password=sample_db_password() or "root",
            database="lengjing",
            mysql=Path(self.mysql_client_path()),
        )

    def region_profile_db_args(self) -> argparse.Namespace:
        return argparse.Namespace(
            host=sample_db_host(),
            port=int(sample_db_port()),
            user=sample_db_user(),
            password=sample_db_password() or "root",
            database="lengjing",
            mysql=str(self.mysql_client_path()),
            match_json=str(PROJECT_ROOT / "source" / "generated" / "region_profile" / "region_enterprise_match.json"),
        )

    def get_region_provinces(self, exclude_overseas: bool = True) -> dict[str, Any]:
        return {"items": region_province_options(self.region_db_config(), exclude_overseas=exclude_overseas), "exclude_overseas": exclude_overseas}

    def get_sys_area_province_id(self, province: str) -> str:
        normalized = PROVINCE_SHORT_TO_FULL.get((province or "").strip(), (province or "").strip())
        if not normalized:
            return ""
        rows = self.run_lengjing_query(
            f"""
            SELECT id
            FROM lengjing.ylt_sys_area
            WHERE level = 1
              AND status = 1
              AND (name = {mysql_string_literal(normalized)} OR shortname = {mysql_string_literal(normalized)})
            LIMIT 1;
            """
        )
        return str(rows[0].get("id") or "").strip() if rows else ""

    def get_sys_area_city_options(self, province: str) -> list[str]:
        province_id = self.get_sys_area_province_id(province)
        if not province_id:
            return []
        rows = self.run_lengjing_query(
            f"""
            SELECT name
            FROM lengjing.ylt_sys_area
            WHERE pid = {mysql_string_literal(province_id)}
              AND level = 2
              AND status = 1
            ORDER BY sort ASC, id ASC;
            """
        )
        return [str(row.get("name") or "").strip() for row in rows if str(row.get("name") or "").strip()]

    def get_sys_area_district_options(self, province: str, city: str) -> list[str]:
        province_id = self.get_sys_area_province_id(province)
        city_name = (city or "").strip()
        if not province_id or not city_name:
            return []
        rows = self.run_lengjing_query(
            f"""
            SELECT child.name
            FROM lengjing.ylt_sys_area city
            JOIN lengjing.ylt_sys_area child ON child.pid = city.id
            WHERE city.pid = {mysql_string_literal(province_id)}
              AND city.level = 2
              AND city.status = 1
              AND child.level = 3
              AND child.status = 1
              AND (city.name = {mysql_string_literal(city_name)} OR city.shortname = {mysql_string_literal(city_name)})
            ORDER BY child.sort ASC, child.id ASC;
            """
        )
        return [str(row.get("name") or "").strip() for row in rows if str(row.get("name") or "").strip()]

    def get_region_cities(self, province: str, exclude_overseas: bool = True) -> dict[str, Any]:
        if not province:
            raise ValueError("Missing province")
        items = self.get_sys_area_city_options(province)
        source = "ylt_sys_area"
        if not items:
            items = region_city_options(self.region_db_config(), province, exclude_overseas=exclude_overseas)
            source = "resset_lecoinvfina"
        return {"province": province, "items": items, "exclude_overseas": exclude_overseas, "source": source}

    def get_region_districts(self, province: str, city: str, exclude_overseas: bool = True) -> dict[str, Any]:
        if not province or not city:
            raise ValueError("Missing province or city")
        items = self.get_sys_area_district_options(province, city)
        source = "ylt_sys_area"
        if not items:
            items = region_district_options(self.region_db_config(), province, city, exclude_overseas=exclude_overseas)
            source = "resset_lecoinvfina"
        return {"province": province, "city": city, "items": items, "exclude_overseas": exclude_overseas, "source": source}

    def get_region_projects(
        self,
        province: str | None,
        city: str | None,
        district: str | None,
        limit: int,
        uav_only: bool = False,
        min_year: int | None = None,
        exclude_overseas: bool = True,
        region: str | None = None,
    ) -> dict[str, Any]:
        scope = normalize_report_scope(region, province, city, district)
        region_provinces = tuple(scope["regionProvinces"])
        if region_provinces:
            items = []
            for scoped_province in region_provinces:
                items.extend(
                    region_projects(
                        self.region_db_config(),
                        province=scoped_province,
                        city=None,
                        district=None,
                        uav_only=uav_only,
                        min_year=min_year,
                        exclude_overseas=exclude_overseas,
                        limit=max(limit, 20),
                    )
                )
            items = sorted(
                items,
                key=lambda item: (
                    -_safe_int(item.get("year")),
                    -_safe_int(item.get("invAmount_normalized_yuan")),
                    str(item.get("name") or ""),
                ),
            )[:limit]
        else:
            items = region_projects(
                self.region_db_config(),
                province=scope["province"] or None,
                city=scope["city"] or None,
                district=scope["district"] or None,
                uav_only=uav_only,
                min_year=min_year,
                exclude_overseas=exclude_overseas,
                limit=limit,
            )
        return {
            "region": scope["region"],
            "province": scope["province"] or None,
            "city": scope["city"] or None,
            "district": scope["district"] or None,
            "scopeLabel": scope["scopeLabel"],
            "regionProvinces": list(region_provinces),
            "limit": limit,
            "uav_only": uav_only,
            "min_year": min_year,
            "exclude_overseas": exclude_overseas,
            "items": items,
        }

    def get_region_summary(
        self,
        province: str | None,
        uav_only: bool = True,
        min_year: int | None = 2020,
        exclude_overseas: bool = True,
        region: str | None = None,
    ) -> dict[str, Any]:
        scope = normalize_report_scope(region, province, None, None)
        region_provinces = tuple(scope["regionProvinces"])
        if not region_provinces:
            payload = region_project_summary(
                self.region_db_config(),
                province=scope["province"] or None,
                uav_only=uav_only,
                min_year=min_year,
                exclude_overseas=exclude_overseas,
            )
            payload["region"] = scope["region"]
            payload["scopeLabel"] = scope["scopeLabel"]
            payload["regionProvinces"] = []
            return payload

        summaries = [
            region_project_summary(
                self.region_db_config(),
                province=scoped_province,
                uav_only=uav_only,
                min_year=min_year,
                exclude_overseas=exclude_overseas,
            )
            for scoped_province in region_provinces
        ]
        city_counts: dict[str, int] = {}
        for summary in summaries:
            for row in summary.get("top3Cities", []):
                city_name = str(row.get("city") or "")
                if city_name:
                    city_counts[city_name] = city_counts.get(city_name, 0) + _safe_int(row.get("projectCount"))
        return {
            "region": scope["region"],
            "province": None,
            "scopeLabel": scope["scopeLabel"],
            "regionProvinces": list(region_provinces),
            "projectCount": sum(_safe_int(item.get("projectCount")) for item in summaries),
            "disclosedAmountProjectCount": sum(_safe_int(item.get("disclosedAmountProjectCount")) for item in summaries),
            "estimatedTotalInvestmentYuan": sum(_safe_int(item.get("estimatedTotalInvestmentYuan")) for item in summaries),
            "investorCount": sum(_safe_int(item.get("investorCount")) for item in summaries),
            "top3Cities": [
                {"city": city_name, "projectCount": count}
                for city_name, count in sorted(city_counts.items(), key=lambda item: (-item[1], item[0]))[:3]
            ],
            "filters": {"uav_only": uav_only, "min_year": min_year, "exclude_overseas": exclude_overseas},
            "generatedAt": datetime.now().isoformat(timespec="seconds"),
        }

    def get_region_profile_match(self) -> dict[str, Any]:
        return load_region_profile_match()

    def get_region_profile_provinces(self) -> dict[str, Any]:
        return {"items": region_profile_province_summaries(self.region_db_config().mysql, self.region_profile_db_args(), match=self.get_region_profile_match())}

    def get_region_profile_province(self, name: str) -> dict[str, Any]:
        if not name:
            raise ValueError("Missing province name")
        payload = region_profile_province_detail(self.region_db_config().mysql, self.region_profile_db_args(), name, match=self.get_region_profile_match())
        if payload is None:
            raise ValueError("Province not found")
        return payload

    def get_region_profile_cities(self, province: str) -> dict[str, Any]:
        if not province:
            raise ValueError("Missing province")
        return {"province": province, "items": [normalize_region_profile_city(row) for row in region_profile_city_rows(self.region_db_config().mysql, self.region_profile_db_args(), province=province)]}

    def get_region_profile_city(self, province: str, city: str) -> dict[str, Any]:
        if not province or not city:
            raise ValueError("Missing province or city")
        payload = region_profile_city_detail(self.region_db_config().mysql, self.region_profile_db_args(), province, city, match=self.get_region_profile_match())
        if payload is None:
            raise ValueError("City not found")
        return payload

    def get_industry_chain(self) -> dict[str, Any]:
        union_layers = (
            "SELECT '上游' AS layer, CompCd, Industry, CompNm FROM lengjing.resset_lecocompinduinfo WHERE Chain LIKE '%上游%' "
            "UNION ALL SELECT '中游' AS layer, CompCd, Industry, CompNm FROM lengjing.resset_lecocompinduinfo WHERE Chain LIKE '%中游%' "
            "UNION ALL SELECT '下游' AS layer, CompCd, Industry, CompNm FROM lengjing.resset_lecocompinduinfo WHERE Chain LIKE '%下游%'"
        )
        layer_rows = self.query_lengjing_rows(
            f"SELECT layer, COUNT(*) AS count FROM ({union_layers}) AS chain_layers GROUP BY layer ORDER BY FIELD(layer, '上游', '中游', '下游');"
        )
        industry_rows = self.query_lengjing_rows(
            "SELECT layer, COALESCE(NULLIF(TRIM(Industry), ''), '未填写') AS industry, COUNT(*) AS count "
            f"FROM ({union_layers}) AS chain_layers "
            "WHERE Industry IS NOT NULL AND TRIM(Industry) <> '' "
            "GROUP BY layer, industry ORDER BY FIELD(layer, '上游', '中游', '下游'), count DESC;"
        )
        sample_rows = self.query_lengjing_rows(
            "SELECT layer, industry, company FROM ("
            "SELECT layer, COALESCE(NULLIF(TRIM(Industry), ''), '未填写') AS industry, CompNm AS company, "
            "ROW_NUMBER() OVER (PARTITION BY layer, COALESCE(NULLIF(TRIM(Industry), ''), '未填写') ORDER BY RAND()) AS rn "
            f"FROM ({union_layers}) AS chain_layers "
            "WHERE CompNm IS NOT NULL AND TRIM(CompNm) <> '' AND Industry IS NOT NULL AND TRIM(Industry) <> ''"
            f") AS ranked_samples WHERE rn <= {INDUSTRY_CHAIN_RANDOM_COMPANY_LIMIT} "
            "ORDER BY FIELD(layer, '上游', '中游', '下游'), industry, rn;"
        )
        samples: dict[tuple[str, str], list[str]] = {}
        for row in sample_rows:
            key = (row.get("layer", ""), row.get("industry", ""))
            if key[0] not in INDUSTRY_CHAIN_LAYERS:
                continue
            bucket = samples.setdefault(key, [])
            company = row.get("company", "").strip()
            if company and company not in bucket and len(bucket) < INDUSTRY_CHAIN_RANDOM_COMPANY_LIMIT:
                bucket.append(company)

        layer_counts = {row.get("layer", ""): int(row.get("count") or 0) for row in layer_rows}
        total_count = sum(layer_counts.values())
        physical_total_rows = self.query_lengjing_rows("SELECT COUNT(*) AS count FROM lengjing.resset_lecocompinduinfo;")
        physical_total = int((physical_total_rows[0] if physical_total_rows else {}).get("count") or 0)
        unknown_rows = self.query_lengjing_rows(
            "SELECT COUNT(*) AS count FROM lengjing.resset_lecocompinduinfo WHERE Chain IS NULL OR TRIM(Chain) = '';"
        )
        unknown_count = int((unknown_rows[0] if unknown_rows else {}).get("count") or 0)
        layers: list[dict[str, Any]] = []
        # 行业归类:跨层通用辅助型行业(技术推广、软件开发、批发等)强制只显示在主层,
        # 其他层级该行业从展示列表中删除。表外行业保持原样。
        for layer in INDUSTRY_CHAIN_LAYERS:
            filtered_rows = []
            for row in industry_rows:
                if row.get("layer") != layer:
                    continue
                industry = row.get("industry", "未填写")
                force_layer = INDUSTRY_CHAIN_FORCE_LAYER.get(industry)
                if force_layer is not None and force_layer != layer:
                    continue
                filtered_rows.append(row)
            items = []
            for row in filtered_rows[:12]:
                industry = row.get("industry", "未填写")
                items.append(
                    {
                        "name": decorate_industry_name(industry),
                        "count": int(row.get("count") or 0),
                        "companies": build_industry_chain_company_samples(industry, samples.get((layer, industry), [])),
                    }
                )
            count = layer_counts.get(layer, 0)
            layers.append(
                {
                    "key": layer,
                    "title": f"{layer}产业环节",
                    "count": count,
                    "percent": round(count * 100 / total_count, 2) if total_count else 0,
                    "items": items,
                }
            )

        return {
            "generatedAt": self.format_time(time.time()),
            "source": {
                "database": "lengjing",
                "table": "resset_lecocompinduinfo",
                "layerField": "Chain",
                "industryField": "Industry",
                "companyField": "CompNm",
            },
            "totalCount": total_count,
            "physicalTotalCount": physical_total,
            "unknownCount": unknown_count,
            "countingNote": "多环节企业按 Chain 标签分别计入上游、中游、下游，分层覆盖量可能大于企业物理记录数。",
            "layers": layers,
        }

    def get_payload(self, refresh: bool, raw_province: str = "", raw_city: str = "", raw_district: str = "", raw_region: str = "") -> dict[str, Any]:
        now = time.time()
        if not refresh:
            stored = self.load_store_payload()
            if stored is not None:
                payload = normalize_policy_store_payload(stored)
                payload["cacheHit"] = True
                return self.attach_regional_policy_background(payload, raw_province, raw_city, raw_district, refresh=False, raw_region=raw_region)

        cache_alive = self.cached_payload is not None and now - self.cached_at < self.args.cache_seconds
        if cache_alive and not refresh:
            payload = normalize_policy_store_payload(dict(self.cached_payload or {}))
            payload["cacheHit"] = True
            return self.attach_regional_policy_background(payload, raw_province, raw_city, raw_district, refresh=False, raw_region=raw_region)

        with self.lock:
            now = time.time()
            if not refresh:
                stored = self.load_store_payload()
                if stored is not None:
                    payload = normalize_policy_store_payload(stored)
                    payload["cacheHit"] = True
                    return self.attach_regional_policy_background(payload, raw_province, raw_city, raw_district, refresh=False, raw_region=raw_region)

            cache_alive = self.cached_payload is not None and now - self.cached_at < self.args.cache_seconds
            if cache_alive and not refresh:
                payload = normalize_policy_store_payload(dict(self.cached_payload or {}))
                payload["cacheHit"] = True
                return self.attach_regional_policy_background(payload, raw_province, raw_city, raw_district, refresh=False, raw_region=raw_region)

            api_key = os.getenv(self.args.api_key_env)
            if not api_key:
                raise RuntimeError(f"Missing API key. Set environment variable {self.args.api_key_env}.")

            payload = run_policy_generation(
                prompt_path=Path(self.args.prompt),
                base_url=self.args.base_url,
                api_key=api_key,
                model=self.args.model,
                output_dir=Path(self.args.output_dir),
                llm_timeout=self.args.llm_timeout,
                link_timeout=self.args.link_timeout,
                retries=self.args.retries,
            )
            payload["cacheHit"] = False
            self.cached_payload = payload
            self.cached_at = time.time()
            return self.attach_regional_policy_background(payload, raw_province, raw_city, raw_district, refresh=True, raw_region=raw_region)

    def start_scheduler(self) -> None:
        if self.scheduler_started:
            return
        self.scheduler_started = True
        thread = threading.Thread(target=self.scheduler_loop, name="policy-refresh-scheduler", daemon=True)
        thread.start()

    def scheduler_loop(self) -> None:
        while True:
            now = time.localtime()
            target = time.mktime((now.tm_year, now.tm_mon, now.tm_mday, self.args.schedule_hour, 0, 0, now.tm_wday, now.tm_yday, now.tm_isdst))
            if time.time() >= target:
                target += 24 * 60 * 60
            print(
                f"Scheduled policy refresh planned at {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(target))}.",
                file=sys.stderr,
            )
            time.sleep(max(1, target - time.time()))
            try:
                if not os.getenv(self.args.api_key_env):
                    print(f"Scheduled refresh skipped: missing {self.args.api_key_env}", file=sys.stderr)
                    continue
                self.get_payload(refresh=True)
                print("Scheduled policy refresh finished.", file=sys.stderr)
            except Exception:  # noqa: BLE001 - scheduler should keep running.
                traceback.print_exc()

    def run_payload_with_progress(self, emit) -> dict[str, Any]:
        with self.lock:
            api_key = os.getenv(self.args.api_key_env)
            if not api_key:
                raise RuntimeError(f"Missing API key. Set environment variable {self.args.api_key_env}.")

            payload = run_policy_generation(
                prompt_path=Path(self.args.prompt),
                base_url=self.args.base_url,
                api_key=api_key,
                model=self.args.model,
                output_dir=Path(self.args.output_dir),
                llm_timeout=self.args.llm_timeout,
                link_timeout=self.args.link_timeout,
                retries=self.args.retries,
                progress=emit,
            )
            payload["cacheHit"] = False
            self.cached_payload = payload
            self.cached_at = time.time()
            return payload


_regional_major_match_cache: dict[str, dict[str, Any]] = {}
_section_analysis_cache: dict[str, dict[str, Any]] = {}


def _read_json_body(handler: Any, max_bytes: int = 65536) -> dict[str, Any]:
    try:
        length = int(handler.headers.get("Content-Length", "0") or 0)
    except ValueError:
        length = 0
    if length <= 0:
        return {}
    if length > max_bytes:
        raise ValueError("request body too large")
    raw = handler.rfile.read(length)
    if not raw:
        return {}
    return json.loads(raw.decode("utf-8-sig"))


def _stable_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _analysis_pack_cache_key(pack: dict[str, Any]) -> str:
    return hashlib.sha256(("zh-field-labels-v2|" + _stable_json(pack)).encode("utf-8")).hexdigest()


def _section_analysis_cache_key(section: int, province: str | None, major: str | None) -> str:
    return hashlib.sha256(
        _stable_json(
            {
                "version": "section-analysis-web-v6-uav-school-details",
                "section": section,
                "province": province or "",
                "major": major or "",
            }
        ).encode("utf-8")
    ).hexdigest()


CONCLUSION_ANALYSIS_SECTION = 101
CONCLUSION_JOB_DEMAND_SECTION = 102
CONCLUSION_EDUCATION_EXPERIENCE_SECTION = 103
CONCLUSION_CAPABILITY_SECTION = 104
CONCLUSION_ANALYSIS_ITEMS = (
    "全国范围低空产业企业空间布局",
    "区域岗位需求结构",
    "学历与经验要求",
    "岗位能力要求",
)


ANALYSIS_FIELD_LABELS: tuple[tuple[str, str], ...] = (
    ("nationalSharePercent", "全国占比"),
    ("applicationScenarios", "应用场景"),
    ("regionalCharacteristics", "区域产业特征"),
    ("dominantIndustries", "重点产业方向"),
    ("enterpriseCount", "企业数量"),
    ("nationalSchoolCount", "全国院校数量"),
    ("supplementalDataSources", "补充数据来源"),
    ("schoolLevel", "办学层次"),
    ("schoolCount", "院校数量"),
    ("policyStrength", "政策支持强度"),
    ("policyEvidence", "政策依据"),
    ("policyFocus", "政策重点"),
    ("riskLevel", "风险等级"),
    ("matchType", "匹配判断"),
    ("jobCount", "岗位数量"),
    ("province", "地区"),
    ("major", "专业"),
)


def _sanitize_analysis_content(content: str) -> str:
    cleaned = content or ""
    for field, label in ANALYSIS_FIELD_LABELS:
        cleaned = re.sub(rf"\b{re.escape(field)}\b", label, cleaned)
    return cleaned


REPORT_BODY_CITATION_RE = re.compile(r"(?:\s*\[\s*\d{1,3}\s*\])+")
REPORT_BODY_CITATION_SKIP_KEYS = frozenset(
    {
        "cacheKey",
        "cachePath",
        "dataPath",
        "debug",
        "dedupe",
        "evidence",
        "filter",
        "params",
        "path",
        "receivedParams",
        "rules",
        "source",
        "sourceData",
        "source_path",
        "sources",
        "storePath",
        "url",
        "urls",
    }
)


def strip_report_body_citations(text: str) -> str:
    cleaned = REPORT_BODY_CITATION_RE.sub("", text or "")
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _is_report_body_metadata_key(key: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", key.lower())
    return (
        key in REPORT_BODY_CITATION_SKIP_KEYS
        or "source" in normalized
        or "evidence" in normalized
        or normalized.endswith("path")
        or normalized.endswith("url")
        or normalized.endswith("urls")
    )


def sanitize_report_body_citations(value: Any) -> Any:
    if isinstance(value, str):
        return strip_report_body_citations(value)
    if isinstance(value, list):
        return [sanitize_report_body_citations(item) for item in value]
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            if _is_report_body_metadata_key(str(key)):
                sanitized[key] = item
            else:
                sanitized[key] = sanitize_report_body_citations(item)
        return sanitized
    return value


def _regional_major_match_prompt(pack: dict[str, Any]) -> str:
    if isinstance(pack.get("sectionAnalysisPrompt"), str):
        return str(pack.get("sectionAnalysisPrompt"))
    compact = _stable_json(pack)
    return (
        "请基于以下结构化数据，生成一段用于报告正文的“专业布局与产业发展匹配度分析”。\n"
        "写作要求：\n"
        "1. 使用正式、客观、报告式中文，不要输出 Markdown 表格和 JSON。\n"
        "2. 输出 4 个自然段，每段聚焦一个分析维度。\n"
        "3. 必须围绕院校专业供给、产业需求、岗位吸纳能力、区域产业特点和政策环境展开。\n"
        "4. 必须引用数据中的地区、专业、办学层次、院校数量、企业数量、岗位数量、匹配判断、风险等级等指标，但正文只能使用中文指标名，禁止出现 province、major、schoolLevel、schoolCount、enterpriseCount、jobCount、matchType、riskLevel 等英文字段名。\n"
        "5. 如果数据中包含区域产业特征、重点产业方向、政策重点、政策依据、应用场景，请自然融入分析；同样只能使用中文表达，不得暴露 JSON 键名。\n"
        "6. 不要编造未提供的具体政策名称、年份、岗位数量、薪酬或就业率；如果数据不足，用“需结合后续数据进一步验证”表述。\n"
        "7. 结尾给出专业建设或区域布局建议，语气稳健，不要夸张。\n"
        "结构化数据：\n"
        f"{compact}"
    )


def _call_regional_major_match_llm(pack: dict[str, Any]) -> str:
    api_key = os.getenv("POLICY_LLM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("POLICY_LLM_API_KEY is not configured")
    base_url = os.getenv("POLICY_LLM_BASE_URL", "https://testvideo.site/v1").strip().rstrip("/")
    model = os.getenv("POLICY_LLM_MODEL", "gpt-5.5").strip() or "gpt-5.5"
    body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "你是职业教育与低空经济产业研究专家，擅长把结构化数据转写为严谨、可追溯的中文报告正文。",
            },
            {"role": "user", "content": _regional_major_match_prompt(pack)},
        ],
        "temperature": 0.15,
        "max_tokens": 1800,
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = Request(
        f"{base_url}/chat/completions",
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json; charset=utf-8",
        },
        method="POST",
    )
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
            content = str(payload.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
            if not content:
                raise RuntimeError("模型返回内容为空")
            return content
        except HTTPError as exc:
            last_error = exc
            detail = exc.read().decode("utf-8", errors="ignore")
            if exc.code == 429 and attempt < 2:
                time.sleep(2 + attempt * 3)
                continue
            raise RuntimeError(f"模型接口返回 HTTP {exc.code}: {detail}") from exc
        except Exception as exc:  # noqa: BLE001 - return readable API errors to the page.
            last_error = exc
            if attempt < 2:
                time.sleep(2 + attempt * 2)
                continue
            raise RuntimeError(f"模型接口调用失败：{last_error}") from exc
    raise RuntimeError(f"模型接口调用失败：{last_error}")


def _section_sample_text(sample: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in (
        "schoolName",
        "college",
        "establishDate",
        "trainingObjective",
        "employmentDirection",
        "schoolEnterpriseCooperation",
        "certificateAchievements",
        "teacherTeam",
        "premiumCourses",
        "planningTextbooks",
        "resourceDatabase",
        "vocationalTraining",
        "industryCollege",
        "skillCompetitionAwards",
        "trainingConditions",
        "courses",
        "fullTimeTeachers",
        "seniorTitleCount",
        "doubleQualifiedRatio",
        "enterprisePartTimeCount",
        "leadingTalent",
        "teachingCompetitionAwards",
        "credential",
        "industry",
        "investment",
        "title",
        "name",
        "count",
        "percent",
        "keywords",
        "description",
        "content",
    ):
        value = sample.get(key)
        if value is None:
            continue
        if isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        text = str(value).strip()
        if text:
            parts.append(text)
    return " ".join(parts)


def _section_sample_score(sample: dict[str, Any]) -> int:
    return len(_section_sample_text(sample))


def _section_limit_samples(samples: list[dict[str, Any]], limit: int = 4) -> dict[str, list[dict[str, Any]]]:
    enriched = [sample for sample in samples if isinstance(sample, dict)]
    ranked = sorted(enriched, key=lambda item: (-_section_sample_score(item), str(item.get("school") or item.get("name") or "")))
    head = ranked[:limit]
    tail = [item for item in reversed(ranked[-limit:])] if len(ranked) > limit else []
    return {"headSamples": head, "tailSamples": tail}


def _section_uav_school_detail_samples(section: int, data: dict[str, Any]) -> list[dict[str, Any]]:
    raw_rows = data.get("schoolDetails")
    if not isinstance(raw_rows, list):
        return []
    fields_by_section = {
        1: ("trainingObjective", "employmentDirection", "industryCollege"),
        2: ("courses", "premiumCourses", "planningTextbooks", "resourceDatabase"),
        3: ("trainingConditions", "vocationalTraining"),
        4: ("schoolEnterpriseCooperation", "industryCollege", "vocationalTraining", "twoIntegration", "apprenticeship"),
        5: ("certificateAchievements", "vocationalTraining", "skillCompetitionAwards"),
        6: ("teacherTeam",),
    }
    selected_fields = fields_by_section.get(section, ())
    samples: list[dict[str, Any]] = []
    for row in raw_rows[:UAV_SCHOOL_DETAIL_LIMIT]:
        if not isinstance(row, dict):
            continue
        sample: dict[str, Any] = {
            "schoolId": _safe_int(row.get("schoolId")),
            "schoolName": clean_uav_school_detail_field(row.get("schoolName")),
            "city": clean_uav_school_detail_field(row.get("city")),
        }
        for field in selected_fields:
            text = clean_uav_school_detail_field(row.get(field))
            if text:
                sample[field] = section_sample_limit(text, 420)
        samples.append(sample)
    return samples


def _section_analysis_input(section: int, province: str | None, major: str | None, data: dict[str, Any]) -> dict[str, Any]:
    metrics = {
        key: value
        for key, value in data.items()
        if key not in {"samples", "standardCourses", "schoolDetails", "schoolDetailSource"}
    }
    school_detail_samples = _section_uav_school_detail_samples(section, data)
    samples: list[dict[str, Any]] = []
    for list_key in (
        "samples",
        "representativeEnterprises",
        "standardCredentials",
        "certificateRequirements",
        "topCities",
        "chainDistribution",
        "topCourses",
        "frontierCourseCoverage",
    ):
        if isinstance(data.get(list_key), list):
            samples.extend([item for item in data[list_key] if isinstance(item, dict)])
    if section == 2 and isinstance(data.get("standardCourses"), list):
        samples.extend([item for item in data["standardCourses"] if isinstance(item, dict)])
    if section == 1:
        samples.extend([item for item in ((data.get("industryDemand") or {}).get("topTitles") or []) if isinstance(item, dict)])
    samples.extend(school_detail_samples)
    sample_pack = _section_limit_samples(samples)
    return {
        "section": section,
        "province": province or "全国",
        "major": major or "全专业",
        "schoolDetails": school_detail_samples,
        "metrics": metrics,
        "sampleSummary": {
            "availableSampleCount": len(samples),
            "schoolDetailSchoolIds": [sample["schoolId"] for sample in school_detail_samples],
            "headTailRule": "按可用原文字段长度或岗位数量信息量取头部与尾部样本；无原文字段时返回统计样本。",
        },
        **sample_pack,
    }


def _normalize_section_analysis_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "heading": str(payload.get("heading") or "").strip(),
        "findings": payload.get("findings") if isinstance(payload.get("findings"), list) else [],
        "conclusions": payload.get("conclusions") if isinstance(payload.get("conclusions"), list) else [],
        "content": str(payload.get("content") or "").strip(),
    }


def _clean_section_analysis_json(content: str) -> str:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        cleaned = cleaned[start : end + 1]
    return cleaned


def _repair_section_analysis_json(content: str) -> str:
    repaired = content.replace("\u201c", "'").replace("\u201d", "'").replace("\u2018", "'").replace("\u2019", "'")
    repaired = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", repaired)
    repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
    start = repaired.find("{")
    end = repaired.rfind("}")
    if start >= 0 and end > start:
        repaired = repaired[start : end + 1]
    return repaired


def _extract_section_analysis_string_field(content: str, field: str) -> str:
    pattern = rf'"{re.escape(field)}"\s*:\s*"((?:\\.|[^"\\])*)"\s*(?=,\s*"[A-Za-z_][A-Za-z0-9_]*"\s*:|,\s*[\]{{]|[}}])'
    matches = list(re.finditer(pattern, content, flags=re.DOTALL))
    raw = ""
    if matches:
        raw = matches[-1].group(1)
    else:
        marker = re.search(rf'"{re.escape(field)}"\s*:\s*"', content)
        if not marker:
            return ""
        start = marker.end()
        next_field = re.search(r'"\s*,\s*"(?:heading|findings|conclusions|content)"\s*:', content[start:], flags=re.DOTALL)
        if next_field:
            raw = content[start : start + next_field.start()]
        else:
            end = content.rfind('"')
            raw = content[start:end] if end > start else content[start:]
        raw = raw.strip().rstrip(",}").strip()
        if raw.endswith('"'):
            raw = raw[:-1]
    try:
        return json.loads(f'"{raw}"')
    except json.JSONDecodeError:
        return raw.replace('\\"', '"').replace("\\n", "\n").strip()


def _parse_section_analysis_response(content: str) -> dict[str, Any]:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        cleaned = cleaned[start : end + 1]
    for candidate in (cleaned, _repair_section_analysis_json(cleaned)):
        try:
            payload = json.loads(candidate)
            if not isinstance(payload, dict):
                raise RuntimeError("section analysis response is not an object")
            return _normalize_section_analysis_payload(payload)
        except json.JSONDecodeError:
            continue
    heading = _extract_section_analysis_string_field(cleaned, "heading")
    rescued_content = _extract_section_analysis_string_field(cleaned, "content")
    if rescued_content:
        return {"heading": heading, "findings": [], "conclusions": [], "content": rescued_content}
    raise RuntimeError("section analysis response is not valid JSON and content could not be rescued")


def _section_analysis_fallback(pack: dict[str, Any], error: Exception | None = None) -> dict[str, Any]:
    section = int(pack.get("section") or 0)
    province = str(pack.get("province") or "").strip() or "全国"
    major = str(pack.get("major") or "").strip() or "全专业"
    data = pack.get("data") if isinstance(pack.get("data"), dict) else {}
    evidence = _section_analysis_input(section, province, major, data)
    metrics = evidence.get("metrics") if isinstance(evidence.get("metrics"), dict) else {}
    samples = []
    for key in ("headSamples", "tailSamples"):
        if isinstance(evidence.get(key), list):
            samples.extend([item for item in evidence[key] if isinstance(item, dict)])
    available = int((evidence.get("sampleSummary") or {}).get("availableSampleCount") or len(samples) or 0)
    titles = {
        1: "专业方向",
        2: "课程体系",
        3: "实践教学",
        4: "校企合作",
        5: "证书体系",
        6: "师资队伍",
    }
    metric_items = []
    for key, value in list(metrics.items())[:8]:
        if isinstance(value, (str, int, float)) and str(value).strip():
            metric_items.append(f"{key}为{value}")
        elif isinstance(value, list):
            metric_items.append(f"{key}样本数为{len(value)}")
        elif isinstance(value, dict):
            metric_items.append(f"{key}包含{len(value)}项统计")
    metric_text = "，".join(metric_items) if metric_items else "现有结构化数据可支撑基础判断"
    sample_texts = []
    for sample in samples[:3]:
        text = _section_sample_text(sample)
        if text:
            sample_texts.append(section_sample_limit(text, 90) or text[:90])
    sample_text = "；".join(sample_texts) if sample_texts else "暂无足够原文样本支撑细分比较"
    error_hint = f"模型接口暂时不可用，已启用本地规则分析。" if error else "已启用本地规则分析。"
    heading = f"{titles.get(section, '本段')}数据覆盖有限，需稳慎判断"
    content = (
        f"{province}{major}的{titles.get(section, '相关')}分析基于本地数据库结构化结果生成。{metric_text}；可用样本数量为{available}。"
        f"从样本内容看，{sample_text}。由于本段采用本地规则兜底，结论以数据覆盖、字段完整性和样本可读性为主要依据，避免补写未出现在数据中的政策、投入、比例或效果指标。\n\n"
        f"综合判断，当前材料能够支持对{titles.get(section, '本段')}的基础描述，但对覆盖水平、建设质量和校际差异的精确评价仍需更多院校原文、课程清单、实训条件、合作企业或证书要求数据。"
        f"建议后续补充原始院校材料和企业岗位样本后，再对重点方向、能力模块和建设短板进行细分验证。{error_hint}"
    )
    return {
        "heading": heading,
        "findings": [
            {
                "type": "local-fallback",
                "point": f"可用样本数量为{available}，本地数据可支撑基础描述，但不足以支撑强结论。",
                "evidence": [metric_text, sample_text],
            }
        ],
        "conclusions": [
            {
                "claim": "本段应采用稳慎表述，优先说明数据覆盖和样本局限。",
                "evidence": [f"可用样本数量为{available}", sample_text],
                "risk": "若直接生成强判断，容易超出本地数据证据范围。",
                "recommendation": "补充院校原文和岗位样本后再生成精细化结论。",
            }
        ],
        "content": content,
        "fallback": True,
        "fallbackReason": str(error) if error else "",
    }


def _call_section_analysis_llm(pack: dict[str, Any]) -> dict[str, Any]:
    prompt = str(pack.get("prompt") or "")
    if not prompt:
        raise RuntimeError("section analysis prompt is empty")
    content = _call_regional_major_match_llm({"sectionAnalysisPrompt": prompt})
    parsed = _parse_section_analysis_response(content)
    if not parsed["content"]:
        raise RuntimeError("section analysis content is empty")
    return parsed


def make_handler(state: PolicyContentState):
    class PolicyContentHandler(BaseHTTPRequestHandler):
        def is_admin_path(self, path: str) -> bool:
            return path == "/admin" or path.startswith("/api/admin/")

        def admin_token(self) -> str:
            return os.getenv("POLICY_ADMIN_TOKEN", "")

        def request_admin_token(self) -> str:
            auth = self.headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                return auth.removeprefix("Bearer ").strip()
            return self.headers.get("X-Admin-Token", "").strip()

        def is_loopback_host(self, host: str) -> bool:
            hostname = host.split(":", 1)[0].strip().lower()
            return hostname in {"127.0.0.1", "localhost", "::1"}

        def is_local_admin_request(self) -> bool:
            client_host = self.client_address[0] if self.client_address else ""
            if client_host not in {"127.0.0.1", "::1"}:
                return False
            for header_name in ("Origin", "Referer"):
                value = self.headers.get(header_name)
                if value and not self.is_loopback_host(urlparse(value).netloc):
                    return False
            host = self.headers.get("Host", "")
            return not host or self.is_loopback_host(host)

        def is_admin_authorized(self) -> bool:
            # 临时全放行：报告/首页/对比 + 管理接口对所有来源开放，不做 token/本机校验。
            # 如需恢复鉴权，移除下面这行 return True，并恢复原逻辑（token 比对 / 本机白名单）。
            return True
            expected = self.admin_token()
            if not expected:
                return self.is_local_admin_request()
            return hmac.compare_digest(self.request_admin_token(), expected)

        def require_admin_auth(self) -> bool:
            if self.is_admin_authorized():
                return True
            status = 401 if self.admin_token() and not self.request_admin_token() else 403
            self.write_json({"ok": False, "error": "Admin access denied"}, status=status)
            return False

        def allowed_cors_origin(self) -> str | None:
            origin = self.headers.get("Origin")
            if not origin:
                return None
            admin_origin = os.getenv("POLICY_ADMIN_ORIGIN", "").strip()
            allowed = {origin.strip() for origin in admin_origin.split(",") if origin.strip()}
            allowed.update(
                {
                    f"http://{state.args.host}:{state.args.port}",
                    f"http://127.0.0.1:{state.args.port}",
                    f"http://localhost:{state.args.port}",
                    "http://127.0.0.1:5173",
                    "http://127.0.0.1:5174",
                    "http://127.0.0.1:4173",
                    "http://127.0.0.1:4174",
                    "http://127.0.0.1:4175",
                    "http://127.0.0.1:4176",
                    "http://localhost:5173",
                    "http://localhost:5174",
                    "http://localhost:4173",
                    "http://localhost:4174",
                    "http://localhost:4175",
                    "http://localhost:4176",
                }
            )
            return origin if origin in allowed else None

        def end_headers(self) -> None:
            path = urlparse(self.path).path
            if self.is_admin_path(path):
                allowed_origin = self.allowed_cors_origin()
                if allowed_origin:
                    self.send_header("Access-Control-Allow-Origin", allowed_origin)
                    self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Admin-Token")
            else:
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
                self.send_header("Access-Control-Expose-Headers", "ETag, X-Report-Snapshot-Sha256")
            super().end_headers()

        def do_OPTIONS(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if self.is_admin_path(parsed.path) and not self.allowed_cors_origin():
                self.write_json({"ok": False, "error": "CORS origin not allowed"}, status=403)
                return
            self.send_response(204)
            self.end_headers()

        def is_sample_situation_path(self, path: str) -> bool:
            normalized = path.rstrip("/") or "/"
            return normalized in {
                "/api/sample-situation-analysis",
                "/api/sample-situation",
                "/api/sample-situation-analysis/deepseek",
                "/api/sample-situation/deepseek",
                "/api/sample-situation-report",
                "/api/sample-situation-description",
            }

        def sample_situation_params(self, parsed: Any, body: dict[str, Any] | None = None) -> dict[str, str]:
            query = parse_qs(parsed.query)
            body = body if isinstance(body, dict) else {}
            selection = body.get("selection") if isinstance(body.get("selection"), dict) else {}

            def first_query(*keys: str) -> str:
                for key in keys:
                    value = query.get(key, [""])[0].strip()
                    if value:
                        return value
                return ""

            def first_body(*keys: str) -> str:
                for key in keys:
                    value = selection.get(key)
                    if value is None:
                        value = body.get(key)
                    text = str(value or "").strip()
                    if text:
                        return text
                return ""

            region = first_query("region", "region_area", "area") or first_body("regionArea", "region", "area")
            province = (
                first_query("province", "selectedProvince", "provinceName")
                or first_body("province", "selectedProvince", "provinceName")
            )
            region, province = resolve_region_alias_scope(region, province)
            return {
                "region": region,
                "province": province,
                "city": first_query("city") or first_body("city"),
                "district": first_query("district") or first_body("district"),
                "major": (
                    first_query("major_title", "major_name", "major", "professional", "profession")
                    or first_body("majorTitle", "majorName", "major_title", "major_name", "major", "professional", "profession")
                ),
            }

        def write_sample_situation_analysis(self, parsed: Any, body: dict[str, Any] | None = None) -> None:
            params = self.sample_situation_params(parsed, body)
            province = params["province"]
            city = params["city"]
            district = params["district"]
            region = params["region"]
            major = params["major"]
            try:
                sample_distribution = body.get("sampleDistribution") if isinstance(body, dict) and isinstance(body.get("sampleDistribution"), dict) else None
                payload = state.get_sample_situation_analysis(province, city, district, region, major, sample_distribution)
                self.write_json(
                    {
                        "ok": True,
                        "content": payload.get("analysis") or "",
                        "paragraph": payload.get("analysis") or "",
                        **payload,
                    }
                )
            except Exception as exc:  # noqa: BLE001 - keep the page off route-level/HTTP errors.
                traceback.print_exc()
                try:
                    data = state.get_sample_distribution(province, city, district, region)
                except Exception as data_exc:  # noqa: BLE001
                    scope = normalize_report_scope(region, province, city, district)
                    data = empty_sample_distribution_payload(scope, str(data_exc))
                analysis = state.build_sample_situation_fallback_analysis(data, major, str(exc))
                self.write_json(
                    {
                        "ok": True,
                        "content": analysis,
                        "paragraph": analysis,
                        "analysis": analysis,
                        "fallback": True,
                        "fallbackReason": f"样本情况说明生成失败：{exc}",
                        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                        "data": data,
                        "chartRows": data.get("chartRows") or [],
                        "filter": {
                            "region": (data.get("scope") or {}).get("region"),
                            "province": (data.get("scope") or {}).get("province"),
                            "city": (data.get("scope") or {}).get("city"),
                            "district": (data.get("scope") or {}).get("district"),
                            "majorTitle": major or None,
                        },
                    }
                )

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/admin":
                if self.admin_token() and not self.is_local_admin_request() and not self.require_admin_auth():
                    return
                if not self.admin_token() and not self.require_admin_auth():
                    return
                self.write_html(ADMIN_HTML)
                return
            if parsed.path.startswith("/api/dify/image/"):
                self.serve_dify_image(parsed.path[len("/api/dify/image/"):])
                return
            if parsed.path.startswith("/api/talent-report/task/snapshot/file/"):
                self.serve_report_snapshot_file(
                    parsed.path[len("/api/talent-report/task/snapshot/file/"):]
                )
                return
            if parsed.path not in {
                "/api/macro-background",
                "/api/macro-background/stream",
                "/api/industry-scale",
                "/api/policy-store",
                "/api/industry-chain",
                "/api/regional-industry-map",
                "/api/regional-industry-city-geo",
                "/api/regional-policy-background",
                "/api/talent-demand-map",
                "/api/talent-demand-national-analysis",
                "/api/national-demand-analysis",
                "/api/talent-demand-rank",
                "/api/position-capability-profiles",
                "/api/regional-job-demand-scope",
                "/api/school-major-map",
                "/api/school-samples",
                "/api/claw/school-distribution",
                "/api/province-school-distribution-analysis/deepseek",
                "/api/claw/school-compare",
                "/api/claw/positions",
                "/api/section-curriculum",
                "/api/section-industry-coop",
                "/api/section-certificate",
                "/api/section-practice",
                "/api/section-faculty",
                "/api/education-distribution",
                "/api/experience-distribution",
                "/api/recruitment-painpoint",
                "/api/graduate-skill-gap",
                "/api/urgent-talent-types",
                "/api/key-enterprise-recruitment",
                "/api/province-key-enterprises",
                "/api/province-application-scenarios",
                "/api/salary-distribution",
                "/api/salary-tier",
                "/api/region/provinces",
                "/api/region/cities",
                "/api/region/districts",
                "/api/region/projects",
                "/api/region/summary",
                "/api/region-profile/provinces",
                "/api/region-profile/province",
                "/api/region-profile/cities",
                "/api/region-profile/city",
                "/api/sample-distribution",
                "/api/sample-situation-analysis",
                "/api/sample-situation",
                "/api/sample-situation-analysis/deepseek",
                "/api/sample-situation/deepseek",
                "/api/sample-situation-report",
                "/api/sample-situation-description",
                "/api/talent-report/tasks",
                "/api/talent-report/task",
                "/api/talent-report/task/snapshot/bundle",
                "/api/talent-report/task/snapshot/manifest",
                "/api/survey-purpose",
                "/api/dify/application-field",
                "/api/dify/application-fields",
                "/api/dify/section",
                "/api/dify/sections",
                "/api/admin/status",
                "/api/admin/workflow-status",
                "/api/admin/store",
                "/api/admin/logs",
                "/api/admin/scripts",
                "/api/admin/scripts/status",
                "/api/admin/scripts/logs",
                "/api/admin/scripts/schedule",
                "/api/admin/files",
                "/api/admin/file",
                "/health",
            }:
                self.write_json({"ok": False, "error": "Not found"}, status=404)
                return
            if parsed.path == "/health":
                self.write_json({"ok": True})
                return
            query = parse_qs(parsed.query)
            if parsed.path == "/api/talent-report/task/snapshot/bundle":
                report_id = (
                    query.get("report_id", [""])[0]
                    or query.get("reportId", [""])[0]
                    or query.get("task_id", [""])[0]
                    or query.get("taskId", [""])[0]
                ).strip()
                if not report_id:
                    self.write_json({"ok": False, "error": "Missing report_id"}, status=400)
                    return
                self.serve_report_snapshot_bundle(report_id)
                return
            if parsed.path == "/api/talent-report/tasks":
                try:
                    tenant_id, _owner_id = resolve_report_task_scope()
                    limit = query_optional_int(query, "limit", 20) or 20
                    self.write_json({"ok": True, "data": state.list_report_tasks(tenant_id, limit=limit)})
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return
            if parsed.path == "/api/talent-report/task":
                try:
                    tenant_id, _owner_id = resolve_report_task_scope()
                    report_id = (
                        query.get("report_id", [""])[0]
                        or query.get("reportId", [""])[0]
                        or query.get("task_id", [""])[0]
                        or query.get("taskId", [""])[0]
                    ).strip()
                    if not report_id:
                        self.write_json({"ok": False, "error": "Missing report_id"}, status=400)
                        return
                    task = state.get_report_task(tenant_id, report_id)
                    if not task:
                        self.write_json({"ok": False, "error": "Report task not found"}, status=404)
                        return
                    self.write_json({"ok": True, "data": task})
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return
            if parsed.path == "/api/talent-report/task/snapshot/manifest":
                try:
                    tenant_id, _owner_id = resolve_report_task_scope()
                    report_id = (
                        query.get("report_id", [""])[0]
                        or query.get("reportId", [""])[0]
                        or query.get("task_id", [""])[0]
                        or query.get("taskId", [""])[0]
                    ).strip()
                    if not report_id:
                        self.write_json({"ok": False, "error": "Missing report_id"}, status=400)
                        return
                    manifest = state.get_report_task_snapshot_manifest(tenant_id, report_id)
                    if not manifest:
                        self.write_json({"ok": False, "error": "Report task not found"}, status=404)
                        return
                    self.write_json({"ok": True, "data": manifest})
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return
            if parsed.path == "/api/industry-scale":
                try:
                    province = (
                        query.get("province", [""])[0]
                        or query.get("selectedProvince", [""])[0]
                        or query.get("provinceName", [""])[0]
                    ).strip()
                    city = query.get("city", [""])[0].strip()
                    major = (
                        query.get("major", [""])[0]
                        or query.get("major_name", [""])[0]
                        or query.get("major_title", [""])[0]
                        or query.get("professional", [""])[0]
                    ).strip()
                    refresh = query_bool(query, "refresh", False)
                    payload = state.get_industry_scale(province, city, major, refresh=refresh)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - keep report page responsive.
                    traceback.print_exc()
                    self.write_json(
                        {
                            "ok": True,
                            "data": {
                                "content": "产业规模数据段暂不可用。",
                                "analysis": "后端生成产业规模数据段时出现异常，已返回 200 空态，避免页面卡住。",
                                "sources": [],
                                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                                "fallback": True,
                                "fallbackReason": str(exc),
                            },
                        }
                    )
                return
            if parsed.path == "/api/policy-store":
                region = query.get("region", [""])[0].strip()
                province = (
                    query.get("province", [""])[0].strip()
                    or query.get("selectedProvince", [""])[0].strip()
                    or query.get("provinceName", [""])[0].strip()
                )
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                refresh_regional = query_bool(query, "refresh_regional", False)
                self.write_json({"ok": True, "data": state.get_public_policy_store(province, city, district, refresh_regional=refresh_regional, raw_region=region)})
                return
            if self.is_admin_path(parsed.path) and not self.require_admin_auth():
                return
            if parsed.path == "/api/admin/status":
                self.write_json(state.get_admin_status())
                return
            if parsed.path == "/api/admin/workflow-status":
                self.write_json(state.get_workflow_status())
                return
            if parsed.path == "/api/admin/store":
                self.write_json({"ok": True, "data": state.load_store_payload() or {}})
                return
            if parsed.path == "/api/admin/files":
                self.write_json({"ok": True, "files": state.list_output_files()})
                return
            if parsed.path == "/api/admin/file":
                query = parse_qs(parsed.query)
                name = Path(query.get("name", [""])[0]).name
                if not name:
                    self.write_json({"ok": False, "error": "Missing file name"}, status=400)
                    return
                output_dir = Path(state.args.output_dir).resolve()
                file_path = (output_dir / name).resolve()
                if output_dir not in file_path.parents or not file_path.is_file():
                    self.write_json({"ok": False, "error": "File not found"}, status=404)
                    return
                text = read_text(file_path)[-60000:]
                self.write_json({"ok": True, "name": name, "text": text})
                return
            if parsed.path == "/api/admin/logs":
                query = parse_qs(parsed.query)
                name = query.get("name", ["server.err.log"])[0]
                try:
                    lines = int(query.get("lines", ["50"])[0])
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid lines"}, status=400)
                    return
                payload = state.read_log_tail(name=name, lines=lines)
                self.write_json(payload, status=200 if payload.get("ok") else 400)
                return
            if parsed.path == "/api/admin/scripts":
                self.write_json(state.get_admin_scripts())
                return
            if parsed.path == "/api/admin/scripts/status":
                query = parse_qs(parsed.query)
                script_key = query.get("scriptKey", [""])[0].strip()
                if not script_key:
                    self.write_json({"ok": False, "error": "Missing scriptKey"}, status=400)
                    return
                payload = state.get_admin_script_status(script_key)
                self.write_json(payload, status=200 if payload.get("ok") else 404)
                return
            if parsed.path == "/api/admin/scripts/logs":
                query = parse_qs(parsed.query)
                script_key = query.get("scriptKey", [""])[0].strip()
                if not script_key:
                    self.write_json({"ok": False, "error": "Missing scriptKey"}, status=400)
                    return
                try:
                    lines = int(query.get("lines", ["50"])[0])
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid lines"}, status=400)
                    return
                payload = state.read_admin_script_log_tail(script_key, lines=lines)
                self.write_json(payload, status=200 if payload.get("ok") else 404)
                return
            if parsed.path == "/api/admin/scripts/schedule":
                query = parse_qs(parsed.query)
                script_key = query.get("scriptKey", [""])[0].strip() or None
                try:
                    schedules = state.get_script_schedule(script_key)
                except KeyError:
                    self.write_json({"ok": False, "error": "Unknown scriptKey"}, status=404)
                    return
                self.write_json({"ok": True, "schedules": schedules, "path": str(state.script_schedule_path())})
                return
            if parsed.path == "/api/macro-background/stream":
                self.write_event_stream()
                return

            if parsed.path == "/api/industry-chain":
                try:
                    payload = state.get_industry_chain()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/regional-industry-city-geo":
                province = (
                    query.get("province", [""])[0]
                    or query.get("selectedProvince", [""])[0]
                    or query.get("provinceName", [""])[0]
                ).strip()
                try:
                    payload = fetch_regional_industry_city_geo(province)
                    self.write_json(
                        {
                            "ok": True,
                            "province": payload["province"],
                            "adcode": payload["adcode"],
                            "source": payload["source"],
                            "featureCount": payload["featureCount"],
                            "data": payload["geojson"],
                        }
                    )
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/regional-industry-map":
                region = (
                    query.get("region", [""])[0]
                    or query.get("region_area", [""])[0]
                    or query.get("area", [""])[0]
                ).strip()
                province = query.get("province", [""])[0].strip()
                region, province = resolve_region_alias_scope(region, province)
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                try:
                    payload = state.get_regional_industry_map(province, city, district, region)
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    scope = normalize_report_scope(region, province, city, district)
                    payload = empty_regional_industry_map_payload(scope, str(exc))
                    self.write_json({"ok": True, "data": payload, "warning": str(exc)})
                return

            if parsed.path == "/api/regional-policy-background":
                region = (
                    query.get("region", [""])[0]
                    or query.get("region_area", [""])[0]
                    or query.get("area", [""])[0]
                ).strip()
                province = (
                    query.get("province", [""])[0]
                    or query.get("selectedProvince", [""])[0]
                    or query.get("provinceName", [""])[0]
                ).strip()
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                selection_context_raw = query.get("selection_context", [""])[0].strip()
                selection_context_payload: dict[str, Any] = {}
                if selection_context_raw:
                    try:
                        parsed_selection_context = json.loads(selection_context_raw)
                        if isinstance(parsed_selection_context, dict):
                            selection_context_payload = parsed_selection_context
                    except (TypeError, json.JSONDecodeError):
                        selection_context_payload = {}
                if not province and selection_context_payload:
                    province = str(selection_context_payload.get("province") or "").strip()
                if not city and selection_context_payload:
                    city = str(selection_context_payload.get("city") or "").strip()
                if not district and selection_context_payload:
                    district = str(selection_context_payload.get("district") or "").strip()
                if not region and selection_context_payload:
                    region = str(selection_context_payload.get("regionArea") or selection_context_payload.get("region") or "").strip()
                explicit_province = province
                refresh = query_bool(query, "refresh", False)
                inferred_province = ""
                if not province:
                    inferred_province = infer_regional_policy_province(city, district, region)
                    province = inferred_province
                received_params = {
                    "region": query.get("region", [""])[0].strip() or None,
                    "region_area": query.get("region_area", [""])[0].strip() or None,
                    "area": query.get("area", [""])[0].strip() or None,
                    "province": query.get("province", [""])[0].strip() or None,
                    "selectedProvince": query.get("selectedProvince", [""])[0].strip() or None,
                    "provinceName": query.get("provinceName", [""])[0].strip() or None,
                    "cityProvided": bool(city),
                    "districtProvided": bool(district),
                    "refresh": query.get("refresh", [""])[0].strip() or None,
                    "selection_context": selection_context_raw or None,
                }
                parsed_params = {
                    "region": region or None,
                    "province": province or None,
                    "cityUsedForPolicyBackground": None,
                    "districtUsedForPolicyBackground": None,
                    "refresh": refresh,
                    "provinceSource": "province"
                    if explicit_province and query.get("province", [""])[0].strip()
                    else "selectedProvince"
                    if explicit_province and query.get("selectedProvince", [""])[0].strip()
                    else "provinceName"
                    if explicit_province and query.get("provinceName", [""])[0].strip()
                    else "inferredFromCityDistrictOrRegion"
                    if inferred_province
                    else None,
                    "inferredProvince": inferred_province or None,
                }
                debug = {
                    "receivedQuery": received_params,
                    "parsedParams": parsed_params,
                    "requiredPrimaryParam": "province",
                    "aliasParams": ["selectedProvince", "provinceName"],
                }
                accepted_params = ["region", "region_area", "area", "province", "selectedProvince", "provinceName", "city", "district", "refresh", "selection_context"]
                required_params = ["province"]
                if not province:
                    hint = direct_admin_province_hint(city)
                    self.write_json(
                        {
                            "ok": True,
                            "error": "Missing province",
                            "message": "区域背景接口缺少必填主字段 province；selectedProvince/provinceName 仅作为兼容别名，前端应优先传 province。",
                            "hint": hint or "请传入具体省份，例如 province=陕西省；只传 region/region_area 不会回退全国。",
                            "data": {
                                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                                "filter": {"region": region or None, "province": None, "city": city or None, "district": district or None},
                                "regional_policy_background": "",
                                "regionalPolicyBackground": "",
                                "regionalPolicyParagraphs": [],
                                "regional_policy_sources": [],
                                "regionalPolicySources": [],
                                "sourcePolicyCount": 0,
                                "cacheHit": False,
                                "missingProvince": True,
                                "dataPath": str(REGIONAL_POLICY_BACKGROUND_DATA_FILE),
                            },
                            "acceptedParams": accepted_params,
                            "requiredParams": required_params,
                            "receivedParams": received_params,
                            "debug": debug,
                        }
                    )
                    return
                try:
                    payload = state.get_regional_policy_background(province, city, district, refresh=refresh, raw_region=region)
                    payload["debug"] = debug
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "acceptedParams": accepted_params,
                            "requiredParams": required_params,
                            "receivedParams": received_params,
                            "debug": debug,
                        },
                        status=400,
                    )
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json(
                        {
                            "ok": False,
                            "error": str(exc),
                            "acceptedParams": accepted_params,
                            "requiredParams": required_params,
                            "receivedParams": received_params,
                            "debug": debug,
                        },
                        status=500,
                    )
                return

            if parsed.path == "/api/talent-demand-map":
                scope = query.get("scope", [""])[0].strip().lower()
                region = query.get("region", [""])[0].strip()
                province = query.get("province", [""])[0].strip()
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                major = (
                    query.get("major", [""])[0].strip()
                    or query.get("major_name", [""])[0].strip()
                    or query.get("major_title", [""])[0].strip()
                    or query.get("professional", [""])[0].strip()
                )
                position_titles = (
                    query.get("position_titles", [""])[0].strip()
                    or query.get("job_titles", [""])[0].strip()
                    or query.get("jobs", [""])[0].strip()
                    or query.get("job", [""])[0].strip()
                )
                position_ids = query_position_ids(query)
                l1_ids = query.get("position_l1_ids", [""])[0].strip() or query.get("l1_ids", [""])[0].strip()
                l2_ids = query.get("position_l2_ids", [""])[0].strip() or query.get("l2_ids", [""])[0].strip()
                l3_ids = query.get("position_l3_ids", [""])[0].strip() or query.get("l3_ids", [""])[0].strip()
                if scope in {"national", "china", "nationwide", "全国"}:
                    region = ""
                    province = ""
                    city = ""
                    district = ""
                try:
                    payload = state.get_talent_demand_map(
                        province,
                        city,
                        district,
                        region,
                        major,
                        position_titles,
                        position_ids,
                        l1_ids,
                        l2_ids,
                        l3_ids,
                    )
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path in {"/api/talent-demand-national-analysis", "/api/national-demand-analysis"}:
                try:
                    refresh = query_bool(query, "refresh", False)
                    payload = state.get_talent_demand_national_analysis(refresh=refresh)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - keep report page responsive.
                    traceback.print_exc()
                    try:
                        source_data = state.build_talent_demand_national_source_data()
                        fallback_content = state.deterministic_talent_demand_national_analysis(source_data)
                    except Exception:  # noqa: BLE001
                        source_data = {}
                        fallback_content = "全国低空经济与无人机相关岗位需求分析暂不可用，后端读取地图结构化数据时出现异常。"
                    self.write_json(
                        {
                            "ok": True,
                            "data": {
                                "content": fallback_content,
                                "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                                "fallback": True,
                                "fallbackReason": str(exc),
                                "sourceData": source_data,
                                "filter": {"scope": "national", "province": None, "city": None, "district": None},
                                "source": {
                                    "endpoint": "/api/talent-demand-map",
                                    "table": "lengjing.ylt_claw_jobs",
                                },
                            },
                        }
                    )
                return

            if parsed.path == "/api/talent-demand-rank":
                scope = query.get("scope", [""])[0].strip().lower()
                region = query.get("region", [""])[0].strip()
                province = query.get("province", [""])[0].strip()
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                major = (
                    query.get("major", [""])[0].strip()
                    or query.get("major_name", [""])[0].strip()
                    or query.get("major_title", [""])[0].strip()
                    or query.get("professional", [""])[0].strip()
                )
                position_titles = (
                    query.get("position_titles", [""])[0].strip()
                    or query.get("job_titles", [""])[0].strip()
                    or query.get("jobs", [""])[0].strip()
                    or query.get("job", [""])[0].strip()
                )
                position_ids = query_position_ids(query)
                l1_ids = query.get("position_l1_ids", [""])[0].strip() or query.get("l1_ids", [""])[0].strip()
                l2_ids = query.get("position_l2_ids", [""])[0].strip() or query.get("l2_ids", [""])[0].strip()
                l3_ids = query.get("position_l3_ids", [""])[0].strip() or query.get("l3_ids", [""])[0].strip()
                if scope in {"national", "china", "nationwide", "全国"}:
                    region = ""
                    province = ""
                    city = ""
                    district = ""
                try:
                    limit = int(query.get("limit", ["20"])[0])
                    payload = state.get_talent_demand_rank(
                        province,
                        city,
                        limit,
                        major,
                        district,
                        region,
                        position_titles,
                        position_ids,
                        l1_ids,
                        l2_ids,
                        l3_ids,
                    )
                    payload = ensure_talent_demand_rank_totals(payload)
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/position-capability-profiles":
                position_ids = split_query_ints(query_position_ids(query))
                position_titles_text = (
                    query.get("position_titles", [""])[0].strip()
                    or query.get("job_titles", [""])[0].strip()
                    or query.get("jobs", [""])[0].strip()
                    or query.get("job", [""])[0].strip()
                )
                position_titles = [
                    title.strip()
                    for title in re.split(r"[、,，;；\n\r]+", position_titles_text)
                    if title.strip()
                ]
                try:
                    profiles = state.get_position_profiles_for_selection(position_ids, position_titles)
                    self.write_json(
                        {
                            "ok": True,
                            "data": {
                                "items": profiles,
                                "count": len(profiles),
                                "source": {
                                    "table": f"lengjing.{POSITION_PROFILE_TABLE}",
                                    "positionIds": position_ids,
                                    "positionTitles": position_titles,
                                },
                            },
                        }
                    )
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/regional-job-demand-scope":
                region = query.get("region", [""])[0].strip() or query.get("region_area", [""])[0].strip()
                province = (
                    query.get("province", [""])[0].strip()
                    or query.get("selectedProvince", [""])[0].strip()
                    or query.get("provinceName", [""])[0].strip()
                )
                city = query.get("city", [""])[0].strip()
                major = (
                    query.get("major", [""])[0].strip()
                    or query.get("major_name", [""])[0].strip()
                    or query.get("major_title", [""])[0].strip()
                    or query.get("professional", [""])[0].strip()
                )
                position_titles = (
                    query.get("position_titles", [""])[0].strip()
                    or query.get("job_titles", [""])[0].strip()
                    or query.get("jobs", [""])[0].strip()
                    or query.get("job", [""])[0].strip()
                )
                position_ids = query_position_ids(query)
                l1_ids = query.get("position_l1_ids", [""])[0].strip() or query.get("l1_ids", [""])[0].strip()
                l2_ids = query.get("position_l2_ids", [""])[0].strip() or query.get("l2_ids", [""])[0].strip()
                l3_ids = query.get("position_l3_ids", [""])[0].strip() or query.get("l3_ids", [""])[0].strip()
                try:
                    limit = int(query.get("limit", ["20"])[0])
                    payload = state.get_regional_job_demand_scope(
                        raw_province=province,
                        raw_city=city,
                        raw_major=major,
                        raw_region=region,
                        raw_position_titles=position_titles,
                        raw_position_ids=position_ids,
                        raw_l1_ids=l1_ids,
                        raw_l2_ids=l2_ids,
                        raw_l3_ids=l3_ids,
                        limit=limit,
                    )
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/school-major-map":
                try:
                    major_id = query.get("major_id", ["0"])[0].strip()
                    school_level = query.get("school_level", [""])[0].strip()
                    self.write_ascii_json(state.get_school_major_map(major_id, school_level))
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_ascii_json({"success": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/school-samples":
                try:
                    province = query.get("province", [""])[0].strip()
                    major = (
                        query.get("major", [""])[0].strip()
                        or query.get("major_name", [""])[0].strip()
                        or query.get("major_title", [""])[0].strip()
                        or query.get("profession", [""])[0].strip()
                    )
                    major_id = query.get("major_id", ["0"])[0].strip()
                    limit = query.get("limit", ["5"])[0].strip()
                    self.write_json({"ok": True, "data": state.get_school_samples(province, major, major_id, limit)})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/claw/school-distribution":
                try:
                    major_id = query.get("major_id", ["0"])[0].strip()
                    province = query.get("province", [""])[0].strip()
                    limit = query.get("limit", ["10000"])[0].strip()
                    school_level = query.get("school_level", [""])[0].strip()
                    city = query.get("city", [""])[0].strip()
                    county = query.get("county", [""])[0].strip() or query.get("district", [""])[0].strip()
                    self.write_json({"ok": True, "data": state.get_claw_school_distribution(major_id, province, limit, school_level, city, county)})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/province-school-distribution-analysis/deepseek":
                try:
                    major_id = query.get("major_id", ["0"])[0].strip()
                    province = query.get("province", [""])[0].strip()
                    major = (
                        query.get("major", [""])[0].strip()
                        or query.get("major_title", [""])[0].strip()
                        or query.get("major_name", [""])[0].strip()
                    )
                    school_level = query.get("school_level", [""])[0].strip()
                    refresh = query.get("refresh", ["0"])[0].strip() in {"1", "true", "yes", "on"}
                    payload = state.get_province_school_distribution_analysis(major_id, province, major, school_level, refresh)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/claw/school-compare":
                try:
                    ids = query.get("ids", [""])[0].strip()
                    major_id = query.get("major_id", ["0"])[0].strip()
                    self.write_json({"ok": True, "data": state.get_claw_school_compare(ids, major_id)})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/claw/positions":
                try:
                    self.write_json({"ok": True, "data": state.get_claw_positions()})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/section-curriculum":
                major = query.get("major", [""])[0].strip()
                try:
                    payload = state.get_section_curriculum(major)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/section-industry-coop":
                province = query.get("province", [""])[0].strip()
                try:
                    payload = state.get_section_industry_coop(province)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/section-certificate":
                major = query.get("major", [""])[0].strip()
                try:
                    payload = state.get_section_certificate(major)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/section-practice":
                province = query.get("province", [""])[0].strip()
                major = query.get("major", [""])[0].strip()
                try:
                    payload = state.get_section_practice(province, major)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/section-faculty":
                province = query.get("province", [""])[0].strip()
                major = query.get("major", [""])[0].strip()
                try:
                    payload = state.get_section_faculty(province, major)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/education-distribution":
                title = query.get("title", [""])[0].strip()
                region = query.get("region", [""])[0].strip() or query.get("region_area", [""])[0].strip()
                province = (
                    query.get("province", [""])[0].strip()
                    or query.get("selectedProvince", [""])[0].strip()
                    or query.get("provinceName", [""])[0].strip()
                )
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                position_titles = (
                    query.get("position_titles", [""])[0].strip()
                    or query.get("job_titles", [""])[0].strip()
                    or query.get("jobs", [""])[0].strip()
                    or query.get("job", [""])[0].strip()
                )
                position_ids = query_position_ids(query)
                l1_ids = query.get("position_l1_ids", [""])[0].strip() or query.get("l1_ids", [""])[0].strip()
                l2_ids = query.get("position_l2_ids", [""])[0].strip() or query.get("l2_ids", [""])[0].strip()
                l3_ids = query.get("position_l3_ids", [""])[0].strip() or query.get("l3_ids", [""])[0].strip()
                try:
                    payload = state.get_education_distribution(
                        raw_title=title,
                        raw_province=province,
                        raw_city=city,
                        raw_district=district,
                        raw_region=region,
                        raw_position_titles=position_titles,
                        raw_position_ids=position_ids,
                        raw_l1_ids=l1_ids,
                        raw_l2_ids=l2_ids,
                        raw_l3_ids=l3_ids,
                    )
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/experience-distribution":
                title = query.get("title", [""])[0].strip()
                region = query.get("region", [""])[0].strip() or query.get("region_area", [""])[0].strip()
                province = (
                    query.get("province", [""])[0].strip()
                    or query.get("selectedProvince", [""])[0].strip()
                    or query.get("provinceName", [""])[0].strip()
                )
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                position_titles = (
                    query.get("position_titles", [""])[0].strip()
                    or query.get("job_titles", [""])[0].strip()
                    or query.get("jobs", [""])[0].strip()
                    or query.get("job", [""])[0].strip()
                )
                position_ids = query_position_ids(query)
                l1_ids = query.get("position_l1_ids", [""])[0].strip() or query.get("l1_ids", [""])[0].strip()
                l2_ids = query.get("position_l2_ids", [""])[0].strip() or query.get("l2_ids", [""])[0].strip()
                l3_ids = query.get("position_l3_ids", [""])[0].strip() or query.get("l3_ids", [""])[0].strip()
                try:
                    payload = state.get_experience_distribution(
                        raw_title=title,
                        raw_province=province,
                        raw_city=city,
                        raw_district=district,
                        raw_region=region,
                        raw_position_titles=position_titles,
                        raw_position_ids=position_ids,
                        raw_l1_ids=l1_ids,
                        raw_l2_ids=l2_ids,
                        raw_l3_ids=l3_ids,
                    )
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/recruitment-painpoint":
                try:
                    payload = state.get_recruitment_painpoint()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/graduate-skill-gap":
                try:
                    payload = state.get_graduate_skill_gap()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/urgent-talent-types":
                try:
                    payload = state.get_urgent_talent_types()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/key-enterprise-recruitment":
                try:
                    limit = int(query.get("limit", ["6"])[0])
                    payload = state.get_key_enterprise_recruitment(limit)
                    self.write_json({"ok": True, "data": payload})
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid limit"}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/province-key-enterprises":
                try:
                    region = (
                        query.get("region", [""])[0]
                        or query.get("region_area", [""])[0]
                        or query.get("area", [""])[0]
                    ).strip()
                    province = (
                        query.get("province", [""])[0]
                        or query.get("selectedProvince", [""])[0]
                        or query.get("provinceName", [""])[0]
                    ).strip()
                    region, province = resolve_region_alias_scope(region, province)
                    city = query.get("city", [""])[0].strip()
                    district = query.get("district", [""])[0].strip()
                    payload = state.get_province_key_enterprises(province, city, district)
                    self.write_json({"ok": True, **payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/province-application-scenarios":
                try:
                    region = (
                        query.get("region", [""])[0]
                        or query.get("region_area", [""])[0]
                        or query.get("area", [""])[0]
                    ).strip()
                    province = (
                        query.get("province", [""])[0]
                        or query.get("selectedProvince", [""])[0]
                        or query.get("provinceName", [""])[0]
                    ).strip()
                    region, province = resolve_region_alias_scope(region, province)
                    city = query.get("city", [""])[0].strip()
                    district = query.get("district", [""])[0].strip()
                    payload = state.get_province_application_scenarios(province, city, district)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/salary-distribution":
                title = query.get("title", [""])[0].strip()
                region = query.get("region", [""])[0].strip() or query.get("region_area", [""])[0].strip()
                province = (
                    query.get("province", [""])[0].strip()
                    or query.get("selectedProvince", [""])[0].strip()
                    or query.get("provinceName", [""])[0].strip()
                )
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                position_titles = (
                    query.get("position_titles", [""])[0].strip()
                    or query.get("job_titles", [""])[0].strip()
                    or query.get("jobs", [""])[0].strip()
                    or query.get("job", [""])[0].strip()
                )
                position_ids = query_position_ids(query)
                l1_ids = query.get("position_l1_ids", [""])[0].strip() or query.get("l1_ids", [""])[0].strip()
                l2_ids = query.get("position_l2_ids", [""])[0].strip() or query.get("l2_ids", [""])[0].strip()
                l3_ids = query.get("position_l3_ids", [""])[0].strip() or query.get("l3_ids", [""])[0].strip()
                try:
                    payload = state.get_salary_distribution(
                        raw_title=title,
                        raw_province=province,
                        raw_city=city,
                        raw_district=district,
                        raw_region=region,
                        raw_position_titles=position_titles,
                        raw_position_ids=position_ids,
                        raw_l1_ids=l1_ids,
                        raw_l2_ids=l2_ids,
                        raw_l3_ids=l3_ids,
                    )
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/salary-tier":
                province = query.get("province", [""])[0].strip()
                try:
                    payload = state.get_salary_tier(province)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region/provinces":
                try:
                    self.write_json({"ok": True, "data": state.get_region_provinces(exclude_overseas=not query_bool(query, "include_overseas", False))})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region/cities":
                province = query.get("province", [""])[0].strip()
                try:
                    self.write_json({"ok": True, "data": state.get_region_cities(province, exclude_overseas=not query_bool(query, "include_overseas", False))})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region/districts":
                province = query.get("province", [""])[0].strip()
                city = query.get("city", [""])[0].strip()
                try:
                    self.write_json({"ok": True, "data": state.get_region_districts(province, city, exclude_overseas=not query_bool(query, "include_overseas", False))})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region/projects":
                try:
                    limit = int(query.get("limit", ["20"])[0])
                    min_year = query_optional_int(query, "min_year", None)
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid limit or min_year"}, status=400)
                    return
                region = query.get("region", [""])[0].strip() or None
                province = query.get("province", [""])[0].strip() or None
                city = query.get("city", [""])[0].strip() or None
                district = query.get("district", [""])[0].strip() or None
                uav_only = query_bool(query, "uav_only", False)
                exclude_overseas = not query_bool(query, "include_overseas", False)
                try:
                    self.write_json({"ok": True, "data": state.get_region_projects(province, city, district, limit, uav_only=uav_only, min_year=min_year, exclude_overseas=exclude_overseas, region=region)})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region/summary":
                region = query.get("region", [""])[0].strip() or None
                province = query.get("province", [""])[0].strip() or None
                try:
                    min_year = query_optional_int(query, "min_year", 2020)
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid min_year"}, status=400)
                    return
                uav_only = query_bool(query, "uav_only", True)
                exclude_overseas = not query_bool(query, "include_overseas", False)
                try:
                    self.write_json({"ok": True, "data": state.get_region_summary(province, uav_only=uav_only, min_year=min_year, exclude_overseas=exclude_overseas, region=region)})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region-profile/provinces":
                try:
                    self.write_json({"ok": True, "data": state.get_region_profile_provinces()})
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region-profile/province":
                name = query.get("name", [""])[0].strip()
                try:
                    self.write_json({"ok": True, "data": state.get_region_profile_province(name)})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=404 if "not found" in str(exc).lower() else 400)
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region-profile/cities":
                province = query.get("province", [""])[0].strip()
                try:
                    self.write_json({"ok": True, "data": state.get_region_profile_cities(province)})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region-profile/city":
                province = query.get("province", [""])[0].strip()
                city = query.get("city", [""])[0].strip()
                try:
                    self.write_json({"ok": True, "data": state.get_region_profile_city(province, city)})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=404 if "not found" in str(exc).lower() else 400)
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/sample-distribution":
                try:
                    region = (
                        query.get("region", [""])[0]
                        or query.get("region_area", [""])[0]
                        or query.get("area", [""])[0]
                    ).strip()
                    province = query.get("province", [""])[0].strip()
                    region, province = resolve_region_alias_scope(region, province)
                    city = query.get("city", [""])[0].strip()
                    district = query.get("district", [""])[0].strip()
                    payload = state.get_sample_distribution(province, city, district, region)
                    payload["debug"] = {
                        "receivedQuery": {
                            "region": query.get("region", [""])[0].strip() or None,
                            "region_area": query.get("region_area", [""])[0].strip() or None,
                            "area": query.get("area", [""])[0].strip() or None,
                            "province": province or None,
                            "city": city or None,
                            "district": district or None,
                        },
                        "parsedScope": payload.get("scope") or {},
                    }
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    scope = normalize_report_scope(region, province, city, district)
                    payload = empty_sample_distribution_payload(scope, str(exc))
                    payload["debug"] = {
                        "receivedQuery": {
                            "region": query.get("region", [""])[0].strip() or None,
                            "region_area": query.get("region_area", [""])[0].strip() or None,
                            "area": query.get("area", [""])[0].strip() or None,
                            "province": province or None,
                            "city": city or None,
                            "district": district or None,
                        },
                        "parsedScope": payload.get("scope") or {},
                    }
                    self.write_json({"ok": True, "data": payload, "warning": str(exc)})
                return

            if self.is_sample_situation_path(parsed.path):
                self.write_sample_situation_analysis(parsed)
                return

            if parsed.path == "/api/survey-purpose":
                province = query.get("province", [""])[0].strip()
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                region = query.get("region", [""])[0].strip()
                major_name = (
                    query.get("major_title", [""])[0].strip()
                    or query.get("major_name", [""])[0].strip()
                    or query.get("major", [""])[0].strip()
                    or "相关专业"
                )
                raw_grade = query.get("grade", [""])[0].strip()
                grade_label = (
                    query.get("grade_label", [""])[0].strip()
                    or REPORT_GRADE_LABELS.get(raw_grade, raw_grade)
                    or "相关层次"
                )
                school_name = query.get("school_name", [""])[0].strip()
                refresh = query.get("refresh", ["0"])[0] == "1"
                try:
                    payload = state.get_survey_purpose(
                        region=region,
                        major_name=major_name,
                        school_name=school_name,
                        refresh=refresh,
                        grade_label=grade_label,
                        province=province,
                        city=city,
                        district=district,
                    )
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/dify/application-fields":
                cache = load_application_fields_cache()
                cache = ensure_cached_markdown_images(cache, save_application_fields_cache)
                self.write_json(
                    {
                        "ok": True,
                        "fields": list(APPLICATION_FIELDS),
                        "data": {field: cache.get(field, "") for field in APPLICATION_FIELDS},
                    }
                )
                return

            if parsed.path == "/api/dify/application-field":
                field = query.get("query", [""])[0].strip()
                refresh = query.get("refresh", ["0"])[0] == "1"
                if field not in APPLICATION_FIELDS:
                    self.write_json(
                        {"ok": False, "error": f"unknown field: {field!r}"}, status=400
                    )
                    return
                cache = load_application_fields_cache()
                cache = ensure_cached_markdown_images(cache, save_application_fields_cache)
                if not refresh and cache.get(field):
                    self.write_json(
                        {"ok": True, "field": field, "answer": cache[field], "cached": True}
                    )
                    return
                try:
                    answer = call_dify_chat(field)
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=502)
                    return
                cache[field] = answer
                try:
                    save_application_fields_cache(cache)
                except OSError as exc:
                    traceback.print_exc()
                    self.write_json(
                        {"ok": True, "field": field, "answer": answer, "cached": False, "warning": f"cache write failed: {exc}"}
                    )
                    return
                self.write_json(
                    {"ok": True, "field": field, "answer": answer, "cached": False}
                )
                return

            if parsed.path == "/api/dify/sections":
                cache = load_dify_sections_cache()
                cache = ensure_cached_markdown_images(cache, save_dify_sections_cache)
                self.write_json(
                    {
                        "ok": True,
                        "ids": list(DIFY_SECTIONS.keys()),
                        "data": {sid: cache.get(sid, "") for sid in DIFY_SECTIONS},
                    }
                )
                return

            if parsed.path == "/api/dify/section":
                section_id = query.get("id", [""])[0].strip()
                refresh = query.get("refresh", ["0"])[0] == "1"
                if section_id not in DIFY_SECTIONS:
                    self.write_json(
                        {"ok": False, "error": f"unknown section id: {section_id!r}"},
                        status=400,
                    )
                    return
                cache = load_dify_sections_cache()
                cache = ensure_cached_markdown_images(cache, save_dify_sections_cache)
                if not refresh and cache.get(section_id):
                    self.write_json(
                        {"ok": True, "id": section_id, "answer": cache[section_id], "cached": True}
                    )
                    return
                try:
                    answer = call_dify_chat(DIFY_SECTIONS[section_id])
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=502)
                    return
                cache[section_id] = answer
                try:
                    save_dify_sections_cache(cache)
                except OSError as exc:
                    traceback.print_exc()
                    self.write_json(
                        {"ok": True, "id": section_id, "answer": answer, "cached": False, "warning": f"cache write failed: {exc}"}
                    )
                    return
                self.write_json(
                    {"ok": True, "id": section_id, "answer": answer, "cached": False}
                )
                return

            refresh = query.get("refresh", ["1"])[0] != "0"
            region = query.get("region", [""])[0].strip()
            province = query.get("province", [""])[0].strip()
            city = query.get("city", [""])[0].strip()
            district = query.get("district", [""])[0].strip()
            try:
                payload = state.get_payload(refresh=refresh, raw_province=province, raw_city=city, raw_district=district, raw_region=region)
                self.write_json({"ok": True, "data": payload})
            except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                traceback.print_exc()
                self.write_json({"ok": False, "error": str(exc)}, status=500)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if self.is_sample_situation_path(parsed.path):
                try:
                    body = _read_json_body(self, max_bytes=2_000_000)
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json(
                        {
                            "ok": False,
                            "error": f"样本情况说明请求解析失败：{exc}",
                            "message": f"样本情况说明请求解析失败：{exc}",
                            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                        }
                    )
                    return
                self.write_sample_situation_analysis(parsed, body)
                return
            if parsed.path == "/api/regional-major-match-analysis":
                try:
                    body = _read_json_body(self)
                    pack = body.get("analysisPack") if isinstance(body.get("analysisPack"), dict) else body
                    if not isinstance(pack, dict) or not pack:
                        raise ValueError("analysisPack is required")
                    cache_key = _analysis_pack_cache_key(pack)
                    cached = _regional_major_match_cache.get(cache_key)
                    if cached:
                        self.write_json({"ok": True, "data": {**cached, "content": _sanitize_analysis_content(str(cached.get("content") or "")), "cached": True}})
                        return
                    content = _sanitize_analysis_content(_call_regional_major_match_llm(pack))
                    payload = {
                        "content": content,
                        "cacheKey": cache_key,
                        "cached": False,
                        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
                    }
                    _regional_major_match_cache[cache_key] = payload
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - keep page responsive with explicit error.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return
            if parsed.path == "/api/section-analysis":
                try:
                    body = _read_json_body(self)
                    section = int(body.get("section") or 0)
                    province = str(body.get("province") or "").strip()
                    major = str(body.get("major") or "").strip()
                    if section in {CONCLUSION_ANALYSIS_SECTION, CONCLUSION_JOB_DEMAND_SECTION, CONCLUSION_EDUCATION_EXPERIENCE_SECTION, CONCLUSION_CAPABILITY_SECTION}:
                        selection = body.get("selection") if isinstance(body.get("selection"), dict) else {}
                        kwargs = {
                            "raw_region": str(selection.get("regionArea") or selection.get("region") or body.get("region") or "").strip(),
                            "raw_province": str(selection.get("province") or province or "").strip(),
                            "raw_city": str(selection.get("city") or body.get("city") or "").strip(),
                            "raw_district": str(selection.get("district") or body.get("district") or "").strip(),
                            "raw_major": major,
                        }
                        if section == CONCLUSION_ANALYSIS_SECTION:
                            payload = state.get_conclusion_regional_layout_analysis(**kwargs)
                        elif section == CONCLUSION_JOB_DEMAND_SECTION:
                            payload = state.get_conclusion_job_demand_analysis(**kwargs)
                        elif section == CONCLUSION_EDUCATION_EXPERIENCE_SECTION:
                            payload = state.get_conclusion_education_experience_analysis(**kwargs)
                        else:
                            payload = state.get_conclusion_capability_analysis(
                                **kwargs,
                                raw_position_titles=str(body.get("position_titles") or selection.get("positionLabel") or "").strip(),
                                raw_position_ids=str(body.get("position_ids") or "").strip(),
                                raw_l1_ids=str(body.get("position_l1_ids") or "").strip(),
                                raw_l2_ids=str(body.get("position_l2_ids") or "").strip(),
                                raw_l3_ids=str(body.get("position_l3_ids") or "").strip(),
                            )
                    else:
                        payload = state.get_section_analysis(section, province, major)
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - keep page responsive with explicit error.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return
            if parsed.path in {
                "/api/talent-report/task",
                "/api/talent-report/task/start",
                "/api/talent-report/task/delete",
                "/api/talent-report/task/snapshot/items",
            }:
                try:
                    body = _read_json_body(self, max_bytes=2_000_000)
                    tenant_id, owner_id = resolve_report_task_scope()
                    if parsed.path == "/api/talent-report/task":
                        selection = normalize_report_task_selection(body.get("selection") or body)
                        if not selection:
                            self.write_json({"ok": False, "error": "Missing selection"}, status=400)
                            return
                        force_new = bool(body.get("forceNew") or body.get("force_new"))
                        task = state.create_report_task(
                            tenant_id,
                            selection,
                            force_new=force_new,
                            owner_id=owner_id,
                        )
                        self.write_json({"ok": True, "data": task}, status=202)
                        return
                    report_id = str(
                        body.get("report_id")
                        or body.get("reportId")
                        or body.get("task_id")
                        or body.get("taskId")
                        or ""
                    ).strip()
                    if not report_id:
                        self.write_json({"ok": False, "error": "Missing report_id"}, status=400)
                        return
                    if parsed.path == "/api/talent-report/task/snapshot/items":
                        raw_item_keys = body.get("item_keys") or body.get("itemKeys") or []
                        if not isinstance(raw_item_keys, list):
                            self.write_json({"ok": False, "error": "item_keys must be an array"}, status=400)
                            return
                        snapshot = state.get_report_task_snapshot_items(tenant_id, report_id, raw_item_keys)
                        if snapshot is None:
                            self.write_json({"ok": False, "error": "Report task not found"}, status=404)
                            return
                        self.write_ascii_json({"ok": True, "data": snapshot})
                        return
                    if parsed.path == "/api/talent-report/task/start":
                        task = state.get_report_task(tenant_id, report_id)
                        if not task:
                            self.write_json({"ok": False, "error": "Report task not found"}, status=404)
                            return
                        if task.get("status") != "completed":
                            state.start_report_task_async(report_id)
                        self.write_json({"ok": True, "data": state.get_report_task(tenant_id, report_id)})
                        return
                    state.delete_report_task(tenant_id, report_id)
                    self.write_json({"ok": True})
                except Exception as exc:  # noqa: BLE001
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return
            if parsed.path not in {"/api/admin/run-workflow", "/api/admin/scripts/run", "/api/admin/scripts/schedule"}:
                self.write_json({"ok": False, "error": "Not found"}, status=404)
                return
            if not self.require_admin_auth():
                return
            if parsed.path == "/api/admin/scripts/run":
                try:
                    length = int(self.headers.get("Content-Length", "0") or 0)
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid Content-Length"}, status=400)
                    return
                try:
                    body = self.rfile.read(length).decode("utf-8") if length else "{}"
                    payload = json.loads(body or "{}")
                except json.JSONDecodeError:
                    self.write_json({"ok": False, "error": "Invalid JSON body"}, status=400)
                    return
                script_key = str(payload.get("scriptKey") or "").strip()
                if not script_key:
                    self.write_json({"ok": False, "error": "Missing scriptKey"}, status=400)
                    return
                started, job_id, error = state.start_admin_script_async(script_key, trigger="manual")
                if not started:
                    status = 409 if job_id else 400
                    if error == "Unknown scriptKey":
                        status = 404
                    self.write_json({"ok": False, "error": error, "jobId": job_id}, status=status)
                    return
                self.write_json({"ok": True, "scriptKey": script_key, "jobId": job_id, "status": "running"}, status=202)
                return
            if parsed.path == "/api/admin/scripts/schedule":
                try:
                    length = int(self.headers.get("Content-Length", "0") or 0)
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid Content-Length"}, status=400)
                    return
                try:
                    body = self.rfile.read(length).decode("utf-8") if length else "{}"
                    payload = json.loads(body or "{}")
                except json.JSONDecodeError:
                    self.write_json({"ok": False, "error": "Invalid JSON body"}, status=400)
                    return
                script_key = str(payload.get("scriptKey") or "").strip()
                if not script_key:
                    self.write_json({"ok": False, "error": "Missing scriptKey"}, status=400)
                    return
                schedule = payload.get("schedule", payload)
                if not isinstance(schedule, dict):
                    self.write_json({"ok": False, "error": "Invalid schedule"}, status=400)
                    return
                try:
                    saved = state.update_script_schedule(script_key, schedule)
                except KeyError:
                    self.write_json({"ok": False, "error": "Unknown scriptKey"}, status=404)
                    return
                self.write_json(
                    {
                        "ok": True,
                        "scriptKey": script_key,
                        "schedule": saved,
                        "path": str(state.script_schedule_path()),
                    }
                )
                return
            started, job_id, error = state.start_workflow_async(trigger="manual")
            if not started:
                self.write_json({"ok": False, "error": error, "jobId": job_id}, status=409)
                return
            self.write_json({"ok": True, "jobId": job_id, "status": "running"}, status=202)

        def log_message(self, format: str, *args: Any) -> None:
            if not state.args.quiet:
                super().log_message(format, *args)

        def write_json(self, payload: dict[str, Any], status: int = 200) -> None:
            body = json.dumps(sanitize_report_body_citations(payload), ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def write_ascii_json(self, payload: dict[str, Any], status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=True).encode("ascii")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def write_html(self, html: str, status: int = 200) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def serve_dify_image(self, raw_name: str) -> None:
            name = Path(raw_name).name
            if not name or "/" in name or "\\" in name:
                self.write_json({"ok": False, "error": "Invalid image name"}, status=400)
                return
            file_path = (APPLICATION_FIELDS_IMAGES_DIR / name).resolve()
            if APPLICATION_FIELDS_IMAGES_DIR.resolve() not in file_path.parents:
                self.write_json({"ok": False, "error": "Path traversal blocked"}, status=400)
                return
            if not file_path.is_file():
                self.write_json({"ok": False, "error": "Image not found"}, status=404)
                return
            ext = file_path.suffix.lower()
            content_type = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
                ".svg": "image/svg+xml",
                ".bmp": "image/bmp",
            }.get(ext, "application/octet-stream")
            data = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(data)

        def serve_report_snapshot_file(self, raw_path: str) -> None:
            from urllib.parse import unquote

            parts = [unquote(part) for part in raw_path.split("/")]
            if len(parts) != 3:
                self.write_json({"ok": False, "error": "Invalid snapshot file path"}, status=400)
                return
            report_id, item_key, filename = parts
            try:
                safe_item_key = _report_snapshot_asset_component(item_key, "item key")
                if Path(filename).name != filename or not re.fullmatch(r"[A-Za-z0-9._-]+", filename):
                    raise ReportSnapshotError("invalid report snapshot filename")
                tenant_id, _owner_id = resolve_report_task_scope()
                if not state.get_report_task(tenant_id, report_id):
                    self.write_json({"ok": False, "error": "Report task not found"}, status=404)
                    return
                task_dir = _report_snapshot_task_dir(report_id)
                file_path = (task_dir / safe_item_key / filename).resolve()
                if task_dir not in file_path.parents or not file_path.is_file():
                    self.write_json({"ok": False, "error": "Snapshot file not found"}, status=404)
                    return
            except (RuntimeError, ValueError, ReportSnapshotError) as exc:
                self.write_json({"ok": False, "error": str(exc)}, status=400)
                return
            ext = file_path.suffix.lower()
            content_type = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
                ".svg": "image/svg+xml",
                ".bmp": "image/bmp",
            }.get(ext, "application/octet-stream")
            data = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "private, max-age=31536000, immutable")
            self.end_headers()
            self.wfile.write(data)

        def serve_report_snapshot_bundle(self, report_id: str) -> None:
            try:
                tenant_id, _owner_id = resolve_report_task_scope()
                metadata = state.build_report_task_snapshot_bundle(tenant_id, report_id)
                if not metadata:
                    self.write_json({"ok": False, "error": "Report task not found"}, status=404)
                    return
                bundle_path, _metadata_path = _report_snapshot_bundle_paths(report_id)
                if not bundle_path.is_file():
                    raise ReportSnapshotError("report snapshot bundle file is missing")
                etag = f'"{metadata.get("bundleSha256") or ""}"'
                if etag != '""' and self.headers.get("If-None-Match", "").strip() == etag:
                    self.send_response(304)
                    self.send_header("ETag", etag)
                    self.send_header("Cache-Control", "private, max-age=31536000, immutable")
                    self.end_headers()
                    return
                data = bundle_path.read_bytes()
                if len(data) != _safe_int(metadata.get("compressedBytes"), -1):
                    raise ReportSnapshotError("report snapshot bundle size mismatch")
            except ReportSnapshotError as exc:
                self.write_json({"ok": False, "error": str(exc)}, status=409)
                return
            except (OSError, RuntimeError, ValueError) as exc:
                traceback.print_exc()
                self.write_json({"ok": False, "error": str(exc)}, status=500)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("ETag", etag)
            self.send_header("X-Report-Snapshot-Sha256", str(metadata.get("payloadSha256") or ""))
            self.send_header("Cache-Control", "private, max-age=31536000, immutable")
            self.end_headers()
            self.wfile.write(data)

        def write_event_stream(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()

            def emit(payload: dict[str, Any]) -> None:
                body = f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")
                self.wfile.write(body)
                self.wfile.flush()

            try:
                emit({"step": "generate", "status": "queued", "message": "工作流启动：准备内容生成"})
                payload = state.run_payload_with_progress(emit)
                query = parse_qs(urlparse(self.path).query)
                province = query.get("province", [""])[0].strip()
                city = query.get("city", [""])[0].strip()
                district = query.get("district", [""])[0].strip()
                region = query.get("region", [""])[0].strip()
                payload = state.attach_regional_policy_background(payload, province, city, district, refresh=True, raw_region=region)
                emit({"step": "present", "status": "running", "message": "正在呈现到页面"})
                emit({"step": "present", "status": "done", "message": "页面呈现完成", "payload": payload})
                emit({"step": "done", "status": "done", "message": "完整工作流已完成"})
            except Exception as exc:  # noqa: BLE001 - stream error should be visible to the browser.
                traceback.print_exc()
                emit({"step": "error", "status": "error", "message": str(exc)})

    return PolicyContentHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve live policy content for the report page.")
    parser.add_argument("--host", default=os.getenv("POLICY_CONTENT_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("POLICY_CONTENT_PORT", "8765")))
    parser.add_argument("--prompt", default=os.getenv("POLICY_PROMPT_PATH", DEFAULT_PROMPT_PATH))
    parser.add_argument("--base-url", default=os.getenv("POLICY_LLM_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--model", default=os.getenv("POLICY_LLM_MODEL", DEFAULT_MODEL))
    parser.add_argument("--api-key-env", default="POLICY_LLM_API_KEY")
    parser.add_argument("--output-dir", default=os.getenv("POLICY_OUTPUT_DIR", str(DEFAULT_OUTPUT_DIR)))
    parser.add_argument("--llm-timeout", type=int, default=180)
    parser.add_argument("--link-timeout", type=int, default=12)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--cache-seconds", type=int, default=86400, help="Default serves stored data; manual refresh bypasses cache.")
    parser.add_argument("--schedule-hour", type=int, default=int(os.getenv("POLICY_REFRESH_HOUR", "3")))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    state = PolicyContentState(args)
    state.start_scheduler()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(state))
    print(f"Policy content server listening on http://{args.host}:{args.port}")
    print("Endpoint: /api/macro-background?refresh=1")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
