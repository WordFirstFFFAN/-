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

            <button class="download-button" type="button" @click="downloadFullReport">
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
                        <div v-if="section.id === 'regional-layout'" class="regional-industry-map-inline">
                            <div class="regional-industry-map-status">
                                <span v-if="regionalIndustryMapLoading">正在实时查询地区企业数据...</span>
                                <span v-else-if="regionalIndustryMapError">实时查询失败：{{ regionalIndustryMapError }}</span>
                                <span v-else-if="regionalIndustryMapData">
                                    数据来源：锐思数据库，样本企业 {{ regionalIndustryMapData.total.toLocaleString('zh-CN') }} 家，更新时间 {{ regionalIndustryMapData.generatedAt }}
                                </span>
                            </div>
                            <div class="export-download-bar export-download-bar--simple" data-export-bar>
                                <span class="export-download-bar-hint">下载报告时，本图将自动替换为「31 省份样本企业产业类型表」。</span>
                                <button type="button" class="export-download-button" @click="triggerReportDownload(['全国'])">
                                    <span aria-hidden="true">↓</span>
                                    下载报告
                                </button>
                            </div>
                            <div
                                class="regional-map-host regional-industry-map-host"
                                data-regional-industry-map-host
                                aria-label="区域低空经济产业发展规模与布局地图"
                            ></div>
                        </div>
                        <div v-for="table in section.policyTables" :key="table.title" class="policy-layout-block">
                            <h4>{{ table.title }}</h4>
                            <div class="policy-entry-list" :aria-label="`${table.title}政策清单`">
                                <article
                                    v-for="row in sortedPolicyRows(table.rows)"
                                    :key="`${table.title}-${row.publishDate}-${row.title}`"
                                    class="policy-entry"
                                >
                                    <p class="policy-entry-narrative">
                                        <span>{{ formatPolicyNarrativePrefix(row) }}</span>
                                        <a
                                            v-for="link in getPolicyLinks(row)"
                                            :key="`${row.title}-${link.url}`"
                                            class="policy-source-bubble"
                                            :href="link.url"
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            :aria-label="buildPolicyLinkLabel(row, link)"
                                            :title="buildPolicyLinkLabel(row, link)"
                                        >
                                            <span aria-hidden="true"></span>
                                        </a>
                                        <span>{{ formatPolicyNarrativeSuffix(row) }}</span>
                                    </p>
                                </article>
                            </div>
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
                            </div>
                            <div v-if="topic.htmlContent" class="dify-content" v-html="topic.htmlContent"></div>
                            <div v-else-if="topic.htmlLoading" class="dify-content dify-content--loading" aria-busy="true">
                                <p class="dify-loading-hint">正在调用 AI 工作流生成「{{ topic.title }}」分析…</p>
                                <div class="dify-skeleton">
                                    <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--heading"></span>
                                    <span class="skeleton-pill dify-skeleton-line"></span>
                                    <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                    <span class="skeleton-pill dify-skeleton-line"></span>
                                    <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                </div>
                            </div>
                            <div v-else-if="topic.htmlError" class="dify-content dify-content--error">
                                <p class="report-paragraph">AI 工作流调用失败：{{ topic.htmlError }}。已保留原占位文字。</p>
                                <p v-for="paragraph in topic.paragraphs" :key="paragraph" class="report-paragraph">
                                    {{ paragraph }}
                                </p>
                            </div>
                            <template v-else-if="topic.id === 'enterprise-recruitment-pain' || topic.id === 'graduate-ability-gap' || topic.id === 'urgent-shortage-types' || topic.id === 'national-school-major-map' || topic.id === 'direction-segmentation'"></template>
                            <template v-else>
                                <p v-for="paragraph in topic.paragraphs" :key="paragraph" class="report-paragraph">
                                    {{ paragraph }}
                                </p>
                            </template>
                            <section
                                v-if="topic.id === 'enterprise-recruitment-pain'"
                                class="recruitment-painpoint-block"
                                aria-label="企业招聘痛点"
                            >
                                <div class="recruitment-painpoint-status">
                                    {{ recruitmentPainpointStatusText }}
                                </div>
                                <article
                                    v-for="item in recruitmentPainpointItems"
                                    :key="item.title"
                                    class="recruitment-painpoint-item"
                                >
                                    <h5>{{ item.title }}</h5>
                                    <p v-html="item.html"></p>
                                </article>
                            </section>
                            <section
                                v-if="topic.id === 'graduate-ability-gap'"
                                class="recruitment-painpoint-block"
                                aria-label="毕业生能力短板"
                            >
                                <div class="recruitment-painpoint-status">
                                    {{ graduateSkillGapStatusText }}
                                </div>
                                <article
                                    v-for="item in graduateSkillGapItems"
                                    :key="item.title"
                                    class="recruitment-painpoint-item"
                                >
                                    <h5>{{ item.title }}</h5>
                                    <p v-html="item.html"></p>
                                </article>
                            </section>
                            <section
                                v-if="topic.id === 'urgent-shortage-types'"
                                class="recruitment-painpoint-block urgent-talent-block"
                                aria-label="急需紧缺人才类型"
                            >
                                <div class="recruitment-painpoint-status">
                                    {{ urgentTalentTypesStatusText }}
                                </div>
                                <article
                                    v-for="item in urgentTalentTypesItems"
                                    :key="item.title"
                                    class="recruitment-painpoint-item urgent-talent-item"
                                >
                                    <h5>{{ item.title }}</h5>
                                    <p v-html="item.html"></p>
                                </article>
                            </section>
                            <section
                                v-if="topic.id === 'national-school-major-map'"
                                class="school-major-map-block"
                                aria-label="全国院校专业建设情况分布图"
                            >
                                <div class="school-major-map-toolbar" aria-label="院校专业筛选">
                                    <label>
                                        <span class="school-major-label">选择院校层次:</span>
                                        <select
                                            v-model="selectedSchoolLevel"
                                            class="talent-rank-title-select school-major-select"
                                            :disabled="schoolMajorMapLoading"
                                            aria-label="选择院校层次"
                                        >
                                            <option v-for="level in schoolLevelOptions" :key="level" :value="level">
                                                {{ level }}
                                            </option>
                                        </select>
                                    </label>
                                    <label>
                                        <span class="school-major-label">选择专业(共 {{ selectedSchoolMajorCount }} 个):</span>
                                        <select
                                            v-model.number="selectedSchoolMajorId"
                                            class="talent-rank-title-select school-major-select"
                                            :disabled="schoolMajorMapLoading"
                                            @change="handleSchoolMajorChange"
                                        >
                                            <option v-for="major in schoolMajorSelectableOptions" :key="major.id" :value="major.id">
                                                {{ major.title }} ({{ major.schoolCount.toLocaleString('zh-CN') }} 所院校)
                                            </option>
                                        </select>
                                    </label>
                                </div>
                                <p class="report-paragraph">
                                    {{ schoolMajorIntroText }}
                                </p>
                                <div class="school-major-map-status">
                                    <span v-if="schoolMajorMapLoading">正在实时查询全国院校专业建设数据...</span>
                                    <span v-else-if="schoolMajorMapError">实时查询失败,已启用本地兜底数据：{{ schoolMajorMapError }}</span>
                                    <span v-else>
                                        数据来源：院校专业建设数据库，命中院校 {{ schoolMajorMapViewData.nationalTotal.toLocaleString('zh-CN') }} 所，未归类 {{ schoolMajorMapViewData.unclassifiedCount.toLocaleString('zh-CN') }} 所
                                    </span>
                                </div>
                                <div
                                    class="regional-map-host school-major-map-host"
                                    data-school-major-map-host
                                    aria-label="全国院校无人机低空相关专业省份分布热力图"
                                ></div>
                                <div class="school-major-data-table-wrap" aria-label="全国院校专业建设分布作图数据表">
                                    <table class="school-major-data-table">
                                        <thead>
                                            <tr>
                                                <th>省份</th>
                                                <th>开设院校数</th>
                                                <th>占全国比例</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="row in schoolMajorChartTableRows" :key="row.key" :class="{ 'is-summary': row.isSummary }">
                                                <td>{{ row.province }}</td>
                                                <td>{{ row.total.toLocaleString('zh-CN') }}</td>
                                                <td>{{ row.percentText }}</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                                <section class="regional-major-analysis-block national-major-analysis-block" aria-label="全国专业布局与产业发展匹配度分析">
                                    <div class="regional-major-analysis-head">
                                        <div>
                                            <h5>全国专业布局与产业发展匹配度分析</h5>
                                            <p>{{ nationalMajorMatchAnalysisStatusText }}</p>
                                        </div>
                                        <button
                                            type="button"
                                            class="regional-major-analysis-button"
                                            :disabled="nationalMajorMatchAnalysisLoading"
                                            @click="loadNationalMajorMatchAnalysis"
                                        >
                                            {{ nationalMajorMatchAnalysisLoading ? '生成中...' : '生成分析' }}
                                        </button>
                                    </div>
                                    <div class="regional-major-analysis-metrics">
                                        <span>地区：{{ nationalMajorAnalysisPack.task.province }}</span>
                                        <span>专业：{{ nationalMajorAnalysisPack.task.major }}</span>
                                        <span>院校：{{ nationalMajorAnalysisPack.schoolSupply.schoolCount.toLocaleString('zh-CN') }} 所</span>
                                        <span>岗位：{{ nationalMajorAnalysisPack.industryDemand.jobCount.toLocaleString('zh-CN') }} 个</span>
                                        <span>校均岗位：{{ nationalMajorAnalysisPack.industryDemand.jobsPerSchool }}</span>
                                    </div>
                                    <div v-if="nationalMajorMatchAnalysis?.content" class="regional-major-analysis-content">
                                        <p v-for="paragraph in nationalMajorMatchAnalysis.content.split(/\n+/).filter(Boolean)" :key="paragraph">
                                            {{ paragraph }}
                                        </p>
                                    </div>
                                    <details class="regional-major-analysis-json">
                                        <summary>查看发送给 AI 的结构化数据</summary>
                                        <pre>{{ JSON.stringify(nationalMajorAnalysisPack, null, 2) }}</pre>
                                    </details>
                                </section>
                            </section>
                            <section
                                v-if="topic.id === 'direction-segmentation'"
                                class="regional-major-analysis-block"
                                aria-label="省域专业布局与产业发展匹配度分析"
                            >
                                <div class="regional-major-analysis-head">
                                    <div>
                                        <h5>省域专业布局与产业发展匹配度分析</h5>
                                        <p>{{ regionalMajorMatchAnalysisStatusText }}</p>
                                    </div>
                                    <button
                                        type="button"
                                        class="regional-major-analysis-button"
                                        :disabled="regionalMajorMatchAnalysisLoading"
                                        @click="loadRegionalMajorMatchAnalysis"
                                    >
                                        {{ regionalMajorMatchAnalysisLoading ? '生成中...' : '生成分析' }}
                                    </button>
                                </div>
                                <div class="regional-major-analysis-controls" aria-label="省域专业布局与产业发展匹配度筛选">
                                    <label>
                                        <span>省份</span>
                                        <select
                                            v-model="selectedRegionalMajorAnalysisProvince"
                                            class="regional-major-analysis-select"
                                            :disabled="schoolMajorMapLoading || regionalMajorMatchAnalysisLoading"
                                            @change="handleRegionalMajorAnalysisProvinceChange"
                                        >
                                            <option v-for="province in regionalMajorAnalysisProvinceOptions" :key="province" :value="province">
                                                {{ province }}
                                            </option>
                                        </select>
                                    </label>
                                    <label>
                                        <span>专业</span>
                                        <select
                                            v-model.number="selectedSchoolMajorId"
                                            class="regional-major-analysis-select"
                                            :disabled="schoolMajorMapLoading || regionalMajorMatchAnalysisLoading"
                                            @change="handleSchoolMajorChange"
                                        >
                                            <option v-for="major in schoolMajorSelectableOptions" :key="major.id" :value="major.id">
                                                {{ major.title }}
                                            </option>
                                        </select>
                                    </label>
                                </div>
                                <div class="regional-major-analysis-metrics">
                                    <span>地区：{{ regionalMajorAnalysisPack.task.province }}</span>
                                    <span>专业：{{ regionalMajorAnalysisPack.task.major }}</span>
                                    <span>院校：{{ regionalMajorAnalysisPack.schoolSupply.schoolCount.toLocaleString('zh-CN') }} 所</span>
                                    <span>岗位：{{ regionalMajorAnalysisPack.industryDemand.jobCount.toLocaleString('zh-CN') }} 个</span>
                                    <span>校均岗位：{{ regionalMajorAnalysisPack.industryDemand.jobsPerSchool }}</span>
                                </div>
                                <div v-if="regionalMajorMatchAnalysis?.content" class="regional-major-analysis-content">
                                    <p v-for="paragraph in regionalMajorMatchAnalysis.content.split(/\n+/).filter(Boolean)" :key="paragraph">
                                        {{ paragraph }}
                                    </p>
                                </div>
                                <details class="regional-major-analysis-json">
                                    <summary>查看发送给 AI 的结构化数据</summary>
                                    <pre>{{ JSON.stringify(regionalMajorAnalysisPack, null, 2) }}</pre>
                                </details>
                            </section>
                            <figure v-if="topic.id === 'education-structure'" class="sample-type-chart education-pie-chart" aria-labelledby="education-pie-chart-title">
                                <figcaption>
                                    <span id="education-pie-chart-title">学历层次结构分布</span>
                                    <small>
                                        {{ educationDistributionScopeLabel }} · 样本数 {{ educationDistributionTotal.toLocaleString('zh-CN') }} 条 · {{ educationDistributionStatusText }}
                                    </small>
                                </figcaption>
                                <div class="education-pie-toolbar">
                                    <label>
                                        <span>岗位</span>
                                        <select
                                            v-model="selectedEducationTitle"
                                            class="talent-rank-title-select education-title-select"
                                            :disabled="educationDistributionLoading"
                                            aria-label="选择学历层次结构岗位"
                                            @change="loadEducationDistribution"
                                        >
                                            <option value="">全行业</option>
                                            <option v-for="option in educationTitleOptions" :key="option.title" :value="option.title">
                                                {{ option.title }}（{{ option.count.toLocaleString('zh-CN') }}）
                                            </option>
                                        </select>
                                    </label>
                                </div>
                                <div class="sample-type-pie-layout">
                                    <div
                                        class="sample-type-pie education-pie"
                                        :style="{ background: `conic-gradient(${educationPieGradient})` }"
                                        role="img"
                                        :aria-label="educationPieAriaLabel"
                                    >
                                        <div class="sample-type-pie-core">
                                            <strong>{{ educationDistributionTopItem.percent.toFixed(2) }}%</strong>
                                            <span>{{ educationDistributionTopItem.level }}</span>
                                        </div>
                                    </div>
                                    <div class="sample-type-legend education-pie-legend" aria-label="学历层次结构分布明细">
                                        <div v-for="item in educationDistributionItems" :key="item.level" class="sample-type-item education-pie-item">
                                            <span class="sample-type-dot" :style="{ backgroundColor: item.color }"></span>
                                            <span class="sample-type-name">{{ item.level }}</span>
                                            <span class="sample-type-count">{{ item.count.toLocaleString('zh-CN') }}</span>
                                            <span class="sample-type-percent">{{ item.percent.toFixed(2) }}%</span>
                                        </div>
                                    </div>
                                </div>
                            </figure>
                            <figure v-if="topic.id === 'experience-requirement'" class="sample-type-chart education-pie-chart" aria-labelledby="experience-pie-chart-title">
                                <figcaption>
                                    <span id="experience-pie-chart-title">整体经验要求</span>
                                    <small>
                                        {{ experienceDistributionScopeLabel }} · 样本数 {{ experienceDistributionTotal.toLocaleString('zh-CN') }} 条 · {{ experienceDistributionStatusText }}
                                    </small>
                                </figcaption>
                                <div class="education-pie-toolbar">
                                    <label>
                                        <span>岗位</span>
                                        <select
                                            v-model="selectedExperienceTitle"
                                            class="talent-rank-title-select education-title-select"
                                            :disabled="experienceDistributionLoading"
                                            aria-label="选择人才经验要求岗位"
                                            @change="loadExperienceDistribution"
                                        >
                                            <option value="">全行业</option>
                                            <option v-for="option in experienceTitleOptions" :key="option.title" :value="option.title">
                                                {{ option.title }}（{{ option.count.toLocaleString('zh-CN') }}）
                                            </option>
                                        </select>
                                    </label>
                                </div>
                                <div class="sample-type-pie-layout">
                                    <div
                                        class="sample-type-pie education-pie"
                                        :style="{ background: `conic-gradient(${experiencePieGradient})` }"
                                        role="img"
                                        :aria-label="experiencePieAriaLabel"
                                    >
                                        <div class="sample-type-pie-core">
                                            <strong>{{ experienceDistributionTopItem.percent.toFixed(2) }}%</strong>
                                            <span>{{ experienceDistributionTopItem.level }}</span>
                                        </div>
                                    </div>
                                    <div class="sample-type-legend education-pie-legend" aria-label="人才经验要求分布明细">
                                        <div v-for="item in experienceDistributionItems" :key="item.level" class="sample-type-item education-pie-item">
                                            <span class="sample-type-dot" :style="{ backgroundColor: item.color }"></span>
                                            <span class="sample-type-name">{{ item.level }}</span>
                                            <span class="sample-type-count">{{ item.count.toLocaleString('zh-CN') }}</span>
                                            <span class="sample-type-percent">{{ item.percent.toFixed(2) }}%</span>
                                        </div>
                                    </div>
                                </div>
                            </figure>
                            <figure v-if="topic.id === 'salary-treatment'" class="sample-type-chart salary-waterfall-chart" aria-labelledby="salary-waterfall-title">
                                <figcaption>
                                    <span id="salary-waterfall-title">整体薪资待遇情况</span>
                                    <small>
                                        {{ salaryDistributionScopeLabel }} · 样本数 {{ salaryDistributionTotal.toLocaleString('zh-CN') }} 条 · {{ salaryDistributionStatusText }}
                                    </small>
                                </figcaption>
                                <div class="education-pie-toolbar">
                                    <label>
                                        <span>省份</span>
                                        <select
                                            v-model="selectedSalaryProvince"
                                            class="talent-rank-title-select education-title-select"
                                            :disabled="salaryDistributionLoading || salaryTierLoading || regionOptionsLoading"
                                            aria-label="选择岗位薪资待遇省份"
                                            @change="handleSalaryProvinceChange"
                                        >
                                            <option value="">全国</option>
                                            <option v-for="province in provinceOptions" :key="province" :value="province">
                                                {{ province }}
                                            </option>
                                        </select>
                                    </label>
                                    <label>
                                        <span>岗位</span>
                                        <select
                                            v-model="selectedSalaryTitle"
                                            class="talent-rank-title-select education-title-select"
                                            :disabled="salaryDistributionLoading"
                                            aria-label="选择岗位薪资待遇岗位"
                                            @change="loadSalaryDistribution"
                                        >
                                            <option value="">全行业</option>
                                            <option v-for="option in salaryTitleOptions" :key="option.title" :value="option.title">
                                                {{ option.title }}（{{ option.count.toLocaleString('zh-CN') }}）
                                            </option>
                                        </select>
                                    </label>
                                </div>
                                <div class="salary-waterfall" role="img" :aria-label="`${salaryDistributionScopeLabel}整体薪资待遇瀑布图`">
                                    <div class="salary-waterfall-main">
                                        <span class="salary-waterfall-yaxis">岗位占比（%）</span>
                                        <div class="salary-waterfall-plot">
                                            <div
                                                v-for="bar in salaryWaterfallBars"
                                                :key="bar.level"
                                                class="salary-waterfall-col"
                                            >
                                                <div class="salary-waterfall-bar-wrap">
                                                    <span class="salary-waterfall-value" :style="{ bottom: 'calc(' + bar.end + '% + 4px)' }">{{ bar.percent.toFixed(2) }}%</span>
                                                    <div
                                                        class="salary-waterfall-bar"
                                                        :style="{ bottom: bar.start + '%', height: Math.max(bar.percent, 0.4) + '%' }"
                                                    ></div>
                                                </div>
                                                <span class="salary-waterfall-label">{{ bar.salaryLabel }}</span>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="salary-waterfall-xaxis">月薪范围（税前）</div>
                                </div>
                            </figure>
                            <div v-if="topic.id === 'salary-treatment'" class="talent-rank-table-wrap salary-tier-table-wrap" aria-label="各岗位薪酬梯度表格">
                                <p class="salary-tier-caption">各岗位薪资区间（{{ selectedSalaryProvince || '全国' }}，按经验梯度，年薪口径，{{ salaryTierStatusText }}）</p>
                                <table class="talent-rank-table salary-tier-table">
                                    <colgroup>
                                        <col class="salary-tier-col--title" />
                                        <col class="salary-tier-col--sal" />
                                        <col class="salary-tier-col--sal" />
                                        <col class="salary-tier-col--sal" />
                                        <col class="salary-tier-col--grow" />
                                        <col class="salary-tier-col--action" />
                                    </colgroup>
                                    <thead>
                                        <tr>
                                            <th>岗位</th>
                                            <th>入门薪酬（0-2年）</th>
                                            <th>成熟薪酬（3-5年）</th>
                                            <th>高级薪酬（5年+）</th>
                                            <th>成长周期（年）</th>
                                            <th>操作</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr v-for="row in salaryTierDisplayRows" :key="row.title">
                                            <td class="salary-tier-title">{{ row.title }}</td>
                                            <td>{{ row.entrySalary }}</td>
                                            <td>{{ row.midSalary }}</td>
                                            <td>{{ row.seniorSalary }}</td>
                                            <td>{{ row.growthYears }}</td>
                                            <td class="row-action-cell">
                                                <button type="button" class="row-delete-button" aria-label="删除薪酬梯度行" @click="removeSalaryTierRow(row.title)">
                                                    删除
                                                </button>
                                            </td>
                                        </tr>
                                        <tr class="talent-rank-add-row">
                                            <td colspan="6">
                                                <div class="talent-rank-add-action">
                                                    <span>添加新职业</span>
                                                    <select
                                                        class="talent-rank-title-select"
                                                        aria-label="添加薪酬梯度岗位"
                                                        @change="addSalaryTierRow"
                                                    >
                                                        <option value="">＋ 选择岗位添加</option>
                                                        <option v-for="title in salaryTierAddableTitles" :key="title" :value="title">
                                                            {{ title }}
                                                        </option>
                                                    </select>
                                                </div>
                                            </td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                            <div v-if="topic.jobGroupRows && topic.jobGroupRows.length" class="talent-rank-table-wrap job-group-table-wrap" aria-label="面向岗位群表格">
                                <table class="talent-rank-table job-group-table">
                                    <colgroup>
                                        <col class="job-group-table-col--type" />
                                        <col class="job-group-table-col--name" />
                                        <col class="job-group-table-col--duty" />
                                        <col class="job-group-table-col--task" />
                                        <col class="job-group-table-col--action" />
                                    </colgroup>
                                    <thead>
                                        <tr>
                                            <th>岗位类型</th>
                                            <th>岗位名称</th>
                                            <th>岗位职责</th>
                                            <th>岗位工作任务</th>
                                            <th>操作</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr v-for="row in getJobGroupRows(topic.jobGroupRows)" :key="row.key">
                                            <td class="job-group-table-type">
                                                <select
                                                    v-if="row.editable"
                                                    class="talent-rank-title-select job-group-type-select"
                                                    :class="{ 'is-selected': row.type }"
                                                    :value="row.type"
                                                    aria-label="选择岗位类型"
                                                    @change="event => updateJobGroupCustomRowType(row.customId, event)"
                                                >
                                                    <option value="">请选择类型</option>
                                                    <option v-for="type in jobGroupTypeOptions" :key="type" :value="type">
                                                        {{ type }}
                                                    </option>
                                                </select>
                                                <span v-else>{{ row.type }}</span>
                                            </td>
                                            <td class="job-group-table-name">
                                                <select
                                                    v-if="row.editable"
                                                    class="talent-rank-title-select job-group-title-select"
                                                    :class="{ 'is-selected': row.name }"
                                                    :value="row.name"
                                                    aria-label="选择岗位名称"
                                                    @change="event => updateJobGroupCustomRow(row.customId, event)"
                                                >
                                                    <option value="">请选择岗位</option>
                                                    <option v-for="name in getJobGroupNameOptions(row.type, row.name)" :key="name" :value="name">
                                                        {{ name }}
                                                    </option>
                                                </select>
                                                <span v-else>{{ row.name }}</span>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.responsibilities" :key="item">{{ item }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.tasks" :key="item">{{ item }}</li>
                                                </ol>
                                            </td>
                                            <td class="row-action-cell">
                                                <button type="button" class="row-delete-button" aria-label="删除岗位群行" @click="removeJobGroupRow(row)">
                                                    删除
                                                </button>
                                            </td>
                                        </tr>
                                        <tr class="talent-rank-add-row job-group-add-row">
                                            <td colspan="5">
                                                <div class="talent-rank-add-action">
                                                    <button type="button" class="talent-rank-add-button" aria-label="新增面向岗位群行" @click="addJobGroupRow">
                                                        +
                                                    </button>
                                                    <span>添加新职业</span>
                                                </div>
                                            </td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                            <div v-if="topic.id === 'knowledge-requirement'" class="talent-rank-table-wrap job-capability-table-wrap" aria-label="岗位能力要求表格">
                                <table class="talent-rank-table job-capability-table">
                                    <colgroup>
                                        <col class="job-capability-col--type" />
                                        <col class="job-capability-col--name" />
                                        <col class="job-capability-col--req" />
                                        <col class="job-capability-col--req" />
                                        <col class="job-capability-col--req" />
                                        <col class="job-capability-col--cert" />
                                        <col class="job-capability-col--action" />
                                    </colgroup>
                                    <thead>
                                        <tr>
                                            <th>岗位类型</th>
                                            <th>岗位名称</th>
                                            <th>知识要求</th>
                                            <th>技能要求</th>
                                            <th>素养要求</th>
                                            <th>证书要求</th>
                                            <th>操作</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr v-for="row in jobCapabilityDisplayRows" :key="row.key">
                                            <td class="job-capability-type">{{ row.type }}</td>
                                            <td class="job-capability-name">
                                                <span>{{ row.name }}</span>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.knowledge" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.skills" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.qualities" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td class="job-capability-cert">{{ stripCapabilitySourceLabel(row.certificates) }}</td>
                                            <td class="row-action-cell">
                                                <button type="button" class="row-delete-button" aria-label="删除岗位能力行" @click="removeJobCapabilityRow(row)">
                                                    删除
                                                </button>
                                            </td>
                                        </tr>
                                        <tr class="talent-rank-add-row job-group-add-row">
                                            <td colspan="7">
                                                <div class="talent-rank-add-action">
                                                    <span>添加新职业</span>
                                                    <select
                                                        class="talent-rank-title-select"
                                                        aria-label="添加岗位能力行"
                                                        @change="addJobCapabilityRow"
                                                    >
                                                        <option value="">＋ 选择岗位添加</option>
                                                        <option v-for="name in jobCapabilityAddableTitles" :key="name" :value="name">
                                                            {{ name }}
                                                        </option>
                                                    </select>
                                                </div>
                                            </td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                            <div v-if="topic.id === 'skill-requirement'" class="talent-rank-table-wrap job-skill-table-wrap" aria-label="岗位技能要求表格">
                                <table class="talent-rank-table job-skill-table">
                                    <colgroup>
                                        <col class="job-skill-col--name" />
                                        <col class="job-skill-col--mod" />
                                        <col class="job-skill-col--mod" />
                                        <col class="job-skill-col--mod" />
                                        <col class="job-skill-col--mod" />
                                        <col class="job-skill-col--mod" />
                                        <col class="job-skill-col--action" />
                                    </colgroup>
                                    <thead>
                                        <tr>
                                            <th>岗位名称</th>
                                            <th>飞行操作技能</th>
                                            <th>维修调试技能</th>
                                            <th>数据处理技能</th>
                                            <th>行业应用技能</th>
                                            <th>软技能</th>
                                            <th>操作</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr v-for="row in jobSkillDisplayRows" :key="row.key">
                                            <td class="job-skill-name">
                                                <span>{{ row.name }}</span>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.flightSkills" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.maintainSkills" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.dataSkills" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.industrySkills" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.softSkills" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td class="row-action-cell">
                                                <button type="button" class="row-delete-button" aria-label="删除岗位技能行" @click="removeJobSkillRow(row)">
                                                    删除
                                                </button>
                                            </td>
                                        </tr>
                                        <tr class="talent-rank-add-row job-group-add-row">
                                            <td colspan="7">
                                                <div class="talent-rank-add-action">
                                                    <span>添加新职业</span>
                                                    <select
                                                        class="talent-rank-title-select"
                                                        aria-label="添加岗位技能行"
                                                        @change="addJobSkillRow"
                                                    >
                                                        <option value="">＋ 选择岗位添加</option>
                                                        <option v-for="name in jobSkillAddableTitles" :key="name" :value="name">
                                                            {{ name }}
                                                        </option>
                                                    </select>
                                                </div>
                                            </td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                            <div v-if="topic.id === 'quality-requirement'" class="talent-rank-table-wrap job-quality-table-wrap" aria-label="岗位素养要求表格">
                                <table class="talent-rank-table job-quality-table">
                                    <colgroup>
                                        <col class="job-quality-col--name" />
                                        <col class="job-quality-col--mod" />
                                        <col class="job-quality-col--mod" />
                                        <col class="job-quality-col--mod" />
                                        <col class="job-quality-col--mod" />
                                        <col class="job-quality-col--mod" />
                                        <col class="job-quality-col--action" />
                                    </colgroup>
                                    <thead>
                                        <tr>
                                            <th>岗位名称</th>
                                            <th>安全意识</th>
                                            <th>责任心</th>
                                            <th>严谨细致</th>
                                            <th>抗压能力</th>
                                            <th>团队协作</th>
                                            <th>操作</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr v-for="row in jobQualityDisplayRows" :key="row.key">
                                            <td class="job-quality-name">
                                                <span>{{ row.name }}</span>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.safety" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.responsibility" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.rigor" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.resilience" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td>
                                                <ol class="job-group-point-list">
                                                    <li v-for="item in row.teamwork" :key="item">{{ stripCapabilitySourceLabel(item) }}</li>
                                                </ol>
                                            </td>
                                            <td class="row-action-cell">
                                                <button type="button" class="row-delete-button" aria-label="删除岗位素养行" @click="removeJobQualityRow(row)">
                                                    删除
                                                </button>
                                            </td>
                                        </tr>
                                        <tr class="talent-rank-add-row job-group-add-row">
                                            <td colspan="7">
                                                <div class="talent-rank-add-action">
                                                    <span>添加新职业</span>
                                                    <select
                                                        class="talent-rank-title-select"
                                                        aria-label="添加岗位素养行"
                                                        @change="addJobQualityRow"
                                                    >
                                                        <option value="">＋ 选择岗位添加</option>
                                                        <option v-for="name in jobQualityAddableTitles" :key="name" :value="name">
                                                            {{ name }}
                                                        </option>
                                                    </select>
                                                </div>
                                            </td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                            <figure v-if="topic.sampleProvinceChart" class="sample-province-chart" aria-labelledby="sample-province-chart-title">
                                <figcaption>
                                    <span id="sample-province-chart-title">图1-1 样本企业省份分布（前12位）</span>
                                    <small>数据来源：锐思数据库 resset_lecocompinduinfo，本机 MySQL 实时核验 {{ provinceEnterpriseTotalCount.toLocaleString('zh-CN') }} 条；{{ sampleDistributionStatusText }}</small>
                                </figcaption>
                                <div class="sample-province-bars" role="img" aria-label="样本企业省份分布柱状图，广东省24897家、山东省14036家、江苏省12523家、四川省10221家、北京市10008家、陕西省9907家。">
                                    <div v-for="item in topProvinceEnterpriseCounts" :key="item.province" class="sample-province-row">
                                        <span class="sample-province-name">{{ item.province }}</span>
                                        <div class="sample-province-track">
                                            <span class="sample-province-bar" :style="{ width: `${(item.count / provinceEnterpriseMaxCount) * 100}%` }"></span>
                                        </div>
                                        <span class="sample-province-value">{{ item.count.toLocaleString('zh-CN') }}</span>
                                    </div>
                                </div>
                            </figure>
                            <figure v-if="topic.sampleProvinceChart" class="sample-type-chart" aria-labelledby="sample-type-chart-title">
                                <figcaption>
                                    <span id="sample-type-chart-title">图1-2 样本企业类型分布（按企业登记类型归并）</span>
                                    <small>按 CompType 字段实时归并为国有、私营、外资、港澳台等类型，共 {{ enterpriseTypeTotalCount.toLocaleString('zh-CN') }} 条。</small>
                                </figcaption>
                                <div class="sample-type-pie-layout">
                                    <div
                                        class="sample-type-pie"
                                        :style="{ background: `conic-gradient(${enterpriseTypePieGradient})` }"
                                        role="img"
                                        aria-label="企业类型分布饼图：私营及个体企业占比最高，其他内资企业次之。"
                                    >
                                        <div class="sample-type-pie-core">
                                            <strong>{{ enterpriseTypeDistribution[0]?.percent.toFixed(2) }}%</strong>
                                            <span>私营及个体</span>
                                        </div>
                                    </div>
                                    <div class="sample-type-legend" aria-label="企业类型分布明细">
                                        <div v-for="item in enterpriseTypeDistribution" :key="item.category" class="sample-type-item">
                                            <span class="sample-type-dot" :style="{ backgroundColor: item.color }"></span>
                                            <span class="sample-type-name">{{ item.category }}</span>
                                            <span class="sample-type-count">{{ item.count.toLocaleString('zh-CN') }}</span>
                                            <span class="sample-type-percent">{{ item.percent.toFixed(2) }}%</span>
                                        </div>
                                    </div>
                                </div>
                            </figure>
                            <section v-if="topic.sampleProvinceChart" class="industry-chain-explorer" aria-labelledby="industry-chain-title">
                                <div class="industry-chain-head">
                                    <div>
                                        <h5 id="industry-chain-title">图1-3 无人机产业链样本企业互动结构图</h5>
                                        <p>
                                            数据实时读取 Chain、Industry、CompNm 字段；多环节企业按标签分别计入上游、中游、下游。
                                        </p>
                                    </div>
                                    <div class="industry-chain-actions">
                                        <label class="industry-chain-download-toggle export-hidden-on-print">
                                            <input
                                                v-model="exportExpandAllIndustryLayers"
                                                type="checkbox"
                                            >
                                            <span>展开在下载里</span>
                                        </label>
                                        <button type="button" :disabled="industryChainLoading" @click="loadIndustryChain(true)">
                                            {{ industryChainLoading ? '查询中' : '刷新数据' }}
                                        </button>
                                    </div>
                                </div>

                                <div v-if="industryChainLoading && !industryChainData" class="industry-chain-body industry-chain-skeleton" aria-busy="true" aria-label="正在实时查询本地数据库,请稍候">
                                    <div class="industry-chain-summary">
                                        <span class="skeleton-pill"></span>
                                        <span class="skeleton-pill"></span>
                                        <span class="skeleton-pill"></span>
                                        <span class="skeleton-pill"></span>
                                    </div>
                                    <div class="industry-chain-layers">
                                        <article v-for="layer in 3" :key="`skeleton-${layer}`" class="industry-chain-layer">
                                            <div class="industry-chain-layer-head industry-chain-layer-head--skeleton">
                                                <span class="skeleton-pill skeleton-pill--narrow"></span>
                                                <span class="skeleton-pill skeleton-pill--strong"></span>
                                                <span class="skeleton-pill skeleton-pill--narrow"></span>
                                            </div>
                                            <div class="industry-chain-nodes">
                                                <div v-for="n in 11" :key="`skeleton-${layer}-${n}`" class="industry-chain-node industry-chain-node--skeleton">
                                                    <span class="skeleton-pill skeleton-pill--name"></span>
                                                    <span class="skeleton-pill skeleton-pill--count"></span>
                                                </div>
                                            </div>
                                        </article>
                                    </div>
                                    <p class="industry-chain-skeleton-hint">正在实时查询本地数据库...</p>
                                </div>
                                <div v-else-if="industryChainError && !industryChainData" class="industry-chain-message error">
                                    {{ industryChainError }}
                                </div>
                                <div v-else-if="industryChainData" class="industry-chain-body">
                                    <div class="industry-chain-summary">
                                        <span>样本企业数量 {{ industryChainData.physicalTotalCount.toLocaleString('zh-CN') }} 家</span>
                                        <span>分层企业数量 {{ industryChainData.totalCount.toLocaleString('zh-CN') }} 家次</span>
                                        <span>未标注企业数量 {{ industryChainData.unknownCount.toLocaleString('zh-CN') }} 家</span>
                                        <span>{{ industryChainData.generatedAt }}</span>
                                    </div>

                                    <div class="industry-chain-layers" role="list" aria-label="无人机产业链上中下游结构">
                                        <article
                                            v-for="layer in industryChainData.layers"
                                            :key="layer.key"
                                            class="industry-chain-layer"
                                            :class="{ active: activeIndustryChainLayer === layer.key }"
                                            role="listitem"
                                        >
                                            <div class="industry-chain-layer-head">
                                                <button type="button" class="industry-chain-layer-title" @click="activeIndustryChainLayer = layer.key">
                                                    <span>{{ layer.key }}</span>
                                                    <strong>企业数量 {{ layer.count.toLocaleString('zh-CN') }} 家</strong>
                                                    <small>{{ layer.percent.toFixed(2) }}%</small>
                                                </button>
                                            </div>
                                            <div class="industry-chain-nodes">
                                                <div
                                                    v-for="item in layer.items"
                                                    :key="`${layer.key}-${item.name}`"
                                                    class="industry-chain-node"
                                                    :class="{ expanded: isIndustryNodeExpanded(layer.key, item.name) }"
                                                    @mouseenter="expandIndustryNode(layer.key, item.name)"
                                                    @mouseleave="collapseIndustryNode(layer.key, item.name)"
                                                    @focusin="expandIndustryNode(layer.key, item.name)"
                                                    @focusout="collapseIndustryNode(layer.key, item.name)"
                                                >
                                                    <button
                                                        type="button"
                                                        :aria-expanded="isIndustryNodeExpanded(layer.key, item.name)"
                                                        @click.prevent="expandIndustryNode(layer.key, item.name)"
                                                    >
                                                        <span>{{ item.name }}</span>
                                                        <strong>{{ item.count.toLocaleString('zh-CN') }} 家</strong>
                                                    </button>
                                                    <transition name="industry-node">
                                                        <div v-if="isIndustryNodeExpanded(layer.key, item.name)" class="industry-chain-companies">
                                                            <span v-for="company in item.companies" :key="`${layer.key}-${item.name}-${company}`">
                                                                {{ company }}
                                                            </span>
                                                            <em v-if="!item.companies.length">暂无代表企业样例</em>
                                                        </div>
                                                    </transition>
                                                </div>
                                            </div>
                                        </article>
                                    </div>
                                </div>
                            </section>
                            <figure
                                v-if="topic.id === 'industry-chain-analysis'"
                                class="industry-chain-figure"
                                aria-labelledby="industry-chain-figure-title"
                            >
                                <h5 id="industry-chain-figure-title">图表2:无人机产业链</h5>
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
                                <figcaption>资料来源:行业公开资料整理(前瞻产业研究院、中商产业研究院、中国信通院等)</figcaption>
                            </figure>
                            <div v-if="topic.id === 'regional-background'" class="regional-map-inline">
                                <div
                                    class="regional-map-host"
                                    data-regional-map-host
                                    aria-label="陕西省各地市低空经济行业发展特点示意地图"
                                ></div>
                                <div class="export-download-bar export-download-bar--regional" data-export-bar data-regional-download-panel>
                                    <button
                                        type="button"
                                        class="export-download-summary"
                                        :aria-expanded="regionalDownloadPanelOpen"
                                        aria-controls="regional-background-download-checkbox-list"
                                        @click="toggleRegionalDownloadPanel('regional-background')"
                                    >
                                        <span>下载内容（区域背景）：{{ regionalDownloadSummary }}</span>
                                        <span class="export-download-summary-caret" aria-hidden="true">⌄</span>
                                    </button>
                                    <button
                                        type="button"
                                        class="export-download-button"
                                        :disabled="!regionalDownloadScopes.length"
                                        title="确定所选区域信息，下载报告时将按保存顺序插入区域表"
                                        @click="saveRegionalDownloadScopes"
                                    >
                                        <span aria-hidden="true">↓</span>
                                        确定
                                    </button>
                                    <div
                                        v-if="regionalDownloadPanelOpen"
                                        id="regional-background-download-checkbox-list"
                                        class="export-download-checkbox-list"
                                        role="group"
                                        aria-label="选择要下载的区域信息"
                                    >
                                        <label v-for="opt in PROVINCE_DOWNLOAD_OPTIONS" :key="opt.value" class="export-download-checkbox-item">
                                            <input v-model="regionalDownloadScopes" type="checkbox" :value="opt.value">
                                            <span>{{ opt.label }}</span>
                                        </label>
                                    </div>
                                </div>
                            </div>
                            <div v-if="topic.id === 'regional-layout'" class="regional-industry-map-inline">
                                <div class="regional-industry-map-status">
                                    <span v-if="regionalIndustryMapLoading">正在实时查询地区企业数据...</span>
                                    <span v-else-if="regionalIndustryMapError">实时查询失败：{{ regionalIndustryMapError }}</span>
                                    <span v-else-if="regionalIndustryMapData">
                                        数据来源：锐思数据库，样本企业 {{ regionalIndustryMapData.total.toLocaleString('zh-CN') }} 家，更新时间 {{ regionalIndustryMapData.generatedAt }}
                                    </span>
                                </div>
                                <div
                                    class="regional-map-host regional-industry-map-host"
                                    data-regional-industry-map-host
                                    aria-label="区域低空经济产业发展规模与布局地图"
                                ></div>
                                <div class="export-download-bar export-download-bar--regional" data-export-bar data-regional-download-panel>
                                    <button
                                        type="button"
                                        class="export-download-summary"
                                        :aria-expanded="enterpriseTypeDownloadPanelOpen"
                                        aria-controls="enterprise-type-download-checkbox-list"
                                        @click="toggleRegionalDownloadPanel('enterprise-type')"
                                    >
                                        <span>下载内容（企业类型构成）：{{ enterpriseTypeDownloadSummary }}</span>
                                        <span class="export-download-summary-caret" aria-hidden="true">⌄</span>
                                    </button>
                                    <button
                                        type="button"
                                        class="export-download-button"
                                        :disabled="!enterpriseTypeDownloadScopes.length"
                                        title="确定所选地区，下载报告时仅插入所选地区企业类型构成表"
                                        @click="saveEnterpriseTypeDownloadScopes"
                                    >
                                        <span aria-hidden="true">↓</span>
                                        确定
                                    </button>
                                    <div
                                        v-if="enterpriseTypeDownloadPanelOpen"
                                        id="enterprise-type-download-checkbox-list"
                                        class="export-download-checkbox-list"
                                        role="group"
                                        aria-label="选择要下载的地区企业类型构成"
                                    >
                                        <label v-for="opt in PROVINCE_DOWNLOAD_OPTIONS" :key="opt.value" class="export-download-checkbox-item">
                                            <input v-model="enterpriseTypeDownloadScopes" type="checkbox" :value="opt.value">
                                            <span>{{ opt.label }}</span>
                                        </label>
                                    </div>
                                </div>
                            </div>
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
                                    aria-label="全国无人机产业岗位需求总量地图"
                                ></div>
                            </div>
                            <section
                                v-if="topic.id === 'demand-gap'"
                                class="talent-rank-panel"
                                aria-labelledby="talent-rank-title-main"
                            >
                                <header class="talent-rank-head">
                                    <div>
                                        <span class="talent-rank-kicker">岗位对比</span>
                                        <h5 id="talent-rank-title-main">岗位需求量对比表</h5>
                                    </div>
                                    <span class="talent-rank-scope">{{ talentRankScopeLabel }}</span>
                                </header>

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
                                                <th colspan="2">
                                                    <div class="talent-rank-region-head" aria-label="岗位需求对比区域筛选">
                                                        <span>院校所在区域</span>
                                                        <div class="talent-rank-region-filters">
                                                            <label>
                                                                <span>省份</span>
                                                                <select v-model="selectedProvince" :disabled="regionOptionsLoading" @change="handleProvinceChange">
                                                                    <option value="">全国</option>
                                                                    <option v-for="province in provinceOptions" :key="province" :value="province">
                                                                        {{ province }}
                                                                    </option>
                                                                </select>
                                                            </label>
                                                            <label>
                                                                <span>城市</span>
                                                                <select v-model="selectedCity" :disabled="!selectedProvince || regionOptionsLoading" @change="handleCityChange">
                                                                    <option value="">整省汇总</option>
                                                                    <option v-for="city in cityOptions" :key="city" :value="city">
                                                                        {{ city }}
                                                                    </option>
                                                                </select>
                                                            </label>
                                                        </div>
                                                    </div>
                                                </th>
                                                <th rowspan="2">操作</th>
                                            </tr>
                                            <tr>
                                                <th>需求量</th>
                                                <th>排序</th>
                                                <th>需求量</th>
                                                <th>排序</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="row in talentRankRows" :key="row.key">
                                                <td>
                                                    <span>{{ row.title }}</span>
                                                </td>
                                                <td>{{ formatDemandCount(row.nationalCount) }}</td>
                                                <td>{{ formatDemandRank(row.nationalRank) }}</td>
                                                <td>{{ formatDemandCount(row.regionalCount) }}</td>
                                                <td>{{ formatDemandRank(row.regionalRank) }}</td>
                                                <td class="row-action-cell">
                                                    <button type="button" class="row-delete-button" aria-label="删除岗位需求行" @click="removeTalentRankRow(row)">
                                                        删除
                                                    </button>
                                                </td>
                                            </tr>
                                            <tr class="talent-rank-add-row">
                                                <td colspan="6">
                                                    <div class="talent-rank-add-action">
                                                        <span>添加新职业</span>
                                                        <select
                                                            class="talent-rank-title-select"
                                                            aria-label="新增岗位需求对比行"
                                                            @change="addTalentRankRow"
                                                        >
                                                            <option value="">＋ 选择岗位添加</option>
                                                            <option v-for="title in talentRankAddableTitles" :key="title" :value="title">
                                                                {{ title }}
                                                            </option>
                                                        </select>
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
                                aria-labelledby="region-projects-title-main"
                            >
                                <header class="region-projects-head">
                                    <div>
                                        <span class="region-projects-kicker">区域筛选</span>
                                        <h5 id="region-projects-title-main">重点投融资项目库</h5>
                                    </div>
                                    <button type="button" class="region-projects-clear" @click="clearRegionProjectFilters">
                                        清除筛选
                                    </button>
                                </header>

                                <div class="region-projects-filters region-projects-filters--two" aria-label="省市二级联动筛选">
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
                                </div>

                                <div class="region-projects-status">
                                    <strong>当前结果: {{ regionProjectScopeLabel }}</strong>
                                    <span>按投资规模降序，未披露项目排末尾</span>
                                </div>

                                <div v-if="regionProjectsLoading" class="region-projects-message">正在查询...</div>
                                <div v-else-if="regionProjectsError" class="region-projects-message is-error">
                                    查询失败:{{ regionProjectsError }}；已自动降级到静态数据。
                                </div>

                                <div v-if="!regionProjectsLoading && !topRegionProjects.length" class="region-projects-message">
                                    该区域暂无项目数据
                                </div>

                                <div v-else class="region-projects-table-wrap">
                                    <table class="region-projects-table">
                                        <thead>
                                            <tr>
                                                <th>序号</th>
                                                <th>项目名称</th>
                                                <th>关注领域</th>
                                                <th>总投资(万元)</th>
                                                <th>投资方</th>
                                                <th>年份</th>
                                                <th>项目所在地</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="(project, index) in topRegionProjects" :key="`${project.enterName}-${project.tradeDate}-${index}`">
                                                <td>{{ index + 1 }}</td>
                                                <td>
                                                    <strong>{{ project.enterName || '未披露企业' }}</strong>
                                                </td>
                                                <td>{{ getProjectFocusArea(project) }}</td>
                                                <td>
                                                    <span class="region-projects-amount" :class="`tier-${project.invAmountTier || '未披露'}`">
                                                        {{ formatRegionProjectAmountWanyuan(project) }}
                                                    </span>
                                                </td>
                                                <td>{{ project.investors || '—' }}</td>
                                                <td>{{ project.year || formatProjectYear(project.tradeDate) }}</td>
                                                <td>{{ getProjectShortLocation(project) }}</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>

                                <p class="region-projects-note">
                                    注:总投资(万元)由原始投资金额按"万元"折算,多笔合并自动累加,模糊金额/未披露按区间估值,排序在精确金额项目之后。数据来源:锐思企业投融资数据库 lengjing.resset_lecoinvfina,共 4713 条。
                                </p>
                            </section>
                            <div v-for="table in topic.policyTables" :key="table.title" class="policy-layout-block">
                                <h5>{{ table.title }}</h5>
                                <div class="policy-entry-list" :aria-label="`${table.title}政策清单`">
                                    <article
                                        v-for="row in sortedPolicyRows(table.rows)"
                                        :key="`${table.title}-${row.publishDate}-${row.title}`"
                                        class="policy-entry"
                                    >
                                        <p class="policy-entry-narrative">
                                            <span>{{ formatPolicyNarrativePrefix(row) }}</span>
                                            <a
                                                v-for="link in getPolicyLinks(row)"
                                                :key="`${row.title}-${link.url}`"
                                                class="policy-source-bubble"
                                                :href="link.url"
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                :aria-label="buildPolicyLinkLabel(row, link)"
                                                :title="buildPolicyLinkLabel(row, link)"
                                            >
                                                <span aria-hidden="true"></span>
                                            </a>
                                            <span>{{ formatPolicyNarrativeSuffix(row) }}</span>
                                        </p>
                                    </article>
                                </div>
                                <p class="policy-paragraph">
                                    {{ buildPolicySummary(table.title) }}
                                </p>
                            </div>

                            <section
                                v-for="subtopic in topic.children"
                                :id="subtopic.id"
                                :key="subtopic.id"
                                class="report-section section-level-4"
                                data-report-section
                            >
                                <h5>{{ subtopic.title }}</h5>
                                <div v-if="subtopic.htmlContent" class="dify-content" v-html="subtopic.htmlContent"></div>
                                <div v-else-if="subtopic.htmlLoading" class="dify-content dify-content--loading" aria-busy="true">
                                    <p class="dify-loading-hint">正在调用 AI 工作流生成「{{ subtopic.title }}」分析…</p>
                                    <div class="dify-skeleton">
                                        <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--heading"></span>
                                        <span class="skeleton-pill dify-skeleton-line"></span>
                                        <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                        <span class="skeleton-pill dify-skeleton-line"></span>
                                        <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                    </div>
                                </div>
                                <div v-else-if="subtopic.htmlError" class="dify-content dify-content--error">
                                    <p class="report-paragraph">AI 工作流调用失败：{{ subtopic.htmlError }}。已保留原占位文字。</p>
                                    <p v-for="paragraph in subtopic.paragraphs" :key="paragraph" class="report-paragraph">
                                        {{ paragraph }}
                                    </p>
                                </div>
                                <template v-else>
                                    <p v-for="paragraph in subtopic.paragraphs" :key="paragraph" class="report-paragraph">
                                        {{ paragraph }}
                                    </p>
                                </template>
                            </section>
                        </section>
                    </section>
                </section>
            </article>
        </main>
    </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import {
    getDifyApplicationFieldEndpoint,
    getDifySectionEndpoint,
    getIndustryChainEndpoint,
    getMacroBackgroundEndpoint,
    getMacroBackgroundStreamEndpoint,
    getPolicyContentBaseUrl,
    getPolicyStoreEndpoint,
    getRegionalIndustryMapEndpoint,
    getSampleDistributionEndpoint,
    getSurveyPurposeEndpoint,
    getTalentDemandMapEndpoint
} from '@/talent-demand-report/policyContentApi';
import nationalRegionTop10 from '../../../../generated/region_projects/national_top10.json';
import regionProvinceOptions from '../../../../generated/region_projects/province_options.json';
import chinaProvincesGeo from './assets/china-provinces.geojson?raw';
import shaanxiStandaloneHtml from './assets/shaanxi-low-altitude-economy-map-standalone.html?raw';
import {
    generatedBasicInfoItems,
    generatedMacroBackgroundParagraphs,
    generatedMacroBackgroundPolicyTables,
    generatedReportSections
} from './generated_report_content';
import {
    majorDemandSupplements,
    regionalMajorSupplements
} from './data/regionalMajorSupplements';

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

interface JobGroupRow {
    type: string;
    name: string;
    responsibilities: string[];
    tasks: string[];
}

interface JobGroupDisplayRow extends JobGroupRow {
    key: string;
    baseName?: string;
    editable?: boolean;
    customId?: number;
    demandSortCount?: number;
}

interface ReportNode {
    id: string;
    title: string;
    level: number;
    paragraphs?: string[];
    policyTables?: PolicyTable[];
    jobGroupRows?: JobGroupRow[];
    sampleProvinceChart?: boolean;
    htmlContent?: string;
    htmlLoading?: boolean;
    htmlError?: string;
    children: ReportNode[];
}

interface ProvinceEnterpriseCount {
    province: string;
    count: number;
}

interface EnterpriseTypeDistribution {
    category: string;
    count: number;
    percent: number;
    color: string;
}

interface SampleDistributionData {
    generatedAt?: string;
    total: number;
    provinces: ProvinceEnterpriseCount[];
    enterpriseTypes: EnterpriseTypeDistribution[];
}

interface SampleDistributionResponse {
    ok: boolean;
    data?: SampleDistributionData;
    error?: string;
}

interface RegionalIndustryType {
    category: string;
    count: number;
    percent: number;
    color: string;
}

interface RegionalIndustryProvince {
    province: string;
    count: number;
    percent: number;
    enterpriseTypes: RegionalIndustryType[];
}

interface RegionalIndustryMapData {
    generatedAt: string;
    total: number;
    provinces: RegionalIndustryProvince[];
}

interface RegionalIndustryMapResponse {
    ok: boolean;
    data?: RegionalIndustryMapData;
    error?: string;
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
    unmappedCount: number;
    note: string;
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

type SchoolMajorType = '中等职业学校' | '高职专科' | '职业本科' | '普通本科';
type SchoolMajorLevel = '全层次' | '本科' | '职本' | '高职' | '中职';

interface SchoolMajorProvince {
    province: string;
    total: number;
    breakdown: Record<SchoolMajorType, number>;
}

interface SchoolMajorFilter {
    majorId: number;
    majorTitle: string;
}

interface SchoolMajorOption {
    id: number;
    title: string;
    schoolCount: number;
    level?: string;
    code?: string;
    category?: string;
    degree?: string;
    majorIds?: number[];
    isAggregate?: boolean;
}

interface SchoolMajorMapData {
    updatedAt?: string;
    filter: SchoolMajorFilter | null;
    provinces: SchoolMajorProvince[];
    nationalTotal: number;
    unclassifiedCount: number;
    majors: SchoolMajorOption[];
}

interface SchoolMajorMapResponse {
    success?: boolean;
    filter?: { major_id?: number; major_title?: string } | null;
    provinces?: Array<Partial<SchoolMajorProvince> & { breakdown?: Partial<Record<SchoolMajorType, number>> }>;
    national_total?: number;
    unclassified_count?: number;
    majors?: Array<Partial<SchoolMajorOption> & { school_count?: number; level?: string }>;
    updated_at?: string;
    error?: string;
}

interface SchoolMajorChartTableRow {
    key: string;
    province: string;
    total: number;
    percentText: string;
    isSummary?: boolean;
}

interface RegionalMajorMatchAnalysisData {
    content: string;
    cacheKey?: string;
    cached?: boolean;
    generatedAt?: string;
}

interface RegionalMajorMatchAnalysisResponse {
    ok: boolean;
    data?: RegionalMajorMatchAnalysisData;
    error?: string;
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

interface TalentDemandRankResponse {
    ok: boolean;
    data?: TalentDemandRankData;
    error?: string;
}

interface TalentDemandRankRow {
    key: string;
    title: string;
    baseTitle?: string;
    nationalCount: number | null;
    nationalRank: number | null;
    regionalCount: number | null;
    regionalRank: number | null;
    editable?: boolean;
    customId?: number;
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

interface SurveyPurposeResponse {
    ok: boolean;
    data?: {
        text?: string;
    };
    error?: string;
}

interface IndustryChainItem {
    name: string;
    count: number;
    companies: string[];
}

interface IndustryChainLayer {
    key: string;
    title: string;
    count: number;
    percent: number;
    items: IndustryChainItem[];
}

interface IndustryChainData {
    generatedAt: string;
    totalCount: number;
    physicalTotalCount: number;
    unknownCount: number;
    countingNote: string;
    layers: IndustryChainLayer[];
}

interface IndustryChainResponse {
    ok: boolean;
    data?: IndustryChainData;
    error?: string;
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
const industryChainData = ref<IndustryChainData | null>(null);
const industryChainLoading = ref(false);
const industryChainError = ref('');
const activeIndustryChainLayer = ref('中游');
const expandedIndustryNode = ref('');
const exportingReport = ref(false);
const exportExpandAllIndustryLayers = ref(false);
const industryChainFigureStages: IndustryChainFigureStage[] = [
    {
        key: 'upstream',
        title: '上游',
        cards: [
            {
                title: '关键原材料',
                groups: [
                    { title: '金属原材料', items: [{ name: '钢材', count: '2,437 家' }, { name: '镁铝合金', count: '13 家' }, { name: '铝合金', count: '340 家' }] },
                    { title: '复合材料', items: [{ name: '树脂基', count: '3,128 家' }, { name: '陶瓷基', count: '11,780 家' }, { name: '金属基', count: '24,927 家' }, { name: '碳纤维', count: '1,633 家' }] }
                ]
            },
            {
                title: '电子基础材料',
                groups: [
                    { title: '半导体材料', items: ['硅片', '封装材料', '电子陶瓷'] },
                    { title: '电路与屏蔽', items: ['覆铜板', '铜箔', '电磁屏蔽材料'] }
                ]
            },
            {
                title: '能源材料',
                groups: [
                    { title: '电池材料', items: ['正负极材料', '隔膜', '电解液'] }
                ]
            },
            {
                title: '工艺与辅材',
                groups: [
                    { title: '成型工艺', items: ['模具', '胶粘剂', '预浸料'] }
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
const fallbackIndustryChainData: IndustryChainData = {
    generatedAt: '本地兜底数据',
    totalCount: 111672,
    physicalTotalCount: 96384,
    unknownCount: 1685,
    countingNote: '实时产业链接口不可用时展示的本地兜底数据。',
    layers: [
        {
            key: '上游',
            title: '上游',
            count: 24682,
            percent: 22.1,
            items: [
                { name: '电池', count: 8736, companies: ['动力电池企业', '储能材料企业', '电源管理企业'] },
                { name: '电机', count: 6412, companies: ['电机制造企业', '动力系统企业', '电子元器件企业'] },
                { name: '飞控导航', count: 5124, companies: ['飞控系统企业', '导航设备企业', '传感器企业'] },
                { name: '激光雷达', count: 4410, companies: ['雷达载荷企业', '测绘设备企业', '光电设备企业'] }
            ]
        },
        {
            key: '中游',
            title: '中游',
            count: 35168,
            percent: 31.5,
            items: [
                { name: '民用无人机', count: 15842, companies: ['无人机整机制造企业', '工业无人机企业', '消费级无人机企业'] },
                { name: '飞控导航', count: 9316, companies: ['飞控集成企业', '导航控制企业', '系统集成企业'] },
                { name: '航摄相机', count: 5732, companies: ['航摄载荷企业', '影像设备企业', '云台设备企业'] },
                { name: '动力系统', count: 4278, companies: ['电调企业', '螺旋桨企业', '动力总成企业'] }
            ]
        },
        {
            key: '下游',
            title: '下游',
            count: 51822,
            percent: 46.4,
            items: [
                { name: '农林植保', count: 18346, companies: ['农业服务企业', '植保作业企业', '农机合作社'] },
                { name: '电力遥感', count: 12165, companies: ['电力巡检企业', '遥感服务企业', '能源服务企业'] },
                { name: '航摄相机', count: 9578, companies: ['航拍服务企业', '测绘服务企业', '地理信息企业'] },
                { name: '物流运输', count: 6821, companies: ['低空物流企业', '配送服务企业', '通航运营企业'] },
                { name: '应急救援', count: 4912, companies: ['应急服务企业', '消防救援服务企业', '安全监测企业'] }
            ]
        }
    ]
};
const fallbackProvinceEnterpriseCounts: ProvinceEnterpriseCount[] = [
    { province: '广东省', count: 24897 },
    { province: '山东省', count: 14036 },
    { province: '江苏省', count: 12523 },
    { province: '四川省', count: 10221 },
    { province: '北京市', count: 10008 },
    { province: '陕西省', count: 9907 },
    { province: '湖北省', count: 7761 },
    { province: '河北省', count: 7674 },
    { province: '上海市', count: 7620 },
    { province: '安徽省', count: 7341 },
    { province: '浙江省', count: 6635 },
    { province: '河南省', count: 6611 },
    { province: '湖南省', count: 6417 },
    { province: '海南省', count: 6356 },
    { province: '辽宁省', count: 4974 },
    { province: '黑龙江省', count: 4628 },
    { province: '云南省', count: 4545 },
    { province: '福建省', count: 4270 },
    { province: '吉林省', count: 4221 },
    { province: '广西壮族自治区', count: 4075 },
    { province: '重庆市', count: 3958 },
    { province: '新疆维吾尔自治区', count: 3943 },
    { province: '内蒙古自治区', count: 3787 },
    { province: '江西省', count: 3512 },
    { province: '山西省', count: 3431 },
    { province: '天津市', count: 3052 },
    { province: '贵州省', count: 2895 },
    { province: '甘肃省', count: 2832 },
    { province: '未标注省份', count: 1685 },
    { province: '宁夏回族自治区', count: 1245 },
    { province: '青海省', count: 776 },
    { province: '西藏自治区', count: 561 },
    { province: '未知', count: 1 }
];
const fallbackEnterpriseTypeDistribution: EnterpriseTypeDistribution[] = [
    { category: '私营及个体企业', count: 158583, percent: 80.75, color: '#2678c4' },
    { category: '其他内资企业', count: 28845, percent: 14.69, color: '#42b7d6' },
    { category: '集体及合作组织', count: 2844, percent: 1.45, color: '#75d6a4' },
    { category: '国有及事业单位', count: 2019, percent: 1.03, color: '#f3b64b' },
    { category: '外商投资企业', count: 1682, percent: 0.86, color: '#8f7cf6' },
    { category: '社会组织', count: 1268, percent: 0.65, color: '#f06f8f' },
    { category: '港澳台投资企业', count: 1124, percent: 0.57, color: '#6aa3ff' },
    { category: '未知/未标注', count: 33, percent: 0.02, color: '#9aa7b6' }
];
const sampleDistributionData = ref<SampleDistributionData | null>(null);
const sampleDistributionLoading = ref(false);
const sampleDistributionError = ref('');
const regionalIndustryMapData = ref<RegionalIndustryMapData | null>(null);
const regionalIndustryMapLoading = ref(false);
const regionalIndustryMapError = ref('');
const talentDemandMapData = ref<TalentDemandMapData | null>(null);
const talentDemandMapLoading = ref(false);
const talentDemandMapError = ref('');
const SCHOOL_MAJOR_TYPES: SchoolMajorType[] = ['中等职业学校', '高职专科', '职业本科', '普通本科'];
const SCHOOL_MAJOR_LEVEL_TO_API_TYPE: Record<Exclude<SchoolMajorLevel, '全层次'>, SchoolMajorType> = {
    本科: '普通本科',
    职本: '职业本科',
    高职: '高职专科',
    中职: '中等职业学校'
};
const LOW_ALTITUDE_SCHOOL_MAJORS: SchoolMajorOption[] = [
    { id: 22, title: '低空技术与工程', code: '140003TK', category: '交叉工程类 / 交叉学科', degree: '工学学士', level: '本科', schoolCount: 0 },
    { id: 23, title: '无人驾驶航空器系统工程', code: '082009T', category: '航空航天类', degree: '工学学士', level: '本科', schoolCount: 37 },
    { id: 25, title: '低空安全管理', code: '083113TK', category: '公安技术类', degree: '工学学士', level: '本科', schoolCount: 0 },
    { id: 26, title: '低空经济与管理', code: '020110TK', category: '经济学类', degree: '管理学学士', level: '本科', schoolCount: 0 },
    { id: 18, title: '低空飞行器工程技术', code: '260204', category: '装备制造大类', level: '职本', schoolCount: 0 },
    { id: 19, title: '低空智联网工程', code: '310305', category: '电子与信息大类', level: '职本', schoolCount: 0 },
    { id: 20, title: '无人机测绘技术', code: '220304', category: '资源环境与安全大类', level: '职本', schoolCount: 0 },
    { id: 21, title: '无人机系统应用技术', code: '260604', category: '装备制造大类', level: '职本', schoolCount: 0 },
    { id: 1, title: '无人机应用技术', code: '460609', category: '装备制造大类', level: '高职', schoolCount: 853 },
    { id: 14, title: '低空飞行器装备技术', code: '460207', category: '装备制造大类', level: '高职', schoolCount: 70 },
    { id: 6, title: '无人机测绘技术', code: '420307', level: '高职', schoolCount: 167 },
    { id: 15, title: '低空安全与技术', code: '510111', category: '电子与信息大类', level: '高职', schoolCount: 35 },
    { id: 16, title: '低空智联网技术', code: '510311', category: '电子与信息大类', level: '高职', schoolCount: 48 },
    { id: 17, title: '低空物流技术与运营', code: '530811', category: '财经商贸大类', level: '高职', schoolCount: 116 },
    { id: 13, title: '无人机操控与维护', code: '660601', level: '中职', schoolCount: 118 }
];
const fallbackSchoolMajorMajors: SchoolMajorOption[] = [
    { id: 0, title: '全专业', schoolCount: 1133, level: '' },
    ...LOW_ALTITUDE_SCHOOL_MAJORS
];
const fallbackSchoolMajorMap: SchoolMajorMapData = {
    updatedAt: 'fallback',
    filter: null,
    nationalTotal: 1133,
    unclassifiedCount: 1,
    majors: fallbackSchoolMajorMajors,
    provinces: [
        { province: '河南省', total: 82, breakdown: { 中等职业学校: 2, 高职专科: 78, 职业本科: 0, 普通本科: 2 } },
        { province: '四川省', total: 77, breakdown: { 中等职业学校: 8, 高职专科: 66, 职业本科: 0, 普通本科: 3 } },
        { province: '山东省', total: 73, breakdown: { 中等职业学校: 9, 高职专科: 59, 职业本科: 0, 普通本科: 5 } },
        { province: '广东省', total: 68, breakdown: { 中等职业学校: 3, 高职专科: 60, 职业本科: 0, 普通本科: 5 } },
        { province: '江苏省', total: 64, breakdown: { 中等职业学校: 2, 高职专科: 60, 职业本科: 0, 普通本科: 2 } },
        { province: '河北省', total: 59, breakdown: { 中等职业学校: 8, 高职专科: 51, 职业本科: 0, 普通本科: 0 } },
        { province: '湖北省', total: 58, breakdown: { 中等职业学校: 3, 高职专科: 55, 职业本科: 0, 普通本科: 0 } },
        { province: '江西省', total: 56, breakdown: { 中等职业学校: 6, 高职专科: 47, 职业本科: 0, 普通本科: 3 } },
        { province: '湖南省', total: 51, breakdown: { 中等职业学校: 4, 高职专科: 47, 职业本科: 0, 普通本科: 0 } },
        { province: '安徽省', total: 50, breakdown: { 中等职业学校: 6, 高职专科: 42, 职业本科: 0, 普通本科: 2 } }
    ]
};
const SCHOOL_MAJOR_CHART_TABLE_LIMIT = 11;
const schoolMajorMapData = ref<SchoolMajorMapData | null>(null);
const schoolMajorMapLoading = ref(false);
const schoolMajorMapError = ref('');
const regionalMajorMatchAnalysis = ref<RegionalMajorMatchAnalysisData | null>(null);
const regionalMajorMatchAnalysisLoading = ref(false);
const regionalMajorMatchAnalysisError = ref('');
const nationalMajorMatchAnalysis = ref<RegionalMajorMatchAnalysisData | null>(null);
const nationalMajorMatchAnalysisLoading = ref(false);
const nationalMajorMatchAnalysisError = ref('');
const selectedRegionalMajorAnalysisProvince = ref('');
const regionalMajorTalentRankData = ref<TalentDemandRankData | null>(null);
const regionalMajorTalentRankLoading = ref(false);
const regionalMajorTalentRankError = ref('');
let regionalMajorMatchAnalysisRequestId = 0;
let nationalMajorMatchAnalysisRequestId = 0;
let regionalMajorTalentRankRequestId = 0;
const schoolLevelOptions: SchoolMajorLevel[] = ['全层次', '本科', '职本', '高职', '中职'];
const selectedSchoolLevel = ref<SchoolMajorLevel>('全层次');
const selectedSchoolMajorId = ref(0);
const schoolMajorMapViewData = computed(() => schoolMajorMapData.value || fallbackSchoolMajorMap);
const selectedSchoolLevelMajors = computed(() => {
    if (selectedSchoolLevel.value === '全层次') return LOW_ALTITUDE_SCHOOL_MAJORS;
    return LOW_ALTITUDE_SCHOOL_MAJORS.filter(major => major.level === selectedSchoolLevel.value);
});
const selectedSchoolLevelApiType = computed<SchoolMajorType | ''>(() => {
    if (selectedSchoolLevel.value === '全层次') return '';
    return SCHOOL_MAJOR_LEVEL_TO_API_TYPE[selectedSchoolLevel.value] || '';
});
const selectedSchoolMajorCount = computed(() => selectedSchoolLevelMajors.value.length);
const schoolMajorSelectableOptions = computed(() => {
    const totalCount = schoolMajorMapViewData.value.nationalTotal || selectedSchoolLevelMajors.value.reduce((sum, item) => sum + item.schoolCount, 0);
    const aggregateTitle = selectedSchoolLevel.value === '全层次' ? '全专业' : `${selectedSchoolLevel.value}全部专业`;
    const aggregateMajor: SchoolMajorOption = {
        id: 0,
        title: aggregateTitle,
        schoolCount: totalCount,
        level: selectedSchoolLevel.value,
        majorIds: selectedSchoolLevelMajors.value.map(major => major.id),
        isAggregate: true
    };
    return [aggregateMajor, ...selectedSchoolLevelMajors.value];
});
const selectedSchoolMajorOption = computed(() =>
    schoolMajorSelectableOptions.value.find(major => major.id === selectedSchoolMajorId.value) || schoolMajorSelectableOptions.value[0] || fallbackSchoolMajorMajors[0]
);
const schoolMajorIntroText = computed(() => {
    const option = selectedSchoolMajorOption.value;
    const total = schoolMajorMapViewData.value.nationalTotal.toLocaleString('zh-CN');
    if (!option || option.isAggregate || option.id === 0) {
        if (selectedSchoolLevel.value === '全层次') {
            return `全国共 ${total} 所院校开设无人机/低空相关专业,涵盖 4 个学校类型,详见下方各省分布。`;
        }
        return `全国共 ${total} 所院校开设${selectedSchoolLevel.value}层次低空相关专业,详见下方各省分布。`;
    }
    return `全国共 ${total} 所院校开设${option.title}专业,详见下方各省分布。`;
});
const schoolMajorChartTableRows = computed<SchoolMajorChartTableRow[]>(() => {
    const nationalTotal = Math.max(0, schoolMajorMapViewData.value.nationalTotal || schoolMajorMapViewData.value.provinces.reduce((sum, item) => sum + item.total, 0));
    const sorted = [...schoolMajorMapViewData.value.provinces]
        .filter(item => item.total > 0)
        .sort((a, b) => b.total - a.total || a.province.localeCompare(b.province, 'zh-CN'));
    const visible = sorted.slice(0, SCHOOL_MAJOR_CHART_TABLE_LIMIT);
    const toRow = (item: SchoolMajorProvince, index: number): SchoolMajorChartTableRow => {
        return {
            key: `${item.province}-${index}`,
            province: cleanRegionLabel(item.province),
            total: item.total,
            percentText: nationalTotal ? `${((item.total * 100) / nationalTotal).toFixed(1)}%` : '--'
        };
    };
    const rows = visible.map(toRow);
    const otherTotal = sorted.slice(SCHOOL_MAJOR_CHART_TABLE_LIMIT).reduce((sum, item) => sum + item.total, 0);
    if (otherTotal > 0) {
        rows.push({
            key: 'other-provinces',
            province: '其他省份',
            total: otherTotal,
            percentText: nationalTotal ? `${((otherTotal * 100) / nationalTotal).toFixed(1)}%` : '--',
            isSummary: true
        });
    }
    return rows;
});
function resolveRegionalMajorSupplementKey(province: string) {
    if (regionalMajorSupplements[province]) return province;
    const key = provinceDataKey(province);
    return Object.keys(regionalMajorSupplements).find(item => provinceDataKey(item) === key) || province;
}
const regionalMajorAnalysisProvinceOptions = computed(() => {
    const provinceMap = new Map<string, number>();
    schoolMajorMapViewData.value.provinces.forEach(item => {
        const province = cleanRegionLabel(item.province);
        if (province && province !== '全国') provinceMap.set(province, item.total || 0);
    });
    if (regionalIndustryMapData.value?.provinces?.length) {
        regionalIndustryMapData.value.provinces.forEach(item => {
            const province = cleanRegionLabel(item.province);
            if (province && province !== '全国' && !provinceMap.has(province)) provinceMap.set(province, 0);
        });
    }
    const options = Array.from(provinceMap.entries())
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'zh-CN'))
        .map(([province]) => province);
    const provinceOptions = options.length ? options : fallbackProvinceOptions;
    return ['全国', ...provinceOptions.filter(province => province !== '全国')];
});
const selectedRegionalMajorProvince = computed(() => {
    return selectedRegionalMajorAnalysisProvince.value || regionalMajorAnalysisProvinceOptions.value[0] || '';
});
const selectedRegionalMajorProvinceSchoolCount = computed(() => {
    const province = selectedRegionalMajorProvince.value;
    if (province === '全国') return schoolMajorMapViewData.value.nationalTotal;
    const found = schoolMajorMapViewData.value.provinces.find(item => item.province === province || provinceDataKey(item.province) === provinceDataKey(province));
    return found?.total || 0;
});
const selectedRegionalMajorEnterpriseCount = computed(() => {
    const province = selectedRegionalMajorProvince.value;
    if (province === '全国') return regionalIndustryMapData.value?.total || provinceEnterpriseTotalCount.value;
    const live = regionalIndustryMapData.value?.provinces.find(item => item.province === province || provinceDataKey(item.province) === provinceDataKey(province));
    if (live) return live.count;
    return provinceEnterpriseCounts.value.find(item => item.province === province || provinceDataKey(item.province) === provinceDataKey(province))?.count || 0;
});
const selectedRegionalMajorJobRows = computed(() => {
    const data = regionalMajorTalentRankData.value || talentRankData.value || fallbackTalentDemandRank;
    const source = selectedRegionalMajorProvince.value === '全国'
        ? data.national
        : data.regional.length ? data.regional : data.national;
    return [...source].sort((a, b) => b.count - a.count || a.rank - b.rank).slice(0, 5);
});
const selectedRegionalMajorJobCount = computed(() => selectedRegionalMajorJobRows.value.reduce((sum, item) => sum + item.count, 0));
const selectedRegionalMajorJobsPerSchool = computed(() => {
    const schoolCount = selectedRegionalMajorProvinceSchoolCount.value;
    return schoolCount ? Number((selectedRegionalMajorJobCount.value / schoolCount).toFixed(1)) : 0;
});
const nationalMajorSchoolCount = computed(() => schoolMajorMapViewData.value.nationalTotal);
const nationalMajorJobRows = computed(() => {
    const data = regionalMajorTalentRankData.value || talentRankData.value || fallbackTalentDemandRank;
    return [...data.national].sort((a, b) => b.count - a.count || a.rank - b.rank).slice(0, 5);
});
const nationalMajorJobCount = computed(() => nationalMajorJobRows.value.reduce((sum, item) => sum + item.count, 0));
const nationalMajorJobsPerSchool = computed(() => {
    const schoolCount = nationalMajorSchoolCount.value;
    return schoolCount ? Number((nationalMajorJobCount.value / schoolCount).toFixed(1)) : 0;
});
const regionalMajorDominantIndustries = computed(() => {
    const province = selectedRegionalMajorProvince.value;
    const supplement = regionalMajorSupplements[resolveRegionalMajorSupplementKey(province)];
    if (supplement?.dominantIndustries.length) return supplement.dominantIndustries.slice(0, 6);
    const text = provinceLowAltitudeFeatures[province] || '';
    const matched = focusAreaKeywords
        .filter(item => item.pattern.test(text))
        .map(item => item.label)
        .filter(label => label !== '无人机');
    if (province === '河南省') return ['现代农业', '粮食生产', '高标准农田', '水利防汛'];
    return Array.from(new Set(matched)).slice(0, 4);
});
const regionalMajorMatchType = computed(() => {
    const jobsPerSchool = selectedRegionalMajorJobsPerSchool.value;
    if (!jobsPerSchool) return '平台暂未监测到有效数据';
    if (jobsPerSchool >= 50) return '产业需求旺盛但院校供给相对不足';
    if (jobsPerSchool >= 25) return '院校供给与岗位需求相对均衡';
    return '院校供给偏密，产业吸纳能力不足';
});
const regionalMajorRiskLevel = computed(() => {
    const jobsPerSchool = selectedRegionalMajorJobsPerSchool.value;
    if (!jobsPerSchool) return '待研判';
    if (jobsPerSchool >= 50) return '供给不足';
    if (jobsPerSchool >= 25) return '供需均衡';
    return '供给偏高';
});
const selectedRegionalMajorSupplement = computed(() => regionalMajorSupplements[resolveRegionalMajorSupplementKey(selectedRegionalMajorProvince.value)] || null);
const selectedNationalMajorSupplement = computed(() => regionalMajorSupplements['全国'] || null);
function buildFallbackMajorDemandSupplement(title: string) {
    if (!title) return null;
    if (title.includes('测绘')) {
        return {
            summary: `${title}专业主要面向无人机航测、遥感数据采集、三维建模和地理信息服务岗位。`,
            relatedScenarios: ['测绘遥感', '自然资源调查', '地灾监测', '工程测绘', '三维建模'],
            coreCapabilities: ['航线规划', '影像采集', '数据处理', '三维建模', 'GIS应用']
        };
    }
    if (title.includes('物流')) {
        return {
            summary: `${title}专业主要面向低空物流配送、航线运营、仓配协同和应急物资投送岗位。`,
            relatedScenarios: ['低空物流', '城市配送', '乡村物流', '医疗投送', '应急配送'],
            coreCapabilities: ['物流调度', '航线规划', '运营管理', '安全协同', '客户服务']
        };
    }
    if (title.includes('安全')) {
        return {
            summary: `${title}专业主要面向低空运行安全、风险识别、飞行保障和应急处置岗位。`,
            relatedScenarios: ['低空安全管控', '应急救援', '消防巡查', '交通巡检', '飞行保障'],
            coreCapabilities: ['安全管理', '风险识别', '运行监控', '应急处置', '法规合规']
        };
    }
    if (title.includes('智联网')) {
        return {
            summary: `${title}专业主要面向低空通信组网、平台运维、设备接入和智能调度岗位。`,
            relatedScenarios: ['低空通信', '通感一体', '低空监管平台', '智慧巡检', '无人机联网'],
            coreCapabilities: ['网络配置', '设备联调', '平台运维', '数据监控', '智能调度']
        };
    }
    return {
        summary: `${title}专业主要面向无人机飞行作业、设备维护、行业应用和项目交付等岗位。`,
        relatedScenarios: ['飞行作业', '设备维护', '行业巡检', '应急救援', '农林植保'],
        coreCapabilities: ['飞行操控', '任务规划', '设备维护', '现场安全', '项目交付']
    };
}
const selectedMajorDemandSupplement = computed(() => {
    const title = selectedSchoolMajorOption.value?.title || '';
    return majorDemandSupplements[title] || buildFallbackMajorDemandSupplement(title);
});
const nationalMajorLowAltitudeScenarios = computed(() => {
    const scenarios = [
        ...(selectedNationalMajorSupplement.value?.lowAltitudeScenarios || []),
        ...(selectedMajorDemandSupplement.value?.relatedScenarios || [])
    ];
    return Array.from(new Set(scenarios.length ? scenarios : ['低空经济', '无人机应用'])).slice(0, 8);
});
const regionalMajorLowAltitudeScenarios = computed(() => {
    const scenarios = [
        ...(selectedRegionalMajorSupplement.value?.lowAltitudeScenarios || []),
        ...(selectedMajorDemandSupplement.value?.relatedScenarios || [])
    ];
    return Array.from(new Set(scenarios.length ? scenarios : regionalMajorDominantIndustries.value)).slice(0, 8);
});
const regionalMajorPolicyEnvironment = computed(() => {
    const province = selectedRegionalMajorProvince.value;
    const supplement = selectedRegionalMajorSupplement.value;
    if (supplement) {
        return {
            policyStrength: supplement.policyStrength,
            policyFocus: supplement.policyFocus,
            policyEvidence: supplement.policyEvidence,
            dataSources: supplement.dataSources
        };
    }
    if (province === '河南省') {
        return {
            policyStrength: '较强',
            policyFocus: ['通用航空', '现代农业', '职业教育', '产教融合'],
            policyEvidence: [
                {
                    title: '河南省通用航空产业发展规划（2019-2025）',
                    point: '支持通用航空和无人机产业发展，鼓励职业院校开设相关专业'
                }
            ]
        };
    }
    return {
        policyStrength: provinceLowAltitudeFeatures[province] ? '有政策和产业信息支撑' : '平台暂未监测到有效数据',
        policyFocus: regionalMajorDominantIndustries.value,
        policyEvidence: provinceLowAltitudeFeatures[province]
            ? [{ title: `${cleanRegionLabel(province)}低空经济区域背景`, point: provinceLowAltitudeFeatures[province].slice(0, 120) }]
            : []
    };
});
const regionalMajorRecommendations = computed(() => {
    const risk = regionalMajorRiskLevel.value;
    if (risk === '供给不足') {
        return ['适度扩大专业布点或招生规模', '强化校企合作和订单式培养', '围绕区域重点应用场景建设实训项目'];
    }
    if (risk === '供需均衡') {
        return ['保持专业布点稳定', '优化课程方向与岗位能力匹配', '加强区域企业实践项目导入'];
    }
    if (risk === '供给偏高') {
        return ['控制新增布点和同质化扩招', '推动专业方向向区域重点场景细分', '加强院校与本地应用服务企业合作'];
    }
    return ['补充岗位、企业和政策数据后再开展专业布局判断'];
});
const regionalMajorAnalysisPack = computed(() => ({
    task: {
        province: selectedRegionalMajorProvince.value,
        major: selectedSchoolMajorOption.value?.isAggregate ? selectedSchoolMajorOption.value.title : selectedSchoolMajorOption.value?.title || '全专业',
        schoolLevel: selectedSchoolLevel.value,
        analysisType: '省域专业布局与产业发展匹配度分析'
    },
    schoolSupply: {
        schoolCount: selectedRegionalMajorProvinceSchoolCount.value,
        nationalSchoolCount: schoolMajorMapViewData.value.nationalTotal,
        nationalSharePercent: schoolMajorMapViewData.value.nationalTotal
            ? Number(((selectedRegionalMajorProvinceSchoolCount.value * 100) / schoolMajorMapViewData.value.nationalTotal).toFixed(2))
            : 0,
        supplyDescription: '院校专业数量用于衡量该省人才培养供给强度'
    },
    regionalCharacteristics: {
        dominantIndustries: regionalMajorDominantIndustries.value,
        lowAltitudeScenarios: regionalMajorLowAltitudeScenarios.value,
        regionalDescription: selectedRegionalMajorSupplement.value?.summary || provinceLowAltitudeFeatures[resolveRegionalMajorSupplementKey(selectedRegionalMajorProvince.value)] || (resolveRegionalMajorSupplementKey(selectedRegionalMajorProvince.value) === '河南省'
            ? '河南是农业大省、粮食生产大省，高标准农田建设和水利防汛等场景对低空作业具有持续需求'
            : '平台暂未监测到有效数据'),
        demandSignals: selectedRegionalMajorSupplement.value?.demandSignals || [],
        supplementalDataSources: selectedRegionalMajorSupplement.value?.dataSources || []
    },
    majorDemandFit: {
        majorSummary: selectedMajorDemandSupplement.value?.summary || '',
        relatedScenarios: selectedMajorDemandSupplement.value?.relatedScenarios || [],
        coreCapabilities: selectedMajorDemandSupplement.value?.coreCapabilities || []
    },
    industryDemand: {
        enterpriseCount: selectedRegionalMajorEnterpriseCount.value,
        jobCount: selectedRegionalMajorJobCount.value,
        jobsPerSchool: selectedRegionalMajorJobsPerSchool.value,
        dominantIndustries: regionalMajorDominantIndustries.value,
        keyJobTitles: selectedRegionalMajorJobRows.value.map(item => ({ title: item.title, count: item.count })),
        demandDescription: '岗位需求种类和数量用于判断本地产业吸纳能力'
    },
    policyEnvironment: regionalMajorPolicyEnvironment.value,
    comparison: {
        jobsPerSchool: selectedRegionalMajorJobsPerSchool.value,
        judgementBasis: '岗位需求量与院校数量挂钩，校均岗位越低，越需要关注供给偏密和毕业生外流风险'
    },
    matchJudgement: {
        matchType: regionalMajorMatchType.value,
        riskLevel: regionalMajorRiskLevel.value,
        coreReason: regionalMajorMatchType.value,
        recommendations: regionalMajorRecommendations.value
    },
    outputControl: {
        paragraphCount: 4,
        style: '正式调研报告',
        forbidden: '不得编造未提供的数字、政策、来源'
    }
}));
const nationalMajorAnalysisPack = computed(() => {
    const supplement = selectedNationalMajorSupplement.value;
    const majorTitle = selectedSchoolMajorOption.value?.isAggregate ? selectedSchoolMajorOption.value.title : selectedSchoolMajorOption.value?.title || '全专业';
    return {
        task: {
            province: '全国',
            major: majorTitle,
            schoolLevel: selectedSchoolLevel.value,
            analysisType: '全国专业布局与产业发展匹配度分析'
        },
        schoolSupply: {
            schoolCount: nationalMajorSchoolCount.value,
            nationalSchoolCount: schoolMajorMapViewData.value.nationalTotal,
            nationalSharePercent: 100,
            supplyDescription: '全国院校专业数量用于衡量该专业人才培养总体供给强度'
        },
        regionalCharacteristics: {
            dominantIndustries: supplement?.dominantIndustries || ['低空经济', '无人机制造', '通用航空'],
            lowAltitudeScenarios: nationalMajorLowAltitudeScenarios.value,
            regionalDescription: supplement?.summary || nationalLowAltitudeFeature,
            demandSignals: supplement?.demandSignals || [],
            supplementalDataSources: supplement?.dataSources || []
        },
        majorDemandFit: {
            majorSummary: selectedMajorDemandSupplement.value?.summary || '',
            relatedScenarios: selectedMajorDemandSupplement.value?.relatedScenarios || [],
            coreCapabilities: selectedMajorDemandSupplement.value?.coreCapabilities || []
        },
        industryDemand: {
            enterpriseCount: regionalIndustryMapData.value?.total || provinceEnterpriseTotalCount.value,
            jobCount: nationalMajorJobCount.value,
            jobsPerSchool: nationalMajorJobsPerSchool.value,
            dominantIndustries: supplement?.dominantIndustries || ['低空经济', '无人机制造', '通用航空'],
            keyJobTitles: nationalMajorJobRows.value.map(item => ({ title: item.title, count: item.count })),
            demandDescription: '全国岗位需求种类和数量用于判断专业总体产业吸纳能力'
        },
        policyEnvironment: {
            policyStrength: supplement?.policyStrength || '强',
            policyFocus: supplement?.policyFocus || ['低空经济', '无人机应用', '职业教育产教融合'],
            policyEvidence: supplement?.policyEvidence || [],
            dataSources: supplement?.dataSources || []
        },
        comparison: {
            jobsPerSchool: nationalMajorJobsPerSchool.value,
            judgementBasis: '全国岗位需求量与全国院校数量挂钩，用于判断专业总体供给强度和产业吸纳压力'
        },
        matchJudgement: {
            matchType: nationalMajorJobsPerSchool.value >= 50
                ? '产业需求旺盛但院校供给相对不足'
                : nationalMajorJobsPerSchool.value >= 25
                    ? '院校供给与岗位需求相对均衡'
                    : '院校供给偏密，产业吸纳能力不足',
            riskLevel: nationalMajorJobsPerSchool.value >= 50
                ? '供给不足'
                : nationalMajorJobsPerSchool.value >= 25
                    ? '供需均衡'
                    : '供给偏高',
            coreReason: '基于全国岗位需求量、院校专业布点数量和专业能力方向综合判断',
            recommendations: regionalMajorRecommendations.value
        },
        outputControl: {
            paragraphCount: 4,
            style: '正式调研报告',
            forbidden: '不得编造未提供的数字、政策、来源'
        }
    };
});
const regionalMajorMatchAnalysisStatusText = computed(() => {
    if (regionalMajorMatchAnalysisLoading.value) return '正在调用 AI 生成匹配度分析...';
    if (regionalMajorMatchAnalysisError.value) return `生成失败：${regionalMajorMatchAnalysisError.value}`;
    if (regionalMajorTalentRankLoading.value) return '正在查询所选省份岗位需求数据...';
    if (regionalMajorTalentRankError.value) return `岗位数据查询失败：${regionalMajorTalentRankError.value}`;
    if (regionalMajorMatchAnalysis.value?.generatedAt) return regionalMajorMatchAnalysis.value.cached ? '已读取缓存分析结果' : `生成时间 ${regionalMajorMatchAnalysis.value.generatedAt}`;
    return '等待生成';
});
const nationalMajorMatchAnalysisStatusText = computed(() => {
    if (nationalMajorMatchAnalysisLoading.value) return '正在调用 AI 生成全国匹配度分析...';
    if (nationalMajorMatchAnalysisError.value) return `生成失败：${nationalMajorMatchAnalysisError.value}`;
    if (nationalMajorMatchAnalysis.value?.generatedAt) return nationalMajorMatchAnalysis.value.cached ? '已读取缓存分析结果' : `生成时间 ${nationalMajorMatchAnalysis.value.generatedAt}`;
    return '等待生成';
});

const PROVINCE_DOWNLOAD_OPTIONS: ReadonlyArray<{ value: string; label: string }> = [
    { value: '全国', label: '全国（31 省份汇总）' },
    { value: '北京市', label: '北京市' },
    { value: '天津市', label: '天津市' },
    { value: '河北省', label: '河北省' },
    { value: '山西省', label: '山西省' },
    { value: '内蒙古自治区', label: '内蒙古自治区' },
    { value: '辽宁省', label: '辽宁省' },
    { value: '吉林省', label: '吉林省' },
    { value: '黑龙江省', label: '黑龙江省' },
    { value: '上海市', label: '上海市' },
    { value: '江苏省', label: '江苏省' },
    { value: '浙江省', label: '浙江省' },
    { value: '安徽省', label: '安徽省' },
    { value: '福建省', label: '福建省' },
    { value: '江西省', label: '江西省' },
    { value: '山东省', label: '山东省' },
    { value: '河南省', label: '河南省' },
    { value: '湖北省', label: '湖北省' },
    { value: '湖南省', label: '湖南省' },
    { value: '广东省', label: '广东省' },
    { value: '广西壮族自治区', label: '广西壮族自治区' },
    { value: '海南省', label: '海南省' },
    { value: '重庆市', label: '重庆市' },
    { value: '四川省', label: '四川省' },
    { value: '贵州省', label: '贵州省' },
    { value: '云南省', label: '云南省' },
    { value: '西藏自治区', label: '西藏自治区' },
    { value: '陕西省', label: '陕西省' },
    { value: '甘肃省', label: '甘肃省' },
    { value: '青海省', label: '青海省' },
    { value: '宁夏回族自治区', label: '宁夏回族自治区' },
    { value: '新疆维吾尔自治区', label: '新疆维吾尔自治区' }
];
const regionalDownloadScopes = ref<string[]>([]);
const savedRegionalDownloadScopes = ref<string[]>([]);
const enterpriseTypeDownloadScopes = ref<string[]>([]);
const savedEnterpriseTypeDownloadScopes = ref<string[]>([]);
const regionalDownloadPanelOpen = ref(false);
const enterpriseTypeDownloadPanelOpen = ref(false);
const provinceEnterpriseCounts = computed(() => sampleDistributionData.value?.provinces?.length ? sampleDistributionData.value.provinces : fallbackProvinceEnterpriseCounts);
const provinceEnterpriseMaxCount = computed(() => Math.max(...provinceEnterpriseCounts.value.map(item => item.count), 1));
const provinceEnterpriseTotalCount = computed(() => sampleDistributionData.value?.total || provinceEnterpriseCounts.value.reduce((sum, item) => sum + item.count, 0));
const topProvinceEnterpriseCounts = computed(() => provinceEnterpriseCounts.value.slice(0, 12));
const enterpriseTypeDistribution = computed(() => sampleDistributionData.value?.enterpriseTypes?.length ? sampleDistributionData.value.enterpriseTypes : fallbackEnterpriseTypeDistribution);
const enterpriseTypeTotalCount = computed(() => sampleDistributionData.value?.total || enterpriseTypeDistribution.value.reduce((sum, item) => sum + item.count, 0));
const regionalDownloadSummary = computed(() => {
    const selected = savedRegionalDownloadScopes.value;
    if (!selected.length) return '未选择';
    return selected.map(scope => PROVINCE_DOWNLOAD_OPTIONS.find(opt => opt.value === scope)?.value || scope).join('、');
});
const enterpriseTypeDownloadSummary = computed(() => {
    const selected = savedEnterpriseTypeDownloadScopes.value;
    if (!selected.length) return '未选择';
    return selected.map(scope => PROVINCE_DOWNLOAD_OPTIONS.find(opt => opt.value === scope)?.value || scope).join('、');
});
const enterpriseTypePieGradient = computed(() => {
    let offset = 0;
    return enterpriseTypeDistribution.value
        .map(item => {
            const start = offset;
            const end = start + item.percent;
            offset = end;
            return `${item.color} ${start}% ${end}%`;
        })
        .join(', ');
});

interface EducationDistributionItem {
    level: string;
    count: number;
    percent: number;
}
interface EducationTitleOption {
    title: string;
    count: number;
}
interface EducationDistributionData {
    generatedAt?: string;
    scope?: { title?: string | null; matchMode?: string };
    total: number;
    distribution: EducationDistributionItem[];
    titleOptions: EducationTitleOption[];
}
interface EducationDistributionResponse {
    ok: boolean;
    data?: EducationDistributionData;
    error?: string;
}

const EDUCATION_LEVEL_COLORS: Record<string, string> = {
    不限学历: '#9aa7b6',
    高中及以下: '#f3b64b',
    大专: '#2678c4',
    本科: '#42b7d6',
    硕士及上: '#8f7cf6'
};
const EDUCATION_LEVEL_ORDER = ['不限学历', '高中及以下', '大专', '本科', '硕士及上'];
const fallbackEducationDistribution: EducationDistributionData = {
    total: 12123,
    scope: { title: null, matchMode: 'all' },
    distribution: [
        { level: '不限学历', count: 3322, percent: 27.4 },
        { level: '高中及以下', count: 1060, percent: 8.74 },
        { level: '大专', count: 4941, percent: 40.76 },
        { level: '本科', count: 2539, percent: 20.94 },
        { level: '硕士及上', count: 261, percent: 2.15 }
    ],
    titleOptions: []
};
const educationDistributionData = ref<EducationDistributionData | null>(null);
const educationDistributionLoading = ref(false);
const educationDistributionError = ref('');
const selectedEducationTitle = ref('');
let educationDistributionRequestId = 0;

const educationDistributionItems = computed(() => {
    const data = educationDistributionData.value || fallbackEducationDistribution;
    return EDUCATION_LEVEL_ORDER.map(level => {
        const found = data.distribution.find(item => item.level === level);
        return {
            level,
            count: found?.count ?? 0,
            percent: found?.percent ?? 0,
            color: EDUCATION_LEVEL_COLORS[level] || '#9aa7b6'
        };
    });
});
const educationDistributionTotal = computed(
    () => (educationDistributionData.value || fallbackEducationDistribution).total
);
const educationTitleOptions = computed(
    () => (educationDistributionData.value || fallbackEducationDistribution).titleOptions || []
);
const educationDistributionTopItem = computed(() => {
    const items = [...educationDistributionItems.value].sort((a, b) => b.percent - a.percent);
    return items[0] || { level: '', count: 0, percent: 0, color: '#9aa7b6' };
});
const educationPieGradient = computed(() => {
    let offset = 0;
    return educationDistributionItems.value
        .map(item => {
            const start = offset;
            const end = start + item.percent;
            offset = end;
            return `${item.color} ${start}% ${end}%`;
        })
        .join(', ');
});
const educationDistributionScopeLabel = computed(
    () => selectedEducationTitle.value || '全行业'
);
const educationPieAriaLabel = computed(() => {
    const scope = educationDistributionScopeLabel.value;
    const detail = educationDistributionItems.value
        .map(item => `${item.level}${item.percent.toFixed(2)}%`)
        .join('、');
    return `${scope}学历层次结构分布饼图：${detail}。`;
});
const educationDistributionStatusText = computed(() => {
    if (educationDistributionLoading.value) return '正在实时查询数据库...';
    if (educationDistributionError.value) return `实时查询失败，当前显示兜底数据：${educationDistributionError.value}`;
    if (educationDistributionData.value?.generatedAt) return `实时查询数据库，更新时间：${educationDistributionData.value.generatedAt}`;
    return '待实时查询数据库';
});

// 人才经验要求饼图（结构同学历饼图，复用 EducationDistribution* 接口）
const EXPERIENCE_LEVEL_COLORS: Record<string, string> = {
    无经验: '#2678c4',
    '1-3年': '#42b7d6',
    '3-5年': '#9aa7b6',
    '5-10年': '#1e3a8a',
    '10年以上': '#f3b64b'
};
const EXPERIENCE_LEVEL_ORDER = ['无经验', '1-3年', '3-5年', '5-10年', '10年以上'];
const fallbackExperienceDistribution: EducationDistributionData = {
    total: 12123,
    scope: { title: null, matchMode: 'all' },
    distribution: [
        { level: '无经验', count: 4058, percent: 33.47 },
        { level: '1-3年', count: 5795, percent: 47.8 },
        { level: '3-5年', count: 1692, percent: 13.96 },
        { level: '5-10年', count: 504, percent: 4.16 },
        { level: '10年以上', count: 74, percent: 0.61 }
    ],
    titleOptions: []
};
const experienceDistributionData = ref<EducationDistributionData | null>(null);
const experienceDistributionLoading = ref(false);
const experienceDistributionError = ref('');
const selectedExperienceTitle = ref('');
let experienceDistributionRequestId = 0;

const experienceDistributionItems = computed(() => {
    const data = experienceDistributionData.value || fallbackExperienceDistribution;
    return EXPERIENCE_LEVEL_ORDER.map(level => {
        const found = data.distribution.find(item => item.level === level);
        return {
            level,
            count: found?.count ?? 0,
            percent: found?.percent ?? 0,
            color: EXPERIENCE_LEVEL_COLORS[level] || '#9aa7b6'
        };
    });
});
const experienceDistributionTotal = computed(
    () => (experienceDistributionData.value || fallbackExperienceDistribution).total
);
const experienceTitleOptions = computed(
    () => (experienceDistributionData.value || fallbackExperienceDistribution).titleOptions || []
);
const experienceDistributionTopItem = computed(() => {
    const items = [...experienceDistributionItems.value].sort((a, b) => b.percent - a.percent);
    return items[0] || { level: '', count: 0, percent: 0, color: '#9aa7b6' };
});
const experiencePieGradient = computed(() => {
    let offset = 0;
    return experienceDistributionItems.value
        .map(item => {
            const start = offset;
            const end = start + item.percent;
            offset = end;
            return `${item.color} ${start}% ${end}%`;
        })
        .join(', ');
});
const experienceDistributionScopeLabel = computed(
    () => selectedExperienceTitle.value || '全行业'
);
const experiencePieAriaLabel = computed(() => {
    const scope = experienceDistributionScopeLabel.value;
    const detail = experienceDistributionItems.value
        .map(item => `${item.level}${item.percent.toFixed(2)}%`)
        .join('、');
    return `${scope}人才经验要求分布饼图：${detail}。`;
});
const experienceDistributionStatusText = computed(() => {
    if (experienceDistributionLoading.value) return '正在实时查询数据库...';
    if (experienceDistributionError.value) return `实时查询失败，当前显示兜底数据：${experienceDistributionError.value}`;
    if (experienceDistributionData.value?.generatedAt) return `实时查询数据库，更新时间：${experienceDistributionData.value.generatedAt}`;
    return '待实时查询数据库';
});

interface RecruitmentPainpointMetric {
    count?: number;
    total?: number;
    percent?: number;
    experiencedCount?: number;
    experiencedPercent?: number;
    flightDataCompound?: {
        count?: number;
        total?: number;
        percent?: number;
    };
    additionalSkillTop?: Array<{
        skill: string;
        count?: number;
        percent: number;
    }>;
    distribution?: Array<{
        level: string;
        count?: number;
        percent: number;
    }>;
}
interface RecruitmentPainpointData {
    generatedAt?: string;
    updatedAt?: string;
    metrics: {
        certificate_requirement?: RecruitmentPainpointMetric;
        compound_skill_requirement?: RecruitmentPainpointMetric;
        policy_compliance_requirement?: RecruitmentPainpointMetric;
        experience_requirement_distribution?: RecruitmentPainpointMetric;
    };
}
interface RecruitmentPainpointResponse {
    ok: boolean;
    data?: RecruitmentPainpointData;
    error?: string;
}
interface RecruitmentPainpointViewData {
    generatedAt?: string;
    updatedAt?: string;
    totalJobs: number;
    certificateCount: number;
    certificatePercent: number;
    compoundCount: number;
    compoundPercent: number;
    additionalSkills: Array<{ skill: string; percent: number }>;
    complianceCount: number;
    compliancePercent: number;
    experiencedPercent: number;
    experienceDistribution: Array<{ level: string; percent: number }>;
}
const fallbackRecruitmentPainpoint: RecruitmentPainpointViewData = {
    totalJobs: 11580,
    certificateCount: 4549,
    certificatePercent: 39.28,
    compoundCount: 1297,
    compoundPercent: 11.20,
    additionalSkills: [
        { skill: '项目管理', percent: 10.83 },
        { skill: '编程', percent: 10.50 },
        { skill: '数据处理', percent: 9.97 },
        { skill: '摄影摄像', percent: 9.46 },
        { skill: '建模', percent: 4.23 },
        { skill: 'GIS', percent: 2.84 }
    ],
    complianceCount: 2481,
    compliancePercent: 21.42,
    experiencedPercent: 66.54,
    experienceDistribution: [
        { level: '无经验', percent: 33.46 },
        { level: '1-3年', percent: 48.13 },
        { level: '3-5年', percent: 13.63 },
        { level: '5-10年', percent: 4.15 },
        { level: '10年以上', percent: 0.63 }
    ]
};
const recruitmentPainpointData = ref<RecruitmentPainpointViewData | null>(null);
const recruitmentPainpointLoading = ref(false);
const recruitmentPainpointError = ref('');
let recruitmentPainpointRequestId = 0;

function toFiniteNumber(value: unknown, fallback: number): number {
    return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function normalizeRecruitmentPainpointData(data: RecruitmentPainpointData | undefined): RecruitmentPainpointViewData {
    const metrics = data?.metrics || {};
    const certificate = metrics.certificate_requirement;
    const compound = metrics.compound_skill_requirement;
    const compoundFlightData = compound?.flightDataCompound;
    const compliance = metrics.policy_compliance_requirement;
    const experience = metrics.experience_requirement_distribution;
    const fallbackBySkill = new Map(fallbackRecruitmentPainpoint.additionalSkills.map(item => [item.skill, item.percent]));
    const fallbackByExperience = new Map(fallbackRecruitmentPainpoint.experienceDistribution.map(item => [item.level, item.percent]));
    const additionalSkillSource = Array.isArray(compound?.additionalSkillTop) && compound.additionalSkillTop.length
        ? compound.additionalSkillTop
        : fallbackRecruitmentPainpoint.additionalSkills;
    const experienceSource = Array.isArray(experience?.distribution) && experience.distribution.length
        ? experience.distribution
        : fallbackRecruitmentPainpoint.experienceDistribution;

    return {
        generatedAt: data?.generatedAt,
        updatedAt: data?.updatedAt,
        totalJobs: toFiniteNumber(certificate?.total ?? compoundFlightData?.total ?? compliance?.total, fallbackRecruitmentPainpoint.totalJobs),
        certificateCount: toFiniteNumber(certificate?.count, fallbackRecruitmentPainpoint.certificateCount),
        certificatePercent: toFiniteNumber(certificate?.percent, fallbackRecruitmentPainpoint.certificatePercent),
        compoundCount: toFiniteNumber(compoundFlightData?.count, fallbackRecruitmentPainpoint.compoundCount),
        compoundPercent: toFiniteNumber(compoundFlightData?.percent, fallbackRecruitmentPainpoint.compoundPercent),
        additionalSkills: fallbackRecruitmentPainpoint.additionalSkills.map(fallbackItem => {
            const found = additionalSkillSource.find(item => item.skill === fallbackItem.skill);
            return {
                skill: fallbackItem.skill,
                percent: toFiniteNumber(found?.percent, fallbackBySkill.get(fallbackItem.skill) || fallbackItem.percent)
            };
        }),
        complianceCount: toFiniteNumber(compliance?.count, fallbackRecruitmentPainpoint.complianceCount),
        compliancePercent: toFiniteNumber(compliance?.percent, fallbackRecruitmentPainpoint.compliancePercent),
        experiencedPercent: toFiniteNumber(experience?.experiencedPercent, fallbackRecruitmentPainpoint.experiencedPercent),
        experienceDistribution: fallbackRecruitmentPainpoint.experienceDistribution.map(fallbackItem => {
            const found = experienceSource.find(item => item.level === fallbackItem.level);
            return {
                level: fallbackItem.level,
                percent: toFiniteNumber(found?.percent, fallbackByExperience.get(fallbackItem.level) || fallbackItem.percent)
            };
        })
    };
}

const recruitmentPainpointViewData = computed(() => recruitmentPainpointData.value || fallbackRecruitmentPainpoint);
const recruitmentPainpointStatusText = computed(() => {
    if (recruitmentPainpointLoading.value) return '正在实时查询数据库...';
    if (recruitmentPainpointError.value) return `实时查询失败，当前显示兜底数据：${recruitmentPainpointError.value}`;
    if (recruitmentPainpointData.value?.updatedAt) return `实时查询数据库，更新时间：${recruitmentPainpointData.value.updatedAt}`;
    if (recruitmentPainpointData.value?.generatedAt) return `实时查询数据库，更新时间：${recruitmentPainpointData.value.generatedAt}`;
    return '待实时查询数据库';
});
const recruitmentPainpointItems = computed(() => {
    const data = recruitmentPainpointViewData.value;
    const skillText = data.additionalSkills
        .map(item => `${item.skill} <strong>${item.percent.toFixed(2)}%</strong>`)
        .join('、');
    const experienceText = data.experienceDistribution
        .map(item => `${item.level} <strong>${item.percent.toFixed(2)}%</strong>`)
        .join('、');
    return [
        {
            title: '痛点1：符合要求的持证飞手短缺',
            html: `BOSS <strong>${data.totalJobs.toLocaleString('zh-CN')}</strong> 个岗位中 <strong>${data.certificateCount.toLocaleString('zh-CN')}</strong> 个（<strong>${data.certificatePercent.toFixed(2)}%</strong>）明确要求持证（CAAC/AOPA/操控员执照等）。2024 年起《无人驾驶航空器飞行管理暂行条例》和 CCAR-92 实施，操控中大型无人机需持操控员执照；民航局数据显示，截至 2025 年底全国无人机操控员有效执照 <strong>41.55 万本</strong>（较 2024 年 <strong>+68.0%</strong>），但注册无人机已达 <strong>328.7 万架</strong>。媒体转述国家发改委/AOPA 会议口径称无人机操控员约 <strong>100 万</strong>人才缺口。参考：<a href="https://www.caac.gov.cn/XXGK/XXGK/FLFG/202401/t20240115_222642.html" target="_blank" rel="noopener noreferrer">《无人驾驶航空器飞行管理暂行条例》</a>、<a href="https://www.caac.gov.cn/XXGK/XXGK/TJSJ/202604/P020260417665629030648.pdf" target="_blank" rel="noopener noreferrer">民航局《2025 年民航行业发展统计公报》</a>。`
        },
        {
            title: '痛点2：既会飞行又会数据处理的复合型人才稀缺',
            html: `仅 <strong>${data.compoundCount.toLocaleString('zh-CN')}</strong> 个岗位（<strong>${data.compoundPercent.toFixed(2)}%</strong>）同时要求飞行+数据处理能力。岗位在本职操控之外普遍附加非本质技能，附加技能 TOP：${skillText}。`
        },
        {
            title: '痛点3：熟悉本地低空合规与空域政策的人才不足',
            html: `<strong>${data.complianceCount.toLocaleString('zh-CN')}</strong> 个岗位（<strong>${data.compliancePercent.toFixed(2)}%</strong>）明确对空域政策/法规/合规提出要求，比例不低，反映企业普遍需要懂报备、禁飞区、管理条例的人才。`
        },
        {
            title: '痛点4：能直接上岗、无需岗前再培训的熟练应届生极少',
            html: `<strong>${data.experiencedPercent.toFixed(2)}%</strong> 岗位明确要求工作经验。经验分布：${experienceText}。即近 <strong>2/3</strong> 岗位要求经验，纯应届/无经验可选岗位仅 <strong>1/3</strong>。`
        }
    ];
});

// ================ 毕业生能力短板 (graduate-ability-gap) ================
interface GraduateSkillGapMetric {
    count?: number;
    total?: number;
    percent?: number;
    graduateEligibleTotal?: number;
    allJobTotal?: number;
    graduateEligiblePercent?: number;
    graduateEligibleSalary?: { count?: number; avgMonthlySalaryYuan?: number };
    allJobSalary?: { count?: number; avgMonthlySalaryYuan?: number };
    monthlySalaryGapYuan?: number;
    monthlySalaryGapPercent?: number;
    keywordTop?: Array<{ keyword: string; count?: number }>;
}
interface GraduateSkillGapData {
    generatedAt?: string;
    updatedAt?: string;
    metrics: {
        graduate_job_base?: GraduateSkillGapMetric;
        certificate_requirement?: GraduateSkillGapMetric;
        compound_skill_requirement?: GraduateSkillGapMetric;
        experience_project_requirement?: GraduateSkillGapMetric;
        extra_condition_requirement?: GraduateSkillGapMetric;
        salary_comparison?: GraduateSkillGapMetric;
    };
}
interface GraduateSkillGapResponse {
    ok: boolean;
    data?: GraduateSkillGapData;
    error?: string;
}
interface GraduateSkillGapViewData {
    generatedAt?: string;
    updatedAt?: string;
    allJobTotal: number;
    graduateEligibleTotal: number;
    graduateEligiblePercent: number;
    certificateCount: number;
    certificatePercent: number;
    compoundCount: number;
    compoundPercent: number;
    experienceProjectCount: number;
    experienceProjectPercent: number;
    extraConditionCount: number;
    extraConditionPercent: number;
    graduateAvgSalary: number;
    allJobAvgSalary: number;
    salaryGapYuan: number;
    salaryGapPercent: number;
    certificateKeywordTop: Array<{ keyword: string; count: number }>;
    compoundKeywordTop: Array<{ keyword: string; count: number }>;
    extraConditionKeywordTop: Array<{ keyword: string; count: number }>;
}
const fallbackGraduateSkillGap: GraduateSkillGapViewData = {
    allJobTotal: 11580,
    graduateEligibleTotal: 3925,
    graduateEligiblePercent: 33.89,
    certificateCount: 1399,
    certificatePercent: 35.64,
    compoundCount: 578,
    compoundPercent: 14.73,
    experienceProjectCount: 1040,
    experienceProjectPercent: 26.50,
    extraConditionCount: 1159,
    extraConditionPercent: 29.53,
    graduateAvgSalary: 8350.93,
    allJobAvgSalary: 9616.08,
    salaryGapYuan: -1265.15,
    salaryGapPercent: -13.16,
    certificateKeywordTop: [
        { keyword: 'CAAC', count: 938 },
        { keyword: '执照', count: 740 },
        { keyword: '超视距', count: 229 },
        { keyword: 'AOPA', count: 197 }
    ],
    compoundKeywordTop: [
        { keyword: '编程', count: 178 },
        { keyword: '数据采集', count: 131 },
        { keyword: '算法', count: 123 },
        { keyword: '建模', count: 117 },
        { keyword: 'Python', count: 91 },
        { keyword: 'GIS', count: 43 }
    ],
    extraConditionKeywordTop: [
        { keyword: '出差', count: 434 },
        { keyword: '吃苦', count: 289 },
        { keyword: 'C1 驾照', count: 235 },
        { keyword: '加班', count: 193 },
        { keyword: '抗压', count: 163 }
    ]
};
const graduateSkillGapData = ref<GraduateSkillGapViewData | null>(null);
const graduateSkillGapLoading = ref(false);
const graduateSkillGapError = ref('');
let graduateSkillGapRequestId = 0;

function pickKeywordTop(source: Array<{ keyword: string; count?: number }> | undefined, fallback: Array<{ keyword: string; count: number }>): Array<{ keyword: string; count: number }> {
    if (!Array.isArray(source) || source.length === 0) return fallback;
    return source.slice(0, 6).map(item => ({
        keyword: String(item.keyword || ''),
        count: toFiniteNumber(item.count, 0)
    })).filter(item => item.keyword);
}

function normalizeGraduateSkillGapData(data: GraduateSkillGapData | undefined): GraduateSkillGapViewData {
    const metrics = data?.metrics || {};
    const base = metrics.graduate_job_base;
    const cert = metrics.certificate_requirement;
    const compound = metrics.compound_skill_requirement;
    const expProj = metrics.experience_project_requirement;
    const extra = metrics.extra_condition_requirement;
    const salaryCmp = metrics.salary_comparison;
    return {
        generatedAt: data?.generatedAt,
        updatedAt: data?.updatedAt,
        allJobTotal: toFiniteNumber(base?.allJobTotal ?? salaryCmp?.allJobTotal, fallbackGraduateSkillGap.allJobTotal),
        graduateEligibleTotal: toFiniteNumber(base?.graduateEligibleTotal ?? salaryCmp?.graduateEligibleTotal, fallbackGraduateSkillGap.graduateEligibleTotal),
        graduateEligiblePercent: toFiniteNumber(base?.graduateEligiblePercent ?? salaryCmp?.graduateEligiblePercent, fallbackGraduateSkillGap.graduateEligiblePercent),
        certificateCount: toFiniteNumber(cert?.count, fallbackGraduateSkillGap.certificateCount),
        certificatePercent: toFiniteNumber(cert?.percent, fallbackGraduateSkillGap.certificatePercent),
        compoundCount: toFiniteNumber(compound?.count, fallbackGraduateSkillGap.compoundCount),
        compoundPercent: toFiniteNumber(compound?.percent, fallbackGraduateSkillGap.compoundPercent),
        experienceProjectCount: toFiniteNumber(expProj?.count, fallbackGraduateSkillGap.experienceProjectCount),
        experienceProjectPercent: toFiniteNumber(expProj?.percent, fallbackGraduateSkillGap.experienceProjectPercent),
        extraConditionCount: toFiniteNumber(extra?.count, fallbackGraduateSkillGap.extraConditionCount),
        extraConditionPercent: toFiniteNumber(extra?.percent, fallbackGraduateSkillGap.extraConditionPercent),
        graduateAvgSalary: toFiniteNumber(salaryCmp?.graduateEligibleSalary?.avgMonthlySalaryYuan, fallbackGraduateSkillGap.graduateAvgSalary),
        allJobAvgSalary: toFiniteNumber(salaryCmp?.allJobSalary?.avgMonthlySalaryYuan, fallbackGraduateSkillGap.allJobAvgSalary),
        salaryGapYuan: toFiniteNumber(salaryCmp?.monthlySalaryGapYuan, fallbackGraduateSkillGap.salaryGapYuan),
        salaryGapPercent: toFiniteNumber(salaryCmp?.monthlySalaryGapPercent, fallbackGraduateSkillGap.salaryGapPercent),
        certificateKeywordTop: pickKeywordTop(cert?.keywordTop, fallbackGraduateSkillGap.certificateKeywordTop),
        compoundKeywordTop: pickKeywordTop(compound?.keywordTop, fallbackGraduateSkillGap.compoundKeywordTop),
        extraConditionKeywordTop: pickKeywordTop(extra?.keywordTop, fallbackGraduateSkillGap.extraConditionKeywordTop)
    };
}

const graduateSkillGapViewData = computed(() => graduateSkillGapData.value || fallbackGraduateSkillGap);
const graduateSkillGapStatusText = computed(() => {
    if (graduateSkillGapLoading.value) return '正在实时查询数据库...';
    if (graduateSkillGapError.value) return `实时查询失败，当前显示兜底数据：${graduateSkillGapError.value}`;
    if (graduateSkillGapData.value?.updatedAt) return `实时查询数据库，更新时间：${graduateSkillGapData.value.updatedAt}`;
    if (graduateSkillGapData.value?.generatedAt) return `实时查询数据库，更新时间：${graduateSkillGapData.value.generatedAt}`;
    return '待实时查询数据库';
});
const graduateSkillGapItems = computed(() => {
    const data = graduateSkillGapViewData.value;
    const certKwText = data.certificateKeywordTop.map(item => `${item.keyword} <strong>${item.count.toLocaleString('zh-CN')}</strong>`).join('、');
    const compoundKwText = data.compoundKeywordTop.map(item => `${item.keyword} <strong>${item.count.toLocaleString('zh-CN')}</strong>`).join('、');
    const extraKwText = data.extraConditionKeywordTop.map(item => `${item.keyword} <strong>${item.count.toLocaleString('zh-CN')}</strong>`).join('、');
    const gapAbs = Math.abs(data.salaryGapYuan);
    const gapAbsPercent = Math.abs(data.salaryGapPercent);
    return [
        {
            title: '短板1：持证与合规意识不足',
            html: `BOSS 招聘 <strong>${data.allJobTotal.toLocaleString('zh-CN')}</strong> 个岗位中可投递应届/无经验岗位 <strong>${data.graduateEligibleTotal.toLocaleString('zh-CN')}</strong> 个（占比 <strong>${data.graduateEligiblePercent.toFixed(2)}%</strong>），其中 <strong>${data.certificateCount.toLocaleString('zh-CN')}</strong> 个（<strong>${data.certificatePercent.toFixed(2)}%</strong>）仍硬性要求持 CAAC/AOPA 等执照。常出现关键词：${certKwText}。说明毕业生只有课程经历、没有执照与空域/法规意识，进入经营性岗位会被直接卡住。`
        },
        {
            title: '短板2：复合技能不足（数据处理 / 测绘建模 / 编程）',
            html: `<strong>${data.compoundCount.toLocaleString('zh-CN')}</strong> 个应届可投岗位（<strong>${data.compoundPercent.toFixed(2)}%</strong>）要求数据处理、测绘建模、编程等复合技能。高频要求：${compoundKwText}。这部分岗位虽然总量不大但门槛集中，毕业生若只会飞、不会把采集数据转成正射影像、三维模型、巡检报告或代码脚本，等于失去 1/7 的应届可投盘子。`
        },
        {
            title: '短板3：行业经验与项目交付经验不足',
            html: `<strong>${data.experienceProjectCount.toLocaleString('zh-CN')}</strong> 个应届岗位（<strong>${data.experienceProjectPercent.toFixed(2)}%</strong>）即使写"应届可投"，正文仍要求"项目经验/行业经验/经验者优先"。高频出现"经验者优先""工作经验""相关经验"。说明企业把"应届"作为底线，但优先录用有实习、项目、行业经验的人——纯零经验应届会被同岗位的有经验者挤出。`
        },
        {
            title: '短板4：装调维护、外勤吃苦与软技能不足',
            html: `<strong>${data.extraConditionCount.toLocaleString('zh-CN')}</strong> 个应届岗位（<strong>${data.extraConditionPercent.toFixed(2)}%</strong>）要求 C1 驾照 / 出差 / 抗压 / 加班 / 吃苦 / 身体健康等附加条件。高频要求：${extraKwText}。无人机作业大量发生在外场、客户现场、异地项目,毕业生若没有 C1 驾照、不能驻外出差、缺乏现场协作和安全意识，会直接被招聘漏斗筛掉。`
        },
        {
            title: '短板5：应届可投递岗位仅占 1/3，薪资明显低于成熟岗',
            html: `应届可投递岗位仅 <strong>${data.graduateEligibleTotal.toLocaleString('zh-CN')}</strong> / <strong>${data.allJobTotal.toLocaleString('zh-CN')}</strong>（<strong>${data.graduateEligiblePercent.toFixed(2)}%</strong>），即近 <strong>2/3</strong> 岗位毕业生进不去。应届岗位平均月薪 <strong>${data.graduateAvgSalary.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</strong> 元，全部岗位 <strong>${data.allJobAvgSalary.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</strong> 元，差距 <strong>${gapAbs.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</strong> 元/月（<strong>${gapAbsPercent.toFixed(2)}%</strong>），印证"能直接上岗、无需岗前再培训"的熟练应届生极少。`
        }
    ];
});

// ================ 急需紧缺人才类型 (urgent-shortage-types) ================
interface UrgentTalentTypeScores {
    demandScore?: number;
    requirementScore?: number;
    salaryScore?: number;
    scarcityIndex?: number;
}
interface UrgentTalentTypeDetail {
    key?: string;
    label?: string;
    keywords?: string[];
    jobCount?: number;
    jobPercent?: number;
    certificateCount?: number;
    certificatePercent?: number;
    compoundSkillCount?: number;
    compoundSkillPercent?: number;
    avgExperienceYears?: number;
    salarySampleCount?: number;
    avgMonthlySalaryYuan?: number;
    medianMonthlySalaryYuan?: number;
    avgAnnualSalaryYuan?: number;
    medianAnnualSalaryYuan?: number;
    scores?: UrgentTalentTypeScores;
    rank?: number;
}
interface UrgentTalentRankItem {
    rank?: number;
    key?: string;
    label?: string;
    jobCount?: number;
    jobPercent?: number;
    scarcityIndex?: number;
}
interface UrgentTalentTypesData {
    generatedAt?: string;
    updatedAt?: string;
    metrics: {
        overall_ranking?: {
            ranking?: UrgentTalentRankItem[];
            unclassified?: { count?: number; percent?: number };
        };
        [key: string]: any;
    };
}
interface UrgentTalentTypesResponse {
    ok: boolean;
    data?: UrgentTalentTypesData;
    error?: string;
}
interface UrgentTalentTypeViewItem {
    rank: number;
    key: string;
    label: string;
    jobCount: number;
    jobPercent: number;
    scarcityIndex: number;
    certificatePercent: number;
    compoundSkillPercent: number;
    avgExperienceYears: number;
    avgMonthlySalaryYuan: number;
    medianMonthlySalaryYuan: number;
    category: 'volume' | 'highbar';
}
interface UrgentTalentTypesViewData {
    generatedAt?: string;
    updatedAt?: string;
    items: UrgentTalentTypeViewItem[];
}
const fallbackUrgentTalentTypes: UrgentTalentTypesViewData = {
    items: [
        { rank: 1, key: 'instructor', label: '教员', jobCount: 4750, jobPercent: 41.02, scarcityIndex: 60.33, certificatePercent: 46.99, compoundSkillPercent: 10.61, avgExperienceYears: 1.54, avgMonthlySalaryYuan: 7892.06, medianMonthlySalaryYuan: 6500, category: 'volume' },
        { rank: 2, key: 'flight_control_rd', label: '飞控研发', jobCount: 1168, jobPercent: 10.09, scarcityIndex: 53.43, certificatePercent: 7.96, compoundSkillPercent: 64.98, avgExperienceYears: 4.01, avgMonthlySalaryYuan: 20618.36, medianMonthlySalaryYuan: 16000, category: 'highbar' },
        { rank: 3, key: 'pilot', label: '飞手', jobCount: 3202, jobPercent: 27.65, scarcityIndex: 48.35, certificatePercent: 54.90, compoundSkillPercent: 18.64, avgExperienceYears: 1.40, avgMonthlySalaryYuan: 7430.76, medianMonthlySalaryYuan: 6500, category: 'volume' },
        { rank: 4, key: 'product_manager', label: '产品经理', jobCount: 140, jobPercent: 1.21, scarcityIndex: 38.92, certificatePercent: 10.71, compoundSkillPercent: 24.29, avgExperienceYears: 4.36, avgMonthlySalaryYuan: 18926.79, medianMonthlySalaryYuan: 16750, category: 'highbar' },
        { rank: 5, key: 'structure', label: '结构', jobCount: 339, jobPercent: 2.93, scarcityIndex: 32.90, certificatePercent: 10.32, compoundSkillPercent: 22.71, avgExperienceYears: 3.32, avgMonthlySalaryYuan: 14850.00, medianMonthlySalaryYuan: 9500, category: 'highbar' },
        { rank: 6, key: 'technical_support', label: '技术支持', jobCount: 492, jobPercent: 4.25, scarcityIndex: 28.83, certificatePercent: 31.30, compoundSkillPercent: 18.29, avgExperienceYears: 2.34, avgMonthlySalaryYuan: 10699.90, medianMonthlySalaryYuan: 7500, category: 'highbar' },
        { rank: 7, key: 'test', label: '测试', jobCount: 332, jobPercent: 2.87, scarcityIndex: 27.29, certificatePercent: 30.12, compoundSkillPercent: 22.59, avgExperienceYears: 2.08, avgMonthlySalaryYuan: 10743.96, medianMonthlySalaryYuan: 7650, category: 'highbar' },
        { rank: 8, key: 'plant_protection', label: '植保', jobCount: 585, jobPercent: 5.05, scarcityIndex: 22.61, certificatePercent: 23.93, compoundSkillPercent: 8.03, avgExperienceYears: 1.67, avgMonthlySalaryYuan: 8035.96, medianMonthlySalaryYuan: 6500, category: 'volume' }
    ]
};
const urgentTalentTypesData = ref<UrgentTalentTypesViewData | null>(null);
const urgentTalentTypesLoading = ref(false);
const urgentTalentTypesError = ref('');
let urgentTalentTypesRequestId = 0;

function categorizeUrgentType(detail: UrgentTalentTypeDetail | undefined, ranking: UrgentTalentRankItem | undefined): 'volume' | 'highbar' {
    const jobPercent = toFiniteNumber(detail?.jobPercent ?? ranking?.jobPercent, 0);
    const avgMonthlySalary = toFiniteNumber(detail?.avgMonthlySalaryYuan, 0);
    const avgExpYears = toFiniteNumber(detail?.avgExperienceYears, 0);
    const isLargeVolume = jobPercent >= 15;
    const isHighBar = avgMonthlySalary >= 12000 || avgExpYears >= 3;
    if (isHighBar && !isLargeVolume) return 'highbar';
    if (isLargeVolume && !isHighBar) return 'volume';
    return isHighBar ? 'highbar' : 'volume';
}

function normalizeUrgentTalentTypesData(data: UrgentTalentTypesData | undefined): UrgentTalentTypesViewData {
    const metrics = data?.metrics || {};
    const ranking = metrics.overall_ranking?.ranking;
    if (!Array.isArray(ranking) || ranking.length === 0) {
        return { generatedAt: data?.generatedAt, updatedAt: data?.updatedAt, items: fallbackUrgentTalentTypes.items };
    }
    const items: UrgentTalentTypeViewItem[] = ranking.map(rankItem => {
        const detailKey = rankItem.key ? `type_${rankItem.key}` : '';
        const detail = detailKey && metrics[detailKey] ? (metrics[detailKey].type as UrgentTalentTypeDetail) : undefined;
        return {
            rank: toFiniteNumber(rankItem.rank, 0),
            key: String(rankItem.key || ''),
            label: String(rankItem.label || detail?.label || ''),
            jobCount: toFiniteNumber(rankItem.jobCount ?? detail?.jobCount, 0),
            jobPercent: toFiniteNumber(rankItem.jobPercent ?? detail?.jobPercent, 0),
            scarcityIndex: toFiniteNumber(rankItem.scarcityIndex ?? detail?.scores?.scarcityIndex, 0),
            certificatePercent: toFiniteNumber(detail?.certificatePercent, 0),
            compoundSkillPercent: toFiniteNumber(detail?.compoundSkillPercent, 0),
            avgExperienceYears: toFiniteNumber(detail?.avgExperienceYears, 0),
            avgMonthlySalaryYuan: toFiniteNumber(detail?.avgMonthlySalaryYuan, 0),
            medianMonthlySalaryYuan: toFiniteNumber(detail?.medianMonthlySalaryYuan, 0),
            category: categorizeUrgentType(detail, rankItem)
        };
    });
    return { generatedAt: data?.generatedAt, updatedAt: data?.updatedAt, items };
}

const urgentTalentTypesViewData = computed(() => urgentTalentTypesData.value || fallbackUrgentTalentTypes);
const urgentTalentTypesStatusText = computed(() => {
    if (urgentTalentTypesLoading.value) return '正在实时查询数据库...';
    if (urgentTalentTypesError.value) return `实时查询失败，当前显示兜底数据：${urgentTalentTypesError.value}`;
    if (urgentTalentTypesData.value?.updatedAt) return `实时查询数据库，更新时间：${urgentTalentTypesData.value.updatedAt}`;
    if (urgentTalentTypesData.value?.generatedAt) return `实时查询数据库，更新时间：${urgentTalentTypesData.value.generatedAt}`;
    return '待实时查询数据库';
});
const urgentTalentTypesItems = computed(() => {
    const data = urgentTalentTypesViewData.value;
    const items = Array.isArray(data.items) ? data.items.slice(0, 6) : [];
    return items.map(item => {
        const tagText = item.category === 'highbar'
            ? '<span class="urgent-type-tag urgent-type-tag--highbar">高要求型稀缺</span>'
            : '<span class="urgent-type-tag urgent-type-tag--volume">数量型紧缺</span>';
        const reasonHtml = item.category === 'highbar'
            ? `平均月薪 <strong>${item.avgMonthlySalaryYuan.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</strong> 元、平均要求 <strong>${item.avgExperienceYears.toFixed(1)}</strong> 年经验、复合技能要求占 <strong>${item.compoundSkillPercent.toFixed(2)}%</strong>，门槛高、薪资高，企业愿意为合格人才支付溢价但合格供给不足。`
            : `BOSS 在招 <strong>${item.jobCount.toLocaleString('zh-CN')}</strong> 个岗位（<strong>${item.jobPercent.toFixed(2)}%</strong>），数量大、需求面广，是行业扩张直接吸纳的主流岗位。`;
        const certHtml = item.certificatePercent > 0 ? `持证要求 <strong>${item.certificatePercent.toFixed(2)}%</strong>` : '持证非硬性';
        return {
            title: `TOP${item.rank}：${item.label}`,
            html: `${tagText} 紧缺指数 <strong>${item.scarcityIndex.toFixed(2)}</strong>，岗位数 <strong>${item.jobCount.toLocaleString('zh-CN')}</strong>（占分类后 <strong>${item.jobPercent.toFixed(2)}%</strong>），${certHtml}，月薪中位数 <strong>${item.medianMonthlySalaryYuan.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</strong> 元。${reasonHtml}`
        };
    });
});

// 整体薪资待遇瀑布图（复用 EducationDistribution* 接口结构）
const SALARY_LEVEL_ORDER = ['2k以下', '2-4k', '4-6k', '6-8k', '8-10k', '10-15k', '15-20k', '20k以上'];
// 薪资区间对应的带单位标签（X 轴显示，强调是月薪金额）
const SALARY_LEVEL_LABELS: Record<string, string> = {
    '2k以下': '2000元以下',
    '2-4k': '2000-4000元',
    '4-6k': '4000-6000元',
    '6-8k': '6000-8000元',
    '8-10k': '8000-10000元',
    '10-15k': '1.0-1.5万元',
    '15-20k': '1.5-2.0万元',
    '20k以上': '2.0万元以上'
};
const fallbackSalaryDistribution: EducationDistributionData = {
    total: 12112,
    scope: { title: null, matchMode: 'all' },
    distribution: [
        { level: '2k以下', count: 57, percent: 0.47 },
        { level: '2-4k', count: 660, percent: 5.45 },
        { level: '4-6k', count: 3296, percent: 27.21 },
        { level: '6-8k', count: 3630, percent: 29.97 },
        { level: '8-10k', count: 1572, percent: 12.98 },
        { level: '10-15k', count: 1414, percent: 11.67 },
        { level: '15-20k', count: 389, percent: 3.21 },
        { level: '20k以上', count: 1094, percent: 9.03 }
    ],
    titleOptions: []
};
const salaryDistributionData = ref<EducationDistributionData | null>(null);
const salaryDistributionLoading = ref(false);
const salaryDistributionError = ref('');
const selectedSalaryTitle = ref('');
const selectedSalaryProvince = ref('');
let salaryDistributionRequestId = 0;

// 瀑布图：每个柱子从前一区间的累计百分比起跳
const salaryWaterfallBars = computed(() => {
    const data = salaryDistributionData.value || fallbackSalaryDistribution;
    let cumulative = 0;
    return SALARY_LEVEL_ORDER.map(level => {
        const found = data.distribution.find(item => item.level === level);
        const percent = found?.percent ?? 0;
        const count = found?.count ?? 0;
        const start = cumulative;
        cumulative += percent;
        return { level, salaryLabel: SALARY_LEVEL_LABELS[level] || level, count, percent, start, end: cumulative };
    });
});
const salaryDistributionTotal = computed(
    () => (salaryDistributionData.value || fallbackSalaryDistribution).total
);
const salaryTitleOptions = computed(
    () => (salaryDistributionData.value || fallbackSalaryDistribution).titleOptions || []
);
const salaryDistributionScopeLabel = computed(() => {
    const province = selectedSalaryProvince.value || '全国';
    const title = selectedSalaryTitle.value || '全行业';
    return `${province} · ${title}`;
});
const salaryDistributionStatusText = computed(() => {
    if (salaryDistributionLoading.value) return '正在实时查询数据库...';
    if (salaryDistributionError.value) return `实时查询失败，当前显示兜底数据：${salaryDistributionError.value}`;
    if (salaryDistributionData.value?.generatedAt) return `实时查询数据库，更新时间：${salaryDistributionData.value.generatedAt}`;
    return '待实时查询数据库';
});

// 薪酬梯度表（岗位 × 入门/成熟/高级薪酬 + 成长周期）
interface SalaryTierRow {
    title: string;
    count: number;
    entrySalary: string;
    midSalary: string;
    seniorSalary: string;
    growthYears: string;
}
interface SalaryTierData {
    generatedAt?: string;
    rows: SalaryTierRow[];
    titleOptions: EducationTitleOption[];
}
interface SalaryTierResponse {
    ok: boolean;
    data?: SalaryTierData;
    error?: string;
}
const SALARY_TIER_BASE_COUNT = 8;
const fallbackSalaryTier: SalaryTierData = {
    rows: [
        { title: '无人机飞手', count: 2100, entrySalary: '5-11万', midSalary: '6-12万', seniorSalary: '7-13万', growthYears: '3-5' },
        { title: '无人机教员', count: 1569, entrySalary: '6-11万', midSalary: '7-11万', seniorSalary: '6-12万', growthYears: '3-5' },
        { title: '无人机教练', count: 291, entrySalary: '5-10万', midSalary: '7-11万', seniorSalary: '数据空白', growthYears: '4-6' },
        { title: '无人机老师', count: 181, entrySalary: '4-10万', midSalary: '5-9万', seniorSalary: '数据空白', growthYears: '4-6' },
        { title: '植保无人机飞手', count: 172, entrySalary: '5-11万', midSalary: '7-13万', seniorSalary: '数据空白', growthYears: '4-6' },
        { title: '无人机培训教员', count: 128, entrySalary: '5-10万', midSalary: '8-12万', seniorSalary: '数据空白', growthYears: '4-6' },
        { title: '无人机教师', count: 114, entrySalary: '4-9万', midSalary: '7-10万', seniorSalary: '数据空白', growthYears: '4-6' },
        { title: '青少年无人机教练', count: 108, entrySalary: '5-8万', midSalary: '7-8万', seniorSalary: '数据空白', growthYears: '4-6' }
    ],
    titleOptions: []
};
const salaryTierData = ref<SalaryTierData | null>(null);
const salaryTierLoading = ref(false);
const salaryTierError = ref('');
const salaryTierCustomTitles = ref<string[]>([]);
const salaryTierDeletedTitles = ref<string[]>([]);

const salaryTierStatusText = computed(() => {
    if (salaryTierLoading.value) return '正在实时查询数据库...';
    if (salaryTierError.value) return `实时查询失败，当前显示兜底数据：${salaryTierError.value}`;
    if (salaryTierData.value?.generatedAt) return `实时查询数据库，更新时间：${salaryTierData.value.generatedAt}`;
    return '待实时查询数据库';
});
const salaryTierAllRows = computed(() => (salaryTierData.value || fallbackSalaryTier).rows);
const salaryTierTitleOptions = computed(
    () => (salaryTierData.value || fallbackSalaryTier).titleOptions || []
);
// 表格显示：默认前 8 行 + 已添加的自定义行，去掉已删除的
const salaryTierDisplayRows = computed(() => {
    const deleted = new Set(salaryTierDeletedTitles.value);
    const all = salaryTierAllRows.value;
    const baseTitles = all.slice(0, SALARY_TIER_BASE_COUNT).map(r => r.title);
    const shownTitles = [...baseTitles, ...salaryTierCustomTitles.value];
    const seen = new Set<string>();
    const result: SalaryTierRow[] = [];
    for (const title of shownTitles) {
        if (deleted.has(title) || seen.has(title)) continue;
        seen.add(title);
        const row = all.find(r => r.title === title);
        if (row) result.push(row);
    }
    return result;
});
// 「添加新职业」下拉可选项：API 里有、但当前未显示的岗位
const salaryTierAddableTitles = computed(() => {
    const shown = new Set(salaryTierDisplayRows.value.map(r => r.title));
    return salaryTierAllRows.value.filter(r => !shown.has(r.title)).map(r => r.title);
});
function addSalaryTierRow(event: Event) {
    const title = (event.target as HTMLSelectElement).value;
    if (!title) return;
    salaryTierDeletedTitles.value = salaryTierDeletedTitles.value.filter(t => t !== title);
    if (!salaryTierCustomTitles.value.includes(title)) {
        salaryTierCustomTitles.value = [...salaryTierCustomTitles.value, title];
    }
    (event.target as HTMLSelectElement).value = '';
}
function removeSalaryTierRow(title: string) {
    salaryTierCustomTitles.value = salaryTierCustomTitles.value.filter(t => t !== title);
    if (!salaryTierDeletedTitles.value.includes(title)) {
        salaryTierDeletedTitles.value = [...salaryTierDeletedTitles.value, title];
    }
}
async function handleSalaryProvinceChange() {
    selectedSalaryTitle.value = '';
    salaryTierCustomTitles.value = [];
    salaryTierDeletedTitles.value = [];
    await Promise.all([loadSalaryDistribution(), loadSalaryTier()]);
}

const sampleDistributionStatusText = computed(() => {
    if (sampleDistributionLoading.value) return '正在实时查询数据库...';
    if (sampleDistributionError.value) return `实时查询失败，当前显示兜底数据：${sampleDistributionError.value}`;
    if (sampleDistributionData.value?.generatedAt) return `实时查询数据库，更新时间：${sampleDistributionData.value.generatedAt}`;
    return '待实时查询数据库';
});
const surveyPurposeParagraphs = ref<string[]>([
    '本次调研的核心目的在于，立足全国无人机产业快速发展的宏观背景，系统摸清陕西省无人机产业链相关企业的用人需求总量、人才缺口规模、紧缺岗位结构以及不同企业性质与规模下的需求差异，同时全面了解省内本科、高职、中职等各层次院校无人机相关专业的布局设置、招生培养规模、课程体系与实训条件、毕业生就业去向等人才供给现状。在此基础上，将产业需求侧与院校供给侧进行精准对标与交叉比对，重点识别人才供需在数量、层次、技能及地域等维度上存在的错位与缺口，深入分析产生供需脱节的关键原因，如课程内容滞后于技术发展、实训装备与企业生产实际脱节、产教融合深度不足等核心矛盾，从而为政府相关部门制定产业人才政策、院校优化专业布局与课程体系、企业完善人力资源规划提供客观、量化的数据支撑和决策参考，最终推动陕西省无人机产业与专业人才培养的深度融合与高质量发展。'
]);
const surveyPurposeLoading = ref(false);
const surveyPurposeError = ref('');
const workflowSteps = ref<WorkflowStep[]>([]);

type RegionProjectTier = '精确' | '模糊' | '未披露';

interface RegionProjectItem {
    enterName: string;
    location: string;
    detAddr: string;
    invAmount_raw: string;
    invAmount_normalized_yuan: number | null;
    invAmountTier: RegionProjectTier;
    is_uav_related?: boolean;
    is_recent?: boolean;
    investors: string;
    year: number | string;
    tradeDate: string;
    busScope: string;
    compProf: string;
}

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
const talentRankData = ref<TalentDemandRankData | null>(null);
const talentRankLoading = ref(false);
const talentRankError = ref('');
const talentRankCustomRows = ref<Array<{ id: number; title: string }>>([]);
let talentRankCustomRowId = 0;
const talentRankDeletedBaseTitles = ref<string[]>([]);
const jobGroupCustomRows = ref<Array<{ id: number; type: string; name: string }>>([]);
let jobGroupCustomRowId = 0;
const jobGroupDeletedBaseNames = ref<string[]>([]);
let regionProjectRequestId = 0;
let talentRankRequestId = 0;
const TALENT_RANK_FETCH_LIMIT = 200;

const fallbackProvinceOptions = ['陕西省', '广东省', '北京市', '上海市', '江苏省', '浙江省', '四川省'];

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

function normalizeRegionApiItems<T>(payload: unknown): T[] {
    const body = payload as { ok?: boolean; data?: unknown; items?: unknown; error?: string };
    if (body?.ok === false) throw new Error(body.error || '区域项目查询失败');
    const data = body?.data as { items?: unknown } | unknown[] | undefined;
    const nestedItems = !Array.isArray(data) && data && Array.isArray((data as { items?: unknown }).items)
        ? (data as { items: unknown[] }).items
        : undefined;
    const items = Array.isArray(data) ? data : nestedItems || body.items;
    return Array.isArray(items) ? (items as T[]) : [];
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
        is_uav_related: Boolean(project.is_uav_related),
        is_recent: Boolean(project.is_recent),
        investors: project.investors || '',
        year: project.year || '',
        tradeDate: project.tradeDate || '',
        busScope: project.busScope || '',
        compProf: project.compProf || ''
    };
}

function isHighQualityProject(project: RegionProjectItem) {
    return (
        project.invAmountTier === '精确'
        && typeof project.invAmount_normalized_yuan === 'number'
        && Boolean(project.is_uav_related)
        && Boolean(project.is_recent)
    );
}

function sortRegionProjects(projects: RegionProjectItem[]) {
    const tierWeight: Record<RegionProjectTier, number> = { '精确': 0, '模糊': 1, '未披露': 2 };
    return [...projects].sort((a, b) => {
        const qualityDiff = (isHighQualityProject(a) ? 0 : 1) - (isHighQualityProject(b) ? 0 : 1);
        if (qualityDiff !== 0) return qualityDiff;
        const tierDiff = tierWeight[a.invAmountTier] - tierWeight[b.invAmountTier];
        if (tierDiff !== 0) return tierDiff;
        const amountDiff = (b.invAmount_normalized_yuan || -1) - (a.invAmount_normalized_yuan || -1);
        if (amountDiff !== 0) return amountDiff;
        return String(b.tradeDate || '').localeCompare(String(a.tradeDate || ''));
    });
}

function formatRegionProjectAmount(project: RegionProjectItem) {
    if (project.invAmountTier === '未披露') return '未披露';
    const amount = project.invAmount_raw || '—';
    return project.invAmountTier === '精确' ? `💎 ${amount}` : amount;
}

function formatRegionProjectAmountWanyuan(project: RegionProjectItem) {
    if (project.invAmountTier === '未披露' || project.invAmount_normalized_yuan === null) return '未披露';
    const wanyuan = project.invAmount_normalized_yuan / 10000;
    if (wanyuan >= 10000) return wanyuan.toLocaleString('zh-CN', { maximumFractionDigits: 0 });
    return wanyuan.toLocaleString('zh-CN', { maximumFractionDigits: 2 });
}

function formatProjectYear(tradeDate: string) {
    return tradeDate?.slice(0, 4) || '—';
}

function formatDemandCount(count: number | null) {
    return typeof count === 'number' ? count.toLocaleString('zh-CN') : '—';
}

function formatDemandRank(rank: number | null) {
    return typeof rank === 'number' ? `第 ${rank} 位` : '—';
}

const focusAreaKeywords: Array<{ pattern: RegExp; label: string }> = [
    { pattern: /eVTOL|电动垂直起降|垂直起降|载人飞行/, label: 'eVTOL / 载人飞行' },
    { pattern: /植保|农林|农业|喷洒|施药/, label: '农林植保' },
    { pattern: /物流|配送|货运/, label: '物流配送' },
    { pattern: /电力|巡检|输变电|输电/, label: '电力巡检' },
    { pattern: /测绘|遥感|地理信息|GIS|RTK/, label: '测绘遥感' },
    { pattern: /应急|救援|消防|抢险/, label: '应急救援' },
    { pattern: /军用|军事|国防/, label: '军用无人机' },
    { pattern: /飞控|飞行控制|主控芯片/, label: '飞控系统' },
    { pattern: /发动机|动力|电机|电池/, label: '动力系统' },
    { pattern: /低空|通航|通用航空/, label: '低空 / 通航' },
    { pattern: /无人机|UAV|无人驾驶航空器|无人飞行器/, label: '无人机' },
    { pattern: /航天|火箭|卫星/, label: '航天装备' },
    { pattern: /航空器|航空电子|航空材料/, label: '航空产业链' }
];

function getProjectFocusArea(project: RegionProjectItem) {
    const text = `${project.busScope || ''} ${project.compProf || ''}`;
    for (const { pattern, label } of focusAreaKeywords) {
        if (pattern.test(text)) return label;
    }
    return '无人机';
}

function getProjectShortLocation(project: RegionProjectItem) {
    if (!project.location) return '—';
    const parts = project.location.split('-').filter(part => part && part !== '未披露');
    if (parts.length >= 2) return parts.slice(0, 2).join(' ');
    return parts[0] || '—';
}

const staticProvinceOptions = normalizeRegionApiItems<string>(regionProvinceOptions);
const staticNationalRegionProjects = normalizeRegionApiItems<RegionProjectItem>(nationalRegionTop10).map(normalizeRegionProject);

const REGION_PROJECTS_FETCH_LIMIT = 100;

const sortedRegionProjects = computed(() => sortRegionProjects(regionProjects.value));
const topRegionProjects = computed(() => sortedRegionProjects.value.slice(0, 10));

const talentRankScopeLabel = computed(() => {
    const scope = [selectedProvince.value, selectedCity.value].filter(Boolean).join(' / ');
    return scope || '全国';
});

function buildTalentRankRow(
    title: string,
    data: TalentDemandRankData,
    regionalMap: Map<string, TalentDemandRankItem>,
    options: { key: string; editable?: boolean; customId?: number; baseTitle?: string }
): TalentDemandRankRow {
    const nationalItem = findTalentRankItemByTitle(data.national, title);
    const regionalItem = regionalMap.get(title) || findTalentRankItemByTitle(data.regional, title);
    const otherItem = findTalentOtherTitleByTitle(data.otherTitles, title);
    return {
        key: options.key,
        title,
        nationalCount: nationalItem?.count ?? otherItem?.nationalCount ?? null,
        nationalRank: nationalItem?.rank ?? otherItem?.nationalRank ?? null,
        regionalCount: regionalItem?.count ?? null,
        regionalRank: regionalItem?.rank ?? null,
        baseTitle: options.baseTitle,
        editable: options.editable,
        customId: options.customId
    };
}

const talentRankRows = computed<TalentDemandRankRow[]>(() => {
    const data = talentRankData.value || fallbackTalentDemandRank;
    const regionalMap = new Map(data.regional.map(item => [item.title, item]));
    const seen = new Set<string>();
    const deletedBaseTitles = new Set(talentRankDeletedBaseTitles.value);
    const defaultTitles = (data.national.length
        ? [...data.national]
            .sort((a, b) => {
                if (a.count !== b.count) return b.count - a.count;
                return a.rank - b.rank;
            })
            .slice(0, 8)
        : fallbackTalentDemandRank.national
    ).map(item => item.title);
    const baseRows = defaultTitles
        .filter(title => {
            if (deletedBaseTitles.has(title)) return false;
            if (seen.has(title)) return false;
            seen.add(title);
            return true;
        })
        .map(title => buildTalentRankRow(title, data, regionalMap, { key: `base-${title}`, baseTitle: title }))
        .sort((a, b) => {
            const aCount = a.nationalCount ?? -1;
            const bCount = b.nationalCount ?? -1;
            if (aCount !== bCount) return bCount - aCount;
            const aRank = a.nationalRank ?? Number.MAX_SAFE_INTEGER;
            const bRank = b.nationalRank ?? Number.MAX_SAFE_INTEGER;
            return aRank - bRank;
        });

    const customRows = talentRankCustomRows.value.map(row => {
        if (row.title) seen.add(row.title);
        return buildTalentRankRow(row.title, data, regionalMap, {
            key: `custom-${row.id}`,
            editable: true,
            customId: row.id
        });
    });

    return [...baseRows, ...customRows];
});

const talentRankTitleOptions = computed(() => {
    const data = talentRankData.value || fallbackTalentDemandRank;
    return Array.from(new Set(data.otherTitles.map(item => item.title)));
});

const talentRankAddableTitles = computed(() => {
    const data = talentRankData.value || fallbackTalentDemandRank;
    const allTitles = Array.from(new Set([
        ...data.national.map(item => item.title),
        ...data.regional.map(item => item.title),
        ...data.otherTitles.map(item => item.title)
    ]));
    const selectedTitles = new Set(talentRankRows.value
        .map(row => row.title)
        .filter(Boolean));
    return allTitles.filter(title => !selectedTitles.has(title));
});

function addTalentRankRow(event: Event) {
    const title = (event.target as HTMLSelectElement).value;
    if (!title) return;
    talentRankDeletedBaseTitles.value = talentRankDeletedBaseTitles.value.filter(t => t !== title);
    const alreadyShown = talentRankRows.value.some(row => row.title === title);
    if (!alreadyShown) {
        talentRankCustomRowId += 1;
        talentRankCustomRows.value = [...talentRankCustomRows.value, { id: talentRankCustomRowId, title }];
        loadTalentDemandRankTitle(title);
    }
    (event.target as HTMLSelectElement).value = '';
}

function removeTalentRankRow(row: TalentDemandRankRow) {
    if (typeof row.customId === 'number') {
        talentRankCustomRows.value = talentRankCustomRows.value.filter(item => item.id !== row.customId);
        return;
    }
    const title = row.baseTitle || row.title;
    if (title && !talentRankDeletedBaseTitles.value.includes(title)) {
        talentRankDeletedBaseTitles.value = [...talentRankDeletedBaseTitles.value, title];
    }
}

function getJobGroupTemplate(name: string) {
    return jobGroupTableRows.find(row => row.name === name)
        || jobGroupExtraRows.find(row => row.name === name);
}

function normalizeJobTitle(title: string) {
    return title.replace(/\s+/g, '').replace(/[／/]/g, '/').trim();
}

function getTalentDemandCountForTitle(title: string) {
    if (!title) return null;
    const data = talentRankData.value || fallbackTalentDemandRank;
    const normalizedTitle = normalizeJobTitle(title);
    const matchItem = (items: Array<TalentDemandRankItem | TalentDemandOtherTitle>) => items.find(item => {
        const itemTitle = 'title' in item ? item.title : '';
        const normalizedItemTitle = normalizeJobTitle(itemTitle);
        return normalizedTitle === normalizedItemTitle
            || normalizedTitle.includes(normalizedItemTitle)
            || normalizedItemTitle.includes(normalizedTitle);
    });
    const regionalItem = matchItem(data.regional) as TalentDemandRankItem | undefined;
    if (typeof regionalItem?.count === 'number') return regionalItem.count;
    const nationalItem = matchItem(data.national) as TalentDemandRankItem | undefined;
    if (typeof nationalItem?.count === 'number') return nationalItem.count;
    const otherItem = matchItem(data.otherTitles) as TalentDemandOtherTitle | undefined;
    if (typeof otherItem?.nationalCount === 'number') return otherItem.nationalCount;
    return null;
}

function getJobGroupRows(rows: JobGroupRow[] = []): JobGroupDisplayRow[] {
    const deletedBaseNames = new Set(jobGroupDeletedBaseNames.value);
    const baseRows = rows
        .filter(row => !deletedBaseNames.has(row.name))
        .map(row => ({
            ...row,
            key: `base-${row.type}-${row.name}`,
            baseName: row.name,
            demandSortCount: getTalentDemandCountForTitle(row.name) ?? 0
        }));
    const customRows = jobGroupCustomRows.value.map(row => {
        const template = getJobGroupTemplate(row.name);
        const rowType = row.type || template?.type || (row.name ? inferJobGroupType(row.name) : '');
        const fallback = rowType ? jobGroupFallbackByType[rowType] : undefined;
        const hasName = Boolean(row.name);
        return {
            type: rowType,
            name: row.name,
            responsibilities: template?.responsibilities
                || (hasName ? fallback?.responsibilities : undefined)
                || [],
            tasks: template?.tasks
                || (hasName ? fallback?.tasks : undefined)
                || [],
            key: `custom-${row.id}`,
            editable: true,
            customId: row.id,
            demandSortCount: getTalentDemandCountForTitle(row.name) ?? -1,
            originalIndex: rows.length + row.id
        };
    });
    return [...baseRows, ...customRows];
}

const jobGroupNameOptions = computed(() => {
    const names = [
        ...jobGroupTableRows.map(row => row.name),
        ...fallbackTalentDemandRank.national.map(item => item.title),
        ...fallbackTalentDemandRank.otherTitles.map(item => item.title),
        ...talentRankTitleOptions.value
    ];
    return Array.from(new Set(names));
});

const jobGroupTypeOptions = ['飞行操控类', '装调检修类', '行业应用类', '技术支持与销售类', '研发设计类'];

const JOB_GROUP_TYPE_KEYWORDS: Array<{ type: string; keywords: string[] }> = [
    { type: '行业应用类', keywords: ['植保', '巡检', '测绘', '航拍', '电力巡', '农业', '喷洒', '应用'] },
    { type: '研发设计类', keywords: ['飞控', '研发', '结构', '算法', '工程师', '测试', '硬件', '嵌入式', '仿真', '设计'] },
    { type: '技术支持与销售类', keywords: ['技术支持', '售前', '售后', '销售', '产品经理', '项目经理', '方案', '客户', '商务'] },
    { type: '装调检修类', keywords: ['装调', '装配', '调试', '维修', '检修', '维保', '保养', '运维'] },
    { type: '飞行操控类', keywords: ['飞手', '驾驶', '操控', '操作', '机长', '教员', '教练', '老师', '教师', '助教', '飞行'] }
];

function inferJobGroupType(name: string): string {
    const template = getJobGroupTemplate(name);
    if (template?.type) return template.type;
    const normalized = normalizeJobTitle(name);
    for (const entry of JOB_GROUP_TYPE_KEYWORDS) {
        if (entry.keywords.some(keyword => normalized.includes(keyword))) return entry.type;
    }
    return '';
}

function getJobGroupNameOptions(type = '', currentName = '') {
    const selectedNames = new Set(getJobGroupRows(jobGroupTableRows)
        .map(row => row.name)
        .filter(name => name && name !== currentName));
    return jobGroupNameOptions.value.filter(name => {
        if (selectedNames.has(name)) return false;
        return type ? inferJobGroupType(name) === type : true;
    });
}

function addJobGroupRow() {
    jobGroupCustomRowId += 1;
    jobGroupCustomRows.value = [...jobGroupCustomRows.value, { id: jobGroupCustomRowId, type: '', name: '' }];
}

function updateJobGroupCustomRow(id: number | undefined, event: Event) {
    if (typeof id !== 'number') return;
    const name = (event.target as HTMLSelectElement).value;
    jobGroupCustomRows.value = jobGroupCustomRows.value.map(row => (
        row.id === id ? { ...row, name, type: inferJobGroupType(name) || row.type } : row
    ));
}

function updateJobGroupCustomRowType(id: number | undefined, event: Event) {
    if (typeof id !== 'number') return;
    const type = (event.target as HTMLSelectElement).value;
    jobGroupCustomRows.value = jobGroupCustomRows.value.map(row => (
        row.id === id
            ? {
                ...row,
                type,
                name: !type || inferJobGroupType(row.name) === type ? row.name : ''
            }
            : row
    ));
}

function removeJobGroupRow(row: JobGroupDisplayRow) {
    if (typeof row.customId === 'number') {
        jobGroupCustomRows.value = jobGroupCustomRows.value.filter(item => item.id !== row.customId);
        return;
    }
    const name = row.baseName || row.name;
    if (name && !jobGroupDeletedBaseNames.value.includes(name)) {
        jobGroupDeletedBaseNames.value = [...jobGroupDeletedBaseNames.value, name];
    }
}

const regionProjectScopeLabel = computed(() => {
    const scope = [selectedProvince.value, selectedCity.value].filter(Boolean).join(' / ');
    const total = sortedRegionProjects.value.length;
    const scopeText = scope ? `${scope}` : '全国';
    return `${scopeText} 重点项目 (显示前 ${Math.min(10, total)} 条 / 共 ${total} 条)`;
});
const activeRegionalCity = ref('');
const focusedProvinceName = ref('');
const hoveredProvinceName = ref('');
let workflowSource: EventSource | null = null;
let workflowFallbackTimer: number | null = null;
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
const nationalLowAltitudeFeature =
    '当前，中国无人机产业正处于高速增长和体系化发展的关键阶段，是低空经济的重要支撑。我国已成为全球最大的民用无人机生产与消费市场，民用无人机市场规模由2020年的587.90亿元增长至2024年的约1468亿元，2025年低空经济整体市场规模突破1.5万亿元，注册无人机、运营企业和操控员数量同步快速增长。政策层面，低空经济被纳入国家战略性新兴产业布局，新修订的《中华人民共和国民用航空法》以及无人机实名登记、运行识别等强制性标准相继实施，推动无人机管理进入规范化、可追溯阶段。产业链方面，我国已形成“核心零部件与材料—整机制造与系统集成—行业应用服务”的完整链条，工业级无人机在农林植保、电力巡检、测绘遥感、应急救援、物流配送等场景加速落地，eVTOL 等新形态也在推动低空经济扩容。区域上，粤港澳大湾区、京津冀、长三角和成渝地区形成主要集聚带，广东在消费级和工业级无人机领域优势突出。伴随产业快速扩张，飞行操控、装调检修、数据处理、系统运维等岗位需求持续增加，人才供给压力仍较明显。';
const provinceLowAltitudeFeatures: Record<string, string> = {
    陕西省:
        '陕西省无人机研发制造企业已超过400家，基本形成“高端研发在西安、飞行测试培训在榆林、制造与应用在多市多点开花”的产业格局，呈现出“高端研发强、应用技能弱”的结构性矛盾，产业链熟练技术人员和基层运维人员需求缺口持续扩大。在高素质技术技能人才培养上，2025年11月陕西省出台大规模职业技能提升培训实施方案（2025—2027年底），聚焦高精尖产业与急需行业，将低空经济纳入分行业领域全覆盖培训范畴，明确鼓励开展无人机驾驶员、无人机装调检修工等相关职业技能培训。省人社厅通过“揭榜挂帅”培训项目机制，确定陕西工程科技高级技工学校承担“无人机装调检修工”培训项目、陕西航空技师学院承担“无人机驾驶员”培训项目。在产教协同路径上，“陕西省低空经济技术应用市域产教联合体”由西咸新区空港新城联合13所高校、73家企业组建，获批陕西省2025年职业教育产教融合重点项目，计划2026年培养技术技能人才200人次以上，校企共建1—2个实训基地，联合攻关2项以上关键技术、申请3—5项专利。西咸新区无人机试飞基地作为陕西省首家民用无人机试飞基地，已部署20套5G-A通感基站，获批约120平方公里空域，6条航线覆盖西咸、高新等区域，13家企业入驻，完成飞手培训超200人，在无人机组装与调试、飞行操控等领域对技术技能型人才培养需求持续增长。',
    重庆市:
        '重庆市将低空经济作为现代化产业体系和城市治理能力建设的重要方向，已提出到2027年基本建成制度规则、设施网络、运行服务和产业生态相互支撑的发展体系。结合山地城市、两江四岸、丘陵山区和成渝地区双城经济圈场景，重庆低空应用重点覆盖应急救援、森林防火、地质灾害巡查、城市消防、交通巡检、水利巡查、物流配送、文旅观光和智慧治理等方向。低空安全与技术相关专业可重点对接飞行安全管控、低空运行监测、无人机巡检、应急通信、空域协同、设备维护和作业风险处置等岗位能力。'
};

const cityLowAltitudeFeatures: Record<string, string> = {
    西安市: '西安作为全省“一核心”引领区，聚焦研发设计、科技创新与总部经济，依托阎良航空基地、西安航天基地、西安高新区、西咸新区等平台形成覆盖研发、制造、运营的完整产业链。低空经济相关企业超600家，秦创原无人机产业创新聚集区已汇聚企业108家，营收突破25亿元，实现产业链上中下游全覆盖。产业发展催生大量技术技能人才需求，高新区低空经济领域急需无人机算法工程师、垂直起降固定翼飞手、无人机组装等岗位，西咸新区紧缺人才目录涉及无人机仿真技术、飞控系统研发、电气装配调试等技能岗位。',
    铜川市: '铜川坚持“空域+产业+应用”三向发力，已获批专属低空空域和民用无人驾驶航空器运营合格证，中大型固定翼货运无人机“红色耀州”完成首飞。低空经济产业园重点培育无人机研发制造、试飞测试、培训教育等产业，全市正在拓展航空飞行试验、无人机物流配送及智能飞行调度等场景，在涡喷发动机测试、无人机飞手、装调维修等岗位对技术技能型人才需求迫切。',
    宝鸡市: '宝鸡金台区获批86平方公里低空飞行空域，已建成全省首个5G-A通感一体化低空管理系统，构建“两区两带一平台”空间格局。蟠龙高新区系统布局年产能2000架工业级无人机项目，围绕农林植保、消防救援、地理测绘等领域引入研发及集成企业，同步建设无人机装配生产线。金台区将无人机系统工程师等纳入重点产业链急需紧缺人才目录，推动无人机操作手、无人机装调检修工学岗匹配培训。',
    咸阳市: '咸阳以礼泉县为核心打造全链条低空经济示范区，首创“西安研发、礼泉转化”模式，建成集研发试制、检测验证、试验飞行、适航服务、飞手培训于一体的无人机试飞基地，获批800平方公里专属飞行空域，组建全市首家低空经济公司，首批规划50条物流配送航线。随着无人机培训基地等项目落地，无人机飞手、维检修及智慧物流运营等技能型岗位用工需求持续攀升。',
    渭南市: '渭南引进华鹰航空HE-1重载吨级无人机总装基地项目，拟设立低空经济产业基金，建设大型无人机HE-1总装基地，实现低空经济产业链由“0”到“1”的突破。富阎无人机产业园正式开工，打造集研发、整机及关键部件制造于一体的现代化生产基地。依托航空工业民机试飞中心与蒲城内府通用机场平台，渭南在无人机整机组装、关键部件生产、测试维修等环节亟需高技能人才。',
    延安市: '延安加快编制低空经济“十五五”发展规划，将高新区作为低空经济示范区，已谋划储备低空经济项目58个，总投资达54.03亿元，并推广低空物流、无人配送等模式。黄陵县完成通航产业发展规划，开展低空旅游、无人机飞行培训等项目。宝塔区已建成无人机驾驶员培训基地与无人机飞手培训中心，在无人机飞手、低空物流、智慧植保及应急保障等岗位形成规模化培训需求。',
    汉中市: '汉中锚定建设“西汉蓉”航空产业带重要节点城市，低空经济数字化基建项目采用“政府搭台、国企引领、市场协同”的模式，构建“通导监反”一体化基础设施，搭建低空飞行服务平台与数字孪生数据中台，开发政务巡检、文旅体验、应急救援、低空物流等场景。低空飞行器试飞检测基地和城固低空飞行装备智能制造基地加快推进，在无人机飞行服务、系统运维、数据管理及植保应用等环节对技能型人才需求紧迫。',
    榆林市: '榆林作为全国首批民用无人驾驶航空试验区，获批建设国家级民用无人驾驶航空试验区并获支持建设全国低空经济先行区。靖边低空经济产业园以试验测试、装备制造、应用开发为核心，拥有5000平方公里不限高隔离试飞空域，可满足各类无人机多任务试验测试需求。依托专业无人机试验测试中心、适航认证中心、驾驶员培训中心和城际低空物流航线，榆林对无人机驾驶员、装调维修、能源巡检和适航业务等技能人才需求持续旺盛。',
    安康市: '安康正推进低空经济高质量发展行动方案，低空经济发展有限公司已获得民用无人驾驶航空器运营合格证及中心城区空域使用权，推动低空智能网系统建设。市人社局已将无人机驾驶员、无人机装调检修工等新职业纳入政府补贴性培训项目，白河县依托职业教育开展无人机驾驶员培训，围绕低空物流配送、应急救援、沿江巡检及智慧农业植保等场景培养基层飞行和运维保障技能人才。',
    商洛市: '商洛致力打造全省首个“低空经济示范市”，丹凤县依托通用机场加快建设高端无人机智能制造产业园，建成数字化智能化生产线和地理信息大数据算力中心，重点发展通用航空、无人机整机制造、大数据应用等产业。全市获批建设市校共建无人机研发应用重点实验室，聚焦复杂山地环境研发抗干扰飞控等核心技术，并通过“丹凤飞手”劳务品牌精准培养无人机驾驶人才。'
};

const activeRegionalCityText = computed(() => ({
    name: hoveredProvinceName.value
        ? cleanRegionLabel(hoveredProvinceName.value)
        : activeRegionalCity.value
          ? cleanRegionLabel(activeRegionalCity.value)
          : focusedProvinceName.value
            ? cleanRegionLabel(focusedProvinceName.value)
            : '全国',
    content:
        (hoveredProvinceName.value ? provinceLowAltitudeFeatures[hoveredProvinceName.value] : '') ||
        (activeRegionalCity.value ? cityLowAltitudeFeatures[activeRegionalCity.value] : '') ||
        (focusedProvinceName.value ? provinceLowAltitudeFeatures[focusedProvinceName.value] : '') ||
        nationalLowAltitudeFeature ||
        '该地区低空经济区域背景数据待补充。'
}));

const embeddedGeoJsonText =
    shaanxiStandaloneHtml.match(/<script type="application\/json" id="embedded-shaanxi-geo">([\s\S]*?)<\/script>/)?.[1] || '';
const embeddedChinaGeoJsonText =
    shaanxiStandaloneHtml.match(/<script type="application\/json" id="embedded-china-geo">([\s\S]*?)<\/script>/)?.[1] || '';
const embeddedProvinceGeoJsonText = chinaProvincesGeo;

const placeholder =
    '本节围绕无人机产业人才需求、岗位能力结构、院校专业建设和区域发展情况展开分析，为后续课程体系、实训条件与人才培养方案优化提供依据。';

const jobGroupTableRows: JobGroupRow[] = [
    {
        type: '飞行操控类',
        name: '无人机教员/教练',
        responsibilities: [
            '依据 CAAC 培训大纲、学校或机构教学计划,承担无人机理论、模拟、实操和地面站课程教学。',
            '指导学员完成起降、悬停、航线飞行、应急处置等规范化训练,提升考试通过率和安全操作能力。',
            '参与课程体系、教学大纲、教案课件、题库和实操考核标准建设,结合法规和行业应用更新教学内容。',
            '跟踪学员学习进度、训练记录、考核结果和证照报考,提供分层教学、考前辅导和个性化指导。',
            '管理教学无人机、模拟器、遥控器、电池和训练场地,落实教学飞行安全与设备维护责任。'
        ],
        tasks: [
            '备课并讲授航空法规、飞行原理、航空气象、任务规划、地面站等理论课程。',
            '组织模拟飞行和外场带飞,示范标准动作并纠正学员不规范操作。',
            '安排阶段测评、模拟考试、考前辅导和证照报名材料跟进。',
            '检查、调试、保养教学设备,建立设备台账和故障记录。',
            '参与教研、课程更新、招生演示、院校合作或青少年科技教育活动。'
        ]
    },
    {
        type: '飞行操控类',
        name: '无人机驾驶员/飞手',
        responsibilities: [
            '按项目任务和民航管理要求,独立完成无人机起降、航线规划、现场作业、数据采集、航拍或巡检等飞行任务。',
            '负责飞行前检查、空域和现场环境评估、飞行过程监控和应急处置,确保人员、设备和数据安全。',
            '熟练操作多旋翼、垂直起降固定翼或行业级无人机及负载设备,适配巡检、物流、清洗、航拍、测绘、吊运等场景。',
            '负责无人机、电池、遥控器、传感器、机库等设备的日常维护、保养、故障排查和飞行日志记录。',
            '配合项目团队完成客户沟通、现场勘测、成果整理和作业报告提交。'
        ],
        tasks: [
            '根据任务目标制定飞行计划、航线、参数和应急预案。',
            '完成起飞前设备检查、传感器校准、电池管理和作业安全确认。',
            '执行航拍、测绘、巡检、清洗、物流、值守或演示飞行,实时监控姿态、电量、链路和作业效果。',
            '整理飞行日志、影像/巡检数据、测试数据和现场问题,提交作业记录或初步报告。',
            '做好设备清洁、固件升级、耗材管理和常见故障处理。'
        ]
    },
    {
        type: '行业应用类',
        name: '植保无人机操作员',
        responsibilities: [
            '面向农业植保场景,负责植保无人机喷洒、播种、施肥、巡田等作业的飞行操作和现场安全管理。',
            '根据作物类型、地块条件、病虫害情况和农资要求,制定作业航线、喷洒参数和作业计划。',
            '负责植保无人机、喷洒系统、电池、药箱、喷头、管路等设备的检查、调试、清洗和维护。',
            '配合农户、合作社、农艺师或项目团队完成地块勘测、作业记录、效果反馈和田间服务。',
            '严格执行农药安全、飞行安全和现场防护规范,降低漂移、漏喷、重喷和人员误入风险。'
        ],
        tasks: [
            '作业前勘察地块边界、障碍物、水源、风向和安全隔离条件。',
            '配置药液、肥料或播撒物料,设置航线、高度、速度、流量、亩用量等参数。',
            '操作植保无人机完成喷洒、播种、施肥或巡田任务,实时监控电量、药量和航线执行情况。',
            '作业后清洗喷洒系统,维护电池、喷头、管路和机体。',
            '记录作业面积、用药量、异常情况和客户反馈,形成作业台账或作业报告。'
        ]
    },
    {
        type: '技术支持与销售类',
        name: '无人机技术支持工程师',
        responsibilities: [
            '面向政企客户、销售团队和项目现场,提供无人机产品、机场、负载、地面站及配套软件的售前、交付和售后技术支持。',
            '负责行业无人机设备安装部署、参数调试、功能演示、现场验收和客户操作培训,保障项目落地。',
            '诊断无人机、机库、电池、传感器、通信链路、地面站等软硬件故障,推动维修、升级和问题闭环。',
            '结合客户业务场景编写技术方案、应用案例、投标技术资料和标准化作业流程,为市场拓展提供方案支撑。',
            '收集客户反馈、现场数据和行业需求,联动研发、产品、销售团队优化产品和解决方案。'
        ],
        tasks: [
            '参与客户需求沟通、产品演示、方案讲解和技术答疑。',
            '到现场完成无人机/机场安装、固件升级、参数校准、试飞和验收交付。',
            '远程或现场排查飞行、图传、载荷、软件、机库运行等问题,记录处理过程。',
            '编写操作手册、故障排查指南、培训课件、技术标书或作业报告。',
            '对客户、代理商、销售和飞手团队开展产品使用、维护和安全培训。'
        ]
    },
    {
        type: '研发设计类',
        name: '无人机飞控/研发工程师',
        responsibilities: [
            '负责无人机飞控系统架构设计、模块开发和代码实现,覆盖姿态控制、位置控制、导航制导、飞行模式和任务逻辑。',
            '开展飞行动力学建模、控制算法设计、传感器融合、路径规划和避障等核心算法研发与参数优化。',
            '基于 PX4、ArduPilot、MAVLink、ROS/ROS2 等平台进行二次开发、接口适配、驱动调试和系统集成。',
            '搭建仿真、半实物和外场试飞验证环境,分析飞行日志与异常数据,推动飞控问题闭环。',
            '与硬件、结构、测试、产品团队协同完成整机联调、技术文档、接口规范和产品化交付。'
        ],
        tasks: [
            '编写 C/C++、Python 或嵌入式代码,实现飞控功能、通信协议和传感器驱动。',
            '使用 MATLAB/Simulink、Gazebo、QGroundControl、Mission Planner 等工具进行仿真、调参和日志分析。',
            '分析 IMU、GPS/北斗、磁罗盘、视觉、雷达等数据,优化融合算法和异常保护策略。',
            '参与室内联调、户外试飞、问题复现和回归验证,输出调试报告。',
            '编写设计文档、接口文档、调试手册、测试记录和交付资料。'
        ]
    },
    {
        type: '技术支持与销售类',
        name: '无人机产品/项目经理',
        responsibilities: [
            '面向 ToB/G 行业应用场景,负责无人机产品、平台或项目从市场洞察、需求定义、方案设计到交付落地的全流程管理。',
            '调研政企客户、行业用户和竞品动态,抽象巡检、应急、安防、植保、仓储等场景的核心痛点和标准化需求。',
            '编写 PRD、原型、技术规格、解决方案、路线图和项目计划,协调研发、测试、硬件、算法、运营、销售等团队推进里程碑。',
            '把控产品质量、测试验证、成本、进度、风险和合规要求,确保产品或项目满足客户目标并具备可复制性。',
            '维护重点客户与生态伙伴关系,沉淀案例、文档和复盘材料,推动产品迭代和业务增长。'
        ],
        tasks: [
            '组织客户访谈、现场调研、竞品分析和政策/行业信息收集。',
            '拆解需求,编写 PRD、技术方案、项目排期、验收标准和风险清单。',
            '召开需求评审、技术评审、项目例会和验收复盘,协调资源解决阻塞问题。',
            '跟踪研发、测试、部署、培训、交付和售后反馈,推动问题闭环。',
            '输出销售工具、客户案例、投标支持材料、产品迭代建议和经营汇报。'
        ]
    },
    {
        type: '研发设计类',
        name: '无人机测试工程师',
        responsibilities: [
            '负责无人机整机及飞控、动力、传感器、通信链路、任务载荷等核心模块的功能、性能、可靠性和安全测试。',
            '制定测试计划、测试大纲、测试用例和飞行测试方案,覆盖室内调试、地面验证、外场试飞和复杂工况验证。',
            '执行飞行测试、数据采集、日志分析和故障复现,准确定位问题并提出改进建议。',
            '协同研发、结构、生产、交付团队推动问题整改、回归验证和质量闭环。',
            '建立测试报告、问题清单、测试案例库和设备台账,沉淀测试流程和安全规范。'
        ],
        tasks: [
            '搭建测试环境,校准测试设备,完成飞行前设备检查和场地安全评估。',
            '按测试用例执行悬停、起降、航线、载荷、应急、环境适应性等测试。',
            '记录飞行日志、传感器数据、异常现象和故障复现步骤。',
            '使用地面站、示波器、万用表、日志分析工具或脚本处理测试数据。',
            '输出测试报告,跟踪缺陷修复并完成回归验证。'
        ]
    },
    {
        type: '研发设计类',
        name: '无人机结构工程师',
        responsibilities: [
            '负责无人机整机、机身、机臂、起落架、载荷舱、电池舱、云台/挂载结构等方案设计与详细设计。',
            '在强度、刚度、重量、风阻、散热、装配维护和成本之间进行综合权衡,完成轻量化和可靠性设计。',
            '开展结构强度、模态、振动、疲劳、跌落、环境适应性等仿真与试验验证,解决共振、变形、冲击和防护问题。',
            '负责材料选型、工艺规划、手板打样、开模试产和量产支持,保障设计可制造、可装配、可维护。',
            '与飞控、动力、硬件、供应链、测试团队协同完成整机布局、系统集成和产品迭代。'
        ],
        tasks: [
            '使用 SolidWorks、CATIA、UG、Creo、AutoCAD 等完成三维建模、工程图、装配图和 BOM。',
            '进行碳纤维、铝合金、镁合金、工程塑料等材料选型和工艺评估。',
            '使用 ANSYS、Abaqus 等工具完成强度、刚度、模态、振动或疲劳分析。',
            '跟进样机试制、结构测试、外场试飞和量产问题整改。',
            '编写设计说明、装配规范、测试报告、技术图纸和版本资料。'
        ]
    }
];

// 扩展文案库：BOSS TOP20 岗位逐个职责/任务（researcher 产出）
const jobGroupExtraRows: JobGroupRow[] = [
    { type: '飞行操控类', name: '无人机飞手', responsibilities: ['按项目任务和民航管理要求，独立完成无人机起降、航线规划、现场作业、数据采集、航拍或巡检等飞行任务。', '负责飞行前检查、空域和现场环境评估、飞行过程监控和应急处置，确保人员、设备和数据安全。', '熟练操作多旋翼、垂直起降固定翼或行业级无人机及负载设备，适配巡检、物流、清洗、航拍、测绘、吊运等场景。', '负责无人机、电池、遥控器、传感器、机库等设备的日常维护、保养、故障排查和飞行日志记录。', '配合项目团队完成客户沟通、现场勘测、成果整理和作业报告提交。'], tasks: ['根据任务目标制定飞行计划、航线、参数和应急预案。', '完成起飞前设备检查、传感器校准、电池管理和作业安全确认。', '执行航拍、测绘、巡检、清洗、物流、值守或演示飞行，实时监控姿态、电量、链路和作业效果。', '整理飞行日志、影像/巡检数据、测试数据和现场问题，提交作业记录或初步报告。', '做好设备清洁、固件升级、耗材管理和常见故障处理。'] },
    { type: '飞行操控类', name: '无人机教员', responsibilities: ['依据 CAAC 培训大纲和机构教学计划，承担无人机理论、模拟、实操和地面站课程教学。', '指导学员完成起降、悬停、航线飞行、应急处置等规范化训练，提升考试通过率和安全操作能力。', '参与课程体系、教学大纲、教案课件、题库和实操考核标准建设，结合法规和行业应用更新教学内容。', '跟踪学员学习进度、训练记录、考核结果和证照报考，提供分层教学、考前辅导和个性化指导。', '管理教学无人机、模拟器、遥控器、电池和训练场地，落实教学飞行安全与设备维护责任。'], tasks: ['备课并讲授航空法规、飞行原理、航空气象、任务规划、地面站等理论课程。', '组织模拟飞行和外场带飞，示范标准动作并纠正学员不规范操作。', '安排阶段测评、模拟考试、考前辅导和证照报名材料跟进。', '检查、调试、保养教学设备，建立设备台账和故障记录。', '参与教研、课程更新、招生演示或院校合作教学支持。'] },
    { type: '飞行操控类', name: '无人机教练', responsibilities: ['负责无人机飞行训练和实操带教，帮助学员掌握基础操控、复杂航线和应急处置技能。', '按训练目标制定阶段性飞行计划、考核标准和训练节奏，保障训练安全和通过率。', '对学员飞行动作、姿态控制、地面站操作和安全意识进行评估与纠偏。', '参与无人机课程、竞赛训练或院校实训项目，推动理论与实操一体化教学。', '负责训练设备、飞行场地和带飞过程的安全管理。'], tasks: ['组织起降、悬停、八字、航线、自主飞行和应急科目训练。', '进行飞行前安全讲解、设备检查和训练场地确认。', '记录学员训练时长、动作问题和阶段考核结果。', '维护训练无人机、电池、遥控器和模拟器，处理常见故障。', '配合完成考前强化、技能竞赛训练或实训基地教学任务。'] },
    { type: '飞行操控类', name: '无人机老师', responsibilities: ['面向学校、培训机构或青少年课程，承担无人机基础理论、飞行操作和科技实践课程教学。', '根据教学计划设计教案、课件和课堂活动，激发学生对航空科技和无人机应用的兴趣。', '指导学生完成无人机组装认知、模拟飞行、实飞训练和安全规范学习。', '评估学生学习情况并及时反馈，提升课堂效果和实践操作能力。', '参与课程优化、科技活动、社团训练或竞赛辅导。'], tasks: ['准备课程材料、飞行器材和课堂实训环节。', '讲授无人机原理、飞行安全、基础操控和行业应用案例。', '组织课堂互动、模拟飞行、实操训练和学习评估。', '维护教学设备，确保课堂飞行活动安全有序。', '配合开展科技教育推广、社团活动或赛事训练。'] },
    { type: '行业应用类', name: '植保无人机飞手', responsibilities: ['面向农业植保场景，负责植保无人机喷洒、播种、施肥、巡田等作业的飞行操作和现场安全管理。', '根据作物类型、地块条件、病虫害情况和农资要求，制定作业航线、喷洒参数和作业计划。', '负责植保无人机、喷洒系统、电池、药箱、喷头、管路等设备的检查、调试、清洗和维护。', '配合农户、合作社、农艺师或项目团队完成地块勘测、作业记录、效果反馈和田间服务。', '严格执行农药安全、飞行安全和现场防护规范，降低漂移、漏喷、重喷和人员误入风险。'], tasks: ['作业前勘察地块边界、障碍物、水源、风向和安全隔离条件。', '配置药液、肥料或播撒物料，设置航线、高度、速度、流量、亩用量等参数。', '操作植保无人机完成喷洒、播种、施肥或巡田任务，实时监控电量、药量和航线执行情况。', '作业后清洗喷洒系统，维护电池、喷头、管路和机体。', '记录作业面积、用药量、异常情况和客户反馈，形成作业台账或作业报告。'] },
    { type: '飞行操控类', name: '无人机培训教员', responsibilities: ['负责无人机驾驶员培训课程的理论授课、实操带飞和考证辅导。', '按 CAAC 或机构标准制定培训计划，覆盖法规、气象、飞行原理、任务规划和地面站操作。', '结合学员基础开展分层教学，跟踪学习进度和训练效果。', '参与教材、课件、题库、实操考核标准和培训流程优化。', '负责教学设备和训练现场安全管理，保障培训过程规范合规。'], tasks: ['编写教案、课件和训练计划，组织理论课与实操课。', '指导学员完成模拟器训练、外场带飞和应急科目练习。', '组织阶段测评、模拟考试和考前强化辅导。', '维护教学无人机、模拟器、电池和地面站设备。', '协助完成学员报名、档案、考试对接和培训反馈整理。'] },
    { type: '飞行操控类', name: '无人机教师', responsibilities: ['面向中高职、本专科或培训机构，承担无人机专业课程和实训教学。', '讲授无人机系统组成、飞行原理、航空法规、任务载荷、行业应用和安全规范。', '组织学生开展模拟飞行、实机操控、设备维护、项目实践和技能训练。', '参与专业课程体系、实训方案、教材课件和考核标准建设。', '结合行业需求推动产教融合、实训基地建设或职业技能培养。'], tasks: ['按教学大纲备课、授课、布置实训任务并完成教学记录。', '指导学生完成飞行训练、设备检查、数据采集和项目作业。', '组织理论测验、实操考核和技能竞赛训练。', '管理教学设备、实训场地和安全操作流程。', '参与教研、教材编写、课程更新和校企合作项目。'] },
    { type: '飞行操控类', name: '青少年无人机教练', responsibilities: ['面向青少年无人机课程、俱乐部或科技活动，负责飞行训练与实践指导。', '通过趣味化和项目化教学培养学生无人机操作、安全意识和航空科技兴趣。', '组织课堂活动、社团训练、竞赛备赛和科技实践项目。', '维护教学器材和飞行现场秩序，确保青少年训练安全有序。', '参与课程研发、家校沟通和科技教育推广活动。'], tasks: ['设计适合青少年的飞行训练、组装认知和安全教育环节。', '指导学生完成基础操控、模拟飞行、编队或竞赛项目练习。', '记录学习进度，反馈学生表现并调整训练方法。', '检查和收纳教学无人机、电池、遥控器和耗材。', '配合开展营地课程、社团活动、赛事组织和成果展示。'] },
    { type: '技术支持与销售类', name: '无人机技术支持', responsibilities: ['面向政企客户、销售团队和项目现场，提供无人机产品、机场、负载、地面站及配套软件的售前、交付和售后技术支持。', '负责行业无人机设备安装部署、参数调试、功能演示、现场验收和客户操作培训，保障项目落地。', '诊断无人机、机库、电池、传感器、通信链路、地面站等软硬件故障，推动维修、升级和问题闭环。', '结合客户业务场景编写技术方案、应用案例、投标技术资料和标准化作业流程。', '收集客户反馈、现场数据和行业需求，联动研发、产品、销售团队优化产品和解决方案。'], tasks: ['参与客户需求沟通、产品演示、方案讲解和技术答疑。', '到现场完成无人机/机场安装、固件升级、参数校准、试飞和验收交付。', '远程或现场排查飞行、图传、载荷、软件、机库运行等问题，记录处理过程。', '编写操作手册、故障排查指南、培训课件、技术标书或作业报告。', '对客户、代理商、销售和飞手团队开展产品使用、维护和安全培训。'] },
    { type: '研发设计类', name: '无人机测试工程师', responsibilities: ['负责无人机整机及飞控、动力、传感器、通信链路、任务载荷等核心模块的功能、性能、可靠性和安全测试。', '制定测试计划、测试大纲、测试用例和飞行测试方案，覆盖室内调试、地面验证、外场试飞和复杂工况验证。', '执行飞行测试、数据采集、日志分析和故障复现，准确定位问题并提出改进建议。', '协同研发、结构、生产、交付团队推动问题整改、回归验证和质量闭环。', '建立测试报告、问题清单、测试案例库和设备台账，沉淀测试流程和安全规范。'], tasks: ['搭建测试环境，校准测试设备，完成飞行前设备检查和场地安全评估。', '按测试用例执行悬停、起降、航线、载荷、应急、环境适应性等测试。', '记录飞行日志、传感器数据、异常现象和故障复现步骤。', '使用地面站、示波器、万用表、日志分析工具或脚本处理测试数据。', '输出测试报告，跟踪缺陷修复并完成回归验证。'] },
    { type: '研发设计类', name: '无人机飞控工程师', responsibilities: ['负责无人机飞控系统架构设计、模块开发和代码实现，覆盖姿态控制、位置控制、导航制导、飞行模式和任务逻辑。', '开展飞行动力学建模、控制算法设计、传感器融合、路径规划和避障等核心算法研发与参数优化。', '基于 PX4、ArduPilot、MAVLink、ROS/ROS2 等平台进行二次开发、接口适配、驱动调试和系统集成。', '搭建仿真、半实物和外场试飞验证环境，分析飞行日志与异常数据，推动飞控问题闭环。', '与硬件、结构、测试、产品团队协同完成整机联调、技术文档、接口规范和产品化交付。'], tasks: ['编写 C/C++、Python 或嵌入式代码，实现飞控功能、通信协议和传感器驱动。', '使用 MATLAB/Simulink、Gazebo、QGroundControl、Mission Planner 等工具进行仿真、调参和日志分析。', '分析 IMU、GPS/北斗、磁罗盘、视觉、雷达等数据，优化融合算法和异常保护策略。', '参与室内联调、户外试飞、问题复现和回归验证，输出调试报告。', '编写设计文档、接口文档、调试手册、测试记录和交付资料。'] },
    { type: '技术支持与销售类', name: '无人机项目经理', responsibilities: ['负责无人机项目从需求对接、方案策划、资源协调、执行推进到验收复盘的全流程管理。', '对接客户、合作方和内部团队，明确项目目标、进度、质量、成本和风险要求。', '协调飞手、技术支持、研发、测试、供应链、交付等资源，保障项目按期落地。', '跟踪项目现场问题、客户反馈和交付质量，推动问题闭环和服务提升。', '沉淀项目资料、作业流程、客户案例和复盘经验，支撑后续业务复制。'], tasks: ['组织项目启动、需求澄清、现场勘测和实施方案编制。', '制定项目计划、里程碑、资源分工、验收标准和风险清单。', '跟进飞行作业、设备部署、培训交付、数据成果和客户验收。', '召开项目例会，协调解决现场、技术、商务和资源问题。', '整理合同资料、作业记录、成本数据、验收材料和复盘报告。'] },
    { type: '飞行操控类', name: '无人机助教', responsibilities: ['协助主教员完成无人机理论、模拟、实操课程组织和课堂管理。', '指导学员进行基础飞行练习、设备使用和安全规范学习，及时纠正初级操作问题。', '跟踪学员签到、训练进度、课堂表现和考核准备情况。', '负责教学设备、训练场地、耗材和飞行安全辅助保障。', '配合教研、招生演示、考试组织和学员服务工作。'], tasks: ['课前准备无人机、遥控器、电池、模拟器、课件和训练场地。', '协助学员完成模拟飞行、基础起降、悬停和航线练习。', '记录训练进度、设备使用情况和学员问题。', '维护教学秩序，提醒安全规范并协助处理突发情况。', '课后整理设备、反馈教学问题并协助主教员改进课程。'] },
    { type: '研发设计类', name: '无人机结构工程师', responsibilities: ['负责无人机整机、机身、机臂、起落架、载荷舱、电池舱、云台/挂载结构等方案设计与详细设计。', '在强度、刚度、重量、风阻、散热、装配维护和成本之间进行综合权衡，完成轻量化和可靠性设计。', '开展结构强度、模态、振动、疲劳、跌落、环境适应性等仿真与试验验证，解决共振、变形、冲击和防护问题。', '负责材料选型、工艺规划、手板打样、开模试产和量产支持，保障设计可制造、可装配、可维护。', '与飞控、动力、硬件、供应链、测试团队协同完成整机布局、系统集成和产品迭代。'], tasks: ['使用 SolidWorks、CATIA、UG、Creo、AutoCAD 等完成三维建模、工程图、装配图和 BOM。', '进行碳纤维、铝合金、镁合金、工程塑料等材料选型和工艺评估。', '使用 ANSYS、Abaqus 等工具完成强度、刚度、模态、振动或疲劳分析。', '跟进样机试制、结构测试、外场试飞和量产问题整改。', '编写设计说明、装配规范、测试报告、技术图纸和版本资料。'] },
    { type: '技术支持与销售类', name: '无人机产品经理', responsibilities: ['负责无人机产品或系统平台的市场调研、需求分析、产品规划和生命周期管理。', '将客户、销售、飞手和行业场景需求转化为产品功能、性能指标、PRD、原型和技术规格。', '协调研发、测试、硬件、算法、供应链、市场和交付团队，推动产品从立项、研发、测试到上市或交付。', '组织竞品分析、用户反馈、质量验证和版本迭代，提升产品竞争力和可用性。', '为销售、客户和合作伙伴提供产品资料、培训、定价建议和售前售后支持。'], tasks: ['收集市场、竞品、客户和政策信息，形成需求池和产品策略。', '编写 PRD、原型、产品规格书、路线图和验收标准。', '组织需求评审、技术评审、测试验收和上市准备。', '跟踪产品问题、客户反馈和交付表现，推动迭代优化。', '输出产品手册、销售套件、培训材料、案例材料和升级方案。'] },
    { type: '研发设计类', name: '无人机工程师', responsibilities: ['负责无人机系统的设计、集成、调试、测试与技术优化，覆盖飞控、动力、结构、通信、载荷或地面站等模块。', '参与无人机软硬件方案设计、传感器和任务载荷适配、系统联调和外场飞行验证。', '分析飞行数据和测试问题，定位系统异常并提出改进方案。', '编写设计文档、测试报告、维护手册和技术培训资料，为生产、销售、交付或售后提供支持。', '跟踪无人机行业技术发展，参与产品迭代、新技术预研和项目实施。'], tasks: ['进行无人机部件选型、整机组装、参数配置、固件升级和系统调试。', '使用地面站、飞控调参工具、测试仪器或开发工具完成联调和试飞。', '处理飞控、通信、载荷、结构、动力或数据链路问题。', '整理飞行日志、测试数据、故障记录和技术文档。', '配合客户演示、现场交付、技术培训或项目实施。'] },
    { type: '飞行操控类', name: '无人机操作员', responsibilities: ['负责无人机设备的日常操作、现场飞行、数据采集和作业执行。', '按安全规范完成飞行前检查、航线设置、起降控制和飞行过程监控。', '协助完成巡检、航拍、测绘、植保、清洗、演示等具体应用任务。', '负责设备基础维护、状态记录、数据整理和异常反馈。', '配合团队完成现场沟通、作业保障和成果交付。'], tasks: ['按任务单准备无人机、电池、遥控器、载荷和辅助工具。', '设置航线、参数和安全边界，执行规范飞行操作。', '采集影像、坐标、巡检照片或作业数据并做好备份。', '检查设备状态，记录飞行日志、异常情况和作业结果。', '协助完成现场整理、设备保养和报告材料提交。'] },
    { type: '飞行操控类', name: '无人机驾驶员', responsibilities: ['持证执行无人机飞行任务，负责飞行安全、任务质量和现场合规操作。', '根据任务需求完成航线规划、空域/场地确认、飞行参数设置和应急预案制定。', '操作多旋翼、垂直起降固定翼或行业无人机完成巡检、航拍、测绘、物流、清洗等作业。', '在飞行中监控无人机姿态、电量、链路、气象和现场环境，妥善处理突发情况。', '负责设备维护、飞行记录、数据整理和项目协作。'], tasks: ['执行起飞前检查、设备校准、电池管理和现场安全确认。', '操控无人机完成自动航线、手动飞行、定点拍摄或任务载荷作业。', '监控飞行过程并处理低电量、信号丢失、天气变化或设备异常。', '汇总飞行日志、任务数据和现场问题。', '完成设备清洁、维护保养、故障反馈和作业报告。'] },
    { type: '飞行操控类', name: '穿越机飞手', responsibilities: ['负责 FPV 穿越机及多旋翼无人机的组装、调试、试飞、演示和高机动飞行任务。', '熟练掌握穿越机飞控、图传、遥控、电调、电机和电池系统，保障飞行稳定和安全。', '根据项目需求完成花飞、穿越、跟拍、竞赛、测试或客户演示等飞行操作。', '负责穿越机参数调校、故障排查、维修更换和飞行风险控制。', '配合团队完成视频素材采集、产品测试、客户培训或赛事活动。'], tasks: ['组装穿越机，完成焊接、接线、固件刷写、接收机绑定和图传设置。', '使用 Betaflight、INAV、ArduPilot 等地面站调参和 PID 优化。', '执行 FPV 试飞、翻滚、环绕、穿越、跟拍或演示飞行。', '处理炸机、螺旋桨、电机、电调、图传、机架等常见问题。', '记录飞行表现、维修情况和测试结论，保障后续飞行可用。'] },
    { type: '研发设计类', name: '无人机研发工程师', responsibilities: ['负责无人机产品或核心模块的研发设计、技术论证、样机实现和性能优化。', '参与飞控、导航、通信、动力、结构、载荷、地面站或算法等模块开发与系统集成。', '通过仿真、台架、室内联调和外场试飞验证设计方案，定位并解决技术问题。', '与产品、结构、硬件、测试、生产团队协作，推动研发成果转化和产品迭代。', '编写技术方案、设计文档、测试记录、专利/软著材料或交付资料。'], tasks: ['开展需求分析、方案设计、核心部件选型和技术风险评估。', '编写代码、设计结构/电路、搭建样机或完成模块联调。', '组织或参与仿真测试、台架测试、外场试飞和问题复盘。', '分析飞行日志、传感器数据、测试结果并推进改进。', '整理研发文档、版本资料、测试报告和技术沉淀。'] }
];

// 5 大岗位群通用兜底文案（researcher 产出）：岗位无专属文案时按岗位群兜底
const jobGroupFallbackByType: Record<string, { responsibilities: string[]; tasks: string[] }> = {
    飞行操控类: { responsibilities: ['负责无人机飞行任务的计划、执行和安全管理，保障飞行过程合规、稳定、可追溯。', '根据不同场景完成航线规划、现场勘查、飞行操作、数据采集和应急处置。', '维护无人机、电池、遥控器、负载和地面站设备，确保设备处于可用状态。', '配合项目、客户或教学团队完成作业、演示、培训、巡检、航拍、测绘等任务。', '记录飞行日志、作业数据和现场问题，支撑成果交付和安全复盘。'], tasks: ['飞行前检查设备、确认场地和航线，制定安全预案。', '操作无人机执行起降、航线飞行、数据采集或演示任务。', '飞行中监控姿态、电量、链路、气象和现场风险。', '飞行后整理数据、日志和作业结果。', '完成设备清洁、维护、充电、故障反馈和台账记录。'] },
    装调检修类: { responsibilities: ['负责无人机整机、核心部件和配套设备的组装、调试、检测、维修和保养。', '对飞控、动力、电机、电调、电池、遥控器、云台、载荷、喷洒系统等进行故障诊断和维修更换。', '按工艺规范和厂商标准完成固件升级、参数校准、试飞检测和维修质量确认。', '建立维修档案、配件台账、保养记录和常见故障处理经验，提升维修效率和服务质量。', '面向客户或内部团队提供设备使用、日常保养和基础故障排查指导。'], tasks: ['拆检无人机，定位飞控异常、电机故障、线路损坏、云台问题、电池异常等故障。', '完成焊接、接线、部件更换、整机组装、固件刷写、参数调试和试飞验证。', '对设备进行清洁、紧固、校准、电池检测和周期性保养。', '记录故障描述、检测结果、维修方案、更换部件和测试结论。', '管理维修工具、备件库存和客户维修沟通。'] },
    行业应用类: { responsibilities: ['面向农业植保、电力巡检、测绘航测、安防应急、物流运输、清洗吊运等行业场景，执行无人机应用服务。', '根据客户业务目标制定作业方案、航线参数、数据采集规范和安全措施。', '操作无人机及任务载荷完成现场作业，保障数据质量、作业效果和现场安全。', '负责作业数据初步整理、质量检查、成果反馈和客户沟通。', '总结作业问题和行业需求，配合优化应用方案和标准化流程。'], tasks: ['勘察作业现场，确认任务范围、障碍物、天气、空域和安全边界。', '配置无人机、载荷、航线、作业参数和应急预案。', '执行喷洒、巡检、测绘、航拍、清洗、吊运、物流或应急飞行任务。', '整理影像、点云、巡检照片、作业记录或客户反馈。', '提交作业报告，复盘问题并维护设备。'] },
    技术支持与销售类: { responsibilities: ['负责无人机产品、解决方案和项目的售前咨询、方案设计、演示交付、客户培训和售后支持。', '理解客户业务场景和技术需求，输出可落地的产品配置、应用方案、技术资料或投标支持材料。', '协调研发、产品、交付、销售和供应商资源，推动项目落地和客户问题闭环。', '维护客户关系，收集市场反馈、行业案例和产品改进建议。', '通过培训、文档、演示和复盘提升团队与客户的产品使用能力。'], tasks: ['参与客户访谈、需求梳理、产品演示和技术答疑。', '编写方案、PPT、技术标书、操作手册、培训材料和交付文档。', '完成设备部署、调试、试飞、验收和客户培训。', '跟踪售后问题、现场故障、客户反馈和项目进度。', '输出案例复盘、产品建议、销售工具和服务记录。'] },
    研发设计类: { responsibilities: ['负责无人机产品、系统或核心模块的设计、开发、测试验证和技术优化。', '围绕飞控、结构、动力、航电、通信、载荷、算法、软件或平台开展研发设计和系统集成。', '通过仿真、台架、内场联调、外场试飞和数据分析验证性能、可靠性和安全性。', '与产品、测试、生产、供应链、交付团队协作，推动样机试制、问题闭环、量产转化和版本迭代。', '编写设计文档、接口规范、测试报告、BOM、图纸、维护手册和技术沉淀资料。'], tasks: ['进行需求分析、方案设计、部件选型、建模、编码、算法实现或系统联调。', '搭建测试环境，执行仿真、台架、地面、外场飞行或环境适应性验证。', '分析日志、传感器数据、测试结果和客户反馈，定位问题并提出优化方案。', '协调跨专业团队处理结构、飞控、动力、通信、载荷或软件接口问题。', '输出研发资料、测试记录、技术图纸、交付文档和版本说明。'] }
};

// 岗位能力要求表（researcher 产出，6 列：类型/名称/知识/技能/素养/证书要求）
interface JobCapabilityRow {
    type: string;
    name: string;
    knowledge: string[];
    skills: string[];
    qualities: string[];
    certificates: string;
}
const jobCapabilityRows: JobCapabilityRow[] = [
    { type: '飞行操控类', name: '无人机教员/教练',
      knowledge: ['【PDF 原文/5.6.1】掌握无人机系统组成（飞行平台、动力系统、导航系统、任务载荷等）及工作原理。', '【PDF 原文/5.6.1】熟悉《无人驾驶航空器飞行管理暂行条例》《民用无人机驾驶员管理规定》等法律法规。', '【PDF 原文/5.6.1】了解气象学基础知识（如风速、气压、能见度对飞行的影响）及航空安全操作规范。', '【PDF 原文/5.6.1】具备教育学、心理学相关知识，掌握成人学习特点与教学方法设计。', '【BOSS 补充】熟悉 CAAC 无人机驾驶员培训大纲、考试流程、训练科目和教学安全管理要求。'],
      skills: ['【PDF 原文/5.6.1】具备多旋翼/固定翼无人机熟练操控能力，可完成起飞、悬停、航线规划、应急处理等操作。', '【PDF 原文/5.6.1】熟练使用无人机飞行模拟器进行教学演示。', '【PDF 原文/5.6.1】掌握教学课件制作、视频剪辑等数字化教学技能。', '【PDF 原文/5.6.1】能通过现场观察与数据复盘（如飞行日志分析）精准诊断学员操作问题。', '【BOSS 补充】能制定培训计划、教案、题库和分层训练方案，开展理论授课、模拟训练、实操带飞和考前辅导。'],
      qualities: ['【PDF 原文/5.6.1】具备无人机驾驶培训教学经验，具备课程开发和培训项目参与经验。', '【PDF 原文/5.6.1】能够评估学员成果，确保其通过考核。', '【BOSS 补充】安全意识强，能把控教学全过程飞行风险。', '【BOSS 补充】责任心、耐心和表达能力强，具备课堂组织、沟通协调和因材施教能力。'],
      certificates: '【PDF 相关】PDF 对“无人机驾驶培训师”提出培训教学经验、课程开发经验及赛事裁判/演练讲师优先，但未列强制证书。 【BOSS 补充】通常要求持有 CAAC 无人机教员执照，同时持有 CAAC 无人机驾驶员/机长执照；AOPA 合格证、UTC 认证、教师资格证或相关职业技能证书可作为加分项。' },
    { type: '飞行操控类', name: '无人机驾驶员/飞手',
      knowledge: ['【PDF 原文/5.3.5】掌握飞行器的基本构造、飞行原理、动力系统、通信与导航系统、飞控系统以及传感器系统等知识。', '【PDF 原文/5.3.1】熟悉掌握固定翼、单旋翼、多旋翼无人机、电动垂直起降飞行器等低空飞行器系统组成、结构、功能。', '【PDF 原文/5.3.1】熟悉掌握劳动保护与安全和相关法律、法规知识。', '【PDF 原文/5.3.1】了解无人机、电动垂直起降飞行器等低空飞行器的应用场景。', '【BOSS 补充】理解空域报备、禁飞区、航线规划、自动飞行、地面站、任务载荷和飞行日志整理要求。'],
      skills: ['【PDF 原文/5.3.1】熟练掌握空域申请流程和相关软件系统操作，能够完成飞行任务规划、实时监控和数据传输等功能操作。', '【PDF 原文/5.3.1】熟悉低空飞行器的飞行控制系统，具备多类型飞行器的操控技术能力。', '【PDF 原文/5.3.1】掌握低空飞行器在货物运输、巡检和应急救援等场景下的运行要求与操作流程。', '【PDF 原文/5.3.5】通过远程控制设备，进行低空飞行操控，包括起飞、飞行、降落等，确保任务顺利完成。', '【PDF 原文/5.3.5】编制装配、测试、维修及飞行操控等报告，记录工作过程和结果，为后续分析提供参考。'],
      qualities: ['【PDF 原文/5.3.1】具备无人机、电动垂直起降飞行器等低空飞行器的操控能力。', '【PDF 原文/5.3.1】具有驾驶低空飞行器作业、满足各应用场景运行要求或运行操作流程的实践能力。', '【PDF 原文/5.3.5】遵守《民用无人驾驶航空器安全管理条例》。', '【BOSS 补充】责任心强，能适应户外、出差、驻场和复杂环境作业，具备客户沟通和交付意识。'],
      certificates: '【PDF 原文/5.3.5】持有 CAAC 视距内/超视距驾驶员执照。 【BOSS 补充】CAAC 无人机操控员执照/驾驶员执照为高频要求，超视距或机长等级优先；AOPA 合格证、UTC 认证可作为补充，部分岗位要求 C1 及以上机动车驾驶证。' },
    { type: '行业应用类', name: '植保无人机操作员',
      knowledge: ['【PDF 原文/5.3.1】熟悉掌握机械原理、无线电遥控、航空气象学、航空电子学、飞机构造、飞机飞行原理、飞行器控制原理等基础知识。', '【PDF 原文/5.3.1】熟悉掌握低空飞行器的动力系统、控制与导航系统、任务系统、数据链和地面控制站等子系统的基本组成、功能和工作原理。', '【PDF 原文/5.3.1】熟悉掌握劳动保护与安全和相关法律、法规知识。', '【BOSS 补充】熟悉农业植保基础、常见作物病虫害防治流程、农药/肥料施用规范、漂移控制和环保要求。', '【BOSS 补充】掌握植保无人机喷洒系统、播撒系统、电池、喷头、管路、飞控和田间航线规划知识。'],
      skills: ['【PDF 原文/5.3.1】能够完成飞行任务规划、实时监控和数据传输等功能操作。', '【PDF 原文/5.3.1】掌握飞行器作业技术，包括作业前准备、飞行操作、人员安全防护，以及飞行前检查和飞行后维护等环节。', '【PDF 原文/5.3.1】具备数据处理和作业报告编制能力，能够制定场景作业应急预案并在紧急情况下迅速启动应急响应与处置措施。', '【BOSS 补充】能操作大疆、极飞等主流植保无人机完成喷洒、播种、施肥、巡田任务。', '【BOSS 补充】能按地块、作物和农情设置航线、高度、速度、流量、喷幅和亩用量，并完成药液配置、管路清洗、电池管理和设备保养。'],
      qualities: ['【PDF 综合/5.3.1】具备在具体作业场景中执行飞行前准备、现场作业、数据处理和应急处置的实践能力。', '【BOSS 补充】吃苦耐劳，能适应农忙季、长期户外和高强度田间作业。', '【BOSS 补充】安全意识、环保意识和责任心强，重视人员、作物和设备安全。', '【BOSS 补充】善于与农户、合作社、农艺师和团队沟通，关注作业效果和客户反馈。'],
      certificates: '【PDF 相关】PDF 未单列植保岗位证书。 【BOSS 补充】通常要求 CAAC 无人机操控员/驾驶员执照或相关无人机操作证；植保证书、植保员/农艺相关证书、大疆农业/极飞等厂商培训认证优先；部分岗位要求 C1 机动车驾驶证。' },
    { type: '技术支持与销售类', name: '无人机技术支持工程师',
      knowledge: ['【PDF 原文/5.3.3】掌握无人机地面站系统架构、通信协议（如 MAVLink）及数据链技术（4G/5G、射频）。', '【PDF 原文/5.3.3】熟悉无人机起降场建设标准及地面保障设备配置要求。', '【PDF 原文/5.3.3】了解应急响应流程（如信号丢失、迫降处置）。', '【PDF 原文/5.3.4】精通无人机系统维护、故障诊断方法及寿命周期管理。', '【BOSS 补充】熟悉主流行业无人机、无人机场/机库、任务负载、地面站、配套软件和电力巡检、航测、应急、安防、农业等行业解决方案。'],
      skills: ['【PDF 原文/5.3.3】能部署和维护地面控制站，完成软硬件联调及信号测试。', '【PDF 原文/5.3.3】熟练操作频谱仪、示波器等设备排查通信干扰问题。', '【PDF 原文/5.3.3】具备基础网络配置能力，保障数据传输安全。', '【PDF 原文/5.3.4】能使用诊断工具分析飞行日志，定位硬件/软件故障。', '【BOSS 补充】能完成无人机/机库安装部署、参数调试、固件升级、校准、试飞、验收交付、产品演示、客户培训和售后技术答疑。'],
      qualities: ['【PDF 原文/5.3.3】具备现场设备架设与故障快速恢复的实践能力。', '【PDF 原文/5.3.3】熟悉与空管、公安等部门的协同保障机制。', '【PDF 综合/5.3.4】具备预防性维护、远程运维和设备状态监控意识。', '【BOSS 补充】客户服务意识强，沟通表达清晰，能适应出差、驻场和现场压力，具备跨部门协作能力。'],
      certificates: '【PDF 相关】PDF 未提出地面支持工程师强制证书。 【BOSS 补充】无强制统一证书要求，但多数岗位偏好 CAAC 无人机操控员/驾驶员执照或 AOPA 合格证；大疆 UTC、大疆产品交付工程师/机场交付工程师/解决方案工程师认证优先；涉及电气安装或现场接线的岗位，电工证优先；C1 驾驶证常见加分。' },
    { type: '研发设计类', name: '无人机飞控/研发工程师',
      knowledge: ['【PDF 原文/5.2.3】具备自动控制原理、飞行器飞行控制、信号处理、软件开发等相关知识。', '【PDF 原文/5.2.3】具备飞行器机载软件适航审定相关知识。', '【PDF 原文/5.2.5】具备飞行器设计、控制、软件等相关专业知识。', '【PDF 原文/5.2.5】了解飞行管理、空域管理等相关法规。', '【PDF 原文/5.2.5】掌握视觉、激光雷达、毫米波雷达等常见传感器设备的检测原理及标定方法。', '【BOSS 补充】熟悉 PX4、ArduPilot、MAVLink、ROS/ROS2、RTOS、IMU、GPS/北斗、姿态解算、路径规划和多传感器融合。'],
      skills: ['【PDF 原文/5.2.3】能够熟练应用 C/C++ 等编程语言。', '【PDF 原文/5.2.3】具备软硬件系统集成能力。', '【PDF 原文/5.2.3】能够应用 MATLAB/Simulink 等软件进行仿真分析。', '【PDF 原文/5.2.5】掌握常见的自动飞行算法、路径规划算法、避障算法等。', '【PDF 原文/5.2.5】掌握飞行器横向控制、纵向控制、自动起降、自动避障等技术。', '【BOSS 补充】能基于 PX4/ArduPilot 做二次开发、参数配置、驱动适配、日志分析、室内联调和外场试飞问题定位。'],
      qualities: ['【PDF 原文/5.2.3】具备飞控算法顶层需求定义、开发、评审、加载试验、适航取证等相关经验。', '【PDF 原文/5.2.5】具备自动飞行算法、路径规划算法、避障算法等开发、测试、验证、优化相关经验。', '【PDF 原文/5.2.5】熟悉飞行器故障诊断技术，能快速定位并解决飞控系统异常问题。', '【BOSS 补充】逻辑严谨，能与硬件、结构、测试、产品团队协作，对飞行安全、软件质量和数据闭环有较高责任心。'],
      certificates: '【PDF 相关】PDF 未列强制证书；强调适航审定相关知识与飞控算法开发、试验、适航取证经验。 【BOSS 补充】无强制证书要求。计算机、自动化、电子信息、航空航天、导航制导与控制等相关学历背景更常见；CAAC 无人机操控员执照、AOPA 合格证、嵌入式/软件相关证书可作为加分项。' },
    { type: '技术支持与销售类', name: '无人机产品/项目经理',
      knowledge: ['【PDF 原文/5.1.1】具备产业经济学、区域规划、竞争战略等理论基础，能分析低空产业的市场潜力与商业模式。', '【PDF 原文/5.1.1】熟悉全球及国内低空产业政策法规（如空域管理、适航认证、无人机监管条例等）。', '【PDF 原文/5.1.1】掌握低空产业链（研发制造、运营服务、基础设施、数据应用等）关键环节与发展趋势。', '【PDF 原文/5.1.1】了解低空交通管理（UTM/UAM）体系架构及国际标准。', '【BOSS 补充】了解无人机产品架构、飞控、航电、载荷、数据链、机库、平台软件和研发流程，掌握产品管理、需求分析、PRD、路线图和竞品分析方法。'],
      skills: ['【PDF 原文/5.1.1】熟练运用数据分析工具处理低空运行数据。', '【PDF 原文/5.1.1】掌握 GIS 地理信息系统和三维建模工具，支持空域规划仿真。', '【PDF 原文/5.1.1】具备市场调研与可行性研究能力，能输出量化分析报告。', '【PDF 原文/5.1.1】熟悉无人机/eVTOL 关键技术及其发展瓶颈。', '【BOSS 补充】能开展客户访谈、需求拆解、PRD/技术方案/项目计划/验收标准编写，协调研发、测试、硬件、供应链、销售、交付和客户资源推进项目。'],
      qualities: ['【PDF 原文/5.1.1】具备跨学科协作经验，推动技术-政策-市场协同。', '【PDF 原文/5.1.1】能制定低空安全应急预案，评估空域冲突、隐私保护、噪声污染等社会风险。', '【PDF 原文/5.1.1】具备项目全生命周期管理能力（从概念设计到试点示范）。', '【BOSS 补充】市场敏感度和系统思维强，沟通协调、资源整合、跨部门推动、文档表达和客户汇报能力好。'],
      certificates: '【PDF 相关】PDF 未提出产品/项目经理强制证书。 【BOSS 补充】无强制证书要求。PMP、NPDP、信息系统项目管理师等项目/产品管理证书优先；CAAC 无人机操控员执照、AOPA 合格证、C1 驾驶证、无人机行业厂商认证可作为加分项。' },
    { type: '研发设计类', name: '无人机测试工程师',
      knowledge: ['【PDF 原文/5.2.7】具备飞行器设计、控制、测试等相关专业知识。', '【PDF 原文/5.2.7】具备适航相关知识，尤其是试验、试飞相关内容。', '【BOSS 补充】熟悉无人机整机系统架构、飞行原理、飞控、动力、传感器、通信和任务载荷基础。', '【BOSS 补充】掌握功能测试、性能测试、稳定性测试、环境适应性测试、可靠性测试和安全测试方法。', '【BOSS 补充】熟悉测试计划、测试用例、试验大纲、缺陷管理、回归验证和测试报告编制规范。'],
      skills: ['【PDF 原文/5.2.7】熟练掌握航空器试验验证的理论、方法等，能够在研发制造过程中通过试验来检验设计符合性。', '【PDF 原文/5.2.7】具备测试系统的搭建能力，能够在测试、试验中获取相关信息。', '【PDF 原文/5.2.7】具备大数据的处理能力，能够运用算法处理所获取的试验、测试数据。', '【PDF 原文/5.2.7】具备试验、试飞方案的制定能力，能够有效、合理规划试验、试飞内容，实现测试目标。', '【BOSS 补充】能完成无人机组装、调试、试飞、数据采集、日志分析、故障复现、缺陷记录和回归验证。'],
      qualities: ['【PDF 原文/5.2.7】具有研发试验试飞、审定试验试飞经验，能够制定合理方案，支持试验、试飞、审定人员完成试验试飞目标。', '【PDF 原文/5.2.7】具备交付、运行前试验试飞经验，确保飞行器具有符合交付运行要求的条件状态。', '【BOSS 补充】严谨细致，对问题敏感，具备责任心、质量意识和安全意识。', '【BOSS 补充】能适应户外测试、出差和复杂测试环境，具备跨部门问题闭环能力。'],
      certificates: '【PDF 相关】PDF 未列测试岗位强制证书。 【BOSS 补充】外场飞行测试岗位常要求或优先 CAAC 无人机操控员/驾驶员执照、AOPA 合格证；C1 驾驶证常见加分。硬件测试岗位可优先考虑电工证、电子/测试相关职业证书。' },
    { type: '研发设计类', name: '无人机结构工程师',
      knowledge: ['【PDF 原文/5.2.1】具备飞行器结构设计、加工工艺、常用结构材料尤其是复合材料等相关专业知识。', '【PDF 原文/5.2.1】熟悉结构设计、强度计算、材料选用、零部件制造工艺制定、仿真分析、性能测试等专业知识。', '【BOSS 补充】掌握机械设计、工程力学、材料力学、结构强度、振动模态、疲劳和损伤容限等基础知识。', '【BOSS 补充】熟悉无人机整机布局、机身、机臂、起落架、载荷舱、电池舱、云台/挂载等结构设计逻辑。', '【BOSS 补充】了解无人机轻量化、抗冲击、减振、防水防尘、高低温/盐雾等环境适应性设计要求。'],
      skills: ['【PDF 原文/5.2.1】掌握常用的三维建模设计软件等，例如 CATIA、SolidWorks 等。', '【PDF 原文/5.2.1】掌握常用的强度计算软件、有限元仿真软件等，例如 ANSYS 等。', '【PDF 原文/5.2.1】掌握常用的零部件性能测试实验方法，尤其是复合材料性能测试方法。', '【BOSS 补充】能完成整机结构方案、零部件建模、工程图、装配图、BOM 和公差标注。', '【BOSS 补充】能跟进样机试制、结构测试、外场试飞、开模试产和量产问题整改。'],
      qualities: ['【PDF 原文/5.2.1】具备飞行器结构设计经验，尤其是轻量化复合材料结构设计经验。', '【PDF 原文/5.2.1】能够根据要求对飞行器结构进行减重、设计优化。', '【PDF 原文/5.2.1】具备定制化开发结构设计、强度校核、仿真分析相关软件的能力。', '【BOSS 补充】设计严谨，重视成本、质量、进度、可制造性和可维护性，能跨专业推动结构优化和量产落地。'],
      certificates: '【PDF 相关】PDF 未列结构设计岗位强制证书。 【BOSS 补充】无强制证书要求。机械、飞行器设计、航空航天、材料、机电一体化等相关学历背景更常见；机械/结构设计类职业资格、CAD/CAE 软件认证、无人机装调检修工证、CAAC 无人机操控员执照可作为加分项。' }
];
const jobCapabilityCustomRows = ref<Array<{ id: number; name: string }>>([]);
let jobCapabilityCustomRowId = 0;
const jobCapabilityDeletedBaseNames = ref<string[]>([]);

function getJobCapabilityTemplate(name: string) {
    return jobCapabilityRows.find(row => row.name === name);
}
const jobCapabilityDisplayRows = computed(() => {
    const deleted = new Set(jobCapabilityDeletedBaseNames.value);
    const baseRows = jobCapabilityRows
        .filter(row => !deleted.has(row.name))
        .map(row => ({ ...row, key: `cap-base-${row.name}`, editable: false, customId: undefined as number | undefined }));
    const customRows = jobCapabilityCustomRows.value.map(row => {
        const template = getJobCapabilityTemplate(row.name);
        return {
            type: row.name ? (template?.type || '') : '',
            name: row.name,
            knowledge: template?.knowledge || [],
            skills: template?.skills || [],
            qualities: template?.qualities || [],
            certificates: template?.certificates || '',
            key: `cap-custom-${row.id}`,
            editable: true,
            customId: row.id
        };
    });
    return [...baseRows, ...customRows];
});
const jobCapabilityNameOptions = computed(() => jobCapabilityRows.map(row => row.name));
const jobCapabilityAddableTitles = computed(() => {
    const shown = new Set(jobCapabilityDisplayRows.value.map(r => r.name).filter(Boolean));
    return Array.from(new Set([...jobCapabilityNameOptions.value, ...jobGroupNameOptions.value]))
        .filter(name => name && !shown.has(name));
});
function addJobCapabilityRow(event: Event) {
    const name = (event.target as HTMLSelectElement).value;
    if (!name) return;
    jobCapabilityDeletedBaseNames.value = jobCapabilityDeletedBaseNames.value.filter(n => n !== name);
    const alreadyShown = jobCapabilityDisplayRows.value.some(r => r.name === name);
    if (!alreadyShown) {
        jobCapabilityCustomRowId += 1;
        jobCapabilityCustomRows.value = [...jobCapabilityCustomRows.value, { id: jobCapabilityCustomRowId, name }];
    }
    (event.target as HTMLSelectElement).value = '';
}
function updateJobCapabilityCustomRow(id: number | undefined, event: Event) {
    if (typeof id !== 'number') return;
    const name = (event.target as HTMLSelectElement).value;
    jobCapabilityCustomRows.value = jobCapabilityCustomRows.value.map(row => (
        row.id === id ? { ...row, name } : row
    ));
}
function removeJobCapabilityRow(row: { name: string; customId?: number }) {
    if (typeof row.customId === 'number') {
        jobCapabilityCustomRows.value = jobCapabilityCustomRows.value.filter(item => item.id !== row.customId);
        return;
    }
    if (row.name && !jobCapabilityDeletedBaseNames.value.includes(row.name)) {
        jobCapabilityDeletedBaseNames.value = [...jobCapabilityDeletedBaseNames.value, row.name];
    }
}

interface JobSkillRow {
    name: string;
    flightSkills: string[];
    maintainSkills: string[];
    dataSkills: string[];
    industrySkills: string[];
    softSkills: string[];
}
const jobSkillRows: JobSkillRow[] = [
    { name: '无人机教员/教练',
      flightSkills: ['【PDF 原文/5.6.1】具备多旋翼/固定翼无人机熟练操控能力，可完成起飞、悬停、航线规划、应急处理等操作。', '【PDF 原文/5.6.1】熟练使用无人机飞行模拟器进行教学演示。', '【BOSS 补充】能示范姿态模式、GPS 模式、视距内/超视距科目、航线飞行和考前实操训练。', '【BOSS 补充】能组织链路丢失、GPS 异常、低电量返航、炸机风险规避等安全演练。'],
      maintainSkills: ['【BOSS 补充】能维护教学无人机、模拟器、电池、遥控器和训练场地。', '【BOSS 补充】熟悉无人机控制及组装原理，能进行日常安装调试、维护检测。', '【BOSS 补充】能指导学员完成飞控基础参数检查、传感器校准和飞行前检查。', '【BOSS 补充】能记录训练设备故障，组织基础排障和安全复飞确认。'],
      dataSkills: ['【PDF 原文/5.6.1】能通过现场观察与数据复盘（如飞行日志分析）精准诊断学员操作问题。', '【BOSS 补充】能使用飞行日志、训练记录和考核结果评估学员技能短板。', '【BOSS 补充】能制作教学课件、飞行案例视频和训练复盘材料。', '【BOSS 补充】了解航测/GIS 基础工具，能在应用课程中讲解航线规划和数据导出。'],
      industrySkills: ['【PDF 原文/5.6.1】掌握教学课件制作、视频剪辑等数字化教学技能。', '【PDF 原文/5.6.1】主导或参与无人机培训课程开发项目。', '【BOSS 补充】能按 CAAC 培训大纲组织理论授课、模拟训练、实操带飞和考前辅导。', '【BOSS 补充】能结合航拍、巡检、物流、植保等典型场景设计分层训练任务。'],
      softSkills: ['【PDF 原文/5.6.1】能够评估学员成果，确保其通过考核。', '【BOSS 补充】安全意识强，能把控教学全过程飞行风险。', '【BOSS 补充】责任心、耐心和表达能力强，能因材施教。', '【BOSS 补充】具备课堂组织、沟通协调、团队协作和持续学习能力。'] },
    { name: '无人机驾驶员/飞手',
      flightSkills: ['【PDF 原文/5.3.1】具备多类型飞行器的操控技术能力。', '【PDF 原文/5.3.5】通过远程控制设备进行低空飞行操控，包括起飞、飞行、降落等，确保任务顺利完成。', '【PDF 原文/5.3.5】熟练掌握操控无人机完成起降、悬停、航线跟踪、复杂环境机动等动作。', '【BOSS 补充】能执行超视距飞行、自动航线飞行、山区/野外/驻场任务和链路丢失、GPS 失效等应急处置。'],
      maintainSkills: ['【PDF 原文/5.3.5】识记装配图纸，使用专业工具和工装进行整机装配，确保精度与稳定性。', '【PDF 原文/5.3.5】使用调试软件和工具，对飞行控制系统、动力系统、通信系统等进行联调。', '【PDF 原文/5.3.5】对自动驾驶仪进行精确校准，包括姿态、磁力计等，确保自主飞行能力。', '【PDF 原文/5.3.5】根据故障诊断结果更换部件、调整参数，并对功能模块进行清洁、润滑、检查等维护保养。', '【BOSS 补充】能进行设备充电、电池健康管理、固件升级、基础维修和现场故障排查。'],
      dataSkills: ['【PDF 原文/5.3.1】能够完成飞行任务规划、实时监控和数据传输等功能操作。', '【PDF 原文/5.3.1】具备数据处理和作业报告编制能力。', '【PDF 原文/5.3.5】掌握传感器与数据应用、多光谱/热成像设备操作、场景下的传感器参数设置及数据采集规范。', '【BOSS 补充】能使用 QGroundControl、Mission Planner、大疆地面站/行业应用平台进行航线规划、数据导出和任务提交。', '【BOSS 补充】航测岗位需了解 Pix4D、DJI Terra/大疆智图、ContextCapture、ArcGIS、RTK/GPS 数据整理。'],
      industrySkills: ['【PDF 原文/5.3.1】掌握低空飞行器在货物运输、巡检和应急救援等场景下的运行要求与操作流程。', '【PDF 原文/5.3.1】熟练掌握作业前准备、飞行操作、人员安全防护、飞行前检查和飞行后维护等环节。', '【BOSS 补充】能执行电力巡检、道路巡检、物流运输、航测、植保、吊运、光伏板吊装等任务。', '【BOSS 补充】电力方向需识别绝缘子、销钉、金具等缺陷；测绘方向需掌握像控点布设、RTK 外业测量和精度控制；物流/吊运方向需掌握航线规划和载重平衡。'],
      softSkills: ['【BOSS 补充】高度重视飞行安全，严格遵守法规、空域申报和现场操作流程。', '【BOSS 补充】责任心强，能适应户外、出差、驻场和复杂环境作业。', '【BOSS 补充】具备执行力、沟通能力和团队意识，能与甲方现场人员保持良好沟通。', '【BOSS 补充】能吃苦、反应灵敏，遇到天气变化、设备异常和任务变更可冷静处置。'] },
    { name: '植保无人机操作员',
      flightSkills: ['【PDF 原文/5.3.1】能够完成飞行任务规划、实时监控和数据传输等功能操作。', '【PDF 原文/5.3.1】掌握作业前准备、飞行操作、人员安全防护，以及飞行前检查和飞行后维护等环节。', '【BOSS 补充】能操作大疆、极飞等主流植保无人机完成喷洒、播种、施肥、巡田任务。', '【BOSS 补充】能按地块、作物和农情设置航线、高度、速度、流量、喷幅和亩用量。'],
      maintainSkills: ['【PDF 原文/5.3.5】使用调试软件和工具，对飞行控制系统、动力系统、通信系统等进行联调。', '【PDF 原文/5.3.5】使用专用检测仪器及软件，全面检测各系统，分析并诊断潜在故障，确保飞行安全。', '【BOSS 补充】能完成植保无人机现场组装、调试、维护、保养及故障排查。', '【BOSS 补充】能进行喷头检查、管路清洗、电池管理、易损件更换和作业后设备清洁。'],
      dataSkills: ['【PDF 原文/5.3.1】具备数据处理和作业报告编制能力。', '【PDF 原文/5.3.5】掌握传感器与数据应用、多光谱/热成像设备操作、场景下的传感器参数设置及数据采集规范。', '【BOSS 补充】能记录作业数据、飞行时长、耗材用量、作业面积和飞行效果反馈。', '【BOSS 补充】了解多光谱巡田、变量施药和智慧农业数据采集基础。'],
      industrySkills: ['【BOSS 补充】掌握常见作物病虫害防治流程，了解病虫害识别、农药配比与施用规范。', '【BOSS 补充】能提前勘察作业场地、气象条件和障碍物，规划安全飞行航线。', '【BOSS 补充】能完成农药喷洒、施肥、播种等农业植保全流程作业。', '【BOSS 补充】能处理喷洒堵塞、电池异常、信号异常、天气变化等现场问题。'],
      softSkills: ['【BOSS 补充】安全意识、环保意识和责任心强，重视人员、作物和设备安全。', '【BOSS 补充】吃苦耐劳，能适应农忙季、长期户外、季节性和异地作业。', '【BOSS 补充】善于与农户、合作社、农艺师和团队沟通协作。', '【BOSS 补充】服从调度，作业细致，能关注作业效果、覆盖质量和客户反馈。'] },
    { name: '无人机技术支持工程师',
      flightSkills: ['【PDF 原文/5.3.3】支持现场设备架设与故障快速恢复。', '【PDF 原文/5.3.1】能够完成飞行任务规划、实时监控和数据传输等功能操作。', '【BOSS 补充】能开展产品演示、试飞、客户培训和售前方案讲解。', '【BOSS 补充】能支撑飞行营地、项目交付现场、吊运/巡检服务中的飞行保障和应急处置。'],
      maintainSkills: ['【PDF 原文/5.3.3】能部署和维护地面控制站，完成软硬件联调及信号测试。', '【PDF 原文/5.3.3】熟练操作频谱仪、示波器等设备排查通信干扰问题。', '【PDF 原文/5.3.4】能使用诊断工具分析飞行日志，定位硬件/软件故障。', '【BOSS 补充】能独立完成硬件安装、接线、调试、试飞、现场维修、无人机场部署和验收交付。', '【BOSS 补充】能处理飞控、电调、电机、云台、载荷、图传、数传、电池等选型与故障排查。'],
      dataSkills: ['【PDF 原文/5.3.1】具备数据处理和作业报告编制能力。', '【PDF 原文/5.3.3】具备基础网络配置能力，保障数据传输安全。', '【BOSS 补充】能编写产品说明书、操作手册、维保记录、故障报告、测试方案和总结报告。', '【BOSS 补充】部分岗位需掌握 ArcGIS、AutoCAD、航测/激光雷达数据处理和办公软件。'],
      industrySkills: ['【PDF 原文/5.3.3】熟悉与空管、公安等部门的协同保障机制。', '【BOSS 补充】能面向行业客户开展无人机及智能装备技术交流、飞行演示、供应商对接和项目投标技术支持。', '【BOSS 补充】熟悉电力巡检、航测、应急、安防、农业、清洗、吊运等行业应用场景和解决方案。', '【BOSS 补充】能支持客户现场交付、安装部署、培训答疑和售后服务闭环。'],
      softSkills: ['【BOSS 补充】客户服务意识强，沟通表达清晰，能把技术问题讲明白。', '【BOSS 补充】责任心强、动手能力强，能适应出差、驻场和现场压力。', '【BOSS 补充】具备跨部门协作意识，能配合销售、方案、研发、供应商和交付团队完成验收。', '【BOSS 补充】学习能力强，能快速掌握新机型、新负载和新解决方案。'] },
    { name: '无人机飞控/研发工程师',
      flightSkills: ['【PDF 原文/5.2.5】掌握飞行器横向控制、纵向控制、自动起降、自动避障等技术。', '【PDF 原文/5.2.5】掌握常见的自动飞行算法、路径规划算法、避障算法等。', '【PDF 原文/5.2.5】具备自动飞行算法、路径规划算法、避障算法等开发、测试、验证、优化相关经验。', '【BOSS 补充】能支持外场试飞、飞行日志分析、参数调优和飞控异常定位。'],
      maintainSkills: ['【PDF 原文/5.2.3】具备软硬件系统集成能力。', '【PDF 原文/5.2.5】熟悉飞行器故障诊断技术，能快速定位并解决飞控系统异常问题。', '【BOSS 补充】能基于 PX4/ArduPilot 做二次开发、参数配置、驱动适配和系统联调。', '【BOSS 补充】能完成 IMU、GPS/北斗、磁罗盘、气压计、视觉、激光雷达等传感器接入、标定和通信协议调试。'],
      dataSkills: ['【PDF 原文/5.2.3】能够应用 MATLAB/Simulink 等软件进行仿真分析。', '【PDF 原文/5.2.5】能够通过场景仿真软件进行验证。', '【BOSS 补充】能使用 Gazebo、PX4 SITL、QGroundControl、Mission Planner 进行仿真、调参和日志分析。', '【BOSS 补充】能处理飞行测试数据、传感器数据和算法验证结果，输出设计文档、接口规范、调试记录和测试资料。'],
      industrySkills: ['【PDF 原文/5.2.3】具备飞控算法顶层需求定义、开发、评审、加载试验、适航取证等相关经验。', '【PDF 原文/5.2.5】熟悉飞行器总体架构设计，能完成动力系统、航电系统的参数匹配。', '【BOSS 补充】能开展飞控软件、嵌入式系统、导航控制、多传感器融合和自动飞行功能开发。', '【BOSS 补充】能参与室内联调、外场试飞、问题复现和研发迭代闭环。'],
      softSkills: ['【BOSS 补充】逻辑严谨，具备较强的问题分析、工程落地和技术攻关能力。', '【BOSS 补充】能与硬件、结构、测试、产品团队高效协作。', '【BOSS 补充】对飞行安全、软件质量和数据闭环有较高责任心。', '【BOSS 补充】能承受研发迭代、外场测试和问题定位压力，持续学习前沿技术。'] },
    { name: '无人机产品/项目经理',
      flightSkills: ['【PDF 原文/5.1.1】熟悉无人机/eVTOL 关键技术及其发展瓶颈。', '【PDF 综合/5.1.1】能理解飞行任务、空域冲突、安全应急和低空应用场景对产品方案的影响。', '【BOSS 补充】能把飞行操控、航线规划、任务载荷、机库/平台等一线使用问题转化为产品需求。', '【BOSS 补充】不要求承担常态飞行操控，但应具备基本飞行流程、演示场景和客户验收逻辑理解能力。'],
      maintainSkills: ['【PDF 原文/5.1.1】熟悉低空基础设施（起降平台、充电/氢能站、雷达监控）的工程实施要点。', '【BOSS 补充】了解无人机产品架构、飞控、航电、载荷、数据链、机库、平台软件和研发流程。', '【BOSS 补充】能组织产品测试验收、技术状态管理、通用质量特性管理和开发计划管理。', '【BOSS 补充】能识别和管理产品开发过程中的技术、质量、进度和交付风险。'],
      dataSkills: ['【PDF 原文/5.1.1】熟练运用数据分析工具处理低空运行数据。', '【PDF 原文/5.1.1】掌握 GIS 地理信息系统和三维建模工具，支持空域规划仿真。', '【BOSS 补充】能开展竞品分析、客户需求分析、市场反馈分析和产品表现分析。', '【BOSS 补充】能使用 Axure、Figma、Excel、PPT、Jira/项目管理工具输出 PRD、原型、产品规格书、验收标准和汇报材料。'],
      industrySkills: ['【PDF 原文/5.1.1】具备市场调研与可行性研究能力，能输出量化分析报告。', '【PDF 原文/5.1.1】具备项目全生命周期管理能力（从概念设计到试点示范）。', '【BOSS 补充】能完成无人机产品竞品分析、需求收集、产品原型设计、开发任务书、用户手册和销售套件输出。', '【BOSS 补充】能支撑售前售后、客户培训、招投标技术答辩、产品宣传和持续迭代。'],
      softSkills: ['【PDF 原文/5.1.1】具备跨学科协作经验，推动技术-政策-市场协同。', '【PDF 原文/5.1.1】能制定低空安全应急预案，评估空域冲突、隐私保护、噪声污染等社会风险。', '【BOSS 补充】具备市场敏感度、系统思维、沟通协调、资源整合和跨部门推动能力。', '【BOSS 补充】文档撰写、汇报演示、客户关系维护、抗压和持续学习能力强。'] },
    { name: '无人机测试工程师',
      flightSkills: ['【PDF 原文/5.2.7】具备试验、试飞方案的制定能力，能够有效、合理规划试验、试飞内容，实现测试目标。', '【PDF 原文/5.2.7】具有研发试验试飞、审定试验试飞经验，支持试验、试飞、审定人员完成试验试飞目标。', '【BOSS 补充】能操作多旋翼、固定翼或垂直起降无人机完成专项测试、功能验证和外场飞行测试。', '【BOSS 补充】能处理链路丢失、低电量、传感器异常、GPS 异常等测试场景下的安全处置。'],
      maintainSkills: ['【PDF 原文/5.2.7】具备测试系统的搭建能力，能够在测试、试验中获取相关信息。', '【PDF 原文/5.2.7】熟练掌握航空器试验验证的理论、方法，通过试验检验设计符合性。', '【BOSS 补充】能完成无人机组装、调试、试飞、故障复现、缺陷定位和回归验证。', '【BOSS 补充】能使用示波器、万用表、电烙铁、热风枪、地面站和日志分析工具开展硬件/软件测试。'],
      dataSkills: ['【PDF 原文/5.2.7】具备大数据的处理能力，能够运用算法处理所获取的试验、测试数据。', '【BOSS 补充】能采集、整理、分析飞行日志、传感器数据、故障复现记录和测试结果。', '【BOSS 补充】能编制测试计划、测试用例、试验大纲、缺陷记录、测试报告和回归验证记录。', '【BOSS 补充】了解地面站、开源飞控、日志分析工具和必要的数据可视化方法。'],
      industrySkills: ['【PDF 原文/5.2.7】能够在研发制造过程中通过试验来检验设计符合性，并通过试验结果对设计优化、迭代提出意见。', '【PDF 原文/5.2.7】具备交付、运行前试验试飞经验，确保飞行器具有符合交付运行要求的条件状态。', '【BOSS 补充】能开展功能测试、性能测试、稳定性测试、环境适应性测试、可靠性测试和安全测试。', '【BOSS 补充】能推动研发整改，完成问题闭环、试飞验收和交付前质量确认。'],
      softSkills: ['【BOSS 补充】严谨细致，对问题敏感，具备强责任心和质量意识。', '【BOSS 补充】安全意识强，能适应户外测试、出差和复杂测试环境。', '【BOSS 补充】沟通协作能力强，能准确描述问题并推动跨部门闭环。', '【BOSS 补充】抗压能力和学习能力强，能持续优化测试流程。'] },
    { name: '无人机结构工程师',
      flightSkills: ['【PDF 综合/5.2.1】结构岗位不以常态飞行为核心，但需理解飞行器结构设计与飞行载荷、性能测试的关系。', '【BOSS 补充】能参与样机试飞、外场问题复盘，理解结构振动、冲击、挂载、起落架等对飞行安全的影响。', '【BOSS 补充】能根据飞行测试反馈提出结构加固、减重、减振或可靠性改进方案。', '【BOSS 补充】具备基础无人机操控认知者优先，便于与飞控、测试和外场团队沟通。'],
      maintainSkills: ['【PDF 原文/5.2.1】掌握常用的三维建模设计软件等，例如 CATIA、SolidWorks 等。', '【PDF 原文/5.2.1】掌握常用的强度计算软件、有限元仿真软件等，例如 ANSYS 等。', '【PDF 原文/5.2.1】掌握常用的零部件性能测试实验方法，尤其是复合材料性能测试方法。', '【BOSS 补充】能完成整机结构方案、零部件建模、工程图、装配图、BOM、公差标注和样机试制跟进。', '【BOSS 补充】熟悉 CNC、注塑、钣金、3D 打印、复材成型、模具开发、装配和量产工艺。'],
      dataSkills: ['【PDF 原文/5.2.1】能够根据要求对飞行器结构进行减重、设计优化。', '【PDF 原文/5.2.1】具备定制化开发结构设计、强度校核、仿真分析相关软件的能力。', '【BOSS 补充】能开展强度、刚度、模态、振动、疲劳或损伤容限分析并输出设计验证资料。', '【BOSS 补充】能整理结构测试、外场试飞、开模试产和量产问题数据，支撑设计迭代。'],
      industrySkills: ['【PDF 原文/5.2.1】具备飞行器结构设计经验，尤其是轻量化复合材料结构设计经验。', '【PDF 原文/5.2.1】熟悉结构设计、强度计算、材料选用、零部件制造工艺制定、仿真分析、性能测试等专业技能。', '【BOSS 补充】能完成机身、机臂、起落架、载荷舱、电池舱、云台/挂载等结构设计。', '【BOSS 补充】能与飞控、动力、电气、供应链、生产和测试团队协同完成系统集成、开模试产和量产整改。'],
      softSkills: ['【BOSS 补充】设计严谨，重视成本、质量、进度、可制造性和可维护性。', '【BOSS 补充】动手能力和闭环意识强，能快速定位结构类疑难问题。', '【BOSS 补充】沟通协作能力好，能跨专业推动结构优化和量产落地。', '【BOSS 补充】创新意识强，关注轻量化、可靠性、新材料和新工艺。'] }
];
const jobSkillCustomRows = ref<Array<{ id: number; name: string }>>([]);
let jobSkillCustomRowId = 0;
const jobSkillDeletedBaseNames = ref<string[]>([]);

function getJobSkillTemplate(name: string) {
    return jobSkillRows.find(row => row.name === name);
}
const jobSkillDisplayRows = computed(() => {
    const deleted = new Set(jobSkillDeletedBaseNames.value);
    const baseRows = jobSkillRows
        .filter(row => !deleted.has(row.name))
        .map(row => ({ ...row, key: `skill-base-${row.name}`, editable: false, customId: undefined as number | undefined }));
    const customRows = jobSkillCustomRows.value.map(row => {
        const template = getJobSkillTemplate(row.name);
        return {
            name: row.name,
            flightSkills: template?.flightSkills || [],
            maintainSkills: template?.maintainSkills || [],
            dataSkills: template?.dataSkills || [],
            industrySkills: template?.industrySkills || [],
            softSkills: template?.softSkills || [],
            key: `skill-custom-${row.id}`,
            editable: true,
            customId: row.id
        };
    });
    return [...baseRows, ...customRows];
});
const jobSkillNameOptions = computed(() => jobSkillRows.map(row => row.name));
const jobSkillAddableTitles = computed(() => {
    const shown = new Set(jobSkillDisplayRows.value.map(r => r.name).filter(Boolean));
    return Array.from(new Set([...jobSkillNameOptions.value, ...jobGroupNameOptions.value]))
        .filter(name => name && !shown.has(name));
});
function addJobSkillRow(event: Event) {
    const name = (event.target as HTMLSelectElement).value;
    if (!name) return;
    jobSkillDeletedBaseNames.value = jobSkillDeletedBaseNames.value.filter(n => n !== name);
    const alreadyShown = jobSkillDisplayRows.value.some(r => r.name === name);
    if (!alreadyShown) {
        jobSkillCustomRowId += 1;
        jobSkillCustomRows.value = [...jobSkillCustomRows.value, { id: jobSkillCustomRowId, name }];
    }
    (event.target as HTMLSelectElement).value = '';
}
function updateJobSkillCustomRow(id: number | undefined, event: Event) {
    if (typeof id !== 'number') return;
    const name = (event.target as HTMLSelectElement).value;
    jobSkillCustomRows.value = jobSkillCustomRows.value.map(row => (
        row.id === id ? { ...row, name } : row
    ));
}
function removeJobSkillRow(row: { name: string; customId?: number }) {
    if (typeof row.customId === 'number') {
        jobSkillCustomRows.value = jobSkillCustomRows.value.filter(item => item.id !== row.customId);
        return;
    }
    if (row.name && !jobSkillDeletedBaseNames.value.includes(row.name)) {
        jobSkillDeletedBaseNames.value = [...jobSkillDeletedBaseNames.value, row.name];
    }
}

interface JobQualityRow {
    name: string;
    safety: string[];
    responsibility: string[];
    rigor: string[];
    resilience: string[];
    teamwork: string[];
}
const jobQualityRows: JobQualityRow[] = [
    { name: '无人机教员/教练',
      safety: ['授课前必须把《无人驾驶航空器飞行管理暂行条例》《民用无人机驾驶员管理规定》等法规和航空安全操作规范讲清、练实【PDF 原文/5.6.1】', '实训组织中要把起飞、悬停、航线规划、应急处理等高风险动作设置为安全红线，不允许学员带风险操作【PDF 原文/5.6.1】', '训练场地、教学设备和飞行器材需提前确认安全状态，确保教学过程安全有序【BOSS 补充】'],
      responsibility: ['对学员考核结果负责，需通过现场观察与飞行日志复盘精准诊断操作问题【PDF 原文/5.6.1】', '对教学设备、模拟器和训练机负责，及时维护、登记和反馈异常【BOSS 补充】', '对学员安全习惯养成负责，不能只追求通过考试而忽视规范意识【PDF 综合/5.6.1】'],
      rigor: ['教案、课件、实操训练步骤和考核反馈要按教学计划准备，避免随意化教学【BOSS 补充】', '带飞训练需逐项检查遥控器、电池、螺旋桨、场地边界和气象条件【PDF 综合/5.6.1】', '学员问题诊断要结合现场表现与飞行数据，不凭主观印象下结论【PDF 原文/5.6.1】'],
      resilience: ['能处理学员误操作、设备异常、天气变化等教学现场突发情况【BOSS 补充】', '面对不同基础学员，要保持耐心，稳定推进理论、模拟和实飞训练【BOSS 补充】', '承担考前辅导、赛事或应急演练培训时，需在高强度训练节奏下保持安全标准【PDF 原文/5.6.1】'],
      teamwork: ['需要与学员、家长、培训机构和考评人员保持清晰沟通，形成教学闭环【BOSS 补充】', '能参与课程开发项目，与行业应用、教务和运营团队共同设计训练任务【PDF 原文/5.6.1】', '在实训中协调飞手、地勤和安全观察员，保障课堂秩序和场地安全【PDF 综合/5.6.1】'] },
    { name: '无人机驾驶员/飞手',
      safety: ['熟练掌握空域申请流程、飞行任务规划、实时监控和飞行前检查，严格按法规和安全标准执行【PDF 原文/5.3.1】', '对禁飞区、空域报备、现场环境和人员安全保持敏感，杜绝黑飞、冒险飞和侥幸飞【BOSS 补充】', '对信号丢失、电量不足、机械故障等场景需能快速执行应急处置【PDF 原文/5.3.6】'],
      responsibility: ['对设备状态负责，飞行前后需完成保养、维护、充电、电池管理和基础故障排查【PDF 原文/5.3.1】', '对采集数据负责，需完成飞行数据整理、归档、报告输出和任务提交【BOSS 补充】', '对现场安全负责，执行任务时不能因赶进度降低安全检查标准【BOSS 补充】'],
      rigor: ['航线、高度、巡检区域和任务载荷参数要逐项核对，确保任务符合要求【BOSS 补充】', '飞行前检查、人员安全防护、飞行后维护等环节需按流程闭环完成【PDF 原文/5.3.1】', '数据整理时需核对照片、视频、测绘图、异常图片和报告内容，保证交付质量【BOSS 补充】'],
      resilience: ['能适应山区、野外、驻场、出差和复杂环境作业【BOSS 补充】', '面对天气变化、信号异常、无人机失控和客户临时任务变更，需保持冷静处置【BOSS 补充】', '在巡检、物流、吊运、航测等任务中，要在工期压力下优先保障飞行安全【PDF 综合/5.3.1】'],
      teamwork: ['与地勤、项目经理、甲方现场人员和数据处理人员保持及时沟通【BOSS 补充】', '在巡检、测绘、应急演练等任务中配合团队完成现场调度和任务交接【BOSS 补充】', '能按统一作业流程与运维、技术支持、内业人员协同完成作业闭环【PDF 综合/5.3.1】'] },
    { name: '植保无人机操作员',
      safety: ['作业前需勘察地块、气象、障碍物和人员活动范围，规划安全飞行航线【BOSS 补充】', '严格遵守飞行安全规范、空域报备和农药施用规范，保障人员、作物、设备和环境安全【BOSS 补充】', '面对喷洒堵塞、电池异常、信号异常和天气突变，要能立即采取安全处置【BOSS 补充】'],
      responsibility: ['对作业效果负责，需按地块、作物和农情设置航线、高度、速度、流量、喷幅和用量【BOSS 补充】', '对设备负责，作业后要完成喷头、管路、电池、易损件和机身清洁保养【BOSS 补充】', '对作业数据负责，如实记录飞行时长、耗材用量、作业面积和效果反馈【BOSS 补充】'],
      rigor: ['药剂配比、载荷挂载、喷洒参数和作业边界要逐项核对，避免漏喷、重喷和漂移风险【BOSS 补充】', '飞行前准备、飞行操作、人员安全防护、飞行后维护等环节需按作业流程执行【PDF 原文/5.3.1】', '对病虫害识别、农药配比和作业效果反馈要细致记录，支撑后续农艺判断【BOSS 补充】'],
      resilience: ['能适应农忙季、长期户外、田间泥泞、高温和异地作业【BOSS 补充】', '在客户催单、天气窗口短和大面积作业压力下，仍需坚持安全检查和参数复核【BOSS 补充】', '突发堵塞、坠机风险或农户临时调整地块时，要能快速响应并稳妥沟通【BOSS 补充】'],
      teamwork: ['需要与农户、合作社、农艺师和作业团队沟通地块边界、作业进度和效果反馈【BOSS 补充】', '配合调度完成现场作业、补给换电、药剂准备和任务交接【BOSS 补充】', '能将农业植保现场问题反馈给技术支持或设备维护人员，形成持续改进【PDF 综合/5.3.1】'] },
    { name: '无人机技术支持工程师',
      safety: ['熟悉无人机安全规范、空域要求、机务维保流程和应急处置，现场支持不能只看功能演示【BOSS 补充】', '能部署和维护地面控制站，完成软硬件联调及信号测试，保障数据传输安全【PDF 原文/5.3.3】', '对通信干扰、硬件故障、飞行营地保障等高风险问题要提前设置应急预案【PDF 原文/5.3.3】'],
      responsibility: ['对客户现场交付结果负责，需保障安装、调试、试飞、维修和验收闭环【BOSS 补充】', '对故障报告、维保记录、操作手册和产品说明书负责，确保信息可追溯【BOSS 补充】', '对设备健康状态负责，支持巡检、维护、保养和故障快速恢复【PDF 原文/5.3.3】'],
      rigor: ['飞控、电调、电机、云台、载荷、图传、数传、电池等故障定位要按模块逐项排查【BOSS 补充】', '频谱仪、示波器、诊断工具和飞行日志分析需记录过程与结论，避免经验化判断【PDF 原文/5.3.3】【PDF 原文/5.3.4】', '交付资料、验收材料和客户培训记录要准确完整【BOSS 补充】'],
      resilience: ['能接受出差、驻场、户外作业和客户现场故障压力【BOSS 补充】', '面对项目交付、设备宕机和客户投诉，要能快速定位问题并稳定沟通【BOSS 补充】', '支持野外作业任务时需具备现场设备架设与故障快速恢复能力【PDF 原文/5.3.3】'],
      teamwork: ['需要配合销售、方案、研发、供应商和交付团队完成项目验收【BOSS 补充】', '熟悉与空管、公安等部门的协同保障机制，能参与现场保障联动【PDF 原文/5.3.3】', '能把技术问题讲清楚，支撑客户培训、售前方案和售后服务闭环【BOSS 补充】'] },
    { name: '无人机飞控/研发工程师',
      safety: ['了解飞行管理、空域管理等法规，算法设计需服务飞行安全边界【PDF 原文/5.2.5】', '对自动起降、路径规划、避障、多传感器融合等功能，要以极限环境验证和风险控制为前提【PDF 原文/5.2.5】', '外场试飞、实机调试和飞行日志分析中要避免未经验证的参数直接上机【BOSS 补充】'],
      responsibility: ['对飞控算法质量和飞行稳定性负责，需持续完成开发、测试、验证和优化【PDF 原文/5.2.5】', '对工程化落地负责，需与嵌入式、硬件、软件团队对接代码转化和系统集成【BOSS 补充】', '对问题闭环负责，能快速定位并解决飞控系统异常问题【PDF 原文/5.2.5】'],
      rigor: ['控制逻辑、姿态解算、路径规划、避障和传感器融合算法需逐项仿真、记录和复核【BOSS 补充】', '能应用 MATLAB/Simulink、PX4 SITL、Gazebo 等工具进行仿真验证，减少实飞风险【PDF 原文/5.2.3】【BOSS 补充】', '飞行数据、传感器数据、接口规范和调试记录要准确沉淀，便于复现与追踪【BOSS 补充】'],
      resilience: ['能承受研发迭代、外场测试、极限环境验证和问题定位压力【BOSS 补充】', '面对飞行异常、定位漂移、传感器噪声和实时性瓶颈，要保持逻辑分析和工程判断【BOSS 补充】', '参与加载试验、适航取证或产品定型时，需在进度压力下坚持验证标准【PDF 原文/5.2.3】'],
      teamwork: ['需与硬件、结构、测试、产品团队高效协同，完成系统联调和研发闭环【BOSS 补充】', '在需求定义、开发、评审、加载试验和优化迭代中配合多专业团队推进【PDF 原文/5.2.3】', '能把算法风险、测试结论和参数调整说明清楚，便于试飞和交付团队执行【BOSS 补充】'] },
    { name: '无人机产品/项目经理',
      safety: ['产品方案需纳入空域冲突、隐私保护、噪声污染和低空安全应急预案等风险评估【PDF 原文/5.1.1】', '项目管理中要识别技术风险、进度风险、成本风险和安全性关键指标【BOSS 补充】', '对客户演示、试飞验收和交付运维场景，要预设合规和安全边界【PDF 综合/5.1.1】'],
      responsibility: ['对产品全生命周期负责，从概念设计、需求分析、研发落地、测试验收到交付运维持续跟进【PDF 原文/5.1.1】【BOSS 补充】', '对客户需求和市场反馈负责，需把一线使用问题转化为产品需求与迭代方案【BOSS 补充】', '对预算、资源、质量和交付承诺负责，避免只做需求转述不做结果闭环【BOSS 补充】'],
      rigor: ['PRD、项目计划、验收标准、测试报告、用户手册和销售套件要逻辑清楚、版本可追踪【BOSS 补充】', '需求收集、竞品分析和产品表现分析要基于数据和场景，不凭单一客户反馈决策【BOSS 补充】', '需熟悉低空基础设施、关键技术和项目实施要点，细化到可执行里程碑【PDF 原文/5.1.1】'],
      resilience: ['能在客户催交、研发延期、测试缺陷和资源冲突中动态调整计划【BOSS 补充】', '面对跨部门分歧和项目风险暴露，要保持清晰判断并推动问题解决【BOSS 补充】', '在从试点示范到规模交付的全周期中，需承受进度、质量和商业目标的叠加压力【PDF 综合/5.1.1】'],
      teamwork: ['需要具备跨学科协作经验，推动技术、政策、市场协同【PDF 原文/5.1.1】', '统筹研发、生产、市场、销售、售后、客户和供应商，建立明确分工与沟通机制【BOSS 补充】', '能为销售与用户赋能，组织产品培训、技术交流和售前售后支持【BOSS 补充】'] },
    { name: '无人机测试工程师',
      safety: ['试验、试飞方案需覆盖功能、性能、环境适应性、可靠性和安全测试，不能遗漏关键风险项【PDF 原文/5.2.7】【BOSS 补充】', '飞行测试前需完成设备检查、航线规划、空域报备和应急处置准备【BOSS 补充】', '对链路丢失、低电量、传感器异常、GPS 异常等测试场景要有安全退出机制【BOSS 补充】'],
      responsibility: ['对测试结论负责，需通过试验结果提出设计优化和迭代意见【PDF 原文/5.2.7】', '对缺陷闭环负责，跟踪问题根因分析、整改、回归验证和处理结果【BOSS 补充】', '对交付前质量负责，确保飞行器符合交付运行要求的条件状态【PDF 原文/5.2.7】'],
      rigor: ['测试计划、测试用例、验证方案、缺陷记录和测试报告要完整、准确、可复现【BOSS 补充】', '操作测试系统、采集飞行数据和统计分析时，要逐项核对参数、日志和异常现象【PDF 原文/5.2.7】', '总装、航电布线、关键部件检测和地面验证要按标准流程检查，不放过小异常【BOSS 补充】'],
      resilience: ['能适应外场试飞、出差、复杂测试环境和专项飞行测试强度【BOSS 补充】', '在样机故障、进度压缩和客户演示前测试压力下，仍需坚持验证边界和质量标准【BOSS 补充】', '面对反复复现失败或偶发故障，要保持耐心和问题敏感度【BOSS 补充】'],
      teamwork: ['需要与研发、生产、交付团队紧密合作，推动测试问题解决和产品迭代【BOSS 补充】', '可支持试验、试飞、审定人员完成试验试飞目标【PDF 原文/5.2.7】', '能准确描述问题、同步测试证据，并配合业务或市场团队完成客户演示对接【BOSS 补充】'] },
    { name: '无人机结构工程师',
      safety: ['结构设计需理解飞行载荷、强度、疲劳、损伤容限、振动和冲击对飞行安全的影响【PDF 综合/5.2.1】', '对快拆结构、抗冲击变形、起落架、挂载和电池舱等方案要评估失效风险【BOSS 补充】', '参与样机试飞和外场问题复盘时，需把结构隐患转化为安全改进项【BOSS 补充】'],
      responsibility: ['对结构方案可制造性、可靠性、成本、质量和进度负责【BOSS 补充】', '对工程图、装配图、BOM、公差标注和样机试制跟进负责，确保设计落地【BOSS 补充】', '对轻量化和强度安全平衡负责，不能单纯追求减重牺牲可靠性【PDF 原文/5.2.1】'],
      rigor: ['结构建模、强度校核、有限元仿真、材料选用和性能测试需逐项验证【PDF 原文/5.2.1】', '工程制图、BOM、GD&T 公差标注、装配干涉和工艺约束要细致核对【BOSS 补充】', '对结构测试、试飞反馈、开模试产和量产问题数据要整理归档，支持设计迭代【BOSS 补充】'],
      resilience: ['能面对从 0 到 1 方案设计、复杂机械结构难题和量产落地压力【BOSS 补充】', '在成本、重量、强度、工艺、进度多目标冲突下保持工程判断【BOSS 补充】', '试飞暴露结构振动、冲击或装配问题时，要能快速定位并提出可实施改进【BOSS 补充】'],
      teamwork: ['需与飞控、动力、电气、供应链、生产和测试团队协同完成系统集成【BOSS 补充】', '能把结构边界、载荷输入、装配约束和风险点清楚同步给相关专业【PDF 综合/5.2.1】', '在开模、试产、量产整改中与制造、质量和供应商形成闭环协作【BOSS 补充】'] }
];
const jobQualityCustomRows = ref<Array<{ id: number; name: string }>>([]);
let jobQualityCustomRowId = 0;
const jobQualityDeletedBaseNames = ref<string[]>([]);

function getJobQualityTemplate(name: string) {
    return jobQualityRows.find(row => row.name === name);
}
const jobQualityDisplayRows = computed(() => {
    const deleted = new Set(jobQualityDeletedBaseNames.value);
    const baseRows = jobQualityRows
        .filter(row => !deleted.has(row.name))
        .map(row => ({ ...row, key: `quality-base-${row.name}`, editable: false, customId: undefined as number | undefined }));
    const customRows = jobQualityCustomRows.value.map(row => {
        const template = getJobQualityTemplate(row.name);
        return {
            name: row.name,
            safety: template?.safety || [],
            responsibility: template?.responsibility || [],
            rigor: template?.rigor || [],
            resilience: template?.resilience || [],
            teamwork: template?.teamwork || [],
            key: `quality-custom-${row.id}`,
            editable: true,
            customId: row.id
        };
    });
    return [...baseRows, ...customRows];
});
const jobQualityNameOptions = computed(() => jobQualityRows.map(row => row.name));
const jobQualityAddableTitles = computed(() => {
    const shown = new Set(jobQualityDisplayRows.value.map(r => r.name).filter(Boolean));
    return Array.from(new Set([...jobQualityNameOptions.value, ...jobGroupNameOptions.value]))
        .filter(name => name && !shown.has(name));
});
function addJobQualityRow(event: Event) {
    const name = (event.target as HTMLSelectElement).value;
    if (!name) return;
    jobQualityDeletedBaseNames.value = jobQualityDeletedBaseNames.value.filter(n => n !== name);
    const alreadyShown = jobQualityDisplayRows.value.some(r => r.name === name);
    if (!alreadyShown) {
        jobQualityCustomRowId += 1;
        jobQualityCustomRows.value = [...jobQualityCustomRows.value, { id: jobQualityCustomRowId, name }];
    }
    (event.target as HTMLSelectElement).value = '';
}
function updateJobQualityCustomRow(id: number | undefined, event: Event) {
    if (typeof id !== 'number') return;
    const name = (event.target as HTMLSelectElement).value;
    jobQualityCustomRows.value = jobQualityCustomRows.value.map(row => (
        row.id === id ? { ...row, name } : row
    ));
}
function removeJobQualityRow(row: { name: string; customId?: number }) {
    if (typeof row.customId === 'number') {
        jobQualityCustomRows.value = jobQualityCustomRows.value.filter(item => item.id !== row.customId);
        return;
    }
    if (row.name && !jobQualityDeletedBaseNames.value.includes(row.name)) {
        jobQualityDeletedBaseNames.value = [...jobQualityDeletedBaseNames.value, row.name];
    }
}

function stripCapabilitySourceLabel(text: string) {
    return text
        .replace(/[【\[](?:PDF\s*(?:原文|相关|综合|绿合)(?:\/[^】\]]+)?|BOSS\s*补充)[】\]]/g, '')
        .replace(/\s{2,}/g, ' ')
        .trim();
}

interface ApplicationFieldState {
    html: string;
    loading: boolean;
    error: string;
}

const APPLICATION_FIELDS: ReadonlyArray<{ id: string; label: string }> = [
    { id: 'agriculture-plant-protection', label: '农林植保' },
    { id: 'logistics-delivery', label: '物流配送' },
    { id: 'industrial-inspection', label: '工业巡检' },
    { id: 'geographic-mapping', label: '地理测绘' },
    { id: 'security-monitoring', label: '安防监控' },
    { id: 'emergency-rescue', label: '应急救援' },
    { id: 'culture-tourism-sports', label: '文旅体育' }
];

const DIFY_SECTION_IDS: ReadonlyArray<string> = [
    'fast-technology-iteration',
    'complex-scenes',
    'strict-safety-compliance'
];

const applicationFieldStates = ref<Record<string, ApplicationFieldState>>({
    ...Object.fromEntries(APPLICATION_FIELDS.map(field => [field.id, { html: '', loading: false, error: '' }])),
    ...Object.fromEntries(DIFY_SECTION_IDS.map(id => [id, { html: '', loading: false, error: '' }]))
});

function escapeHtml(text: string): string {
    return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function isSafeUrl(url: string): boolean {
    return /^(https?:|\/)/i.test(url.trim());
}

function renderInline(text: string): string {
    const images: string[] = [];
    let working = text.replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)/g, (_match, alt: string, url: string, title: string | undefined) => {
        if (!isSafeUrl(url)) return '';
        const altSafe = escapeHtml(alt || '');
        const urlSafe = escapeHtml(url);
        const titleSafe = title ? ` title="${escapeHtml(title)}"` : '';
        const index = images.length;
        images.push(`<img class="dify-image" src="${urlSafe}" alt="${altSafe}"${titleSafe} loading="lazy" referrerpolicy="no-referrer">`);
        return `@@DIFYIMG${index}@@`;
    });

    const links: string[] = [];
    working = working.replace(/\[([^\]]+)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)/g, (_match, label: string, url: string, title: string | undefined) => {
        if (!isSafeUrl(url)) return escapeHtml(label);
        const labelSafe = escapeHtml(label);
        const urlSafe = escapeHtml(url);
        const titleSafe = title ? ` title="${escapeHtml(title)}"` : '';
        const index = links.length;
        links.push(`<a class="dify-link" href="${urlSafe}" target="_blank" rel="noopener noreferrer"${titleSafe}>${labelSafe}</a>`);
        return `@@DIFYLINK${index}@@`;
    });

    let safe = escapeHtml(working);
    safe = safe.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    safe = safe.replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, '<em>$1</em>');
    safe = safe.replace(/`([^`]+)`/g, '<code>$1</code>');

    safe = safe.replace(/@@DIFYIMG(\d+)@@/g, (_m, idx: string) => images[Number(idx)] || '');
    safe = safe.replace(/@@DIFYLINK(\d+)@@/g, (_m, idx: string) => links[Number(idx)] || '');
    return safe;
}


function markdownToHtml(markdown: string): string {
    const lines = markdown.replace(/\r\n/g, '\n').split('\n');
    const out: string[] = [];
    let listDepth = -1;
    let paragraphBuffer: string[] = [];

    const flushParagraph = () => {
        if (paragraphBuffer.length) {
            out.push(`<p class="dify-paragraph">${paragraphBuffer.map(renderInline).join('<br>')}</p>`);
            paragraphBuffer = [];
        }
    };
    const closeListsTo = (depth: number) => {
        while (listDepth > depth) {
            out.push('</ul>');
            listDepth -= 1;
        }
    };

    for (const rawLine of lines) {
        const line = rawLine.replace(/\s+$/, '');
        if (!line.trim()) {
            flushParagraph();
            closeListsTo(-1);
            continue;
        }
        const headingMatch = /^(#{1,6})\s+(.*)$/.exec(line);
        if (headingMatch) {
            flushParagraph();
            closeListsTo(-1);
            const hLevel = Math.min(headingMatch[1].length, 6);
            out.push(`<h${hLevel} class="dify-heading dify-heading-${hLevel}">${renderInline(headingMatch[2])}</h${hLevel}>`);
            continue;
        }
        const listMatch = /^(\s*)[-*+]\s+(.*)$/.exec(line);
        if (listMatch) {
            flushParagraph();
            const indent = Math.floor(listMatch[1].length / 2);
            while (listDepth < indent) {
                out.push('<ul class="dify-list">');
                listDepth += 1;
            }
            closeListsTo(indent);
            out.push(`<li class="dify-list-item">${renderInline(listMatch[2])}</li>`);
            continue;
        }
        paragraphBuffer.push(line.trim());
    }
    flushParagraph();
    closeListsTo(-1);
    return out.join('\n');
}

const DIFY_CONCURRENCY = 1;

async function runWithConcurrency<T>(tasks: Array<() => Promise<T>>, limit: number): Promise<void> {
    const safeLimit = Math.max(1, Math.floor(limit));
    if (safeLimit === 1) {
        for (const task of tasks) {
            await task();
        }
        return;
    }
    let cursor = 0;
    const workers = Array.from({ length: Math.min(safeLimit, tasks.length) }, async () => {
        while (true) {
            const index = cursor;
            cursor += 1;
            if (index >= tasks.length) return;
            await tasks[index]();
        }
    });
    await Promise.all(workers);
}

function markDifyLoading(id: string) {
    applicationFieldStates.value = {
        ...applicationFieldStates.value,
        [id]: { html: '', loading: true, error: '' }
    };
}

function markDifySuccess(id: string, markdown: string) {
    applicationFieldStates.value = {
        ...applicationFieldStates.value,
        [id]: { html: markdownToHtml(markdown), loading: false, error: '' }
    };
}

function markDifyError(id: string, message: string) {
    applicationFieldStates.value = {
        ...applicationFieldStates.value,
        [id]: { html: '', loading: false, error: message }
    };
}

async function loadAllDifyContent(): Promise<void> {
    APPLICATION_FIELDS.forEach(({ id }) => markDifyLoading(id));
    DIFY_SECTION_IDS.forEach(id => markDifyLoading(id));

    const fieldTasks = APPLICATION_FIELDS.map(({ id, label }) => async () => {
        try {
            const resp = await fetch(getDifyApplicationFieldEndpoint(label, true));
            const parsed: { ok: boolean; answer?: string; error?: string } = await resp.json();
            if (!parsed.ok || !parsed.answer) {
                throw new Error(parsed.error || `HTTP ${resp.status}`);
            }
            markDifySuccess(id, parsed.answer);
        } catch (error) {
            markDifyError(id, error instanceof Error ? error.message : '未知错误');
        }
    });

    const sectionTasks = DIFY_SECTION_IDS.map(id => async () => {
        try {
            const resp = await fetch(getDifySectionEndpoint(id, true));
            const parsed: { ok: boolean; answer?: string; error?: string } = await resp.json();
            if (!parsed.ok || !parsed.answer) {
                throw new Error(parsed.error || `HTTP ${resp.status}`);
            }
            markDifySuccess(id, parsed.answer);
        } catch (error) {
            markDifyError(id, error instanceof Error ? error.message : '未知错误');
        }
    });

    await runWithConcurrency([...fieldTasks, ...sectionTasks], DIFY_CONCURRENCY);
}

function applyApplicationFields(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const children = node.children.length ? applyApplicationFields(node.children) : [];
        const state = applicationFieldStates.value[node.id];
        if (!state) return { ...node, children };
        return {
            ...node,
            children,
            htmlContent: state.html,
            htmlLoading: state.loading,
            htmlError: state.error
        };
    });
}

const macroBackgroundParagraphs = computed(() => {
    if (livePolicyLoading.value) return ['正在读取本地政策 JSON 库，请稍候。'];
    if (liveMacroParagraphs.value.length) return liveMacroParagraphs.value;
    if (generatedMacroBackgroundParagraphs.length) return generatedMacroBackgroundParagraphs;
    return [];
});

const macroBackgroundPolicyTables = computed(() => {
    if (liveMacroPolicyTables.value.length) return liveMacroPolicyTables.value;
    return generatedMacroBackgroundPolicyTables;
});

function applyMacroBackground(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const children = node.children.length ? applyMacroBackground(node.children) : [];
        if (node.id !== 'macro-background') return { ...node, children };

        return {
            ...node,
            paragraphs: macroBackgroundParagraphs.value,
            policyTables: macroBackgroundPolicyTables.value,
            children
        };
    });
}

const surveyPurposeDisplayParagraphs = computed(() => {
    if (surveyPurposeLoading.value) return ['正在生成调研目的，请稍候。'];
    if (surveyPurposeParagraphs.value.length) return surveyPurposeParagraphs.value;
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

function applyJobGroupTable(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const children = node.children.length ? applyJobGroupTable(node.children) : [];
        if (node.id !== 'job-group') return { ...node, children };

        return {
            ...node,
            jobGroupRows: jobGroupTableRows,
            children
        };
    });
}

function applySchoolMajorMapTopic(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const children = node.children.length ? applySchoolMajorMapTopic(node.children) : [];
        if (node.id !== 'national-level') return { ...node, children };
        if (children.some(child => child.id === 'national-school-major-map')) return { ...node, paragraphs: [], children };
        return {
            ...node,
            paragraphs: [],
            children: [
                { id: 'national-school-major-map', title: '1.全国院校专业建设分布', level: 3, paragraphs: [placeholder], children: [] },
                ...children
            ]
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
                        paragraphs: [nationalLowAltitudeFeature],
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
                        sampleProvinceChart: true,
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
                    {
                        id: 'industry-chain-analysis',
                        title: '4.产业链分析',
                        level: 3,
                        paragraphs: [
                            '从产业链环节来看，无人机产业链上游为无人机设计研发及关键原材料的生产，其中关键原材料包括金属材料和复合材料两大类。中游无人机整机制造包括飞行系统、地面系统、任务载荷系统三个方面，是无人机制造的核心部分，其中飞行系统包含动力系统、导航系统、飞控系统、通信系统和机体制造等，是无人机完成起飞、空中飞行、执行任务和返场回收等整个飞行过程的核心系统。下游应用场景主要包括军用侦察、军用攻击、航空拍摄、灯光表演、农林植保、灾难救援、物流运输、电力巡检等领域。'
                        ],
                        children: []
                    },
                    {
                        id: 'key-enterprise-analysis',
                        title: '5.重点企业分析',
                        level: 3,
                        paragraphs: [placeholder],
                        children: [
                            {
                                id: 'dji',
                                title: '（1）大疆创新',
                                level: 4,
                                paragraphs: [
                                    '深圳市大疆创新科技有限公司（DJI）成立于2006年，总部位于深圳。经过十余年发展，它已从最初的无人机系统拓展出多元化产品体系，在无人机、手持影像系统等领域成为全球领先的品牌，其产品和服务遍布全球100多个国家与地区。大疆创新是消费级无人机市场的绝对领导者，国内消费级市场占比超过90%，全球市场份额长期维持在70%—85%之间。在工业级领域，大疆同样表现强势，农业、测绘、安防等领域的市场占有率超过50%。'
                                ],
                                children: []
                            },
                            {
                                id: 'jouav',
                                title: '（2）成都纵横',
                                level: 4,
                                paragraphs: [
                                    '成都纵横自动化技术股份有限公司（Chengdu JOUAV Automation Tech Co., Ltd.，简称JOUAV/纵横股份）成立于2010年，总部位于成都，2021年登陆上交所科创板。公司长期聚焦工业无人机，形成垂直起降固定翼、多旋翼、大型固定翼、无人值守系统、纵横云平台和行业解决方案等产品体系，主攻测绘地理信息、巡检、安防监控、应急、防务、智慧城市、智慧交通、智慧农业等场景。2024年年报称，公司是国内工业无人机领域规模领先、最具市场竞争力的企业之一，并连续两年被德国Drone Industry Insights评为全球民用无人机制造商前五名；同年公司实现营业收入4.742亿元，其中无人机系统收入3.601亿元，销售电动垂直起降固定翼无人机207套、油电混动垂直起降固定翼无人机93套，已为国内上千家用户单位提供产品及服务，并联合伙伴拓展国内外市场。'
                                ],
                                children: []
                            },
                            {
                                id: 'ehang',
                                title: '（3）亿航',
                                level: 4,
                                paragraphs: [
                                    '亿航智能（EHang Holdings Limited，股票代码NASDAQ: EH）成立于2014年，总部位于广州，是面向先进空中交通/城市空中交通的无人驾驶航空器企业。公司从自动驾驶飞行器研发起步，逐步形成载人eVTOL、空中交通运营、物流、智慧城市管理、空中媒体等解决方案，旗舰产品EH216-S为双座无人驾驶载人eVTOL。亿航在eVTOL商业化上具有较强先发优势：其2024年Form 20-F披露，EH216-S于2023年取得中国民航局颁发的全球首个载人无人驾驶eVTOL型号合格证，2024年取得生产许可证；截至2024年12月31日，EH216系列累计交付453架，2024年交付216架，全年收入4.56152亿元，其中空中交通解决方案收入4.43320亿元、占97.2%。截至2025年3月31日，其载人无人驾驶eVTOL已在亚洲、欧洲、美洲19个国家累计完成超过66000次安全试飞或演示飞行。'
                                ],
                                children: []
                            },
                            {
                                id: 'xag',
                                title: '（4）极飞',
                                level: 4,
                                paragraphs: [
                                    '广州极飞科技股份有限公司（XAG，前身为XAircraft团队）创立于2007年，总部位于广州，是以农业机器人和智慧农业解决方案为核心的无人机企业。公司早期从民用多旋翼飞行平台起步，2013—2014年开始聚焦植保无人飞机，随后从农业无人机扩展为农业无人机、遥感/巡田无人机、农业无人车、农机自驾仪、农场物联网和智慧农业管理系统等产品矩阵。极飞官网显示，其产品已进入超过60个国家和地区，并于2023—2024年获工信部"全国制造业单项冠军企业"称号、入选联合国"十大数字农业应用案例"。公开招股问询回复援引Frost & Sullivan数据称，2020年我国农业无人机企业市场规模约12.77亿元，大疆与极飞合计占比92.41%，其中极飞占37.59%，市场排名第二；同一材料披露，按全国作业量测算农业无人机理论市场空间为128.43万台，2020年保有量约10万台、渗透率约7.79%。'
                                ],
                                children: []
                            }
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
                    { id: 'job-group', title: '1.面向岗位群', level: 3, paragraphs: [placeholder], jobGroupRows: jobGroupTableRows, children: [] },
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
            {
                id: 'national-level',
                title: '（一）全国层面',
                level: 2,
                paragraphs: [],
                children: [{ id: 'national-school-major-map', title: '1.全国院校专业建设分布', level: 3, paragraphs: [placeholder], children: [] }]
            },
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

const reportSections = computed<ReportNode[]>(() => {
    const baseSections = generatedReportSections.length ? generatedReportSections : fallbackReportSections.value;
    return applyApplicationFields(applySchoolMajorMapTopic(applyJobGroupTable(applySurveyPurpose(applyMacroBackground(baseSections)))));
});

const fallbackBasicInfoItems = [
    { label: '报告类型', value: '人才需求调研报告' },
    { label: '专业方向', value: '无人机应用技术' },
    { label: '生成状态', value: '生成完成' },
    { label: '目录章节', value: '5 个一级章节 / 68 个小节' },
    { label: '报告用途', value: '专业建设与人才培养方案优化' }
];

const basicInfoItems = generatedBasicInfoItems.length ? generatedBasicInfoItems : fallbackBasicInfoItems;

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
    const cleaned = String(title || '')
        .trim()
        .replace(/^《+|》+$/g, '')
        .replace(/《+/g, '〈')
        .replace(/》+/g, '〉');
    return cleaned ? `《${cleaned}》` : '';
}

function trimSentencePeriod(text: string) {
    return String(text || '').trim().replace(/[。；;，,\s]+$/u, '');
}

function normalizePolicyNarrativeBody(content: string) {
    let body = trimSentencePeriod(formatPolicyContent(content).body);
    if (!body) return '';
    body = body
        .replace(/^(通知|文件|报告|文章|《[^》]+》)?\s*(印发|发布|发文)\s*/u, '')
        .replace(/^指出(通知|文件|报告|文章)?\s*(印发|发布|发文)\s*/u, '指出');
    if (/^(指出|提出|明确|强调|要求|部署|聚焦|围绕)/u.test(body)) return body;
    return `提出${body}`;
}

function buildPolicyNarrativeParts(row: PolicyRow) {
    const date = normalizePolicyDate(row.publishDate);
    const title = normalizePolicyTitle(row.title);
    const body = normalizePolicyNarrativeBody(row.content);
    if (!date && !body) return { prefix: title, suffix: '' };
    if (!date) return { prefix: title, suffix: `${body}。` };
    if (!body) return { prefix: `${date}，${title}`, suffix: '。' };
    return { prefix: `${date}，${title}`, suffix: `${body}。` };
}

function formatPolicyNarrativePrefix(row: PolicyRow) {
    return buildPolicyNarrativeParts(row).prefix;
}

function formatPolicyNarrativeSuffix(row: PolicyRow) {
    return buildPolicyNarrativeParts(row).suffix;
}

function buildPolicySummary(title: string) {
    if (title.includes('职业教育')) {
        return '综上可知，国家持续深化职业教育体系改革，以专业调整、课程建设、产教融合和实训基地建设为重要抓手，不断完善顶层设计与实施路径，为无人机应用技术专业高质量发展营造了良好的政策环境。';
    }
    return '综上可知，国家围绕低空经济、通用航空、无人机安全监管和标准体系持续完善政策供给，为无人机应用技术专业对接产业链、岗位链和技术链提供了明确的发展方向。';
}

function cleanRegionLabel(name: string) {
    return String(name || '')
        .trim()
        .replace(/省|市|自治区|特别行政区/g, '')
        .replace(/(区|县)$/u, '');
}

function provinceLabelOffset(name: string) {
    const offsets: Record<string, { x: number; y: number }> = {
        河北省: { x: -12, y: 12 },
        广东省: { x: -8, y: -12 },
        香港特别行政区: { x: 18, y: 0 },
        澳门特别行政区: { x: -16, y: 12 }
    };
    return offsets[name] || { x: 0, y: 0 };
}

function forEachLngLatInCoords(coords: unknown, visit: (lng: number, lat: number) => void) {
    if (!Array.isArray(coords)) return;
    if (coords.length >= 2 && typeof coords[0] === 'number' && typeof coords[1] === 'number') {
        visit(coords[0], coords[1]);
        return;
    }
    coords.forEach(item => forEachLngLatInCoords(item, visit));
}

function geometryLngLatBounds(geometry?: GeoGeometry): GeoBounds | null {
    if (!geometry) return null;
    let minLng = Infinity;
    let maxLng = -Infinity;
    let minLat = Infinity;
    let maxLat = -Infinity;
    let any = false;

    forEachLngLatInCoords(geometry.coordinates, (lng, lat) => {
        if (!Number.isFinite(lng) || !Number.isFinite(lat)) return;
        any = true;
        minLng = Math.min(minLng, lng);
        maxLng = Math.max(maxLng, lng);
        minLat = Math.min(minLat, lat);
        maxLat = Math.max(maxLat, lat);
    });

    if (!any) return null;
    return { minLng, maxLng, minLat, maxLat };
}

function mergeBounds(a: GeoBounds, b: GeoBounds): GeoBounds {
    return {
        minLng: Math.min(a.minLng, b.minLng),
        maxLng: Math.max(a.maxLng, b.maxLng),
        minLat: Math.min(a.minLat, b.minLat),
        maxLat: Math.max(a.maxLat, b.maxLat)
    };
}

function featureCollectionBounds(collection: GeoCollection | null) {
    const features = Array.isArray(collection?.features) ? collection.features : [];
    let bounds: GeoBounds | null = null;
    features.forEach(feature => {
        const featureBounds = geometryLngLatBounds(feature.geometry);
        if (!featureBounds) return;
        bounds = bounds ? mergeBounds(bounds, featureBounds) : featureBounds;
    });
    return bounds;
}

function normalizeChinaDisplayBounds(bounds: GeoBounds): GeoBounds {
    const lngSpan = bounds.maxLng - bounds.minLng;
    const latSpan = bounds.maxLat - bounds.minLat;
    if (lngSpan > 50 && latSpan > 40 && bounds.minLat < 18) {
        return {
            ...bounds,
            minLat: 20
        };
    }
    return bounds;
}

function makeBoundedProject(bounds: GeoBounds, padRatio = 0.018): Projector {
    const spanLng = Math.max(bounds.maxLng - bounds.minLng, 1e-6);
    const spanLat = Math.max(bounds.maxLat - bounds.minLat, 1e-6);
    const innerW = (1 - 2 * padRatio) * regionalMapViewBoxWidth;
    const innerH = (1 - 2 * padRatio) * regionalMapViewBoxHeight;
    const scale = Math.min(innerW / spanLng, innerH / spanLat);
    const mapW = spanLng * scale;
    const mapH = spanLat * scale;
    const offsetX = (regionalMapViewBoxWidth - mapW) / 2;
    const offsetY = (regionalMapViewBoxHeight - mapH) / 2;

    return (lng, lat) => {
        const x = offsetX + (lng - bounds.minLng) * scale;
        const y = offsetY + (bounds.maxLat - lat) * scale;
        return [x, y];
    };
}

function isLngLatRing(value: unknown): value is number[][] {
    return Array.isArray(value) && value.every(point => Array.isArray(point) && typeof point[0] === 'number' && typeof point[1] === 'number');
}

function ringToPathProjected(ring: number[][], project: Projector) {
    if (!ring.length) return '';
    const [x0, y0] = project(ring[0][0], ring[0][1]);
    let d = `M ${x0.toFixed(2)} ${y0.toFixed(2)}`;
    for (let i = 1; i < ring.length; i++) {
        const [x, y] = project(ring[i][0], ring[i][1]);
        d += ` L ${x.toFixed(2)} ${y.toFixed(2)}`;
    }
    return `${d} Z`;
}

function polygonToPathProjected(coords: unknown, project: Projector) {
    if (!Array.isArray(coords)) return '';
    return coords.map(ring => (isLngLatRing(ring) ? ringToPathProjected(ring, project) : '')).join(' ');
}

function geometryToPathProjected(geometry: GeoGeometry | undefined, project: Projector) {
    if (!geometry) return '';
    const { type, coordinates } = geometry;
    if (type === 'Polygon') return polygonToPathProjected(coordinates, project);
    if (type === 'MultiPolygon' && Array.isArray(coordinates)) {
        return coordinates.map(poly => polygonToPathProjected(poly, project)).join(' ');
    }
    return '';
}

function geometryLabelPointProjected(geometry: GeoGeometry | undefined, project: Projector) {
    const bounds = geometryLngLatBounds(geometry);
    if (!bounds) return null;
    const [x, y] = project((bounds.minLng + bounds.maxLng) / 2, (bounds.minLat + bounds.maxLat) / 2);
    return { x, y };
}

function ensureRegionalMapTooltip() {
    if (regionalMapTooltipEl) return regionalMapTooltipEl;
    const el = document.createElement('div');
    el.className = 'regional-map-tooltip';
    document.body.appendChild(el);
    regionalMapTooltipEl = el;
    return el;
}

function clearRegionalMapTooltipExpandTimer() {
    if (regionalMapTooltipExpandTimer !== null) {
        window.clearTimeout(regionalMapTooltipExpandTimer);
        regionalMapTooltipExpandTimer = null;
    }
}

function positionRegionalMapTooltip(clientX: number, clientY: number, lockAnchor = false) {
    const el = regionalMapTooltipEl;
    if (!el) return;
    if (lockAnchor && regionalMapTooltipAnchor) {
        el.style.left = `${regionalMapTooltipAnchor.x}px`;
        el.style.top = `${regionalMapTooltipAnchor.y}px`;
        return;
    }
    const pad = 12;
    const width = el.offsetWidth || 380;
    const height = el.offsetHeight || 160;
    let x = clientX + pad;
    let y = clientY + pad;
    if (x + width > window.innerWidth - 8) x = window.innerWidth - width - 8;
    if (y + height > window.innerHeight - 8) y = window.innerHeight - height - 8;
    regionalMapTooltipAnchor = { x: Math.max(8, x), y: Math.max(8, y) };
    el.style.left = `${regionalMapTooltipAnchor.x}px`;
    el.style.top = `${regionalMapTooltipAnchor.y}px`;
}

function showRegionalMapTooltip(html: string, clientX: number, clientY: number, expandedHtml = '', showProgress = false) {
    const isNewTooltip = regionalMapLastTooltipHtml !== html || regionalMapExpandedTooltipHtml !== expandedHtml;
    regionalMapLastTooltipHtml = html;
    regionalMapExpandedTooltipHtml = expandedHtml;
    const el = ensureRegionalMapTooltip();
    if (isNewTooltip) {
        clearRegionalMapTooltipExpandTimer();
        regionalMapTooltipAnchor = null;
        el.classList.remove('is-expanded', 'is-loading');
        el.innerHTML = html;
        if (showProgress) el.classList.add('is-loading');
        if (expandedHtml) {
            regionalMapTooltipExpandTimer = window.setTimeout(() => {
                if (!regionalMapTooltipEl || regionalMapExpandedTooltipHtml !== expandedHtml) return;
                regionalMapTooltipEl.innerHTML = expandedHtml;
                regionalMapTooltipEl.classList.remove('is-loading');
                regionalMapTooltipEl.classList.add('is-expanded');
                positionRegionalMapTooltip(clientX, clientY, true);
            }, 2000);
        }
    }
    el.style.display = 'block';
    positionRegionalMapTooltip(clientX, clientY);
}

function escapeTooltipText(text: string) {
    return String(text || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function truncateTooltipText(text: string, maxLength = 260) {
    const normalized = String(text || '').replace(/\s+/g, ' ').trim();
    if (normalized.length <= maxLength) return normalized;
    return `${normalized.slice(0, maxLength)}...`;
}

function buildRegionalMapTooltip(title: string, content: string) {
    return `<div class="regional-map-tooltip-title">${escapeTooltipText(title)}</div><div>${escapeTooltipText(truncateTooltipText(content))}</div>`;
}

function buildExpandedRegionalMapTooltip(title: string, content: string) {
    return `<div class="regional-map-tooltip-title">${escapeTooltipText(title)}</div><div class="regional-map-tooltip-full">${escapeTooltipText(String(content || '').trim())}</div>`;
}

function buildRegionalIndustryTooltip(provinceName: string, data?: RegionalIndustryProvince) {
    if (!data) {
        return `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div><div>暂无该地区企业样本数据。</div>`;
    }
    const topTypes = data.enterpriseTypes
        .filter(item => item.count > 0)
        .sort((a, b) => b.count - a.count)
        .slice(0, 8)
        .map(
            item =>
                `<div class="regional-industry-tooltip-row"><span><i style="background:${escapeTooltipText(item.color)}"></i>${escapeTooltipText(item.category)}</span><strong>${item.count.toLocaleString('zh-CN')}家</strong><em>${item.percent.toFixed(2)}%</em></div>`
        )
        .join('');
    return [
        `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div>`,
        `<div class="regional-industry-tooltip-total">样本企业 <strong>${data.count.toLocaleString('zh-CN')}</strong> 家，占全国样本 ${data.percent.toFixed(2)}%；产业标签按本地企业命中数量由高到低排列。</div>`,
        `<div class="regional-industry-tooltip-list">${topTypes || '<div class="regional-industry-tooltip-empty">暂无强相关产业标签命中。</div>'}</div>`
    ].join('');
}

function hideRegionalMapTooltip() {
    clearRegionalMapTooltipExpandTimer();
    regionalMapExpandedTooltipHtml = '';
    regionalMapTooltipAnchor = null;
    if (regionalMapTooltipEl) {
        regionalMapTooltipEl.classList.remove('is-expanded', 'is-loading');
        regionalMapTooltipEl.style.display = 'none';
    }
}

function resetRegionalMapHoverPath() {
    if (!regionalMapActiveHoverPath) return;
    regionalMapActiveHoverPath.setAttribute('stroke', regionalMapActiveHoverPath.dataset.defaultStroke || 'rgba(129, 140, 248, 0.45)');
    regionalMapActiveHoverPath.setAttribute('stroke-width', regionalMapActiveHoverPath.dataset.defaultStrokeWidth || '1.05');
    regionalMapActiveHoverPath = null;
}

function disposeRegionalMapInteractions() {
    regionalMapLastTooltipHtml = '';
    resetRegionalMapHoverPath();
    hideRegionalMapTooltip();
    regionalMapTooltipEl?.remove();
    regionalMapTooltipEl = null;
    if (regionalMapTooltipMoveHandler) {
        window.removeEventListener('mousemove', regionalMapTooltipMoveHandler);
        regionalMapTooltipMoveHandler = null;
    }
}

function appendSvgStop(parent: SVGElement, offset: string, color: string) {
    const stop = document.createElementNS('http://www.w3.org/2000/svg', 'stop');
    stop.setAttribute('offset', offset);
    stop.setAttribute('stop-color', color);
    parent.appendChild(stop);
}

function appendSvgRect(parent: SVGElement, attrs: Record<string, string>) {
    const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    Object.entries(attrs).forEach(([key, value]) => rect.setAttribute(key, value));
    parent.appendChild(rect);
}

function provinceDataKey(name: string) {
    return String(name || '').replace(/省|市|自治区|特别行政区|壮族|回族|维吾尔/g, '');
}

function isProvinceInScopes(provinceName: string, scopes: string[]): boolean {
    if (scopes.includes('全国')) return true;
    const key = provinceDataKey(provinceName);
    return scopes.some(scope => provinceDataKey(scope) === key);
}

function buildRegionalIndustryProvinceMap() {
    const map = new Map<string, RegionalIndustryProvince>();
    const provinces =
        regionalIndustryMapData.value?.provinces ||
        provinceEnterpriseCounts.value.map(item => ({
            province: item.province,
            count: item.count,
            percent: provinceEnterpriseTotalCount.value ? Number(((item.count * 100) / provinceEnterpriseTotalCount.value).toFixed(2)) : 0,
            enterpriseTypes: []
        }));
    provinces.forEach(item => {
        item.enterpriseTypes = [...(item.enterpriseTypes || [])].sort((a, b) => b.count - a.count);
        map.set(item.province, item);
        map.set(provinceDataKey(item.province), item);
    });
    return map;
}

function regionalIndustryFill(count: number, maxCount: number) {
    if (!count || !maxCount) return 'rgba(226, 232, 240, 0.72)';
    const ratio = Math.max(0.12, Math.min(1, count / maxCount));
    const lightness = Math.round(74 - ratio * 30);
    return `hsl(214 64% ${lightness}%)`;
}

function renderRegionalIndustryMap(container: HTMLElement, provinceGeo: GeoCollection | null) {
    disposeRegionalMapInteractions();
    container.innerHTML = '';
    const provinceFeatures = Array.isArray(provinceGeo?.features) ? provinceGeo.features.filter(feature => feature.geometry?.type) : [];
    const bounds = featureCollectionBounds(provinceGeo);
    if (!provinceFeatures.length || !bounds) {
        container.innerHTML = '<p class="regional-map-message">无法加载全国省级地图数据。</p>';
        return;
    }

    const normalizedBounds = normalizeChinaDisplayBounds(bounds);
    const baseProject = makeBoundedProject(normalizedBounds, 0.01);
    const project: Projector = (lng, lat) => {
        const [x, y] = baseProject(lng, lat);
        return [x, regionalMapViewBoxHeight / 2 + (y - regionalMapViewBoxHeight / 2) * regionalMapVerticalStretch];
    };
    const provinceDataMap = buildRegionalIndustryProvinceMap();
    const mapValues = Array.from(provinceDataMap.values());
    const maxCount = Math.max(...mapValues.map(item => item.count), 1);
    const svgNs = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNs, 'svg');
    svg.setAttribute('viewBox', `0 0 ${regionalMapViewBoxWidth} ${regionalMapViewBoxHeight}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', '区域低空经济产业发展规模与布局地图');
    svg.style.display = 'block';
    svg.style.height = 'auto';
    svg.style.overflow = 'hidden';
    appendSvgRect(svg, { x: '0', y: '0', width: String(regionalMapViewBoxWidth), height: String(regionalMapViewBoxHeight), fill: 'transparent' });

    const hint = document.createElementNS(svgNs, 'text');
    hint.setAttribute('x', '14');
    hint.setAttribute('y', '26');
    hint.setAttribute('fill', 'rgba(15, 23, 42, 0.72)');
    hint.setAttribute('font-size', '12');
    hint.setAttribute('font-weight', '800');
    hint.style.paintOrder = 'stroke';
    hint.style.stroke = 'rgba(255,255,255,0.94)';
    hint.style.strokeWidth = '3px';
    hint.textContent = '鼠标悬浮 查看地区企业类型构成';
    svg.appendChild(hint);

    const layer = document.createElementNS(svgNs, 'g');
    const labelLayer = document.createElementNS(svgNs, 'g');
    labelLayer.setAttribute('pointer-events', 'none');
    svg.appendChild(layer);
    svg.appendChild(labelLayer);

    provinceFeatures.forEach(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!provinceName || !pathData) return;
        const data = provinceDataMap.get(provinceName) || provinceDataMap.get(provinceDataKey(provinceName));
        const highlightedByDownload = isProvinceInScopes(provinceName, savedEnterpriseTypeDownloadScopes.value);
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', regionalIndustryFill(data?.count || 0, maxCount));
        path.setAttribute('stroke', highlightedByDownload ? '#f97316' : 'rgba(255, 255, 255, 0.92)');
        path.setAttribute('stroke-width', highlightedByDownload ? '2.8' : '0.9');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.dataset.defaultStroke = highlightedByDownload ? '#f97316' : 'rgba(255, 255, 255, 0.92)';
        path.dataset.defaultStrokeWidth = highlightedByDownload ? '2.8' : '0.9';
        path.style.cursor = 'pointer';
        path.addEventListener('mouseenter', event => {
            if (regionalMapActiveHoverPath && regionalMapActiveHoverPath !== path) resetRegionalMapHoverPath();
            layer.appendChild(path);
            path.setAttribute('stroke', highlightedByDownload ? '#ea580c' : '#0f172a');
            path.setAttribute('stroke-width', highlightedByDownload ? '3.2' : '1.8');
            regionalMapActiveHoverPath = path;
            showRegionalMapTooltip(buildRegionalIndustryTooltip(provinceName, data), event.clientX, event.clientY);
        });
        path.addEventListener('mouseleave', () => {
            if (regionalMapActiveHoverPath === path) resetRegionalMapHoverPath();
            hideRegionalMapTooltip();
        });
        path.addEventListener('mousemove', event => {
            if (regionalMapTooltipEl && regionalMapTooltipEl.style.display === 'block' && regionalMapLastTooltipHtml) {
                positionRegionalMapTooltip(event.clientX, event.clientY);
            }
        });
        layer.appendChild(path);
        if (highlightedByDownload) layer.appendChild(path);

        const labelPoint = geometryLabelPointProjected(feature.geometry, project);
        if (!labelPoint) return;
        const labelOffset = provinceLabelOffset(provinceName);
        const label = document.createElementNS(svgNs, 'text');
        label.setAttribute('x', String(labelPoint.x + labelOffset.x));
        label.setAttribute('y', String(labelPoint.y + labelOffset.y));
        label.setAttribute('fill', 'rgba(15, 23, 42, 0.78)');
        label.setAttribute('font-size', '7.4');
        label.setAttribute('font-weight', '800');
        label.setAttribute('text-anchor', 'middle');
        label.setAttribute('dominant-baseline', 'middle');
        label.style.paintOrder = 'stroke';
        label.style.stroke = 'rgba(255, 255, 255, 0.9)';
        label.style.strokeWidth = '2px';
        label.textContent = cleanRegionLabel(provinceName);
        labelLayer.appendChild(label);
    });

    svg.addEventListener('mouseleave', () => {
        resetRegionalMapHoverPath();
        hideRegionalMapTooltip();
    });
    container.appendChild(svg);
}

function buildTalentDemandTooltip(provinceName: string, data?: TalentDemandMapProvince) {
    if (!data) {
        return `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div><div>暂无该地区岗位需求数据。</div>`;
    }
    const topTitles = data.topTitles
        .filter(item => item.count > 0)
        .slice(0, 8)
        .map(
            item =>
                `<div class="regional-industry-tooltip-row"><span>${escapeTooltipText(item.title)}</span><strong>${item.count.toLocaleString('zh-CN')}个</strong><em>${item.percent.toFixed(2)}%</em></div>`
        )
        .join('');
    return [
        `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div>`,
        `<div class="regional-industry-tooltip-total">岗位 <strong>${data.count.toLocaleString('zh-CN')}</strong> 个，占全国 ${data.percent.toFixed(2)}%；职位按招聘岗位数量由高到低排列。</div>`,
        `<div class="regional-industry-tooltip-list">${topTitles || '<div class="regional-industry-tooltip-empty">暂无职位数据。</div>'}</div>`
    ].join('');
}

function buildTalentDemandProvinceMap() {
    const map = new Map<string, TalentDemandMapProvince>();
    const provinces = talentDemandMapData.value?.provinces || [];
    provinces.forEach(item => {
        const normalized: TalentDemandMapProvince = {
            ...item,
            topTitles: [...(item.topTitles || [])].sort((a, b) => b.count - a.count)
        };
        map.set(item.province, normalized);
        map.set(provinceDataKey(item.province), normalized);
    });
    return map;
}

function normalizeSchoolMajorMap(payload: SchoolMajorMapResponse): SchoolMajorMapData {
    const provinces = Array.isArray(payload.provinces) ? payload.provinces : [];
    const normalizedProvinces = provinces
        .map(item => {
            const province = String(item.province || '').trim();
            const breakdown = SCHOOL_MAJOR_TYPES.reduce((record, type) => {
                record[type] = Math.max(0, Number(item.breakdown?.[type]) || 0);
                return record;
            }, {} as Record<SchoolMajorType, number>);
            const total = Math.max(0, Number(item.total) || SCHOOL_MAJOR_TYPES.reduce((sum, type) => sum + breakdown[type], 0));
            return province ? { province, total, breakdown } : null;
        })
        .filter((item): item is SchoolMajorProvince => Boolean(item));
    const normalizedMajors = (Array.isArray(payload.majors) ? payload.majors : [])
        .map(item => ({
            id: Math.max(0, Number(item.id) || 0),
            title: String(item.title || '').trim(),
            schoolCount: Math.max(0, Number(item.school_count ?? item.schoolCount) || 0),
            level: String(item.level || '').trim()
        }))
        .filter((item): item is SchoolMajorOption => Boolean(item.title));
    const majors = normalizedMajors.length ? normalizedMajors : fallbackSchoolMajorMajors;
    const filter = payload.filter
        ? {
            majorId: Math.max(0, Number(payload.filter.major_id) || 0),
            majorTitle: String(payload.filter.major_title || '').trim()
        }
        : null;
    return {
        updatedAt: payload.updated_at || '',
        filter,
        provinces: normalizedProvinces,
        nationalTotal: Math.max(0, Number(payload.national_total) || normalizedProvinces.reduce((sum, item) => sum + item.total, 0)),
        unclassifiedCount: Math.max(0, Number(payload.unclassified_count) || 0),
        majors
    };
}

function mergeSchoolMajorMaps(maps: SchoolMajorMapData[], majors: SchoolMajorOption[], title: string): SchoolMajorMapData {
    const provinceMap = new Map<string, SchoolMajorProvince>();
    maps.forEach(mapData => {
        mapData.provinces.forEach(item => {
            const current = provinceMap.get(item.province) || {
                province: item.province,
                total: 0,
                breakdown: { 中等职业学校: 0, 高职专科: 0, 职业本科: 0, 普通本科: 0 }
            };
            current.total += item.total;
            SCHOOL_MAJOR_TYPES.forEach(type => {
                current.breakdown[type] += item.breakdown[type] || 0;
            });
            provinceMap.set(item.province, current);
        });
    });
    const provinces = Array.from(provinceMap.values()).sort((a, b) => b.total - a.total || a.province.localeCompare(b.province, 'zh-CN'));
    return {
        updatedAt: new Date().toISOString(),
        filter: { majorId: 0, majorTitle: title },
        provinces,
        nationalTotal: provinces.reduce((sum, item) => sum + item.total, 0),
        unclassifiedCount: maps.reduce((sum, item) => sum + item.unclassifiedCount, 0),
        majors
    };
}

function findTalentRankItemByTitle(items: TalentDemandRankItem[], title: string) {
    const exact = items.find(item => item.title === title);
    if (exact) return exact;
    const normalizedTitle = normalizeJobTitle(title);
    if (!normalizedTitle) return undefined;
    return items.find(item => {
        const normalizedItemTitle = normalizeJobTitle(item.title);
        return normalizedTitle === normalizedItemTitle
            || normalizedTitle.includes(normalizedItemTitle)
            || normalizedItemTitle.includes(normalizedTitle);
    });
}

function findTalentOtherTitleByTitle(items: TalentDemandOtherTitle[], title: string) {
    const exact = items.find(item => item.title === title);
    if (exact) return exact;
    const normalizedTitle = normalizeJobTitle(title);
    if (!normalizedTitle) return undefined;
    return items.find(item => {
        const normalizedItemTitle = normalizeJobTitle(item.title);
        return normalizedTitle === normalizedItemTitle
            || normalizedTitle.includes(normalizedItemTitle)
            || normalizedItemTitle.includes(normalizedTitle);
    });
}

function buildSchoolMajorProvinceMap() {
    const map = new Map<string, SchoolMajorProvince>();
    schoolMajorMapViewData.value.provinces.forEach(item => {
        map.set(item.province, item);
        map.set(provinceDataKey(item.province), item);
    });
    return map;
}

function schoolMajorMapFill(total: number, maxTotal: number) {
    if (!total || !maxTotal) return '#e5e7eb';
    const ratio = Math.max(0.08, Math.min(1, total / maxTotal));
    if (ratio >= 0.78) return '#b91c1c';
    if (ratio >= 0.58) return '#dc2626';
    if (ratio >= 0.38) return '#f87171';
    if (ratio >= 0.2) return '#fca5a5';
    return '#dbeafe';
}

function buildSchoolMajorTooltip(provinceName: string, data?: SchoolMajorProvince) {
    if (!data || data.total <= 0) {
        return `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div><div>暂无数据</div>`;
    }
    const rows = SCHOOL_MAJOR_TYPES.map(
        type =>
            `<div class="regional-industry-tooltip-row"><span>${escapeTooltipText(type)}</span><strong>${data.breakdown[type].toLocaleString('zh-CN')}所</strong></div>`
    ).join('');
    return [
        `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div>`,
        `<div class="regional-industry-tooltip-total">总数 <strong>${data.total.toLocaleString('zh-CN')}</strong> 所</div>`,
        `<div class="regional-industry-tooltip-list">${rows}</div>`
    ].join('');
}

function renderTalentDemandMap(container: HTMLElement, provinceGeo: GeoCollection | null) {
    disposeRegionalMapInteractions();
    container.innerHTML = '';
    const provinceFeatures = Array.isArray(provinceGeo?.features) ? provinceGeo.features.filter(feature => feature.geometry?.type) : [];
    const bounds = featureCollectionBounds(provinceGeo);
    if (!provinceFeatures.length || !bounds) {
        container.innerHTML = '<p class="regional-map-message">无法加载全国省级地图数据。</p>';
        return;
    }

    const normalizedBounds = normalizeChinaDisplayBounds(bounds);
    const baseProject = makeBoundedProject(normalizedBounds, 0.01);
    const project: Projector = (lng, lat) => {
        const [x, y] = baseProject(lng, lat);
        return [x, regionalMapViewBoxHeight / 2 + (y - regionalMapViewBoxHeight / 2) * regionalMapVerticalStretch];
    };
    const provinceDataMap = buildTalentDemandProvinceMap();
    const mapValues = Array.from(new Set(provinceDataMap.values()));
    const maxCount = Math.max(...mapValues.map(item => item.count), 1);
    const svgNs = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNs, 'svg');
    svg.setAttribute('viewBox', `0 0 ${regionalMapViewBoxWidth} ${regionalMapViewBoxHeight}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', '全国无人机产业岗位需求总量地图');
    svg.style.display = 'block';
    svg.style.height = 'auto';
    svg.style.overflow = 'hidden';
    appendSvgRect(svg, { x: '0', y: '0', width: String(regionalMapViewBoxWidth), height: String(regionalMapViewBoxHeight), fill: 'transparent' });

    const hint = document.createElementNS(svgNs, 'text');
    hint.setAttribute('x', '14');
    hint.setAttribute('y', '26');
    hint.setAttribute('fill', 'rgba(15, 23, 42, 0.72)');
    hint.setAttribute('font-size', '12');
    hint.setAttribute('font-weight', '800');
    hint.style.paintOrder = 'stroke';
    hint.style.stroke = 'rgba(255,255,255,0.94)';
    hint.style.strokeWidth = '3px';
    hint.textContent = '鼠标悬浮 查看该省高频招聘职位';
    svg.appendChild(hint);

    const layer = document.createElementNS(svgNs, 'g');
    const labelLayer = document.createElementNS(svgNs, 'g');
    labelLayer.setAttribute('pointer-events', 'none');
    svg.appendChild(layer);
    svg.appendChild(labelLayer);

    provinceFeatures.forEach(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!provinceName || !pathData) return;
        const data = provinceDataMap.get(provinceName) || provinceDataMap.get(provinceDataKey(provinceName));
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', regionalIndustryFill(data?.count || 0, maxCount));
        path.setAttribute('stroke', 'rgba(255, 255, 255, 0.92)');
        path.setAttribute('stroke-width', '0.9');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.dataset.defaultStroke = 'rgba(255, 255, 255, 0.92)';
        path.dataset.defaultStrokeWidth = '0.9';
        path.style.cursor = 'pointer';
        path.addEventListener('mouseenter', event => {
            if (regionalMapActiveHoverPath && regionalMapActiveHoverPath !== path) resetRegionalMapHoverPath();
            layer.appendChild(path);
            path.setAttribute('stroke', '#0f172a');
            path.setAttribute('stroke-width', '1.8');
            regionalMapActiveHoverPath = path;
            showRegionalMapTooltip(buildTalentDemandTooltip(provinceName, data), event.clientX, event.clientY);
        });
        path.addEventListener('mouseleave', () => {
            if (regionalMapActiveHoverPath === path) resetRegionalMapHoverPath();
            hideRegionalMapTooltip();
        });
        path.addEventListener('mousemove', event => {
            if (regionalMapTooltipEl && regionalMapTooltipEl.style.display === 'block' && regionalMapLastTooltipHtml) {
                positionRegionalMapTooltip(event.clientX, event.clientY);
            }
        });
        layer.appendChild(path);

        const labelPoint = geometryLabelPointProjected(feature.geometry, project);
        if (!labelPoint) return;
        const labelOffset = provinceLabelOffset(provinceName);
        const label = document.createElementNS(svgNs, 'text');
        label.setAttribute('x', String(labelPoint.x + labelOffset.x));
        label.setAttribute('y', String(labelPoint.y + labelOffset.y));
        label.setAttribute('fill', 'rgba(15, 23, 42, 0.78)');
        label.setAttribute('font-size', '7.4');
        label.setAttribute('font-weight', '800');
        label.setAttribute('text-anchor', 'middle');
        label.setAttribute('dominant-baseline', 'middle');
        label.style.paintOrder = 'stroke';
        label.style.stroke = 'rgba(255, 255, 255, 0.9)';
        label.style.strokeWidth = '2px';
        label.textContent = cleanRegionLabel(provinceName);
        labelLayer.appendChild(label);

        if (data && data.count > 0) {
            const countLabel = document.createElementNS(svgNs, 'text');
            countLabel.setAttribute('x', String(labelPoint.x + labelOffset.x));
            countLabel.setAttribute('y', String(labelPoint.y + labelOffset.y + 8.2));
            countLabel.setAttribute('fill', 'rgba(30, 58, 138, 0.92)');
            countLabel.setAttribute('font-size', '6.6');
            countLabel.setAttribute('font-weight', '800');
            countLabel.setAttribute('text-anchor', 'middle');
            countLabel.setAttribute('dominant-baseline', 'middle');
            countLabel.style.paintOrder = 'stroke';
            countLabel.style.stroke = 'rgba(255, 255, 255, 0.92)';
            countLabel.style.strokeWidth = '2px';
            countLabel.textContent = data.count.toLocaleString('zh-CN');
            labelLayer.appendChild(countLabel);
        }
    });

    svg.addEventListener('mouseleave', () => {
        resetRegionalMapHoverPath();
        hideRegionalMapTooltip();
    });
    container.appendChild(svg);
}

function renderSchoolMajorMap(container: HTMLElement, provinceGeo: GeoCollection | null) {
    disposeRegionalMapInteractions();
    container.innerHTML = '';
    const provinceFeatures = Array.isArray(provinceGeo?.features) ? provinceGeo.features.filter(feature => feature.geometry?.type) : [];
    const bounds = featureCollectionBounds(provinceGeo);
    if (!provinceFeatures.length || !bounds) {
        container.innerHTML = '<p class="regional-map-message">无法加载全国省级地图数据。</p>';
        return;
    }

    const normalizedBounds = normalizeChinaDisplayBounds(bounds);
    const baseProject = makeBoundedProject(normalizedBounds, 0.01);
    const project: Projector = (lng, lat) => {
        const [x, y] = baseProject(lng, lat);
        return [x, regionalMapViewBoxHeight / 2 + (y - regionalMapViewBoxHeight / 2) * regionalMapVerticalStretch];
    };
    const provinceDataMap = buildSchoolMajorProvinceMap();
    const mapValues = Array.from(new Set(provinceDataMap.values()));
    const maxTotal = Math.max(...mapValues.map(item => item.total), 1);
    const svgNs = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNs, 'svg');
    svg.setAttribute('viewBox', `0 0 ${regionalMapViewBoxWidth} ${regionalMapViewBoxHeight}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', '全国院校无人机低空相关专业省份分布热力图');
    svg.style.display = 'block';
    svg.style.height = 'auto';
    svg.style.overflow = 'hidden';
    appendSvgRect(svg, { x: '0', y: '0', width: String(regionalMapViewBoxWidth), height: String(regionalMapViewBoxHeight), fill: 'transparent' });

    const hint = document.createElementNS(svgNs, 'text');
    hint.setAttribute('x', '14');
    hint.setAttribute('y', '26');
    hint.setAttribute('fill', 'rgba(15, 23, 42, 0.72)');
    hint.setAttribute('font-size', '12');
    hint.setAttribute('font-weight', '800');
    hint.style.paintOrder = 'stroke';
    hint.style.stroke = 'rgba(255,255,255,0.94)';
    hint.style.strokeWidth = '3px';
    hint.textContent = '鼠标悬浮 查看院校类型分项';
    svg.appendChild(hint);

    const layer = document.createElementNS(svgNs, 'g');
    const labelLayer = document.createElementNS(svgNs, 'g');
    labelLayer.setAttribute('pointer-events', 'none');
    svg.appendChild(layer);
    svg.appendChild(labelLayer);

    provinceFeatures.forEach(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!provinceName || !pathData) return;
        const data = provinceDataMap.get(provinceName) || provinceDataMap.get(provinceDataKey(provinceName));
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('data-province', provinceName);
        path.setAttribute('fill', schoolMajorMapFill(data?.total || 0, maxTotal));
        path.setAttribute('stroke', 'rgba(255, 255, 255, 0.94)');
        path.setAttribute('stroke-width', '0.9');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.dataset.defaultStroke = 'rgba(255, 255, 255, 0.94)';
        path.dataset.defaultStrokeWidth = '0.9';
        path.style.cursor = 'pointer';
        path.addEventListener('mouseenter', event => {
            if (regionalMapActiveHoverPath && regionalMapActiveHoverPath !== path) resetRegionalMapHoverPath();
            layer.appendChild(path);
            path.setAttribute('stroke', '#0f172a');
            path.setAttribute('stroke-width', '1.8');
            regionalMapActiveHoverPath = path;
            showRegionalMapTooltip(buildSchoolMajorTooltip(provinceName, data), event.clientX, event.clientY);
        });
        path.addEventListener('mouseleave', () => {
            if (regionalMapActiveHoverPath === path) resetRegionalMapHoverPath();
            hideRegionalMapTooltip();
        });
        path.addEventListener('mousemove', event => {
            if (regionalMapTooltipEl && regionalMapTooltipEl.style.display === 'block' && regionalMapLastTooltipHtml) {
                positionRegionalMapTooltip(event.clientX, event.clientY);
            }
        });
        layer.appendChild(path);

        const labelPoint = geometryLabelPointProjected(feature.geometry, project);
        if (!labelPoint) return;
        const labelOffset = provinceLabelOffset(provinceName);
        const label = document.createElementNS(svgNs, 'text');
        label.setAttribute('x', String(labelPoint.x + labelOffset.x));
        label.setAttribute('y', String(labelPoint.y + labelOffset.y));
        label.setAttribute('fill', 'rgba(15, 23, 42, 0.8)');
        label.setAttribute('font-size', '7.2');
        label.setAttribute('font-weight', '800');
        label.setAttribute('text-anchor', 'middle');
        label.setAttribute('dominant-baseline', 'middle');
        label.style.paintOrder = 'stroke';
        label.style.stroke = 'rgba(255, 255, 255, 0.92)';
        label.style.strokeWidth = '2px';
        label.textContent = data && data.total > 0 ? `${cleanRegionLabel(provinceName)} ${data.total}` : cleanRegionLabel(provinceName);
        labelLayer.appendChild(label);
    });

    svg.addEventListener('mouseleave', () => {
        resetRegionalMapHoverPath();
        hideRegionalMapTooltip();
    });
    container.appendChild(svg);
}

function renderShaanxiRegionalMap(
    container: HTMLElement,
    geo: GeoCollection,
    chinaGeo: GeoCollection | null = null,
    provinceGeo: GeoCollection | null = null
) {
    disposeRegionalMapInteractions();
    container.innerHTML = '';

    const allFeatures = Array.isArray(geo.features) ? geo.features : [];
    const cityFeatures = allFeatures.filter(feature => String(feature.properties?.level || '') === 'city');
    const features = cityFeatures.length ? cityFeatures : allFeatures.filter(feature => feature.geometry?.type);

    let bounds: GeoBounds | null = null;
    features.forEach(feature => {
        const featureBounds = geometryLngLatBounds(feature.geometry);
        if (!featureBounds) return;
        bounds = bounds ? mergeBounds(bounds, featureBounds) : featureBounds;
    });

    if (!bounds) {
        container.innerHTML = '<p class="regional-map-message">无法计算地图范围。</p>';
        return;
    }

    const provinceFeatures = Array.isArray(provinceGeo?.features) ? provinceGeo.features.filter(feature => feature.geometry?.type) : [];
    const provinceBounds = featureCollectionBounds(provinceGeo);
    const rawChinaBounds = provinceBounds || featureCollectionBounds(chinaGeo);
    const chinaBounds = rawChinaBounds ? normalizeChinaDisplayBounds(rawChinaBounds) : null;
    if (chinaBounds) bounds = mergeBounds(bounds, chinaBounds);

    const selectedProvince = focusedProvinceName.value;
    const baseProject = makeBoundedProject(bounds);
    const focusedProvince = selectedProvince
        ? provinceFeatures.find(feature => String(feature.properties?.name || '').trim() === selectedProvince)
        : null;
    const focusedBounds = focusedProvince ? geometryLngLatBounds(focusedProvince.geometry) : null;
    let zoomScale = 1;
    let zoomOffsetX = 0;
    let zoomOffsetY = 0;

    if (focusedBounds) {
        const [minX, minYRaw] = baseProject(focusedBounds.minLng, focusedBounds.maxLat);
        const [maxX, maxYRaw] = baseProject(focusedBounds.maxLng, focusedBounds.minLat);
        const provinceWidth = Math.max(Math.abs(maxX - minX), 1);
        const provinceHeight = Math.max(Math.abs(maxYRaw - minYRaw), 1);
        zoomScale = Math.min(4.6, 0.72 * regionalMapViewBoxWidth / provinceWidth, 0.72 * regionalMapViewBoxHeight / provinceHeight);
        const provinceCenterX = (minX + maxX) / 2;
        const provinceCenterY = (minYRaw + maxYRaw) / 2;
        zoomOffsetX = regionalMapViewBoxWidth / 2 - provinceCenterX * zoomScale;
        zoomOffsetY = regionalMapViewBoxHeight / 2 - provinceCenterY * zoomScale;
    }

    const project: Projector = (lng, lat) => {
        const [x, y] = baseProject(lng, lat);
        const projectedX = x * zoomScale + zoomOffsetX;
        const projectedY = y * zoomScale + zoomOffsetY;
        const stretchedY = regionalMapViewBoxHeight / 2 + (projectedY - regionalMapViewBoxHeight / 2) * regionalMapVerticalStretch;
        return [projectedX, stretchedY];
    };
    const svgNs = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNs, 'svg');
    const idSuffix = 'regional-shaanxi';

    svg.setAttribute('viewBox', `0 0 ${regionalMapViewBoxWidth} ${regionalMapViewBoxHeight}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', '陕西省各地市低空经济行业发展特点示意地图');
    svg.style.display = 'block';
    svg.style.height = 'auto';
    svg.style.overflow = 'hidden';

    appendSvgRect(svg, { x: '0', y: '0', width: String(regionalMapViewBoxWidth), height: String(regionalMapViewBoxHeight), fill: 'transparent' });

    const appendMapHint = () => {
        const hintGroup = document.createElementNS(svgNs, 'g');
        hintGroup.setAttribute('pointer-events', 'none');

        const hintText = document.createElementNS(svgNs, 'text');
        hintText.setAttribute('x', selectedProvince ? String(regionalMapViewBoxWidth - 14) : '14');
        hintText.setAttribute('y', selectedProvince ? String(regionalMapViewBoxHeight - 18) : '26');
        hintText.setAttribute('text-anchor', selectedProvince ? 'end' : 'start');
        hintText.setAttribute('fill', 'rgba(15, 23, 42, 0.72)');
        hintText.setAttribute('font-size', '12');
        hintText.setAttribute('font-weight', '800');
        hintText.setAttribute('dominant-baseline', 'middle');
        hintText.style.paintOrder = 'stroke';
        hintText.style.stroke = 'rgba(255, 255, 255, 0.94)';
        hintText.style.strokeWidth = '3px';
        hintText.textContent = '鼠标悬浮 查看区域产业详情';
        hintGroup.appendChild(hintText);
        svg.appendChild(hintGroup);
    };

    const appendBackButton = () => {
        if (!selectedProvince) return;
        const backGroup = document.createElementNS(svgNs, 'g');
        backGroup.setAttribute('role', 'button');
        backGroup.setAttribute('tabindex', '0');
        backGroup.setAttribute('aria-label', '返回全国地图');
        backGroup.style.cursor = 'pointer';

        const backRect = document.createElementNS(svgNs, 'rect');
        backRect.setAttribute('x', '14');
        backRect.setAttribute('y', '14');
        backRect.setAttribute('width', '70');
        backRect.setAttribute('height', '28');
        backRect.setAttribute('rx', '4');
        backRect.setAttribute('fill', '#ffffff');
        backRect.setAttribute('stroke', 'rgba(100, 116, 139, 0.85)');
        backRect.setAttribute('stroke-width', '1');
        backRect.setAttribute('filter', 'drop-shadow(0 2px 6px rgba(15, 23, 42, 0.16))');
        backGroup.appendChild(backRect);

        const backText = document.createElementNS(svgNs, 'text');
        backText.setAttribute('x', '49');
        backText.setAttribute('y', '29');
        backText.setAttribute('fill', '#334155');
        backText.setAttribute('font-size', '12');
        backText.setAttribute('font-weight', '800');
        backText.setAttribute('text-anchor', 'middle');
        backText.setAttribute('dominant-baseline', 'middle');
        backText.textContent = '返回';
        backGroup.appendChild(backText);

        const goBack = () => {
            focusedProvinceName.value = '';
            hoveredProvinceName.value = '';
            activeRegionalCity.value = '';
            nextTick(renderRegionalBackgroundMap);
        };
        backGroup.addEventListener('click', goBack);
        backGroup.addEventListener('keydown', event => {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                goBack();
            }
        });
        svg.appendChild(backGroup);
    };

    const provinceLayer = document.createElementNS(svgNs, 'g');
    const provinceLabelLayer = document.createElementNS(svgNs, 'g');
    provinceLabelLayer.setAttribute('pointer-events', 'none');
    svg.appendChild(provinceLayer);
    svg.appendChild(provinceLabelLayer);

    provinceFeatures.forEach(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!provinceName || !pathData) return;
        const isFocused = selectedProvince === provinceName;
        const isDimmed = Boolean(selectedProvince) && !isFocused;
        const highlightedByDownload = !selectedProvince && isProvinceInScopes(provinceName, savedRegionalDownloadScopes.value);
        const baseOpacity = isDimmed ? '0.16' : '1';
        const provincePath = document.createElementNS(svgNs, 'path');
        provincePath.setAttribute('d', pathData);
        provincePath.setAttribute('fill', isFocused ? 'rgba(239, 246, 255, 0.96)' : isDimmed ? 'rgba(15, 23, 42, 0.52)' : highlightedByDownload ? 'rgba(255, 247, 237, 0.9)' : 'rgba(226, 232, 240, 0.68)');
        provincePath.setAttribute('stroke', isFocused ? '#2563eb' : isDimmed ? 'rgba(15, 23, 42, 0.42)' : highlightedByDownload ? '#f97316' : 'rgba(148, 163, 184, 0.58)');
        provincePath.setAttribute('stroke-width', isFocused ? '1.8' : highlightedByDownload ? '2.6' : '0.78');
        provincePath.setAttribute('stroke-linejoin', 'round');
        provincePath.setAttribute('vector-effect', 'non-scaling-stroke');
        provincePath.setAttribute('opacity', baseOpacity);
        provincePath.style.cursor = 'pointer';
        provincePath.style.transition = 'opacity 0.22s ease, fill 0.22s ease, stroke 0.22s ease';
        provincePath.addEventListener('mouseenter', event => {
            if (!selectedProvince && !highlightedByDownload) provincePath.setAttribute('fill', 'rgba(219, 234, 254, 0.95)');
            if (isDimmed) provincePath.setAttribute('opacity', '0.36');
            hoveredProvinceName.value = provinceLowAltitudeFeatures[provinceName] ? provinceName : '';
            if (!selectedProvince) activeRegionalCity.value = '';
            const tooltipContent = provinceLowAltitudeFeatures[provinceName];
            if (tooltipContent) {
                const tooltipTitle = cleanRegionLabel(provinceName);
                const shouldExpandProvinceTooltip = !selectedProvince;
                showRegionalMapTooltip(
                    buildRegionalMapTooltip(tooltipTitle, tooltipContent),
                    event.clientX,
                    event.clientY,
                    shouldExpandProvinceTooltip ? buildExpandedRegionalMapTooltip(tooltipTitle, tooltipContent) : '',
                    shouldExpandProvinceTooltip
                );
            }
        });
        provincePath.addEventListener('mouseleave', () => {
            if (!selectedProvince) provincePath.setAttribute('fill', highlightedByDownload ? 'rgba(255, 247, 237, 0.9)' : 'rgba(226, 232, 240, 0.68)');
            provincePath.setAttribute('opacity', baseOpacity);
            if (hoveredProvinceName.value === provinceName) hoveredProvinceName.value = '';
            hideRegionalMapTooltip();
        });
        provincePath.addEventListener('mousemove', event => {
            if (regionalMapTooltipEl && regionalMapTooltipEl.style.display === 'block' && regionalMapLastTooltipHtml) {
                positionRegionalMapTooltip(event.clientX, event.clientY);
            }
        });
        provincePath.addEventListener('click', () => {
            if (focusedProvinceName.value && focusedProvinceName.value !== provinceName) {
                focusedProvinceName.value = '';
            } else {
                focusedProvinceName.value = focusedProvinceName.value === provinceName ? '' : provinceName;
            }
            hoveredProvinceName.value = '';
            activeRegionalCity.value = '';
            nextTick(renderRegionalBackgroundMap);
        });
        provinceLayer.appendChild(provincePath);
        if (highlightedByDownload) provinceLayer.appendChild(provincePath);

        const shouldShowProvinceLabel = !selectedProvince || (isFocused && selectedProvince !== '陕西省');
        if (shouldShowProvinceLabel) {
            const labelPoint = geometryLabelPointProjected(feature.geometry, project);
            if (labelPoint) {
                const labelOffset = selectedProvince ? { x: 0, y: 0 } : provinceLabelOffset(provinceName);
                const text = document.createElementNS(svgNs, 'text');
                text.setAttribute('x', String(labelPoint.x + labelOffset.x));
                text.setAttribute('y', String(labelPoint.y + labelOffset.y));
                text.setAttribute('fill', isFocused ? '#1d4ed8' : 'rgba(71, 85, 105, 0.78)');
                text.setAttribute('font-size', isFocused ? '10.5' : '7.2');
                text.setAttribute('font-weight', isFocused ? '900' : '700');
                text.setAttribute('text-anchor', 'middle');
                text.setAttribute('dominant-baseline', 'middle');
                text.style.paintOrder = 'stroke';
                text.style.stroke = 'rgba(255, 255, 255, 0.92)';
                text.style.strokeWidth = '2px';
                text.textContent = cleanRegionLabel(provinceName);
                provinceLabelLayer.appendChild(text);
            }
        }
    });

    const layer = document.createElementNS(svgNs, 'g');
    const labelLayer = document.createElementNS(svgNs, 'g');
    labelLayer.setAttribute('pointer-events', 'none');
    svg.appendChild(layer);
    svg.appendChild(labelLayer);

    const defaultFill = '#eef2ff';
    const defaultStroke = 'rgba(129, 140, 248, 0.45)';
    const hoverStroke = '#6366f1';

    const showCityLayer = focusedProvinceName.value === '陕西省';
    features.forEach(feature => {
        if (!showCityLayer) return;
        const geoName = String(feature.properties?.name || '').trim();
        if (!geoName) return;
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!pathData) return;

        const labelText = cleanRegionLabel(geoName);
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', defaultFill);
        path.setAttribute('stroke', defaultStroke);
        path.setAttribute('stroke-width', '1.05');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.dataset.defaultStroke = defaultStroke;
        path.dataset.defaultStrokeWidth = '1.05';
        path.style.cursor = 'pointer';
        path.style.transition = 'fill 0.52s ease, stroke 0.22s ease, opacity 0.3s ease';

        path.addEventListener('mouseenter', event => {
            if (regionalMapActiveHoverPath && regionalMapActiveHoverPath !== path) resetRegionalMapHoverPath();
            layer.appendChild(path);
            path.setAttribute('stroke', hoverStroke);
            path.setAttribute('stroke-width', '1.9');
            regionalMapActiveHoverPath = path;
            activeRegionalCity.value = geoName;
            const tooltipContent = cityLowAltitudeFeatures[geoName];
            if (tooltipContent) {
                showRegionalMapTooltip(buildRegionalMapTooltip(labelText, tooltipContent), event.clientX, event.clientY);
            }
        });
        path.addEventListener('mouseleave', () => {
            if (regionalMapActiveHoverPath === path) resetRegionalMapHoverPath();
            else {
                path.setAttribute('stroke', defaultStroke);
                path.setAttribute('stroke-width', '1.05');
            }
            hideRegionalMapTooltip();
        });
        path.addEventListener('mousemove', event => {
            if (regionalMapTooltipEl && regionalMapTooltipEl.style.display === 'block' && regionalMapLastTooltipHtml) {
                positionRegionalMapTooltip(event.clientX, event.clientY);
            }
        });
        layer.appendChild(path);

        const labelPoint = geometryLabelPointProjected(feature.geometry, project);
        if (!labelPoint || !labelText) return;
        const text = document.createElementNS(svgNs, 'text');
        text.setAttribute('x', String(labelPoint.x));
        text.setAttribute('y', String(labelPoint.y));
        text.setAttribute('fill', 'rgba(71, 85, 105, 0.92)');
        text.setAttribute('font-size', '9.5');
        text.setAttribute('font-weight', '700');
        text.setAttribute('text-anchor', 'middle');
        text.setAttribute('dominant-baseline', 'middle');
        text.style.paintOrder = 'stroke';
        text.style.stroke = 'rgba(255, 255, 255, 0.92)';
        text.style.strokeWidth = '2px';
        text.style.strokeLinejoin = 'round';
        text.textContent = labelText;
        labelLayer.appendChild(text);
    });

    appendMapHint();
    appendBackButton();

    svg.addEventListener('mousemove', event => {
        if (regionalMapActiveHoverPath && !(event.target instanceof SVGPathElement)) {
            resetRegionalMapHoverPath();
            hideRegionalMapTooltip();
        }
    });
    svg.addEventListener('mouseleave', () => {
        resetRegionalMapHoverPath();
        hideRegionalMapTooltip();
    });

    regionalMapTooltipMoveHandler = event => {
        if (regionalMapTooltipEl && regionalMapTooltipEl.style.display === 'block' && regionalMapLastTooltipHtml) {
            positionRegionalMapTooltip(event.clientX, event.clientY);
        }
    };
    window.addEventListener('mousemove', regionalMapTooltipMoveHandler);
    container.appendChild(svg);
}

function renderRegionalBackgroundMap() {
    const host = mainRef.value?.querySelector<HTMLElement>('[data-regional-map-host]');
    if (!host) return;
    host.innerHTML = '<p class="regional-map-message">正在解析地图数据...</p>';
    try {
        const geo = JSON.parse(embeddedGeoJsonText) as GeoCollection;
        const chinaGeo = embeddedChinaGeoJsonText ? (JSON.parse(embeddedChinaGeoJsonText) as GeoCollection) : null;
        const provinceGeo = embeddedProvinceGeoJsonText ? (JSON.parse(embeddedProvinceGeoJsonText) as GeoCollection) : null;
        renderShaanxiRegionalMap(host, geo, chinaGeo, provinceGeo);
    } catch (error) {
        host.innerHTML = '<p class="regional-map-message">地图数据解析失败，文件可能不完整。</p>';
    }
}

function renderRegionalIndustryMapInline() {
    const hosts = Array.from(mainRef.value?.querySelectorAll<HTMLElement>('[data-regional-industry-map-host]') || []);
    if (!hosts.length) return;
    hosts.forEach(host => {
        try {
            const provinceGeo = embeddedProvinceGeoJsonText ? (JSON.parse(embeddedProvinceGeoJsonText) as GeoCollection) : null;
            renderRegionalIndustryMap(host, provinceGeo);
        } catch (error) {
            host.innerHTML = '<p class="regional-map-message">区域产业地图解析失败。</p>';
            return;
        }

        const existingOverlay = host.querySelector<HTMLElement>('.regional-map-loading-overlay');
        if (regionalIndustryMapLoading.value) {
            host.style.position = host.style.position || 'relative';
            if (existingOverlay) return;
            const overlay = document.createElement('div');
            overlay.className = 'regional-map-loading-overlay';
            overlay.setAttribute('aria-live', 'polite');
            overlay.innerHTML = '<span class="regional-map-loading-spinner" aria-hidden="true"></span><span class="regional-map-loading-text">正在实时查询地区企业数据...</span>';
            host.appendChild(overlay);
        } else if (existingOverlay) {
            existingOverlay.remove();
        }
    });
}

function renderTalentDemandMapInline() {
    const hosts = Array.from(mainRef.value?.querySelectorAll<HTMLElement>('[data-talent-demand-map-host]') || []);
    if (!hosts.length) return;
    hosts.forEach(host => {
        try {
            const provinceGeo = embeddedProvinceGeoJsonText ? (JSON.parse(embeddedProvinceGeoJsonText) as GeoCollection) : null;
            renderTalentDemandMap(host, provinceGeo);
        } catch (error) {
            host.innerHTML = '<p class="regional-map-message">人才需求地图解析失败。</p>';
            return;
        }

        const existingOverlay = host.querySelector<HTMLElement>('.regional-map-loading-overlay');
        if (talentDemandMapLoading.value) {
            host.style.position = host.style.position || 'relative';
            if (existingOverlay) return;
            const overlay = document.createElement('div');
            overlay.className = 'regional-map-loading-overlay';
            overlay.setAttribute('aria-live', 'polite');
            overlay.innerHTML = '<span class="regional-map-loading-spinner" aria-hidden="true"></span><span class="regional-map-loading-text">正在实时查询人才需求数据...</span>';
            host.appendChild(overlay);
        } else if (existingOverlay) {
            existingOverlay.remove();
        }
    });
}

function renderSchoolMajorMapInline() {
    const hosts = Array.from(mainRef.value?.querySelectorAll<HTMLElement>('[data-school-major-map-host]') || []);
    if (!hosts.length) return;
    hosts.forEach(host => {
        try {
            const provinceGeo = embeddedProvinceGeoJsonText ? (JSON.parse(embeddedProvinceGeoJsonText) as GeoCollection) : null;
            renderSchoolMajorMap(host, provinceGeo);
        } catch (error) {
            host.innerHTML = '<p class="regional-map-message">院校专业建设地图解析失败。</p>';
            return;
        }

        const existingOverlay = host.querySelector<HTMLElement>('.regional-map-loading-overlay');
        if (schoolMajorMapLoading.value) {
            host.style.position = host.style.position || 'relative';
            if (existingOverlay) return;
            const overlay = document.createElement('div');
            overlay.className = 'regional-map-loading-overlay';
            overlay.setAttribute('aria-live', 'polite');
            overlay.innerHTML = '<span class="regional-map-loading-spinner" aria-hidden="true"></span><span class="regional-map-loading-text">正在实时查询院校专业建设数据...</span>';
            host.appendChild(overlay);
        } else if (existingOverlay) {
            existingOverlay.remove();
        }
    });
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
        return '本地工作流服务暂不可达，请确认 8765 端口服务已启动，或刷新页面后重试。';
    }
    return message;
}

function getRegionApiEndpoint(path: string) {
    return `${getPolicyContentBaseUrl()}${path}`;
}

function normalizeTalentDemandRankData(data: Partial<TalentDemandRankData> | undefined): TalentDemandRankData {
    return {
        generatedAt: data?.generatedAt || '',
        scope: {
            province: data?.scope?.province || selectedProvince.value || '全国',
            city: data?.scope?.city || selectedCity.value || null
        },
        national: Array.isArray(data?.national) ? data.national : [],
        regional: Array.isArray(data?.regional) ? data.regional : [],
        otherTitles: Array.isArray(data?.otherTitles) ? data.otherTitles : []
    };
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

async function fetchTalentDemandRank(limit = 8) {
    const url = new URL(getRegionApiEndpoint('/api/talent-demand-rank'), window.location.origin);
    if (selectedProvince.value) url.searchParams.set('province', selectedProvince.value);
    if (selectedCity.value) url.searchParams.set('city', selectedCity.value);
    url.searchParams.set('limit', String(limit));
    url.searchParams.set('t', String(Date.now()));
    const response = await fetch(url.toString());
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = (await response.json()) as TalentDemandRankResponse;
    if (!payload.ok || !payload.data) throw new Error(payload.error || '岗位需求排名查询失败');
    return normalizeTalentDemandRankData(payload.data);
}

function mergeTalentRankTitleData(source: TalentDemandRankData, title: string) {
    const current = talentRankData.value || {
        ...fallbackTalentDemandRank,
        scope: source.scope,
        generatedAt: source.generatedAt
    };
    const upsertByTitle = <T extends { title: string }>(rows: T[], row?: T) => {
        if (!row) return rows;
        return rows.some(item => item.title === row.title)
            ? rows.map(item => (item.title === row.title ? row : item))
            : [...rows, row];
    };
    const nationalItem = source.national.find(item => item.title === title);
    const otherTitleItem = source.otherTitles.find(item => item.title === title)
        || (nationalItem
            ? { title: nationalItem.title, nationalCount: nationalItem.count, nationalRank: nationalItem.rank }
            : undefined);
    talentRankData.value = {
        ...current,
        generatedAt: source.generatedAt || current.generatedAt,
        scope: source.scope,
        national: upsertByTitle(current.national, nationalItem),
        regional: upsertByTitle(current.regional, source.regional.find(item => item.title === title)),
        otherTitles: upsertByTitle(current.otherTitles, otherTitleItem)
    };
}

async function loadTalentDemandRankTitle(title: string) {
    const requestId = talentRankRequestId;
    try {
        const data = await fetchTalentDemandRank(TALENT_RANK_FETCH_LIMIT);
        if (requestId === talentRankRequestId) mergeTalentRankTitleData(data, title);
    } catch (error) {
        if (requestId === talentRankRequestId) talentRankError.value = normalizeWorkflowError(error);
    }
}

async function loadTalentDemandRank() {
    const requestId = ++talentRankRequestId;
    talentRankLoading.value = true;
    talentRankError.value = '';
    try {
        const data = await fetchTalentDemandRank(TALENT_RANK_FETCH_LIMIT);
        if (requestId === talentRankRequestId) talentRankData.value = data;
    } catch (error) {
        if (requestId === talentRankRequestId) {
            talentRankError.value = normalizeWorkflowError(error);
            talentRankData.value = {
                ...fallbackTalentDemandRank,
                scope: {
                    province: selectedProvince.value || fallbackTalentDemandRank.scope.province,
                    city: selectedCity.value || null
                }
            };
        }
    } finally {
        if (requestId === talentRankRequestId) {
            talentRankLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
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
    return [];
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
                limit: REGION_PROJECTS_FETCH_LIMIT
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
        }
    }
}

async function handleProvinceChange() {
    selectedCity.value = '';
    selectedDistrict.value = '';
    districtOptions.value = [];
    await Promise.all([loadCityOptions(), loadRegionProjects(false), loadTalentDemandRank()]);
}

async function handleCityChange() {
    selectedDistrict.value = '';
    await Promise.all([loadRegionProjects(false), loadTalentDemandRank()]);
}

function clearRegionProjectFilters() {
    selectedProvince.value = '';
    selectedCity.value = '';
    selectedDistrict.value = '';
    cityOptions.value = [];
    districtOptions.value = [];
    loadRegionProjects(false);
    loadTalentDemandRank();
}

async function loadLiveMacroBackground(refresh = false) {
    const endpoint = getMacroBackgroundEndpoint();
    livePolicyLoading.value = true;
    livePolicyError.value = '';
    try {
        const response = await fetch(`${endpoint}?refresh=${refresh ? '1' : '0'}&t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'Policy service failed');
        liveMacroParagraphs.value = payload.data?.paragraphs || [];
        liveMacroPolicyTables.value = payload.data?.policyTables || [];
    } catch (error) {
        livePolicyError.value = normalizeWorkflowError(error);
    } finally {
        livePolicyLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadPolicyStoreFromJson() {
    const endpoint = getPolicyStoreEndpoint();
    livePolicyLoading.value = true;
    livePolicyError.value = '';
    try {
        const response = await fetch(`${endpoint}?t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'Policy store service failed');
        const data = payload.data || {};
        liveMacroParagraphs.value = data.paragraphs || [];
        liveMacroPolicyTables.value = data.policyTables?.length
            ? data.policyTables
            : data.storePolicyTables || [];
    } catch (error) {
        livePolicyError.value = normalizeWorkflowError(error);
    } finally {
        livePolicyLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadSurveyPurpose() {
    surveyPurposeLoading.value = false;
    surveyPurposeError.value = '';
    nextTick(updateActiveSection);
}

function industryNodeKey(layerKey: string, itemName: string) {
    return `${layerKey}::${itemName}`;
}

function isIndustryNodeExpanded(layerKey: string, itemName: string) {
    if (exportingReport.value && exportExpandAllIndustryLayers.value) return true;
    return expandedIndustryNode.value === industryNodeKey(layerKey, itemName);
}

function expandIndustryNode(layerKey: string, itemName: string) {
    expandedIndustryNode.value = industryNodeKey(layerKey, itemName);
}

function collapseIndustryNode(layerKey: string, itemName: string) {
    const key = industryNodeKey(layerKey, itemName);
    window.setTimeout(() => {
        if (exportingReport.value) return;
        if (expandedIndustryNode.value === key) expandedIndustryNode.value = '';
    }, 80);
}

async function loadIndustryChain(refresh = false) {
    const endpoint = getIndustryChainEndpoint();
    industryChainLoading.value = true;
    industryChainError.value = '';
    try {
        const response = await fetch(`${endpoint}?refresh=${refresh ? '1' : '0'}&t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as IndustryChainResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '产业链数据查询失败');
        industryChainData.value = payload.data;
        if (!payload.data.layers.some(layer => layer.key === activeIndustryChainLayer.value)) {
            activeIndustryChainLayer.value = payload.data.layers[0]?.key || '';
        }
    } catch (error) {
        industryChainError.value = normalizeWorkflowError(error);
        if (!industryChainData.value) {
            industryChainData.value = fallbackIndustryChainData;
            if (!fallbackIndustryChainData.layers.some(layer => layer.key === activeIndustryChainLayer.value)) {
                activeIndustryChainLayer.value = fallbackIndustryChainData.layers[0]?.key || '';
            }
        }
    } finally {
        industryChainLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadEducationDistribution() {
    const requestId = ++educationDistributionRequestId;
    educationDistributionLoading.value = true;
    educationDistributionError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/education-distribution'), window.location.origin);
        if (selectedEducationTitle.value) url.searchParams.set('title', selectedEducationTitle.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as EducationDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '学历层次结构查询失败');
        if (requestId === educationDistributionRequestId) educationDistributionData.value = payload.data;
    } catch (error) {
        if (requestId === educationDistributionRequestId) {
            educationDistributionError.value = normalizeWorkflowError(error);
            if (!educationDistributionData.value) {
                educationDistributionData.value = fallbackEducationDistribution;
            }
        }
    } finally {
        if (requestId === educationDistributionRequestId) {
            educationDistributionLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadExperienceDistribution() {
    const requestId = ++experienceDistributionRequestId;
    experienceDistributionLoading.value = true;
    experienceDistributionError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/experience-distribution'), window.location.origin);
        if (selectedExperienceTitle.value) url.searchParams.set('title', selectedExperienceTitle.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as EducationDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '人才经验要求查询失败');
        if (requestId === experienceDistributionRequestId) experienceDistributionData.value = payload.data;
    } catch (error) {
        if (requestId === experienceDistributionRequestId) {
            experienceDistributionError.value = normalizeWorkflowError(error);
            if (!experienceDistributionData.value) {
                experienceDistributionData.value = fallbackExperienceDistribution;
            }
        }
    } finally {
        if (requestId === experienceDistributionRequestId) {
            experienceDistributionLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadRecruitmentPainpoint() {
    const requestId = ++recruitmentPainpointRequestId;
    recruitmentPainpointLoading.value = true;
    recruitmentPainpointError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/recruitment-painpoint'), window.location.origin);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as RecruitmentPainpointResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '企业招聘痛点查询失败');
        if (requestId === recruitmentPainpointRequestId) recruitmentPainpointData.value = normalizeRecruitmentPainpointData(payload.data);
    } catch (error) {
        if (requestId === recruitmentPainpointRequestId) {
            recruitmentPainpointError.value = normalizeWorkflowError(error);
            if (!recruitmentPainpointData.value) {
                recruitmentPainpointData.value = fallbackRecruitmentPainpoint;
            }
        }
    } finally {
        if (requestId === recruitmentPainpointRequestId) {
            recruitmentPainpointLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadGraduateSkillGap() {
    const requestId = ++graduateSkillGapRequestId;
    graduateSkillGapLoading.value = true;
    graduateSkillGapError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/graduate-skill-gap'), window.location.origin);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as GraduateSkillGapResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '毕业生能力短板查询失败');
        if (requestId === graduateSkillGapRequestId) graduateSkillGapData.value = normalizeGraduateSkillGapData(payload.data);
    } catch (error) {
        if (requestId === graduateSkillGapRequestId) {
            graduateSkillGapError.value = normalizeWorkflowError(error);
            if (!graduateSkillGapData.value) {
                graduateSkillGapData.value = fallbackGraduateSkillGap;
            }
        }
    } finally {
        if (requestId === graduateSkillGapRequestId) {
            graduateSkillGapLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadUrgentTalentTypes() {
    const requestId = ++urgentTalentTypesRequestId;
    urgentTalentTypesLoading.value = true;
    urgentTalentTypesError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/urgent-talent-types'), window.location.origin);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as UrgentTalentTypesResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '急需紧缺人才类型查询失败');
        if (requestId === urgentTalentTypesRequestId) urgentTalentTypesData.value = normalizeUrgentTalentTypesData(payload.data);
    } catch (error) {
        if (requestId === urgentTalentTypesRequestId) {
            urgentTalentTypesError.value = normalizeWorkflowError(error);
            if (!urgentTalentTypesData.value) {
                urgentTalentTypesData.value = fallbackUrgentTalentTypes;
            }
        }
    } finally {
        if (requestId === urgentTalentTypesRequestId) {
            urgentTalentTypesLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadSalaryDistribution() {
    const requestId = ++salaryDistributionRequestId;
    salaryDistributionLoading.value = true;
    salaryDistributionError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/salary-distribution'), window.location.origin);
        if (selectedSalaryProvince.value) url.searchParams.set('province', selectedSalaryProvince.value);
        if (selectedSalaryTitle.value) url.searchParams.set('title', selectedSalaryTitle.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as EducationDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '岗位薪资待遇查询失败');
        if (requestId === salaryDistributionRequestId) salaryDistributionData.value = payload.data;
    } catch (error) {
        if (requestId === salaryDistributionRequestId) {
            salaryDistributionError.value = normalizeWorkflowError(error);
            if (!salaryDistributionData.value) {
                salaryDistributionData.value = fallbackSalaryDistribution;
            }
        }
    } finally {
        if (requestId === salaryDistributionRequestId) {
            salaryDistributionLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadSalaryTier() {
    salaryTierLoading.value = true;
    salaryTierError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/salary-tier'), window.location.origin);
        if (selectedSalaryProvince.value) url.searchParams.set('province', selectedSalaryProvince.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as SalaryTierResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '薪酬梯度查询失败');
        salaryTierData.value = payload.data;
    } catch (error) {
        salaryTierError.value = normalizeWorkflowError(error);
        if (!salaryTierData.value) {
            salaryTierData.value = fallbackSalaryTier;
        }
    } finally {
        salaryTierLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadSampleDistribution() {
    const endpoint = getSampleDistributionEndpoint();
    sampleDistributionLoading.value = true;
    sampleDistributionError.value = '';
    try {
        const response = await fetch(`${endpoint}?t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as SampleDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '样本分布查询失败');
        sampleDistributionData.value = payload.data;
    } catch (error) {
        sampleDistributionError.value = normalizeWorkflowError(error);
    } finally {
        sampleDistributionLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadRegionalIndustryMap() {
    const endpoint = getRegionalIndustryMapEndpoint();
    regionalIndustryMapLoading.value = true;
    regionalIndustryMapError.value = '';
    nextTick(renderRegionalIndustryMapInline);
    try {
        const response = await fetch(`${endpoint}?t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as RegionalIndustryMapResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '区域产业地图数据查询失败');
        regionalIndustryMapData.value = payload.data;
    } catch (error) {
        regionalIndustryMapError.value = normalizeWorkflowError(error);
    } finally {
        regionalIndustryMapLoading.value = false;
        nextTick(renderRegionalIndustryMapInline);
    }
}

async function loadTalentDemandMap() {
    const endpoint = getTalentDemandMapEndpoint();
    talentDemandMapLoading.value = true;
    talentDemandMapError.value = '';
    nextTick(renderTalentDemandMapInline);
    try {
        const response = await fetch(`${endpoint}?t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as TalentDemandMapResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '人才需求总量地图数据查询失败');
        talentDemandMapData.value = payload.data;
    } catch (error) {
        talentDemandMapError.value = normalizeWorkflowError(error);
    } finally {
        talentDemandMapLoading.value = false;
        nextTick(renderTalentDemandMapInline);
    }
}

async function loadSchoolMajorMap() {
    schoolMajorMapLoading.value = true;
    schoolMajorMapError.value = '';
    nextTick(renderSchoolMajorMapInline);
    try {
        const loadOne = async (majorId: number): Promise<SchoolMajorMapData> => {
            const url = new URL(getRegionApiEndpoint('/api/school-major-map'), window.location.origin);
            if (majorId > 0) url.searchParams.set('major_id', String(majorId));
            if (selectedSchoolLevelApiType.value) {
                url.searchParams.set('school_level', selectedSchoolLevelApiType.value);
            }
            url.searchParams.set('t', String(Date.now()));
            const response = await fetch(url.toString());
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const payload = (await response.json()) as SchoolMajorMapResponse;
            if (!payload.success || !Array.isArray(payload.provinces)) throw new Error(payload.error || '院校专业建设地图数据查询失败');
            return normalizeSchoolMajorMap(payload);
        };
        if (selectedSchoolMajorId.value > 0) {
            const data = await loadOne(selectedSchoolMajorId.value);
            schoolMajorMapData.value = { ...data, majors: schoolMajorSelectableOptions.value };
        } else if (selectedSchoolLevel.value === '全层次') {
            const data = await loadOne(0);
            schoolMajorMapData.value = {
                ...data,
                majors: [
                    { ...schoolMajorSelectableOptions.value[0], schoolCount: data.nationalTotal },
                    ...LOW_ALTITUDE_SCHOOL_MAJORS.map(major => {
                        const liveMajor = data.majors.find(item => item.id === major.id && item.title === major.title);
                        return liveMajor ? { ...major, schoolCount: liveMajor.schoolCount } : major;
                    })
                ]
            };
        } else {
            const aggregateMajors = selectedSchoolLevelMajors.value;
            const maps = await Promise.all(aggregateMajors.map(major => loadOne(major.id)));
            schoolMajorMapData.value = mergeSchoolMajorMaps(
                maps,
                [
                    { ...schoolMajorSelectableOptions.value[0], schoolCount: maps.reduce((sum, item) => sum + item.nationalTotal, 0) },
                    ...aggregateMajors
                ],
                `${selectedSchoolLevel.value}全部专业`
            );
        }
    } catch (error) {
        schoolMajorMapError.value = normalizeWorkflowError(error);
        schoolMajorMapData.value = fallbackSchoolMajorMap;
    } finally {
        schoolMajorMapLoading.value = false;
        nextTick(renderSchoolMajorMapInline);
    }
}

async function loadRegionalMajorMatchAnalysis() {
    const requestId = ++regionalMajorMatchAnalysisRequestId;
    regionalMajorMatchAnalysisLoading.value = true;
    regionalMajorMatchAnalysisError.value = '';
    try {
        const response = await fetch(getRegionApiEndpoint('/api/regional-major-match-analysis'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json; charset=utf-8' },
            body: JSON.stringify({ analysisPack: regionalMajorAnalysisPack.value })
        });
        const payload = (await response.json()) as RegionalMajorMatchAnalysisResponse;
        if (!response.ok || !payload.ok || !payload.data) {
            throw new Error(payload.error || `HTTP ${response.status}`);
        }
        if (requestId === regionalMajorMatchAnalysisRequestId) {
            regionalMajorMatchAnalysis.value = payload.data;
        }
    } catch (error) {
        if (requestId === regionalMajorMatchAnalysisRequestId) {
            regionalMajorMatchAnalysisError.value = normalizeWorkflowError(error);
        }
    } finally {
        if (requestId === regionalMajorMatchAnalysisRequestId) {
            regionalMajorMatchAnalysisLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadNationalMajorMatchAnalysis() {
    const requestId = ++nationalMajorMatchAnalysisRequestId;
    nationalMajorMatchAnalysisLoading.value = true;
    nationalMajorMatchAnalysisError.value = '';
    try {
        const response = await fetch(getRegionApiEndpoint('/api/regional-major-match-analysis'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json; charset=utf-8' },
            body: JSON.stringify({ analysisPack: nationalMajorAnalysisPack.value })
        });
        const payload = (await response.json()) as RegionalMajorMatchAnalysisResponse;
        if (!response.ok || !payload.ok || !payload.data) {
            throw new Error(payload.error || `HTTP ${response.status}`);
        }
        if (requestId === nationalMajorMatchAnalysisRequestId) {
            nationalMajorMatchAnalysis.value = payload.data;
        }
    } catch (error) {
        if (requestId === nationalMajorMatchAnalysisRequestId) {
            nationalMajorMatchAnalysisError.value = normalizeWorkflowError(error);
        }
    } finally {
        if (requestId === nationalMajorMatchAnalysisRequestId) {
            nationalMajorMatchAnalysisLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadRegionalMajorTalentRank() {
    const province = selectedRegionalMajorProvince.value;
    const requestId = ++regionalMajorTalentRankRequestId;
    regionalMajorTalentRankLoading.value = true;
    regionalMajorTalentRankError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/talent-demand-rank'), window.location.origin);
        if (province && province !== '全国') url.searchParams.set('province', province);
        url.searchParams.set('limit', '8');
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as TalentDemandRankResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '岗位需求排名查询失败');
        if (requestId === regionalMajorTalentRankRequestId) {
            regionalMajorTalentRankData.value = normalizeTalentDemandRankData({
                ...payload.data,
                scope: {
                    province,
                    city: null
                }
            });
        }
    } catch (error) {
        if (requestId === regionalMajorTalentRankRequestId) {
            regionalMajorTalentRankError.value = normalizeWorkflowError(error);
            regionalMajorTalentRankData.value = {
                ...fallbackTalentDemandRank,
                scope: { province: province || fallbackTalentDemandRank.scope.province, city: null }
            };
        }
    } finally {
        if (requestId === regionalMajorTalentRankRequestId) {
            regionalMajorTalentRankLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

function handleSchoolMajorChange() {
    const allowedIds = new Set(schoolMajorSelectableOptions.value.map(major => major.id));
    if (!allowedIds.has(selectedSchoolMajorId.value)) selectedSchoolMajorId.value = 0;
    nationalMajorMatchAnalysis.value = null;
    nationalMajorMatchAnalysisError.value = '';
    regionalMajorMatchAnalysis.value = null;
    regionalMajorMatchAnalysisError.value = '';
    loadSchoolMajorMap();
}

function handleRegionalMajorAnalysisProvinceChange() {
    regionalMajorMatchAnalysis.value = null;
    regionalMajorMatchAnalysisError.value = '';
    loadRegionalMajorTalentRank();
}

function loadSampleDataModules(refreshIndustryChain = false) {
    loadSampleDistribution();
    loadIndustryChain(refreshIndustryChain);
    loadRegionalIndustryMap();
    loadTalentDemandMap();
    loadSchoolMajorMap();
}

function escapeHtmlForExport(text: string): string {
    return String(text || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function buildNationalIndustryTableHtml(): string {
    const provinces = regionalIndustryMapData.value?.provinces || [];
    const savedScopes = savedEnterpriseTypeDownloadScopes.value;
    const selectedKeys = savedScopes.includes('全国') ? [] : savedScopes.map(provinceDataKey);
    const filteredProvinces = selectedKeys.length
        ? provinces.filter(item => selectedKeys.includes(provinceDataKey(item.province)))
        : provinces;
    const sorted = [...filteredProvinces].sort((a, b) => {
        const aIndex = selectedKeys.indexOf(provinceDataKey(a.province));
        const bIndex = selectedKeys.indexOf(provinceDataKey(b.province));
        return aIndex - bIndex || b.count - a.count;
    });
    const total = regionalIndustryMapData.value?.total || 0;
    const generatedAt = regionalIndustryMapData.value?.generatedAt || '';
    const provinceBlocks = sorted.length
        ? sorted
              .map((item, provinceIndex) => {
                  const types = (item.enterpriseTypes || [])
                      .filter(t => t.count > 0)
                      .sort((a, b) => b.count - a.count)
                      .slice(0, 6);
                  const typeRows = types.length
                      ? types
                            .map((type, typeIndex) => {
                                const nationalPercent = total ? (type.count / total) * 100 : 0;
                                return `<tr><td>${typeIndex + 1}</td><td>${escapeHtmlForExport(type.category)}</td><td>${type.count.toLocaleString('zh-CN')}</td><td>${type.percent.toFixed(2)}%</td><td>${nationalPercent.toFixed(2)}%</td></tr>`;
                            })
                            .join('')
                      : '<tr><td colspan="5" class="export-empty-row">暂无企业类型构成数据</td></tr>';
                  return `<section class="export-province-type-block"><div class="export-province-type-head"><strong>${provinceIndex + 1}. ${escapeHtmlForExport(item.province)}</strong><span>样本企业 ${item.count.toLocaleString('zh-CN')} 家</span><span>占全国 ${item.percent.toFixed(2)}%</span></div><table class="export-table export-table--province-types"><thead><tr><th>序号</th><th>企业类型</th><th>类型企业数（家）</th><th>省内占比</th><th>全国占比</th></tr></thead><tbody>${typeRows}</tbody></table></section>`;
              })
              .join('')
        : '<div class="export-empty-row">暂无所选地区样本数据。</div>';
    const meta = total
        ? `<div class="export-table-meta">数据来源：锐思数据库，样本企业 ${total.toLocaleString('zh-CN')} 家${generatedAt ? `，更新时间 ${escapeHtmlForExport(generatedAt)}` : ''}。本表按下载内容下拉框所选地区生成，企业类型按省内命中数量由高到低排列，取前 6 项；省内占比为该类型占本省样本企业比例，全国占比为该类型企业数占全国样本企业比例。</div>`
        : '';
    return `<div class="export-table-block export-table-block--province-types"><h5 class="export-table-title">图1-3替代表 · 全国 31 省份样本企业类型构成占比</h5>${meta}<div class="export-province-type-grid">${provinceBlocks}</div></div>`;
}

function buildShaanxiCitiesTableHtml(): string {
    const cityOrder = ['西安市', '铜川市', '宝鸡市', '咸阳市', '渭南市', '延安市', '汉中市', '榆林市', '安康市', '商洛市'];
    const rows = cityOrder
        .map((city, index) => {
            const content = cityLowAltitudeFeatures[city] || '暂无详细样本';
            return `<tr><td>${index + 1}</td><td>${escapeHtmlForExport(city)}</td><td>${escapeHtmlForExport(content)}</td></tr>`;
        })
        .join('');
    const provinceIntro = provinceLowAltitudeFeatures['陕西省'] || '';
    const meta = provinceIntro
        ? `<div class="export-table-meta"><strong>陕西省整体概况</strong>：${escapeHtmlForExport(provinceIntro)}</div>`
        : '';
    return `<div class="export-table-block"><h5 class="export-table-title">区域背景替代表 · 陕西省各地市低空经济产业情况</h5>${meta}<table class="export-table export-table--shaanxi"><thead><tr><th>序号</th><th>地区名</th><th>产业情况</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function buildProvinceSummaryTableHtml(): string {
    const provinces = regionalIndustryMapData.value?.provinces || [];
    const provinceMap = new Map<string, RegionalIndustryProvince>();
    provinces.forEach(item => {
        provinceMap.set(item.province, item);
        provinceMap.set(provinceDataKey(item.province), item);
    });
    const provinceList = PROVINCE_DOWNLOAD_OPTIONS.filter(opt => opt.value !== '全国');
    const rows = provinceList
        .map((opt, index) => {
            if (opt.value === '陕西省') {
                const intro = provinceLowAltitudeFeatures[opt.value] || '';
                return `<tr><td>${index + 1}</td><td>${escapeHtmlForExport(opt.value)}</td><td>${escapeHtmlForExport(intro || '暂无详细样本')}</td></tr>`;
            }
            const data = provinceMap.get(opt.value) || provinceMap.get(provinceDataKey(opt.value));
            if (!data) {
                return `<tr><td>${index + 1}</td><td>${escapeHtmlForExport(opt.value)}</td><td class="export-empty-row">暂无详细样本</td></tr>`;
            }
            const types = (data.enterpriseTypes || [])
                .filter(t => t.count > 0)
                .sort((a, b) => b.count - a.count)
                .slice(0, 6)
                .map(t => `${escapeHtmlForExport(t.category)}（${t.count.toLocaleString('zh-CN')}家 / ${t.percent.toFixed(2)}%）`)
                .join('；');
            const summary = `样本企业 ${data.count.toLocaleString('zh-CN')} 家，占全国 ${data.percent.toFixed(2)}%。主要产业类型：${types || '—'}。`;
            return `<tr><td>${index + 1}</td><td>${escapeHtmlForExport(opt.value)}</td><td>${summary}</td></tr>`;
        })
        .join('');
    return `<div class="export-table-block"><h5 class="export-table-title">区域背景替代表 · 全国 31 省份产业情况摘要</h5><table class="export-table export-table--shaanxi"><thead><tr><th>序号</th><th>地区名</th><th>产业情况</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function buildSingleProvinceTableHtml(province: string): string {
    if (province === '陕西省') return buildShaanxiCitiesTableHtml();
    const data = (regionalIndustryMapData.value?.provinces || []).find(item => item.province === province || provinceDataKey(item.province) === provinceDataKey(province));
    const meta = data
        ? `<div class="export-table-meta">样本企业 ${data.count.toLocaleString('zh-CN')} 家，占全国 ${data.percent.toFixed(2)}%。</div>`
        : '';
    const fallback = `<tr><td colspan="3" class="export-empty-row">${escapeHtmlForExport(province)} 暂无详细样本市区数据，可参考全国 31 省份汇总表。</td></tr>`;
    return `<div class="export-table-block"><h5 class="export-table-title">区域背景替代表 · ${escapeHtmlForExport(province)} 地市级产业情况</h5>${meta}<table class="export-table export-table--shaanxi"><thead><tr><th>序号</th><th>地区名</th><th>产业情况</th></tr></thead><tbody>${fallback}</tbody></table></div>`;
}

function buildRegionalBackgroundTableHtml(scope: string): string {
    if (scope === '全国') return buildProvinceSummaryTableHtml();
    return buildSingleProvinceTableHtml(scope);
}

function formatExportDateStamp(): string {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, '0');
    const d = String(now.getDate()).padStart(2, '0');
    return `${y}${m}${d}`;
}

async function triggerReportDownload(scopeOverride?: string[]): Promise<void> {
    const sourceScopes = scopeOverride || regionalDownloadScopes.value;
    const scopes = [...sourceScopes];
    const reportRoot = mainRef.value || document.querySelector<HTMLElement>('.report-main');
    if (!reportRoot) {
        window.print();
        return;
    }
    const previousExpandedIndustryNode = expandedIndustryNode.value;
    exportingReport.value = true;
    const nationalHosts = Array.from(reportRoot.querySelectorAll<HTMLElement>('.regional-industry-map-host'));
    const shaanxiHosts = Array.from(reportRoot.querySelectorAll<HTMLElement>('.regional-map-host:not(.regional-industry-map-host)'));
    const insertedNationalPlaceholders: HTMLElement[] = [];
    const insertedShaanxiPlaceholders: HTMLElement[] = [];
    const nationalTableHtml = buildNationalIndustryTableHtml();
    const shaanxiTableHtml = scopes.map(buildRegionalBackgroundTableHtml).join('');
    nationalHosts.forEach(host => {
        const placeholder = document.createElement('div');
        placeholder.className = 'export-print-table-host';
        placeholder.innerHTML = nationalTableHtml;
        host.parentElement?.insertBefore(placeholder, host);
        host.dataset.exportHidden = '1';
        insertedNationalPlaceholders.push(placeholder);
    });
    shaanxiHosts.forEach(host => {
        const placeholder = document.createElement('div');
        placeholder.className = 'export-print-table-host';
        placeholder.innerHTML = shaanxiTableHtml;
        host.parentElement?.insertBefore(placeholder, host);
        host.dataset.exportHidden = '1';
        insertedShaanxiPlaceholders.push(placeholder);
    });
    const downloadBars = Array.from(reportRoot.querySelectorAll<HTMLElement>('.export-download-bar'));
    downloadBars.forEach(bar => bar.classList.add('export-hidden-on-print'));
    document.body.classList.add('exporting-report');
    const originalTitle = document.title;
    const scopeSuffix = scopes.length === 1 ? scopes[0] : '多区域';
    document.title = `无人机应用技术专业人才需求调研报告-${scopeSuffix}-${formatExportDateStamp()}`;
    let cleaned = false;
    const cleanup = () => {
        if (cleaned) return;
        cleaned = true;
        exportingReport.value = false;
        expandedIndustryNode.value = previousExpandedIndustryNode;
        document.body.classList.remove('exporting-report');
        insertedNationalPlaceholders.forEach(node => node.remove());
        insertedShaanxiPlaceholders.forEach(node => node.remove());
        nationalHosts.forEach(host => { delete host.dataset.exportHidden; });
        shaanxiHosts.forEach(host => { delete host.dataset.exportHidden; });
        downloadBars.forEach(bar => bar.classList.remove('export-hidden-on-print'));
        document.title = originalTitle;
        window.removeEventListener('afterprint', cleanup);
    };
    window.addEventListener('afterprint', cleanup);
    try {
        await nextTick();
        window.print();
    } finally {
        setTimeout(cleanup, 600);
    }
}

function saveRegionalDownloadScopes(): void {
    savedRegionalDownloadScopes.value = [...regionalDownloadScopes.value];
    regionalDownloadPanelOpen.value = false;
    nextTick(renderRegionalBackgroundMap);
}

function saveEnterpriseTypeDownloadScopes(): void {
    savedEnterpriseTypeDownloadScopes.value = [...enterpriseTypeDownloadScopes.value];
    enterpriseTypeDownloadPanelOpen.value = false;
    nextTick(renderRegionalIndustryMapInline);
}

function resetRegionalDownloadScopesDraft(): void {
    regionalDownloadScopes.value = [...savedRegionalDownloadScopes.value];
}

function resetEnterpriseTypeDownloadScopesDraft(): void {
    enterpriseTypeDownloadScopes.value = [...savedEnterpriseTypeDownloadScopes.value];
}

function downloadFullReport(): void {
    triggerReportDownload(savedRegionalDownloadScopes.value);
}

async function runPolicyWorkflowFallback(reason: string) {
    workflowSource?.close();
    workflowSource = null;
    if (workflowFallbackTimer !== null) {
        window.clearTimeout(workflowFallbackTimer);
        workflowFallbackTimer = null;
    }
    updateWorkflowStep('generate', 'running', reason);
    updateWorkflowStep('clean', 'queued', '等待内容生成完成');
    loadSampleDataModules(true);
    const endpoint = getMacroBackgroundEndpoint();
    livePolicyLoading.value = true;
    livePolicyError.value = '';
    try {
        const response = await fetch(`${endpoint}?refresh=1&t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'Policy service failed');
        updateWorkflowStep('generate', 'done', '内容生成完成');
        updateWorkflowStep('clean', 'done', `清洗完成，保留 ${payload.data?.policyCount || 0} 条`);
        updateWorkflowStep('layout', 'done', '排版整理完成');
        updateWorkflowStep('present', 'done', '页面呈现完成');
        liveMacroParagraphs.value = payload.data?.paragraphs || [];
        liveMacroPolicyTables.value = payload.data?.policyTables || [];
        loadSampleDataModules(true);
    } catch (error) {
        livePolicyError.value = normalizeWorkflowError(error);
        workflowSteps.value = workflowSteps.value.map(step => ({ ...step, status: 'error', message: livePolicyError.value }));
    } finally {
        livePolicyLoading.value = false;
        nextTick(updateActiveSection);
    }
}

function runPolicyWorkflow() {
    const streamEndpoint = getMacroBackgroundStreamEndpoint();

    workflowSource?.close();
    workflowSteps.value = createWorkflowSteps();
    updateWorkflowStep('generate', 'running', '正在连接工作流服务');
    livePolicyLoading.value = true;
    livePolicyError.value = '';
    liveMacroParagraphs.value = [];
    liveMacroPolicyTables.value = [];
    loadSampleDataModules(true);

    if (!('EventSource' in window)) {
        runPolicyWorkflowFallback('浏览器不支持流式状态，已切换为普通完整工作流');
        return;
    }

    let hasStreamMessage = false;
    if (workflowFallbackTimer !== null) window.clearTimeout(workflowFallbackTimer);
    workflowFallbackTimer = window.setTimeout(() => {
        if (!hasStreamMessage && livePolicyLoading.value) {
            runPolicyWorkflowFallback('未收到流式状态，已切换为普通完整工作流');
        }
    }, 3000);

    workflowSource = new EventSource(`${streamEndpoint}?refresh=1&t=${Date.now()}`);
    workflowSource.onmessage = event => {
        hasStreamMessage = true;
        if (workflowFallbackTimer !== null) {
            window.clearTimeout(workflowFallbackTimer);
            workflowFallbackTimer = null;
        }
        const message = JSON.parse(event.data);
        if (['generate', 'clean', 'layout', 'present'].includes(message.step)) {
            updateWorkflowStep(message.step, message.status, message.message || '');
        }
        if (message.step === 'present' && message.status === 'done') {
            liveMacroParagraphs.value = message.payload?.paragraphs || [];
            liveMacroPolicyTables.value = message.payload?.policyTables || [];
            loadSampleDataModules(true);
        }
        if (message.step === 'done') {
            livePolicyLoading.value = false;
            workflowSource?.close();
            workflowSource = null;
            if (workflowFallbackTimer !== null) {
                window.clearTimeout(workflowFallbackTimer);
                workflowFallbackTimer = null;
            }
            nextTick(updateActiveSection);
        }
        if (message.step === 'error') {
            livePolicyError.value = message.message || '工作流运行失败';
            workflowSteps.value = workflowSteps.value.map(step =>
                step.status === 'done' ? step : { ...step, status: 'error', message: livePolicyError.value }
            );
            livePolicyLoading.value = false;
            workflowSource?.close();
            workflowSource = null;
            if (workflowFallbackTimer !== null) {
                window.clearTimeout(workflowFallbackTimer);
                workflowFallbackTimer = null;
            }
        }
    };
    workflowSource.onerror = () => {
        if (!hasStreamMessage) {
            runPolicyWorkflowFallback('流式工作流连接失败，已切换为普通完整工作流');
            return;
        }
        livePolicyError.value = '流式工作流连接中断';
        updateWorkflowStep('present', 'error', livePolicyError.value);
        livePolicyLoading.value = false;
    };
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

function handleRegionalDownloadOutsideClick(event: MouseEvent) {
    const target = event.target;
    if (!(target instanceof Node)) return;
    const panels = Array.from(document.querySelectorAll('[data-regional-download-panel]'));
    if (panels.some(panel => panel.contains(target))) return;
    resetRegionalDownloadScopesDraft();
    resetEnterpriseTypeDownloadScopesDraft();
    regionalDownloadPanelOpen.value = false;
    enterpriseTypeDownloadPanelOpen.value = false;
}

function toggleRegionalDownloadPanel(panel: 'regional-background' | 'enterprise-type' = 'regional-background'): void {
    const targetPanelOpen = panel === 'regional-background' ? regionalDownloadPanelOpen : enterpriseTypeDownloadPanelOpen;
    const otherPanelOpen = panel === 'regional-background' ? enterpriseTypeDownloadPanelOpen : regionalDownloadPanelOpen;
    if (!targetPanelOpen.value) {
        if (panel === 'regional-background') resetRegionalDownloadScopesDraft();
        else resetEnterpriseTypeDownloadScopesDraft();
        targetPanelOpen.value = true;
        otherPanelOpen.value = false;
        return;
    }
    if (panel === 'regional-background') resetRegionalDownloadScopesDraft();
    else resetEnterpriseTypeDownloadScopesDraft();
    targetPanelOpen.value = false;
}

onMounted(() => {
    mainRef.value?.addEventListener('scroll', updateActiveSection, { passive: true });
    document.addEventListener('mousedown', handleRegionalDownloadOutsideClick);
    updateActiveSection();
    nextTick(renderRegionalBackgroundMap);
    nextTick(renderRegionalIndustryMapInline);
    nextTick(renderTalentDemandMapInline);
    nextTick(renderSchoolMajorMapInline);
    loadPolicyStoreFromJson();
    loadSurveyPurpose();
    loadSampleDataModules();
    selectedRegionalMajorAnalysisProvince.value = regionalMajorAnalysisProvinceOptions.value[0] || '';
    loadRegionalMajorTalentRank();
    loadProvinceOptions();
    loadRegionProjects(false);
    loadTalentDemandRank();
    loadEducationDistribution();
    loadExperienceDistribution();
    loadRecruitmentPainpoint();
    loadGraduateSkillGap();
    loadUrgentTalentTypes();
    loadSalaryDistribution();
    loadSalaryTier();
    loadAllDifyContent();
});

watch(
    reportSections,
    () => {
        nextTick(renderRegionalBackgroundMap);
        nextTick(renderRegionalIndustryMapInline);
        nextTick(renderTalentDemandMapInline);
        nextTick(renderSchoolMajorMapInline);
    },
    { flush: 'post' }
);

watch(selectedSchoolLevel, () => {
    selectedSchoolMajorId.value = 0;
    nationalMajorMatchAnalysis.value = null;
    nationalMajorMatchAnalysisError.value = '';
    regionalMajorMatchAnalysis.value = null;
    regionalMajorMatchAnalysisError.value = '';
    loadSchoolMajorMap();
});

watch(regionalMajorAnalysisProvinceOptions, options => {
    if (!options.length) return;
    if (!selectedRegionalMajorAnalysisProvince.value || !options.includes(selectedRegionalMajorAnalysisProvince.value)) {
        selectedRegionalMajorAnalysisProvince.value = options[0];
        loadRegionalMajorTalentRank();
    }
});

watch([selectedRegionalMajorAnalysisProvince, regionalMajorTalentRankData, regionalIndustryMapData], () => {
    nationalMajorMatchAnalysis.value = null;
    nationalMajorMatchAnalysisError.value = '';
    regionalMajorMatchAnalysis.value = null;
    regionalMajorMatchAnalysisError.value = '';
});

onBeforeUnmount(() => {
    mainRef.value?.removeEventListener('scroll', updateActiveSection);
    document.removeEventListener('mousedown', handleRegionalDownloadOutsideClick);
    workflowSource?.close();
    disposeRegionalMapInteractions();
});
</script>

<style scoped lang="scss">
@font-face {
    font-family: "HarmonyOS Sans SC";
    src: url("./assets/fonts/HarmonyOS_Sans_SC_Regular.ttf") format("truetype");
    font-style: normal;
    font-weight: 400;
    font-display: swap;
}

@font-face {
    font-family: "HarmonyOS Sans SC";
    src: url("./assets/fonts/HarmonyOS_Sans_SC_Medium.ttf") format("truetype");
    font-style: normal;
    font-weight: 500 900;
    font-display: swap;
}

.talent-report-page {
    display: grid;
    grid-template-columns: 450px minmax(0, 1fr);
    height: 100vh;
    overflow: hidden;
    background: #ffffff;
    color: #0f1826;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", "PingFang SC", Arial, sans-serif;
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
    color: #000000;
    font-size: 20px;
    font-weight: 900;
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
    font-size: 15px;
    font-weight: 400;
    line-height: 1.5;
    text-align: justify;
    text-indent: 2em;
}
.sample-province-chart {
    margin: 20px 0 24px;
    padding: 0;
    border-top: 2px solid #20384f;
    border-bottom: 1px solid #c9d4df;
    background: transparent;
}

.sample-province-chart figcaption {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px 16px;
    margin: 0;
    padding: 12px 0 10px;
    border-bottom: 1px solid #d7e0ea;
    color: #0a1728;
    font-weight: 900;
}

.sample-province-chart figcaption span {
    font-size: 17px;
}

.sample-province-chart figcaption small {
    color: #52667f;
    font-size: 12px;
    font-weight: 700;
}

.sample-province-bars {
    display: grid;
    gap: 0;
}

.sample-province-row {
    display: grid;
    grid-template-columns: 104px minmax(120px, 1fr) 72px;
    align-items: center;
    gap: 12px;
    min-height: 34px;
    border-bottom: 1px solid #e1e8f0;
}

.sample-province-row:last-child {
    border-bottom: 0;
}

.sample-province-name,
.sample-province-value {
    color: #12233a;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.25;
}

.sample-province-value {
    color: #244a73;
    text-align: right;
    font-variant-numeric: tabular-nums;
}

.sample-province-track {
    height: 16px;
    overflow: hidden;
    background: #e8f0f7;
}

.sample-province-bar {
    display: block;
    height: 100%;
    background: linear-gradient(90deg, #2678c4 0%, #3fb3da 72%, #7ed9e8 100%);
}
.sample-type-chart {
    margin: 4px 0 24px;
    padding: 0;
    border-top: 2px solid #20384f;
    border-bottom: 1px solid #c9d4df;
    background: transparent;
}

.education-pie-toolbar {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 12px 0 4px;
}

.education-pie-toolbar label {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    color: #41566b;
}

.education-title-select {
    min-width: 200px;
}

.salary-waterfall {
    margin: 16px 0 8px;
    padding: 8px 0 0;
}

.salary-waterfall-main {
    display: flex;
    align-items: stretch;
    gap: 8px;
}

.salary-waterfall-yaxis {
    writing-mode: vertical-rl;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    color: #41566b;
    letter-spacing: 1px;
    flex-shrink: 0;
}

.salary-waterfall-xaxis {
    margin-top: 8px;
    text-align: center;
    font-size: 12px;
    font-weight: 600;
    color: #41566b;
    letter-spacing: 1px;
}

.salary-waterfall-plot {
    flex: 1;
    display: flex;
    align-items: flex-end;
    gap: 12px;
    height: 280px;
    border-bottom: 1px solid #c9d4df;
}

.salary-waterfall-col {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    height: 100%;
}

.salary-waterfall-bar-wrap {
    position: relative;
    width: 100%;
    flex: 1;
}

.salary-waterfall-bar {
    position: absolute;
    left: 12%;
    right: 12%;
    background: #1e3a5f;
    border-radius: 2px 2px 0 0;
}

.salary-waterfall-value {
    position: absolute;
    left: 0;
    right: 0;
    text-align: center;
    font-size: 12px;
    font-weight: 700;
    color: #1e3a5f;
    white-space: nowrap;
}

.salary-waterfall-label {
    margin-top: 6px;
    font-size: 12px;
    color: #41566b;
    white-space: nowrap;
}

.salary-tier-table-wrap {
    margin: 20px 0 8px;
}

.salary-tier-caption {
    margin: 0 0 8px;
    font-size: 13px;
    color: #41566b;
}

.salary-tier-col--title {
    width: 22%;
}

.salary-tier-col--sal {
    width: 19%;
}

.salary-tier-col--grow {
    width: 12%;
}

.salary-tier-col--action {
    width: 9%;
}

.salary-tier-title {
    font-weight: 600;
    color: #1e3a5f;
}

.sample-type-chart figcaption {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px 16px;
    margin: 0;
    padding: 12px 0 10px;
    border-bottom: 1px solid #d7e0ea;
    color: #0a1728;
    font-weight: 900;
}

.sample-type-chart figcaption span {
    font-size: 17px;
}

.sample-type-chart figcaption small {
    color: #52667f;
    font-size: 12px;
    font-weight: 700;
}

.sample-type-pie-layout {
    display: grid;
    grid-template-columns: 220px minmax(320px, 1fr);
    align-items: center;
    gap: 24px;
    padding: 18px 0 4px;
}

.sample-type-pie {
    position: relative;
    width: 210px;
    aspect-ratio: 1;
    border-radius: 50%;
}

.sample-type-pie::after {
    position: absolute;
    inset: 45px;
    content: '';
    border-radius: inherit;
    background: #ffffff;
}

.sample-type-pie-core {
    position: absolute;
    inset: 0;
    z-index: 1;
    display: grid;
    place-content: center;
    text-align: center;
}

.sample-type-pie-core strong {
    color: #0c3158;
    font-size: 28px;
    font-weight: 900;
    line-height: 1;
}

.sample-type-pie-core span {
    margin-top: 7px;
    color: #52667f;
    font-size: 13px;
    font-weight: 800;
}

.sample-type-legend {
    display: grid;
    gap: 0;
    border-top: 1px solid #e1e8f0;
}

.sample-type-item {
    display: grid;
    grid-template-columns: 12px minmax(130px, 1fr) 78px 66px;
    align-items: center;
    gap: 10px;
    min-height: 34px;
    border-bottom: 1px solid #e1e8f0;
}

.sample-type-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
}

.sample-type-name,
.sample-type-count,
.sample-type-percent {
    color: #12233a;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.25;
}

.sample-type-count,
.sample-type-percent {
    color: #244a73;
    text-align: right;
    font-variant-numeric: tabular-nums;
}

.industry-chain-explorer {
    margin: 6px 0 28px;
    padding: 0;
    border-top: 2px solid #20384f;
    border-bottom: 1px solid #c9d4df;
    background: transparent;
}

.industry-chain-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    padding: 12px 0 10px;
    border-bottom: 1px solid #d7e0ea;
}

.industry-chain-head h5 {
    margin: 0 0 4px;
    color: #000000;
    font-size: 17px;
    font-weight: 900;
    line-height: 1.35;
}

.industry-chain-head p {
    margin: 0;
    color: #52667f;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.45;
}

.industry-chain-actions {
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: 10px;
}

.industry-chain-head button {
    flex: 0 0 auto;
    min-width: 92px;
    height: 32px;
    border: 1px solid #9db8d5;
    border-radius: 6px;
    background: #ffffff;
    color: #183858;
    font-size: 13px;
    font-weight: 900;
    cursor: pointer;
}

.industry-chain-head button:hover:not(:disabled) {
    border-color: #2678c4;
    color: #0f5d9f;
}

.industry-chain-head button:disabled {
    cursor: wait;
    opacity: 0.64;
}

.industry-chain-message {
    padding: 28px 0;
    color: #52667f;
    font-size: 14px;
    font-weight: 800;
    text-align: center;
}

.industry-chain-message.error {
    color: #a73535;
}

.industry-chain-body {
    padding: 14px 0 16px;
}

.industry-chain-summary {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px;
    margin-bottom: 14px;
}

.industry-chain-summary span {
    min-height: 34px;
    padding: 8px 10px;
    border-left: 3px solid #2678c4;
    background: #f2f6fa;
    color: #19324b;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.25;
}

.industry-chain-layers {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
    align-items: start;
}

.industry-chain-skeleton {
    pointer-events: none;
    user-select: none;
}

.industry-chain-skeleton .industry-chain-summary {
    margin-bottom: 14px;
}

.industry-chain-layer-head--skeleton {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 12px;
    padding: 14px 16px;
    background: #eaf1fb;
    border-bottom: 1px solid #d5e2f0;
}

.industry-chain-node--skeleton {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 11px 14px;
    border-top: 1px solid #eef2f7;
}

.industry-chain-node--skeleton:first-child {
    border-top: 0;
}

.skeleton-pill {
    display: inline-block;
    height: 10px;
    min-width: 60px;
    flex: 0 0 auto;
    border-radius: 999px;
    background: linear-gradient(90deg, #e6edf6 0%, #f3f7fb 50%, #e6edf6 100%);
    background-size: 200% 100%;
    animation: skeleton-shimmer 1.4s ease-in-out infinite;
}

.skeleton-pill--narrow {
    min-width: 44px;
    height: 9px;
}

.skeleton-pill--strong {
    min-width: 80px;
    height: 14px;
}

.skeleton-pill--name {
    flex: 1 1 auto;
    min-width: 120px;
    max-width: 60%;
    height: 11px;
}

.skeleton-pill--count {
    flex: 0 0 auto;
    min-width: 48px;
    height: 11px;
}

.industry-chain-skeleton-hint {
    margin: 14px 0 0;
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
    text-align: center;
}

@keyframes skeleton-shimmer {
    0% {
        background-position: 200% 0;
    }
    100% {
        background-position: -200% 0;
    }
}

.dify-content {
    margin: 12px 0 18px;
    font-size: 15px;
    line-height: 1.85;
    color: #1f2937;
}

.dify-content .dify-heading {
    margin: 18px 0 10px;
    color: #0f172a;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.4;
}

.dify-content .dify-heading-5 {
    color: #020a16;
    font-size: 17px;
    font-weight: 700;
}

.dify-content .dify-heading-6 {
    color: #020a16;
    font-size: 16px;
    font-weight: 700;
}

.dify-content .dify-heading-2 {
    color: #020a16;
    font-size: 20px;
    font-weight: 700;
}

.dify-content .dify-heading-3 {
    color: #020a16;
    font-size: 18px;
    font-weight: 700;
}

.dify-content .dify-heading-4 {
    color: #020a16;
    font-size: 16px;
    font-weight: 700;
}

.dify-content .dify-paragraph {
    margin: 0 0 13px;
    color: #020a16;
    font-size: 15px;
    font-weight: 400;
    line-height: 1.5;
    text-align: justify;
    text-indent: 2em;
}

.dify-content .dify-image {
    display: block;
    margin: 12px auto;
    max-width: 420px;
    width: 100%;
    height: auto;
    border-radius: 6px;
    border: 1px solid #e2e8f0;
    background: #f8fafc;
}

#logistics-delivery .dify-content .dify-image {
    max-width: 300px;
}

.dify-content .dify-image {
    margin-left: auto;
    margin-right: auto;
}

.dify-content .dify-list {
    margin: 6px 0 14px;
    padding-left: 1.6em;
    list-style: disc;
}

.dify-content .dify-list-item {
    margin: 4px 0;
    color: #020a16;
    font-size: 15px;
    font-weight: 400;
    line-height: 1.55;
}

.dify-content code {
    padding: 0 4px;
    background: #f1f5f9;
    border-radius: 3px;
    font-family: 'Consolas', 'Microsoft YaHei Mono', monospace;
    font-size: 0.92em;
}

.dify-content--loading {
    padding: 16px;
    border: 1px dashed #cbd5e1;
    border-radius: 8px;
    background: #fbfdff;
}

.dify-loading-hint {
    margin: 0 0 12px;
    color: #475569;
    font-size: 13px;
}

.dify-skeleton {
    display: flex;
    flex-direction: column;
    gap: 10px;
}

.dify-skeleton-line {
    display: block;
    width: 100%;
    height: 12px;
}

.dify-skeleton-line--heading {
    width: 30%;
    height: 16px;
}

.dify-skeleton-line--short {
    width: 65%;
}

.dify-content--error {
    padding: 12px 14px;
    border: 1px solid #fde68a;
    border-radius: 6px;
    background: #fffbeb;
    color: #92400e;
}

.industry-chain-layer {
    position: relative;
    min-width: 0;
    border: 1px dashed #b7c8d8;
    background: #fbfdff;
}

.industry-chain-layer.active {
    border-style: solid;
    border-color: #2678c4;
    box-shadow: 0 12px 24px rgba(32, 72, 108, 0.1);
}

.industry-chain-layer-head {
    position: relative;
    min-height: 70px;
    border-bottom: 1px solid #d6e1eb;
    background: #2f77bd;
    color: #ffffff;
}

.industry-chain-layer-title {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: start;
    width: 100%;
    gap: 4px 10px;
    min-height: 70px;
    padding: 10px 12px 28px;
    border: 0;
    background: transparent;
    color: #ffffff;
    text-align: left;
    cursor: pointer;
}

.industry-chain-layer-title span {
    font-size: 16px;
    font-weight: 900;
}

.industry-chain-layer-title strong {
    font-size: 15px;
    font-weight: 900;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}

.industry-chain-layer-title small {
    grid-column: 1 / -1;
    color: rgba(255, 255, 255, 0.84);
    font-size: 12px;
    font-weight: 800;
}

.industry-chain-nodes {
    display: grid;
    gap: 8px;
    padding: 10px;
}

.industry-chain-download-toggle {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 32px;
    padding: 5px 8px;
    border: 1px solid #9db8d5;
    border-radius: 4px;
    background: #ffffff;
    color: #183858;
    font-size: 12px;
    font-weight: 800;
    line-height: 1;
    cursor: pointer;
    user-select: none;
}

.industry-chain-download-toggle input {
    width: 13px;
    height: 13px;
    margin: 0;
    accent-color: #2678c4;
}

.industry-chain-node {
    border: 1px solid #bdd0e2;
    background: #ffffff;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.industry-chain-node.expanded {
    border-color: #1f5f98;
    box-shadow: 0 0 0 1px rgba(31, 95, 152, 0.28);
}

.industry-chain-node > button {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    width: 100%;
    gap: 10px;
    min-height: 38px;
    padding: 8px 10px;
    border: 0;
    background: transparent;
    color: #17314c;
    text-align: left;
    cursor: pointer;
}

.industry-chain-node > button:hover,
.industry-chain-node > button:focus-visible,
.industry-chain-node.expanded > button {
    background: #edf6ff;
}

.industry-chain-node > button span {
    overflow: hidden;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.3;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.industry-chain-node > button strong {
    color: #245d95;
    font-size: 13px;
    font-weight: 900;
    font-variant-numeric: tabular-nums;
}

.industry-chain-companies {
    display: grid;
    gap: 5px;
    padding: 0 10px 10px;
}

.industry-chain-companies span,
.industry-chain-companies em {
    padding: 6px 8px;
    border-left: 2px solid #75a9d8;
    background: #f5f8fb;
    color: #445a72;
    font-size: 12px;
    font-style: normal;
    font-weight: 800;
    line-height: 1.35;
}

.industry-node-enter-active,
.industry-node-leave-active {
    overflow: hidden;
    transition: max-height 0.22s ease, opacity 0.22s ease;
}

.industry-node-enter-from,
.industry-node-leave-to {
    max-height: 0;
    opacity: 0;
}

.industry-node-enter-to,
.industry-node-leave-from {
    max-height: 220px;
    opacity: 1;
}

.industry-chain-figure {
    margin: 26px 0 30px;
    padding-top: 12px;
    border-top: 2px solid #20384f;
}

.industry-chain-figure > h5 {
    margin: 0 0 12px;
    color: #000000;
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

.industry-chain-stage--downstream .industry-chain-stage-body {
    grid-template-columns: 1fr;
}

/* ── 简化层级:卡片层(上游"关键原材料"/中游"组件制造"/整机)只画一层外框 ── */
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

.industry-chain-stage--upstream .industry-chain-stage-body {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
}

.industry-chain-stage--upstream .industry-chain-card {
    padding: 10px;
}

.industry-chain-stage--upstream .industry-chain-card > h6 {
    margin-bottom: 6px;
    font-size: 13px;
}

/* 中游"组件制造":4 子系统 2x2 */
.industry-chain-stage--midstream .industry-chain-card:first-child .industry-chain-card-groups {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
}

/* 中游"无人机整机":军用/民用 2 列 */
.industry-chain-stage--midstream .industry-chain-card:nth-child(2) .industry-chain-card-groups {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
}

/* 中游整机的末端节点 1 列 */
.industry-chain-stage--midstream .industry-chain-card:nth-child(2) .industry-chain-leaves {
    grid-template-columns: 1fr;
}

/* ── 分组层:取消所有方框,只保留文字小标题(下划线代替框) ── */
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

/* 末端节点容器(grid 默认 2 列;上游 1 列;下游 2x4) */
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
    min-height: 26px;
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

/* ── 末端节点统一样式(横排两行字段) ── */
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

/* 带企业数徽章的末端节点改为竖排 */
.industry-chain-leaves span {
    flex-direction: column;
    gap: 3px;
    white-space: nowrap;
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

/* 下游:8 项应用单列纵排 */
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

/* ── 地面系统:贴底贯穿横条,无外框 ── */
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

.section-level-1 {
    padding-top: 2px;
}

.section-level-1 > h2 {
    margin: 16px 0 6px;
    color: #000000;
    font-size: 31px;
    font-weight: 900;
    line-height: 1.3;
}

.section-level-2 {
    padding-top: 2px;
}

.section-level-2 > h3 {
    margin: 12px 0 14px;
    color: #000000;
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
    color: #000000;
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

.section-level-4 {
    padding-top: 2px;
}

.section-level-4 > h5 {
    margin: 12px 0 8px;
    color: #000000;
    font-size: 16px;
    font-weight: 900;
    line-height: 1.45;
}

.policy-layout-block {
    margin: 18px 0 28px;
}

.policy-layout-block > h4,
.policy-layout-block > h5 {
    margin: 0 0 16px;
    color: #000000;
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

.policy-entry-list {
    margin: 0 0 18px;
}

.policy-entry {
    margin: 0 0 12px;
}

.policy-entry-narrative {
    margin: 0;
    color: #07101e;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.78;
    text-align: justify;
    text-indent: 2em;
}

.policy-source-bubble {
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

.policy-source-bubble > span {
    display: none;
}

.policy-source-bubble:hover,
.policy-source-bubble:focus-visible {
    background: #0a4388;
    box-shadow: 0 0 0 3px rgba(15, 105, 255, 0.16);
}

.policy-source-bubble:focus-visible {
    outline: 2px solid #0f69ff;
    outline-offset: 2px;
}

.regional-map-inline {
    display: block;
    margin: 10px 0 16px;
}

.regional-industry-map-inline {
    display: block;
    margin: 10px 0 18px;
}

.regional-industry-map-status {
    min-height: 22px;
    margin: 0 0 6px;
    color: #64748b;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.5;
}

.regional-map-loading-overlay {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    padding: 16px 24px;
    background: rgba(255, 255, 255, 0.55);
    backdrop-filter: blur(1px);
    pointer-events: none;
    z-index: 4;
}

.regional-map-loading-overlay .regional-map-loading-text {
    padding: 6px 14px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.78);
    color: #f8fafc;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.4px;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.2);
}

.regional-map-loading-overlay .regional-map-loading-spinner {
    width: 16px;
    height: 16px;
    border: 2px solid rgba(15, 105, 255, 0.25);
    border-top-color: #0f69ff;
    border-radius: 50%;
    animation: regional-map-spin 0.9s linear infinite;
}

@keyframes regional-map-spin {
    to { transform: rotate(360deg); }
}

.regional-map-host {
    position: relative;
    width: 100%;
    max-width: none;
    margin: 0;
    background: transparent;
}

.regional-map-host svg {
    display: block;
    width: 100%;
    height: auto;
    min-height: 0;
}

.regional-map-host path {
    cursor: pointer;
    transition: fill 0.52s ease, stroke 0.22s ease, opacity 0.3s ease;
}

.regional-industry-map-host svg {
    min-height: 500px;
}

.school-major-map-block {
    margin-top: 10px;
}

.school-major-map-toolbar {
    display: flex;
    justify-content: center;
    align-items: center;
    flex-direction: row;
    flex-wrap: wrap;
    gap: 12px 18px;
    margin: 16px 0 20px;
    padding: 12px 20px;
    background: #f0f8ff;
    border: 1px solid #c5d9f0;
    border-radius: 8px;
}

.school-major-map-toolbar label {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: #334155;
    font-size: 13px;
    font-weight: 800;
}

.school-major-label {
    font-weight: 600;
    margin-right: 8px;
}

.school-major-map-toolbar .school-major-select {
    min-width: 220px;
    height: 38px;
    font-size: 14px;
}

.school-major-map-status {
    margin: 6px 0 14px;
    color: #475569;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.6;
}

.school-major-map-host svg {
    min-height: 500px;
}

.school-major-data-table-wrap {
    width: min(100%, 920px);
    margin: 14px auto 0;
    overflow-x: auto;
}

.school-major-data-table {
    width: 100%;
    min-width: 480px;
    border-collapse: separate;
    border-spacing: 0;
    color: #334155;
    font-size: 13px;
    text-align: center;
    overflow: hidden;
    border-radius: 8px 8px 0 0;
    box-shadow: 0 0 0 1px #dbe5f1 inset;
}

.school-major-data-table th {
    padding: 13px 12px;
    color: #fff;
    background: #255a91;
    border-right: 1px solid rgba(255, 255, 255, 0.18);
    font-weight: 900;
    white-space: nowrap;
}

.school-major-data-table th:first-child {
    border-top-left-radius: 8px;
}

.school-major-data-table th:last-child {
    border-top-right-radius: 8px;
    border-right: 0;
}

.school-major-data-table td {
    padding: 13px 12px;
    border-right: 1px solid #dbe5f1;
    border-bottom: 1px solid #dbe5f1;
    background: #f8fafc;
    white-space: nowrap;
}

.school-major-data-table tr:nth-child(even) td {
    background: #eef4fb;
}

.school-major-data-table td:last-child {
    border-right: 0;
}

.school-major-data-table td:nth-child(2),
.school-major-data-table .is-summary td:nth-child(2) {
    color: #24364d;
    font-weight: 900;
}

.regional-major-analysis-block {
    width: min(100%, 920px);
    margin: 16px auto 0;
    padding: 16px 18px;
    border: 1px solid #dbe5f1;
    border-radius: 8px;
    background: #f8fbff;
}

.regional-major-analysis-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 12px;
}

.regional-major-analysis-head h5 {
    margin: 0 0 5px;
    color: #13223a;
    font-size: 17px;
    font-weight: 900;
}

.regional-major-analysis-head p {
    margin: 0;
    color: #64748b;
    font-size: 13px;
    font-weight: 700;
}

.regional-major-analysis-controls {
    display: grid;
    grid-template-columns: minmax(160px, 220px) minmax(240px, 1fr);
    gap: 10px;
    margin: 0 0 12px;
}

.regional-major-analysis-controls label {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    gap: 8px;
    min-width: 0;
    padding: 7px 10px;
    border: 1px solid #dbe5f1;
    border-radius: 6px;
    background: #fff;
}

.regional-major-analysis-controls span {
    color: #24364d;
    font-size: 13px;
    font-weight: 900;
    white-space: nowrap;
}

.regional-major-analysis-select {
    min-width: 0;
    width: 100%;
    border: 0;
    outline: 0;
    background: transparent;
    color: #10233d;
    font-size: 13px;
    font-weight: 800;
}

.regional-major-analysis-select:disabled {
    color: #94a3b8;
}

.regional-major-analysis-button {
    flex: 0 0 auto;
    min-width: 96px;
    height: 36px;
    border: 0;
    border-radius: 6px;
    background: #255a91;
    color: #fff;
    font-size: 14px;
    font-weight: 900;
    cursor: pointer;
}

.regional-major-analysis-button:disabled {
    cursor: not-allowed;
    opacity: 0.62;
}

.regional-major-analysis-metrics {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 12px;
}

.regional-major-analysis-metrics span {
    padding: 6px 10px;
    border: 1px solid #dbe5f1;
    border-radius: 6px;
    background: #fff;
    color: #24364d;
    font-size: 13px;
    font-weight: 800;
}

.regional-major-analysis-content p {
    margin: 0 0 10px;
    color: #1f2937;
    font-size: 15px;
    font-weight: 600;
    line-height: 1.85;
    text-align: justify;
    text-indent: 2em;
}

.regional-major-analysis-content p:last-child {
    margin-bottom: 0;
}

.regional-major-analysis-json {
    margin-top: 12px;
    color: #475569;
    font-size: 13px;
    font-weight: 700;
}

.regional-major-analysis-json summary {
    cursor: pointer;
}

.regional-major-analysis-json pre {
    margin: 8px 0 0;
    max-height: 260px;
    overflow: auto;
    padding: 12px;
    border-radius: 6px;
    background: #0f172a;
    color: #e2e8f0;
    font-size: 12px;
    line-height: 1.6;
    white-space: pre-wrap;
}

@media (max-width: 760px) {
    .regional-major-analysis-head,
    .regional-major-analysis-controls {
        grid-template-columns: 1fr;
    }

    .regional-major-analysis-head {
        display: grid;
    }
}

.regional-city-panel {
    max-height: 520px;
    overflow: auto;
    padding: 4px 4px 8px 0;
}

.regional-city-panel h5 {
    margin: 0 0 10px;
    color: #000000;
    font-size: 18px;
    font-weight: 900;
    line-height: 1.45;
}

.regional-city-panel p {
    margin: 0;
    color: #07101e;
    font-size: 15px;
    font-weight: 700;
    line-height: 1.82;
    text-align: justify;
    text-indent: 2em;
}

.regional-map-message {
    margin: 0 0 13px;
    color: #64748b;
    font-size: 15px;
    font-weight: 700;
    line-height: 1.6;
}

:global(.regional-map-tooltip) {
    position: fixed;
    z-index: 8000;
    display: none;
    box-sizing: border-box;
    width: min(520px, calc(100vw - 24px));
    padding: 14px 16px;
    border: 1px solid rgba(148, 163, 184, 0.42);
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.96);
    color: #1e293b;
    font-size: 13px;
    font-weight: 600;
    line-height: 1.68;
    pointer-events: none;
    box-shadow: 0 8px 22px rgba(15, 23, 42, 0.18);
    backdrop-filter: blur(8px);
    transition: max-height 0.32s ease, box-shadow 0.28s ease;
}

:global(.regional-map-tooltip-title) {
    margin-bottom: 6px;
    color: #000000;
    font-size: 14px;
    font-weight: 900;
}

:global(.regional-map-tooltip.is-loading::after) {
    content: '';
    position: absolute;
    top: 12px;
    right: 12px;
    width: 18px;
    height: 18px;
    border: 2px solid rgba(37, 99, 235, 0.16);
    border-top-color: #2563eb;
    border-radius: 999px;
    animation: regional-tooltip-spin 0.8s linear infinite;
}

:global(.regional-map-tooltip.is-expanded) {
    max-height: 520px;
    box-shadow: 0 14px 34px rgba(15, 23, 42, 0.22);
    animation: regional-tooltip-expand 0.32s ease both;
}

:global(.regional-map-tooltip-full) {
    max-height: 430px;
    overflow: auto;
    padding-right: 4px;
    scrollbar-gutter: stable;
}

:global(.regional-industry-tooltip-total) {
    margin-bottom: 8px;
    color: #334155;
    font-weight: 700;
}

:global(.regional-industry-tooltip-total strong) {
    color: #0f172a;
    font-size: 16px;
    font-weight: 900;
}

:global(.regional-industry-tooltip-list) {
    display: grid;
    gap: 5px;
}

:global(.regional-industry-tooltip-row) {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: 10px;
    align-items: center;
    color: #334155;
}

:global(.regional-industry-tooltip-row span) {
    display: inline-flex;
    min-width: 0;
    align-items: center;
    gap: 6px;
}

:global(.regional-industry-tooltip-row i) {
    width: 8px;
    height: 8px;
    flex: 0 0 auto;
    border-radius: 999px;
}

:global(.regional-industry-tooltip-row strong) {
    color: #0f172a;
    font-weight: 900;
    white-space: nowrap;
}

:global(.regional-industry-tooltip-row em) {
    color: #64748b;
    font-style: normal;
    font-weight: 800;
    white-space: nowrap;
}

:global(.regional-industry-tooltip-empty) {
    color: #64748b;
    font-weight: 700;
}

@keyframes regional-tooltip-spin {
    to {
        transform: rotate(360deg);
    }
}

@keyframes regional-tooltip-expand {
    from {
        transform: scaleY(0.82);
        transform-origin: top center;
    }
    to {
        transform: scaleY(1);
        transform-origin: top center;
    }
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

    .export-download-summary {
        flex-basis: 100%;
    }

    .export-download-checkbox-list {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .sample-province-chart {
        margin-right: -2px;
        margin-left: -2px;
    }

    .sample-province-row {
        grid-template-columns: 86px minmax(92px, 1fr) 62px;
        gap: 8px;
    }

    .sample-province-name,
    .sample-province-value {
        font-size: 12px;
    }
    .sample-type-pie-layout {
        grid-template-columns: 1fr;
        justify-items: center;
        gap: 16px;
    }

    .sample-type-pie {
        width: min(210px, 72vw);
    }

    .sample-type-legend {
        width: 100%;
    }

    .sample-type-item {
        grid-template-columns: 12px minmax(90px, 1fr) 58px 54px;
        gap: 8px;
    }

    .sample-type-name,
    .sample-type-count,
    .sample-type-percent {
        font-size: 12px;
    }

    .industry-chain-head {
        flex-direction: column;
    }

    .industry-chain-head button {
        width: 100%;
    }

    .industry-chain-summary {
        grid-template-columns: 1fr 1fr;
    }

    .industry-chain-layers {
        grid-template-columns: 1fr;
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

    .industry-chain-node > button span {
        white-space: normal;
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

    .policy-entry {
        padding-left: 0;
    }

    .policy-entry p {
        font-size: 15px;
    }

    .regional-map-inline {
        grid-template-columns: 1fr;
        margin-right: -4px;
        margin-left: -4px;
    }

    .regional-map-host {
        max-width: 420px;
    }

    .regional-city-panel {
        max-height: none;
    }

    .workflow-status {
        grid-template-columns: 1fr 1fr;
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

.region-projects-filters--two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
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

.talent-rank-panel {
    margin: 18px 0 28px;
    padding: 18px;
    background: linear-gradient(180deg, #fbfdff 0%, #f5f8fd 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.86);
}

.talent-rank-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 2px solid #20384f;
}

.talent-rank-kicker {
    display: inline-flex;
    margin-bottom: 6px;
    color: #1e3a8a;
    font-size: 13px;
    font-weight: 900;
    letter-spacing: 0.08em;
}

.talent-rank-head h5 {
    margin: 0;
    color: #07101e;
    font-size: 20px;
    font-weight: 900;
    line-height: 1.35;
}

.talent-rank-scope {
    flex: 0 0 auto;
    max-width: 42%;
    padding: 7px 12px;
    border: 1px solid #bcd2eb;
    border-radius: 999px;
    background: #eef6ff;
    color: #0f5bb5;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.35;
    text-align: right;
}

.talent-rank-meta {
    min-height: 22px;
    margin: 0 0 10px;
    color: #64748b;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.5;
}

.talent-rank-table-wrap {
    overflow-x: auto;
    border: 1px solid #d5e2f0;
    background: #ffffff;
}

.talent-rank-table {
    width: 100%;
    min-width: 760px;
    border-collapse: collapse;
    color: #07101e;
    font-size: 13px;
    line-height: 1.45;
}

.talent-rank-table th {
    padding: 10px 12px;
    border: 1px solid #d5e2f0;
    background: #eaf1fb;
    color: #17345c;
    font-weight: 900;
    text-align: center;
    white-space: nowrap;
}

.talent-rank-region-head {
    display: grid;
    gap: 8px;
    align-items: center;
}

.talent-rank-region-filters {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
}

.talent-rank-region-filters label {
    display: grid;
    gap: 4px;
    min-width: 0;
    text-align: left;
}

.talent-rank-region-filters label span {
    color: #17345c;
    font-size: 11px;
    font-weight: 900;
    line-height: 1.2;
}

.talent-rank-region-filters select {
    width: 100%;
    min-width: 0;
    height: 34px;
    padding: 0 10px;
    border: 1px solid #b9cce0;
    border-radius: 6px;
    background: #ffffff;
    color: #0f172a;
    font: inherit;
    font-size: 12px;
    font-weight: 800;
}

.talent-rank-region-filters select:disabled {
    cursor: not-allowed;
    background: #f1f5f9;
    color: #94a3b8;
}

.talent-rank-table td {
    padding: 10px 12px;
    border: 1px solid #e2eaf3;
    background: #ffffff;
    color: #0f172a;
    font-weight: 700;
    text-align: center;
    vertical-align: middle;
}

.talent-rank-table td:first-child {
    color: #0c2240;
    font-weight: 900;
    text-align: left;
}

.talent-rank-title-select {
    width: 50%;
    min-width: 180px;
    height: 34px;
    padding: 0 10px;
    border: 1px solid #b9cce0;
    border-radius: 6px;
    background: #ffffff;
    color: #0f172a;
    font: inherit;
    font-size: 13px;
    font-weight: 800;
}

.talent-rank-title-select:focus {
    border-color: #7fb1ea;
    outline: 2px solid rgba(127, 177, 234, 0.28);
    outline-offset: 1px;
}

.talent-rank-title-select.is-selected:not(:focus) {
    border-color: transparent;
    background: transparent;
    padding-left: 0;
}

.talent-rank-table tbody tr:nth-child(even) td {
    background: #f8fbff;
}

.recruitment-painpoint-block {
    display: grid;
    gap: 14px;
    margin: 12px 0 22px;
}

.recruitment-painpoint-status {
    color: #64748b;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.5;
}

.recruitment-painpoint-item {
    border-left: 4px solid #2678c4;
    padding: 2px 0 2px 14px;
}

.recruitment-painpoint-item h5 {
    margin: 0 0 6px;
    color: #17345c;
    font-size: 15px;
    font-weight: 900;
    line-height: 1.5;
}

.recruitment-painpoint-item p {
    margin: 0;
    color: #1f2937;
    font-size: 14px;
    line-height: 1.9;
    text-align: justify;
}

.recruitment-painpoint-item strong {
    color: #0f4f88;
    font-weight: 900;
}

.recruitment-painpoint-item a {
    color: #0b63b6;
    font-weight: 800;
    text-decoration: underline;
    text-underline-offset: 3px;
}

.job-group-table-wrap {
    margin: 16px 0 24px;
}

.job-group-table {
    min-width: 1080px;
    table-layout: fixed;
}

.job-capability-table-wrap {
    margin: 16px 0 24px;
    overflow-x: hidden;
}

.job-capability-table {
    min-width: 0;
    table-layout: fixed;
}

.job-skill-table-wrap,
.job-quality-table-wrap {
    margin: 16px 0 24px;
    overflow-x: hidden;
}

.job-skill-table,
.job-quality-table {
    min-width: 0;
    table-layout: fixed;
}

.job-capability-col--type {
    width: 9%;
}

.job-capability-col--name {
    width: 11%;
}

.job-skill-col--name,
.job-quality-col--name {
    width: 12%;
}

.job-capability-col--req {
    width: 20%;
}

.job-skill-col--mod,
.job-quality-col--mod {
    width: 17%;
}

.job-capability-col--cert {
    width: 16%;
}

.job-capability-col--action {
    width: 4%;
}

.job-skill-col--action,
.job-quality-col--action {
    width: 3%;
}

.job-capability-table th,
.job-capability-table td,
.job-skill-table th,
.job-skill-table td,
.job-quality-table th,
.job-quality-table td {
    padding-right: 8px;
    padding-left: 8px;
    white-space: normal;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.job-capability-table .talent-rank-title-select,
.job-skill-table .talent-rank-title-select,
.job-quality-table .talent-rank-title-select {
    width: 100%;
    min-width: 0;
}

.job-capability-type,
.job-capability-name,
.job-skill-name,
.job-quality-name {
    font-weight: 600;
    color: #1e3a5f;
}

.job-capability-cert {
    font-size: 12px;
    line-height: 1.6;
}

.job-group-table-col--type {
    width: 12%;
}

.job-group-table-col--name {
    width: 16%;
}

.job-group-table-col--duty,
.job-group-table-col--task {
    width: 34%;
}

.job-group-table-col--action {
    width: 4%;
}

.job-group-table th {
    text-align: left;
}

.job-group-table td {
    text-align: left;
    vertical-align: top;
}

.row-action-cell {
    text-align: center !important;
    vertical-align: middle !important;
}

.row-delete-button {
    min-height: 28px;
    padding: 0 9px;
    border: 1px solid transparent;
    border-radius: 6px;
    background: transparent;
    color: #64748b;
    font-size: 12px;
    font-weight: 900;
    cursor: pointer;
}

.row-delete-button:hover,
.row-delete-button:focus-visible {
    border-color: #fecaca;
    background: #fff1f2;
    color: #b91c1c;
    outline: none;
}

.job-group-table-type,
.job-group-table-name {
    color: #17345c;
    font-weight: 900;
}

.job-group-type-select,
.job-group-title-select {
    width: 100%;
    min-width: 0;
}

.job-group-type-select.is-selected:not(:focus),
.job-group-title-select.is-selected:not(:focus) {
    color: #17345c;
}

.job-group-point-list {
    display: grid;
    gap: 6px;
    margin: 0;
    padding-left: 18px;
}

.job-group-point-list li {
    padding-left: 2px;
    line-height: 1.55;
}

.talent-rank-add-row td {
    position: relative;
    padding: 12px;
    background: #f5f8fd;
    text-align: left;
}

.job-group-add-row td {
    background: #ffffff;
}

.talent-rank-add-action {
    display: inline-flex;
    align-items: center;
    gap: 10px;
}

.talent-rank-add-action span {
    color: #0f5bb5;
    font-size: 13px;
    font-weight: 900;
}

.talent-rank-add-button {
    width: 32px;
    height: 32px;
    border: 1px solid #bcd2eb;
    border-radius: 50%;
    background: #eef6ff;
    color: #0f5bb5;
    font-size: 22px;
    font-weight: 900;
    line-height: 1;
    cursor: pointer;
}

.talent-rank-add-button:hover,
.talent-rank-add-button:focus-visible {
    border-color: #7fb1ea;
    background: #e1f0ff;
    outline: none;
}
.export-download-bar {
    position: relative;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px 14px;
    padding: 8px 0;
    margin: 0 0 12px;
    background: transparent;
    border: 0;
    border-radius: 0;
}

.export-download-bar--simple {
    justify-content: space-between;
    padding: 12px 16px;
    background: linear-gradient(135deg, rgba(59, 130, 246, 0.08), rgba(99, 102, 241, 0.06));
    border: 1px solid rgba(99, 102, 241, 0.22);
    border-radius: 10px;
}

.export-download-bar--regional {
    align-items: center;
    padding: 8px 12px;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    background: #ffffff;
}

.export-download-bar-field {
    display: inline-flex;
    align-items: center;
    gap: 8px;
}

.export-download-bar-field--multi {
    align-items: flex-start;
}

.export-download-bar-label {
    font-size: 13px;
    font-weight: 800;
    color: #1e3a8a;
    white-space: nowrap;
}

.export-download-summary {
    display: inline-flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex: 1 1 560px;
    min-height: 34px;
    padding: 0 4px 0 0;
    border: 0;
    border-radius: 0;
    background: transparent;
    color: #1e3a8a;
    font-size: 13px;
    font-weight: 900;
    text-align: left;
    cursor: pointer;
}

.export-download-summary span:first-child {
    white-space: normal;
    word-break: break-word;
}

.export-download-summary:hover,
.export-download-summary:focus-visible {
    background: transparent;
    color: #0f2f6f;
    outline: none;
}

.export-download-summary-caret {
    flex: 0 0 auto;
    color: #4f46e5;
    font-size: 16px;
    line-height: 1;
}

.export-download-bar select {
    height: 32px;
    padding: 0 10px;
    border: 1px solid rgba(99, 102, 241, 0.55);
    border-radius: 6px;
    background: #ffffff;
    font-size: 13px;
    font-weight: 600;
    color: #1e293b;
    min-width: 220px;
}

.export-download-checkbox-list {
    position: absolute;
    top: 100%;
    left: 0;
    right: 0;
    z-index: 50;
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 7px 12px;
    width: 100%;
    max-height: 190px;
    overflow-y: auto;
    margin-top: 4px;
    padding: 10px;
    border: 1px solid rgba(99, 102, 241, 0.32);
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.98);
    box-shadow: 0 12px 28px rgba(15, 23, 42, 0.14);
}

.export-download-checkbox-item {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    color: #1e293b;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.35;
}

.export-download-checkbox-item input {
    flex: 0 0 auto;
}

.export-download-bar-hint {
    flex: 1 1 320px;
    font-size: 12px;
    color: #475569;
    line-height: 1.55;
}

.export-download-button {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 34px;
    padding: 0 16px;
    border: 0;
    border-radius: 7px;
    background: linear-gradient(135deg, #2563eb, #4f46e5);
    color: #ffffff;
    font-size: 13px;
    font-weight: 800;
    cursor: pointer;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.32);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.export-download-button:disabled {
    cursor: not-allowed;
    opacity: 0.55;
    transform: none;
    box-shadow: none;
}

.export-download-button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(37, 99, 235, 0.42);
}

.export-download-button:active {
    transform: translateY(0);
    box-shadow: 0 2px 6px rgba(37, 99, 235, 0.32);
}

.export-print-table-host {
    display: none;
}

.export-table-block {
    margin: 8px 0 18px;
}

.export-table-title {
    font-size: 14px;
    font-weight: 800;
    color: #1e3a8a;
    margin: 0 0 6px;
}

.export-table-meta {
    font-size: 12px;
    color: #475569;
    line-height: 1.6;
    margin: 0 0 8px;
}

.export-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
    line-height: 1.55;
}

.export-table th,
.export-table td {
    border: 1px solid rgba(100, 116, 139, 0.55);
    padding: 6px 8px;
    text-align: left;
    vertical-align: top;
    color: #1f2937;
}

.export-table thead th {
    background: rgba(99, 102, 241, 0.12);
    font-weight: 800;
    color: #1e3a8a;
}

.export-table tbody tr:nth-child(even) td {
    background: rgba(241, 245, 249, 0.6);
}

.export-table--national th:nth-child(1),
.export-table--national td:nth-child(1) {
    width: 40px;
    text-align: center;
}

.export-table--national th:nth-child(3),
.export-table--national td:nth-child(3),
.export-table--national th:nth-child(4),
.export-table--national td:nth-child(4),
.export-table--national th:nth-child(6),
.export-table--national td:nth-child(6),
.export-table--national th:nth-child(7),
.export-table--national td:nth-child(7),
.export-table--national th:nth-child(8),
.export-table--national td:nth-child(8) {
    text-align: right;
    white-space: nowrap;
}

.export-table--enterprise-types {
    table-layout: fixed;
}

.export-table--enterprise-types th:nth-child(2),
.export-table--enterprise-types td:nth-child(2) {
    width: 70px;
}

.export-table--enterprise-types th:nth-child(3),
.export-table--enterprise-types td:nth-child(3),
.export-table--enterprise-types th:nth-child(4),
.export-table--enterprise-types td:nth-child(4),
.export-table--enterprise-types th:nth-child(6),
.export-table--enterprise-types td:nth-child(6),
.export-table--enterprise-types th:nth-child(7),
.export-table--enterprise-types td:nth-child(7),
.export-table--enterprise-types th:nth-child(8),
.export-table--enterprise-types td:nth-child(8) {
    width: 82px;
}

.export-province-type-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 12px;
}

.export-province-type-block {
    border: 1px solid rgba(100, 116, 139, 0.45);
    background: #ffffff;
    page-break-inside: avoid;
    break-inside: avoid;
}

.export-province-type-head {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: 8px;
    align-items: center;
    padding: 6px 8px;
    border-bottom: 1px solid rgba(100, 116, 139, 0.45);
    background: rgba(37, 99, 235, 0.09);
    color: #1e3a8a;
    font-size: 12px;
    line-height: 1.35;
}

.export-province-type-head strong {
    font-size: 13px;
    font-weight: 900;
}

.export-province-type-head span {
    color: #334155;
    font-weight: 800;
    white-space: nowrap;
}

.export-table--province-types {
    border-collapse: collapse;
    font-size: 11px;
    line-height: 1.35;
}

.export-table--province-types th,
.export-table--province-types td {
    padding: 4px 6px;
    border-color: rgba(148, 163, 184, 0.42);
}

.export-table--province-types th:nth-child(1),
.export-table--province-types td:nth-child(1) {
    width: 34px;
    text-align: center;
}

.export-table--province-types th:nth-child(3),
.export-table--province-types td:nth-child(3),
.export-table--province-types th:nth-child(4),
.export-table--province-types td:nth-child(4),
.export-table--province-types th:nth-child(5),
.export-table--province-types td:nth-child(5) {
    width: 72px;
    text-align: right;
    white-space: nowrap;
}

.export-table--shaanxi th:nth-child(1),
.export-table--shaanxi td:nth-child(1) {
    width: 40px;
    text-align: center;
}

.export-table--shaanxi th:nth-child(2),
.export-table--shaanxi td:nth-child(2) {
    width: 110px;
    white-space: nowrap;
}

.export-empty-row {
    color: #94a3b8;
    text-align: center !important;
    font-style: italic;
}

</style>

<style lang="scss">
/* 全局打印样式 (非 scoped)，仅在 body.exporting-report + @media print 下生效 */
@media print {
    body.exporting-report {
        background: #ffffff !important;
        print-color-adjust: exact !important;
        -webkit-print-color-adjust: exact !important;
    }

    body.exporting-report .talent-report-page > .report-sidebar,
    body.exporting-report .report-topbar,
    body.exporting-report .floating-tools,
    body.exporting-report .export-download-bar,
    body.exporting-report .export-hidden-on-print {
        display: none !important;
    }

    body.exporting-report .talent-report-page {
        display: block !important;
    }

    body.exporting-report .report-main {
        padding: 0 !important;
        margin: 0 !important;
        width: 100% !important;
        max-width: 100% !important;
        box-shadow: none !important;
        background: #ffffff !important;
    }

    body.exporting-report .report-article {
        width: 1180px !important;
        max-width: none !important;
        margin: 0 auto !important;
        padding: 0 !important;
    }

    body.exporting-report .regional-industry-map-host,
    body.exporting-report .regional-map-host:not(.regional-industry-map-host),
    body.exporting-report [data-export-hidden] {
        display: none !important;
    }

    body.exporting-report .export-print-table-host {
        display: block !important;
        page-break-inside: auto;
        break-inside: auto;
    }

    body.exporting-report .sample-type-chart,
    body.exporting-report .industry-chain-explorer,
    body.exporting-report .industry-chain-body,
    body.exporting-report .industry-chain-layers,
    body.exporting-report .industry-chain-layer,
    body.exporting-report .industry-chain-nodes,
    body.exporting-report .industry-chain-node,
    body.exporting-report .industry-chain-companies,
    body.exporting-report .industry-chain-figure,
    body.exporting-report .industry-chain-figure-canvas,
    body.exporting-report .regional-city-panel,
    body.exporting-report .regional-map-tooltip-full {
        max-height: none !important;
        height: auto !important;
        overflow: visible !important;
    }

    body.exporting-report .industry-chain-node > button span {
        overflow: visible !important;
        text-overflow: clip !important;
        white-space: normal !important;
    }

    body.exporting-report .industry-chain-companies {
        display: grid !important;
        opacity: 1 !important;
    }

    body.exporting-report .industry-chain-summary {
        grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
    }

    body.exporting-report .industry-chain-layers {
        display: grid !important;
        grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
        gap: 14px !important;
        align-items: start !important;
    }

    body.exporting-report .industry-chain-layer-head {
        min-height: 70px !important;
        background: #2f77bd !important;
        color: #ffffff !important;
    }

    body.exporting-report .industry-chain-layer-title {
        min-height: 70px !important;
        padding: 10px 12px 28px !important;
        color: #ffffff !important;
    }

    body.exporting-report .industry-chain-layer-title small {
        color: rgba(255, 255, 255, 0.84) !important;
    }

    body.exporting-report .industry-chain-figure {
        page-break-inside: avoid;
        break-inside: avoid;
    }

    body.exporting-report .industry-chain-figure-canvas {
        box-sizing: border-box !important;
        width: 100% !important;
        min-width: 0 !important;
    }

    body.exporting-report .industry-chain-flow {
        display: flex !important;
        flex-wrap: nowrap !important;
        gap: 18px !important;
        align-items: flex-start !important;
        width: 100% !important;
        min-width: 0 !important;
    }

    body.exporting-report .industry-chain-stage {
        flex: 1 1 0 !important;
        width: 0 !important;
        min-width: 0 !important;
    }

    body.exporting-report .industry-chain-stage-arrow {
        display: none !important;
        flex: 0 0 0 !important;
        width: 0 !important;
        min-width: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        overflow: hidden !important;
    }

    body.exporting-report .industry-chain-stage--upstream .industry-chain-stage-body {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    }

    body.exporting-report .industry-chain-stage--midstream .industry-chain-card:first-child .industry-chain-card-groups,
    body.exporting-report .industry-chain-stage--midstream .industry-chain-card:nth-child(2) .industry-chain-card-groups {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    }

    body.exporting-report .industry-chain-stage--midstream .industry-chain-card:nth-child(2) .industry-chain-leaves,
    body.exporting-report .industry-chain-stage--downstream .industry-chain-stage-body {
        grid-template-columns: 1fr !important;
    }

    body.exporting-report .export-table {
        page-break-inside: auto;
        break-inside: auto;
    }

    body.exporting-report .export-table thead {
        display: table-header-group;
    }

    body.exporting-report .export-table tr {
        page-break-inside: avoid;
        break-inside: avoid;
    }

    body.exporting-report .region-projects-table-wrap {
        overflow: visible !important;
        border: 1px solid #d5e2f0 !important;
        background: #ffffff !important;
    }

    body.exporting-report .region-projects-table {
        display: table !important;
        width: 100% !important;
        min-width: 0 !important;
        table-layout: fixed !important;
        border-collapse: collapse !important;
        font-size: 12px !important;
    }

    body.exporting-report .region-projects-table thead {
        display: table-header-group !important;
    }

    body.exporting-report .region-projects-table tbody {
        display: table-row-group !important;
    }

    body.exporting-report .region-projects-table tr {
        display: table-row !important;
        width: auto !important;
        margin: 0 !important;
        border: 0 !important;
        background: transparent !important;
        page-break-inside: avoid;
        break-inside: avoid;
    }

    body.exporting-report .region-projects-table th,
    body.exporting-report .region-projects-table td {
        display: table-cell !important;
        width: auto !important;
        min-width: 0 !important;
        padding: 7px 8px !important;
        border-top: 1px solid #e2e8f0 !important;
        vertical-align: top !important;
        line-height: 1.35 !important;
        word-break: break-word !important;
    }

    body.exporting-report .region-projects-table th {
        border-top: 0 !important;
        background: #1e3a8a !important;
        color: #ffffff !important;
        white-space: nowrap !important;
    }

    body.exporting-report .region-projects-table th:nth-child(1),
    body.exporting-report .region-projects-table td:nth-child(1) {
        width: 42px !important;
        text-align: center !important;
    }

    body.exporting-report .region-projects-table th:nth-child(2),
    body.exporting-report .region-projects-table td:nth-child(2) {
        width: 24% !important;
    }

    body.exporting-report .region-projects-table th:nth-child(3),
    body.exporting-report .region-projects-table td:nth-child(3),
    body.exporting-report .region-projects-table th:nth-child(5),
    body.exporting-report .region-projects-table td:nth-child(5),
    body.exporting-report .region-projects-table th:nth-child(7),
    body.exporting-report .region-projects-table td:nth-child(7) {
        width: 14% !important;
    }

    body.exporting-report .region-projects-table th:nth-child(4),
    body.exporting-report .region-projects-table td:nth-child(4),
    body.exporting-report .region-projects-table th:nth-child(6),
    body.exporting-report .region-projects-table td:nth-child(6) {
        width: 9% !important;
    }

    @page {
        size: A4 landscape;
        margin: 14mm 12mm;
    }
}
</style>







