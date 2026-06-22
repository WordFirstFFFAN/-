from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = Path(__file__).resolve().parent / "generated"
TABLE_NAME = "lengjing.ylt_claw_position_capability_descriptions"


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def resolve_mysql() -> str:
    explicit = os.getenv("SAMPLE_DB_MYSQL") or os.getenv("LENGJING_MYSQL")
    if explicit:
        return explicit
    for candidate in (
        PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mysql.exe",
        PROJECT_ROOT / ".localdb" / "mariadb-10.11.16-winx64" / "bin" / "mariadb.exe",
        PROJECT_ROOT / ".local-mysql" / "mysql-8.0.46-winx64" / "bin" / "mysql.exe",
    ):
        if candidate.exists():
            return str(candidate)
    return "mysql"


def mysql_command() -> list[str]:
    password = os.getenv("SAMPLE_DB_PASSWORD") or os.getenv("LENGJING_DB_PASSWORD") or ""
    command = [
        resolve_mysql(),
        "--protocol=tcp",
        f"--host={os.getenv('SAMPLE_DB_HOST') or os.getenv('LENGJING_DB_HOST') or '127.0.0.1'}",
        f"--port={os.getenv('SAMPLE_DB_PORT') or os.getenv('LENGJING_DB_PORT') or '3307'}",
        f"--user={os.getenv('SAMPLE_DB_USER') or os.getenv('LENGJING_DB_USER') or 'root'}",
        "--default-character-set=utf8mb4",
        "--batch",
        "--raw",
    ]
    if password:
        command.append(f"--password={password}")
    return command


def run_mysql(query: str) -> str:
    completed = subprocess.run(
        [*mysql_command(), "-e", query],
        capture_output=True,
        check=True,
        timeout=120,
    )
    return completed.stdout.decode("utf-8", errors="replace")


def run_mysql_script(sql: str) -> None:
    subprocess.run(
        mysql_command(),
        input=sql.encode("utf-8"),
        capture_output=True,
        check=True,
        timeout=180,
    )


def sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    text = str(value)
    return "'" + text.replace("\\", "\\\\").replace("'", "''").replace("\0", "") + "'"


def json_literal(items: list[str]) -> str:
    return sql_literal(json.dumps(items, ensure_ascii=False, separators=(",", ":")))


def parse_tsv(text: str) -> list[dict[str, str]]:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    headers = lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        values = line.split("\t")
        rows.append({header: values[index] if index < len(values) else "" for index, header in enumerate(headers)})
    return rows


def one(text: str) -> list[str]:
    return [text]


