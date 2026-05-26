<template>
    <div class="talent-report-page">
        <aside class="report-sidebar" aria-label="报告生成与目录">
            <div class="completion">
                <div class="completion-ring" aria-hidden="true">
                    <svg viewBox="0 0 64 64" focusable="false">
                        <circle cx="32" cy="32" r="27" />
                        <path d="M21.5 32.3 28.8 39.5 43.4 24.7" />
                    </svg>
                </div>
                <div class="completion-text">生成完成</div>
            </div>

            <div class="tab-switch" role="tablist" aria-label="报告视图切换">
                <button
                    type="button"
                    role="tab"
                    :class="{ active: activePanel === 'basic' }"
                    :aria-selected="activePanel === 'basic'"
                    @click="activePanel = 'basic'"
                >
                    基本信息
                </button>
                <button
                    type="button"
                    role="tab"
                    :class="{ active: activePanel === 'outline' }"
                    :aria-selected="activePanel === 'outline'"
                    @click="activePanel = 'outline'"
                >
                    目录大纲
                </button>
            </div>

            <section v-if="activePanel === 'basic'" class="basic-info-panel" aria-label="报告基本信息">
                <div class="basic-info-card">
                    <div class="basic-info-title">无人机应用技术专业人才需求调研报告</div>
                    <dl class="basic-info-list">
                        <div v-for="item in basicInfoItems" :key="item.label">
                            <dt>{{ item.label }}</dt>
                            <dd>{{ item.value }}</dd>
                        </div>
                    </dl>
                </div>

                <div class="progress-card">
                    <div class="progress-head">
                        <span>生成进度</span>
                        <strong>100%</strong>
                    </div>
                    <div class="progress-track" aria-hidden="true">
                        <span></span>
                    </div>
                    <div class="progress-meta">内容已生成，可查看目录大纲或下载报告。</div>
                </div>
            </section>

            <nav v-else ref="navRef" class="catalog-nav" aria-label="报告目录">
                <button
                    v-for="item in catalogItems"
                    :key="item.id"
                    :ref="el => setCatalogButtonRef(item.id, el)"
                    type="button"
                    class="catalog-item"
                    :class="[`level-${item.level}`, { active: activeId === item.id }]"
                    @click="scrollToSection(item.id)"
                >
                    <span v-if="item.hasChildren" class="catalog-caret" aria-hidden="true"></span>
                    <span v-else class="catalog-caret placeholder" aria-hidden="true"></span>
                    <span class="catalog-text">{{ item.label }}</span>
                    <span class="catalog-status" aria-hidden="true">
                        <svg viewBox="0 0 16 16" focusable="false">
                            <circle cx="8" cy="8" r="7" />
                            <path d="m4.8 8.1 2 2 4.4-4.5" />
                        </svg>
                    </span>
                </button>
            </nav>

            <button class="download-button" type="button">
                <span aria-hidden="true">↓</span>
                下载报告
            </button>

            <div class="floating-tools" aria-hidden="true">
                <span>⌘</span>
                <span>↺</span>
            </div>
        </aside>

        <main ref="mainRef" class="report-main">
            <header class="report-topbar">
                <h1>无人机应用技术专业人才需求调研报告</h1>
            </header>

            <article class="report-article">
                <section
                    v-for="chapter in reportSections"
                    :id="chapter.id"
                    :key="chapter.id"
                    class="report-section section-level-1"
                    data-report-section
                >
                    <h2>{{ chapter.title }}</h2>

                    <section
                        v-for="section in chapter.children"
                        :id="section.id"
                        :key="section.id"
                        class="report-section section-level-2"
                        data-report-section
                    >
                        <h3>{{ section.title }}</h3>
                        <p v-for="paragraph in section.paragraphs" :key="paragraph" class="report-paragraph">
                            {{ paragraph }}
                        </p>
                        <div v-for="table in section.policyTables" :key="table.title" class="policy-layout-block">
                            <h4>{{ table.title }}</h4>
                            <p
                                v-for="row in sortedPolicyRows(table.rows)"
                                :key="`${table.title}-${row.publishDate}-${row.title}`"
                                class="policy-paragraph"
                            >
                                <span>{{ normalizePolicyDate(row.publishDate) }}，{{ normalizePolicyTitle(row.title) }}</span>
                                <a
                                    v-for="link in getPolicyLinks(row)"
                                    :key="`${row.title}-${link.url}`"
                                    :href="link.url"
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    :aria-label="buildPolicyLinkLabel(row, link)"
                                    :title="buildPolicyLinkLabel(row, link)"
                                    class="policy-link-bubble"
                                ></a>
                                <span>指出，{{ formatPolicyContent(row.content).body }}</span>
                            </p>
                            <p class="policy-paragraph">
                                {{ buildPolicySummary(table.title) }}
                            </p>
                        </div>

                        <section
                            v-for="topic in section.children"
                            :id="topic.id"
                            :key="topic.id"
                            class="report-section section-level-3"
                            data-report-section
                        >
                            <div class="topic-heading-row">
                                <h4>{{ topic.title }}</h4>
                                <button
                                    v-if="topic.id === 'macro-background'"
                                    type="button"
                                    class="rerun-policy-button"
                                    :disabled="livePolicyLoading"
                                    @click="runPolicyWorkflow"
                                >
                                    {{ livePolicyLoading ? '工作流运行中' : '重跑工作流' }}
                                </button>
                            </div>
                            <div v-if="topic.id === 'macro-background' && workflowSteps.length" class="workflow-status">
                                <div
                                    v-for="step in workflowSteps"
                                    :key="step.key"
                                    class="workflow-step"
                                    :class="step.status"
                                >
                                    <span class="workflow-dot" aria-hidden="true"></span>
                                    <span>{{ step.label }}</span>
                                    <small>{{ step.message }}</small>
                                </div>
                            </div>
                            <p v-for="paragraph in topic.paragraphs" :key="paragraph" class="report-paragraph">
                                {{ paragraph }}
                            </p>

                            <div v-if="topic.id === 'demand-gap'" class="regional-industry-map-inline">
                                <div class="regional-industry-map-status">
                                    <span v-if="talentDemandMapLoading">正在实时查询人才需求数据...</span>
                                    <span v-else-if="talentDemandMapError">实时查询失败：{{ talentDemandMapError }}</span>
                                    <span v-else-if="talentDemandMapData">
                                        数据来源：{{ talentDemandMapData.source.database }} · {{ talentDemandMapData.source.table }}，岗位总量
                                        {{ talentDemandMapData.total.toLocaleString('zh-CN') }} 个，更新时间 {{ talentDemandMapData.generatedAt }}
                                    </span>
                                </div>
                                <div
                                    class="regional-map-host talent-demand-map-host"
                                    data-talent-demand-map-host
                                    aria-label="人才需求总量中国SVG地图"
                                ></div>
                            </div>

                            <section
                                v-if="topic.id === 'demand-gap'"
                                class="talent-rank-panel"
                                aria-labelledby="talent-rank-title-proto"
                            >
                                <header class="talent-rank-head">
                                    <div>
                                        <span class="talent-rank-kicker">岗位对比</span>
                                        <h5 id="talent-rank-title-proto">岗位需求量对比表</h5>
                                    </div>
                                    <span class="talent-rank-scope">{{ talentRankScopeLabel }}</span>
                                </header>

                                <div class="talent-rank-filters" aria-label="岗位需求对比区域筛选">
                                    <label>
                                        <span>省份</span>
                                        <select v-model="talentRankProvince" :disabled="talentRankOptionsLoading" @change="handleTalentRankProvinceChange">
                                            <option v-for="province in talentRankProvinceOptions" :key="province" :value="province">
                                                {{ province }}
                                            </option>
                                        </select>
                                    </label>
                                    <label>
                                        <span>城市</span>
                                        <select v-model="talentRankCity" :disabled="!talentRankProvince || talentRankOptionsLoading" @change="handleTalentRankCityChange">
                                            <option value="">整省汇总</option>
                                            <option v-for="city in talentRankCityOptions" :key="city" :value="city">
                                                {{ city }}
                                            </option>
                                        </select>
                                    </label>
                                </div>

                                <div class="talent-rank-meta">
                                    <span v-if="talentRankLoading">正在查询岗位需求排名...</span>
                                    <span v-else-if="talentRankError">接口暂不可用，已使用原型 mock 数据：{{ talentRankError }}</span>
                                    <span v-else>数据更新时间 {{ talentRankData?.generatedAt || '—' }}</span>
                                </div>

                                <div class="talent-rank-table-wrap">
                                    <table class="talent-rank-table">
                                        <thead>
                                            <tr>
                                                <th rowspan="2">岗位名称</th>
                                                <th colspan="2">全国</th>
                                                <th colspan="2">院校所在区域</th>
                                            </tr>
                                            <tr>
                                                <th>需求量</th>
                                                <th>排序</th>
                                                <th>需求量</th>
                                                <th>排序</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="row in talentRankRows" :key="row.title">
                                                <td>{{ row.title }}</td>
                                                <td>{{ formatDemandCount(row.nationalCount) }}</td>
                                                <td>{{ formatDemandRank(row.nationalRank) }}</td>
                                                <td>{{ formatDemandCount(row.regionalCount) }}</td>
                                                <td>{{ formatDemandRank(row.regionalRank) }}</td>
                                            </tr>
                                            <tr class="talent-rank-add-row">
                                                <td colspan="5">
                                                    <button type="button" class="talent-rank-add-button" @click="toggleTalentRankPicker">
                                                        +
                                                    </button>
                                                    <div v-if="talentRankPickerOpen" class="talent-rank-picker">
                                                        <button
                                                            v-for="title in availableTalentRankOtherTitles"
                                                            :key="title.title"
                                                            type="button"
                                                            @click="addTalentRankTitle(title.title)"
                                                        >
                                                            <span>{{ title.title }}</span>
                                                            <small>全国第 {{ title.nationalRank }} 位 / {{ formatDemandCount(title.nationalCount) }}</small>
                                                        </button>
                                                        <span v-if="!availableTalentRankOtherTitles.length" class="talent-rank-picker-empty">
                                                            暂无可添加岗位
                                                        </span>
                                                    </div>
                                                </td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </section>

                            <section
                                v-if="topic.id === 'regional-cluster-project'"
                                class="region-projects-panel"
                                aria-labelledby="region-projects-title-proto"
                            >
                                <header class="region-projects-head">
                                    <div>
                                        <span class="region-projects-kicker">区域筛选</span>
                                        <h5 id="region-projects-title-proto">重点投融资项目库</h5>
                                    </div>
                                    <button type="button" class="region-projects-clear" @click="clearRegionProjectFilters">
                                        清除筛选
                                    </button>
                                </header>

                                <div class="region-projects-filters" aria-label="省市区三级联动筛选">
                                    <label>
                                        <span>省份</span>
                                        <select v-model="selectedProvince" :disabled="regionOptionsLoading" @change="handleProvinceChange">
                                            <option value="">全部省份</option>
                                            <option v-for="province in provinceOptions" :key="province" :value="province">
                                                {{ province }}
                                            </option>
                                        </select>
                                    </label>
                                    <label>
                                        <span>城市</span>
                                        <select v-model="selectedCity" :disabled="!selectedProvince || regionOptionsLoading" @change="handleCityChange">
                                            <option value="">全部</option>
                                            <option v-for="city in cityOptions" :key="city" :value="city">
                                                {{ city }}
                                            </option>
                                        </select>
                                    </label>
                                    <label>
                                        <span>区县</span>
                                        <select v-model="selectedDistrict" :disabled="!selectedCity || regionOptionsLoading" @change="handleDistrictChange">
                                            <option value="">全部</option>
                                            <option v-for="district in districtOptions" :key="district" :value="district">
                                                {{ district }}
                                            </option>
                                        </select>
                                    </label>
                                </div>

                                <div class="region-projects-status">
                                    <strong>当前结果: {{ regionProjectScopeLabel }}</strong>
                                    <span>按投资规模降序，未披露项目排末尾</span>
                                </div>

                                <div v-if="regionProjectsLoading" class="region-projects-message">正在查询...</div>
                                <div v-else-if="regionProjectsError" class="region-projects-message is-error">
                                    查询失败:{{ regionProjectsError }}；已自动降级到静态数据。
                                </div>

                                <div v-if="!regionProjectsLoading && !displayedRegionProjects.length" class="region-projects-message">
                                    该区域暂无项目数据
                                </div>

                                <div v-else class="region-projects-table-wrap">
                                    <table class="region-projects-table">
                                        <thead>
                                            <tr>
                                                <th>序号</th>
                                                <th>企业名称</th>
                                                <th>所在地</th>
                                                <th>投资金额</th>
                                                <th>投资方</th>
                                                <th>年份</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="(project, index) in displayedRegionProjects" :key="`${project.enterName}-${project.tradeDate}-${index}`">
                                                <td>{{ index + 1 }}</td>
                                                <td>
                                                    <strong>{{ project.enterName || '未披露企业' }}</strong>
                                                    <small v-if="project.busScope">{{ project.busScope }}</small>
                                                </td>
                                                <td>
                                                    {{ project.location || '—' }}
                                                    <small v-if="project.detAddr">{{ project.detAddr }}</small>
                                                </td>
                                                <td>
                                                    <span class="region-projects-amount" :class="`tier-${project.invAmountTier || '未披露'}`">
                                                        {{ formatRegionProjectAmount(project) }}
                                                    </span>
                                                </td>
                                                <td>{{ project.investors || '—' }}</td>
                                                <td>{{ project.year || formatProjectYear(project.tradeDate) }}</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>

                                <p class="region-projects-note">
                                    注:模糊金额(数千万/上亿)和未披露的项目排在精确金额项目之后。数据来源:锐思企业投融资数据库 lengjing.resset_lecoinvfina,共 4713 条。
                                </p>
                            </section>
                            <div v-for="table in topic.policyTables" :key="table.title" class="policy-layout-block">
                                <h5>{{ table.title }}</h5>
                                <p
                                    v-for="row in sortedPolicyRows(table.rows)"
                                    :key="`${table.title}-${row.publishDate}-${row.title}`"
                                    class="policy-paragraph"
                                >
                                    <span>{{ normalizePolicyDate(row.publishDate) }}，{{ normalizePolicyTitle(row.title) }}</span>
                                    <a
                                        v-for="link in getPolicyLinks(row)"
                                        :key="`${row.title}-${link.url}`"
                                        :href="link.url"
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        :aria-label="buildPolicyLinkLabel(row, link)"
                                        :title="buildPolicyLinkLabel(row, link)"
                                        class="policy-link-bubble"
                                    ></a>
                                    <span>指出，{{ formatPolicyContent(row.content).body }}</span>
                                </p>
                                <p class="policy-paragraph">
                                    {{ buildPolicySummary(table.title) }}
                                </p>
                            </div>

                            <figure
                                v-if="topic.id === 'industry-chain-analysis'"
                                class="industry-chain-figure"
                                aria-labelledby="industry-chain-figure-title-proto"
                            >
                                <h5 id="industry-chain-figure-title-proto">图表2:无人机产业链</h5>
                                <div class="industry-chain-figure-canvas" role="img" aria-label="无人机产业链由上游、中游、下游应用和地面系统组成">
                                    <div class="industry-chain-flow">
                                        <template v-for="(stage, stageIndex) in industryChainFigureStages" :key="stage.key">
                                            <section class="industry-chain-stage" :class="`industry-chain-stage--${stage.key}`">
                                                <header>{{ stage.title }}</header>
                                                <div class="industry-chain-stage-body">
                                                    <article v-for="card in stage.cards" :key="`${stage.key}-${card.title}`" class="industry-chain-card">
                                                        <h6>{{ card.title }}</h6>
                                                        <div v-if="card.groups?.length" class="industry-chain-card-groups">
                                                            <div v-for="(group, gi) in card.groups" :key="`${card.title}-${group.title || gi}`" class="industry-chain-group">
                                                                <strong v-if="group.title">{{ group.title }}</strong>
                                                                <div v-if="group.items?.length" class="industry-chain-leaves">
                                                                    <span v-for="item in group.items" :key="`${group.title || gi}-${typeof item === 'string' ? item : item.name}`">
                                                                        <span class="industry-chain-leaf-name">{{ typeof item === 'string' ? item : item.name }}</span>
                                                                        <small v-if="typeof item !== 'string' && item.count">{{ item.count }}</small>
                                                                    </span>
                                                                </div>
                                                            </div>
                                                        </div>
                                                    </article>
                                                </div>
                                            </section>
                                            <div v-if="stageIndex < industryChainFigureStages.length - 1" class="industry-chain-stage-arrow" aria-hidden="true">
                                                ▶
                                            </div>
                                        </template>
                                    </div>
                                    <div class="industry-chain-ground">
                                        <div class="industry-chain-ground-panel">
                                            <strong>地面系统</strong>
                                            <div class="industry-chain-ground-items">
                                                <span v-for="item in industryChainGroundSystemItems" :key="item">{{ item }}</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                <figcaption>资料来源:行业公开资料整理(前瞻产业研究院、中商产业研究院、中国信通院等);企业数量来自锐思数据库(本地导入 lengjing.resset_lecocompinduinfo,经营范围关键词匹配,采集时间 2026-05-17)</figcaption>
                            </figure>

                            <section
                                v-for="subtopic in topic.children"
                                :id="subtopic.id"
                                :key="subtopic.id"
                                class="report-section section-level-4"
                                data-report-section
                            >
                                <h5>{{ subtopic.title }}</h5>
                                <p v-for="paragraph in subtopic.paragraphs" :key="paragraph" class="report-paragraph">
                                    {{ paragraph }}
                                </p>
                            </section>
                        </section>
                    </section>
                </section>
            </article>
        </main>
    </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { getPolicyContentBaseUrl, getTalentDemandMapEndpoint } from '@/talent-demand-report/policyContentApi';
