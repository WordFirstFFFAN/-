export interface RegionalMajorSupplement {
    summary: string;
    dominantIndustries: string[];
    lowAltitudeScenarios: string[];
    demandSignals: string[];
    policyStrength: string;
    policyFocus: string[];
    policyEvidence: Array<{
        title: string;
        point: string;
        url?: string;
    }>;
    dataSources: Array<{
        title: string;
        publisher: string;
        url: string;
        date?: string;
    }>;
}

export interface MajorDemandSupplement {
    summary: string;
    relatedScenarios: string[];
    coreCapabilities: string[];
}

const provincialPolicyNote = '以省级政府工作报告、低空经济专项部署、通用航空产业规划和公开政策解读为综合依据。';

export const regionalMajorSupplements: Record<string, RegionalMajorSupplement> = {
    全国: {
        summary:
            '全国低空经济正从试点示范进入规模化应用阶段，产业链覆盖航空器研发制造、低空基础设施、飞行服务、运营保障和行业应用。无人机专业布局需要同时面向制造端技能、飞行运行端技能和行业应用端技能。',
        dominantIndustries: ['低空经济', '无人机制造', '通用航空', '智慧物流', '应急救援', '农林植保', '电力巡检'],
        lowAltitudeScenarios: ['农林植保', '电力巡检', '测绘遥感', '应急救援', '低空物流', '城市治理', '文旅观光', '飞行服务保障'],
        demandSignals: [
            '低空经济被纳入战略性新兴产业方向，各地正在加快低空基础设施、运行服务和应用场景建设',
            '无人机在农业、工业巡检、公共安全、物流配送和城市治理中形成跨行业岗位需求',
            '专业建设既要覆盖飞行操控，也要补齐装调检修、数据处理、安全运行和场景化应用能力'
        ],
        policyStrength: '强',
        policyFocus: ['低空经济', '战略性新兴产业', '无人机应用', '通用航空', '职业教育产教融合'],
        policyEvidence: [
            {
                title: '2024年政府工作报告',
                point: '低空经济被写入新增长引擎相关部署，带动地方加快低空产业和无人机应用场景建设。',
                url: 'https://www.gov.cn/'
            }
        ],
        dataSources: [
            { title: '国务院及国家部委低空经济相关政策公开信息', publisher: '中国政府网', url: 'https://www.gov.cn/', date: '2024' }
        ]
    },
    北京市: {
        summary:
            '北京依托中关村创新资源、延庆无人驾驶航空示范基础和智慧城市需求，重点发展无人机研发、低空安防、适航验证、飞行服务和城市治理应用。',
        dominantIndustries: ['科技创新', '无人机研发', '低空安防', '智慧城市', '应急救援', '特色文旅'],
        lowAltitudeScenarios: ['城市治理', '应急通信', '消防巡查', '低空物流', '城际通勤', '特色文旅', '电力巡检'],
        demandSignals: [
            '北京科技、教育和研发资源密集，适合布局无人机研发测试、低空安全和飞行服务保障岗位',
            '延庆等区域低空场景开放，对无人机操控、运行监管、安防反制和数据服务人才需求较强'
        ],
        policyStrength: '强',
        policyFocus: ['低空经济产业高质量发展', '无人驾驶航空示范', '低空安防', '应用场景开放'],
        policyEvidence: [
            {
                title: '北京市促进低空经济产业高质量发展行动方案（2024-2027年）',
                point: '围绕技术创新、标准政策、应用需求、安防反制等方向形成示范带动。',
                url: 'https://www.beijing.gov.cn/zhengce/zcjd/202410/t20241005_3911378.html'
            }
        ],
        dataSources: [
            { title: '北京低空经济产业高质量发展三年行动方案政策解读', publisher: '北京市人民政府', url: 'https://www.beijing.gov.cn/zhengce/zcjd/202410/t20241005_3911378.html', date: '2024' }
        ]
    },
    天津市: {
        summary:
            '天津具备航空航天制造、港口物流、滨海新区产业承载和京津冀协同优势，低空应用可服务港口巡检、城市治理、应急救援、海岸巡查和物流配送。',
        dominantIndustries: ['航空制造', '港口物流', '装备制造', '城市治理', '海岸巡查'],
        lowAltitudeScenarios: ['港口巡检', '海岸巡查', '低空物流', '应急救援', '城市消防', '交通巡查'],
        demandSignals: [
            '港口、海岸带和大型制造园区对无人机巡检、安防和物流转运需求明确',
            '京津冀协同发展有利于承接低空通勤、物流配送和航空服务配套岗位'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['京津冀协同', '航空制造', '港产城融合', '应急保障'],
        policyEvidence: [{ title: '天津市低空经济和通用航空相关公开部署', point: provincialPolicyNote, url: 'https://www.tj.gov.cn/' }],
        dataSources: [{ title: '天津市人民政府公开政策信息', publisher: '天津市人民政府', url: 'https://www.tj.gov.cn/' }]
    },
    河北省: {
        summary:
            '河北承接京津冀协同发展和雄安新区建设需求，低空应用集中在城市治理、交通巡检、农业植保、应急救援、文旅观光和生态巡护等方向。',
        dominantIndustries: ['京津冀协同', '雄安新区', '现代农业', '交通巡检', '文旅观光'],
        lowAltitudeScenarios: ['雄安低空服务', '农林植保', '交通巡检', '应急救援', '生态巡护', '文旅观光'],
        demandSignals: [
            '雄安新区和京津冀交通网络为低空通勤、物流和城市治理试点提供场景',
            '平原农业和山区生态治理并存，对植保、巡护和应急飞行人才有需求'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['京津冀低空协同', '雄安新区', '通用航空', '现代农业'],
        policyEvidence: [{ title: '河北省低空经济和通用航空相关公开部署', point: provincialPolicyNote, url: 'https://www.hebei.gov.cn/' }],
        dataSources: [{ title: '河北省人民政府公开政策信息', publisher: '河北省人民政府', url: 'https://www.hebei.gov.cn/' }]
    },
    山西省: {
        summary:
            '山西能源、矿山、电力通道和文旅资源丰富，低空应用重点面向矿山安全巡检、输电线路巡检、森林防火、应急救援和景区低空文旅。',
        dominantIndustries: ['能源矿山', '电力巡检', '安全生产', '森林防火', '文旅观光'],
        lowAltitudeScenarios: ['矿山巡检', '输电巡检', '森林防火', '应急救援', '地灾监测', '景区巡护'],
        demandSignals: [
            '能源矿山和长距离电力线路需要无人机巡检、隐患识别和安全生产数据采集',
            '山区景区和林区对森林防火、应急救援和文旅低空服务有持续需求'
        ],
        policyStrength: '中等',
        policyFocus: ['能源安全', '通用航空', '文旅融合', '应急管理'],
        policyEvidence: [{ title: '山西省低空经济、通用航空和能源安全相关公开部署', point: provincialPolicyNote, url: 'https://www.shanxi.gov.cn/' }],
        dataSources: [{ title: '山西省人民政府公开政策信息', publisher: '山西省人民政府', url: 'https://www.shanxi.gov.cn/' }]
    },
    内蒙古自治区: {
        summary:
            '内蒙古草原、牧业、能源基地和边境线场景突出，低空应用可服务草原巡护、畜牧监测、森林草原防火、风光基地巡检、边境巡查和应急救援。',
        dominantIndustries: ['草原畜牧', '新能源基地', '边境巡查', '森林草原防火', '生态治理'],
        lowAltitudeScenarios: ['草原巡护', '畜牧监测', '风光电场巡检', '边境巡查', '森林草原防火', '应急救援'],
        demandSignals: [
            '大范围草原和能源基地提升无人机长航时巡检、通信保障和运维岗位需求',
            '边境和生态保护场景对低空巡查、火情监测和应急处置能力要求较高'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['新能源', '生态保护', '通用航空', '边境治理'],
        policyEvidence: [{ title: '内蒙古自治区低空经济和通用航空相关公开部署', point: provincialPolicyNote, url: 'https://www.nmg.gov.cn/' }],
        dataSources: [{ title: '内蒙古自治区人民政府公开政策信息', publisher: '内蒙古自治区人民政府', url: 'https://www.nmg.gov.cn/' }]
    },
    辽宁省: {
        summary:
            '辽宁具备航空装备制造、港口经济、工业基地和沿海城市群基础，低空应用重点覆盖工业巡检、港口巡检、海岸巡查、森林防火和应急救援。',
        dominantIndustries: ['航空装备', '港口经济', '装备制造', '海岸巡查', '森林防火'],
        lowAltitudeScenarios: ['工业巡检', '港口巡检', '海岸巡查', '森林防火', '应急救援', '城市治理'],
        demandSignals: [
            '老工业基地转型和装备制造基础有利于无人机装调、检测和运维技能岗位形成',
            '沿海港口和林区场景需要无人机巡检、安防和应急保障人才'
        ],
        policyStrength: '中等',
        policyFocus: ['航空装备制造', '港口物流', '应急管理', '产业转型'],
        policyEvidence: [{ title: '辽宁省低空经济和航空装备相关公开部署', point: provincialPolicyNote, url: 'https://www.ln.gov.cn/' }],
        dataSources: [{ title: '辽宁省人民政府公开政策信息', publisher: '辽宁省人民政府', url: 'https://www.ln.gov.cn/' }]
    },
    吉林省: {
        summary:
            '吉林农业、汽车制造、林区生态和冰雪文旅特色明显，低空应用可服务黑土地保护、农情监测、森林防火、边境巡护、汽车园区巡检和冰雪文旅。',
        dominantIndustries: ['现代农业', '汽车制造', '森林防火', '冰雪文旅', '边境巡护'],
        lowAltitudeScenarios: ['农情监测', '黑土地巡护', '森林防火', '边境巡查', '园区巡检', '冰雪文旅'],
        demandSignals: [
            '粮食生产和黑土地保护场景需要无人机植保、遥感监测和数据处理能力',
            '林区、边境和冰雪文旅场景提升巡护、应急和低空运营岗位需求'
        ],
        policyStrength: '中等',
        policyFocus: ['现代农业', '生态保护', '冰雪经济', '通用航空'],
        policyEvidence: [{ title: '吉林省低空经济、现代农业和通用航空相关公开部署', point: provincialPolicyNote, url: 'https://www.jl.gov.cn/' }],
        dataSources: [{ title: '吉林省人民政府公开政策信息', publisher: '吉林省人民政府', url: 'https://www.jl.gov.cn/' }]
    },
    黑龙江省: {
        summary:
            '黑龙江是农业和林业大省，低空需求集中在大田农业植保、农情遥感、森林防火、边境河流巡查、冰雪文旅和应急救援。',
        dominantIndustries: ['现代农业', '林业生态', '森林防火', '边境巡查', '冰雪文旅'],
        lowAltitudeScenarios: ['大田植保', '农情遥感', '森林防火', '边境河流巡查', '冰雪文旅', '应急救援'],
        demandSignals: [
            '大规模农业生产对植保无人机、航测遥感和农田数据处理人才需求突出',
            '林区和边境线场景需要低空巡护、火情识别和应急通信保障能力'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['现代农业', '林草防火', '边境治理', '冰雪经济'],
        policyEvidence: [{ title: '黑龙江省低空经济、现代农业和林草防火相关公开部署', point: provincialPolicyNote, url: 'https://www.hlj.gov.cn/' }],
        dataSources: [{ title: '黑龙江省人民政府公开政策信息', publisher: '黑龙江省人民政府', url: 'https://www.hlj.gov.cn/' }]
    },
    上海市: {
        summary:
            '上海重点打造低空经济产业创新高地、商业应用高地和运营服务高地，依托研发设计、总装制造、适航检测、商业应用和金山无人机基地等基础发展全产业链。',
        dominantIndustries: ['研发设计', '适航检测', '商业应用', 'eVTOL', '工业无人机', '城市治理'],
        lowAltitudeScenarios: ['商业运营', '城市治理', '海岛场景', '物流配送', '适航测试', '文旅观光'],
        demandSignals: [
            '上海低空经济更强调研发、适航、运营服务和商业场景验证，对高技能复合型人才要求高',
            '海岛场景、城市治理和商业配送推动飞行服务、运行监管和数据处理岗位增长'
        ],
        policyStrength: '强',
        policyFocus: ['低空经济产业高质量发展', '适航检测', '商业应用', '运营服务'],
        policyEvidence: [
            {
                title: '上海市低空经济产业高质量发展行动方案（2024-2027年）',
                point: '到2027年建立研发设计、总装制造、适航检测、商业应用的完整产业体系。',
                url: 'https://www.shanghai.gov.cn/wzjd/20240816/9da1c2aefe4a42beb09bf1e421ce18c8.html'
            }
        ],
        dataSources: [
            { title: '《上海市低空经济产业高质量发展行动方案（2024-2027年）》解读', publisher: '上海市人民政府', url: 'https://www.shanghai.gov.cn/wzjd/20240816/9da1c2aefe4a42beb09bf1e421ce18c8.html', date: '2024' }
        ]
    },
    江苏省: {
        summary:
            '江苏制造业、物流网络、城市群和科教资源密集，苏州、南京、无锡等地低空经济应用基础较强，适合发展低空物流、城市空中交通、文旅、工业巡检和安全管控。',
        dominantIndustries: ['先进制造', '智慧物流', '城市空中交通', '文旅融合', '工业巡检'],
        lowAltitudeScenarios: ['低空物流', '城市空中交通', '工业巡检', '文旅观光', '飞行保障', '安全管控'],
        demandSignals: [
            '制造业和城市群场景适合形成无人机装调、运营保障、飞行服务和物流配送岗位链条',
            '苏州等地低空经济方案强调应用场景、服务平台、飞行保障和安全管控'
        ],
        policyStrength: '强',
        policyFocus: ['低空经济高质量发展', '低空物流', '城市空中交通', '安全管控'],
        policyEvidence: [
            {
                title: '江苏省关于加快推动低空经济高质量发展的实施意见',
                point: '围绕低空制造、运营保障、应用场景和安全管理推动产业发展。',
                url: 'https://www.jiangsu.gov.cn/'
            }
        ],
        dataSources: [
            { title: '江苏省人民政府低空经济相关公开信息', publisher: '江苏省人民政府', url: 'https://www.jiangsu.gov.cn/' }
        ]
    },
    浙江省: {
        summary:
            '浙江数字经济、民营制造、山区海岛和物流体系发达，低空应用重点包括低空物流、海岛配送、城市治理、电力巡检、应急救援和文旅体验。',
        dominantIndustries: ['数字经济', '低空物流', '海岛配送', '智能制造', '文旅体验'],
        lowAltitudeScenarios: ['低空物流', '海岛配送', '电力巡检', '城市治理', '应急救援', '文旅观光'],
        demandSignals: [
            '数字经济和民营制造基础有利于低空平台、无人机应用服务和数据处理岗位形成',
            '山区海岛场景提升物流配送、应急保障和巡检作业人才需求'
        ],
        policyStrength: '较强',
        policyFocus: ['数字经济', '低空物流', '未来产业', '山区海岛应用'],
        policyEvidence: [{ title: '浙江省低空经济和未来产业相关公开部署', point: provincialPolicyNote, url: 'https://www.zj.gov.cn/' }],
        dataSources: [{ title: '浙江省人民政府公开政策信息', publisher: '浙江省人民政府', url: 'https://www.zj.gov.cn/' }]
    },
    安徽省: {
        summary:
            '安徽依托合肥科创、航空航天、新能源汽车和农业基础，低空应用可服务eVTOL与无人机制造、农林植保、电力巡检、应急救援和城市治理。',
        dominantIndustries: ['科技创新', '航空航天', '新能源汽车', '现代农业', '电力巡检'],
        lowAltitudeScenarios: ['无人机制造', '农林植保', '电力巡检', '应急救援', '城市治理', '低空物流'],
        demandSignals: [
            '合肥科创和先进制造基础支撑无人机研发、装调测试和系统集成岗位',
            '农业、电力和应急场景对飞行作业、载荷应用和数据处理人才有稳定需求'
        ],
        policyStrength: '较强',
        policyFocus: ['未来产业', '航空航天', '低空经济', '产教融合'],
        policyEvidence: [{ title: '安徽省低空经济、未来产业和航空航天相关公开部署', point: provincialPolicyNote, url: 'https://www.ah.gov.cn/' }],
        dataSources: [{ title: '安徽省人民政府公开政策信息', publisher: '安徽省人民政府', url: 'https://www.ah.gov.cn/' }]
    },
    福建省: {
        summary:
            '福建沿海、海岛、山地和林业资源并存，低空应用重点包括海岛物流、海洋渔业巡查、森林防火、地灾监测、应急救援和文旅观光。',
        dominantIndustries: ['海洋经济', '海岛物流', '林业生态', '应急救援', '文旅观光'],
        lowAltitudeScenarios: ['海岛配送', '海洋巡查', '森林防火', '地灾监测', '应急救援', '文旅观光'],
        demandSignals: [
            '海岸线和岛屿场景适合发展无人机配送、海事巡查和应急物资投送',
            '山地林区提升森林防火、地灾监测和应急通信岗位需求'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['海洋经济', '应急管理', '数字福建', '通用航空'],
        policyEvidence: [{ title: '福建省低空经济、海洋经济和通用航空相关公开部署', point: provincialPolicyNote, url: 'https://www.fujian.gov.cn/' }],
        dataSources: [{ title: '福建省人民政府公开政策信息', publisher: '福建省人民政府', url: 'https://www.fujian.gov.cn/' }]
    },
    江西省: {
        summary:
            '江西具备南昌航空产业、景德镇航空小镇、农业和林业生态场景，低空应用可服务航空制造、农林植保、森林防火、应急救援和文旅航拍。',
        dominantIndustries: ['航空产业', '现代农业', '林业生态', '应急救援', '文旅航拍'],
        lowAltitudeScenarios: ['航空制造', '农林植保', '森林防火', '应急救援', '测绘遥感', '文旅航拍'],
        demandSignals: [
            '航空产业基础支撑无人机装配、检测、维修和试飞服务岗位',
            '农业和林区场景提升植保作业、火情监测和遥感数据处理需求'
        ],
        policyStrength: '较强',
        policyFocus: ['航空产业', '通用航空', '现代农业', '生态保护'],
        policyEvidence: [{ title: '江西省航空产业和低空经济相关公开部署', point: provincialPolicyNote, url: 'https://www.jiangxi.gov.cn/' }],
        dataSources: [{ title: '江西省人民政府公开政策信息', publisher: '江西省人民政府', url: 'https://www.jiangxi.gov.cn/' }]
    },
    山东省: {
        summary:
            '山东制造业、农业、海洋经济和港口物流基础雄厚，低空应用重点包括农业植保、海洋监测、电力巡检、港口巡检、应急救援和低空物流。',
        dominantIndustries: ['先进制造', '现代农业', '海洋经济', '港口物流', '电力巡检'],
        lowAltitudeScenarios: ['农林植保', '海洋监测', '港口巡检', '电力巡检', '应急救援', '低空物流'],
        demandSignals: [
            '农业、海洋和港口场景同时存在，对飞行操控、巡检作业和数据处理人才需求多元',
            '济南、青岛、烟台、潍坊等地产业基础支撑无人机制造与应用服务协同发展'
        ],
        policyStrength: '较强',
        policyFocus: ['低空经济', '海洋强省', '现代农业', '先进制造'],
        policyEvidence: [{ title: '山东省低空经济、先进制造和现代农业相关公开部署', point: provincialPolicyNote, url: 'https://www.shandong.gov.cn/' }],
        dataSources: [{ title: '山东省人民政府公开政策信息', publisher: '山东省人民政府', url: 'https://www.shandong.gov.cn/' }]
    },
    河南省: {
        summary:
            '河南是农业大省和粮食生产大省，高标准农田、农林植保、水利防汛、农情监测和乡村物流等场景对无人机应用技术人才有持续需求。',
        dominantIndustries: ['现代农业', '粮食生产', '高标准农田', '水利防汛'],
        lowAltitudeScenarios: ['农林植保', '农情监测', '高标准农田巡查', '水利巡检', '防汛应急'],
        demandSignals: [
            '农业生产和粮食安全场景适合无人机植保、巡田和监测作业',
            '水利防汛和高标准农田建设需要低空巡查与数据采集能力'
        ],
        policyStrength: '较强',
        policyFocus: ['通用航空', '现代农业', '职业教育', '产教融合'],
        policyEvidence: [
            {
                title: '河南省通用航空产业发展规划（2019-2025）',
                point: '支持通用航空和无人机产业发展，鼓励职业院校开设相关专业'
            }
        ],
        dataSources: [{ title: '河南省人民政府公开政策信息', publisher: '河南省人民政府', url: 'https://www.henan.gov.cn/' }]
    },
    湖北省: {
        summary:
            '湖北依托武汉科教资源、光电子信息、汽车制造、长江水运和应急产业基础，低空应用可服务城市治理、物流配送、长江巡查、应急救援和园区巡检。',
        dominantIndustries: ['光电子信息', '汽车制造', '长江水运', '应急产业', '智慧城市'],
        lowAltitudeScenarios: ['城市治理', '长江巡查', '低空物流', '应急救援', '园区巡检', '电力巡检'],
        demandSignals: [
            '武汉科教和产业基础有利于低空平台、数据处理和无人机系统集成岗位形成',
            '长江水运、城市治理和应急场景推动无人机巡检与飞行服务人才需求'
        ],
        policyStrength: '较强',
        policyFocus: ['低空经济', '科教创新', '应急救援', '智慧城市'],
        policyEvidence: [{ title: '湖北省低空经济和科创产业相关公开部署', point: provincialPolicyNote, url: 'https://www.hubei.gov.cn/' }],
        dataSources: [{ title: '湖北省人民政府公开政策信息', publisher: '湖北省人民政府', url: 'https://www.hubei.gov.cn/' }]
    },
    湖南省: {
        summary:
            '湖南依托长沙、株洲航空装备和工程机械基础，叠加农业、山地林区和应急救援需求，低空应用聚焦航空制造、农林植保、电力巡检、森林防火和应急救援。',
        dominantIndustries: ['航空装备', '工程机械', '现代农业', '森林防火', '应急救援'],
        lowAltitudeScenarios: ['航空制造', '农林植保', '电力巡检', '森林防火', '应急救援', '测绘遥感'],
        demandSignals: [
            '株洲等航空产业基础支撑无人机装配、维护、测试和系统集成岗位',
            '山地林区和农业场景提升飞行作业、巡检巡护和应急处置人才需求'
        ],
        policyStrength: '较强',
        policyFocus: ['航空装备', '低空经济', '应急救援', '现代农业'],
        policyEvidence: [{ title: '湖南省低空经济和航空装备相关公开部署', point: provincialPolicyNote, url: 'https://www.hunan.gov.cn/' }],
        dataSources: [{ title: '湖南省人民政府公开政策信息', publisher: '湖南省人民政府', url: 'https://www.hunan.gov.cn/' }]
    },
    广东省: {
        summary:
            '广东具备全球领先的无人机产业基础、电子信息制造能力、海洋经济和快递物流场景，深圳、广州、珠海等地形成低空制造和应用服务集聚。',
        dominantIndustries: ['无人机制造', '电子信息', '低空物流', '海洋经济', '智慧巡检'],
        lowAltitudeScenarios: ['城市配送', '跨海物流', '医疗转运', '海岛运输', '电力巡检', '城市治理', '应急救援'],
        demandSignals: [
            '广东产业需求旺盛，岗位吸纳能力强，适合扩大高质量无人机应用与低空技术专业供给',
            '低空物流、跨海运输和海岛配送场景对飞行运营、维护保障和安全管控人才要求较高'
        ],
        policyStrength: '强',
        policyFocus: ['低空经济高质量发展', '低空制造', '低空物流', '应用场景规模化'],
        policyEvidence: [
            {
                title: '广东省推动低空经济高质量发展行动方案（2024—2026年）',
                point: '提出打造世界领先的低空经济产业高地，推动低空物流配送在城市、乡村、山区、海岛等场景落地。',
                url: 'https://www.gd.gov.cn/gkmlpt/content/4/4427/post_4427812.html'
            }
        ],
        dataSources: [
            { title: '广东省推动低空经济高质量发展行动方案（2024—2026年）', publisher: '广东省人民政府', url: 'https://www.gd.gov.cn/gkmlpt/content/4/4427/post_4427812.html', date: '2024' }
        ]
    },
    广西壮族自治区: {
        summary:
            '广西面向东盟、边境口岸、海港物流、糖料蔗农业和山地林区场景，低空应用可服务边境巡查、口岸物流、农林植保、森林防火、海岸巡查和应急救援。',
        dominantIndustries: ['面向东盟开放', '边境口岸', '海港物流', '糖料蔗农业', '森林防火'],
        lowAltitudeScenarios: ['边境巡查', '口岸物流', '农林植保', '森林防火', '海岸巡查', '应急救援'],
        demandSignals: [
            '边境、口岸和海港场景为无人机巡查、物流配送和安全管控提供需求',
            '糖料蔗农业和山地林区提升植保、遥感和森林防火岗位需求'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['西部陆海新通道', '边境治理', '现代农业', '通用航空'],
        policyEvidence: [{ title: '广西低空经济、通用航空和西部陆海新通道相关公开部署', point: provincialPolicyNote, url: 'https://www.gxzf.gov.cn/' }],
        dataSources: [{ title: '广西壮族自治区人民政府公开政策信息', publisher: '广西壮族自治区人民政府', url: 'https://www.gxzf.gov.cn/' }]
    },
    海南省: {
        summary:
            '海南自由贸易港、海岛旅游、海洋监管和应急保障场景突出，低空应用重点包括岛屿物流、海岸巡查、文旅观光、医疗救援、应急通信和生态监测。',
        dominantIndustries: ['自由贸易港', '海岛旅游', '海洋监管', '低空物流', '应急救援'],
        lowAltitudeScenarios: ['海岛物流', '海岸巡查', '文旅观光', '医疗转运', '应急通信', '生态监测'],
        demandSignals: [
            '岛屿型空间结构适合发展低空物流、应急转运和海岸巡查',
            '旅游和自由贸易港场景提升低空运营服务、安全保障和客户服务岗位需求'
        ],
        policyStrength: '较强',
        policyFocus: ['自由贸易港', '海洋经济', '低空物流', '文旅融合'],
        policyEvidence: [{ title: '海南自由贸易港和低空经济相关公开部署', point: provincialPolicyNote, url: 'https://www.hainan.gov.cn/' }],
        dataSources: [{ title: '海南省人民政府公开政策信息', publisher: '海南省人民政府', url: 'https://www.hainan.gov.cn/' }]
    },
    重庆市: {
        summary:
            '重庆是山地城市和西部制造业重镇，低空经济需求不只来自整机制造，也来自复杂地形下的城市治理、应急救援、森林防火、地灾巡查、交通巡检和物流配送等公共服务场景。',
        dominantIndustries: ['应急救援', '城市治理', '森林防火', '地灾监测', '交通巡检', '物流配送'],
        lowAltitudeScenarios: ['低空安全管控', '无人机应急巡查', '森林防火巡护', '地质灾害监测', '桥隧交通巡检', '水利巡查', '低空物流配送'],
        demandSignals: [
            '山地城市和丘陵山区场景对低空飞行安全、航线规划和应急处置能力要求更高',
            '公共安全、消防救援、地灾防治和城市治理场景需要无人机常态化巡检与快速响应',
            '成渝地区双城经济圈和西部陆海新通道建设提升低空物流、交通巡检和产业协同需求'
        ],
        policyStrength: '较强',
        policyFocus: ['低空空域管理改革', '低空经济高质量发展', '城市治理', '应急救援', '低空安全监管'],
        policyEvidence: [
            {
                title: '重庆市推动低空空域管理改革促进低空经济高质量发展行动方案（2024—2027年）',
                point: '围绕低空空域管理改革、低空基础设施、运行服务体系和产业生态建设推进低空经济发展。',
                url: 'https://www.cq.gov.cn/zwgk/zfxxgkml/szfwj/qtgw/202409/t20240926_13663171.html'
            }
        ],
        dataSources: [
            { title: '重庆市推动低空空域管理改革促进低空经济高质量发展行动方案（2024—2027年）', publisher: '重庆市人民政府', url: 'https://www.cq.gov.cn/zwgk/zfxxgkml/szfwj/qtgw/202409/t20240926_13663171.html', date: '2024' }
        ]
    },
    四川省: {
        summary:
            '四川依托成都航空航天、电子信息、山地丘陵和灾害应急场景，低空应用可服务航空制造、应急救援、地灾监测、电力巡检、低空物流和文旅观光。',
        dominantIndustries: ['航空航天', '电子信息', '应急救援', '地灾监测', '低空物流'],
        lowAltitudeScenarios: ['航空制造', '地灾监测', '应急救援', '电力巡检', '低空物流', '文旅观光', '森林防火'],
        demandSignals: [
            '成都航空航天和电子信息产业基础支撑无人机研发、装调、测试和运行服务岗位',
            '山地丘陵和灾害易发场景提升应急救援、地灾监测和通信保障人才需求'
        ],
        policyStrength: '较强',
        policyFocus: ['航空航天', '低空经济', '应急救援', '成渝协同'],
        policyEvidence: [{ title: '四川省低空经济、航空航天和应急管理相关公开部署', point: provincialPolicyNote, url: 'https://www.sc.gov.cn/' }],
        dataSources: [{ title: '四川省人民政府公开政策信息', publisher: '四川省人民政府', url: 'https://www.sc.gov.cn/' }]
    },
    贵州省: {
        summary:
            '贵州山地地形、桥隧交通、能源通道、大数据产业和文旅资源突出，低空应用重点包括地灾监测、交通巡检、电力通信巡检、应急救援和低空文旅。',
        dominantIndustries: ['山地交通', '大数据', '能源巡检', '地灾监测', '文旅体验'],
        lowAltitudeScenarios: ['地灾监测', '桥隧巡检', '电力巡检', '通信巡检', '应急救援', '低空文旅'],
        demandSignals: [
            '山地和桥隧场景需要无人机巡检、三维建模和风险识别能力',
            '大数据基础可支撑低空数据处理、遥感分析和智慧治理岗位'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['山地特色应用', '大数据', '应急管理', '文旅融合'],
        policyEvidence: [{ title: '贵州省低空经济、大数据和应急管理相关公开部署', point: provincialPolicyNote, url: 'https://www.guizhou.gov.cn/' }],
        dataSources: [{ title: '贵州省人民政府公开政策信息', publisher: '贵州省人民政府', url: 'https://www.guizhou.gov.cn/' }]
    },
    云南省: {
        summary:
            '云南边境、山区、林区、高原农业和文旅资源丰富，低空应用可服务边境巡查、森林防火、地灾监测、农林植保、应急救援和文旅航拍。',
        dominantIndustries: ['边境治理', '高原农业', '森林防火', '文旅经济', '应急救援'],
        lowAltitudeScenarios: ['边境巡查', '森林防火', '地灾监测', '农林植保', '应急救援', '文旅航拍'],
        demandSignals: [
            '边境线、山区和林区场景对长航时巡查、应急通信和火情监测人才需求突出',
            '高原农业和文旅场景推动植保、测绘、航拍和运营服务岗位增长'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['边境治理', '高原特色农业', '生态保护', '文旅融合'],
        policyEvidence: [{ title: '云南省低空经济、边境治理和高原特色农业相关公开部署', point: provincialPolicyNote, url: 'https://www.yn.gov.cn/' }],
        dataSources: [{ title: '云南省人民政府公开政策信息', publisher: '云南省人民政府', url: 'https://www.yn.gov.cn/' }]
    },
    西藏自治区: {
        summary:
            '西藏高原、边境、生态保护和交通补给场景特殊，低空应用适合服务高原应急救援、边境巡护、生态监测、道路巡检、医疗物资投送和通信保障。',
        dominantIndustries: ['高原应急', '边境巡护', '生态保护', '交通补给', '通信保障'],
        lowAltitudeScenarios: ['高原救援', '边境巡护', '生态监测', '道路巡检', '医疗投送', '应急通信'],
        demandSignals: [
            '高原环境对飞行安全、设备维护、应急处置和任务规划能力要求高',
            '边境、生态和交通补给场景适合培养高原低空运行保障人才'
        ],
        policyStrength: '中等',
        policyFocus: ['边境治理', '生态保护', '应急救援', '交通保障'],
        policyEvidence: [{ title: '西藏自治区低空应用、应急保障和生态保护相关公开部署', point: provincialPolicyNote, url: 'https://www.xizang.gov.cn/' }],
        dataSources: [{ title: '西藏自治区人民政府公开政策信息', publisher: '西藏自治区人民政府', url: 'https://www.xizang.gov.cn/' }]
    },
    陕西省: {
        summary:
            '陕西具备西安航空航天研发、西咸新区试飞测试、榆林无人驾驶航空试验和多地制造应用基础，呈现高端研发强、应用技能需求增长快的特点。',
        dominantIndustries: ['航空航天', '无人机研发', '试飞测试', '能源巡检', '技能培训'],
        lowAltitudeScenarios: ['试飞测试', '无人机培训', '能源巡检', '物流配送', '农林植保', '应急救援'],
        demandSignals: [
            '西安研发和榆林试验测试基础推动无人机装调、试飞、运维和能源巡检岗位增长',
            '省级职业技能培训和产教联合体建设强化无人机驾驶员、装调检修工等人才培养需求'
        ],
        policyStrength: '较强',
        policyFocus: ['低空经济', '职业技能培训', '产教融合', '试飞测试'],
        policyEvidence: [{ title: '陕西省低空经济技术应用市域产教联合体和职业技能培训相关部署', point: '围绕无人机驾驶员、无人机装调检修工等职业技能开展培训和产教融合。', url: 'https://www.shaanxi.gov.cn/' }],
        dataSources: [{ title: '陕西省人民政府公开政策信息', publisher: '陕西省人民政府', url: 'https://www.shaanxi.gov.cn/' }]
    },
    甘肃省: {
        summary:
            '甘肃具有河西走廊、能源基地、荒漠戈壁、农业和文旅资源，低空应用可服务新能源巡检、荒漠治理、农田监测、应急救援、交通巡查和丝路文旅。',
        dominantIndustries: ['新能源基地', '荒漠治理', '现代农业', '交通巡查', '丝路文旅'],
        lowAltitudeScenarios: ['风光电场巡检', '荒漠监测', '农田巡查', '交通巡检', '应急救援', '文旅航拍'],
        demandSignals: [
            '风光电基地和长距离交通廊道需要无人机巡检、设备维护和数据采集人才',
            '戈壁荒漠和农业场景推动遥感监测、植保作业和应急保障岗位需求'
        ],
        policyStrength: '中等',
        policyFocus: ['新能源', '通道经济', '生态治理', '文旅融合'],
        policyEvidence: [{ title: '甘肃省低空经济、新能源和通用航空相关公开部署', point: provincialPolicyNote, url: 'https://www.gansu.gov.cn/' }],
        dataSources: [{ title: '甘肃省人民政府公开政策信息', publisher: '甘肃省人民政府', url: 'https://www.gansu.gov.cn/' }]
    },
    青海省: {
        summary:
            '青海高原生态、新能源基地、牧区和交通补给场景突出，低空应用重点包括光伏风电巡检、生态监测、草原巡护、道路巡查、应急救援和医疗物资投送。',
        dominantIndustries: ['高原生态', '新能源基地', '草原牧区', '交通补给', '应急救援'],
        lowAltitudeScenarios: ['新能源巡检', '生态监测', '草原巡护', '道路巡查', '应急救援', '医疗投送'],
        demandSignals: [
            '高原和新能源基地场景需要无人机巡检、飞行安全和设备适应性维护能力',
            '生态保护和牧区交通补给推动低空巡护、应急和物流岗位需求'
        ],
        policyStrength: '中等',
        policyFocus: ['生态保护', '新能源', '高原应急', '牧区服务'],
        policyEvidence: [{ title: '青海省低空应用、新能源和生态保护相关公开部署', point: provincialPolicyNote, url: 'https://www.qinghai.gov.cn/' }],
        dataSources: [{ title: '青海省人民政府公开政策信息', publisher: '青海省人民政府', url: 'https://www.qinghai.gov.cn/' }]
    },
    宁夏回族自治区: {
        summary:
            '宁夏能源化工、葡萄酒产业、黄河灌区和现代农业基础明显，低空应用可服务能源巡检、农业植保、黄河巡查、生态治理、应急救援和园区安防。',
        dominantIndustries: ['能源化工', '现代农业', '黄河灌区', '生态治理', '园区安防'],
        lowAltitudeScenarios: ['能源巡检', '农林植保', '黄河巡查', '生态监测', '应急救援', '园区巡检'],
        demandSignals: [
            '能源化工园区和输电通道需要无人机安全巡检、隐患识别和运行维护人才',
            '黄河灌区和特色农业场景推动植保、遥感和水利巡查能力需求'
        ],
        policyStrength: '中等',
        policyFocus: ['能源安全', '现代农业', '黄河流域生态保护', '应急管理'],
        policyEvidence: [{ title: '宁夏低空应用、能源安全和现代农业相关公开部署', point: provincialPolicyNote, url: 'https://www.nx.gov.cn/' }],
        dataSources: [{ title: '宁夏回族自治区人民政府公开政策信息', publisher: '宁夏回族自治区人民政府', url: 'https://www.nx.gov.cn/' }]
    },
    新疆维吾尔自治区: {
        summary:
            '新疆棉花农业、能源矿产、边境口岸、长距离交通和林草防火场景突出，低空应用可服务农林植保、油气电力巡检、边境巡护、口岸物流、森林草原防火和应急救援。',
        dominantIndustries: ['棉花农业', '能源矿产', '边境口岸', '油气巡检', '森林草原防火'],
        lowAltitudeScenarios: ['农林植保', '油气管线巡检', '电力巡检', '边境巡护', '口岸物流', '森林草原防火', '应急救援'],
        demandSignals: [
            '大规模棉田和农业生产对植保无人机、遥感监测和作业运维人才需求突出',
            '油气管线、电力通道和边境口岸场景需要长距离巡检、安全管控和应急保障能力'
        ],
        policyStrength: '中等偏强',
        policyFocus: ['现代农业', '能源安全', '边境口岸', '通用航空', '林草防火'],
        policyEvidence: [{ title: '新疆低空经济、现代农业和能源巡检相关公开部署', point: provincialPolicyNote, url: 'https://www.xinjiang.gov.cn/' }],
        dataSources: [{ title: '新疆维吾尔自治区人民政府公开政策信息', publisher: '新疆维吾尔自治区人民政府', url: 'https://www.xinjiang.gov.cn/' }]
    }
};

export const majorDemandSupplements: Record<string, MajorDemandSupplement> = {
    全专业: {
        summary: '全专业口径覆盖低空经济相关本科、职本、高职和中职专业，能力结构横跨研发设计、装备制造、飞行操控、低空安全、测绘巡检、物流运营和行业应用服务。',
        relatedScenarios: ['无人机制造', '飞行操控', '农林植保', '测绘遥感', '电力巡检', '低空安全管控', '低空物流', '应急救援'],
        coreCapabilities: ['低空产业认知', '无人机基础应用', '任务规划', '设备运维', '数据采集处理', '安全合规', '场景化项目交付']
    },
    本科全部专业: {
        summary: '本科层次低空相关专业侧重工程研发、系统设计、安全治理和产业管理，适合支撑低空经济高端技术、管理规划和复合型岗位。',
        relatedScenarios: ['低空工程研发', '飞行器系统设计', '低空安全治理', '低空经济规划', '产业运营管理'],
        coreCapabilities: ['工程设计', '系统建模', '安全管理', '产业分析', '技术研发', '项目管理']
    },
    职本全部专业: {
        summary: '职业本科层次强调工程技术应用和现场复杂问题解决，适合对接低空飞行器工程、智联网、测绘和无人机系统应用等技术岗位。',
        relatedScenarios: ['装备工程应用', '低空智联网', '测绘遥感', '系统集成', '运维管理'],
        coreCapabilities: ['工程实施', '系统集成', '设备调试', '网络联调', '数据处理', '现场运维']
    },
    高职全部专业: {
        summary: '高职层次低空相关专业面向一线作业、设备维护、行业应用和项目交付，重点培养能直接参与无人机飞行、巡检、测绘、物流和安全服务的技术技能人才。',
        relatedScenarios: ['飞行作业', '装备维护', '农林植保', '测绘巡检', '低空物流', '低空安全服务'],
        coreCapabilities: ['飞行操控', '设备装调', '任务执行', '载荷应用', '现场安全', '客户项目交付']
    },
    中职全部专业: {
        summary: '中职层次主要面向无人机操控与维护基础岗位，适合培养飞行辅助、设备保养、简单故障处理和现场作业支持人才。',
        relatedScenarios: ['基础飞行训练', '设备维护', '农林植保辅助', '巡检辅助', '航拍辅助'],
        coreCapabilities: ['基础操控', '日常维护', '电池管理', '安全检查', '现场协作', '作业记录']
    },
    低空技术与工程: {
        summary: '低空技术与工程专业侧重低空飞行器、低空基础设施、运行服务体系和工程集成技术，适合支撑低空经济基础能力建设。',
        relatedScenarios: ['低空基础设施', '低空运行服务', '飞行器工程集成', '通导监反系统', '低空数字平台'],
        coreCapabilities: ['低空系统工程', '通导监反基础', '飞行器工程认知', '低空网络规划', '系统集成', '工程项目实施']
    },
    无人驾驶航空器系统工程: {
        summary: '无人驾驶航空器系统工程专业面向无人机系统研发、飞控导航、任务载荷、系统测试和工程验证等岗位。',
        relatedScenarios: ['无人机研发', '飞控测试', '导航控制', '系统集成', '试飞验证', '任务载荷开发'],
        coreCapabilities: ['飞行器系统设计', '飞控导航', '嵌入式基础', '系统测试', '试飞验证', '工程文档']
    },
    低空安全管理: {
        summary: '低空安全管理专业聚焦低空运行风险识别、空域协同、安全监管、应急处置和合规管理，适合对接低空运营监管和安全保障岗位。',
        relatedScenarios: ['低空运行监管', '飞行安全保障', '空域协同', '应急处置', '无人机反制', '城市低空治理'],
        coreCapabilities: ['安全风险评估', '法规合规', '运行监控', '空域协同', '应急预案', '事故复盘']
    },
    低空经济与管理: {
        summary: '低空经济与管理专业面向低空产业规划、运营管理、场景开发、企业经营和政策研究等复合型岗位。',
        relatedScenarios: ['低空产业规划', '低空物流运营', '文旅场景运营', '飞行服务管理', '园区招商', '项目投融资'],
        coreCapabilities: ['产业分析', '运营管理', '政策理解', '商业模式设计', '项目管理', '数据分析']
    },
    低空飞行器工程技术: {
        summary: '低空飞行器工程技术专业面向飞行器结构、动力、航电、总装调试和工程维护等技术岗位。',
        relatedScenarios: ['飞行器制造', '整机装调', '动力系统维护', '航电测试', '试飞保障', '维修保障'],
        coreCapabilities: ['结构装配', '动力系统调试', '航电联调', '整机检测', '故障排查', '维修工艺']
    },
    低空智联网工程: {
        summary: '低空智联网工程专业聚焦低空通信、感知、组网、数据平台和智能调度，适合支撑低空数字基础设施建设。',
        relatedScenarios: ['低空通信网络', '通感一体', '低空监管平台', '无人机集群', '智能调度', '数据中台'],
        coreCapabilities: ['网络通信', '物联感知', '平台联调', '数据接入', '智能调度', '系统运维']
    },
    无人机测绘技术: {
        summary: '无人机测绘技术专业面向航测数据采集、倾斜摄影、遥感解译、三维建模和地理信息服务等岗位。',
        relatedScenarios: ['工程测绘', '自然资源调查', '农情遥感', '地灾监测', '三维建模', '城市更新'],
        coreCapabilities: ['航线规划', '像控布设', '影像采集', '数据处理', '三维建模', 'GIS应用']
    },
    无人机系统应用技术: {
        summary: '无人机系统应用技术专业强调无人机系统部署、行业应用、载荷适配、数据采集和项目交付，适合复合型现场技术岗位。',
        relatedScenarios: ['行业巡检', '测绘遥感', '应急救援', '农林植保', '电力巡检', '系统运维'],
        coreCapabilities: ['系统部署', '任务规划', '载荷配置', '飞行作业', '数据整理', '现场交付']
    },
    低空安全与技术: {
        summary: '低空安全与技术专业更适合对接低空运行监管、飞行安全保障、无人机应急巡检、低空通信导航监视和作业风险处置等岗位方向。',
        relatedScenarios: ['低空安全管控', '应急救援', '消防巡查', '地灾监测', '交通巡检', '飞行运行保障'],
        coreCapabilities: ['低空飞行安全管理', '无人机运行监测', '空域与航线协同', '现场风险识别', '应急处置', '设备巡检维护']
    },
    无人机应用技术: {
        summary: '无人机应用技术专业面向飞行操控、行业作业、巡检服务、数据采集和设备维护等岗位，适配农林植保、测绘、电力巡检、应急救援等场景。',
        relatedScenarios: ['农林植保', '测绘遥感', '电力巡检', '应急救援', '物流配送'],
        coreCapabilities: ['飞行操控', '任务规划', '载荷应用', '数据采集', '设备维护', '安全作业']
    },
    低空飞行器装备技术: {
        summary: '低空飞行器装备技术专业面向低空飞行器装备生产、装调、检测、维修和售后技术服务岗位。',
        relatedScenarios: ['装备制造', '整机装调', '出厂检测', '维修服务', '试飞保障', '售后运维'],
        coreCapabilities: ['机械装配', '电气接线', '部件检测', '整机调试', '维修保养', '质量检查']
    },
    低空智联网技术: {
        summary: '低空智联网技术专业面向低空通信组网、无人机联网运行、感知设备部署、平台运维和数据接入等岗位。',
        relatedScenarios: ['低空通信', '通感一体', '无人机联网', '低空监管平台', '机库运维', '智慧巡检'],
        coreCapabilities: ['网络配置', '传感器接入', '平台运维', '通信测试', '设备联调', '数据监控']
    },
    低空物流技术与运营: {
        summary: '低空物流技术与运营专业面向无人机配送、航线运营、仓配协同、低空物流调度和末端服务管理等岗位。',
        relatedScenarios: ['城市配送', '乡村物流', '海岛配送', '医疗物资投送', '应急配送', '仓配协同'],
        coreCapabilities: ['物流调度', '航线规划', '飞行协同', '仓配管理', '客户服务', '运营安全']
    },
    无人机操控与维护: {
        summary: '无人机操控与维护专业面向基础飞行操控、设备维护保养、简单故障排查、外场作业支持和行业应用辅助岗位。',
        relatedScenarios: ['基础飞行作业', '农林植保辅助', '巡检辅助', '航拍辅助', '设备保养', '培训助教'],
        coreCapabilities: ['基础飞行操控', '起降检查', '电池管理', '设备保养', '简单故障排查', '飞行日志记录']
    }
};