ROLE_CONTENT: list[dict[str, Any]] = [
    {
        "title": "无人机教员",
        "job_duty_short": "组织无人机理论、模拟和实飞训练，带教员考证与安全飞行习惯养成。",
        "job_duty_points": [
            "依据 CAAC 操控员训练要求设计课程、课件、训练科目和阶段考核。",
            "在训练场组织模拟器、视距内、超视距和应急处置带飞，记录学员短板。",
            "维护教学飞机、场地和飞行安全秩序，完成考前辅导与培训复盘。",
        ],
        "knowledge_points": [
            "掌握空域规则、操控员执照类别、训练安全程序和考试评判口径。",
            "理解多旋翼/固定翼飞行原理、飞控模式、地面站、气象与链路安全。",
            "熟悉成人培训方法、课程开发、题库建设和学员能力评估方法。",
        ],
        "skill_flight_points": one("能稳定示范起降、悬停、航线飞行、姿态修正和典型失效处置。"),
        "skill_maintenance_points": one("能检查训练机、电池、遥控器、螺旋桨和模拟器状态并组织复飞确认。"),
        "skill_data_points": one("能用训练记录、飞行日志和考核表定位学员动作偏差。"),
        "skill_application_points": one("能把航拍、巡检、植保等案例拆成适合课堂的训练任务。"),
        "skill_soft_points": one("能用清晰口令、耐心反馈和现场节奏控制保证教学秩序。"),
        "quality_safety_points": one("把训练空域、场地边界、人员隔离和应急预案作为开课前硬条件。"),
        "quality_responsibility_points": one("对学员通过率和真实安全能力同时负责，不以应试替代规范训练。"),
        "quality_rigor_points": one("每次带飞前逐项核对科目、天气、设备和观察员分工。"),
        "quality_resilience_points": one("面对学员误操作或设备小故障时保持冷静，先控风险再复盘原因。"),
        "quality_teamwork_points": one("与教务、考评员、场地保障和设备维护人员保持训练闭环。"),
        "certificate_text": "通常要求 CAAC 无人机操控员执照并具备教员等级；AOPA/UTC、教师资格或职业技能等级证书可作为加分项。",
        "source_notes": "依据 ylt_claw_jobs 教培岗位样本、CAAC 操控员执照考试管理资料和训练安全运行指南整理。",
    },
    {
        "title": "通用无人机飞手",
        "job_duty_short": "执行通用外场飞行任务，完成设备检查、航线作业、数据交付和现场安全处置。",
        "job_duty_points": [
            "按任务要求完成空域报备、航线规划、飞前检查、现场起降和飞后维护。",
            "操作多旋翼或固定翼无人机完成巡检、航拍、测绘、应急等通用任务。",
            "整理照片、视频、日志和任务记录，向项目负责人提交作业成果。",
        ],
        "knowledge_points": [
            "熟悉无人机结构、动力、电池、导航、通信链路和常见飞控模式。",
            "了解禁飞限飞、操控员执照适用范围、气象判断和现场安全规则。",
            "掌握地面站航线、任务载荷、RTK/定位和基础数据归档要求。",
        ],
        "skill_flight_points": one("能在野外、城区边缘和厂区环境中执行稳定起降、自动航线和人工接管。"),
        "skill_maintenance_points": one("能完成螺旋桨、电池、云台、遥控器、固件和传感器校准的日常检查。"),
        "skill_data_points": one("能导出飞行日志、影像资料和任务记录，按项目格式命名归档。"),
        "skill_application_points": one("能根据巡检、航拍、应急或测绘任务调整高度、速度、航向重叠率和载荷参数。"),
        "skill_soft_points": one("能与甲方现场、地勤和数据处理人员同步进度与风险。"),
        "quality_safety_points": one("坚持先确认天气、空域、人员隔离和返航路径，再执行飞行。"),
        "quality_responsibility_points": one("对设备状态、飞行过程和交付素材完整性承担直接责任。"),
        "quality_rigor_points": one("按清单完成飞前、飞中、飞后记录，不凭经验跳过检查项。"),
        "quality_resilience_points": one("遇到链路波动、低电量或客户临时变更时能稳住任务边界。"),
        "quality_teamwork_points": one("服从现场调度，主动把异常情况反馈给项目与技术支持团队。"),
        "certificate_text": "经营性或中大型无人机作业常要求 CAAC 操控员/驾驶员执照；超视距、机长等级、AOPA/UTC 和 C1 驾驶证常见优先。",
        "source_notes": "依据 ylt_claw_job_position_relation 匹配样本、无人驾驶航空器飞行管理暂行条例和招聘文本整理。",
    },
    {
        "title": "低空销售工程师",
        "job_duty_short": "面向行业客户销售无人机、机库、平台和低空应用方案，推动商机转化。",
        "job_duty_points": [
            "挖掘政府、能源、农业、应急、测绘等客户需求并完成商机跟进。",
            "联合售前和技术团队完成产品演示、方案报价、投标材料和合同推进。",
            "跟踪项目回款、客户满意度和复购机会，维护区域渠道资源。",
        ],
        "knowledge_points": [
            "理解低空经济政策、无人机产业链、典型应用场景和客户采购流程。",
            "熟悉无人机整机、载荷、机场/机库、平台软件和售后服务边界。",
            "掌握招投标、商务报价、渠道管理和政企客户关系维护方法。",
        ],
        "skill_flight_points": one("能用演示飞行流程向客户解释产品能力和作业限制。"),
        "skill_maintenance_points": one("能识别客户现场部署对供电、通信、安装和维保资源的要求。"),
        "skill_data_points": one("能用 CRM、报价表和竞品信息追踪线索、转化率和项目收益。"),
        "skill_application_points": one("能把电力巡检、低空安防、智慧农业等场景转化为可销售方案包。"),
        "skill_soft_points": one("具备陌生拜访、商务谈判、跨部门协调和客户异议处理能力。"),
        "quality_safety_points": one("产品承诺必须覆盖合规飞行、数据安全和现场运行边界。"),
        "quality_responsibility_points": one("对合同条款、交付承诺和客户预期负责，避免过度销售。"),
        "quality_rigor_points": one("报价、配置清单和投标响应需逐项核对技术与商务条件。"),
        "quality_resilience_points": one("能承受长周期政企项目、竞争压价和回款压力。"),
        "quality_teamwork_points": one("与售前、交付、研发、财务和渠道伙伴保持信息一致。"),
        "certificate_text": "无统一强制证书；市场营销、工科背景、招投标经验、CAAC 操控员执照或厂商认证可加分。",
        "source_notes": "依据低空销售类招聘样本、政企项目采购场景和低空经济产业政策口径整理。",
    },
    {
        "title": "视觉算法工程师",
        "job_duty_short": "研发无人机视觉感知、目标识别、检测跟踪和多传感器融合算法。",
        "job_duty_points": [
            "构建航拍、巡检、避障或定位场景的数据集并训练视觉模型。",
            "开发目标检测、语义分割、缺陷识别、视觉定位和跟踪算法。",
            "配合嵌入式与飞控团队完成模型部署、推理优化和外场验证。",
        ],
        "knowledge_points": [
            "掌握计算机视觉、深度学习、相机模型、图像处理和几何视觉基础。",
            "熟悉 PyTorch/TensorFlow、OpenCV、CUDA/TensorRT 和边缘计算部署。",
            "了解无人机视角变化、振动、光照、遮挡和小目标检测难点。",
        ],
        "skill_flight_points": one("能结合飞行高度、速度和云台角度设计视觉采集策略。"),
        "skill_maintenance_points": one("能定位相机、云台、镜头、时间同步和算力板对算法效果的影响。"),
        "skill_data_points": one("能完成数据清洗、标注规范、训练评估、误检漏检分析和版本对比。"),
        "skill_application_points": one("能把电力缺陷、农情识别、安防目标或航测特征转化为模型指标。"),
        "skill_soft_points": one("能向产品、测试和交付团队解释模型边界与误差来源。"),
        "quality_safety_points": one("对视觉算法参与避障或辅助决策的安全边界保持保守判断。"),
        "quality_responsibility_points": one("对模型准确率、鲁棒性和部署性能负责，不能只看离线指标。"),
        "quality_rigor_points": one("训练集、测试集、外场样本和实验参数需可追溯。"),
        "quality_resilience_points": one("能面对小样本、噪声数据和外场效果波动持续迭代。"),
        "quality_teamwork_points": one("与硬件、飞控、测试和业务专家共同定义可落地的视觉任务。"),
        "certificate_text": "无强制证书；计算机、自动化、电子信息相关背景，AI/深度学习、嵌入式部署或竞赛成果常见优先。",
        "source_notes": "依据视觉算法岗位样本、无人机感知研发任务和主流计算机视觉工程实践整理。",
    },
    {
        "title": "低空经济项目经理",
        "job_duty_short": "统筹低空经济项目从需求、方案、实施到验收交付的全过程。",
        "job_duty_points": [
            "组织客户调研、项目立项、实施计划、资源排期和风险清单。",
            "协调研发、销售、供应链、交付、运营和外部单位推进里程碑。",
            "负责项目验收、资料归档、客户汇报、成本控制和问题闭环。",
        ],
        "knowledge_points": [
            "熟悉低空经济政策、示范项目建设、无人机系统和行业应用链条。",
            "掌握项目管理、合同管理、预算管理、质量管理和招投标流程。",
            "了解空域协调、数据安全、场地建设和多部门协同的基本要求。",
        ],
        "skill_flight_points": one("能理解飞行作业、试飞验收和安全演示对项目计划的影响。"),
        "skill_maintenance_points": one("能把设备安装、调试、维保和备件保障纳入交付排期。"),
        "skill_data_points": one("能用项目台账、风险矩阵和验收数据跟踪进度、成本和质量。"),
        "skill_application_points": one("能把低空文旅、巡检、应急、物流等试点目标拆成实施任务。"),
        "skill_soft_points": one("具备跨部门推动、客户汇报、冲突协调和会议决策能力。"),
        "quality_safety_points": one("在进度压力下仍把空域、试飞、现场施工和数据合规作为红线。"),
        "quality_responsibility_points": one("对交付结果、客户承诺和项目经营指标负责。"),
        "quality_rigor_points": one("项目计划、变更、验收和付款节点必须文档化、可追踪。"),
        "quality_resilience_points": one("能处理客户需求变化、供应延期和多方协作不确定性。"),
        "quality_teamwork_points": one("把客户、内部团队、政府接口和供应商纳入同一协作节奏。"),
        "certificate_text": "无强制证书；PMP、信息系统项目管理师、招投标经验、CAAC 操控员执照或低空项目经历优先。",
        "source_notes": "依据项目经理岗位样本、低空示范项目建设流程和政企交付实践整理。",
    },
    {
        "title": "飞控系统工程师",
        "job_duty_short": "负责飞控系统架构、软硬件集成、参数配置、联调试飞和问题定位。",
        "job_duty_points": [
            "制定飞控系统方案，完成传感器、执行机构、通信链路和地面站接口集成。",
            "开展飞控参数配置、仿真、台架联调、外场试飞和日志分析。",
            "处理姿态异常、导航漂移、链路中断和控制稳定性问题。",
        ],
        "knowledge_points": [
            "掌握自动控制、飞行动力学、惯导/GNSS、传感器融合和实时系统。",
            "熟悉 PX4/ArduPilot、MAVLink、QGroundControl、RTOS 和嵌入式通信。",
            "了解无人机整机、动力、结构和任务载荷对飞控配置的影响。",
        ],
        "skill_flight_points": one("能根据试飞表现调整控制参数、故障保护和返航逻辑。"),
        "skill_maintenance_points": one("能排查 IMU、罗盘、气压计、GPS、舵机、电调和总线通信故障。"),
        "skill_data_points": one("能解析飞行日志、振动谱、传感器曲线和控制输出，形成定位结论。"),
        "skill_application_points": one("能为巡检、航测、物流等不同任务配置稳定的飞行模式和安全策略。"),
        "skill_soft_points": one("能把复杂飞控问题转化为研发、测试和外场团队可执行的整改项。"),
        "quality_safety_points": one("任何参数上机前都需经过仿真、地面检查和受控试飞验证。"),
        "quality_responsibility_points": one("对飞行稳定性、失效保护和版本发布质量承担核心责任。"),
        "quality_rigor_points": one("接口、参数、固件版本和试飞记录必须保持一致且可复现。"),
        "quality_resilience_points": one("能承受外场偶发故障和跨专业定位压力，持续缩小问题范围。"),
        "quality_teamwork_points": one("与算法、嵌入式、硬件、结构和测试人员共同完成系统闭环。"),
        "certificate_text": "无统一强制证书；自动化、导航制导、航空航天、电子信息背景优先，CAAC 执照或开源飞控项目经验加分。",
        "source_notes": "依据飞控系统岗位样本、飞控研发流程和无人机运行安全要求整理。",
    },
    {
        "title": "无人机产品测试工程师",
        "job_duty_short": "制定并执行无人机整机、模块、软件和外场飞行测试，推动缺陷闭环。",
        "job_duty_points": [
            "编写测试计划、测试用例、试验大纲和验收标准。",
            "执行功能、性能、可靠性、环境适应性、飞行和回归测试。",
            "记录缺陷、复现问题、跟进研发整改并输出测试报告。",
        ],
        "knowledge_points": [
            "熟悉无人机整机架构、飞控、动力、通信、载荷和地面站软件。",
            "掌握软件测试、硬件测试、试飞安全、可靠性验证和缺陷管理方法。",
            "了解测试仪器、数据采集、日志分析和质量体系基本要求。",
        ],
        "skill_flight_points": one("能按测试科目完成安全试飞、异常模拟和飞行数据采集。"),
        "skill_maintenance_points": one("能搭建测试环境，使用万用表、示波器、地面站和诊断工具定位问题。"),
        "skill_data_points": one("能整理日志、缺陷单、测试矩阵和回归结果，形成可复现证据链。"),
        "skill_application_points": one("能把客户场景转化为交付前验收用例和边界条件。"),
        "skill_soft_points": one("能准确描述问题现象、复现步骤、影响范围和优先级。"),
        "quality_safety_points": one("外场测试必须先确认空域、天气、设备状态和应急退出路径。"),
        "quality_responsibility_points": one("对测试结论真实性和产品放行风险提示负责。"),
        "quality_rigor_points": one("测试步骤、数据、版本和环境不得混淆，保证回归可对比。"),
        "quality_resilience_points": one("面对反复复现失败或临近交付缺陷时保持问题敏感度。"),
        "quality_teamwork_points": one("与研发、生产、交付和质量团队共同推动缺陷关闭。"),
        "certificate_text": "无强制证书；CAAC 操控员执照、软件测试/质量认证、电工或电子测试经验可作为加分项。",
        "source_notes": "依据测试岗位样本、无人机产品验证流程和招聘能力关键词整理。",
    },
    {
        "title": "结构设计工程师",
        "job_duty_short": "负责无人机机体结构、零部件、材料选型、强度校核和量产导入。",
        "job_duty_points": [
            "完成机身、机臂、起落架、载荷舱、电池舱等结构方案与三维建模。",
            "开展强度、刚度、振动、疲劳、减重和工艺可制造性分析。",
            "跟进样机试制、结构测试、试飞反馈、开模试产和量产整改。",
        ],
        "knowledge_points": [
            "掌握机械设计、工程力学、材料力学、复合材料和结构强度基础。",
            "熟悉 SolidWorks/CATIA、ANSYS/Abaqus、BOM、工程图和公差标注。",
            "了解无人机整机布局、载荷挂载、防水防尘、减振和可靠性要求。",
        ],
        "skill_flight_points": one("能根据试飞振动、冲击或挂载反馈提出结构改进方案。"),
        "skill_maintenance_points": one("能评估快拆、维修通道、易损件更换和装配便利性。"),
        "skill_data_points": one("能整理仿真结果、测试数据、失效照片和量产问题清单。"),
        "skill_application_points": one("能针对航测、巡检、植保或物流载荷调整结构接口和防护策略。"),
        "skill_soft_points": one("能与飞控、电气、工艺、供应链和质量团队沟通结构边界。"),
        "quality_safety_points": one("结构减重不得牺牲飞行载荷、疲劳寿命和关键连接可靠性。"),
        "quality_responsibility_points": one("对图纸、BOM、样机结构状态和量产可制造性负责。"),
        "quality_rigor_points": one("建模、仿真、工程图、材料和工艺更改需版本一致。"),
        "quality_resilience_points": one("能在重量、成本、强度和交期冲突中保持工程判断。"),
        "quality_teamwork_points": one("参与系统集成评审，主动暴露结构风险和装配约束。"),
        "certificate_text": "无强制证书；机械/飞行器/材料背景、CAD/CAE 认证、装调检修工或 CAAC 执照可加分。",
        "source_notes": "依据结构设计岗位样本、飞行器结构设计知识和整机制造流程整理。",
    },
    {
        "title": "总体设计工程师",
        "job_duty_short": "负责无人机总体方案、指标分解、系统架构、专业协调和设计权衡。",
        "job_duty_points": [
            "根据任务需求定义平台构型、载荷、航时、航程、重量和性能指标。",
            "组织飞控、结构、动力、航电、载荷和测试专业完成方案评审。",
            "跟踪样机研制、系统集成、试飞验证和设计迭代。",
        ],
        "knowledge_points": [
            "掌握飞行器总体设计、气动、结构、动力、控制和任务系统基础。",
            "熟悉需求分解、重量平衡、性能估算、接口控制和系统工程方法。",
            "了解适航、安全性、可靠性、可维护性和成本约束。",
        ],
        "skill_flight_points": one("能把试飞结果反馈到总体性能、载荷匹配和安全裕度调整中。"),
        "skill_maintenance_points": one("能在总体方案阶段考虑维修通达性、模块替换和现场保障。"),
        "skill_data_points": one("能建立指标分解表、接口矩阵、重量台账和试验验证闭环。"),
        "skill_application_points": one("能针对巡检、物流、航测、应急等任务选择合适构型和系统组合。"),
        "skill_soft_points": one("具备跨专业技术评审、权衡决策和方案表达能力。"),
        "quality_safety_points": one("总体方案必须给飞行安全、载荷冗余和失效保护留出设计空间。"),
        "quality_responsibility_points": one("对整机指标达成、专业接口一致和方案可落地负责。"),
        "quality_rigor_points": one("需求、指标、接口和验证证据需形成闭环，不允许口头变更。"),
        "quality_resilience_points": one("能在多专业约束冲突和样机迭代压力中维持方案主线。"),
        "quality_teamwork_points": one("组织各专业把局部最优拉回整机最优。"),
        "certificate_text": "无强制证书；航空航天、飞行器设计、系统工程背景优先，适航/质量体系或项目管理证书加分。",
        "source_notes": "依据总体设计岗位样本、无人机整机研发流程和系统工程方法整理。",
    },
    {
        "title": "农业植保飞手",
        "job_duty_short": "操作植保无人机完成喷洒、播撒、巡田和农事作业数据记录。",
        "job_duty_points": [
            "勘察地块、作物、障碍物和气象条件，规划植保航线和作业参数。",
            "完成药液/肥料准备、喷洒播撒、换电补给、设备清洗和保养。",
            "记录作业面积、用量、飞行时长和效果反馈，配合农户验收。",
        ],
        "knowledge_points": [
            "了解作物生长、常见病虫害、农药施用规范、漂移控制和环保要求。",
            "熟悉植保无人机喷洒系统、播撒系统、电池、喷头、管路和地面站。",
            "掌握田间安全、人员防护、空域合规和作业季节窗口。",
        ],
        "skill_flight_points": one("能按地块边界设置高度、速度、流量、喷幅和亩用量。"),
        "skill_maintenance_points": one("能处理喷头堵塞、管路漏液、电池衰减和药箱清洁等现场问题。"),
        "skill_data_points": one("能记录作业轨迹、面积、耗材、效果反馈和设备状态。"),
        "skill_application_points": one("能根据作物、病虫害和农户要求调整喷洒、播种或施肥方案。"),
        "skill_soft_points": one("能与农户、合作社、农艺师和调度人员明确地块边界与验收口径。"),
        "quality_safety_points": one("严格落实农药防护、人员隔离、障碍物避让和环境安全要求。"),
        "quality_responsibility_points": one("对作业覆盖率、漏喷重喷风险和设备完好负责。"),
        "quality_rigor_points": one("药剂配比、航线边界和喷洒参数必须逐项复核。"),
        "quality_resilience_points": one("能适应农忙季、高温、泥泞和短天气窗口下的连续作业。"),
        "quality_teamwork_points": one("配合作业队完成补给、换电、转场和现场客户沟通。"),
        "certificate_text": "常见要求 CAAC 操控员执照或农用无人机操作证；植保员、农艺证书、厂商农业培训认证和 C1 驾驶证优先。",
        "source_notes": "依据农业植保招聘样本、无人驾驶航空器飞行管理暂行条例中农用作业条款和厂商培训场景整理。",
    },
    {
        "title": "飞控算法工程师",
        "job_duty_short": "研发飞行控制、导航制导、姿态解算、路径跟踪和避障控制算法。",
        "job_duty_points": [
            "建立控制模型，开发姿态控制、位置控制、路径跟踪和自动起降算法。",
            "开展 MATLAB/Simulink、SITL/HITL 仿真和实机试飞验证。",
            "分析飞行日志和传感器数据，优化控制稳定性、鲁棒性和舒适性。",
        ],
        "knowledge_points": [
            "掌握现代控制、非线性控制、状态估计、导航制导和飞行动力学。",
            "熟悉 C/C++、MATLAB/Simulink、PX4/ArduPilot 和实时嵌入式开发。",
            "了解传感器噪声、执行机构滞后、气动扰动和飞行安全边界。",
        ],
        "skill_flight_points": one("能把外场试飞现象映射到控制参数、状态估计或执行机构问题。"),
        "skill_maintenance_points": one("能配合硬件团队校验 IMU、GNSS、罗盘、舵机和电机响应。"),
        "skill_data_points": one("能用日志曲线、频域分析和仿真对比定位算法缺陷。"),
        "skill_application_points": one("能面向悬停、航线、跟踪、避障和自动返航场景设计控制逻辑。"),
        "skill_soft_points": one("能把算法假设、参数影响和风险点讲给试飞与系统团队。"),
        "quality_safety_points": one("算法变更必须先完成仿真和受控验证，避免未经确认的实机风险。"),
        "quality_responsibility_points": one("对控制效果、故障保护和算法版本质量负责。"),
        "quality_rigor_points": one("模型、参数、代码提交和试验结论要可复现、可回滚。"),
        "quality_resilience_points": one("面对偶发震荡、定位漂移和环境扰动时持续进行证据化分析。"),
        "quality_teamwork_points": one("与飞控系统、嵌入式、测试和总体专业协同完成算法落地。"),
        "certificate_text": "无强制证书；自动化、导航制导与控制、航空航天、机器人背景优先，开源飞控贡献或 CAAC 执照加分。",
        "source_notes": "依据飞控算法岗位样本、控制算法开发流程和无人机试飞验证实践整理。",
    },
    {
        "title": "Slam算法工程师",
        "job_duty_short": "研发无人机视觉/激光 SLAM、定位建图、多传感器融合和自主导航能力。",
        "job_duty_points": [
            "开发视觉、激光或视觉惯性 SLAM 算法，完成定位、建图和回环优化。",
            "融合 IMU、相机、激光雷达、GNSS/RTK 等传感器提升定位鲁棒性。",
            "在室内、林地、厂区或弱 GPS 场景中完成数据采集和实机验证。",
        ],
        "knowledge_points": [
            "掌握多视几何、状态估计、图优化、点云处理和传感器标定。",
            "熟悉 ROS/ROS2、C++、Eigen、PCL、OpenCV、G2O/Ceres 和实时部署。",
            "了解无人机振动、快速视角变化、弱纹理和动态障碍对 SLAM 的影响。",
        ],
        "skill_flight_points": one("能设计低风险飞行轨迹采集 SLAM 数据并验证定位漂移。"),
        "skill_maintenance_points": one("能排查相机/雷达安装姿态、时间同步、外参和线缆连接问题。"),
        "skill_data_points": one("能处理 rosbag、点云、轨迹真值、ATE/RPE 指标和地图质量评估。"),
        "skill_application_points": one("能支撑室内巡检、仓储盘点、林业测绘或无人机避障导航场景。"),
        "skill_soft_points": one("能与感知、规划、飞控和硬件团队定义定位接口与性能边界。"),
        "quality_safety_points": one("弱定位场景下必须明确失效检测和人工接管策略。"),
        "quality_responsibility_points": one("对定位连续性、地图可用性和算法实时性负责。"),
        "quality_rigor_points": one("传感器外参、时间戳、数据集和评估脚本需保持可追踪。"),
        "quality_resilience_points": one("面对漂移、回环失败和外场数据噪声能持续调参验证。"),
        "quality_teamwork_points": one("将定位质量及时同步给规划、控制和产品团队，避免接口误判。"),
        "certificate_text": "无强制证书；机器人、计算机视觉、测绘、自动化背景优先，ROS/点云/SLAM 项目经验最关键。",
        "source_notes": "依据 SLAM 算法岗位样本、无人机自主导航研发任务和机器人定位建图工程实践整理。",
    },
    {
        "title": "无人机维修工程师",
        "job_duty_short": "负责无人机故障诊断、部件维修、保养巡检、试飞确认和维保记录。",
        "job_duty_points": [
            "接收故障设备，完成外观、电气、动力、飞控、云台和通信链路检查。",
            "更换或维修电机、电调、机臂、传感器、电池、载荷和连接线束。",
            "完成校准、固件升级、地面测试、试飞确认和维保档案归档。",
        ],
        "knowledge_points": [
            "熟悉无人机结构、电子电路、动力系统、飞控传感器和常见故障模式。",
            "掌握焊接、测量、装配、校准、绝缘安全和电池维护基础。",
            "了解维修流程、备件管理、质保规则和飞行安全放行标准。",
        ],
        "skill_flight_points": one("能完成维修后低风险试飞和功能确认，判断是否具备放行条件。"),
        "skill_maintenance_points": one("能使用万用表、示波器、焊台、诊断软件和地面站定位故障。"),
        "skill_data_points": one("能根据故障记录、飞行日志、电池循环和维修台账判断根因。"),
        "skill_application_points": one("能针对植保、巡检、航测等高频损耗场景制定预防性保养建议。"),
        "skill_soft_points": one("能向客户解释故障原因、维修方案、周期和安全注意事项。"),
        "quality_safety_points": one("维修放行前必须完成电气安全、固件状态和飞控校准检查。"),
        "quality_responsibility_points": one("对维修质量、备件真实使用和复飞安全负责。"),
        "quality_rigor_points": one("拆装、焊接、校准、试飞和交付记录必须完整留痕。"),
        "quality_resilience_points": one("能在现场故障、客户催修和备件不足时稳定排查优先级。"),
        "quality_teamwork_points": one("与售后、仓库、飞手和厂商技术支持协作关闭疑难故障。"),
        "certificate_text": "无人机装调检修工、电工证、电子维修证书、CAAC 操控员执照或厂商维修认证常见优先。",
        "source_notes": "依据维修工程师岗位样本、无人机装调检修职业能力要求和售后维保流程整理。",
    },
    {
        "title": "无人机培训讲师",
        "job_duty_short": "承担无人机课程授课、行业应用培训、教材开发和企业客户培训交付。",
        "job_duty_points": [
            "讲授无人机法规、构造原理、航线规划、行业应用和安全操作课程。",
            "开发培训课件、案例库、实训指导书、考试题库和课程评价表。",
            "面向学校、企业或政府客户开展集中培训、演示和效果评估。",
        ],
        "knowledge_points": [
            "熟悉无人机专业课程体系、职业技能标准、CAAC 规则和典型应用场景。",
            "掌握课件设计、教学组织、项目化实训和学习成果评价方法。",
            "了解航测、巡检、植保、应急等课程模块所需设备与数据流程。",
        ],
        "skill_flight_points": one("能把关键飞行动作和风险案例转化为课堂演示或实训任务。"),
        "skill_maintenance_points": one("能组织学员完成设备认识、装调体验和基础维护实操。"),
        "skill_data_points": one("能用测评数据、问卷反馈和作业成果改进课程内容。"),
        "skill_application_points": one("能围绕院校专业建设或企业岗位需求定制培训方案。"),
        "skill_soft_points": one("具备表达、控场、案例讲解和不同基础学员沟通能力。"),
        "quality_safety_points": one("课堂实训必须设置安全观察、人员隔离和设备检查流程。"),
        "quality_responsibility_points": one("对课程目标达成和学员应用能力提升负责。"),
        "quality_rigor_points": one("培训资料、课时、考核和反馈记录需符合项目或院校归档要求。"),
        "quality_resilience_points": one("能应对学员基础差异、设备临时异常和客户临场调整。"),
        "quality_teamwork_points": one("与教务、企业导师、场地管理和技术支持共同完成培训交付。"),
        "certificate_text": "CAAC 操控员执照、教员等级、AOPA/UTC、教师资格证或职业技能等级证书优先。",
        "source_notes": "依据培训讲师岗位样本、无人机课程建设资料和操控员培训要求整理。",
    },
    {
        "title": "无人机装调工程师",
        "job_duty_short": "负责无人机整机装配、线束连接、参数调试、功能测试和交付前确认。",
        "job_duty_points": [
            "按图纸、工艺文件和 BOM 完成机体、电气、动力、飞控和载荷装配。",
            "完成传感器校准、固件烧录、参数配置、地面联调和功能测试。",
            "记录装调过程、异常问题、整改措施和交付前质量确认。",
        ],
        "knowledge_points": [
            "熟悉无人机结构件、动力系统、飞控传感器、电气线束和装配工艺。",
            "掌握机械装配、电气安全、焊接、接插件、扭矩和校准基础。",
            "了解总装质量控制、工装夹具、ESD 防护和生产追溯要求。",
        ],
        "skill_flight_points": one("能配合试飞前完成舵面、电机方向、校准状态和故障保护检查。"),
        "skill_maintenance_points": one("能使用装配工具、调试软件、万用表和地面站完成整机联调。"),
        "skill_data_points": one("能填写装配记录、测试结果、SN 信息和不良问题单。"),
        "skill_application_points": one("能根据不同机型和载荷配置完成差异化装调与出厂确认。"),
        "skill_soft_points": one("能与工艺、质量、研发和仓储人员清楚沟通装配异常。"),
        "quality_safety_points": one("严格执行防反接、防短路、防桨伤和电池安全操作。"),
        "quality_responsibility_points": one("对装配质量、接线可靠性和出厂状态负责。"),
        "quality_rigor_points": one("按工艺卡逐项执行，不随意替换物料或省略测试步骤。"),
        "quality_resilience_points": one("能在批量交付和异常返工压力下保持装调稳定性。"),
        "quality_teamwork_points": one("与质量检验、工艺改进和研发试制形成问题反馈闭环。"),
        "certificate_text": "无人机装调检修工、低压电工证、电子装配或焊接相关证书优先；CAAC 执照可加分。",
        "source_notes": "依据装调工程师岗位样本、整机装配工艺和装调检修职业能力要求整理。",
    },
    {
        "title": "低空场景解决方案工程师",
        "job_duty_short": "面向行业客户设计低空应用场景方案，完成技术交流、方案编制和交付支撑。",
        "job_duty_points": [
            "调研客户业务流程，识别无人机、机库、平台和数据服务切入点。",
            "编写解决方案、技术路线、设备清单、实施计划和投标响应材料。",
            "支撑销售演示、试点验证、客户答疑、验收汇报和方案迭代。",
        ],
        "knowledge_points": [
            "熟悉低空经济应用场景、无人机系统组成、行业痛点和商业模式。",
            "掌握方案架构、招投标技术文件、ROI 分析和项目实施逻辑。",
            "了解电力、应急、城管、农业、测绘、文旅等行业作业流程。",
        ],
        "skill_flight_points": one("能把飞行流程、空域条件和作业风险写入场景方案。"),
        "skill_maintenance_points": one("能评估现场机库部署、网络、电源、维保和备件保障需求。"),
        "skill_data_points": one("能设计数据采集、处理、展示、报告和系统对接流程。"),
        "skill_application_points": one("能将客户场景拆成设备、平台、人员、流程和验收指标。"),
        "skill_soft_points": one("具备技术交流、需求澄清、方案宣讲和跨部门资源整合能力。"),
        "quality_safety_points": one("方案必须覆盖运行合规、空域协调、隐私保护和应急预案。"),
        "quality_responsibility_points": one("对方案可实施性、成本边界和客户承诺负责。"),
        "quality_rigor_points": one("技术参数、设备清单、接口和验收指标需与实际产品能力一致。"),
        "quality_resilience_points": one("能应对客户需求模糊、方案反复修改和投标时间压缩。"),
        "quality_teamwork_points": one("连接销售、产品、研发、交付和行业专家完成方案闭环。"),
        "certificate_text": "无强制证书；PMP、招投标经验、CAAC 操控员执照、厂商解决方案认证或 GIS/数据平台经验优先。",
        "source_notes": "依据解决方案岗位样本、低空行业应用项目和招投标技术文件要求整理。",
    },
    {
        "title": "无人机航测工程师",
        "job_duty_short": "执行无人机航测外业、像控布设、数据处理、成果制图和项目交付。",
        "job_duty_points": [
            "根据测区范围设计航线、布设像控点、完成 RTK 测量和外业飞行。",
            "处理影像、POS、点云和像控数据，生成正射、三维模型或测绘成果。",
            "编制测绘报告、精度检查资料和成果交付文件。",
        ],
        "knowledge_points": [
            "掌握摄影测量、遥感、测绘坐标系、像控点、RTK/GNSS 和精度控制。",
            "熟悉 DJI Terra/Pix4D/ContextCapture、ArcGIS、CAD 和点云处理工具。",
            "了解测绘安全、空域报备、数据保密和项目成果验收要求。",
        ],
        "skill_flight_points": one("能按航向/旁向重叠率、高度、速度和光照条件规划航测飞行。"),
        "skill_maintenance_points": one("能检查相机、云台、RTK 模块、存储卡和电池状态保证外业稳定。"),
        "skill_data_points": one("能完成空三、建模、正射纠偏、点云分类和精度报告输出。"),
        "skill_application_points": one("能服务地形测绘、工程土方、矿山、农田、文旅和灾害评估项目。"),
        "skill_soft_points": one("能与业主、测绘内业、飞手和现场协调人员明确测区与成果口径。"),
        "quality_safety_points": one("外业前确认空域、地形障碍、人员安全和数据保密要求。"),
        "quality_responsibility_points": one("对测区覆盖完整性、精度达标和成果可用性负责。"),
        "quality_rigor_points": one("像控点、坐标系、照片编号和处理参数必须严格一致。"),
        "quality_resilience_points": one("能应对天气窗口、补飞、数据缺口和软件处理失败。"),
        "quality_teamwork_points": one("与内业建模、项目经理和客户验收团队保持数据交接清晰。"),
        "certificate_text": "CAAC 操控员执照、测绘类职业资格/测量员证、GIS 或软件认证常见优先；涉密测绘项目需符合单位资质要求。",
        "source_notes": "依据航测岗位样本、摄影测量作业流程和无人机航测数据处理实践整理。",
    },
    {
        "title": "无人机产品经理",
        "job_duty_short": "定义无人机产品需求、路线图、PRD、版本迭代和市场化交付材料。",
        "job_duty_points": [
            "调研用户、竞品和行业场景，形成产品定位、需求池和路线图。",
            "编写 PRD、原型、产品规格、验收标准、用户手册和销售资料。",
            "协调研发、测试、供应链、市场、销售和售后推进版本上线。",
        ],
        "knowledge_points": [
            "了解无人机整机、飞控、载荷、机库、平台软件和行业应用链条。",
            "掌握需求分析、产品规划、原型设计、数据分析和生命周期管理。",
            "熟悉低空政策、客户采购逻辑、竞品参数和商业化交付路径。",
        ],
        "skill_flight_points": one("能从飞行流程、现场痛点和验收演示中提炼产品需求。"),
        "skill_maintenance_points": one("能把可维护性、备件、售后诊断和远程升级纳入产品设计。"),
        "skill_data_points": one("能用用户反馈、故障数据、市场信息和版本指标指导迭代。"),
        "skill_application_points": one("能面向巡检、安防、航测、农业或物流定义场景化功能包。"),
        "skill_soft_points": one("具备文档表达、需求取舍、跨部门推动和客户汇报能力。"),
        "quality_safety_points": one("产品需求必须明确运行合规、飞行安全和数据安全边界。"),
        "quality_responsibility_points": one("对产品价值、版本质量和客户体验负责。"),
        "quality_rigor_points": one("PRD、版本范围、验收标准和变更记录需清晰可追踪。"),
        "quality_resilience_points": one("能在客户催促、研发资源有限和缺陷暴露时调整优先级。"),
        "quality_teamwork_points": one("连接市场、研发、测试、交付和售后形成产品闭环。"),
        "certificate_text": "无强制证书；NPDP、PMP、信息系统项目管理师、CAAC 执照、无人机厂商认证或产品作品集加分。",
        "source_notes": "依据产品经理岗位样本、无人机产品生命周期管理和低空商业化场景整理。",
    },
    {
        "title": "机载软件工程师",
        "job_duty_short": "开发无人机机载嵌入式软件、设备驱动、通信协议和飞行任务逻辑。",
        "job_duty_points": [
            "开发 RTOS/Linux 平台下的驱动、通信、任务调度和状态管理模块。",
            "对接飞控、载荷、传感器、数传链路和地面站协议。",
            "完成代码调试、单元测试、集成测试、性能优化和版本发布。",
        ],
        "knowledge_points": [
            "掌握 C/C++、嵌入式 Linux/RTOS、通信协议、串口/CAN/I2C/SPI 和网络。",
            "熟悉 MAVLink、传感器驱动、状态机、实时性、异常保护和日志系统。",
            "了解无人机任务流程、飞控接口、载荷控制和软件质量要求。",
        ],
        "skill_flight_points": one("能支持试飞中机载软件状态监控、日志抓取和异常复现。"),
        "skill_maintenance_points": one("能排查驱动兼容、接口超时、固件升级和设备通信故障。"),
        "skill_data_points": one("能设计日志、遥测字段和调试工具支撑问题定位。"),
        "skill_application_points": one("能实现航测、巡检、载荷控制或机库联动所需的机载任务逻辑。"),
        "skill_soft_points": one("能与飞控、硬件、测试和平台软件团队定义清晰接口。"),
        "quality_safety_points": one("关键飞行相关软件需考虑异常保护、看门狗和降级策略。"),
        "quality_responsibility_points": one("对机载软件稳定性、实时性和版本可维护性负责。"),
        "quality_rigor_points": one("接口文档、代码评审、测试记录和版本标签必须完整。"),
        "quality_resilience_points": one("能在外设不稳定、复现困难和实时性压力下持续定位问题。"),
        "quality_teamwork_points": one("配合硬件 bring-up、飞控联调、测试验证和交付问题排查。"),
        "certificate_text": "无强制证书；计算机、电子信息、自动化背景优先，嵌入式/软件工程证书或开源项目经验加分。",
        "source_notes": "依据机载软件岗位样本、嵌入式开发流程和无人机系统接口要求整理。",
    },
    {
        "title": "无人机硬件工程师",
        "job_duty_short": "负责无人机硬件电路、航电接口、板卡调试、可靠性验证和量产支持。",
        "job_duty_points": [
            "设计或维护电源、接口、传感器、通信、载荷和计算板相关硬件。",
            "完成原理图、PCB 评审、样机焊接调试、EMC/可靠性测试和问题整改。",
            "支持生产导入、供应链替代、质量异常和售后硬件故障分析。",
        ],
        "knowledge_points": [
            "掌握模拟/数字电路、电源设计、信号完整性、接口保护和 EMC 基础。",
            "熟悉 Altium/KiCad、示波器、频谱仪、逻辑分析仪和常见通信接口。",
            "了解无人机振动、温度、供电波动、重量和空间布置对硬件的约束。",
        ],
        "skill_flight_points": one("能结合飞行异常判断供电、传感器或通信硬件可能问题。"),
        "skill_maintenance_points": one("能完成板卡 bring-up、焊接返修、接口测量和故障件分析。"),
        "skill_data_points": one("能整理测试波形、故障树、BOM 替代和可靠性验证记录。"),
        "skill_application_points": one("能针对机载计算、载荷接口、数传链路或机库控制做硬件适配。"),
        "skill_soft_points": one("能与结构、嵌入式、供应链和质量团队平衡空间、成本和可靠性。"),
        "quality_safety_points": one("硬件设计需重点控制电源安全、过流保护、连接可靠和热风险。"),
        "quality_responsibility_points": one("对板卡稳定性、物料可替代性和量产一致性负责。"),
        "quality_rigor_points": one("原理图、PCB、BOM、测试项和问题单需版本匹配。"),
        "quality_resilience_points": one("能面对偶发硬件故障、供应缺料和测试失败持续定位。"),
        "quality_teamwork_points": one("参与整机联调和质量复盘，把硬件风险同步给相关专业。"),
        "certificate_text": "无强制证书；电子信息、自动化、通信背景优先，电工证、硬件测试认证或可靠性/EMC经验加分。",
        "source_notes": "依据硬件工程师岗位样本、无人机航电硬件研发和量产支持流程整理。",
    },
    {
        "title": "售前方案工程师",
        "job_duty_short": "支撑销售完成客户需求分析、技术方案、演示验证、投标答疑和交付衔接。",
        "job_duty_points": [
            "参与客户拜访和需求澄清，输出技术方案、配置清单和实施建议。",
            "组织产品演示、现场踏勘、试点验证、投标文件和技术答辩。",
            "把售前承诺转化为交付任务，协助项目团队完成验收标准确认。",
        ],
        "knowledge_points": [
            "熟悉无人机整机、载荷、机库、平台、数据服务和行业方案组合。",
            "掌握需求访谈、方案架构、成本估算、招投标响应和验收指标设计。",
            "了解电力、公安、应急、园区、农业、测绘等客户业务流程。",
        ],
        "skill_flight_points": one("能组织安全、可控、有说服力的产品飞行演示。"),
        "skill_maintenance_points": one("能评估现场部署、供电网络、运维人员和备件保障条件。"),
        "skill_data_points": one("能把客户数据流、平台对接和成果报告写成方案章节。"),
        "skill_application_points": one("能根据预算和目标组合设备、软件、服务和培训内容。"),
        "skill_soft_points": one("能把技术语言转成客户听得懂的价值、风险和投入产出。"),
        "quality_safety_points": one("演示和方案不得忽略空域合规、现场安全和数据权限。"),
        "quality_responsibility_points": one("对技术承诺准确性和售前到交付的一致性负责。"),
        "quality_rigor_points": one("投标参数、配置清单、报价边界和验收口径需逐项校验。"),
        "quality_resilience_points": one("能在客户临时改需求、竞争压价和投标截止前稳定输出。"),
        "quality_teamwork_points": one("与销售、产品、研发、交付和商务共同推进商机转化。"),
        "certificate_text": "无强制证书；CAAC 操控员执照、PMP/招投标经验、厂商认证、GIS或弱电集成经验常见优先。",
        "source_notes": "依据售前方案岗位样本、低空行业客户方案流程和招投标材料要求整理。",
    },
    {
        "title": "航拍飞手",
        "job_duty_short": "执行影视、文旅、宣传和活动场景的无人机航拍，完成素材采集与基础交付。",
        "job_duty_points": [
            "根据脚本、分镜和现场条件规划航线、镜头运动和拍摄时段。",
            "操作无人机完成推拉摇移、跟拍、环绕、延时和定点素材采集。",
            "整理视频照片素材，配合后期完成选片、调色、剪辑或客户交付。",
        ],
        "knowledge_points": [
            "熟悉航拍构图、镜头语言、曝光、白平衡、ND 滤镜和视频格式。",
            "掌握无人机飞行安全、景区/城区空域限制、活动现场人员安全。",
            "了解影视制作流程、客户审片口径和素材版权/隐私注意事项。",
        ],
        "skill_flight_points": one("能在保证安全距离的前提下完成平滑运镜和复杂镜头衔接。"),
        "skill_maintenance_points": one("能维护相机云台、镜头、存储卡、电池和备机保障。"),
        "skill_data_points": one("能按项目、机位、镜头和时间管理素材并备份。"),
        "skill_application_points": one("能服务文旅宣传、地产展示、赛事活动、城市形象和短视频拍摄。"),
        "skill_soft_points": one("能与导演、摄影、活动执行和客户沟通镜头需求与现场限制。"),
        "quality_safety_points": one("在人群、建筑、交通和景区环境中优先保障飞行安全与合规审批。"),
        "quality_responsibility_points": one("对素材完整、画面稳定和客户交付时效负责。"),
        "quality_rigor_points": one("拍摄前核对脚本、镜头清单、飞行区域、电池和存储空间。"),
        "quality_resilience_points": one("能应对天气变化、活动节奏变化和现场临时机位调整。"),
        "quality_teamwork_points": one("与地面摄影、导演、后期和现场安全员协同完成镜头计划。"),
        "certificate_text": "商业航拍常要求 CAAC 操控员执照；AOPA/UTC、影视摄影作品集、C1 驾驶证或剪辑能力可加分。",
        "source_notes": "依据航拍飞手岗位样本、商用航拍作业流程和无人机飞行合规要求整理。",
    },
    {
        "title": "运动规划算法工程师",
        "job_duty_short": "研发无人机路径规划、轨迹优化、避障决策和自主飞行任务规划算法。",
        "job_duty_points": [
            "设计全局/局部路径规划、轨迹平滑、动态避障和任务调度算法。",
            "融合地图、感知、定位和约束条件，输出可执行飞行轨迹。",
            "在仿真和实机环境中验证规划安全性、实时性和通过率。",
        ],
        "knowledge_points": [
            "掌握 A*、RRT、MPC、优化方法、机器人运动规划和自主决策基础。",
            "熟悉 ROS/ROS2、C++、仿真平台、地图表达和飞控轨迹接口。",
            "了解无人机动力学约束、速度/加速度限制、避障安全距离和任务场景。",
        ],
        "skill_flight_points": one("能结合飞行包线、控制延迟和安全半径生成可飞轨迹。"),
        "skill_maintenance_points": one("能定位规划异常与感知、定位、飞控接口或地图数据之间的关系。"),
        "skill_data_points": one("能分析仿真日志、路径代价、碰撞记录、实时耗时和成功率指标。"),
        "skill_application_points": one("能支撑巡检航线优化、室内自主飞行、集群任务或复杂环境避障。"),
        "skill_soft_points": one("能与感知、SLAM、飞控和产品团队明确接口延迟与失败策略。"),
        "quality_safety_points": one("规划算法必须设置保守避障边界、失效回退和人工接管条件。"),
        "quality_responsibility_points": one("对规划可行性、实时性和任务完成率负责。"),
        "quality_rigor_points": one("仿真场景、约束参数、地图版本和实机测试记录需一致。"),
        "quality_resilience_points": one("能面对复杂场景、动态障碍和路径震荡持续优化算法。"),
        "quality_teamwork_points": one("与定位感知和控制团队共同验证端到端自主飞行效果。"),
        "certificate_text": "无强制证书；机器人、自动化、计算机、导航控制背景优先，ROS/规划算法项目经验最关键。",
        "source_notes": "依据运动规划算法岗位样本、机器人自主决策技术栈和无人机避障规划需求整理。",
    },
]