import nationalRegionTop20 from '../../../../../generated/region_projects/national_top10.json';
import regionProvinceOptions from '../../../../../generated/region_projects/province_options.json';
import chinaProvincesGeo from '../assets/china-provinces.geojson?raw';
import {
    generatedBasicInfoItems,
    generatedMacroBackgroundParagraphs,
    generatedMacroBackgroundPolicyTables,
    generatedReportSections
} from '../generated_report_content';

interface PolicyRow {
    publishDate: string;
    title: string;
    content: string;
    urls?: string[];
}

interface PolicyTable {
    title: string;
    rows: PolicyRow[];
}

interface ReportNode {
    id: string;
    title: string;
    level: number;
    paragraphs?: string[];
    policyTables?: PolicyTable[];
    children: ReportNode[];
}

interface CatalogItem {
    id: string;
    label: string;
    level: number;
    hasChildren: boolean;
}

interface WorkflowStep {
    key: 'generate' | 'clean' | 'layout' | 'present';
    label: string;
    status: 'idle' | 'queued' | 'running' | 'done' | 'error';
    message: string;
}

interface IndustryChainFigureLeaf {
    name: string;
    count?: string;
}

interface IndustryChainFigureGroup {
    title: string;
    items?: Array<string | IndustryChainFigureLeaf>;
}

interface IndustryChainFigureCard {
    title: string;
    groups?: IndustryChainFigureGroup[];
}

interface IndustryChainFigureStage {
    key: string;
    title: string;
    cards: IndustryChainFigureCard[];
}

type RegionProjectTier = '精确' | '模糊' | '未披露';

interface RegionProjectItem {
    enterName: string;
    location: string;
    detAddr: string;
    invAmount_raw: string;
    invAmount_normalized_yuan: number | null;
    invAmountTier: RegionProjectTier;
    investors: string;
    year: number | string;
    tradeDate: string;
    busScope: string;
    compProf: string;
}

interface TalentDemandRankItem {
    title: string;
    count: number;
    rank: number;
}

interface TalentDemandOtherTitle {
    title: string;
    nationalCount: number;
    nationalRank: number;
}

interface TalentDemandRankData {
    generatedAt: string;
    scope: {
        province: string;
        city: string | null;
    };
    national: TalentDemandRankItem[];
    regional: TalentDemandRankItem[];
    otherTitles: TalentDemandOtherTitle[];
}

interface TalentDemandRankRow {
    title: string;
    nationalCount: number | null;
    nationalRank: number | null;
    regionalCount: number | null;
    regionalRank: number | null;
}

interface TalentDemandMapTopTitle {
    title: string;
    count: number;
    percent: number;
}

interface TalentDemandMapProvince {
    province: string;
    count: number;
    percent: number;
    topTitles: TalentDemandMapTopTitle[];
}

interface TalentDemandMapSource {
    database: string;
    table: string;
    filter: string;
    provinceRule: string;
}

interface TalentDemandMapData {
    generatedAt: string;
    total: number;
    source: TalentDemandMapSource;
    provinces: TalentDemandMapProvince[];
}

interface TalentDemandMapResponse {
    ok: boolean;
    data?: TalentDemandMapData;
    error?: string;
}

interface GeoBounds {
    minLng: number;
    maxLng: number;
    minLat: number;
    maxLat: number;
}

interface GeoGeometry {
    type: string;
    coordinates: unknown;
}

interface GeoFeature {
    properties?: {
        name?: string;
        level?: string;
    };
    geometry?: GeoGeometry;
}

interface GeoCollection {
    features?: GeoFeature[];
}

type Projector = (lng: number, lat: number) => [number, number];

