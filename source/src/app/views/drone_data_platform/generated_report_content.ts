export interface GeneratedBasicInfoItem {
    label: string;
    value: string;
}

export interface GeneratedPolicyRow {
    publishDate: string;
    title: string;
    content: string;
    urls: string[];
}

export interface GeneratedPolicyTable {
    title: string;
    rows: GeneratedPolicyRow[];
}

export interface GeneratedReportNode {
    id: string;
    title: string;
    level: number;
    paragraphs?: string[];
    policyTables?: GeneratedPolicyTable[];
    children: GeneratedReportNode[];
}

export const generatedBasicInfoItems: GeneratedBasicInfoItem[] = [
    {
        "label": "报告类型",
        "value": "人才需求调研报告"
    },
    {
        "label": "专业方向",
        "value": "无人机应用技术"
    },
    {
        "label": "生成状态",
        "value": "生成完成"
    },
    {
        "label": "有效政策",
        "value": "15 条"
    },
    {
        "label": "报告用途",
        "value": "专业建设与人才培养方案优化"
    }
];

export const generatedReportSections: GeneratedReportNode[] = [];

export const generatedMacroBackgroundParagraphs: string[] = [];

export const generatedMacroBackgroundPolicyTables: GeneratedPolicyTable[] = [
    {
        "title": "产业政策",
        "rows": [
            {
                "publishDate": "2026年2月13日",
                "title": "《工业和信息化部召开低空产业发展领导小组全体会议》",
                "content": "会议部署“十五五”低空产业安全有序健康发展，强调加强顶层谋划、政策支持、标准预研和安全底座建设，推进低空装备与新能源、信息技术、人工智能融合，拓展应用场景并夯实产业人才基础。【 来源:工业和信息化部@地址:https://www.miit.gov.cn/xwfb/bldhd/art/2026/art_d6b43aae1d094c2f9dcba155fedc4475.html 】",
                "urls": [
                    "https://www.miit.gov.cn/xwfb/bldhd/art/2026/art_d6b43aae1d094c2f9dcba155fedc4475.html"
                ]
            },
            {
                "publishDate": "2026年2月3日",
                "title": "《工业和信息化部等五部门办公厅（秘书局、综合局、综合司）关于加强信息通信业能力建设 支撑低空基础设施发展的实施意见》",
                "content": "意见提出提升信息通信业技术基础、产业供给、网络支撑和安全保障能力，支撑低空通信、监视、导航和智能网联系统建设。到2027年形成典型应用场景并研制信息类基础设施标准。【 来源:工业和信息化部@地址:https://www.miit.gov.cn/jgsj/txs/wjfb/art/2026/art_75ff4347c9ed418c825daee876b50a66.html 】",
                "urls": [
                    "https://www.miit.gov.cn/jgsj/txs/wjfb/art/2026/art_75ff4347c9ed418c825daee876b50a66.html"
                ]
            },
            {
                "publishDate": "2026年2月2日",
                "title": "《十部门发文推动低空经济标准体系建设》",
                "content": "报道介绍十部门发布低空经济标准体系建设指南，提出到2027年基本建立标准体系、到2030年标准超过300项。重点覆盖航空器、基础设施、空管、安全监管和场景应用，将促进无人机产业链规范发展和技能需求提升。【 来源:中国政府网@地址:https://www.gov.cn/lianbo/202602/content_7056842.htm 】",
                "urls": [
                    "https://www.gov.cn/lianbo/202602/content_7056842.htm"
                ]
            },
            {
                "publishDate": "2026年2月2日",
                "title": "《市场监管总局等部门关于印发《低空经济标准体系建设指南（2025年版）》的通知》",
                "content": "通知印发低空经济标准体系建设指南，要求各地加强组织领导并抓好落实。指南聚焦低空航空器、基础设施、空管、安全监管和应用场景等领域，为无人机技术应用、运营服务和相关专业人才培养提供标准化方向。【 来源:市场监管总局@地址:https://www.samr.gov.cn/bzjss/zcfg/art/2026/art_688745c034654328b589af994eb4d2f6.html 】",
                "urls": [
                    "https://www.samr.gov.cn/bzjss/zcfg/art/2026/art_688745c034654328b589af994eb4d2f6.html"
                ]
            },
            {
                "publishDate": "2025年12月26日",
                "title": "《国家发展改革委关于印发〈低空经济及其核心产业统计分类（试行）〉的通知》（发改低空〔2025〕1676号）",
                "content": "为明确低空经济概念和范畴，明晰产业边界，根据低空经济阶段性特征和重点领域、重点环节，按照统计工作相关规定，编制形成《低空经济及其核心产业统计分类（试行）》。统计分类包含低空制造业、低空运营业、低空基建与信息服务业、低空配套业等4个大类、23个中类、65个小类。为各地产业规模监测、人才需求量化评估、产业结构分析提供了统一口径，为无人机应用技术专业科学定位服务面向和人才培养方向提供了统计标准依据。【 来源：中国政府网@地址:http://big5.www.gov.cn/gate/big5/www.gov.cn/zhengce/zhengceku/202512/content_7052866.htm 】",
                "urls": [
                    "http://big5.www.gov.cn/gate/big5/www.gov.cn/zhengce/zhengceku/202512/content_7052866.htm"
                ]
            },
            {
                "publishDate": "2025年5月13日",
                "title": "《统筹协同推进低空经济发展－国务院国有资产监督管理委员会》",
                "content": "文章分析低空经济在产业升级、科技创新、跨区域数据协同和社会治理中的带动作用，提出应避免同质化、加强因地制宜和协同推进。相关应用拓展将增加无人机操控、维护、数据处理和低空运营等复合型人才需求。【 来源:国务院国资委@地址:http://www.sasac.gov.cn/n2588025/n2588134/c33502480/content.html 】",
                "urls": [
                    "http://www.sasac.gov.cn/n2588025/n2588134/c33502480/content.html"
                ]
            },
            {
                "publishDate": "2025年3月12日",
                "title": "《政府工作报告》",
                "content": "报告提出发展新质生产力，培育壮大低空经济、商业航天等新兴产业，推进制造业高端化、智能化、绿色化发展。相关部署直接带动无人机整机制造、飞控系统、低空运营服务、场景应用和智能制造产线升级，对无人机应用技术专业和低空经济产业链人才培养具有导向作用。【 来源:中国政府网@地址:https://www.gov.cn/yaowen/liebiao/202503/content_7013163.htm 】",
                "urls": [
                    "https://www.gov.cn/yaowen/liebiao/202503/content_7013163.htm"
                ]
            }
        ]
    },
    {
        "title": "职业教育政策",
        "rows": [
            {
                "publishDate": "2026年2月28日",
                "title": "《现代职业教育体系加快“升级”》",
                "content": "聚焦人工智能浪潮和产业升级背景下职业教育体系改革，强调优化专业布局、提升教师数字素养、完善产教融合机制。相关举措可支撑低空经济、无人机应用技术等新兴领域技能人才培养。【 来源:教育部@地址:https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2026/2026_zt03/lhjy/lhsy/202603/t20260303_1429849.html 】",
                "urls": [
                    "https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2026/2026_zt03/lhjy/lhsy/202603/t20260303_1429849.html"
                ]
            },
            {
                "publishDate": "2026年2月6日",
                "title": "《教育部关于深化职业教育教学关键要素改革的意见》",
                "content": "意见围绕专业、课程、教材、教师、实习实训等关键要素深化改革，要求以产定教、以产引教、以产改教、以产促教，健全政行企校合作机制。对低空经济和无人机应用技术专业建设，具有强化岗位能力、校企协同育人和实训条件建设的指导意义。【 来源:教育部@地址:https://www.moe.gov.cn/srcsite/A07/zcs_zhgg/202602/t20260212_1428773.html 】",
                "urls": [
                    "https://www.moe.gov.cn/srcsite/A07/zcs_zhgg/202602/t20260212_1428773.html"
                ]
            },
            {
                "publishDate": "2025年12月26日",
                "title": "《实施“新双高”打造技能型高校“国家队” 职业教育服务经济社会发展适配性显著提升》",
                "content": "第二期“双高建设计划”确定建设学校和专业群，推动职业学校提升服务产业能力，围绕先进制造、新一代信息技术等领域深化专业、课程、教材、师资和实训改革，为低空经济和无人机相关人才培养提供职教支撑。【 来源:教育部@地址:https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2026/2026_zt02/qgsdjyxw/08/202601/t20260122_1427227.html 】",
                "urls": [
                    "https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2026/2026_zt02/qgsdjyxw/08/202601/t20260122_1427227.html"
                ]
            },
            {
                "publishDate": "2025年8月26日",
                "title": "《国务院关于深入实施“人工智能+”行动的意见》",
                "content": "文件部署人工智能与经济社会各领域深度融合，提出发展智能终端、智能装备和行业应用场景，强化复合型人才培养。无人机应用技术专业可围绕低空智能装备、无人系统巡检、数据采集与智能分析等方向优化课程，服务低空经济对“人工智能+无人机”应用型技术技能人才的需求。【 来源:中国政府网@地址:https://www.gov.cn/zhengce/content/202508/content_7037861.htm 】",
                "urls": [
                    "https://www.gov.cn/zhengce/content/202508/content_7037861.htm"
                ]
            },
            {
                "publishDate": "2025年7月21日",
                "title": "《以改革之力推动职业教育新发展》",
                "content": "文章梳理职业教育改革进展，突出专业设置与产业结构精准对接、市域产教联合体和行业产教融合共同体建设。对低空经济相关职业教育而言，可通过对接区域产业链、优化无人机应用技术专业布点、深化校企合作，提升人才培养适配度。【 来源:教育部@地址:https://www.moe.gov.cn/jyb_sy/sy_rdjj/rdjj_ddesjszqhyljyzhggjzsp/202507/t20250725_1199388.html 】",
                "urls": [
                    "https://www.moe.gov.cn/jyb_sy/sy_rdjj/rdjj_ddesjszqhyljyzhggjzsp/202507/t20250725_1199388.html"
                ]
            },
            {
                "publishDate": "2025年3月12日",
                "title": "《政府工作报告》",
                "content": "报告提出培育壮大新兴产业、未来产业，支持低空经济等新增长引擎，并强调增强职业教育适应性、深化产教融合、促进高质量充分就业。相关部署直接扩大无人机应用技术人才需求，为高职院校围绕低空经济产业链培养飞手、运维、巡检、航测和应用开发等技能人才提供政策依据。【 来源:中国政府网@地址:https://www.gov.cn/yaowen/liebiao/202503/content_7013163.htm 】",
                "urls": [
                    "https://www.gov.cn/yaowen/liebiao/202503/content_7013163.htm"
                ]
            },
            {
                "publishDate": "2025年2月11日",
                "title": "《[新华网]教育部发布758项新版职业教育专业教学标准》",
                "content": "教育部印发758项新版职业教育专业教学标准，覆盖中职、高职专科和职业本科，强化职业综合素质、行动能力、数字化和人工智能赋能教学，有助于无人机应用技术等专业对接产业和技术变化。【 来源:教育部@地址:https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2025/2025_zt08/mtbd/202505/t20250509_1189846.html 】",
                "urls": [
                    "https://www.moe.gov.cn/jyb_xwfb/xw_zt/moe_357/2025/2025_zt08/mtbd/202505/t20250509_1189846.html"
                ]
            },
            {
                "publishDate": "2025年1月19日",
                "title": "《中共中央 国务院印发《教育强国建设规划纲要（2024－2035年）》",
                "content": "《纲要》提出构建产教融合的职业教育体系，推动教育布局结构与经济社会发展需求更加契合。对低空经济、无人机应用技术等战略性新兴产业，可通过职业教育改革提升技术技能人才供给质量。【 来源:中国政府网@地址:https://www.gov.cn/zhengce/202501/content_6999913.htm 】",
                "urls": [
                    "https://www.gov.cn/zhengce/202501/content_6999913.htm"
                ]
            }
        ]
    }
];