def create_table_sql() -> str:
    return f"""
CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
  position_id BIGINT UNSIGNED NOT NULL,
  position_title VARCHAR(255) NOT NULL,
  position_type VARCHAR(255) NULL,
  position_category VARCHAR(255) NULL,
  job_duty_short VARCHAR(500) NOT NULL,
  job_duty_points JSON NOT NULL,
  knowledge_points JSON NOT NULL,
  skill_flight_points JSON NOT NULL,
  skill_maintenance_points JSON NOT NULL,
  skill_data_points JSON NOT NULL,
  skill_application_points JSON NOT NULL,
  skill_soft_points JSON NOT NULL,
  quality_safety_points JSON NOT NULL,
  quality_responsibility_points JSON NOT NULL,
  quality_rigor_points JSON NOT NULL,
  quality_resilience_points JSON NOT NULL,
  quality_teamwork_points JSON NOT NULL,
  certificate_text TEXT NOT NULL,
  source_notes TEXT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (position_id),
  KEY idx_position_title (position_title),
  KEY idx_position_category (position_category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
COMMENT='三级岗位独立职责、知识、技能、素养和证书描述';
"""


def fetch_positions(titles: list[str]) -> dict[str, dict[str, str]]:
    title_list = ", ".join(sql_literal(title) for title in titles)
    query = f"""
SELECT
  p3.id AS position_id,
  p3.title AS position_title,
  COALESCE(NULLIF(TRIM(p3.type), ''), NULLIF(TRIM(p2.title), ''), NULLIF(TRIM(p1.title), ''), '') AS position_type,
  CONCAT_WS(' / ', NULLIF(TRIM(p1.title), ''), NULLIF(TRIM(p2.title), '')) AS position_category
FROM lengjing.ylt_claw_positions p3
LEFT JOIN lengjing.ylt_claw_positions p2
  ON p2.id = p3.parent_id AND COALESCE(p2.delete_time, 0) = 0
LEFT JOIN lengjing.ylt_claw_positions p1
  ON p1.id = p2.parent_id AND COALESCE(p1.delete_time, 0) = 0
WHERE p3.level = 3
  AND COALESCE(p3.delete_time, 0) = 0
  AND p3.title IN ({title_list})
ORDER BY p3.id;
"""
    return {row["position_title"]: row for row in parse_tsv(run_mysql(query))}