const mainRef = ref<HTMLElement | null>(null);
const navRef = ref<HTMLElement | null>(null);
const activeId = ref('survey-overview');
const activePanel = ref<'basic' | 'outline'>('outline');
const catalogButtonRefs = new Map<string, HTMLElement>();
const liveMacroParagraphs = ref<string[]>([]);
const liveMacroPolicyTables = ref<PolicyTable[]>([]);
const livePolicyLoading = ref(false);
const livePolicyError = ref('');
const surveyPurposeParagraphs = ref<string[]>([
    '本次调研的核心目的在于，立足全国无人机产业快速发展的宏观背景，系统摸清陕西省无人机产业链相关企业的用人需求总量、人才缺口规模、紧缺岗位结构以及不同企业性质与规模下的需求差异，同时全面了解省内本科、高职、中职等各层次院校无人机相关专业的布局设置、招生培养规模、课程体系与实训条件、毕业生就业去向等人才供给现状。在此基础上，将产业需求侧与院校供给侧进行精准对标与交叉比对，重点识别人才供需在数量、层次、技能及地域等维度上存在的错位与缺口，深入分析产生供需脱节的关键原因，如课程内容滞后于技术发展、实训装备与企业生产实际脱节、产教融合深度不足等核心矛盾，从而为政府相关部门制定产业人才政策、院校优化专业布局与课程体系、企业完善人力资源规划提供客观、量化的数据支撑和决策参考，最终推动陕西省无人机产业与专业人才培养的深度融合与高质量发展。'
]);
const surveyPurposeLoading = ref(false);
const surveyPurposeError = ref('');
const workflowSteps = ref<WorkflowStep[]>([]);
const provinceOptions = ref<string[]>([]);
const cityOptions = ref<string[]>([]);
const districtOptions = ref<string[]>([]);
const selectedProvince = ref('');
const selectedCity = ref('');
const selectedDistrict = ref('');
const regionProjects = ref<RegionProjectItem[]>([]);
const regionProjectsLoading = ref(false);
const regionOptionsLoading = ref(false);
const regionProjectsError = ref('');
const talentDemandMapData = ref<TalentDemandMapData | null>(createTalentDemandFallbackData());
const talentDemandMapLoading = ref(false);
const talentDemandMapError = ref('');
const talentRankProvinceOptions = ref<string[]>([]);
const talentRankCityOptions = ref<string[]>([]);
const talentRankProvince = ref('陕西省');
const talentRankCity = ref('');
const talentRankData = ref<TalentDemandRankData | null>(null);
const talentRankLoading = ref(false);
const talentRankOptionsLoading = ref(false);
const talentRankError = ref('');
const talentRankExtraTitles = ref<string[]>([]);
const talentRankPickerOpen = ref(false);
let regionProjectRequestId = 0;
let talentRankRequestId = 0;
let regionalMapTooltipEl: HTMLDivElement | null = null;
let regionalMapTooltipMoveHandler: ((event: MouseEvent) => void) | null = null;
let regionalMapLastTooltipHtml = '';
let regionalMapExpandedTooltipHtml = '';
let regionalMapTooltipExpandTimer: number | null = null;
let regionalMapTooltipAnchor: { x: number; y: number } | null = null;
let regionalMapActiveHoverPath: SVGPathElement | null = null;

const regionalMapViewBoxWidth = 620;
const regionalMapViewBoxHeight = 430;
const regionalMapVerticalStretch = 1.18;
const embeddedProvinceGeoJsonText = chinaProvincesGeo;

const fallbackProvinceOptions = ['陕西省', '广东省', '北京市', '上海市', '江苏省', '浙江省', '四川省'];
const staticProvinceOptions = normalizeRegionApiItems<string>(regionProvinceOptions);
const staticNationalRegionProjects = normalizeRegionApiItems<RegionProjectItem>(nationalRegionTop20).map(normalizeRegionProject);

const fallbackTalentDemandRank: TalentDemandRankData = {
    generatedAt: '2026-05-21 10:00:00',
    scope: { province: '陕西省', city: null },
    national: [
        { title: '无人机飞手', count: 18642, rank: 1 },
        { title: '无人机应用工程师', count: 14318, rank: 2 },
        { title: '航测数据处理员', count: 11876, rank: 3 },
        { title: '无人机装调检修工', count: 10522, rank: 4 },
        { title: '低空运维工程师', count: 9284, rank: 5 },
        { title: '植保无人机操作员', count: 8461, rank: 6 },
        { title: '巡检作业员', count: 7915, rank: 7 },
        { title: '无人机研发助理', count: 7350, rank: 8 }
    ],
    regional: [
        { title: '无人机飞手', count: 642, rank: 2 },
        { title: '无人机应用工程师', count: 586, rank: 3 },
        { title: '航测数据处理员', count: 714, rank: 1 },
        { title: '无人机装调检修工', count: 463, rank: 4 },
        { title: '低空运维工程师', count: 318, rank: 7 },
        { title: '植保无人机操作员', count: 391, rank: 5 },
        { title: '巡检作业员', count: 352, rank: 6 },
        { title: '无人机研发助理', count: 204, rank: 11 }
    ],
    otherTitles: [
        { title: '低空调度员', nationalCount: 6812, nationalRank: 9 },
        { title: '无人机销售顾问', nationalCount: 6538, nationalRank: 10 },
        { title: '飞控测试员', nationalCount: 5976, nationalRank: 11 },
        { title: '无人机培训讲师', nationalCount: 5428, nationalRank: 12 },
        { title: '空域申报专员', nationalCount: 4890, nationalRank: 13 },
        { title: '载荷设备维护员', nationalCount: 4316, nationalRank: 14 }
    ]
};

const fallbackRegionProjects: RegionProjectItem[] = [
    {
        enterName: '西安航天宏图信息技术有限公司',
        location: '陕西省-西安市-长安区',
        detAddr: '西安市长安区航天基地',
        invAmount_raw: '1亿元',
        invAmount_normalized_yuan: 100000000,
        invAmountTier: '精确',
        investors: '产业基金、地方国资',
        year: 2025,
        tradeDate: '2025-09-18',
        busScope: '无人机遥感、低空数据服务',
        compProf: '聚焦无人机遥感数据采集与行业应用。'
    },
    {
        enterName: '陕西低空智能装备科技有限公司',
        location: '陕西省-西安市-未央区',
        detAddr: '西安市未央区',
        invAmount_raw: '5000万元',
        invAmount_normalized_yuan: 50000000,
        invAmountTier: '精确',
        investors: '西安创投、航空产业资本',
        year: 2025,
        tradeDate: '2025-07-12',
        busScope: '无人机整机制造、飞控系统集成',
        compProf: '面向低空巡检和应急救援装备。'
    },
    {
        enterName: '深圳低空运营服务有限公司',
        location: '广东省-深圳市-南山区',
        detAddr: '深圳市南山区科技园',
        invAmount_raw: '数千万元',
        invAmount_normalized_yuan: null,
        invAmountTier: '模糊',
        investors: '湾区低空基金',
        year: 2024,
        tradeDate: '2024-11-03',
        busScope: '城市低空运营、物流配送',
        compProf: '提供城市级低空运行服务。'
    },
    {
        enterName: '北京天枢无人系统科技有限公司',
        location: '北京市-北京市-海淀区',
        detAddr: '北京市海淀区',
        invAmount_raw: '未披露',
        invAmount_normalized_yuan: null,
        invAmountTier: '未披露',
        investors: '战略投资方',
        year: 2024,
        tradeDate: '2024-06-21',
        busScope: '无人机算法、指挥调度平台',
        compProf: '建设无人系统智能调度能力。'
    }
];
const industryChainFigureStages: IndustryChainFigureStage[] = [
    {
        key: 'upstream',
        title: '上游',
        cards: [
            {
                title: '关键原材料',
                groups: [
                    { title: '金属原材料', items: [{ name: '钢材', count: '2,437 家' }, { name: '镁铝合金', count: '13 家' }, { name: '铝合金', count: '340 家' }] },
                    { title: '复合材料', items: [{ name: '树脂基', count: '3,128 家' }, { name: '陶瓷基', count: '11,780 家' }, { name: '金属基', count: '24,927 家' }, { name: '碳纤维', count: '1,633 家' }, { name: '玻璃纤维', count: '3,314 家' }] }
                ]
            }
        ]
    },
    {
        key: 'midstream',
        title: '中游',
        cards: [
            {
                title: '无人机组件制造',
                groups: [
                    { title: '飞行平台系统', items: ['飞控系统', '主控芯片', '陀螺仪等', '导航系统', '通信系统', '电气系统'] },
                    { title: '动力系统', items: ['电池', '电机', '电调', '螺旋桨', '减速器', '电源管理'] },
                    { title: '任务载荷系统', items: ['光电吊舱', '红外热像仪', '雷达', '多光谱相机', '图传系统', '云台'] },
                    { title: '机体结构件', items: ['机身', '机翼', '尾翼', '起落架', '机臂', '蒙皮'] }
                ]
            },
            {
                title: '无人机整机',
                groups: [
                    { title: '军用无人机', items: ['军用无人机'] },
                    { title: '民用无人机', items: ['消费无人机', '工业无人机'] }
                ]
            }
        ]
    },
    {
        key: 'downstream',
        title: '下游 — 应用',
        cards: [
            { title: '军用侦察' },
            { title: '军用攻击' },
            { title: '航空拍摄' },
            { title: '灯光表演' },
            { title: '农林植保' },
            { title: '灾难救援' },
            { title: '物流运输' },
            { title: '电力巡检' }
        ]
    }
];
const industryChainGroundSystemItems = ['辅助设备', '遥控检测', '监控系统', '数据处理系统', '起降系统', '发射箱、回收伞、助推器、阻拦网等'];

const placeholder =
    '本节围绕无人机产业人才需求、岗位能力结构、院校专业建设和区域发展情况展开分析，为后续课程体系、实训条件与人才培养方案优化提供依据。';

const macroBackgroundParagraphs = computed(() => {
    if (livePolicyLoading.value) return ['正在联网检索最新政策并进行死链清洗，请稍候。'];
    if (liveMacroParagraphs.value.length) return liveMacroParagraphs.value;
    if (generatedMacroBackgroundParagraphs.length) return generatedMacroBackgroundParagraphs;
    return [];
});

const macroBackgroundPolicyTables = computed(() => {
    if (liveMacroPolicyTables.value.length) return liveMacroPolicyTables.value;
    return generatedMacroBackgroundPolicyTables;
});

const surveyPurposeDisplayParagraphs = computed(() => {
    if (surveyPurposeLoading.value) return ['正在生成调研目的，请稍候。'];
    if (surveyPurposeError.value) return [`调研目的生成失败：${surveyPurposeError.value}`];
    return surveyPurposeParagraphs.value;
});

