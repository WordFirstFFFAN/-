#!/usr/bin/env python3
"""Local HTTP service for live macro-background policy generation.

Run this service beside the Vite preview/dev server. The browser calls this
service on page load; the service keeps the API key server-side, calls the
model, removes dead-link rows, and returns clean policy tables as JSON.
"""

from __future__ import annotations

import argparse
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
from typing import Any
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from policy_content_workflow import (  # noqa: E402
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_POLICY_STORE,
    DEFAULT_PROMPT_PATH,
    POLICY_DISPLAY_ROWS_PER_CATEGORY_LIMIT,
    POLICY_STORE_ROWS_PER_CATEGORY_LIMIT,
    call_openai_compatible_chat,
    read_text,
    run_policy_generation,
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


def normalize_talent_demand_city(raw_city: str) -> str:
    city = (raw_city or "").strip()
    if not city:
        return ""
    for suffix in TALENT_DEMAND_CITY_SUFFIXES:
        if city.endswith(suffix):
            return city[: -len(suffix)] or city
    return city


def format_talent_demand_city_scope(city: str) -> str:
    normalized = normalize_talent_demand_city(city)
    if not normalized:
        return ""
    if normalized.endswith(TALENT_DEMAND_CITY_SUFFIXES):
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
        ranked.append({"title": title, "count": count, "rank": rank})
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
    "内蒙古": "内蒙古自治区",
    "广西": "广西壮族自治区",
    "西藏": "西藏自治区",
    "宁夏": "宁夏回族自治区",
    "新疆": "新疆维吾尔自治区",
    "香港": "香港特别行政区",
    "澳门": "澳门特别行政区",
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
    "未知/未标注": "#9aa7b6",
}
ENTERPRISE_TYPE_CASE_SQL = (
    "CASE "
    "WHEN CompType IS NULL OR TRIM(CompType) = '' THEN '未知/未标注' "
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

def sample_db_port() -> str:
    return os.getenv("SAMPLE_DB_PORT", os.getenv("LENGJING_DB_PORT", "3307"))

def sample_db_user() -> str:
    return os.getenv("SAMPLE_DB_USER", os.getenv("LENGJING_DB_USER", "root"))

def sample_db_password() -> str:
    return os.getenv("SAMPLE_DB_PASSWORD", os.getenv("LENGJING_DB_PASSWORD", "root"))

def build_mysql_command(mysql_client: Path | str, query: str) -> list[str]:
    command = [
        str(mysql_client),
        "--protocol=tcp",
        "--host=127.0.0.1",
        f"--port={sample_db_port()}",
        f"--user={sample_db_user()}",
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
    ]
    password = sample_db_password()
    if password:
        command.append(f"--password={password}")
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


def mysql_string_literal(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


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
            return match.group(0)
        title_part = f' "{title}"' if title else ""
        return f"![{alt}]({local}{title_part})"

    return _MARKDOWN_IMAGE_RE.sub(repl, markdown)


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
        candidates = [
            PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
            PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
        ]
        candidates.extend((PROJECT_ROOT / ".local-mysql").glob("mysql-*-winx64/bin/mysql.exe"))
        return resolve_mysql_client(candidates)

    def run_lengjing_query(self, query: str) -> list[dict[str, str]]:
        command = build_mysql_command(self.mysql_client_path(), query)
        try:
            result = subprocess.run(command, capture_output=True, timeout=sample_db_query_timeout(), check=True)
        except subprocess.CalledProcessError as exc:
            detail = decode_mysql_output(exc.stderr or exc.stdout or b"").strip()
            raise RuntimeError(f"数据库查询失败：{detail}") from exc
        stdout = decode_mysql_output(result.stdout)
        lines = [line for line in stdout.splitlines() if line.strip()]
        if not lines:
            return []
        headers = lines[0].split("\t")
        rows: list[dict[str, str]] = []
        for line in lines[1:]:
            values = [unescape_mysql_batch_value(value) for value in line.split("\t")]
            rows.append({header: values[index] if index < len(values) else "" for index, header in enumerate(headers)})
        return rows

    def get_sample_distribution(self) -> dict[str, Any]:
        total_rows = self.run_lengjing_query(f"SELECT COUNT(*) AS total FROM {SAMPLE_DB_TABLE};")
        total = int(total_rows[0].get("total", "0")) if total_rows else 0
        province_rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(ProvNm), ''), '未知') AS province,
                   COUNT(*) AS count
            FROM {SAMPLE_DB_TABLE}
            GROUP BY province
            ORDER BY count DESC;
            """
        )
        type_rows = self.run_lengjing_query(
            f"""
            SELECT category,
                   COUNT(*) AS count,
                   ROUND(COUNT(*) * 100 / (SELECT COUNT(*) FROM {SAMPLE_DB_TABLE}), 2) AS percent
            FROM (
                SELECT {ENTERPRISE_TYPE_CASE_SQL} AS category
                FROM {SAMPLE_DB_TABLE}
            ) t
            GROUP BY category
            ORDER BY count DESC;
            """
        )
        return {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "source": {
                "host": "127.0.0.1",
                "port": int(sample_db_port()),
                "database": "lengjing",
                "table": "resset_lecocompinduinfo",
            },
            "total": total,
            "provinces": [
                {"province": row.get("province") or "未知", "count": int(row.get("count", "0"))}
                for row in province_rows
            ],
            "enterpriseTypes": [
                {
                    "category": row.get("category") or "未知/未标注",
                    "count": int(row.get("count", "0")),
                    "percent": float(row.get("percent", "0") or 0),
                    "color": ENTERPRISE_TYPE_COLORS.get(row.get("category") or "", "#9aa7b6"),
                }
                for row in type_rows
            ],
        }

    def get_regional_industry_map(self) -> dict[str, Any]:
        category_total_sql = ",\n                   ".join(
            f"SUM(CASE WHEN ({rule}) THEN 1 ELSE 0 END) AS `{label}`"
            for label, rule in UAV_INDUSTRY_CATEGORY_RULES
        )
        metric_rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(ProvNm), ''), '未知') AS province,
                   COUNT(*) AS province_total,
                   {category_total_sql}
            FROM {SAMPLE_DB_TABLE}
            GROUP BY province
            ORDER BY province_total DESC;
            """
        )
        total = sum(int(row.get("province_total", "0") or 0) for row in metric_rows)
        type_map: dict[str, list[dict[str, Any]]] = {}
        for row in metric_rows:
            province = row.get("province") or "未知"
            province_total = int(row.get("province_total", "0") or 0)
            categories = []
            for category, _rule in UAV_INDUSTRY_CATEGORY_RULES:
                count = int(row.get(category, "0") or 0)
                if count <= 0:
                    continue
                categories.append(
                    {
                        "category": category,
                        "count": count,
                        "percent": round(count * 100 / province_total, 2) if province_total else 0,
                        "color": UAV_INDUSTRY_CATEGORY_COLORS.get(category, "#9aa7b6"),
                    }
                )
            type_map[province] = sorted(categories, key=lambda item: item["count"], reverse=True)

        provinces = []
        for row in metric_rows:
            province = row.get("province") or "未知"
            count = int(row.get("province_total", "0") or 0)
            provinces.append(
                {
                    "province": province,
                    "count": count,
                    "percent": round(count * 100 / total, 2) if total else 0,
                    "enterpriseTypes": sorted(type_map.get(province, []), key=lambda item: item["count"], reverse=True),
                }
            )
        return {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "source": {
                "database": "lengjing",
                "table": "resset_lecocompinduinfo",
                "provinceField": "ProvNm",
                "categoryFields": ["BusScop", "Industry"],
                "categoryRule": "无人机强相关产业关键词，可重叠计数",
            },
            "total": total,
            "provinces": provinces,
        }

    def get_talent_demand_map(self) -> dict[str, Any]:
        rows = self.run_lengjing_query(
            """
            SELECT COALESCE(NULLIF(TRIM(province), ''), '') AS raw_province,
                   COALESCE(NULLIF(TRIM(city), ''), '') AS raw_city,
                   TRIM(title) AS title,
                   COUNT(*) AS cnt
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0
            GROUP BY raw_province, raw_city, title;
            """
        )
        total = 0
        unmapped_count = 0
        province_counts: dict[str, int] = {}
        province_title_counts: dict[str, dict[str, int]] = {}
        for row in rows:
            count = int(row.get("cnt", "0") or 0)
            total += count
            raw_province = (row.get("raw_province") or "").strip()
            raw_city = (row.get("raw_city") or "").strip()
            title = (row.get("title") or "").strip() or "未命名职位"
            province = normalize_talent_demand_province(raw_province, raw_city)
            if not province:
                unmapped_count += count
                continue
            province_counts[province] = province_counts.get(province, 0) + count
            title_counts = province_title_counts.setdefault(province, {})
            title_counts[title] = title_counts.get(title, 0) + count

        provinces = []
        for province, count in sorted(province_counts.items(), key=lambda item: (-item[1], item[0])):
            title_counts = province_title_counts.get(province, {})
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
                    "province": province,
                    "count": count,
                    "percent": round(count * 100 / total, 2) if total else 0,
                    "topTitles": top_titles,
                }
            )
        return {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "source": {
                "database": "lengjing",
                "table": "ylt_claw_jobs",
                "filter": "status=1 AND delete_time=0",
                "provinceRule": "province 先映射到 34 省级行政区全称白名单；province 失配时按 city 反推；仍失配记为未知",
                "unmappedCount": unmapped_count,
                "note": f"{unmapped_count} 条记录无法映射到省份，已计入 total 但不进入 provinces 数组",
            },
            "total": total,
            "provinces": provinces,
        }

    def get_talent_demand_rank(self, raw_province: str | None, raw_city: str | None, limit: int = 8) -> dict[str, Any]:
        limit = max(1, limit)
        province, city = resolve_talent_demand_query_scope(raw_province or "", raw_city or "")
        if raw_city and not (raw_province or "").strip():
            raise ValueError("city requires province")
        if (raw_province or "").strip() and not province:
            raise ValueError("invalid province")
        if raw_city and not province:
            raise ValueError("city requires a valid province")

        rows = self.run_lengjing_query(
            """
            SELECT COALESCE(NULLIF(TRIM(province), ''), '') AS raw_province,
                   COALESCE(NULLIF(TRIM(city), ''), '') AS raw_city,
                   COALESCE(NULLIF(TRIM(title), ''), '') AS title,
                   COUNT(*) AS cnt
            FROM lengjing.ylt_claw_jobs
            WHERE status = 1 AND delete_time = 0
            GROUP BY raw_province, raw_city, title;
            """
        )

        national_counts: dict[str, int] = {}
        regional_counts: dict[str, int] = {}
        for row in rows:
            title = (row.get("title") or "").strip() or TALENT_DEMAND_UNKNOWN_TITLE
            count = int(row.get("cnt", "0") or 0)
            national_counts[title] = national_counts.get(title, 0) + count

            if not province:
                regional_counts[title] = regional_counts.get(title, 0) + count
                continue

            row_province = resolve_talent_demand_row_province(row.get("raw_province", ""), row.get("raw_city", ""))
            if row_province != province:
                continue
            if city and normalize_talent_demand_city(row.get("raw_city", "")) != city:
                continue
            regional_counts[title] = regional_counts.get(title, 0) + count

        national_ranked = rank_talent_demand_titles(national_counts)
        regional_ranked = rank_talent_demand_titles(regional_counts)
        regional_by_title = {item["title"]: item for item in regional_ranked}

        national = national_ranked[:limit]
        regional = [
            {
                "title": item["title"],
                "count": int(regional_by_title.get(item["title"], {}).get("count", 0) or 0),
                "rank": regional_by_title.get(item["title"], {}).get("rank"),
            }
            for item in national
        ]
        other_titles = [
            {
                "title": item["title"],
                "nationalCount": item["count"],
                "nationalRank": item["rank"],
            }
            for item in national_ranked[limit : limit + 50]
        ]

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {
                "province": province or None,
                "city": format_talent_demand_city_scope(city) if city else None,
            },
            "national": national,
            "regional": regional,
            "otherTitles": other_titles,
        }

    def get_school_major_map(self) -> dict[str, Any]:
        rows = self.run_lengjing_query(
            """
            WITH school_grade AS (
              SELECT
                s.id AS school_id,
                HEX(s.province) AS province_hex,
                MIN(CASE m.grade
                  WHEN '4' THEN 1
                  WHEN '2' THEN 2
                  WHEN '1' THEN 3
                  WHEN '3' THEN 4
                END) AS pri
              FROM lengjing.ylt_claw_school s
              JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
              JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
              WHERE s.province IS NOT NULL AND s.province != ''
              GROUP BY s.id, s.province
            )
            SELECT province_hex,
                   COUNT(*) AS total,
                   SUM(CASE WHEN pri = 1 THEN 1 ELSE 0 END) AS secondary_vocational,
                   SUM(CASE WHEN pri = 2 THEN 1 ELSE 0 END) AS vocational_undergraduate,
                   SUM(CASE WHEN pri = 3 THEN 1 ELSE 0 END) AS undergraduate,
                   SUM(CASE WHEN pri = 4 THEN 1 ELSE 0 END) AS higher_vocational
            FROM school_grade
            GROUP BY province_hex
            ORDER BY total DESC, province_hex ASC;
            """
        )
        total_rows = self.run_lengjing_query(
            """
            SELECT COUNT(DISTINCT s.id) AS national_total
            FROM lengjing.ylt_claw_school s
            JOIN lengjing.ylt_claw_major_school ms ON ms.school_id = s.id
            JOIN lengjing.ylt_claw_major m ON m.id = ms.major_id AND m.id > 0
            WHERE s.province IS NOT NULL AND s.province != '';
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
                    },
                }
            )
        return {
            "success": True,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "provinces": provinces,
            "national_total": int((total_rows[0] if total_rows else {}).get("national_total") or 0),
            "unclassified_count": int((unclassified_rows[0] if unclassified_rows else {}).get("unclassified_count") or 0),
        }

    def get_education_distribution(self, raw_title: str | None = None) -> dict[str, Any]:
        title = (raw_title or "").strip()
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
        where_clause = "status = 1 AND delete_time = 0"
        if title:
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
                where_clause += f" AND TRIM(title) = {exact_literal}"
                match_mode = "exact"
            else:
                like_literal = mysql_string_literal(f"%{title}%")
                where_clause += f" AND title LIKE {like_literal}"
                match_mode = "fuzzy"

        rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(qualification), ''), '') AS qualification,
                   COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs
            WHERE {where_clause}
            GROUP BY qualification;
            """
        )
        counts = {level: 0 for level in EDUCATION_DISTRIBUTION_LEVELS}
        total = 0
        for row in rows:
            count = int(row.get("count", "0") or 0)
            level = normalize_education_level(row.get("qualification", ""))
            counts[level] = counts.get(level, 0) + count
            total += count

        distribution = [
            {
                "level": level,
                "count": counts[level],
                "percent": round(counts[level] * 100 / total, 2) if total else 0,
            }
            for level in EDUCATION_DISTRIBUTION_LEVELS
        ]

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {
                "title": title or None,
                "matchMode": match_mode,
            },
            "total": total,
            "distribution": distribution,
            "titleOptions": title_options,
        }

    def get_salary_distribution(self, raw_title: str | None = None, raw_province: str | None = None) -> dict[str, Any]:
        title = (raw_title or "").strip()
        province = _resolve_salary_province(raw_province)
        province_filter = talent_demand_province_where_clause(province)
        unknown_title = TALENT_DEMAND_UNKNOWN_TITLE

        title_options_rows = self.run_lengjing_query(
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
            for row in title_options_rows
        ]

        match_mode = "all"
        where_clause = (
            "status = 1 AND delete_time = 0 "
            "AND salary_min_yuan IS NOT NULL AND salary_min_yuan > 0"
            f"{province_filter}"
        )
        if title:
            exact_literal = mysql_string_literal(title)
            exact_total_rows = self.run_lengjing_query(
                f"""
                SELECT COUNT(*) AS total
                FROM lengjing.ylt_claw_jobs
                WHERE status = 1 AND delete_time = 0{province_filter}
                  AND TRIM(title) = {exact_literal};
                """
            )
            exact_total = int(exact_total_rows[0].get("total", "0") or 0) if exact_total_rows else 0
            if exact_total > 0:
                where_clause += f" AND TRIM(title) = {exact_literal}"
                match_mode = "exact"
            else:
                like_literal = mysql_string_literal(f"%{title}%")
                where_clause += f" AND title LIKE {like_literal}"
                match_mode = "fuzzy"

        rows = self.run_lengjing_query(
            f"""
            SELECT
              CASE
                WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 2000 THEN '2k??'
                WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 4000 THEN '2-4k'
                WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 6000 THEN '4-6k'
                WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 8000 THEN '6-8k'
                WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 10000 THEN '8-10k'
                WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 15000 THEN '10-15k'
                WHEN (salary_min_yuan + IFNULL(salary_max_yuan, salary_min_yuan)) / 2 < 20000 THEN '15-20k'
                ELSE '20k??'
              END AS band,
              COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs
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

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {"title": title or None, "province": province or None, "matchMode": match_mode},
            "total": total,
            "distribution": distribution,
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
            if not exp or "??" in exp or "??" in exp or "??" in exp or "???" in exp:
                return "entry"
            if "5-10" in exp or "10?" in exp or "10???" in exp:
                return "senior"
            if "3-5" in exp:
                return "mid"
            return "entry"

        def fmt_wan(low: float, high: float) -> str:
            if low <= 0 and high <= 0:
                return "????"
            lo = low * 12 / 10000.0
            hi = high * 12 / 10000.0
            return f"{lo:.0f}-{hi:.0f}?"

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
                "midSalary": fmt_wan(mid_lo, mid_hi) if buckets["mid"] else "????",
                "seniorSalary": fmt_wan(senior_lo, senior_hi) if buckets["senior"] else "????",
                "growthYears": growth,
            })

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {"province": province or None},
            "rows": rows,
            "titleOptions": title_options,
        }

    def get_experience_distribution(self, raw_title: str | None = None) -> dict[str, Any]:
        title = (raw_title or "").strip()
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
        where_clause = "status = 1 AND delete_time = 0"
        if title:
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
                where_clause += f" AND TRIM(title) = {exact_literal}"
                match_mode = "exact"
            else:
                like_literal = mysql_string_literal(f"%{title}%")
                where_clause += f" AND title LIKE {like_literal}"
                match_mode = "fuzzy"

        rows = self.run_lengjing_query(
            f"""
            SELECT COALESCE(NULLIF(TRIM(experience), ''), '') AS experience,
                   COUNT(*) AS count
            FROM lengjing.ylt_claw_jobs
            WHERE {where_clause}
            GROUP BY experience;
            """
        )
        counts = {level: 0 for level in EXPERIENCE_DISTRIBUTION_LEVELS}
        total = 0
        for row in rows:
            count = int(row.get("count", "0") or 0)
            level = normalize_experience_level(row.get("experience", ""))
            counts[level] = counts.get(level, 0) + count
            total += count

        distribution = [
            {
                "level": level,
                "count": counts[level],
                "percent": round(counts[level] * 100 / total, 2) if total else 0,
            }
            for level in EXPERIENCE_DISTRIBUTION_LEVELS
        ]

        return {
            "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scope": {
                "title": title or None,
                "matchMode": match_mode,
            },
            "total": total,
            "distribution": distribution,
            "titleOptions": title_options,
        }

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

    def load_survey_purpose_cache(self, region: str, major_name: str, school_name: str) -> dict[str, Any] | None:
        cache_path = self.survey_purpose_cache_path()
        if not cache_path.exists():
            return None
        payload = json.loads(read_text(cache_path))
        params = payload.get("params") or {}
        expected = {"region": region, "majorName": major_name, "schoolName": school_name}
        if params != expected:
            return None
        payload["cacheHit"] = True
        payload["cachePath"] = str(cache_path)
        return payload

    def get_survey_purpose(self, region: str, major_name: str, school_name: str, refresh: bool) -> dict[str, Any]:
        if not refresh:
            cached = self.load_survey_purpose_cache(region, major_name, school_name)
            if cached is not None:
                return cached

        with self.lock:
            if not refresh:
                cached = self.load_survey_purpose_cache(region, major_name, school_name)
                if cached is not None:
                    return cached

            api_key = os.getenv(self.args.api_key_env)
            if not api_key:
                raise RuntimeError(f"Missing API key. Set environment variable {self.args.api_key_env}.")

            prompt = self.build_survey_purpose_prompt(region, major_name, school_name)
            text = call_openai_compatible_chat(
                prompt=prompt,
                base_url=self.args.base_url,
                api_key=api_key,
                model=self.args.model,
                timeout=self.args.llm_timeout,
            ).strip()
            payload = {
                "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
                "params": {"region": region, "majorName": major_name, "schoolName": school_name},
                "text": text,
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

    def get_public_policy_store(self) -> dict[str, Any]:
        payload = self.load_store_payload() or {}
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
        return {
            "paragraphs": payload.get("paragraphs") or [],
            "policyTables": normalized_tables,
            "policyCount": payload.get("policyCount", sum(len(table.get("rows", [])) for table in normalized_tables)),
            "storePolicyCount": payload.get("storePolicyCount", payload.get("policyCount", 0)),
            "generatedAt": payload.get("generatedAt"),
            "storeUpdatedAt": payload.get("storeUpdatedAt"),
            "cacheHit": True,
        }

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
        candidates = [
            SCRIPT_DIR.parent.parent / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
            PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
        ]
        candidates.extend((PROJECT_ROOT / ".local-mysql").glob("mysql-*-winx64/bin/mysql.exe"))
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
            host="127.0.0.1",
            port=int(sample_db_port()),
            user=sample_db_user(),
            password=sample_db_password() or "root",
            database="lengjing",
            mysql=Path(self.mysql_client_path()),
        )

    def region_profile_db_args(self) -> argparse.Namespace:
        return argparse.Namespace(
            host="127.0.0.1",
            port=int(sample_db_port()),
            user=sample_db_user(),
            password=sample_db_password() or "root",
            database="lengjing",
            mysql=str(self.mysql_client_path()),
            match_json=str(PROJECT_ROOT / "source" / "generated" / "region_profile" / "region_enterprise_match.json"),
        )

    def get_region_provinces(self, exclude_overseas: bool = True) -> dict[str, Any]:
        return {"items": region_province_options(self.region_db_config(), exclude_overseas=exclude_overseas), "exclude_overseas": exclude_overseas}

    def get_region_cities(self, province: str, exclude_overseas: bool = True) -> dict[str, Any]:
        if not province:
            raise ValueError("Missing province")
        return {"province": province, "items": region_city_options(self.region_db_config(), province, exclude_overseas=exclude_overseas), "exclude_overseas": exclude_overseas}

    def get_region_districts(self, province: str, city: str, exclude_overseas: bool = True) -> dict[str, Any]:
        if not province or not city:
            raise ValueError("Missing province or city")
        return {"province": province, "city": city, "items": region_district_options(self.region_db_config(), province, city, exclude_overseas=exclude_overseas), "exclude_overseas": exclude_overseas}

    def get_region_projects(
        self,
        province: str | None,
        city: str | None,
        district: str | None,
        limit: int,
        uav_only: bool = False,
        min_year: int | None = None,
        exclude_overseas: bool = True,
    ) -> dict[str, Any]:
        items = region_projects(
            self.region_db_config(),
            province=province,
            city=city,
            district=district,
            uav_only=uav_only,
            min_year=min_year,
            exclude_overseas=exclude_overseas,
            limit=limit,
        )
        return {
            "province": province,
            "city": city,
            "district": district,
            "limit": limit,
            "uav_only": uav_only,
            "min_year": min_year,
            "exclude_overseas": exclude_overseas,
            "items": items,
        }

    def get_region_summary(self, province: str | None, uav_only: bool = True, min_year: int | None = 2020, exclude_overseas: bool = True) -> dict[str, Any]:
        return region_project_summary(self.region_db_config(), province=province, uav_only=uav_only, min_year=min_year, exclude_overseas=exclude_overseas)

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

    def get_payload(self, refresh: bool) -> dict[str, Any]:
        now = time.time()
        if not refresh:
            stored = self.load_store_payload()
            if stored is not None:
                return stored

        cache_alive = self.cached_payload is not None and now - self.cached_at < self.args.cache_seconds
        if cache_alive and not refresh:
            payload = dict(self.cached_payload or {})
            payload["cacheHit"] = True
            return payload

        with self.lock:
            now = time.time()
            if not refresh:
                stored = self.load_store_payload()
                if stored is not None:
                    return stored

            cache_alive = self.cached_payload is not None and now - self.cached_at < self.args.cache_seconds
            if cache_alive and not refresh:
                payload = dict(self.cached_payload or {})
                payload["cacheHit"] = True
                return payload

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
            return payload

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
    return hashlib.sha256(_stable_json(pack).encode("utf-8")).hexdigest()


def _regional_major_match_prompt(pack: dict[str, Any]) -> str:
    compact = _stable_json(pack)
    return (
        "??????????????????????????????????????\n"
        "???\n"
        "1. ?????????????????????????\n"
        "2. ??4?????????????????????\n"
        "3. ?????????????????????????????????\n"
        "4. ???????????????????regionalCharacteristics?dominantIndustries????????\n"
        "5. ????????????????????????????jobsPerSchool?matchType?riskLevel?\n"
        "6. ????????????????????policyEnvironment?recommendations??????\n"
        "7. ????????????????????????\n"
        "??????\n"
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
                "content": "???????????????????????????????????????????????????????????",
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
                raise RuntimeError("????????")
            return content
        except HTTPError as exc:
            last_error = exc
            detail = exc.read().decode("utf-8", errors="ignore")
            if exc.code == 429 and attempt < 2:
                time.sleep(2 + attempt * 3)
                continue
            raise RuntimeError(f"?????? HTTP {exc.code}: {detail}") from exc
        except Exception as exc:  # noqa: BLE001 - return readable API errors to the page.
            last_error = exc
            if attempt < 2:
                time.sleep(2 + attempt * 2)
                continue
            raise RuntimeError(f"???????{last_error}") from exc
    raise RuntimeError(f"???????{last_error}")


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
            super().end_headers()

        def do_OPTIONS(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if self.is_admin_path(parsed.path) and not self.allowed_cors_origin():
                self.write_json({"ok": False, "error": "CORS origin not allowed"}, status=403)
                return
            self.send_response(204)
            self.end_headers()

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
            if parsed.path not in {
                "/api/macro-background",
                "/api/macro-background/stream",
                "/api/policy-store",
                "/api/industry-chain",
                "/api/regional-industry-map",
                "/api/talent-demand-map",
                "/api/talent-demand-rank",
                "/api/school-major-map",
                "/api/education-distribution",
                "/api/experience-distribution",
                "/api/recruitment-painpoint",
                "/api/graduate-skill-gap",
                "/api/urgent-talent-types",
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
            if parsed.path == "/api/policy-store":
                self.write_json({"ok": True, "data": state.get_public_policy_store()})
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

            query = parse_qs(parsed.query)
            if parsed.path == "/api/industry-chain":
                try:
                    payload = state.get_industry_chain()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/regional-industry-map":
                try:
                    payload = state.get_regional_industry_map()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/talent-demand-map":
                try:
                    payload = state.get_talent_demand_map()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/talent-demand-rank":
                province = query.get("province", [""])[0].strip()
                city = query.get("city", [""])[0].strip()
                try:
                    limit = int(query.get("limit", ["8"])[0])
                    payload = state.get_talent_demand_rank(province, city, limit)
                    self.write_json({"ok": True, "data": payload})
                except ValueError as exc:
                    self.write_json({"ok": False, "error": str(exc)}, status=400)
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/school-major-map":
                try:
                    self.write_ascii_json(state.get_school_major_map())
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_ascii_json({"success": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/education-distribution":
                title = query.get("title", [""])[0].strip()
                try:
                    payload = state.get_education_distribution(title)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/experience-distribution":
                title = query.get("title", [""])[0].strip()
                try:
                    payload = state.get_experience_distribution(title)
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

            if parsed.path == "/api/salary-distribution":
                title = query.get("title", [""])[0].strip()
                province = query.get("province", [""])[0].strip()
                try:
                    payload = state.get_salary_distribution(title, province)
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
                province = query.get("province", [""])[0].strip() or None
                city = query.get("city", [""])[0].strip() or None
                district = query.get("district", [""])[0].strip() or None
                uav_only = query_bool(query, "uav_only", False)
                exclude_overseas = not query_bool(query, "include_overseas", False)
                try:
                    self.write_json({"ok": True, "data": state.get_region_projects(province, city, district, limit, uav_only=uav_only, min_year=min_year, exclude_overseas=exclude_overseas)})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/region/summary":
                province = query.get("province", [""])[0].strip() or None
                try:
                    min_year = query_optional_int(query, "min_year", 2020)
                except ValueError:
                    self.write_json({"ok": False, "error": "Invalid min_year"}, status=400)
                    return
                uav_only = query_bool(query, "uav_only", True)
                exclude_overseas = not query_bool(query, "include_overseas", False)
                try:
                    self.write_json({"ok": True, "data": state.get_region_summary(province, uav_only=uav_only, min_year=min_year, exclude_overseas=exclude_overseas)})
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
                    payload = state.get_sample_distribution()
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/survey-purpose":
                region = query.get("region", ["陕西省"])[0].strip() or "陕西省"
                major_name = query.get("major_name", ["无人机应用技术"])[0].strip() or "无人机应用技术"
                school_name = query.get("school_name", [""])[0].strip()
                refresh = query.get("refresh", ["0"])[0] == "1"
                try:
                    payload = state.get_survey_purpose(region, major_name, school_name, refresh=refresh)
                    self.write_json({"ok": True, "data": payload})
                except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                    traceback.print_exc()
                    self.write_json({"ok": False, "error": str(exc)}, status=500)
                return

            if parsed.path == "/api/dify/application-fields":
                cache = load_application_fields_cache()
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
            try:
                payload = state.get_payload(refresh=refresh)
                self.write_json({"ok": True, "data": payload})
            except Exception as exc:  # noqa: BLE001 - return error to page for graceful fallback.
                traceback.print_exc()
                self.write_json({"ok": False, "error": str(exc)}, status=500)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/regional-major-match-analysis":
                try:
                    body = _read_json_body(self)
                    pack = body.get("analysisPack") if isinstance(body.get("analysisPack"), dict) else body
                    if not isinstance(pack, dict) or not pack:
                        raise ValueError("analysisPack is required")
                    cache_key = _analysis_pack_cache_key(pack)
                    cached = _regional_major_match_cache.get(cache_key)
                    if cached:
                        self.write_json({"ok": True, "data": {**cached, "cached": True}})
                        return
                    content = _call_regional_major_match_llm(pack)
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
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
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