def build_upsert_sql(position_rows: dict[str, dict[str, str]]) -> tuple[str, list[str]]:
    columns = [
        "position_id",
        "position_title",
        "position_type",
        "position_category",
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
    ]
    values: list[str] = []
    unmatched: list[str] = []
    for item in ROLE_CONTENT:
        position = position_rows.get(item["title"])
        if not position:
            unmatched.append(item["title"])
            continue
        row_values = [
            position["position_id"],
            position["position_title"],
            position["position_type"],
            position["position_category"],
            item["job_duty_short"],
            item["job_duty_points"],
            item["knowledge_points"],
            item["skill_flight_points"],
            item["skill_maintenance_points"],
            item["skill_data_points"],
            item["skill_application_points"],
            item["skill_soft_points"],
            item["quality_safety_points"],
            item["quality_responsibility_points"],
            item["quality_rigor_points"],
            item["quality_resilience_points"],
            item["quality_teamwork_points"],
            item["certificate_text"],
            item["source_notes"],
        ]
        literals = []
        for column, value in zip(columns, row_values):
            if column.endswith("_points"):
                literals.append(json_literal(value))
            elif column == "position_id":
                literals.append(str(int(value)))
            else:
                literals.append(sql_literal(value))
        values.append("(" + ", ".join(literals) + ")")
    update_clause = ",\n  ".join(
        f"{column}=VALUES({column})"
        for column in columns
        if column != "position_id"
    )
    sql = f"""
INSERT INTO {TABLE_NAME} ({", ".join(columns)})
VALUES
{",\n".join(values)}
ON DUPLICATE KEY UPDATE
  {update_clause},
  updated_at=CURRENT_TIMESTAMP;
"""
    return sql, unmatched