function applySurveyPurpose(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const children = node.children.length ? applySurveyPurpose(node.children) : [];
        if (node.id !== 'survey-purpose') return { ...node, children };

        return {
            ...node,
            paragraphs: surveyPurposeDisplayParagraphs.value,
            children
        };
    });
}

const fallbackReportSections = computed<ReportNode[]>(() => [
    {
        id: 'survey-overview',
        title: '一、调研概况',
        level: 1,
        children: [
            {
                id: 'survey-background-purpose',
                title: '（一）调研背景与目的',
                level: 2,
                paragraphs: [],
                children: [
                    {
                        id: 'macro-background',
                        title: '1.宏观背景',
                        level: 3,
                        paragraphs: macroBackgroundParagraphs.value,
                        policyTables: macroBackgroundPolicyTables.value,
                        children: []
                    },
                    {
                        id: 'regional-background',
                        title: '2.区域背景',
                        level: 3,
                        paragraphs: [
                            '简述本地区低空经济发展规划等核心目标，描述本地区对无人机技术技能型人才的紧迫需求。'
                        ],
                        children: []
                    },
                    {
                        id: 'survey-purpose',
                        title: '3.调研目的',
                        level: 3,
                        paragraphs: surveyPurposeDisplayParagraphs.value,
                        children: []
                    }
                ]
            },
            {
                id: 'survey-object-method',
                title: '（二）调研对象与方法',
                level: 2,
                paragraphs: [],
                children: [
                    {
                        id: 'survey-object',
                        title: '1.调研对象',
                        level: 3,
                        paragraphs: [],
                        children: [
                            {
                                id: 'object-enterprise',
                                title: '（1）面向行业企业',
                                level: 4,
                                paragraphs: [
                                    '本次调研对象为无人机产业链相关企业，重点覆盖陕西省及周边地区各类从事无人机研发制造、零部件配套、装配测试、飞行服务、巡检测绘、农业植保、应急救援、数据处理、低空运营和职业培训等业务的企业。调研对象既包括整机制造企业、核心部件与载荷设备企业、行业应用服务企业，也包括维修保障企业、培训服务机构、低空经济平台型企业等不同类型主体；同时兼顾国有企业、民营企业、专精特新企业、中小微企业等不同性质与规模。通过面向多类型企业开展数据采集与分析，重点了解无人机飞行操控、装调检修、装配测试、数据处理、场景应用等岗位的人才需求结构和能力标准。'
                                ],
                                children: []
                            },
                            {
                                id: 'object-school',
                                title: '（2）面向院校',
                                level: 4,
                                paragraphs: [
                                    '院校调研对象主要为开设无人机应用技术、无人机操控与维护、航空装备、低空经济相关专业或方向的各层次院校，包括中等职业学校、高等职业院校、职业本科院校、普通本科院校以及相关技工院校等。调研重点关注不同层次院校在无人机相关专业布局、招生培养规模、课程设置、实训条件、师资队伍、毕业生就业方向和人才供给能力等方面的基本情况，用于判断现有院校人才培养供给与陕西省无人机产业链企业岗位需求之间的匹配程度，并为后续优化专业建设、课程体系和实训条件提供依据。'
                                ],
                                children: []
                            }
                        ]
                    },
                    {
                        id: 'survey-method',
                        title: '2.调研方法',
                        level: 3,
                        paragraphs: [],
                        children: [
                            {
                                id: 'literature-research',
                                title: '（1）文献研究',
                                level: 4,
                                paragraphs: [
                                    '通过系统查阅国家及陕西省低空经济、通用航空、无人机产业发展规划和职业教育相关政策文件，结合行业协会报告、企业公开资料、岗位职业标准、院校人才培养方案及专业建设资料，梳理无人机产业发展趋势、产业链关键环节、典型岗位类别和岗位能力要求。重点分析无人机飞行操控、装调检修、装配测试、数据处理、行业应用服务等岗位的知识技能结构，以及本科、高职、中职院校在专业设置、课程体系、实训条件和人才培养定位方面的现状，为后续问卷设计、访谈提纲制定和人才需求指标体系构建提供基础依据。'
                                ],
                                children: []
                            },
                            {
                                id: 'data-analysis',
                                title: '（2）大数据分析',
                                level: 4,
                                paragraphs: [
                                    '依托招聘平台岗位信息、企业名录、产业园区公开数据、院校招生就业数据及调研问卷结果，对无人机产业人才需求与院校人才供给情况进行数据采集、清洗和分类统计。围绕岗位数量、学历要求、技能关键词、薪酬水平、区域分布、企业规模、紧缺程度和毕业生对口就业情况等维度开展交叉分析，识别陕西省无人机产业链不同环节的人才缺口和供需错配特征。通过数据对比与趋势研判，为测算人才需求规模、优化专业课程结构、配置实训资源和制定校企协同培养策略提供量化支撑。'
                                ],
                                children: []
                            }
                        ]
                    },
                    {
                        id: 'sample-info',
                        title: '3.样本情况',
                        level: 3,
                        paragraphs: [
                            '本次调研样本以锐思数据库低空经济企业数据为基础，围绕无人机应用技术专业服务面向，对企业名称、经营范围、产业链位置、注册区域、经营状态等字段进行筛选、清洗和归类，形成覆盖无人机研发制造、核心零部件配套、装调测试、飞行服务、巡检测绘、农业植保、应急救援、数据处理、低空运营与职业培训等环节的企业样本。经本机数据库导入核验，锐思数据库样本表resset_lecocompinduinfo共包含196398条企业记录，覆盖32个省级区域、420个城市，其中广东省、山东省、江苏省、四川省、北京市、陕西省等区域样本量居前，能够较好反映全国及陕西周边低空经济相关企业的区域集聚特征。',
                            '从产业链分布看，样本企业覆盖上游、中游、下游及跨环节复合型主体，既包括材料、零部件、动力系统、飞控与载荷等上游配套企业，也包括整机制造、系统集成、装配测试等中游企业，以及巡检、测绘、植保、物流、安防、应急、文旅体育、低空运营服务等下游应用企业。样本经营状态以存续、在营、开业等正常经营主体为主，同时保留注销、吊销等历史记录用于判断行业进入退出和企业生命周期变化，为分析无人机产业链岗位需求、企业用工稳定性和人才培养适配性提供数据参照。',
                            '除企业样本数据外，报告引用资料主要来自中国知网、国务院、教育部、工业和信息化部、人力资源和社会保障部、各级政府门户网站等权威渠道，并结合智联招聘、BOSS直聘等招聘平台公开岗位信息进行交叉验证。相关资料重点用于支撑政策环境、产业发展趋势、职业教育改革方向、岗位需求结构、能力要求和薪酬水平等内容分析；其中，企业样本数据来源标注为锐思数据库，政策与文献资料、招聘平台数据均按来源渠道在报告相应章节中进行说明，以保证调研结论具有可追溯性和可靠性。'
                        ],
                        children: []
                    }
                ]
            }
        ]
    },
    {
        id: 'low-altitude-uav-status',
        title: '二、低空经济与无人机产业发展现状',
        level: 1,
        children: [
            {
                id: 'national-low-altitude-status',
                title: '（一）国家低空经济产业发展现状',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'industry-scale', title: '1.产业规模', level: 3, paragraphs: [placeholder], children: [] },
                    {
                        id: 'application-fields',
                        title: '2.应用领域',
                        level: 3,
                        paragraphs: [placeholder],
                        children: [
                            { id: 'agriculture-plant-protection', title: '（1）农林植保', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'logistics-delivery', title: '（2）物流配送', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'industrial-inspection', title: '（3）工业巡检', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'geographic-mapping', title: '（4）地理测绘', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'security-monitoring', title: '（5）安防监控', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'emergency-rescue', title: '（6）应急救援', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'culture-tourism-sports', title: '（7）文旅体育', level: 4, paragraphs: [placeholder], children: [] }
                        ]
                    },
                    { id: 'technology-evolution', title: '3.技术演进', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'industry-chain-analysis', title: '4.产业链分析', level: 3, paragraphs: [placeholder], children: [] },
                    {
                        id: 'key-enterprise-analysis',
                        title: '5.重点企业分析',
                        level: 3,
                        paragraphs: [placeholder],
                        children: [
                            { id: 'dji', title: '（1）大疆创新', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'jouav', title: '（2）成都纵横', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'ehang', title: '（3）亿航', level: 4, paragraphs: [placeholder], children: [] },
                            { id: 'xag', title: '（4）极飞', level: 4, paragraphs: [placeholder], children: [] }
                        ]
                    }
                ]
            },
            {
                id: 'regional-low-altitude-status',
                title: '（二）区域低空经济产业发展现状',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'regional-layout', title: '1.产业发展规模与布局', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'regional-cluster-project', title: '2.区域产业集群与重点项目', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'key-application-scenes', title: '3.重点应用场景', level: 3, paragraphs: [placeholder], children: [] }
                ]
            },
            {
                id: 'new-talent-challenges',
                title: '（三）产业发展对人才提出的新挑战',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'fast-technology-iteration', title: '1.技术迭代快', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'complex-scenes', title: '2.场景复杂化', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'strict-safety-compliance', title: '3.安全合规严', level: 3, paragraphs: [placeholder], children: [] }
                ]
            }
        ]
    },
    {
        id: 'industry-talent-demand',
        title: '三、产业人才需求分析',
        level: 1,
        children: [
            {
                id: 'talent-total',
                title: '（一）人才需求总量',
                level: 2,
                paragraphs: [placeholder],
                children: [{ id: 'demand-gap', title: '1.需求规模与缺口', level: 3, paragraphs: [placeholder], children: [] }]
            },
            {
                id: 'job-demand-analysis',
                title: '（二）岗位需求分析',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'job-group', title: '1.面向岗位群', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'education-structure', title: '2.学历层次结构', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'experience-requirement', title: '3.人才经验要求', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'salary-treatment', title: '4.岗位薪资待遇', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'career-promotion', title: '5.职业晋升路径', level: 3, paragraphs: [placeholder], children: [] }
                ]
            },
            {
                id: 'capability-quality',
                title: '（三）人才能力与素质要求',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'knowledge-requirement', title: '1.知识要求', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'skill-requirement', title: '2.技能要求', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'quality-requirement', title: '3.素养要求', level: 3, paragraphs: [placeholder], children: [] }
                ]
            },
            {
                id: 'talent-shortage',
                title: '（四）人才紧缺问题分析',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'enterprise-recruitment-pain', title: '1.企业招聘痛点', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'graduate-ability-gap', title: '2.毕业生能力短板', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'urgent-shortage-types', title: '3.急需紧缺人才类型', level: 3, paragraphs: [placeholder], children: [] }
                ]
            }
        ]
    },
    {
        id: 'school-major-construction',
        title: '四、院校专业建设情况',
        level: 1,
        children: [
            { id: 'national-level', title: '（一）全国层面', level: 2, paragraphs: [placeholder], children: [] },
            {
                id: 'provincial-level',
                title: '（二）省域层面',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'direction-segmentation', title: '1.专业方向高度细分，与区域产业紧密挂钩', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'course-extension', title: '2.课程体系从“飞行操作”向“系统集成”延伸', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'practice-gap', title: '3.实践教学投入差距悬殊，呈现“马太效应”', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'school-enterprise-cooperation', title: '4.校企合作模式多元，但深度参差不齐', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'certificate-system', title: '5.证书体系逐步完善，但种类繁多、含金量不一', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'teacher-team', title: '6.师资队伍建设呈现“引进来”与“走出去”并重趋势', level: 3, paragraphs: [placeholder], children: [] }
                ]
            },
            {
                id: 'existing-problems',
                title: '（三）存在问题',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'homogeneous-training-target', title: '1.培养目标同质化，缺乏差异化定位', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'similar-course-setting', title: '2.课程设置趋同，前沿技术覆盖不足', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'practice-disconnect', title: '3.实践教学“重飞轻修、重操轻维”，与岗位真实需求脱节', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'teacher-structure-imbalance', title: '4.师资结构失衡，“双师型”教师数量不足、质量不高', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'cooperation-not-deep', title: '5.校企合作“合而不深”，企业参与动力不足', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'structural-root', title: '6.同质化背后的结构性根源', level: 3, paragraphs: [placeholder], children: [] }
                ]
            },
            {
                id: 'optimization-suggestions',
                title: '（四）优化建议',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'overall-optimization', title: '1.总体优化思路：从“规模扩张”转向“内涵提升”', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'regional-layout-optimization', title: '2.区域布局优化：与岗位需求挂钩，缩小供需错配', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'level-structure-optimization', title: '3.层次结构优化：加快发展本科层次职业教育', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'major-direction-optimization', title: '4.专业方向优化：引导差异化、特色化发展', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'course-system-optimization', title: '5.课程体系优化：引入前沿技术，强化实践能力', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'teacher-team-optimization', title: '6.师资队伍优化：“内培外引”双轮驱动', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'industry-education-integration', title: '7.产教融合深化：从“校企合作”走向“校企共生”', level: 3, paragraphs: [placeholder], children: [] }
                ]
            }
        ]
    },
    {
        id: 'conclusion-suggestions',
        title: '五、调研结论与对策建议',
        level: 1,
        children: [
            {
                id: 'survey-conclusion',
                title: '（一）调研结论',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'conclusion-one-two', title: '1.结论一：结论二', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'conclusion-three-four', title: '2.结论三：结论四', level: 3, paragraphs: [placeholder], children: [] }
                ]
            },
            {
                id: 'countermeasure-suggestions',
                title: '（二）对策建议',
                level: 2,
                paragraphs: [placeholder],
                children: [
                    { id: 'target-adjustment', title: '1.专业定位与培养目标调整', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'course-content-reform', title: '2.课程体系与教学内容改革', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'practice-system-construction', title: '3.实践教学体系与条件建设', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'cooperation-teacher-construction', title: '4.校企合作与师资队伍建设', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'quality-evaluation-improvement', title: '5.教学质量评价与持续改进', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'certificate-education-training', title: '6.职业资格证书教育与培训', level: 3, paragraphs: [placeholder], children: [] }
                ]
            }
        ]
    }
]);