def duplicate_sentence_report() -> list[str]:
    seen: dict[str, str] = {}
    duplicates: list[str] = []
    for item in ROLE_CONTENT:
        for key, value in item.items():
            if key == "certificate_text" or key.endswith("_short"):
                texts = [str(value)]
            elif key.endswith("_points"):
                texts = list(value)
            else:
                continue
            for text in texts:
                normalized = re.sub(r"\s+", "", text)
                owner = seen.get(normalized)
                if owner:
                    duplicates.append(f"{item['title']} / {key} duplicates {owner}: {text}")
                else:
                    seen[normalized] = f"{item['title']} / {key}"
    return duplicates


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")
    duplicates = duplicate_sentence_report()
    if duplicates:
        raise SystemExit("发现重复句子：\n" + "\n".join(duplicates[:20]))

    titles = [item["title"] for item in ROLE_CONTENT]
    position_rows = fetch_positions(titles)
    insert_sql, unmatched = build_upsert_sql(position_rows)
    sql = "SET NAMES utf8mb4;\n" + create_table_sql() + "\n" + insert_sql

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    sql_path = OUTPUT_DIR / f"position_capability_descriptions_upsert_{stamp}.sql"
    sql_path.write_text(sql, encoding="utf-8")
    run_mysql_script(sql)

    count_query = f"""
SELECT COUNT(*) AS written_count
FROM {TABLE_NAME}
WHERE position_title IN ({", ".join(sql_literal(title) for title in titles)});
"""
    count_rows = parse_tsv(run_mysql(count_query))
    written_count = count_rows[0]["written_count"] if count_rows else "0"
    print(json.dumps({
        "table": TABLE_NAME,
        "sqlPath": str(sql_path),
        "requested": len(titles),
        "writtenCount": int(written_count),
        "unmatchedTitles": unmatched,
        "coveredTitles": sorted(position_rows.keys(), key=titles.index),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