const reportSections = computed<ReportNode[]>(() =>
    generatedReportSections.length ? applySurveyPurpose(generatedReportSections) : fallbackReportSections.value
);

const fallbackBasicInfoItems = [
    { label: '报告类型', value: '人才需求调研报告' },
    { label: '专业方向', value: '无人机应用技术' },
    { label: '生成状态', value: '生成完成' },
    { label: '目录章节', value: '5 个一级章节 / 68 个小节' },
    { label: '报告用途', value: '专业建设与人才培养方案优化' }
];

const basicInfoItems = generatedBasicInfoItems.length ? generatedBasicInfoItems : fallbackBasicInfoItems;

const displayedRegionProjects = computed(() => sortRegionProjects(regionProjects.value).slice(0, 10));

const regionProjectScopeLabel = computed(() => {
    const scope = [selectedProvince.value, selectedCity.value, selectedDistrict.value].filter(Boolean).join(' / ');
    return scope ? `${scope} TOP 20 重点项目` : '全国 TOP 20 重点项目';
});

interface PolicyLink {
    url: string;
    source: string;
    index: number;
}

const sourceBlockPattern = /【\s*来源[:：]([^@】]+)@地址[:：](https?:\/\/[^\s】]+)\s*】/g;

function extractPolicyLinks(content: string) {
    const links: PolicyLink[] = [];
    content.replace(sourceBlockPattern, (_match, source: string, url: string) => {
        links.push({
            source: source.trim(),
            url: url.trim(),
            index: links.length + 1
        });
        return '';
    });
    return links;
}

function uniquePolicyLinks(links: PolicyLink[]) {
    const seenUrls = new Set<string>();
    return links.filter(link => {
        if (!link.url || seenUrls.has(link.url)) return false;
        seenUrls.add(link.url);
        return true;
    });
}

function formatPolicyContent(content: string) {
    const links = uniquePolicyLinks(extractPolicyLinks(content));
    return {
        body: content.replace(sourceBlockPattern, '').trim(),
        source: links[0]?.source || '',
        url: links[0]?.url || '',
        links
    };
}

function getPolicyLinks(row: PolicyRow) {
    const urls = row.urls?.filter(url => /^https?:\/\//.test(url)) || [];
    if (urls.length) {
        return uniquePolicyLinks(urls.map((url, index) => ({ url, source: '', index: index + 1 })));
    }
    return formatPolicyContent(row.content).links;
}

function buildPolicyLinkLabel(row: PolicyRow, link: PolicyLink) {
    const sourceText = link.source || row.title;
    return `打开${sourceText}来源链接${link.index}`;
}

function policyDateScore(dateText: string) {
    const year = Number(dateText.match(/(\d{4})年/)?.[1] || 0);
    const month = Number(dateText.match(/年\s*(\d{1,2})月/)?.[1] || 1);
    const day = Number(dateText.match(/月\s*(\d{1,2})日/)?.[1] || 1);
    return year * 10000 + month * 100 + day;
}

function sortedPolicyRows(rows: PolicyRow[]) {
    return [...rows].sort((a, b) => policyDateScore(b.publishDate) - policyDateScore(a.publishDate));
}

function normalizePolicyDate(dateText: string) {
    const monthOnly = dateText.match(/^(\d{4}年\d{1,2}月)/);
    return monthOnly?.[1] || dateText;
}

function normalizePolicyTitle(title: string) {
    return title.startsWith('《') ? title : `《${title}》`;
}

function buildPolicySummary(title: string) {
    if (title.includes('职业教育')) {
        return '综上可知，国家持续深化职业教育体系改革，以专业调整、课程建设、产教融合和实训基地建设为重要抓手，不断完善顶层设计与实施路径，为无人机应用技术专业高质量发展营造了良好的政策环境。';
    }
    return '综上可知，国家围绕低空经济、通用航空、无人机安全监管和标准体系持续完善政策供给，为无人机应用技术专业对接产业链、岗位链和技术链提供了明确的发展方向。';
}

const catalogItems = computed<CatalogItem[]>(() => {
    const items: CatalogItem[] = [];
    const visit = (nodes: ReportNode[]) => {
        nodes.forEach(node => {
            if (node.level <= 4) {
                items.push({
                    id: node.id,
                    label: node.title,
                    level: node.level,
                    hasChildren: node.children.length > 0
                });
            }
            if (node.children.length) visit(node.children);
        });
    };
    visit(reportSections.value);
    return items;
});

function createWorkflowSteps(): WorkflowStep[] {
    return [
        { key: 'generate', label: '内容生成', status: 'idle', message: '等待启动' },
        { key: 'clean', label: '死链清洗', status: 'idle', message: '等待生成结果' },
        { key: 'layout', label: '排版整理', status: 'idle', message: '等待清洗结果' },
        { key: 'present', label: '页面呈现', status: 'idle', message: '等待排版结果' }
    ];
}

function updateWorkflowStep(stepKey: string, status: WorkflowStep['status'], message: string) {
    workflowSteps.value = workflowSteps.value.map(step =>
        step.key === stepKey ? { ...step, status, message } : step
    );
}

function normalizeWorkflowError(error: unknown) {
    const message = error instanceof Error ? error.message : String(error);
    if (message === 'Failed to fetch' || message.includes('NetworkError')) {
        return '本地工作流服务未启动，请先运行 source/scripts/start_policy_content_server.ps1';
    }
    return message;
}

function getRegionApiEndpoint(path: string) {
    return `${getPolicyContentBaseUrl()}${path}`;
}

function normalizeRegionApiItems<T>(payload: unknown): T[] {
    const body = payload as { ok?: boolean; data?: unknown; items?: unknown; error?: string };
    if (body?.ok === false) throw new Error(body.error || '区域项目查询失败');
    const data = body?.data as { items?: unknown } | unknown[] | undefined;
    const nestedItems = !Array.isArray(data) && data && Array.isArray(data.items) ? data.items : undefined;
    const items = Array.isArray(data) ? data : nestedItems || body.items;
    return Array.isArray(items) ? items as T[] : [];
}

function normalizeRegionProject(project: Partial<RegionProjectItem>): RegionProjectItem {
    const tier = project.invAmountTier === '精确' || project.invAmountTier === '模糊' ? project.invAmountTier : '未披露';
    return {
        enterName: project.enterName || '',
        location: project.location || '',
        detAddr: project.detAddr || '',
        invAmount_raw: project.invAmount_raw || '',
        invAmount_normalized_yuan: typeof project.invAmount_normalized_yuan === 'number' ? project.invAmount_normalized_yuan : null,
        invAmountTier: tier,
        investors: project.investors || '',
        year: project.year || '',
        tradeDate: project.tradeDate || '',
        busScope: project.busScope || '',
        compProf: project.compProf || ''
    };
}

function sortRegionProjects(projects: RegionProjectItem[]) {
    const tierWeight: Record<RegionProjectTier, number> = { 精确: 0, 模糊: 1, 未披露: 2 };
    return [...projects].sort((a, b) => {
        const amountDiff = (b.invAmount_normalized_yuan || -1) - (a.invAmount_normalized_yuan || -1);
        if (amountDiff !== 0) return amountDiff;
        const tierDiff = tierWeight[a.invAmountTier] - tierWeight[b.invAmountTier];
        if (tierDiff !== 0) return tierDiff;
        return String(b.tradeDate || '').localeCompare(String(a.tradeDate || ''));
    });
}

function formatRegionProjectAmount(project: RegionProjectItem) {
    if (project.invAmountTier === '未披露') return '未披露';
    const amount = project.invAmount_raw || '—';
    return project.invAmountTier === '精确' ? `💎 ${amount}` : amount;
}

function formatProjectYear(tradeDate: string) {
    return tradeDate?.slice(0, 4) || '—';
}

async function fetchRegionJson<T>(path: string, params: Record<string, string | number | undefined> = {}) {
    const url = new URL(getRegionApiEndpoint(path), window.location.origin);
    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== '') url.searchParams.set(key, String(value));
    });
    url.searchParams.set('t', String(Date.now()));
    const response = await fetch(url.toString());
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return normalizeRegionApiItems<T>(await response.json());
}

async function loadStaticRegionProjects() {
    if (staticNationalRegionProjects.length) return staticNationalRegionProjects;
    const staticPaths = [
        '/generated/region_projects/national_top10.json',
        '/source/generated/region_projects/national_top10.json'
    ];
    for (const path of staticPaths) {
        try {
            const response = await fetch(`${path}?t=${Date.now()}`);
            if (!response.ok) continue;
            const items = normalizeRegionApiItems<RegionProjectItem>(await response.json()).map(normalizeRegionProject);
            if (items.length) return items;
        } catch (_error) {
            // Try the next static path before falling back to built-in prototype data.
        }
    }
    return fallbackRegionProjects;
}

async function loadProvinceOptions() {
    regionOptionsLoading.value = true;
    try {
        const items = await fetchRegionJson<string>('/api/region/provinces');
        provinceOptions.value = items.length ? items : staticProvinceOptions.length ? staticProvinceOptions : fallbackProvinceOptions;
    } catch (error) {
        regionProjectsError.value = normalizeWorkflowError(error);
        provinceOptions.value = staticProvinceOptions.length ? staticProvinceOptions : fallbackProvinceOptions;
    } finally {
        regionOptionsLoading.value = false;
    }
}

async function loadCityOptions() {
    cityOptions.value = [];
    if (!selectedProvince.value) return;
    regionOptionsLoading.value = true;
    try {
        cityOptions.value = await fetchRegionJson<string>('/api/region/cities', { province: selectedProvince.value });
    } catch (error) {
        regionProjectsError.value = normalizeWorkflowError(error);
        cityOptions.value = [];
    } finally {
        regionOptionsLoading.value = false;
    }
}

async function loadDistrictOptions() {
    districtOptions.value = [];
    if (!selectedProvince.value || !selectedCity.value) return;
    regionOptionsLoading.value = true;
    try {
        districtOptions.value = await fetchRegionJson<string>('/api/region/districts', {
            province: selectedProvince.value,
            city: selectedCity.value
        });
    } catch (error) {
        regionProjectsError.value = normalizeWorkflowError(error);
        districtOptions.value = [];
    } finally {
        regionOptionsLoading.value = false;
    }
}

async function loadRegionProjects(useStaticDefault = false) {
    const requestId = ++regionProjectRequestId;
    regionProjectsLoading.value = true;
    regionProjectsError.value = '';
    try {
        const items = useStaticDefault
            ? await loadStaticRegionProjects()
            : await fetchRegionJson<RegionProjectItem>('/api/region/projects', {
                province: selectedProvince.value,
                city: selectedCity.value,
                district: selectedDistrict.value,
                limit: 10
            }).then(projects => projects.map(normalizeRegionProject));
        if (requestId === regionProjectRequestId) regionProjects.value = items;
    } catch (error) {
        if (requestId === regionProjectRequestId) {
            regionProjectsError.value = normalizeWorkflowError(error);
            regionProjects.value = await loadStaticRegionProjects();
        }
    } finally {
        if (requestId === regionProjectRequestId) {
            regionProjectsLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function handleProvinceChange() {
    selectedCity.value = '';
    selectedDistrict.value = '';
    districtOptions.value = [];
    await Promise.all([loadCityOptions(), loadRegionProjects(!selectedProvince.value)]);
}

async function handleCityChange() {
    selectedDistrict.value = '';
    await Promise.all([loadDistrictOptions(), loadRegionProjects(false)]);
}

function handleDistrictChange() {
    loadRegionProjects(false);
}

function clearRegionProjectFilters() {
    selectedProvince.value = '';
    selectedCity.value = '';
    selectedDistrict.value = '';
    cityOptions.value = [];
    districtOptions.value = [];
    loadRegionProjects(true);
}

async function loadLiveMacroBackground(refresh = false) {
    livePolicyLoading.value = true;
    livePolicyError.value = '';
    liveMacroParagraphs.value = generatedMacroBackgroundParagraphs;
    liveMacroPolicyTables.value = generatedMacroBackgroundPolicyTables;
    livePolicyLoading.value = false;
    nextTick(updateActiveSection);
}

async function loadSurveyPurpose() {
    surveyPurposeLoading.value = false;
    surveyPurposeError.value = '';
    nextTick(updateActiveSection);
}

async function runPolicyWorkflowFallback(reason: string) {
    updateWorkflowStep('generate', 'running', reason);
    updateWorkflowStep('clean', 'queued', '等待内容生成完成');
    livePolicyLoading.value = true;
    livePolicyError.value = '';
    updateWorkflowStep('generate', 'done', '原型静态内容已就绪');
    updateWorkflowStep('clean', 'done', `静态政策表 ${generatedMacroBackgroundPolicyTables.length} 组`);
    updateWorkflowStep('layout', 'done', '排版整理完成');
    updateWorkflowStep('present', 'done', '页面呈现完成');
    liveMacroParagraphs.value = generatedMacroBackgroundParagraphs;
    liveMacroPolicyTables.value = generatedMacroBackgroundPolicyTables;
    livePolicyLoading.value = false;
    nextTick(updateActiveSection);
}

function runPolicyWorkflow() {
    workflowSteps.value = createWorkflowSteps();
    runPolicyWorkflowFallback('原型模式使用静态数据，不调用后端工作流');
}

function setCatalogButtonRef(id: string, el: Element | null) {
    if (el instanceof HTMLElement) catalogButtonRefs.set(id, el);
    else catalogButtonRefs.delete(id);
}

function scrollCatalogToActive() {
    nextTick(() => {
        const nav = navRef.value;
        const button = catalogButtonRefs.get(activeId.value);
        if (!nav || !button) return;

        const navRect = nav.getBoundingClientRect();
        const buttonRect = button.getBoundingClientRect();
        const isAbove = buttonRect.top < navRect.top + 30;
        const isBelow = buttonRect.bottom > navRect.bottom - 30;

        if (isAbove || isBelow) {
            nav.scrollTo({
                top: button.offsetTop - nav.clientHeight / 2 + button.clientHeight / 2,
                behavior: 'smooth'
            });
        }
    });
}

function scrollToSection(id: string) {
    const container = mainRef.value;
    const target = document.getElementById(id);
    if (!container || !target) return;
    container.scrollTo({ top: target.offsetTop - 142, behavior: 'smooth' });
    activeId.value = id;
    scrollCatalogToActive();
}

function updateActiveSection() {
    const container = mainRef.value;
    if (!container) return;
    const currentTop = container.scrollTop + 156;
    let current = activeId.value;
    const catalogIds = new Set(catalogItems.value.map(item => item.id));
    const targets = Array.from(container.querySelectorAll<HTMLElement>('[data-report-section]'));

    for (const target of targets) {
        if (!catalogIds.has(target.id)) continue;
        if (target.offsetTop <= currentTop) current = target.id;
        else break;
    }

    if (activeId.value !== current) {
        activeId.value = current;
        scrollCatalogToActive();
    }
}

onMounted(() => {
    mainRef.value?.addEventListener('scroll', updateActiveSection, { passive: true });
    updateActiveSection();
    loadLiveMacroBackground(false);
    loadSurveyPurpose();
    loadRegionProjects(true);
    loadProvinceOptions();
});

onBeforeUnmount(() => {
    mainRef.value?.removeEventListener('scroll', updateActiveSection);
});
</script>

<style scoped lang="scss">
.talent-report-page {
    display: grid;
    grid-template-columns: 450px minmax(0, 1fr);
    height: 100vh;
    overflow: hidden;
    background: #ffffff;
    color: #0f1826;
    font-family: "Microsoft YaHei", "PingFang SC", Arial, sans-serif;
}

.report-sidebar {
    position: relative;
    display: flex;
    flex-direction: column;
    min-width: 0;
    padding-top: 56px;
    border-right: 1px solid #dfe6ee;
    background: #e9eef4;
}

.completion {
    flex: 0 0 auto;
    padding: 20px 12px 18px;
    text-align: center;
}

.completion-ring {
    width: 58px;
    height: 58px;
    margin: 0 auto 8px;
}

.completion-ring svg {
    display: block;
    width: 100%;
    height: 100%;
}

.completion-ring circle {
    fill: #eaf6ff;
    stroke: #4f52ff;
    stroke-width: 5;
}

.completion-ring path {
    fill: none;
    stroke: #32c8dd;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-width: 6;
}

.completion-ring svg::before {
    content: "";
}

.completion-text {
    color: #172033;
    font-size: 14px;
    font-weight: 700;
    line-height: 1.4;
}

.tab-switch {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 2px;
    margin: 0 12px 16px;
    padding: 4px;
    border-radius: 7px;
    background: #dde1e7;
}

.tab-switch button {
    height: 29px;
    border: 0;
    border-radius: 7px;
    background: transparent;
    color: #344154;
    font-size: 14px;
    line-height: 1;
}

.tab-switch .active {
    background: #ffffff;
    color: #263246;
    box-shadow: 0 1px 2px rgba(24, 35, 52, 0.08);
}

.basic-info-panel {
    flex: 1 1 auto;
    min-height: 0;
    margin: 0 12px;
    overflow-y: auto;
}

.basic-info-card,
.progress-card {
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.78);
    box-shadow: 0 1px 2px rgba(24, 35, 52, 0.06);
}

.basic-info-card {
    padding: 16px 16px 14px;
}

.basic-info-title {
    margin-bottom: 14px;
    color: #152033;
    font-size: 16px;
    font-weight: 800;
    line-height: 1.45;
}

.basic-info-list {
    margin: 0;
}

.basic-info-list div {
    display: grid;
    grid-template-columns: 76px minmax(0, 1fr);
    gap: 12px;
    padding: 11px 0;
    border-top: 1px solid #e4e9ef;
}

.basic-info-list dt,
.basic-info-list dd {
    margin: 0;
    font-size: 14px;
    line-height: 1.45;
}

.basic-info-list dt {
    color: #69778a;
}

.basic-info-list dd {
    color: #253144;
    font-weight: 700;
}

.progress-card {
    margin-top: 12px;
    padding: 15px 16px;
}

.progress-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: #253144;
    font-size: 14px;
    font-weight: 700;
}

.progress-head strong {
    color: #0f69ff;
}

.progress-track {
    height: 8px;
    margin: 12px 0 10px;
    overflow: hidden;
    border-radius: 999px;
    background: #dde5ee;
}

.progress-track span {
    display: block;
    width: 100%;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, #5133ff 0%, #29b4ed 52%, #86efba 100%);
}

.progress-meta {
    color: #6a7787;
    font-size: 13px;
    line-height: 1.5;
}

.catalog-nav {
    flex: 1 1 auto;
    min-height: 0;
    max-height: calc(100vh - 172px);
    margin: 0 12px;
    padding: 0 10px 10px 0;
    overflow-x: hidden;
    overflow-y: scroll;
    overscroll-behavior: contain;
    scrollbar-color: #8f8f8f transparent;
    scrollbar-width: auto;
}

.catalog-nav::-webkit-scrollbar,
.report-main::-webkit-scrollbar {
    width: 14px;
}

.catalog-nav::-webkit-scrollbar-thumb,
.report-main::-webkit-scrollbar-thumb {
    border: 4px solid transparent;
    border-radius: 999px;
    background: #8b8b8b;
    background-clip: content-box;
}

.catalog-item {
    display: grid;
    grid-template-columns: 18px minmax(0, 1fr) 18px;
    align-items: center;
    width: 100%;
    min-height: 26px;
    padding: 1px 4px 1px 0;
    border: 0;
    border-radius: 4px;
    background: transparent;
    color: #415166;
    font-size: 16px;
    line-height: 1.35;
    text-align: left;
    cursor: pointer;
}

.catalog-item:hover,
.catalog-item.active {
    background: rgba(255, 255, 255, 0.65);
    color: #1d2b3e;
}

.catalog-item.level-2 {
    padding-left: 24px;
}

.catalog-item.level-3 {
    min-height: 26px;
    padding-left: 48px;
}

.catalog-item.level-4 {
    min-height: 25px;
    padding-left: 70px;
    font-size: 14px;
}

.catalog-caret {
    width: 0;
    height: 0;
    margin-left: 8px;
    border-top: 5px solid #c0c7cf;
    border-right: 5px solid transparent;
    border-left: 5px solid transparent;
}

.catalog-caret.placeholder {
    border: 0;
}

.catalog-text {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.catalog-status svg {
    display: block;
    width: 16px;
    height: 16px;
}

.catalog-status circle {
    fill: #0f69ff;
}

.catalog-status path {
    fill: none;
    stroke: #ffffff;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-width: 2;
}

.download-button {
    flex: 0 0 auto;
    height: 36px;
    margin: 24px 12px 11px;
    border: 0;
    background: linear-gradient(90deg, #5133ff 0%, #29b4ed 48%, #86efba 100%);
    color: #ffffff;
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
}

.download-button span {
    margin-right: 6px;
    font-size: 17px;
    line-height: 0;
}

.floating-tools {
    position: absolute;
    left: 4px;
    bottom: 104px;
    display: grid;
    gap: 7px;
    pointer-events: none;
}

.floating-tools span {
    display: grid;
    width: 35px;
    height: 35px;
    place-items: center;
    border: 1px solid #e6eef6;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.92);
    color: #ff8eb7;
    font-size: 17px;
    font-weight: 800;
    box-shadow: 0 2px 7px rgba(35, 48, 66, 0.12);
}

.report-main {
    min-width: 0;
    height: 100vh;
    overflow-y: auto;
    background:
        radial-gradient(circle at 42% 12%, rgba(255, 226, 226, 0.5), transparent 12%),
        linear-gradient(90deg, #f7fdff 0%, #ffffff 34%, #ffffff 67%, #f3fdff 100%);
    scroll-behavior: smooth;
}

.report-topbar {
    position: fixed;
    top: 0;
    left: 0;
    z-index: 20;
    width: 100%;
    height: 66px;
    display: grid;
    place-items: center;
    border-top: 4px solid #2d3e2a;
    background: rgba(255, 255, 255, 0.96);
    box-shadow: 0 1px 10px rgba(33, 53, 80, 0.08);
}

.report-topbar h1 {
    margin: 0;
    color: #171b24;
    font-size: 20px;
    font-weight: 800;
    line-height: 1.4;
    letter-spacing: 0;
}

.report-article {
    width: min(1180px, calc(100% - 120px));
    margin: 0 auto;
    padding: 72px 0 72px;
}

.report-section {
    scroll-margin-top: 142px;
}

.report-paragraph {
    margin: 0 0 13px;
    color: #020a16;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.5;
    text-align: justify;
    text-indent: 2em;
}

.section-level-1 {
    padding-top: 2px;
}

.section-level-1 > h2 {
    margin: 16px 0 6px;
    color: #111927;
    font-size: 31px;
    font-weight: 900;
    line-height: 1.3;
}

.section-level-2 {
    padding-top: 2px;
}

.section-level-2 > h3 {
    margin: 12px 0 14px;
    color: #101827;
    font-size: 25px;
    font-weight: 900;
    line-height: 1.35;
}

.section-level-3 {
    padding-top: 4px;
}

.section-level-3 > h4,
.topic-heading-row > h4 {
    margin: 18px 0 10px;
    color: #07101e;
    font-size: 18px;
    font-weight: 900;
    line-height: 1.45;
}

.topic-heading-row {
    display: flex;
    align-items: center;
    gap: 10px;
}

.rerun-policy-button {
    flex: 0 0 auto;
    height: 26px;
    margin-top: 8px;
    padding: 0 10px;
    border: 1px solid #bcd2eb;
    border-radius: 999px;
    background: #eef6ff;
    color: #0f5bb5;
    font-size: 13px;
    font-weight: 800;
    line-height: 1;
    cursor: pointer;
}

.rerun-policy-button:hover:not(:disabled) {
    border-color: #7fb1ea;
    background: #e1f0ff;
    color: #0a4388;
}

.rerun-policy-button:disabled {
    cursor: wait;
    opacity: 0.7;
}

.workflow-status {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px;
    margin: 2px 0 14px;
}

.workflow-step {
    display: grid;
    grid-template-columns: 12px minmax(0, 1fr);
    column-gap: 7px;
    align-items: center;
    min-height: 38px;
    padding: 7px 9px;
    border: 1px solid #d5e2f0;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.72);
    color: #334155;
}

.workflow-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #aeb9c8;
}

.workflow-step span:not(.workflow-dot) {
    overflow: hidden;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.2;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.workflow-step small {
    grid-column: 2;
    overflow: hidden;
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.35;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.workflow-step.queued .workflow-dot,
.workflow-step.running .workflow-dot {
    background: #0f69ff;
}

.workflow-step.running {
    border-color: #9ac3f5;
    background: #eef6ff;
}

.workflow-step.done .workflow-dot {
    background: #22a06b;
}

.workflow-step.error {
    border-color: #f1b6b6;
    background: #fff1f1;
}

.workflow-step.error .workflow-dot {
    background: #d92d20;
}

.industry-chain-figure {
    margin: 26px 0 30px;
    padding-top: 12px;
    border-top: 2px solid #20384f;
}

.industry-chain-figure > h5 {
    margin: 0 0 12px;
    color: #07101e;
    font-size: 17px;
    font-weight: 900;
    line-height: 1.35;
}

.industry-chain-figure-canvas {
    width: min(100%, 1160px);
    min-height: 620px;
    padding: 18px 18px 16px;
    border: 1px solid #c6d5e6;
    background: linear-gradient(180deg, #fbfdff 0%, #f7faff 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.86);
}

.industry-chain-flow {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 18px;
    align-items: start;
}

.industry-chain-stage {
    display: grid;
    grid-template-rows: auto 1fr;
    min-width: 0;
    border: 1px solid #b9cce0;
    background: rgba(255, 255, 255, 0.82);
}

.industry-chain-stage > header {
    padding: 10px 12px;
    background: #1e3a8a;
    color: #ffffff;
    font-size: 18px;
    font-weight: 900;
    line-height: 1.25;
    text-align: center;
}

.industry-chain-stage-body {
    display: grid;
    align-content: start;
    gap: 10px;
    padding: 12px;
}

/* 简化层级 + 下游 2x4 + 末端节点白底 + 地面贯穿横条 */
.industry-chain-card {
    min-width: 0;
    padding: 12px;
    border: 1px solid rgba(30, 58, 138, 0.22);
    background: #f4f8fd;
}

.industry-chain-card > h6 {
    margin: 0 0 8px;
    color: #1e3a8a;
    font-size: 14px;
    font-weight: 900;
    line-height: 1.35;
    text-align: center;
}

.industry-chain-card-groups {
    display: grid;
    gap: 10px;
    margin-top: 6px;
}

.industry-chain-stage--midstream .industry-chain-card:first-child .industry-chain-card-groups {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
}

.industry-chain-stage--midstream .industry-chain-card:nth-child(2) .industry-chain-card-groups {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
}

.industry-chain-stage--midstream .industry-chain-card:nth-child(2) .industry-chain-leaves {
    grid-template-columns: 1fr;
}

.industry-chain-group {
    display: grid;
    gap: 6px;
    padding: 0;
    border: none;
    background: transparent;
}

.industry-chain-group > strong {
    color: #1e3a8a;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.3;
    text-align: center;
    padding-bottom: 4px;
    border-bottom: 1px solid rgba(30, 58, 138, 0.18);
}

.industry-chain-leaves {
    display: grid;
    gap: 6px;
    grid-template-columns: repeat(2, minmax(0, 1fr));
}

.industry-chain-stage--upstream .industry-chain-leaves {
    grid-template-columns: 1fr;
    gap: 4px;
}

/* 上游叶子节点压缩高度(整列与中下游对齐) */
.industry-chain-stage--upstream .industry-chain-leaves span {
    min-height: 30px;
    padding: 3px 6px;
    gap: 1px;
}

.industry-chain-stage--upstream .industry-chain-leaf-name {
    font-size: 12.5px;
}

.industry-chain-stage--upstream .industry-chain-leaves small {
    font-size: 11.5px;
    line-height: 1.1;
}

.industry-chain-ground-items {
    flex: 1;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    justify-content: center;
    align-items: center;
}

.industry-chain-leaves span,
.industry-chain-ground-items span {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 36px;
    padding: 6px 8px;
    border: 1px solid rgba(30, 58, 138, 0.15);
    background: #ffffff;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
    color: #0f172a;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.2;
    text-align: center;
    white-space: nowrap;
}

.industry-chain-leaves span {
    flex-direction: column;
    gap: 3px;
}

.industry-chain-leaf-name {
    font-size: 13px;
    font-weight: 800;
    color: #0f172a;
}

.industry-chain-leaves small {
    color: rgba(30, 58, 138, 0.75);
    font-size: 13px;
    font-weight: 800;
    line-height: 1.15;
}

.industry-chain-stage--downstream .industry-chain-stage-body {
    grid-template-columns: 1fr;
    gap: 8px;
}

.industry-chain-stage--downstream .industry-chain-card {
    display: grid;
    place-items: center;
    min-height: 48px;
    padding: 8px;
    border: 1px solid rgba(30, 58, 138, 0.18);
    background: #eaf1fb;
}

.industry-chain-stage--downstream .industry-chain-card > h6 {
    margin: 0;
    font-size: 14px;
    color: #1e3a8a;
}

.industry-chain-stage-arrow {
    display: none;
}

.industry-chain-ground {
    display: flex;
    justify-content: center;
    margin-top: 14px;
}

.industry-chain-ground-panel {
    display: flex;
    align-items: center;
    width: 100%;
    gap: 14px;
    padding: 10px 14px;
    border: 1px solid rgba(30, 58, 138, 0.18);
    background: #eaf1fb;
}

.industry-chain-ground-panel > strong {
    color: #1e3a8a;
    font-size: 14px;
    font-weight: 900;
    line-height: 1.35;
    flex-shrink: 0;
    padding-right: 10px;
    border-right: 1px solid rgba(30, 58, 138, 0.18);
}



/* 统一全蓝配色 — 对齐参考图(前瞻产业研究院风格) */
.industry-chain-stage > header {
    background: #1e3a8a;
}

.industry-chain-stage .industry-chain-card {
    border-color: rgba(30, 58, 138, 0.22);
    background: #e6edf8;
}

.industry-chain-stage .industry-chain-card > h6,
.industry-chain-stage .industry-chain-group > strong {
    color: #17345c;
}

.industry-chain-stage .industry-chain-leaves span {
    background: #eef4fb;
    color: #17345c;
}

/* 无企业数的纯标签叶子(军用无人机/消费/工业 等)取消方框,只显示文字 */
.industry-chain-leaves span:not(:has(small)) {
    border: none;
    background: transparent;
    box-shadow: none;
    padding: 4px 6px;
    min-height: 28px;
}

.industry-chain-stage .industry-chain-leaves small {
    color: rgba(30, 58, 138, 0.7);
}

.industry-chain-ground-panel {
    border-color: rgba(30, 58, 138, 0.18);
    background: #eef4fb;
}

.industry-chain-ground-panel > strong {
    color: #1e3a8a;
}

.industry-chain-ground-items span {
    background: #ffffff;
    border-color: rgba(30, 58, 138, 0.15);
    color: #17345c;
}

.industry-chain-figure figcaption {
    margin-top: 8px;
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.45;
    text-align: right;
}

.section-level-4 {
    padding-top: 2px;
}

.section-level-4 > h5 {
    margin: 12px 0 8px;
    color: #0c2240;
    font-size: 16px;
    font-weight: 900;
    line-height: 1.45;
}

.region-projects-panel {
    margin: 20px 0 28px;
    padding: 18px;
    border: 1px solid #c6d5e6;
    background: linear-gradient(180deg, #fbfdff 0%, #f5f8fd 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.86);
}

.region-projects-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 2px solid #20384f;
}

.region-projects-kicker {
    display: inline-flex;
    margin-bottom: 6px;
    color: #1e3a8a;
    font-size: 13px;
    font-weight: 900;
    letter-spacing: 0.08em;
}

.region-projects-head h5 {
    margin: 0;
    color: #07101e;
    font-size: 20px;
    font-weight: 900;
    line-height: 1.35;
}

.region-projects-clear {
    min-height: 34px;
    padding: 0 14px;
    border: 1px solid #bcd2eb;
    border-radius: 999px;
    background: #eef6ff;
    color: #0f5bb5;
    font-size: 13px;
    font-weight: 900;
    cursor: pointer;
}

.region-projects-clear:hover,
.region-projects-clear:focus-visible {
    border-color: #7fb1ea;
    background: #e1f0ff;
    outline: none;
}

.region-projects-filters {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 16px;
    margin-bottom: 14px;
}

.region-projects-filters label {
    display: grid;
    gap: 7px;
    color: #17345c;
    font-size: 13px;
    font-weight: 900;
}

.region-projects-filters select {
    width: 100%;
    min-height: 40px;
    padding: 0 12px;
    border: 1px solid #b9cce0;
    border-radius: 8px;
    background: #ffffff;
    color: #07101e;
    font-size: 14px;
    font-weight: 800;
}

.region-projects-filters select:disabled {
    cursor: not-allowed;
    background: #f1f5f9;
    color: #94a3b8;
}

.region-projects-status {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
    margin-bottom: 12px;
    color: #475569;
    font-size: 13px;
    font-weight: 800;
}

.region-projects-status strong {
    color: #0c2240;
}

.region-projects-message {
    margin: 10px 0 12px;
    padding: 12px 14px;
    border: 1px solid #c6d5e6;
    background: #f8fbff;
    color: #17345c;
    font-size: 14px;
    font-weight: 900;
}

.region-projects-message.is-error {
    border-color: #fecaca;
    background: #fff7f7;
    color: #b42318;
}

.region-projects-table-wrap {
    overflow-x: auto;
    border: 1px solid #d5e2f0;
    background: #ffffff;
}

.region-projects-table {
    width: 100%;
    min-width: 820px;
    border-collapse: collapse;
    color: #07101e;
    font-size: 13px;
}

.region-projects-table th {
    padding: 10px 12px;
    background: #1e3a8a;
    color: #ffffff;
    font-weight: 900;
    text-align: left;
    white-space: nowrap;
}

.region-projects-table td {
    vertical-align: top;
    padding: 11px 12px;
    border-top: 1px solid #e2e8f0;
    font-weight: 750;
    line-height: 1.45;
}

.region-projects-table td:first-child {
    width: 52px;
    color: #1e3a8a;
    font-weight: 900;
}

.region-projects-table strong,
.region-projects-table small {
    display: block;
}

.region-projects-table small {
    margin-top: 4px;
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
}

.region-projects-amount {
    display: inline-flex;
    align-items: center;
    min-height: 24px;
    padding: 2px 8px;
    border-radius: 999px;
    background: #eaf1fb;
    color: #1e3a8a;
    font-weight: 900;
    white-space: nowrap;
}

.region-projects-amount.tier-模糊 {
    background: #f1f5f9;
    color: #64748b;
}

.region-projects-amount.tier-未披露 {
    background: #f8fafc;
    color: #94a3b8;
}

.region-projects-note {
    margin: 12px 0 0;
    color: #475569;
    font-size: 12px;
    font-weight: 800;
    line-height: 1.6;
}

.policy-layout-block {
    margin: 18px 0 28px;
}

.policy-layout-block > h4,
.policy-layout-block > h5 {
    margin: 0 0 16px;
    color: #07101e;
    font-size: 22px;
    font-weight: 900;
    line-height: 1.45;
}

.policy-paragraph {
    margin: 0 0 18px;
    color: #07101e;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.78;
    text-align: justify;
    text-indent: 2em;
}

.policy-link-bubble {
    display: inline-block;
    width: 13px;
    height: 13px;
    margin: 0 3px 0 1px;
    border: 2px solid #ffffff;
    border-radius: 999px;
    background: #0f69ff;
    box-shadow: 0 0 0 1px #9ac3f5;
    text-decoration: none;
    text-indent: 0;
    transform: translateY(0);
    vertical-align: middle;
}

.policy-link-bubble:hover,
.policy-link-bubble:focus-visible {
    background: #0a4388;
    box-shadow: 0 0 0 3px rgba(15, 105, 255, 0.16);
}

.policy-link-bubble:focus-visible {
    outline: 2px solid #0f69ff;
    outline-offset: 2px;
}

@media (max-width: 1180px) {
    .talent-report-page {
        grid-template-columns: 390px minmax(0, 1fr);
    }

    .report-article {
        width: min(980px, calc(100% - 64px));
    }
}

@media (max-width: 820px) {
    .talent-report-page {
        display: flex;
        flex-direction: column;
        height: auto;
        min-height: 100vh;
        overflow: visible;
    }

    .report-sidebar {
        max-height: 46vh;
        padding-top: 58px;
        border-right: 0;
        border-bottom: 1px solid #dfe6ee;
    }

    .completion {
        padding-top: 14px;
    }

    .report-main {
        height: auto;
        min-height: 54vh;
        overflow: visible;
    }

    .report-topbar {
        height: 58px;
    }

    .report-topbar h1 {
        padding: 0 16px;
        font-size: 17px;
        text-align: center;
    }

    .report-article {
        width: calc(100% - 28px);
        padding-top: 72px;
        padding-bottom: 44px;
    }

    .report-paragraph {
        font-size: 15px;
    }

    .section-level-1 > h2 {
        font-size: 26px;
    }

    .section-level-2 > h3 {
        font-size: 22px;
    }

    .policy-paragraph {
        font-size: 15px;
    }

    .region-projects-panel {
        padding: 14px;
    }

    .region-projects-head {
        display: grid;
    }

    .region-projects-clear {
        justify-self: start;
    }

    .region-projects-filters {
        grid-template-columns: 1fr;
        gap: 10px;
    }

    .region-projects-table-wrap {
        overflow: visible;
        border: 0;
        background: transparent;
    }

    .region-projects-table,
    .region-projects-table tbody,
    .region-projects-table tr,
    .region-projects-table td {
        display: block;
        width: 100%;
        min-width: 0;
    }

    .region-projects-table thead {
        display: none;
    }

    .region-projects-table tr {
        margin-bottom: 10px;
        border: 1px solid #d5e2f0;
        background: #ffffff;
    }

    .region-projects-table td {
        padding: 8px 10px;
        border-top: 0;
    }

    .region-projects-table td:first-child {
        width: 100%;
        padding-bottom: 0;
    }

    .industry-chain-figure-canvas {
        min-height: 0;
        padding: 14px;
    }

    .industry-chain-flow {
        grid-template-columns: 1fr;
        gap: 10px;
    }

    .industry-chain-stage-arrow {
        display: grid;
        place-items: center;
        color: #1e3a8a;
        min-height: 24px;
        font-size: 22px;
        font-weight: 900;
        transform: rotate(90deg) scaleX(1.25);
    }

    .industry-chain-stage--midstream .industry-chain-card:first-child .industry-chain-card-groups,
    .industry-chain-stage--downstream .industry-chain-stage-body {
        grid-template-columns: 1fr;
    }

    .industry-chain-ground {
        display: block;
        margin-top: 10px;
    }

    .industry-chain-ground-panel {
        grid-template-columns: 1fr;
    }

    .workflow-status {
        grid-template-columns: 1fr 1fr;
    }
}
</style>






