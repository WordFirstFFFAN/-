<template>
    <div class="talent-report-page" :style="reportStreamPlaybackStyle">
        <aside class="report-sidebar" aria-label="报告生成与目录">
            <div class="sidebar-generation-progress" aria-label="报告生成进度">
                <div class="sidebar-generation-progress-head">
                    <span>生成进度</span>
                    <strong>{{ sidebarGenerationPercent }}%</strong>
                </div>
                <div
                    class="sidebar-generation-progress-track"
                    role="progressbar"
                    aria-label="报告生成进度"
                    aria-valuemin="0"
                    aria-valuemax="100"
                    :aria-valuenow="sidebarGenerationPercent"
                >
                    <span :style="{ width: `${sidebarGenerationPercent}%` }"></span>
                </div>
            </div>

            <div class="completion" :class="{ 'is-generating': !sidebarReportCompleted, 'is-complete': sidebarReportCompleted }">
                <div class="completion-ring" aria-hidden="true">
                    <svg viewBox="0 0 64 64" focusable="false">
                        <circle cx="32" cy="32" r="27" />
                        <path d="M21.5 32.3 28.8 39.5 43.4 24.7" />
                    </svg>
                </div>
                <div class="completion-text">{{ sidebarCompletionText }}</div>
            </div>

            <div class="tab-switch" role="tablist" aria-label="报告视图切换">
                <button
                    type="button"
                    role="tab"
                    :class="{ active: activePanel === 'basic' }"
                    :aria-selected="activePanel === 'basic'"
                    @click="setActivePanel('basic')"
                >
                    基本信息
                </button>
                <button
                    type="button"
                    role="tab"
                    :class="{ active: activePanel === 'outline' }"
                    :aria-selected="activePanel === 'outline'"
                    @click="setActivePanel('outline')"
                >
                    目录大纲
                </button>
            </div>

            <section v-if="activePanel === 'basic'" class="basic-info-panel" aria-label="报告基本信息">
                <div class="basic-info-card">
                    <div class="basic-info-title">{{ reportTitle }}</div>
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
                        <strong>{{ sidebarGenerationPercent }}%</strong>
                    </div>
                    <div class="progress-track" aria-hidden="true">
                        <span :style="{ width: `${sidebarGenerationPercent}%` }"></span>
                    </div>
                    <div class="progress-meta">
                        {{ sidebarGenerationPercent >= 100 ? '内容已生成，可查看目录大纲。' : '报告正在生成，目录将随内容稳定增加。' }}
                    </div>
                </div>
            </section>

            <section v-else class="catalog-panel" aria-label="报告目录与下载">
                <nav ref="navRef" class="catalog-nav" aria-label="报告目录">
                    <TransitionGroup name="catalog-stream">
                        <button
                            v-for="item in catalogItems"
                            :key="item.id"
                            :data-catalog-id="item.id"
                            :ref="el => setCatalogButtonRef(item.id, el)"
                            type="button"
                            class="catalog-item"
                            :class="[`level-${item.level}`, { active: activeId === item.id }]"
                            @click="scrollToSection(item.id)"
                        >
                            <span v-if="item.hasChildren" class="catalog-caret" aria-hidden="true"></span>
                            <span v-else class="catalog-caret placeholder" aria-hidden="true"></span>
                            <span class="catalog-text">{{ item.label }}</span>
                            <span
                                class="catalog-status"
                                :class="{ done: completedCatalogIds.has(item.id) }"
                                aria-hidden="true"
                            >
                                <svg viewBox="0 0 16 16" focusable="false">
                                    <circle cx="8" cy="8" r="7" />
                                    <path d="m4.8 8.1 2 2 4.4-4.5" />
                                </svg>
                            </span>
                        </button>
                    </TransitionGroup>
                </nav>

                <div class="catalog-download-dock">
                    <button
                        class="download-button download-button--preview"
                        type="button"
                        :disabled="shouldGateLiveReportContent || completedTaskHydrating"
                        @click="downloadFullReport"
                    >
                        {{ shouldGateLiveReportContent ? '报告完成后可预览下载' : '预览及下载报告' }}
                    </button>
                </div>
            </section>

            <div class="floating-tools" aria-hidden="true">
                <span>⌘</span>
                <span>↺</span>
            </div>
        </aside>

        <main
            ref="mainRef"
            class="report-main"
            :class="{
                'report-stream-booting-shell': reportStreamBooting,
                'completed-task-hydrating': completedTaskHydrating
            }"
        >
            <header class="report-topbar">
                <h1>{{ reportTitle }}</h1>
                <div class="report-stream-status" :class="{ done: reportStreamCompleted }" aria-live="polite">
                    <span class="report-stream-status-dot" aria-hidden="true"></span>
                    <span>{{ reportStreamStatusText }}</span>
                    <button
                        v-if="reportStreamStarted && !reportStreamCompleted && !liveReportActive"
                        type="button"
                        class="report-stream-skip"
                        @click="skipReportStream()"
                    >
                        跳过动画
                    </button>
                </div>
            </header>
            <div
                v-if="(reportStreamBooting && !shouldBypassReportStream) || (completedTaskHydrating && !completedTaskCriticalReady) || (liveReportInitializing && liveReportPercent === 0)"
                class="report-stream-curtain"
                aria-hidden="true"
            >
                <span v-if="completedTaskHydrating" class="report-cache-hydrating-text">{{ completedTaskHydrationStatus }}</span>
                <span v-else-if="liveReportInitializing" class="report-cache-hydrating-text">正在读取已生成内容</span>
            </div>
            <div v-if="completedTaskHydrationError" class="report-snapshot-error" role="alert">
                <strong>报告快照读取失败</strong>
                <span>{{ completedTaskHydrationError }}</span>
            </div>
            <div v-if="liveReportError" class="report-snapshot-error report-snapshot-error--live" role="status">
                <strong>{{ liveReportFailed ? '报告生成已暂停' : '增量内容暂时未连接' }}</strong>
                <span>{{ liveReportError }}</span>
            </div>

            <article
                class="report-article"
                :class="{
                    'report-stream-booting': reportStreamBooting,
                    'report-streaming': reportStreamStarted && !reportStreamCompleted,
                    'report-stream-complete': reportStreamCompleted,
                    'live-report-active': liveReportActive,
                }"
            >
                <section
                    v-for="chapter in displayedReportSections"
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
                        <p v-for="paragraph in visibleReportParagraphs(section.id === 'industry-scale' ? industryScaleIntroParagraphs : section.paragraphs)" :key="paragraph" class="report-paragraph">
                            {{ paragraph }}
                        </p>
                        <p
                            v-if="section.id === 'provincial-level'"
                            class="report-paragraph school-province-distribution-paragraph"
                        >
                            {{ provinceSchoolDistributionDescription }}
                        </p>
                        <p
                            v-if="section.id === 'provincial-level'"
                            class="report-paragraph school-province-distribution-paragraph"
                        >
                            {{ provinceSchoolDistributionAnalysisText }}
                        </p>
                        <section
                            v-if="section.id === 'provincial-level'"
                            class="province-school-distribution-map-block"
                            aria-label="省域院校专业建设分布图"
                        >
                            <div class="school-major-map-status">
                                <span v-if="!provinceSchoolDistributionLoading && !provinceSchoolDistributionError">
                                    {{ provinceSchoolDistributionStatusText }}
                                </span>
                            </div>
                            <div
                                class="regional-map-host regional-industry-map-host province-school-distribution-map-host"
                                data-province-school-distribution-map-host
                                aria-label="所选省份院校专业建设市级分布图"
                            ></div>
                            <p
                                v-if="provinceSchoolDistributionTotal <= 0 && !provinceSchoolDistributionLoading && !provinceSchoolDistributionError"
                                class="province-school-distribution-empty"
                            >
                                当前口径下暂无可绘制的院校布点，待数据库补齐后将自动生成市级分布图。
                            </p>
                        </section>
                        <section
                            v-if="section.id === 'provincial-level' && showProvinceSchoolDetailTable"
                            class="province-school-detail-table-block"
                            aria-label="无人机应用技术省域院校建设详情表"
                        >
                            <div class="province-school-detail-table-head">
                                <h4 class="export-table-title">{{ provinceSchoolDetailTableTitle }}</h4>
                                <p>{{ provinceSchoolDetailSourceText }}</p>
                            </div>
                            <div
                                class="province-school-detail-table-scroll"
                                role="region"
                                :aria-label="provinceSchoolDetailTableTitle"
                                tabindex="0"
                            >
                                <table class="province-school-detail-table export-table">
                                    <colgroup>
                                        <col class="province-school-detail-col--school">
                                        <col class="province-school-detail-col--city">
                                        <col class="province-school-detail-col--college">
                                        <col class="province-school-detail-col--date">
                                        <col class="province-school-detail-col--objective">
                                        <col class="province-school-detail-col--courses">
                                        <col class="province-school-detail-col--training">
                                        <col class="province-school-detail-col--cooperation">
                                        <col class="province-school-detail-col--achievements">
                                        <col class="province-school-detail-col--teachers">
                                    </colgroup>
                                    <thead>
                                        <tr>
                                            <th scope="col">院校名称</th>
                                            <th scope="col">城市</th>
                                            <th scope="col">二级学院</th>
                                            <th scope="col">开办时间</th>
                                            <th scope="col">培养目标</th>
                                            <th scope="col">课程体系</th>
                                            <th scope="col">实训条件</th>
                                            <th scope="col">校企合作</th>
                                            <th scope="col">证书与成果</th>
                                            <th scope="col">师资队伍</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr
                                            v-for="(row, index) in provinceSchoolDetailRows"
                                            :key="row.schoolId || `${row.schoolName}-${index}`"
                                        >
                                            <th scope="row">{{ displayProvinceSchoolDetailText(row.schoolName) }}</th>
                                            <td>{{ displayProvinceSchoolDetailText(row.city) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.college) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.establishDate) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.trainingObjective) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.courses) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.trainingConditions) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.schoolEnterpriseCooperation) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.certificateAchievements) }}</td>
                                            <td>{{ displayProvinceSchoolDetailText(row.teacherTeam) }}</td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                        </section>
                        <section v-if="section.id === 'industry-scale'" class="industry-scale-figure" aria-label="低空经济市场规模趋势图">
                            <div class="industry-scale-figure-head">
                                <h4>中国低空经济市场规模（亿元）</h4>
                                <p>数据来源：赛迪顾问、国家发展改革委。</p>
                            </div>
                            <figure class="industry-scale-panel industry-scale-panel--trend" aria-label="中国低空经济市场规模（亿元）">
                                <div class="industry-scale-trend-chart" role="img" aria-label="2021年2911.8亿元，2022年3780.7亿元，2023年5069.5亿元，2024E 6702.5亿元，2025E 8591.7亿元">
                                    <span class="industry-scale-axis-title">市场规模（亿元）</span>
                                    <span class="industry-scale-growth-arrow" aria-hidden="true"></span>
                                    <div class="industry-scale-trend-y-axis" aria-hidden="true">
                                        <span>10000</span>
                                        <span>8000</span>
                                        <span>6000</span>
                                        <span>4000</span>
                                        <span>2000</span>
                                        <span>0</span>
                                    </div>
                                    <div class="industry-scale-trend-bars">
                                        <div
                                            v-for="item in lowAltitudeMarketScaleBars"
                                            :key="item.year"
                                            class="industry-scale-trend-item"
                                        >
                                            <span class="industry-scale-trend-value">{{ item.label }}</span>
                                            <span class="industry-scale-trend-bar" :style="{ height: `${item.heightPercent}%` }"></span>
                                            <strong>{{ item.year }}</strong>
                                        </div>
                                    </div>
                                </div>
                            </figure>
                        </section>
                        <p v-if="section.id === 'industry-scale'" class="report-paragraph">
                            {{ industryScalePostParagraph }}
                        </p>
                        <p v-if="section.id === 'regional-spatial-layout'" class="chart-explain-text">{{ regionalSpatialLayoutDescription }}</p>
                        <div v-if="section.id === 'regional-spatial-layout'" class="regional-industry-map-inline">
                            <div class="regional-industry-map-status">
                                <span v-if="!regionalIndustryMapLoading && !regionalIndustryMapError && (regionalIndustryMapData || regionalIndustryScopedMapData)">
                                    数据来源：锐思数据库，样本企业 {{ regionalIndustryDisplayTotal.toLocaleString('zh-CN') }} 家，更新时间 {{ regionalIndustryDisplayGeneratedAt }}
                                </span>
                            </div>
                            <div class="export-download-bar export-download-bar--simple" data-export-bar>
                                <span class="export-download-bar-hint">下载报告时，本图将自动替换为「各地区企业类型构成表」。</span>
                                <button type="button" class="export-download-button" @click="triggerReportDownload(['全国'])">
                                    <span aria-hidden="true">↓</span>
                                    下载报告
                                </button>
                            </div>
                            <div
                                class="regional-map-host regional-industry-map-host"
                                data-regional-industry-map-host
                                aria-label="区域低空经济空间布局地图"
                            ></div>
                        </div>
                        <div v-for="table in section.policyTables" :key="table.title" class="policy-layout-block">
                            <p v-if="table.intro" class="policy-table-intro">{{ table.intro }}</p>
                            <h4>{{ table.title }}</h4>
                            <div class="policy-table-wrap" :aria-label="`${table.title}政策清单`">
                                <table class="policy-data-table">
                                    <thead>
                                        <tr>
                                            <th>发文时间</th>
                                            <th>发文部门</th>
                                            <th>政策名称</th>
                                            <th>政策重点内容</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <tr
                                            v-for="(row, index) in normalizePolicyTableRows(table.rows)"
                                            :key="policyTableRowKey(table.title, row, index)"
                                        >
                                            <td>{{ row.publishTime }}</td>
                                            <td>{{ row.department }}</td>
                                            <td>{{ row.title }}</td>
                                            <td class="policy-focus-cell">{{ row.focusContent }}</td>
                                        </tr>
                                    </tbody>
                                </table>
                            </div>
                        </div>

                        <section
                            v-for="topic in section.children"
                            :id="topic.id"
                            :key="topic.id"
                            class="report-section section-level-3"
                            data-report-section
                        >
                            <div v-if="!hiddenCatalogIds.has(topic.id)" class="topic-heading-row">
                                <h4>{{ resolveReportTopicTitle(topic) }}</h4>
                            </div>
                            <div v-if="topic.htmlContent" class="dify-content" v-html="topic.htmlContent"></div>
                            <div v-else-if="topic.htmlLoading" class="dify-content dify-content--loading" aria-busy="true">
                                <div class="dify-skeleton">
                                    <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--heading"></span>
                                    <span class="skeleton-pill dify-skeleton-line"></span>
                                    <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                    <span class="skeleton-pill dify-skeleton-line"></span>
                                    <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                </div>
                            </div>
                            <div v-else-if="topic.htmlError" class="dify-content dify-content--error">
                                <p v-for="paragraph in visibleReportParagraphs(topic.paragraphs)" :key="paragraph" class="report-paragraph">
                                    {{ paragraph }}
                                </p>
                            </div>
                            <template v-else-if="topic.id === 'industry-scale'">
                                <p v-for="paragraph in industryScaleIntroParagraphs" :key="paragraph" class="report-paragraph">
                                    {{ paragraph }}
                                </p>
                                <section class="industry-scale-figure" aria-label="低空经济市场规模趋势图">
                                    <div class="industry-scale-figure-head">
                                        <h4>中国低空经济市场规模（亿元）</h4>
                                        <p>数据来源：赛迪顾问、国家发展改革委。</p>
                                    </div>
                                    <figure class="industry-scale-panel industry-scale-panel--trend" aria-label="中国低空经济市场规模（亿元）">
                                        <div class="industry-scale-trend-chart" role="img" aria-label="2021年2911.8亿元，2022年3780.7亿元，2023年5069.5亿元，2024E 6702.5亿元，2025E 8591.7亿元">
                                            <span class="industry-scale-axis-title">市场规模（亿元）</span>
                                            <div class="industry-scale-trend-y-axis" aria-hidden="true">
                                                <span>10000</span>
                                                <span>8000</span>
                                                <span>6000</span>
                                                <span>4000</span>
                                                <span>2000</span>
                                                <span>0</span>
                                            </div>
                                            <div class="industry-scale-trend-bars">
                                                <div
                                                    v-for="item in lowAltitudeMarketScaleBars"
                                                    :key="item.year"
                                                    class="industry-scale-trend-item"
                                                    :style="{ '--bar-height': `${item.heightPercent}%` }"
                                                >
                                                    <span class="industry-scale-trend-value">{{ item.label }}</span>
                                                    <span class="industry-scale-trend-bar" :style="{ height: `${item.heightPercent}%` }"></span>
                                                    <strong>{{ item.year }}</strong>
                                                </div>
                                            </div>
                                        </div>
                                    </figure>
                                </section>
                                <p class="report-paragraph">
                                    {{ industryScalePostParagraph }}
                                </p>
                            </template>
                            <template v-else-if="topic.id === 'enterprise-recruitment-pain' || topic.id === 'graduate-ability-gap' || topic.id === 'urgent-shortage-types' || isNationalSchoolMajorMapTopic(topic) || topic.id === 'regional-background' || topic.id === 'key-application-scenes' || topic.id === 'regional-demand-scope'"></template>
                            <template v-else-if="topic.capabilityRequirement">
                                <p class="report-paragraph job-capability-position-description">
                                    {{ topic.capabilityRequirement.description }}
                                </p>
                                <div class="talent-rank-table-wrap job-capability-table-wrap" aria-label="岗位能力要求表格">
                                    <div class="job-capability-single-title">表{{ topic.capabilityTableNumber }} {{ topic.capabilityRequirement.name }}岗位能力要求</div>
                                    <table class="talent-rank-table job-capability-single-table">
                                        <colgroup>
                                            <col class="job-capability-single-col--category" />
                                            <col class="job-capability-single-col--content" />
                                        </colgroup>
                                        <thead>
                                            <tr>
                                                <th>分类</th>
                                                <th>具体要求</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr
                                                v-for="group in topic.capabilityRequirement.groups"
                                                :key="group.key"
                                                class="job-capability-single-group-row"
                                            >
                                                <td class="job-capability-single-category job-capability-single-category--merged">
                                                    {{ group.label }}
                                                </td>
                                                <td class="job-capability-single-content job-capability-single-content--group">
                                                    <div
                                                        v-for="(item, itemIndex) in group.items"
                                                        :key="`${group.key}-${itemIndex}`"
                                                        class="job-capability-single-requirement"
                                                    >
                                                        {{ group.key === 'responsibility' ? item : `${itemIndex + 1}. ${item}` }}
                                                    </div>
                                                </td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </template>
                            <template v-else>
                                <p v-for="paragraph in visibleReportParagraphs(topic.paragraphs)" :key="paragraph" class="report-paragraph">
                                    {{ paragraph }}
                                </p>
                            </template>
                            <section
                                v-if="topic.id === 'regional-layout'"
                                class="regional-industry-scale-block"
                                aria-label="区域产业规模数据与分析"
                            >
                                <div class="regional-industry-map-status">
                                    <span v-if="!industryScaleApiLoading && !industryScaleApiError && industryScaleApiData">
                                        数据口径：{{ industryScaleApiScopeText }}
                                    </span>
                                </div>
                                <template v-if="industryScaleApiData">
                                    <p v-if="industryScaleApiData.content" class="report-paragraph">
                                        {{ industryScaleApiData.content }}
                                    </p>
                                    <p v-if="industryScaleApiData.analysis" class="report-paragraph">
                                        {{ industryScaleApiData.analysis }}
                                    </p>
                                    <p v-if="industryScaleApiSourceText" class="industry-scale-source-text">
                                        来源：{{ industryScaleApiSourceText }}
                                    </p>
                                </template>
                                <p v-else-if="!industryScaleApiLoading && !industryScaleApiError" class="regional-section-placeholder">
                                    暂无{{ reportSelection.regionLabel }}{{ reportSelection.majorTitle }}产业规模联网生成内容。
                                </p>
                            </section>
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
                                <div class="urgent-talent-table-wrap" aria-label="急需紧缺岗位表格">
                                    <table class="urgent-talent-table">
                                        <thead>
                                            <tr>
                                                <th>需求岗位</th>
                                                <th>招聘要求</th>
                                                <th>需求紧缺程度</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="row in urgentTalentRequirementRows" :key="row.key">
                                                <td>{{ row.post }}</td>
                                                <td>{{ row.requirement }}</td>
                                                <td>
                                                    <strong>{{ row.level }}</strong>
                                                    <span>z={{ row.score }}</span>
                                                </td>
                                            </tr>
                                        </tbody>
                                    </table>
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
                                v-if="isNationalSchoolMajorMapTopic(topic)"
                                class="school-major-map-block"
                                aria-label="全国院校专业建设情况分布图"
                            >
                                <div class="school-major-map-status">
                                    <span v-if="!schoolMajorMapLoading && !schoolMajorMapError">
                                        数据来源：院校专业建设数据库，命中院校 {{ schoolMajorMapViewData.nationalTotal.toLocaleString('zh-CN') }} 所，未归类 {{ schoolMajorMapViewData.unclassifiedCount.toLocaleString('zh-CN') }} 所
                                    </span>
                                </div>
                                <p class="report-paragraph school-major-map-analysis">
                                    {{ schoolMajorMapDistributionAnalysisText }}
                                </p>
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
                            </section>
                            <p v-if="topic.id === 'education-structure'" class="chart-explain-text">{{ educationDistributionDescription }}</p>
                            <figure v-if="topic.id === 'education-structure'" class="sample-type-chart education-pie-chart" aria-labelledby="education-pie-chart-title">
                                <figcaption>
                                    <span id="education-pie-chart-title">学历层次结构分布</span>
                                    <small>
                                        {{ educationDistributionScopeLabel }} · 样本数 {{ educationDistributionTotal.toLocaleString('zh-CN') }} 条 · {{ educationDistributionStatusText }}
                                    </small>
                                </figcaption>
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
                            <p v-if="topic.id === 'education-structure'" class="chart-explain-text stacked-distribution-analysis">{{ educationStackedDistributionDescription }}</p>
                            <div v-if="topic.id === 'education-structure'" class="stacked-distribution-panel" aria-label="按选中岗位拆分的学历层次百分比分布">
                                <header class="stacked-distribution-head">
                                    <strong>按选中岗位拆分的学历层次结构</strong>
                                    <span>每行按 100% 归一化显示</span>
                                </header>
                                <div class="stacked-distribution-legend">
                                    <span v-for="bucket in EDUCATION_STACK_BUCKETS" :key="bucket.key">
                                        <i :style="{ backgroundColor: bucket.color }"></i>{{ bucket.label }}
                                    </span>
                                </div>
                                <div
                                    v-if="educationStackedRows.length"
                                    class="stacked-distribution-list"
                                    role="img"
                                    aria-label="按选中岗位拆分的学历层次结构堆叠百分比横条图"
                                >
                                    <div v-for="row in educationStackedRows" :key="row.key" class="stacked-distribution-row">
                                        <div class="stacked-distribution-label">
                                            <strong>{{ row.jobName }}（{{ row.total.toLocaleString('zh-CN') }}）</strong>
                                        </div>
                                        <div class="stacked-distribution-bar" :class="{ 'is-empty': !row.segments.some(segment => segment.percent > 0 || segment.count > 0) }">
                                            <span
                                                v-for="segment in row.segments"
                                                :key="segment.key"
                                                class="stacked-distribution-segment"
                                                :data-tooltip="`${segment.percent.toFixed(1)}% ${segment.label}`"
                                                :aria-label="`${segment.percent.toFixed(1)}% ${segment.label}`"
                                                :style="{ width: `${segment.percent}%`, backgroundColor: segment.color, color: stackedSegmentTextColor(segment.color), textShadow: stackedSegmentTextShadow(segment.color) }"
                                            >
                                                <em v-if="shouldShowStackedSegmentLabel(row, segment)">{{ stackedSegmentInlineLabel(row, segment) }}</em>
                                            </span>
                                        </div>
                                    </div>
                                </div>
                                <p v-else-if="educationStackedDistributionLoading || educationStackedDistributionError" class="chart-empty-text"></p>
                                <p v-else class="chart-empty-text">当前地区和选中岗位暂无可展示的学历层次堆叠数据。</p>
                            </div>
                            <p v-if="topic.id === 'experience-requirement'" class="chart-explain-text">{{ experienceDistributionDescription }}</p>
                            <figure v-if="topic.id === 'experience-requirement'" class="sample-type-chart education-pie-chart" aria-labelledby="experience-pie-chart-title">
                                <figcaption>
                                    <span id="experience-pie-chart-title">整体经验要求</span>
                                    <small>
                                        {{ experienceDistributionScopeLabel }} · 样本数 {{ experienceDistributionTotal.toLocaleString('zh-CN') }} 条 · {{ experienceDistributionStatusText }}
                                    </small>
                                </figcaption>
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
                            <p v-if="topic.id === 'experience-requirement'" class="chart-explain-text stacked-distribution-analysis">{{ experienceStackedDistributionDescription }}</p>
                            <div v-if="topic.id === 'experience-requirement'" class="stacked-distribution-panel" aria-label="按选中岗位拆分的人才经验要求百分比分布">
                                <header class="stacked-distribution-head">
                                    <strong>按选中岗位拆分的人才经验要求</strong>
                                    <span>每行按 100% 归一化显示</span>
                                </header>
                                <div class="stacked-distribution-legend">
                                    <span v-for="bucket in EXPERIENCE_STACK_BUCKETS" :key="bucket.key">
                                        <i :style="{ backgroundColor: bucket.color }"></i>{{ bucket.label }}
                                    </span>
                                </div>
                                <div
                                    v-if="experienceStackedRows.length"
                                    class="stacked-distribution-list"
                                    role="img"
                                    aria-label="按选中岗位拆分的人才经验要求堆叠百分比横条图"
                                >
                                    <div v-for="row in experienceStackedRows" :key="row.key" class="stacked-distribution-row">
                                        <div class="stacked-distribution-label">
                                            <strong>{{ row.jobName }}（{{ row.total.toLocaleString('zh-CN') }}）</strong>
                                        </div>
                                        <div class="stacked-distribution-bar" :class="{ 'is-empty': !row.segments.some(segment => segment.percent > 0 || segment.count > 0) }">
                                            <span
                                                v-for="segment in row.segments"
                                                :key="segment.key"
                                                class="stacked-distribution-segment"
                                                :data-tooltip="`${segment.percent.toFixed(1)}% ${segment.label}`"
                                                :aria-label="`${segment.percent.toFixed(1)}% ${segment.label}`"
                                                :style="{ width: `${segment.percent}%`, backgroundColor: segment.color, color: stackedSegmentTextColor(segment.color), textShadow: stackedSegmentTextShadow(segment.color) }"
                                            >
                                                <em v-if="shouldShowStackedSegmentLabel(row, segment)">{{ stackedSegmentInlineLabel(row, segment) }}</em>
                                            </span>
                                        </div>
                                    </div>
                                </div>
                                <p v-else-if="experienceRowsLoading || experienceRowsError" class="chart-empty-text"></p>
                                <p v-else class="chart-empty-text">当前地区和选中岗位暂无可展示的人才经验分布数据。</p>
                            </div>
                            <p v-if="topic.id === 'salary-treatment'" class="chart-explain-text">{{ salaryDistributionDescription }}</p>
                            <figure v-if="topic.id === 'salary-treatment'" class="sample-type-chart salary-waterfall-chart" aria-labelledby="salary-waterfall-title">
                                <figcaption>
                                    <span id="salary-waterfall-title">整体薪资待遇情况</span>
                                    <small>
                                        {{ salaryDistributionScopeLabel }} · 样本数 {{ salaryDistributionTotal.toLocaleString('zh-CN') }} 条 · {{ salaryDistributionStatusText }}
                                    </small>
                                </figcaption>
                                <div class="sample-type-pie-layout salary-pie-layout">
                                    <div
                                        class="sample-type-pie salary-pie"
                                        :style="{ background: `conic-gradient(${salaryPieGradient})` }"
                                        role="img"
                                        :aria-label="salaryPieAriaLabel"
                                    >
                                        <div class="sample-type-pie-core">
                                            <strong>{{ salaryDistributionTopItem.percent.toFixed(2) }}%</strong>
                                            <span>{{ salaryDistributionTopItem.level }}</span>
                                        </div>
                                    </div>
                                    <div class="sample-type-legend salary-pie-legend" aria-label="薪资区间分布明细">
                                        <div v-for="item in salaryDistributionItems" :key="item.rawLevel" class="sample-type-item salary-pie-item">
                                            <span class="sample-type-dot" :style="{ backgroundColor: item.color }"></span>
                                            <span class="sample-type-name">{{ item.level }}</span>
                                            <span class="sample-type-count">{{ item.count.toLocaleString('zh-CN') }}</span>
                                            <span class="sample-type-percent">{{ item.percent.toFixed(2) }}%</span>
                                        </div>
                                    </div>
                                </div>
                            </figure>
                            <p v-if="topic.id === 'salary-treatment'" class="chart-explain-text stacked-distribution-analysis">{{ salaryStackedDistributionDescription }}</p>
                            <div v-if="topic.id === 'salary-treatment'" class="stacked-distribution-panel" aria-label="按选中岗位拆分的薪资区间百分比分布">
                                <header class="stacked-distribution-head">
                                    <strong>按选中岗位拆分的薪资区间</strong>
                                    <span>每行按 100% 归一化显示</span>
                                </header>
                                <div class="stacked-distribution-legend">
                                    <span v-for="bucket in SALARY_STACK_BUCKETS" :key="bucket.key">
                                        <i :style="{ backgroundColor: bucket.color }"></i>{{ bucket.label }}
                                    </span>
                                </div>
                                <div
                                    v-if="salaryStackedRows.length"
                                    class="stacked-distribution-list"
                                    role="img"
                                    aria-label="按选中岗位拆分的薪资区间堆叠百分比横条图"
                                >
                                    <div v-for="row in salaryStackedRows" :key="row.key" class="stacked-distribution-row">
                                        <div class="stacked-distribution-label">
                                            <strong>{{ row.jobName }}（{{ row.total.toLocaleString('zh-CN') }}）</strong>
                                        </div>
                                        <div class="stacked-distribution-bar" :class="{ 'is-empty': !row.segments.some(segment => segment.percent > 0 || segment.count > 0) }">
                                            <span
                                                v-for="segment in row.segments"
                                                :key="segment.key"
                                                class="stacked-distribution-segment"
                                                :data-tooltip="`${segment.percent.toFixed(1)}% ${segment.label}`"
                                                :aria-label="`${segment.percent.toFixed(1)}% ${segment.label}`"
                                                :style="{ width: `${segment.percent}%`, backgroundColor: segment.color, color: stackedSegmentTextColor(segment.color), textShadow: stackedSegmentTextShadow(segment.color) }"
                                            >
                                                <em v-if="shouldShowStackedSegmentLabel(row, segment)">{{ stackedSegmentInlineLabel(row, segment) }}</em>
                                            </span>
                                        </div>
                                    </div>
                                </div>
                                <p v-else-if="salaryStackedDistributionLoading || salaryStackedDistributionError" class="chart-empty-text"></p>
                                <p v-else class="chart-empty-text">当前地区和选中岗位暂无可展示的薪资区间堆叠数据。</p>
                            </div>
                            <div v-if="topic.jobGroupRows && topic.jobGroupRows.length" class="job-group-table-wrap" aria-label="面向岗位群表格">
                                <p v-if="selectedJobGroupDemandAnalysis" class="report-paragraph job-group-demand-analysis">
                                    {{ selectedJobGroupDemandAnalysis }}
                                </p>
                                <div class="job-group-hot-title">{{ selectedJobGroupDemandTableTitle }}</div>
                                <div class="talent-rank-table-wrap job-group-table-inner-wrap">
                                    <table class="talent-rank-table job-group-table">
                                        <colgroup>
                                            <col class="job-group-table-col--category-primary" />
                                            <col class="job-group-table-col--category-secondary" />
                                            <col class="job-group-table-col--name" />
                                            <col class="job-group-table-col--demand" />
                                            <col class="job-group-table-col--rank" />
                                        </colgroup>
                                        <thead>
                                            <tr>
                                                <th>岗位分类（一级）</th>
                                                <th>岗位分类（二级）</th>
                                                <th>岗位名称</th>
                                                <th>地区级岗位需求量</th>
                                                <th>地区级岗位需求量排序</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="row in getJobGroupRows(topic.jobGroupRows)" :key="row.key">
                                                <td class="job-group-table-type">
                                                    <span>{{ row.categoryL1 || '未标注' }}</span>
                                                </td>
                                                <td class="job-group-table-type">
                                                    <span>{{ row.categoryL2 || '未标注' }}</span>
                                                </td>
                                                <td class="job-group-table-name">
                                                    <span>{{ row.name }}</span>
                                                </td>
                                                <td class="job-group-demand-count">
                                                    {{ formatDemandCount(row.regionalDemandCount ?? null) }}
                                                </td>
                                                <td class="job-group-demand-rank">
                                                    {{ formatDemandRank(row.regionalDemandRank ?? null) }}
                                                </td>
                                            </tr>
                                            <tr v-if="jobGroupRankLoading && !getJobGroupRows(topic.jobGroupRows).length">
                                                <td colspan="5"></td>
                                            </tr>
                                            <tr v-else-if="!getJobGroupRows(topic.jobGroupRows).length">
                                                <td colspan="5">暂无当前地区筛选条件下的岗位群需求数据。</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                                <p v-if="regionalAllJobDemandAnalysis" class="report-paragraph job-group-demand-analysis regional-all-job-demand-analysis">
                                    {{ regionalAllJobDemandAnalysis }}
                                </p>
                                <div class="job-group-hot-title job-group-all-title">{{ regionalAllJobDemandTableTitle }}</div>
                                <div class="talent-rank-table-wrap job-group-table-inner-wrap">
                                    <table class="talent-rank-table job-group-table regional-all-job-table">
                                        <colgroup>
                                            <col class="job-group-table-col--category-primary" />
                                            <col class="job-group-table-col--category-secondary" />
                                            <col class="job-group-table-col--name" />
                                            <col class="job-group-table-col--demand" />
                                            <col class="job-group-table-col--rank" />
                                        </colgroup>
                                        <thead>
                                            <tr>
                                                <th>岗位分类（一级）</th>
                                                <th>岗位分类（二级）</th>
                                                <th>岗位名称</th>
                                                <th>地区级岗位需求量</th>
                                                <th>地区级岗位需求量排序</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="row in getRegionalAllJobRows()" :key="row.key">
                                                <td class="job-group-table-type">
                                                    <span>{{ row.categoryL1 || '未标注' }}</span>
                                                </td>
                                                <td class="job-group-table-type">
                                                    <span>{{ row.categoryL2 || '未标注' }}</span>
                                                </td>
                                                <td class="job-group-table-name">
                                                    <span>{{ row.name }}</span>
                                                </td>
                                                <td class="job-group-demand-count">
                                                    {{ formatDemandCount(row.regionalDemandCount ?? null) }}
                                                </td>
                                                <td class="job-group-demand-rank">
                                                    {{ formatDemandRank(row.regionalDemandRank ?? null) }}
                                                </td>
                                            </tr>
                                            <tr v-if="regionalAllJobRankLoading && !getRegionalAllJobRows().length">
                                                <td colspan="5"></td>
                                            </tr>
                                            <tr v-else-if="regionalAllJobRankError && !getRegionalAllJobRows().length">
                                                <td colspan="5"></td>
                                            </tr>
                                            <tr v-else-if="!getRegionalAllJobRows().length">
                                                <td colspan="5">暂无当前地区下的全部岗位需求数据。</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                            <p v-if="topic.sampleProvinceChart" class="report-paragraph sample-chart-body-text">{{ sampleSituationDisplayText }}</p>
                            <figure v-if="topic.sampleProvinceChart" class="sample-province-chart" aria-labelledby="sample-province-chart-title">
                                <figcaption>
                                    <span id="sample-province-chart-title">{{ sampleEnterpriseDistributionTitle }}</span>
                                    <small>数据来源：锐思数据库 resset_lecocompinduinfo，本机 MySQL 实时核验 {{ provinceEnterpriseTotalCount.toLocaleString('zh-CN') }} 条；{{ sampleDistributionStatusText }}</small>
                                </figcaption>
                                <p v-if="sampleSituationAnalysisSourceText" class="industry-scale-source-text">
                                    来源：{{ sampleSituationAnalysisSourceText }}
                                </p>
                                <div v-if="enterpriseDistributionChainBars.length" class="enterprise-chain-chart" role="img" :aria-label="sampleEnterpriseDistributionAriaLabel">
                                    <span class="enterprise-chain-yaxis">个</span>
                                    <div class="enterprise-chain-plot">
                                        <div v-for="item in enterpriseDistributionChainBars" :key="item.key" class="enterprise-chain-column">
                                            <span class="enterprise-chain-value">{{ item.count.toLocaleString('zh-CN') }}</span>
                                            <div class="enterprise-chain-bar-wrap">
                                                <span class="enterprise-chain-bar" :style="{ height: `${item.heightPercent}%` }"></span>
                                            </div>
                                            <span class="enterprise-chain-label">{{ item.label }}</span>
                                        </div>
                                    </div>
                                    <span class="enterprise-chain-xaxis">选择链路</span>
                                </div>
                                <p v-else class="chart-empty-text">{{ selectedSampleRegionLabel }}样本企业区域分布暂未返回数据。</p>
                            </figure>
                            <p v-if="topic.sampleProvinceChart" class="report-paragraph sample-chart-body-text sample-type-prelude-text">{{ enterpriseTypeDistributionDescription }}</p>
                            <figure v-if="topic.sampleProvinceChart" class="sample-type-chart sample-enterprise-type-chart" aria-labelledby="sample-type-chart-title">
                                <figcaption>
                                    <span id="sample-type-chart-title">图1-2 {{ enterpriseTypeScopeLabel }}样本企业类型分布（按企业登记类型归并）</span>
                                    <small>按 CompType 字段实时归并为国有、私营、外资、港澳台等类型，共 {{ enterpriseTypeTotalCount.toLocaleString('zh-CN') }} 条。</small>
                                </figcaption>
                                <p v-if="sampleDistributionLoading" class="chart-empty-text"></p>
                                <div v-else-if="enterpriseTypeDistribution.length" class="sample-type-pie-layout">
                                    <div
                                        class="sample-type-pie"
                                        :style="{ background: `conic-gradient(${enterpriseTypePieGradient})` }"
                                        role="img"
                                        :aria-label="enterpriseTypeDistributionAriaLabel"
                                    >
                                        <div class="sample-type-pie-core">
                                            <strong>{{ enterpriseTypeDistribution[0]?.percent.toFixed(2) }}%</strong>
                                            <span>{{ enterpriseTypeDistribution[0]?.category || '暂无数据' }}</span>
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
                                <p v-else class="chart-empty-text">{{ enterpriseTypeEmptyText }}</p>
                            </figure>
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
                            <div v-if="topic.id === 'regional-background'" class="regional-policy-background">
                                <template v-if="regionalPolicyBackgroundParagraphList.length">
                                    <p
                                        v-for="(paragraph, index) in regionalPolicyBackgroundParagraphList"
                                        :key="`regional-policy-background-${index}`"
                                        class="regional-policy-background-text"
                                    >
                                        {{ paragraph }}
                                    </p>
                                </template>
                                <p v-else class="regional-policy-background-empty">
                                    {{ regionalPolicyBackgroundEmptyText }}
                                </p>
                            </div>
                            <p v-if="topic.id === 'regional-spatial-layout'" class="chart-explain-text">{{ regionalSpatialLayoutDescription }}</p>
                            <div v-if="topic.id === 'regional-spatial-layout'" class="regional-industry-map-inline">
                                <div class="regional-industry-map-status">
                                    <span v-if="!regionalIndustryMapLoading && !regionalIndustryMapError && (regionalIndustryMapData || regionalIndustryScopedMapData)">
                                        数据来源：锐思数据库，样本企业 {{ regionalIndustryDisplayTotal.toLocaleString('zh-CN') }} 家，更新时间 {{ regionalIndustryDisplayGeneratedAt }}
                                    </span>
                                </div>
                                <div
                                    class="regional-map-host regional-industry-map-host"
                                    data-regional-industry-map-host
                                    aria-label="区域低空经济空间布局地图"
                                ></div>
                            </div>
                            <section
                                v-if="topic.id === 'province-key-enterprises'"
                                class="province-key-enterprises"
                                aria-labelledby="province-key-enterprises-title"
                            >
                                <p id="province-key-enterprises-title" class="report-paragraph">
                                    根据公开信息，{{ provinceKeyEnterprisesProvinceLabel }}低空经济领域重点企业如下：
                                </p>
                                <div class="regional-industry-map-status">
                                    <span v-if="!provinceKeyEnterprisesLoading && provinceKeyEnterprisesDisplayData">
                                        已同步省级重点企业库，共 {{ provinceKeyEnterprisesDisplayData.total.toLocaleString('zh-CN') }} 家。数据来源：{{ provinceKeyEnterprisesSourceText }}。
                                    </span>
                                </div>
                                <div class="talent-rank-table-wrap province-key-enterprises-table-wrap" aria-label="省级低空经济重点企业表">
                                    <table class="talent-rank-table province-key-enterprises-table">
                                        <thead>
                                            <tr>
                                                <th>序号</th>
                                                <th>企业名称</th>
                                                <th>主营业务</th>
                                                <th>企业所处产业链环节</th>
                                                <th>需求岗位</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-if="!provinceKeyEnterpriseRows.length">
                                                <td colspan="5">暂无该省份重点企业数据。</td>
                                            </tr>
                                            <tr v-for="row in provinceKeyEnterpriseRows" :key="row.key">
                                                <td>{{ row.index }}</td>
                                                <td>{{ row.name }}</td>
                                                <td>{{ row.business }}</td>
                                                <td>{{ row.chain }}</td>
                                                <td>{{ row.demandJobs }}</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </section>
                            <section
                                v-if="topic.id === 'key-application-scenes'"
                                class="province-application-scenarios"
                                aria-label="省级低空经济应用场景"
                            >
                                <div class="regional-industry-map-status">
                                    <span v-if="!provinceApplicationScenariosLoading && provinceApplicationScenariosData && provinceApplicationScenariosSourceText">
                                        数据来源：{{ provinceApplicationScenariosSourceText }}
                                    </span>
                                </div>
                                <template v-if="provinceApplicationScenariosData">
                                    <p
                                        v-for="(paragraph, index) in provinceApplicationScenariosData.paragraphs"
                                        :key="`province-application-scenario-paragraph-${index}`"
                                        class="report-paragraph"
                                    >
                                        {{ paragraph }}
                                    </p>
                                    <div
                                        v-if="provinceApplicationScenariosData.rows.length"
                                        class="talent-rank-table-wrap province-application-scenarios-table-wrap"
                                        aria-label="省级低空经济应用场景表"
                                    >
                                        <table class="talent-rank-table province-application-scenarios-table">
                                            <thead>
                                                <tr>
                                                    <th>序号</th>
                                                    <th>本地产业</th>
                                                    <th>低空技术赋能点</th>
                                                    <th>需求岗位</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                <tr
                                                    v-for="row in provinceApplicationScenariosData.rows"
                                                    :key="`application-scenario-${row.sequence}-${row.localIndustry}`"
                                                >
                                                    <td>{{ row.sequence }}</td>
                                                    <td>{{ row.localIndustry }}</td>
                                                    <td>{{ row.enablement }}</td>
                                                    <td>{{ row.demandJobs }}</td>
                                                </tr>
                                            </tbody>
                                        </table>
                                    </div>
                                </template>
                                <p v-else-if="!provinceApplicationScenariosLoading" class="regional-section-placeholder">
                                    暂无{{ provinceApplicationScenariosProvinceLabel }}低空经济应用场景内容。
                                </p>
                            </section>
                            <p v-if="topic.id === 'demand-gap' && nationalDemandAnalysisData?.content" class="report-paragraph national-demand-analysis-text">
                                {{ nationalDemandAnalysisData.content }}
                            </p>
                            <p
                                v-else-if="false && topic.id === 'demand-gap' && nationalDemandAnalysisError"
                                class="national-demand-analysis-text national-demand-analysis-text--muted"
                            >
                                全国人才需求分布分析暂未生成，以下地图仍按实时岗位数据展示。
                            </p>
                            <p v-if="topic.id === 'demand-gap' && nationalDemandAnalysisSourceText" class="national-demand-analysis-source">
                                来源：{{ nationalDemandAnalysisSourceText }}
                            </p>
                            <section
                                v-if="topic.id === 'demand-gap'"
                                class="regional-industry-map-inline talent-demand-map-inline"
                                aria-label="全国省级岗位需求地图"
                            >
                                <div class="regional-industry-map-status">
                                    <span v-if="!talentDemandMapLoading && !talentDemandMapError && talentDemandMapData">
                                        数据来源：{{ talentDemandMapData.source.database }} · {{ talentDemandMapData.source.table }}，岗位总量
                                        {{ talentDemandMapData.total.toLocaleString('zh-CN') }} 个，更新时间 {{ talentDemandMapData.generatedAt }}
                                    </span>
                                </div>
                                <div
                                    class="regional-map-host talent-demand-map-host"
                                    data-talent-demand-map-host
                                    aria-label="全国无人机产业岗位需求总量地图"
                                ></div>
                                <p class="chart-explain-text">
                                    该图按全国口径请求岗位需求数据，展示全国省级岗位记录的空间分布、需求强度和高频招聘职位。
                                </p>
                            </section>
                            <section
                                v-if="topic.id === 'demand-gap'"
                                class="talent-rank-panel talent-demand-rank-panel"
                                aria-labelledby="talent-rank-title-main"
                            >
                                <header class="talent-rank-head">
                                    <div>
                                        <span class="talent-rank-kicker">全国岗位</span>
                                        <h5 id="talent-rank-title-main">全国低空产业企业招聘热度TOP20岗位情况</h5>
                                    </div>
                                </header>

                                <div class="talent-rank-meta">
                                    <span v-if="!talentRankLoading && !talentRankError">数据更新时间 {{ talentRankData?.generatedAt || '—' }}</span>
                                </div>

                                <div class="talent-rank-table-wrap talent-demand-rank-table-wrap">
                                    <table class="talent-rank-table talent-demand-rank-table" aria-readonly="true">
                                        <thead>
                                            <tr>
                                                <th>岗位热度排序</th>
                                                <th>岗位名称</th>
                                                <th>需求量</th>
                                                <th>岗位职责</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="(row, index) in talentRankRows" :key="row.key">
                                                <td>{{ index + 1 }}</td>
                                                <td>
                                                    <span>{{ row.title }}</span>
                                                </td>
                                                <td>{{ formatDemandCount(row.nationalCount) }}</td>
                                                <td class="talent-demand-duty-cell">{{ row.responsibility }}</td>
                                            </tr>
                                            <tr v-if="!talentRankLoading && talentRankError && !talentRankRows.length">
                                                <td colspan="4"></td>
                                            </tr>
                                            <tr v-else-if="!talentRankLoading && !talentRankRows.length">
                                                <td colspan="4">暂无当前筛选条件下的岗位需求排名数据。</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </section>
                            <section
                                v-if="topic.id === 'regional-demand-scope'"
                                class="regional-job-demand-scope"
                                aria-label="区域范围岗位需求分析"
                            >
                                <div class="regional-industry-map-status">
                                    <span v-if="!regionalJobDemandScopeLoading && !regionalJobDemandScopeError && regionalJobDemandScopeData">
                                        数据口径：{{ regionalJobDemandScopeLabel }}，更新时间 {{ regionalJobDemandScopeData.generatedAt }}
                                    </span>
                                </div>
                                <p v-if="regionalJobDemandScopeAnalysis" class="report-paragraph">
                                    {{ regionalJobDemandScopeAnalysis }}
                                </p>
                                <p
                                    v-else-if="!regionalJobDemandScopeLoading"
                                    class="regional-section-placeholder"
                                >
                                    暂无当前区域范围岗位需求分析数据。
                                </p>
                                <figure
                                    v-if="regionalJobDemandScopeRows.length"
                                    class="regional-job-demand-chart"
                                    aria-label="区域范围招聘人才数量柱状图"
                                >
                                    <figcaption>{{ regionalJobDemandScopeChartTitle }}</figcaption>
                                    <div class="regional-job-demand-unit">单位：人</div>
                                    <div
                                        class="regional-job-demand-bars"
                                        :style="{ '--regional-bar-count': String(Math.max(regionalJobDemandScopeRows.length, 1)) }"
                                    >
                                        <div
                                            v-for="row in regionalJobDemandScopeRows"
                                            :key="row.label"
                                            class="regional-job-demand-bar-item"
                                        >
                                            <span class="regional-job-demand-value">{{ row.count.toLocaleString('zh-CN') }}</span>
                                            <span
                                                class="regional-job-demand-bar"
                                                :style="{ height: `${regionalJobDemandScopeBarHeight(row.count)}%` }"
                                            ></span>
                                            <strong>{{ row.label }}</strong>
                                        </div>
                                    </div>
                                </figure>
                            </section>
                                <div v-for="table in topic.policyTables" :key="table.title" class="policy-layout-block">
                                    <p v-if="table.intro" class="policy-table-intro">{{ table.intro }}</p>
                                    <h5>{{ table.title }}</h5>
                                    <div class="policy-table-wrap" :aria-label="`${table.title}政策清单`">
                                        <table class="policy-data-table">
                                        <thead>
                                            <tr>
                                                <th>发文时间</th>
                                                <th>发文部门</th>
                                                <th>政策名称</th>
                                                <th>政策重点内容</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr
                                                v-for="(row, index) in normalizePolicyTableRows(table.rows)"
                                                :key="policyTableRowKey(table.title, row, index)"
                                            >
                                                <td>{{ row.publishTime }}</td>
                                                <td>{{ row.department }}</td>
                                                <td>{{ row.title }}</td>
                                                <td class="policy-focus-cell">{{ row.focusContent }}</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </div>

                            <section
                                v-for="subtopic in topic.children"
                                :id="subtopic.id"
                                :key="subtopic.id"
                                class="report-section section-level-4"
                                data-report-section
                            >
                                <h5>{{ resolveReportTopicTitle(subtopic) }}</h5>
                                <div v-if="subtopic.htmlContent" class="dify-content" v-html="subtopic.htmlContent"></div>
                                <div v-else-if="subtopic.htmlLoading" class="dify-content dify-content--loading" aria-busy="true">
                                    <div class="dify-skeleton">
                                        <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--heading"></span>
                                        <span class="skeleton-pill dify-skeleton-line"></span>
                                        <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                        <span class="skeleton-pill dify-skeleton-line"></span>
                                        <span class="skeleton-pill dify-skeleton-line dify-skeleton-line--short"></span>
                                    </div>
                                </div>
                                <div v-else-if="subtopic.htmlError" class="dify-content dify-content--error">
                                    <p v-for="paragraph in visibleReportParagraphs(subtopic.paragraphs)" :key="paragraph" class="report-paragraph">
                                        {{ paragraph }}
                                    </p>
                                </div>
                                <template v-else>
                                    <p v-for="paragraph in visibleReportParagraphs(subtopic.paragraphs)" :key="paragraph" class="report-paragraph">
                                        {{ paragraph }}
                                    </p>
                                </template>
                                <div
                                    v-if="keyEnterpriseRecruitmentRows(subtopic.id).length"
                                    class="key-enterprise-recruitment"
                                    :aria-label="keyEnterpriseRecruitmentTableTitle(subtopic)"
                                >
                                    <h6>{{ keyEnterpriseRecruitmentTableTitle(subtopic) }}</h6>
                                    <table class="key-enterprise-recruitment-table">
                                        <thead>
                                            <tr>
                                                <th>岗位名称</th>
                                                <th>学历要求</th>
                                                <th>经验要求</th>
                                                <th>岗位职责要求</th>
                                                <th>薪资（年薪）</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            <tr v-for="row in keyEnterpriseRecruitmentRows(subtopic.id)" :key="`${subtopic.id}-${row.company}-${row.post}`">
                                                <td>{{ displayRecruitmentJobName(row) }}</td>
                                                <td>{{ splitRecruitmentRequirement(row).education }}</td>
                                                <td>{{ splitRecruitmentRequirement(row).experience }}</td>
                                                <td>{{ splitRecruitmentRequirement(row).responsibility }}</td>
                                                <td>{{ formatRecruitmentAnnualSalary(row.salary) }}</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                    <p class="key-enterprise-recruitment-source">
                                        {{ keyEnterpriseRecruitmentSourceText(subtopic.id) }}
                                    </p>
                                </div>
                            </section>
                        </section>
                    </section>
                </section>
            </article>
            <div v-if="liveReportActive" class="live-report-tail" aria-live="polite">
                <span class="live-report-tail-dot" aria-hidden="true"></span>
                <span>{{ liveReportTailText }}</span>
            </div>
        </main>
    </div>
</template>

<script setup lang="ts">
import * as echarts from 'echarts';
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import {
    getDifyApplicationFieldEndpoint,
    getDifySectionEndpoint,
    getIndustryChainEndpoint,
    getMacroBackgroundEndpoint,
    getMacroBackgroundStreamEndpoint,
    getPolicyContentBaseUrl,
    getPolicyStoreEndpoint,
    getRegionalIndustryMapEndpoint,
    getRegionalPolicyBackgroundEndpoint,
    getSampleDistributionEndpoint,
    getSampleSituationEndpoints,
    getSurveyPurposeEndpoint,
    getTalentDemandMapEndpoint
} from '@/talent-demand-report/policyContentApi';
import {
    cacheReportTaskResponse,
    createCachedJsonResponse,
    getReportTaskById,
    getReportTaskBySelection,
    hydratePartialReportTaskSnapshot,
    hydrateReportTaskSnapshot,
    hydrateReportTaskSnapshotBundle,
    isReportTaskCacheComplete,
    readReportTaskCachedResponseAsync,
    refreshReportTaskFromBackend,
    type ReportTask,
    type ReportTaskSelection,
    type ReportTaskSnapshotManifest
} from '@/talent-demand-report/reportTaskStore';
import {
    advanceLiveReportProgress,
    calculateLiveReportProgress,
    type LiveReportProgress
} from '@/talent-demand-report/liveReportProgress';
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
import provinceKeyEnterprisesFallbackStore from '../../../../scripts/data/province_key_enterprises.json';

interface PolicyRow {
    publishDate?: string;
    publish_time?: string;
    title?: string;
    policy_name?: string;
    content?: string;
    focus_content?: string;
    source_content?: string;
    department?: string;
    source_name?: string;
    urls?: string[];
    tableTitle?: string;
}

interface PolicyTable {
    title: string;
    intro?: string;
    rows: PolicyRow[];
}

interface PolicyTableDisplayRow {
    publishTime: string;
    department: string;
    title: string;
    focusContent: string;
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
    categoryL1?: string;
    categoryL2?: string;
    demandSortCount?: number;
    regionalDemandCount?: number | null;
    regionalDemandRank?: number | null;
}

interface ReportNode {
    id: string;
    title: string;
    level: number;
    paragraphs?: string[];
    policyTables?: PolicyTable[];
    jobGroupRows?: JobGroupRow[];
    sampleProvinceChart?: boolean;
    capabilityRequirement?: JobCapabilityRequirementSection;
    capabilityTableNumber?: number;
    htmlContent?: string;
    htmlLoading?: boolean;
    htmlError?: string;
    children: ReportNode[];
}

interface JobCapabilityRequirementGroup {
    key: string;
    label: string;
    items: string[];
}

interface JobCapabilityRequirementSection {
    key: string;
    name: string;
    description: string;
    groups: JobCapabilityRequirementGroup[];
}

interface ProvinceEnterpriseCount {
    province: string;
    count: number;
}

interface SampleDistributionPathRow {
    label?: string;
    province?: string;
    region?: string;
    scopeType?: string;
    count?: number | string;
}

interface EnterpriseTypeDistribution {
    category: string;
    count: number;
    percent: number;
    color: string;
}

interface SampleChainDistribution {
    layer: string;
    count: number;
    percent: number;
    category?: string;
    industry?: string;
    name?: string;
    label?: string;
    type?: string;
    segment?: string;
    companies?: string[] | string;
    companySamples?: string[];
    sampleCompanies?: string[];
    company_names?: string[];
    company?: string;
}

interface SampleDistributionData {
    generatedAt?: string;
    scope?: { region?: string | null; province?: string | null; city?: string | null; district?: string | null; regionProvinces?: string[]; jobCount?: number; postCount?: number; positionCount?: number };
    total: number;
    enterpriseTotal?: number;
    enterpriseTypeTotal?: number;
    chainTotal?: number;
    unknownChainCount?: number;
    chartRows?: SampleDistributionPathRow[];
    selectionPathRows?: SampleDistributionPathRow[];
    chainCategoryRows?: SampleChainDistribution[];
    chainIndustryRows?: SampleChainDistribution[];
    categoryRows?: SampleChainDistribution[];
    industryRows?: SampleChainDistribution[];
    chainDistribution?: SampleChainDistribution[];
    industryChainRows?: SampleChainDistribution[];
    provinces: ProvinceEnterpriseCount[];
    enterpriseTypes: EnterpriseTypeDistribution[];
}

interface SampleDistributionResponse {
    ok: boolean;
    data?: SampleDistributionData;
    error?: string;
}

interface SampleSituationAnalysisData {
    content: string;
    sources: string[];
    generatedAt?: string;
    fallback?: boolean;
}

interface SampleSituationAnalysisResponse {
    ok?: boolean;
    success?: boolean;
    data?: {
        content?: string;
        paragraph?: string;
        analysis?: string;
        sources?: unknown;
        source?: unknown;
        references?: unknown;
        citations?: unknown;
        generatedAt?: string;
        fallback?: boolean;
    };
    content?: string;
    paragraph?: string;
    analysis?: string;
    sources?: unknown;
    source?: unknown;
    references?: unknown;
    citations?: unknown;
    generatedAt?: string;
    fallback?: boolean;
    error?: string;
    message?: string;
}

interface EnterpriseDistributionChainItem {
    key: string;
    label: string;
    count: number;
    scopeType?: string;
}

interface RegionalIndustryType {
    category: string;
    count: number;
    percent: number;
    color: string;
}

interface RegionalIndustryProvince {
    province: string;
    city?: string;
    district?: string;
    region?: string;
    name?: string;
    label?: string;
    regionName?: string;
    area?: string;
    地区?: string;
    count: number;
    percent: number;
    enterpriseTypes: RegionalIndustryType[];
}

interface RegionalIndustryMapData {
    generatedAt: string;
    total: number;
    scope?: { region?: string | null; regionArea?: string | null; region_area?: string | null; province?: string | null; city?: string | null; district?: string | null };
    provinces: RegionalIndustryProvince[];
    chartRows?: RegionalIndustryProvince[];
    enterpriseTypes?: RegionalIndustryType[];
}

interface RegionalIndustryMapResponse {
    ok: boolean;
    data?: RegionalIndustryMapData;
    error?: string;
}

interface IndustryScaleApiData {
    content: string;
    analysis: string;
    sources: string[];
    scope?: { region?: string | null; province?: string | null; city?: string | null; district?: string | null; major?: string | null; professional?: string | null };
    filter?: { scope?: string | null; province?: string | null; city?: string | null; district?: string | null; cityContext?: string | null; city_context?: string | null } | null;
    generatedAt?: string;
}

interface IndustryScaleApiResponse {
    ok?: boolean;
    success?: boolean;
    data?: Partial<IndustryScaleApiData> & {
        source?: unknown;
        references?: unknown;
        citation?: unknown;
        citations?: unknown;
        dataDescription?: string;
        data_description?: string;
        summary?: string;
        filter?: IndustryScaleApiData['filter'];
    };
    content?: string;
    analysis?: string;
    sources?: unknown;
    source?: unknown;
    error?: string;
    message?: string;
}

interface ProvinceKeyEnterpriseRawRow {
    index?: number | string;
    name?: string;
    business?: string;
    chain?: string;
    Chain?: string;
    产业链?: string;
    产业链环节?: string;
    企业所处产业链环节?: string;
    scale?: string;
    demandJobs?: string[] | string;
    source?: { chain?: string; [key: string]: unknown } | Record<string, unknown>;
    序号?: number | string;
    企业名称?: string;
    主营业务?: string;
    企业规模?: string;
    需求岗位?: string[] | string;
}

interface ProvinceKeyEnterprisesData {
    province: string;
    total: number;
    rows: ProvinceKeyEnterpriseRawRow[];
    source?: string | Record<string, unknown>;
    filter?: string | Record<string, unknown>;
}

interface ProvinceKeyEnterprisesResponse extends ProvinceKeyEnterprisesData {
    ok: boolean;
    error?: string;
}

interface ProvinceKeyEnterpriseDisplayRow {
    key: string;
    index: number | string;
    name: string;
    business: string;
    chain: string;
    demandJobs: string;
}

interface ProvinceApplicationScenariosData {
    province: string;
    paragraphs: string[];
    rows: Array<{
        sequence?: number | string;
        localIndustry?: string;
        enablement?: string;
        demandJobs?: string;
    }>;
    source?: unknown;
    generatedAt?: string;
}

interface ProvinceApplicationScenariosResponse {
    ok?: boolean;
    success?: boolean;
    province?: string;
    data?: Record<string, unknown>;
    paragraphs?: unknown;
    content?: unknown;
    text?: unknown;
    summary?: unknown;
    rows?: unknown;
    scenarios?: unknown;
    items?: unknown;
    source?: unknown;
    generatedAt?: string;
    error?: string;
    message?: string;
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
    data?: TalentDemandMapData & {
        chartRows?: unknown;
    };
    error?: string;
}

interface NationalDemandAnalysisData {
    content: string;
    sources: string[];
    fallback?: boolean;
    generatedAt?: string;
}

interface NationalDemandAnalysisResponse {
    ok?: boolean;
    success?: boolean;
    data?: {
        content?: string;
        paragraph?: string;
        analysis?: string;
        sources?: unknown;
        source?: unknown;
        references?: unknown;
        citations?: unknown;
        fallback?: boolean;
        generatedAt?: string;
    };
    content?: string;
    paragraph?: string;
    analysis?: string;
    sources?: unknown;
    source?: unknown;
    references?: unknown;
    citations?: unknown;
    fallback?: boolean;
    generatedAt?: string;
    error?: string;
    message?: string;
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

interface ProvinceSchoolDistributionItem {
    id: number;
    title: string;
    code?: string;
    province: string;
    city: string;
    county: string;
}

interface ProvinceSchoolDetailItem {
    schoolId: number;
    schoolMajorId?: number;
    sourceFieldCount?: number;
    sourceRowNumber?: number;
    schoolName: string;
    province: string;
    city: string;
    college: string;
    establishDate: string;
    trainingObjective: string;
    courses: string;
    trainingConditions: string;
    schoolEnterpriseCooperation: string;
    certificateAchievements: string;
    teacherTeam: string;
    employmentDirection?: string;
    doubleHigh?: string;
    militaryOriented?: string;
    vocationalTraining?: string;
    premiumCourses?: string;
    planningTextbooks?: string;
    resourceDatabase?: string;
    teachingAchievementAwards?: string;
    industryCollege?: string;
    twoIntegration?: string;
    apprenticeship?: string;
    skillCompetitionAwards?: string;
}

interface ProvinceSchoolDetailSource {
    table?: string;
    file?: string;
    batchId?: string;
    fileSha256?: string;
    sheet?: string;
    updatedAt?: string;
}

interface ProvinceSchoolDistributionData {
    filter?: {
        major_id?: number;
        province?: string;
        city?: string;
        county?: string;
        school_level?: string;
        grade?: string;
    };
    list: ProvinceSchoolDistributionItem[];
    total?: number;
    province_stats?: Array<{ province: string; count: number }>;
    school_details?: ProvinceSchoolDetailItem[];
    school_detail_total?: number;
    school_detail_limit?: number;
    school_detail_source?: ProvinceSchoolDetailSource;
}

interface ProvinceSchoolDistributionResponse {
    ok: boolean;
    data?: ProvinceSchoolDistributionData;
    error?: string;
}

interface ProvinceSchoolDistributionAnalysisData {
    content?: string;
    confidence?: string;
    sources?: unknown[];
    generatedAt?: string;
    fallback?: boolean;
    fallbackReason?: string;
    cached?: boolean;
}

interface ProvinceSchoolDistributionAnalysisResponse {
    ok: boolean;
    data?: ProvinceSchoolDistributionAnalysisData;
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

type SectionApiData = Record<string, unknown>;

interface SectionApiResponse {
    ok?: boolean;
    success?: boolean;
    data?: unknown;
    error?: string;
}

interface SectionMetricRow {
    label: string;
    value: string;
}

interface PositionProfile {
    positionId?: number;
    positionTitle?: string;
    positionType?: string;
    jobDutyShort?: string;
    jobDutyPoints?: string[];
    knowledgePoints?: string[];
    skillFlightPoints?: string[];
    skillMaintenancePoints?: string[];
    skillDataPoints?: string[];
    skillApplicationPoints?: string[];
    skillSoftPoints?: string[];
    qualitySafetyPoints?: string[];
    qualityResponsibilityPoints?: string[];
    qualityRigorPoints?: string[];
    qualityResiliencePoints?: string[];
    qualityTeamworkPoints?: string[];
    certificateText?: string;
    sourceNotes?: string;
    updatedAt?: string;
}

interface ClawPositionRow {
    id: number;
    parent_id?: number;
    level?: number;
    title: string;
    type?: string;
}

interface TalentDemandRankItem {
    title: string;
    count: number;
    rank: number;
    positionCategoryL1?: string;
    positionCategoryL2?: string;
    position_category_l1?: string;
    position_category_l2?: string;
    positionProfile?: PositionProfile;
    match_score?: number | string;
    score?: number | string;
    similarity?: number | string;
    匹配度?: number | string;
    duty?: unknown;
    responsibility?: unknown;
    responsibilities?: unknown;
    jobDuty?: unknown;
    job_duty?: unknown;
    responsibilityRequirement?: unknown;
    responsibility_requirement?: unknown;
    description?: unknown;
}

interface TalentDemandOtherTitle {
    title: string;
    nationalCount: number;
    nationalRank: number;
    positionCategoryL1?: string;
    positionCategoryL2?: string;
    position_category_l1?: string;
    position_category_l2?: string;
    positionProfile?: PositionProfile;
    match_score?: number | string;
    score?: number | string;
    similarity?: number | string;
    匹配度?: number | string;
    duty?: unknown;
    responsibility?: unknown;
    responsibilities?: unknown;
    jobDuty?: unknown;
    job_duty?: unknown;
    responsibilityRequirement?: unknown;
    responsibility_requirement?: unknown;
    description?: unknown;
}

interface TalentDemandRankData {
    generatedAt: string;
    scope: {
        region?: string | null;
        province: string;
        city: string | null;
        major?: string | null;
    };
    total?: {
        nationalJobCount?: number;
        regionalJobCount?: number;
    };
    national: TalentDemandRankItem[];
    regional: TalentDemandRankItem[];
    otherTitles: TalentDemandOtherTitle[];
    selectedPositionProfiles?: PositionProfile[];
    requestKey?: string;
}

interface TalentDemandRankResponse {
    ok: boolean;
    data?: TalentDemandRankData & {
        chartRows?: unknown;
        scopeLabel?: string;
        jobSampleCount?: number;
    };
    error?: string;
}

interface RegionalJobDemandScopeRow {
    rank?: number;
    label: string;
    city?: string;
    province?: string;
    count: number;
    demandCount?: number;
    percent?: number;
    topTitles?: Array<{ title: string; count: number }>;
}

interface RegionalJobDemandScopeData {
    generatedAt: string;
    scope?: {
        region?: string | null;
        province?: string | null;
        city?: string | null;
        major?: string | null;
        scopeType?: string | null;
        regionProvinces?: string[];
        ignoredLocationParams?: {
            province?: string | null;
            city?: string | null;
            district?: string | null;
            reason?: string | null;
        } | null;
    };
    fallback?: string;
    fallbackReason?: string;
    message?: string;
    totalDemand?: number;
    total?: number;
    rows?: RegionalJobDemandScopeRow[];
    chartRows?: RegionalJobDemandScopeRow[];
    analysisTitles?: string[];
}

interface RegionalJobDemandScopeResponse {
    ok: boolean;
    data?: RegionalJobDemandScopeData;
    error?: string;
}

interface TalentDemandRankRow {
    key: string;
    title: string;
    nationalCount: number | null;
    nationalRank: number | null;
    responsibility: string;
    positionCategoryL1?: string;
    positionCategoryL2?: string;
    position_category_l1?: string;
    position_category_l2?: string;
    positionProfile?: PositionProfile;
}

interface TalentDemandRankRequestSnapshot {
    key: string;
    limit: number;
    rankScope?: 'selected' | 'national';
    includeMajor?: boolean;
    includePositions?: boolean;
    province: string;
    city: string;
    district: string;
    regionArea: string;
    selectionContext: string;
    majorId: number;
    majorTitle: string;
    grade: string;
    gradeLabel: string;
    positionLabel: string;
    positionL1Ids: number[];
    positionL2Ids: number[];
    positionL3Ids: number[];
    effectivePositionIds: number[];
}

interface CatalogItem {
    id: string;
    label: string;
    level: number;
    hasChildren: boolean;
    parentId: string | null;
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
const route = useRoute();
const router = useRouter();
const navRef = ref<HTMLElement | null>(null);
const activeId = ref('survey-overview');
const activePanel = ref<'basic' | 'outline'>('outline');
const catalogButtonRefs = new Map<string, HTMLElement>();
const completedCatalogIds = ref(new Set<string>());
const streamVisibleCatalogIds = ref<Set<string>>(new Set());
const hiddenCatalogIds = new Set(['technology-evolution-summary']);
const liveMacroParagraphs = ref<string[]>([]);
const liveMacroPolicyTables = ref<PolicyTable[]>([]);
const regionalPolicyBackground = ref('');
const regionalPolicySources = ref<unknown[]>([]);
const livePolicyLoading = ref(false);
const livePolicyError = ref('');
const industryChainData = ref<IndustryChainData | null>(null);
const industryChainLoading = ref(false);
const industryChainError = ref('');
const activeIndustryChainLayer = ref('中游');
const expandedIndustryNode = ref('');
const exportingReport = ref(false);
const pdfMvpExporting = ref(false);
const pdfMvpProgressLabel = ref('');
const exportExpandAllIndustryLayers = ref(false);
const REPORT_SELECTION_STORAGE_KEY = 'talent-demand-report.selection.v1';
const REPORT_STREAM_PLAYBACK_TIME_SCALE = 0.5;
function reportStreamPlaybackDelay(milliseconds: number) {
    return Math.max(1, Math.round(milliseconds * REPORT_STREAM_PLAYBACK_TIME_SCALE));
}
const reportStreamPlaybackStyle = {
    '--report-stream-playback-duration': `${reportStreamPlaybackDelay(180)}ms`
};
const REPORT_STREAM_CURTAIN_MS = reportStreamPlaybackDelay(200);
const REPORT_STREAM_VISUAL_MIN_WAIT_MS = 450;
const REPORT_STREAM_VISUAL_MAX_WAIT_MS = 2000;
const REPORT_STREAM_VISUAL_POLL_MS = 140;
const reportStreamingEnabled = ref(true);
const reportStreamBooting = ref(true);
const reportStreamStarted = ref(false);
const reportStreamCompleted = ref(false);
const reportStreamVisibleCount = ref(0);
const reportStreamTotalCount = ref(0);
const reportStreamInstantVisibleCount = ref(0);
const reportStreamCurrentLabel = ref('准备生成报告');
let reportStreamQueue: HTMLElement[] = [];
let reportStreamCursor = 0;
let reportStreamTimer: number | null = null;
let reportStreamStartTimer: number | null = null;
let reportStreamBootingTimer: number | null = null;
let reportStreamTypingTimer: number | null = null;
let reportStreamHiddenAt = 0;
let reportStreamVisualRefreshFrame: number | null = null;
let reportStreamObserver: MutationObserver | null = null;
const reportStreamSeenElements = new WeakSet<Element>();
const reportStreamOriginalText = new WeakMap<HTMLElement, string>();
const reportStreamOriginalHtml = new WeakMap<HTMLElement, string>();

const routeTaskId = computed(() => queryStringValue('task_id'));
const routeDownloadReport = computed(() => queryStringValue('download_report') === '1');
const routeReportTaskSelection = computed<ReportTaskSelection>(() => {
    const selection = reportSelection.value;
    const taskSelection: ReportTaskSelection = {};
    if (selection.majorId) taskSelection.major_id = String(selection.majorId);
    if (selection.majorTitle) taskSelection.major_title = selection.majorTitle;
    if (selection.regionArea) {
        taskSelection.region = selection.regionArea;
        if (selection.regionArea !== '全国') taskSelection.region_area = selection.regionArea;
    }
    if (selection.province) taskSelection.province = selection.province;
    if (selection.city) taskSelection.city = selection.city;
    if (selection.district) taskSelection.district = selection.district;
    if (selection.effectivePositionIds.length) {
        taskSelection.position_ids = selection.effectivePositionIds.join(',');
    }
    if (selection.positionLabel) taskSelection.position_titles = selection.positionLabel;
    if (selection.grade) taskSelection.grade = selection.grade;
    if (selection.gradeLabel) taskSelection.grade_label = selection.gradeLabel;
    return taskSelection;
});
const hydratedBackendReportTask = ref<ReportTask | null>(null);
const routeReportTask = computed(() => {
    const hydrated = hydratedBackendReportTask.value;
    if (hydrated && (!routeTaskId.value || hydrated.id === routeTaskId.value)) return hydrated;
    return getReportTaskById(routeTaskId.value) || getReportTaskBySelection(routeReportTaskSelection.value);
});
const isLiveGeneratingTaskView = computed(() => Boolean(
    routeTaskId.value
    && routeReportTask.value?.backendTask
    && routeReportTask.value.status !== 'completed'
));
const completedReportTask = computed(() => {
    const task = routeReportTask.value;
    return task?.status === 'completed' && isReportTaskCacheComplete(task) ? task : null;
});
const isReportDetailPath = computed(() => /\/admin\/drone_data_platform_talent_demand_report(?:_keyjobs)?$/u.test(route.path));
const isReportTaskView = computed(() => (
    Boolean(routeTaskId.value || routeReportTask.value)
    || (isReportDetailPath.value && Object.keys(route.query || {}).length > 0)
));
const shouldBypassReportStream = computed(() => isReportTaskView.value);
const completedTaskHydrating = ref(false);
const completedTaskCriticalReady = ref(false);
const completedTaskHydrationError = ref('');
const completedTaskHydrationStatus = ref('正在读取报告快照');
const liveReportActive = ref(false);
const liveReportInitializing = ref(false);
const liveReportPercent = ref(0);
const liveReportManifest = ref<ReportTaskSnapshotManifest | null>(null);
const liveReportVisibleNodeIds = ref<Set<string>>(new Set());
const reportTaskContentReady = ref(false);
const liveReportError = ref('');
const liveReportConnectionFailures = ref(0);
const liveReportFailed = computed(() => routeReportTask.value?.status === 'failed');
const liveReportTailText = computed(() => {
    if (liveReportFailed.value) return '报告生成已暂停，已保留当前可用内容';
    if (liveReportError.value) return '连接暂时中断，正在继续获取后续内容';
    return `后续内容正在生成 · 当前可用 ${liveReportPercent.value}%`;
});
const sidebarGenerationPercent = computed(() => {
    if (!routeTaskId.value) return 100;
    if (reportTaskContentReady.value) return 100;
    return Math.min(99, Math.max(0, Math.round(liveReportPercent.value)));
});
const sidebarReportCompleted = computed(() => (
    routeTaskId.value ? reportTaskContentReady.value : reportStreamCompleted.value
));
const sidebarCompletionText = computed(() => {
    if (sidebarReportCompleted.value) return '生成完成';
    if (liveReportFailed.value) return '生成暂停';
    return '生成中';
});
let completedTaskHydrationKey = '';
let autoDownloadReportKey = '';
let completedTaskHydrationPromise: Promise<boolean> | null = null;
let liveReportPollTimer: number | null = null;
let liveReportRunToken = 0;
let liveReportRefreshPromise: Promise<void> | null = null;
let liveReportTaskId = '';
const reportNativeFetch = window.fetch.bind(window);

function reportSnapshotLookupUrl(url: string, method: string, init?: RequestInit) {
    if (method === 'GET') return url;
    const lookup = new URL(url, window.location.origin);
    if (!lookup.pathname.endsWith('/api/section-analysis') || typeof init?.body !== 'string') return '';
    try {
        const body = JSON.parse(init.body) as { section?: unknown };
        const section = Number(body.section || 0);
        if (!Number.isFinite(section) || section <= 0) return '';
        lookup.searchParams.set('section', String(section));
        return lookup.toString();
    } catch {
        return '';
    }
}

async function reportFetch(input: RequestInfo | URL, init?: RequestInit) {
    const task = routeReportTask.value;
    const method = String(init?.method || (input instanceof Request ? input.method : 'GET') || 'GET').toUpperCase();
    const url = typeof input === 'string'
        ? input
        : input instanceof URL
            ? input.toString()
            : input.url;
    const path = new URL(url, window.location.origin).pathname;
    if (path.startsWith('/api/talent-report/task')) {
        return reportNativeFetch(input, init);
    }
    if (isReportTaskView.value) {
        const lookupUrl = task ? reportSnapshotLookupUrl(url, method, init) : '';
        const cached = task && lookupUrl ? await readReportTaskCachedResponseAsync(task, lookupUrl) : null;
        if (cached !== null) return createCachedJsonResponse(cached);
        if (liveReportActive.value || isLiveGeneratingTaskView.value) {
            return new Response(JSON.stringify({
                ok: false,
                success: false,
                pending: true,
                error: '该部分报告仍在生成。'
            }), {
                status: 425,
                headers: {
                    'Content-Type': 'application/json; charset=utf-8',
                    'X-Talent-Report-Snapshot-Pending': '1'
                }
            });
        }
        if (method !== 'GET') {
            return new Response(JSON.stringify({
                ok: false,
                success: false,
                error: '已生成报告只允许读取固定快照，不能在详情页重新生成内容。'
            }), {
                status: 409,
                headers: { 'Content-Type': 'application/json; charset=utf-8' }
            });
        }
        return new Response(JSON.stringify({
            ok: false,
            success: false,
            error: '当前报告快照中缺少该数据，请返回列表页修复或重新生成。'
        }), {
            status: 424,
            headers: {
                'Content-Type': 'application/json; charset=utf-8',
                'X-Talent-Report-Cache-Miss': '1'
            }
        });
    }
    return reportNativeFetch(input, init);
}

window.fetch = reportFetch as typeof window.fetch;

const reportStreamStatusText = computed(() => {
    if (shouldGateLiveReportContent.value) {
        const step = routeReportTask.value?.currentStep || '正在生成后续内容';
        return `报告生成中 · ${liveReportPercent.value}% · ${step}`;
    }
    if (completedTaskHydrating.value) return completedTaskHydrationStatus.value;
    if (completedTaskHydrationError.value) return '快照读取失败';
    if (!reportStreamingEnabled.value) return '已显示完整报告';
    if (!reportStreamStarted.value) return '准备流式生成报告';
    if (reportStreamCompleted.value) return `报告已生成 · ${reportStreamTotalCount.value} 个内容块`;
    const total = Math.max(reportStreamTotalCount.value, reportStreamQueue.length, 1);
    return `${reportStreamCurrentLabel.value} · ${reportStreamVisibleCount.value}/${total}`;
});

const GRADE_LABELS: Record<string, string> = {
    '1': '本科',
    '2': '职本',
    '3': '高职',
    '4': '中职',
    '5': '技工'
};

interface ReportSelectedContext {
    majorId: number;
    majorTitle: string;
    majorCode: string;
    grade: string;
    gradeLabel: string;
    regionArea: string;
    province: string;
    city: string;
    district: string;
    regionLabel: string;
    positionL1Ids: number[];
    positionL2Ids: number[];
    positionL3Ids: number[];
    effectivePositionIds: number[];
    positionLabels: string[];
    positionLabel: string;
    hasPositionFilter: boolean;
}

type StoredReportSelectionContext = Partial<Record<
    | 'major_id'
    | 'major_code'
    | 'code'
    | 'major_title'
    | 'major'
    | 'professional'
    | 'grade'
    | 'grade_label'
    | 'gradeLabel'
    | 'region'
    | 'region_area'
    | 'area'
    | 'regionArea'
    | 'province'
    | 'city'
    | 'district'
    | 'position_l1_ids'
    | 'position_l2_ids'
    | 'position_l3_ids'
    | 'position_ids'
    | 'ids'
    | 'id'
    | 'position_titles'
    | 'job_titles'
    | 'jobs'
    | 'job',
    string
>>;

function readStoredReportSelection(): StoredReportSelectionContext {
    const readOne = (storage: Storage | undefined) => {
        if (!storage) return null;
        const raw = storage.getItem(REPORT_SELECTION_STORAGE_KEY);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        return parsed && typeof parsed === 'object' ? parsed as StoredReportSelectionContext : null;
    };
    try {
        return readOne(window.sessionStorage) || readOne(window.localStorage) || {};
    } catch {
        return {};
    }
}

const storedReportSelection = readStoredReportSelection();

function queryStringValue(key: string): string {
    const value = route.query[key];
    return Array.isArray(value) ? String(value[0] || '').trim() : String(value || '').trim();
}

function storedSelectionValue(...keys: Array<keyof StoredReportSelectionContext>): string {
    for (const key of keys) {
        const value = String(storedReportSelection[key] || '').trim();
        if (value) return value;
    }
    return '';
}

function queryOrStoredStringValue(key: string, ...storageKeys: Array<keyof StoredReportSelectionContext>): string {
    const queryValue = queryStringValue(key);
    if (queryValue) return queryValue;
    return storedSelectionValue(...(storageKeys.length ? storageKeys : [key as keyof StoredReportSelectionContext]));
}

function queryNumberList(key: string, ...aliases: string[]): number[] {
    const allKeys = [key, ...aliases];
    const raw = allKeys
        .map(item => queryOrStoredStringValue(item, item as keyof StoredReportSelectionContext))
        .find(Boolean) || '';
    return raw
        .split(',')
        .map(item => Number(item.trim()))
        .filter(item => Number.isFinite(item) && item > 0);
}

function queryOnlyNumberList(...keys: string[]): number[] {
    const raw = keys
        .map(queryStringValue)
        .find(Boolean) || '';
    return raw
        .split(',')
        .map(item => Number(item.trim()))
        .filter(item => Number.isFinite(item) && item > 0);
}

const reportSelection = computed(() => {
    const regionArea =
        queryStringValue('region') ||
        queryStringValue('region_area') ||
        queryStringValue('area') ||
        storedSelectionValue('region', 'region_area', 'regionArea', 'area');
    const province = queryOrStoredStringValue('province', 'province');
    const city = queryOrStoredStringValue('city', 'city');
    const district = queryOrStoredStringValue('district', 'district');
    const grade = queryOrStoredStringValue('grade', 'grade');
    const gradeLabelFromInput = queryOrStoredStringValue('grade_label', 'grade_label', 'gradeLabel');
    const majorId = Number(queryOrStoredStringValue('major_id', 'major_id')) || 0;
    const majorCode = queryOrStoredStringValue('major_code', 'major_code', 'code');
    const majorTitle =
        queryOrStoredStringValue('major_title', 'major_title') ||
        queryOrStoredStringValue('professional', 'professional') ||
        queryOrStoredStringValue('major', 'major') ||
        '无人机应用技术';
    const hasQueryPositionParams = Boolean(
        queryStringValue('position_ids') ||
        queryStringValue('position_l3_ids') ||
        queryStringValue('ids') ||
        queryStringValue('id') ||
        queryStringValue('position_l1_ids') ||
        queryStringValue('position_l2_ids')
    );
    const positionIds = hasQueryPositionParams ? queryOnlyNumberList('position_ids', 'position_l3_ids', 'ids', 'id') : queryNumberList('position_ids', 'position_l3_ids', 'ids', 'id');
    const positionL1Ids = positionIds.length
        ? []
        : (hasQueryPositionParams ? queryOnlyNumberList('position_l1_ids') : queryNumberList('position_l1_ids'));
    const positionL2Ids = positionIds.length
        ? []
        : (hasQueryPositionParams ? queryOnlyNumberList('position_l2_ids') : queryNumberList('position_l2_ids'));
    const positionTitles =
        queryOrStoredStringValue('position_titles', 'position_titles') ||
        queryOrStoredStringValue('job_titles', 'job_titles') ||
        queryOrStoredStringValue('jobs', 'jobs') ||
        queryOrStoredStringValue('job', 'job');
    const positionLabels = positionTitles
        .split(/[\u3001,\uFF0C]/u)
        .map(item => item.trim())
        .filter(Boolean);
    const context: ReportSelectedContext = {
        majorId,
        majorTitle,
        majorCode,
        grade,
        gradeLabel: gradeLabelFromInput || GRADE_LABELS[grade] || '',
        regionArea,
        province,
        city,
        district,
        regionLabel: district || city || province || regionArea || '全国',
        positionL1Ids,
        positionL2Ids,
        positionL3Ids: positionIds,
        effectivePositionIds: positionIds,
        positionLabels,
        positionLabel: positionLabels.join('、'),
        hasPositionFilter: Boolean(positionLabels.length || positionL1Ids.length || positionL2Ids.length || positionIds.length)
    };
    return context;
});

const currentReportContext = reportSelection;

const reportTitle = computed(() => `${reportSelection.value.majorTitle}专业人才需求调研报告`);
const shouldShowSchoolMajorConstruction = computed(() => {
    const selection = reportSelection.value;
    const major = normalizeSchoolMajorTitle(selection.majorTitle || '');
    const grade = normalizeSchoolLevelLabel(selection.gradeLabel || selection.grade || '');
    return grade === '高职' && major === normalizeSchoolMajorTitle('无人机应用技术');
});

const reportSelectionContext = computed(() => {
    const s = reportSelection.value;
    return [
        `专业：${s.majorTitle}`,
        s.gradeLabel ? `学历层次：${s.gradeLabel}` : '',
        s.regionArea ? `大区：${s.regionArea}` : '',
        `地区：${s.regionLabel}`,
        s.positionLabel ? `重点岗位：${s.positionLabel}` : '',
        s.effectivePositionIds.length ? `有效岗位三级ID：${s.effectivePositionIds.join(',')}` : '',
        s.positionL2Ids.length ? `重点岗位二级ID：${s.positionL2Ids.join(',')}` : '',
        s.positionL1Ids.length ? `重点岗位一级ID：${s.positionL1Ids.join(',')}` : ''
    ].filter(Boolean).join('；');
});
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
const lowAltitudeMarketScaleData = [
    { year: '2021', value: 2911.8, label: '2911.8' },
    { year: '2022', value: 3780.7, label: '3780.7' },
    { year: '2023', value: 5069.5, label: '5069.5' },
    { year: '2024E', value: 6702.5, label: '6702.5' },
    { year: '2025E', value: 8591.7, label: '8591.7' }
];
const lowAltitudeMarketScaleMax = 10000;
const lowAltitudeMarketScaleBars = lowAltitudeMarketScaleData.map(item => ({
    ...item,
    heightPercent: Math.max(4, (item.value / lowAltitudeMarketScaleMax) * 100)
}));
const operatorCertificateRegionData = [
    { region: '华北', count: 5819 },
    { region: '东北', count: 3727 },
    { region: '华东', count: 11028 },
    { region: '中南', count: 8389 },
    { region: '西南', count: 5821 },
    { region: '西北', count: 3126 },
    { region: '新疆', count: 962 }
];
const operatorCertificateRegionMax = Math.max(...operatorCertificateRegionData.map(item => item.count), 1);
const operatorCertificateRegionBars = operatorCertificateRegionData.map(item => ({
    ...item,
    widthPercent: Math.max(8, (item.count / operatorCertificateRegionMax) * 100)
}));
const aviationKeyMetricCards = [
    { label: '注册用户', value: '237.8万' },
    { label: '注册无人机', value: '328.7万架' },
    { label: '飞行小时', value: '4530.29万小时' },
    { label: '操控员执照', value: '41.55万本' },
    { label: '服务站', value: '46个' }
];
const industryScaleParagraphs = [
    '据赛迪顾问预估，2025年我国低空经济整体市场规模将达到8591.7亿元。国家发改委最新数据显示，国内低空经济市场规模正快速扩张，预计2026年突破1万亿元，2035年有望达3.5万亿元。',
    '根据《2025年民航行业发展统计公报》，截至2025年底，获得无人机运营合格证的单位38872家，比上年底净增18893家。其中，华北地区5819家，东北地区3727家，华东地区11028家，中南地区8389家，西南地区5821家，西北地区3126家，新疆地区962家。全行业无人机拥有者注册用户237.8万个，比上年底增长75.9万个，其中，个人用户234.2万个，企业、事业、机关等法人登记用户3.6万个。全行业注册无人机共328.7万架，比上年底增长51.0%，其中，大中型无人机共42.3万架。2025年，全年无人机累计飞行小时4530.29万小时，同比增长69.89%。共颁发无人机操控员有效执照41.55万本，比2024年底增长68.0%。全国低空飞行服务站46个，覆盖23个省（自治区、直辖市）。'
];
const industryScaleIntroParagraphs = industryScaleParagraphs.slice(0, 1);
const industryScalePostParagraph = industryScaleParagraphs[1];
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
const sampleDistributionData = ref<SampleDistributionData | null>(null);
const enterpriseTypeScopeData = ref<SampleDistributionData | null>(null);
const sampleDistributionLoading = ref(false);
const sampleDistributionError = ref('');
const sampleSituationAnalysisData = ref<SampleSituationAnalysisData | null>(null);
const sampleSituationAnalysisLoading = ref(false);
const sampleSituationAnalysisError = ref('');
let sampleSituationAnalysisRequestId = 0;
let sampleSituationAnalysisLatestKey = '';
let sampleSituationResolvedEndpoint = '';
const regionalIndustryMapData = ref<RegionalIndustryMapData | null>(null);
const regionalIndustryMapLoading = ref(false);
const regionalIndustryMapError = ref('');
const regionalIndustryScopedMapData = ref<RegionalIndustryMapData | null>(null);
const regionalIndustryScopedMapLoading = ref(false);
const regionalIndustryScopedMapError = ref('');
const regionalIndustryFocusedProvince = ref(reportSelection.value.province || '');
const regionalIndustryCityGeo = ref<GeoCollection | null>(null);
const regionalIndustryCityGeoProvince = ref('');
const regionalIndustryCityGeoLoading = ref(false);
const regionalIndustryCityGeoError = ref('');
const regionalIndustryDisplayTotal = computed(() => {
    const scopedTotal = Number(regionalIndustryScopedMapData.value?.total) || 0;
    const liveTotal = Number(regionalIndustryMapData.value?.total) || 0;
    return scopedTotal || liveTotal;
});
const regionalIndustryDisplayGeneratedAt = computed(() => (
    regionalIndustryScopedMapData.value?.generatedAt
    || regionalIndustryMapData.value?.generatedAt
    || ''
));
const industryScaleApiData = ref<IndustryScaleApiData | null>(null);
const industryScaleApiLoading = ref(false);
const industryScaleApiError = ref('');
const provinceKeyEnterprisesData = ref<ProvinceKeyEnterprisesData | null>(null);
const provinceKeyEnterprisesLoading = ref(false);
const provinceKeyEnterprisesError = ref('');
const provinceApplicationScenariosData = ref<ProvinceApplicationScenariosData | null>(null);
const provinceApplicationScenariosLoading = ref(false);
const provinceApplicationScenariosError = ref('');
const talentDemandMapData = ref<TalentDemandMapData | null>(null);
const talentDemandMapLoading = ref(false);
const talentDemandMapError = ref('');
const nationalDemandAnalysisData = ref<NationalDemandAnalysisData | null>(null);
const nationalDemandAnalysisLoading = ref(false);
const nationalDemandAnalysisError = ref('');

function normalizeProvinceKeyForLookup(value: string): string {
    return provinceDataKey(value).trim();
}

function resolveFallbackProvinceKeyEnterprises(province: string): ProvinceKeyEnterprisesData | null {
    const store = provinceKeyEnterprisesFallbackStore as {
        regions?: Record<string, { province?: string; total?: number; rows?: ProvinceKeyEnterpriseRawRow[] }>;
        sourceTable?: string;
        selectionRule?: string;
    };
    const regions = store.regions || {};
    const requestedKey = normalizeProvinceKeyForLookup(province);
    if (!requestedKey) return null;
    const entry = Object.values(regions).find(item => normalizeProvinceKeyForLookup(item?.province || '') === requestedKey)
        || regions[province]
        || regions[`${province}省`];
    if (!entry || !Array.isArray(entry.rows) || !entry.rows.length) return null;
    return {
        province: entry.province || province,
        total: Number(entry.total) || entry.rows.length,
        rows: entry.rows,
        source: {
            type: 'frontend_fallback_json',
            sourceTable: store.sourceTable,
            selectionRule: store.selectionRule,
            reason: '接口缓存未命中或返回空 rows'
        }
    };
}

const provinceKeyEnterprisesDisplayData = computed<ProvinceKeyEnterprisesData | null>(() => {
    if (provinceKeyEnterprisesData.value?.rows?.length) return provinceKeyEnterprisesData.value;
    const province = provinceKeyEnterprisesData.value?.province || reportSelection.value.province || selectedProvince.value;
    return resolveFallbackProvinceKeyEnterprises(province);
});

const provinceKeyEnterprisesProvinceLabel = computed(() => provinceKeyEnterprisesDisplayData.value?.province || reportSelection.value.province || '所选省份');
const provinceKeyEnterprisesSourceText = computed(() => {
    const source = provinceKeyEnterprisesDisplayData.value?.source;
    if (!source) return '公开信息整理';
    if (typeof source === 'string') return source;
    const sourceType = String(source.type || '').trim();
    if (sourceType === 'mysql') return '省级重点企业库（联网优选入库，lengjing.ylt_province_key_enterprises）';
    if (sourceType === 'db_fallback_json') return '本地兜底数据（数据库未命中）';
    if (sourceType === 'frontend_fallback_json') return '本地省级重点企业兜底库';
    return '公开信息整理';
});
const industryScaleApiScopeText = computed(() => {
    const dataScope = industryScaleApiData.value?.scope;
    const dataFilter = industryScaleApiData.value?.filter;
    const selectedProvince = reportSelection.value.province;
    const region = selectedProvince
        || dataScope?.province
        || dataFilter?.province
        || (dataFilter?.scope === 'province' ? reportSelection.value.province : '')
        || dataScope?.region
        || reportSelection.value.regionArea
        || dataScope?.district
        || dataScope?.city
        || dataFilter?.district
        || dataFilter?.city
        || reportSelection.value.regionLabel
        || '全国';
    const major = dataScope?.major || dataScope?.professional || reportSelection.value.majorTitle || '所选专业';
    return `${region} · ${major}`;
});
const industryScaleApiSourceText = computed(() => (industryScaleApiData.value?.sources || []).join('；'));
const nationalDemandAnalysisSourceText = computed(() => (nationalDemandAnalysisData.value?.sources || []).join('；'));
const provinceApplicationScenariosProvinceLabel = computed(() => provinceApplicationScenariosData.value?.province || reportSelection.value.province || '所选省份');
const provinceApplicationScenariosSourceText = computed(() =>
    normalizeIndustryScaleSources(provinceApplicationScenariosData.value?.source).join('；')
);
const provinceKeyEnterpriseUnknownText = '未标注';

function normalizeProvinceKeyEnterpriseChain(value: unknown): string {
    const text = String(value || '').trim();
    const upperText = text.toUpperCase();
    if (!text || upperText === 'NULL' || upperText === '[NULL]') return '';
    return text;
}

function resolveProvinceKeyEnterpriseChain(row: ProvinceKeyEnterpriseRawRow): string {
    const source = row.source && typeof row.source === 'object' ? row.source : {};
    return normalizeProvinceKeyEnterpriseChain(row.chain)
        || normalizeProvinceKeyEnterpriseChain(row.Chain)
        || normalizeProvinceKeyEnterpriseChain(row.企业所处产业链环节)
        || normalizeProvinceKeyEnterpriseChain(row.产业链环节)
        || normalizeProvinceKeyEnterpriseChain(row.产业链)
        || normalizeProvinceKeyEnterpriseChain(source.chain)
        || provinceKeyEnterpriseUnknownText;
}

const provinceKeyEnterpriseRows = computed<ProvinceKeyEnterpriseDisplayRow[]>(() =>
    (provinceKeyEnterprisesDisplayData.value?.rows || []).map((row, rowIndex) => {
        const rawJobs = row.demandJobs ?? row.需求岗位 ?? '';
        const demandJobs = Array.isArray(rawJobs)
            ? rawJobs.map(item => String(item || '').trim()).filter(Boolean).join('、')
            : String(rawJobs || '').trim();
        const name = firstNonEmpty(row.name, row.企业名称);
        return {
            key: `${row.index ?? row.序号 ?? rowIndex + 1}-${name || rowIndex}`,
            index: row.index ?? row.序号 ?? rowIndex + 1,
            name: name || '未注明',
            business: firstNonEmpty(row.business, row.主营业务) || '未注明',
            chain: resolveProvinceKeyEnterpriseChain(row),
            demandJobs: demandJobs || '未注明'
        };
    })
);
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
const provinceSchoolDistributionData = ref<ProvinceSchoolDistributionData | null>(null);
const provinceSchoolDistributionLoading = ref(false);
const provinceSchoolDistributionError = ref('');
const provinceSchoolDistributionAnalysisData = ref<ProvinceSchoolDistributionAnalysisData | null>(null);
const provinceSchoolDistributionAnalysisLoading = ref(false);
const provinceSchoolDistributionAnalysisError = ref('');
const nationalMajorMatchAnalysis = ref<RegionalMajorMatchAnalysisData | null>(null);
const nationalMajorMatchAnalysisLoading = ref(false);
const nationalMajorMatchAnalysisError = ref('');
const selectedRegionalMajorAnalysisProvince = ref('');
const nationalMajorTalentRankData = ref<TalentDemandRankData | null>(null);
const nationalMajorTalentRankLoading = ref(false);
const nationalMajorTalentRankError = ref('');
const regionalMajorTalentRankData = ref<TalentDemandRankData | null>(null);
const regionalMajorTalentRankLoading = ref(false);
const regionalMajorTalentRankError = ref('');
const regionalMajorTalentRankBackendFiltered = ref(false);
let nationalMajorMatchAnalysisRequestId = 0;
let nationalMajorTalentRankRequestId = 0;
let regionalMajorTalentRankRequestId = 0;
let provinceSchoolDistributionRequestId = 0;
let provinceSchoolDistributionAnalysisRequestId = 0;
const schoolLevelOptions: SchoolMajorLevel[] = ['全层次', '本科', '职本', '高职', '中职'];
function initialSchoolLevelFromQuery(): SchoolMajorLevel {
    const label = reportSelection.value.gradeLabel;
    return schoolLevelOptions.includes(label as SchoolMajorLevel) ? label as SchoolMajorLevel : '全层次';
}
const selectedSchoolLevel = ref<SchoolMajorLevel>(initialSchoolLevelFromQuery());
const selectedSchoolMajorId = ref(reportSelection.value.majorId);
function syncSchoolMajorSelectionFromReport() {
    const level = initialSchoolLevelFromQuery();
    selectedSchoolLevel.value = level;
    selectedSchoolMajorId.value = reportSelection.value.majorId || 0;
}
const directionSegmentationMajorId = ref(reportSelection.value.majorId);
const directionSegmentationMapData = ref<SchoolMajorMapData | null>(null);
const directionSegmentationMapLoading = ref(false);
const directionSegmentationMapError = ref('');
const courseExtensionMajorId = ref(reportSelection.value.majorId);
const courseExtensionData = ref<SectionApiData | null>(null);
const courseExtensionLoading = ref(false);
const courseExtensionError = ref('');
const practiceGapProvince = ref(reportSelection.value.province || '全国');
const practiceGapMajorId = ref(reportSelection.value.majorId);
const industryCoopProvince = ref(reportSelection.value.province || '全国');
const industryCoopData = ref<SectionApiData | null>(null);
const industryCoopLoading = ref(false);
const industryCoopError = ref('');
const certificateSystemMajorId = ref(reportSelection.value.majorId);
const certificateSystemData = ref<SectionApiData | null>(null);
const certificateSystemLoading = ref(false);
const certificateSystemError = ref('');
const teacherTeamMajorId = ref(reportSelection.value.majorId);
const schoolMajorMapViewData = computed(() => schoolMajorMapData.value || fallbackSchoolMajorMap);
const directionSegmentationMapViewData = computed(() => directionSegmentationMapData.value || fallbackSchoolMajorMap);
function mergeLiveSchoolMajorCounts(baseMajors: SchoolMajorOption[], liveMajors: SchoolMajorOption[]) {
    return baseMajors.map(major => {
        const liveMajor = liveMajors.find(item => item.id === major.id || (item.title === major.title && item.level === major.level));
        return liveMajor ? { ...major, schoolCount: liveMajor.schoolCount } : major;
    });
}
const reportSelectedMajorOption = computed<SchoolMajorOption | null>(() => {
    const s = reportSelection.value;
    if (!s.majorId || !s.majorTitle) return null;
    return {
        id: s.majorId,
        title: s.majorTitle,
        level: s.gradeLabel,
        schoolCount: 0
    };
});
function includeReportSelectedMajor(options: SchoolMajorOption[]) {
    const selected = reportSelectedMajorOption.value;
    if (!selected || options.some(major => major.id === selected.id || major.title === selected.title)) return options;
    return [selected, ...options];
}
const liveSchoolMajorOptions = computed(() => includeReportSelectedMajor(mergeLiveSchoolMajorCounts(LOW_ALTITUDE_SCHOOL_MAJORS, schoolMajorMapViewData.value.majors || [])));
const liveSectionSchoolMajorOptions = computed(() => includeReportSelectedMajor(mergeLiveSchoolMajorCounts(LOW_ALTITUDE_SCHOOL_MAJORS, directionSegmentationMapViewData.value.majors || [])));
const selectedSchoolLevelMajors = computed(() => {
    if (selectedSchoolLevel.value === '全层次') return liveSchoolMajorOptions.value;
    return liveSchoolMajorOptions.value.filter(major => major.level === selectedSchoolLevel.value);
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
const sectionSchoolMajorSelectableOptions = computed(() => {
    const aggregateMajor: SchoolMajorOption = {
        id: 0,
        title: '全专业',
        schoolCount: directionSegmentationMapViewData.value.nationalTotal || fallbackSchoolMajorMap.nationalTotal,
        level: '全层次',
        majorIds: LOW_ALTITUDE_SCHOOL_MAJORS.map(major => major.id),
        isAggregate: true
    };
    return [
        aggregateMajor,
        ...liveSectionSchoolMajorOptions.value
    ];
});
const selectedSchoolMajorOption = computed(() =>
    schoolMajorSelectableOptions.value.find(major => major.id === selectedSchoolMajorId.value) || schoolMajorSelectableOptions.value[0] || fallbackSchoolMajorMajors[0]
);
function normalizeSchoolMajorTitle(title: string) {
    return String(title || '').trim().replace(/专业$/u, '');
}

function normalizeSchoolLevelLabel(level: string) {
    const clean = String(level || '').trim();
    if (clean === '高职专科') return '高职';
    if (clean === '普通本科') return '本科';
    if (clean === '职业本科') return '职本';
    if (clean === '中等职业学校') return '中职';
    return clean;
}

function resolveEffectiveSchoolMajorId() {
    const requestedId = reportSelection.value.majorId || selectedSchoolMajorId.value || 0;
    const candidateOptions = liveSchoolMajorOptions.value.length ? liveSchoolMajorOptions.value : fallbackSchoolMajorMajors;
    if (requestedId > 0 && candidateOptions.some(major => major.id === requestedId)) return requestedId;
    const selectedTitle = normalizeSchoolMajorTitle(reportSelection.value.majorTitle || selectedSchoolMajorOption.value?.title || '');
    const selectedLevel = normalizeSchoolLevelLabel(reportSelection.value.gradeLabel || (selectedSchoolLevel.value === '全层次' ? '' : selectedSchoolLevel.value));
    const requestedCode = requestedId > 0 ? String(requestedId) : '';
    const codeMatched = candidateOptions.find(major =>
        requestedCode
        && String(major.code || '').trim() === requestedCode
        && (!selectedLevel || normalizeSchoolLevelLabel(major.level || '') === selectedLevel)
        && major.id > 0
    ) || candidateOptions.find(major =>
        requestedCode
        && String(major.code || '').trim() === requestedCode
        && major.id > 0
    );
    if (codeMatched?.id) return codeMatched.id;
    const matched = candidateOptions.find(major =>
        normalizeSchoolMajorTitle(major.title) === selectedTitle
        && (!selectedLevel || normalizeSchoolLevelLabel(major.level || '') === selectedLevel)
        && major.id > 0
    ) || candidateOptions.find(major =>
        normalizeSchoolMajorTitle(major.title) === selectedTitle
        && major.id > 0
    );
    return matched?.id || requestedId;
}
function resolveSchoolMajorOption(majorId: number) {
    return schoolMajorSelectableOptions.value.find(major => major.id === majorId) || schoolMajorSelectableOptions.value[0] || fallbackSchoolMajorMajors[0];
}
function resolveSectionSchoolMajorOption(majorId: number) {
    return sectionSchoolMajorSelectableOptions.value.find(major => major.id === majorId) || sectionSchoolMajorSelectableOptions.value[0] || fallbackSchoolMajorMajors[0];
}
const directionSegmentationMajorOption = computed(() => resolveSectionSchoolMajorOption(directionSegmentationMajorId.value));
const courseExtensionMajorOption = computed(() => resolveSectionSchoolMajorOption(courseExtensionMajorId.value));
const practiceGapMajorOption = computed(() => resolveSectionSchoolMajorOption(practiceGapMajorId.value));
const certificateSystemMajorOption = computed(() => resolveSectionSchoolMajorOption(certificateSystemMajorId.value));
const teacherTeamMajorOption = computed(() => resolveSectionSchoolMajorOption(teacherTeamMajorId.value));
const sectionProvinceOptions = computed(() => {
    const options = provinceOptions.value.length ? provinceOptions.value : fallbackProvinceOptions;
    return ['全国', ...options.filter(province => province && province !== '全国')];
});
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
const schoolMajorMapDistributionAnalysisText = computed(() => {
    const rows = [...schoolMajorMapViewData.value.provinces]
        .filter(item => item.total > 0)
        .map(item => ({ province: cleanRegionLabel(item.province), total: item.total }))
        .sort((a, b) => b.total - a.total || a.province.localeCompare(b.province, 'zh-CN'));
    const option = selectedSchoolMajorOption.value;
    const level = selectedSchoolLevel.value === '全层次' ? '各层次' : selectedSchoolLevel.value;
    const major = option && !option.isAggregate && option.id !== 0 ? option.title : '低空相关专业';
    if (!rows.length) {
        return `全国${level}院校${major}的开设分布暂未返回有效省级数据，当前地图保留展示框架，待院校专业建设数据库返回后用于观察不同省份的人才培养供给强度。`;
    }
    const top = rows[0];
    const second = rows[1];
    const third = rows[2];
    const lowRows = [...rows]
        .filter(item => item.total > 0)
        .sort((a, b) => a.total - b.total || a.province.localeCompare(b.province, 'zh-CN'))
        .slice(0, 3);
    const eastProvinceKeys = new Set(['上海', '江苏', '浙江', '安徽', '福建', '江西', '山东', '北京', '天津', '河北', '广东']);
    const westProvinceKeys = new Set(['四川', '重庆', '贵州', '云南', '西藏', '陕西', '甘肃', '青海', '宁夏', '新疆', '广西', '内蒙古']);
    const eastTotal = rows
        .filter(item => eastProvinceKeys.has(provinceDataKey(item.province)))
        .reduce((sum, item) => sum + item.total, 0);
    const westTotal = rows
        .filter(item => westProvinceKeys.has(provinceDataKey(item.province)))
        .reduce((sum, item) => sum + item.total, 0);
    const distributionFeature = eastTotal >= westTotal ? '“东多西少”' : '“中西部局部集聚、东部多点分布”';
    const secondThirdText = [second, third]
        .filter(Boolean)
        .map(item => `${item.province}${item.total}个`)
        .join('、');
    const lowText = lowRows.length
        ? `${lowRows.map(item => `${item.province}${item.total}个`).join('、')}`
        : '部分省份布点较少';
    return (
        `全国${level}院校${major}的开设分布呈现出${distributionFeature}的特征。`
        + `${top.province}以${top.total}个专业布点数位列全国第一`
        + `${secondThirdText ? `，紧随其后的是${secondThirdText}` : ''}，显示出相关区域对该专业人才培养供给的较强支撑。`
        + `相较之下，${lowText}，反映出部分西部及省份在该专业教育资源布点上的不足。`
        + `整体来看，院校专业布点与区域产业基础、职业教育资源和低空经济应用场景密切相关，可作为后续判断人才供给强度和专业建设布局优化的重要依据。`
    );
});
const provinceSchoolDistributionDescription = computed(() => {
    const selection = reportSelection.value;
    const province = selection.province || provinceSchoolDistributionData.value?.filter?.province || '';
    const major = selection.majorTitle || selectedSchoolMajorOption.value?.title || '所选专业';
    const level = selection.gradeLabel || (selectedSchoolLevel.value === '全层次' ? '' : selectedSchoolLevel.value);
    const levelText = level ? `${level}学历层级` : '所选学历层级';
    if (!province) {
        return '';
    }
    if (provinceSchoolDistributionLoading.value) {
        return '';
    }
    if (provinceSchoolDistributionError.value && !provinceSchoolDistributionData.value) {
        return '';
    }
    const uniqueRows = new Map<number | string, ProvinceSchoolDistributionItem>();
    for (const row of provinceSchoolDistributionData.value?.list || []) {
        const key = row.id || `${row.title}|${row.city}|${row.county}`;
        if (!uniqueRows.has(key)) uniqueRows.set(key, row);
    }
    const rows = Array.from(uniqueRows.values());
    const total = rows.length;
    if (!total) {
        return `现有数据库尚未收录${province}${levelText}“${major}”专业布点，省域院校建设分析暂以数据补齐后生成的结果为准。`;
    }
    const cityCountMap = new Map<string, number>();
    for (const row of rows) {
        const city = row.city || row.county || '未标明城市';
        cityCountMap.set(city, (cityCountMap.get(city) || 0) + 1);
    }
    const cityRows = Array.from(cityCountMap.entries())
        .map(([city, count]) => ({ city, count, percent: total ? count / total * 100 : 0 }))
        .sort((a, b) => b.count - a.count || a.city.localeCompare(b.city, 'zh-CN'));
    const topCity = cityRows[0];
    const cityDistributionText = cityRows.slice(0, 5)
        .map(item => `${item.city}${item.count}所、占${item.percent.toFixed(2)}%`)
        .join('，');
    const selectedCity = selection.city;
    const selectedCityKey = cleanRegionLabel(selectedCity);
    const selectedCityCount = selectedCityKey
        ? rows.filter(row => cleanRegionLabel(row.city || row.county) === selectedCityKey).length
        : 0;
    const selectedCitySentence = selectedCity
        ? `其中，${selectedCity}在当前专业层级下${selectedCityCount ? `有${selectedCityCount}个布点，是省内专业供给网络的重要节点` : '暂未查询到布点，说明该市在当前专业层级上的公开布点仍需补充或核验'}。`
        : '';
    const cityPattern = cityRows.length <= 1
        ? `以${topCity.city}为主要承载城市`
        : `以${topCity.city}为核心、${cityRows.slice(1, 4).map(item => item.city).join('、')}等地协同布局`;
    const cityRank = new Map(cityRows.map((item, index) => [item.city, index]));
    const schoolNames = rows
        .slice()
        .sort((a, b) => (cityRank.get(a.city || a.county || '未标明城市') || 99) - (cityRank.get(b.city || b.county || '未标明城市') || 99) || a.title.localeCompare(b.title, 'zh-CN'))
        .map(row => row.title)
        .filter((name, index, arr) => Boolean(name) && arr.indexOf(name) === index)
        .slice(0, 4);
    const representativeSentence = schoolNames.length
        ? `代表性院校包括${schoolNames.join('、')}等。`
        : '';
    return (
        `${province}在${major}专业的${levelText}上目前有${total}个开设布点，已初步形成${cityPattern}的格局。`
        + `从城市分布看，${cityDistributionText}，显示专业布点主要集中在职业教育资源、产业应用基础和低空场景承载能力较强的城市。`
        + selectedCitySentence
        + representativeSentence
    );
});
const provinceSchoolDistributionAnalysisText = computed(() => {
    if (provinceSchoolDistributionAnalysisLoading.value) {
        return '';
    }
    const content = String(provinceSchoolDistributionAnalysisData.value?.content || '').trim();
    if (content) return content;
    if (provinceSchoolDistributionAnalysisError.value) {
        return '';
    }
    if (provinceSchoolDistributionTotal.value > 0) {
        return '';
    }
    return '当前专业精确样本尚未形成，省域院校专业建设特色分析待数据库补齐后生成。';
});
const provinceSchoolDistributionUniqueRows = computed(() => {
    const uniqueRows = new Map<number | string, ProvinceSchoolDistributionItem>();
    for (const row of provinceSchoolDistributionData.value?.list || []) {
        const key = row.id || `${row.title}|${row.city}|${row.county}`;
        if (!uniqueRows.has(key)) uniqueRows.set(key, row);
    }
    return Array.from(uniqueRows.values());
});
const provinceSchoolDistributionTotal = computed(() => provinceSchoolDistributionUniqueRows.value.length);
const provinceSchoolDistributionMapRows = computed(() => provinceSchoolDistributionUniqueRows.value);
const provinceSchoolDistributionMapScopeText = computed(() => schoolMajorSelectedScopeText.value);
const provinceSchoolDistributionStatusText = computed(() => {
    const province = reportSelection.value.province || '所选省份';
    const level = reportSelection.value.gradeLabel || selectedSchoolLevel.value || '所选层级';
    const major = reportSelection.value.majorTitle || selectedSchoolMajorOption.value?.title || '所选专业';
    const exactTotal = provinceSchoolDistributionTotal.value;
    return `数据口径：${province} · ${level} · ${major}，专业精确命中 ${exactTotal.toLocaleString('zh-CN')} 所`;
});
const provinceSchoolDistributionCityRows = computed(() => {
    const cityMap = new Map<string, { city: string; count: number; schools: string[] }>();
    for (const row of provinceSchoolDistributionMapRows.value) {
        const city = row.city || row.county || '未标明城市';
        const existing = cityMap.get(city) || { city, count: 0, schools: [] };
        existing.count += 1;
        if (row.title && !existing.schools.includes(row.title)) existing.schools.push(row.title);
        cityMap.set(city, existing);
    }
    return Array.from(cityMap.values()).sort((a, b) => b.count - a.count || a.city.localeCompare(b.city, 'zh-CN'));
});
const provinceSchoolDetailRows = computed<ProvinceSchoolDetailItem[]>(() => {
    if (!shouldShowSchoolMajorConstruction.value) return [];
    const rows = Array.isArray(provinceSchoolDistributionData.value?.school_details)
        ? provinceSchoolDistributionData.value?.school_details || []
        : [];
    const rawLimit = Number(provinceSchoolDistributionData.value?.school_detail_limit || 10);
    const limit = Number.isFinite(rawLimit) ? Math.max(1, Math.min(Math.trunc(rawLimit), 10)) : 10;
    return rows
        .filter(row => row && typeof row === 'object')
        .slice(0, limit);
});
const showProvinceSchoolDetailTable = computed(() => (
    shouldShowSchoolMajorConstruction.value
    && Boolean(reportSelection.value.province)
    && provinceSchoolDetailRows.value.length > 0
));
const provinceSchoolDetailTableTitle = computed(() => {
    const province = reportSelection.value.province || provinceSchoolDistributionData.value?.filter?.province || '所选省份';
    return `${province}无人机应用技术专业院校建设详情`;
});
const provinceSchoolDetailSourceText = computed(() => {
    const source = provinceSchoolDistributionData.value?.school_detail_source;
    const total = Math.max(0, Number(provinceSchoolDistributionData.value?.school_detail_total || provinceSchoolDetailRows.value.length));
    const shown = provinceSchoolDetailRows.value.length;
    const sourceFile = String(source?.file || '0709汇总-全国高职院校无人机应用技术专业建设情况对比表.xlsx').trim();
    const coverageText = total > shown
        ? `本省标记 ${total} 所，按有效来源字段完整度展示前 ${shown} 所`
        : `本省标记 ${total} 所，全部展示`;
    return `数据来源：${sourceFile}；${coverageText}。`;
});

function displayProvinceSchoolDetailText(value: unknown): string {
    const text = String(value || '').replace(/\r\n?/g, '\n').trim();
    return text || '暂无数据';
}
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
    directionSegmentationMapViewData.value.provinces.forEach(item => {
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
    if (province === '全国') return directionSegmentationMapViewData.value.nationalTotal;
    const found = directionSegmentationMapViewData.value.provinces.find(item => item.province === province || provinceDataKey(item.province) === provinceDataKey(province));
    return found?.total || 0;
});
const selectedRegionalMajorEnterpriseCount = computed(() => {
    const province = selectedRegionalMajorProvince.value;
    if (province === '全国') return regionalIndustryMapData.value?.total || provinceEnterpriseTotalCount.value;
    const live = regionalIndustryMapData.value?.provinces.find(item => item.province === province || provinceDataKey(item.province) === provinceDataKey(province));
    if (live) return live.count;
    return provinceEnterpriseCounts.value.find(item => item.province === province || provinceDataKey(item.province) === provinceDataKey(province))?.count || 0;
});
function majorJobKeywords(title: string): string[] {
    if (!title || title.includes('全专业') || title.includes('全部专业')) return [];
    const normalized = title.trim();
    if (normalized.includes('物流')) {
        return ['物流', '配送', '投送', '仓配', '调度', '运营', '航线', '末端', '运输'];
    }
    if (normalized.includes('测绘')) {
        return ['测绘', '航测', '遥感', '测量', 'GIS', '地理信息', '三维建模', '数据处理'];
    }
    if (normalized.includes('安全')) {
        return ['安全', '应急', '救援', '消防', '巡查', '监管', '管控', '保障', '反制'];
    }
    if (normalized.includes('智联网')) {
        return ['智联网', '通信', '组网', '联网', '平台', '调度', '机库', '运维', '数据'];
    }
    if (normalized.includes('经济') || normalized.includes('管理')) {
        return ['运营', '项目', '产品', '经理', '市场', '规划', '低空经济', '园区', '招商'];
    }
    if (normalized.includes('装备') || normalized.includes('飞行器工程') || normalized.includes('工程技术')) {
        return ['装配', '装调', '结构', '测试', '维修', '维护', '技术支持', '工程师', '航电', '动力'];
    }
    if (normalized.includes('操控') || normalized.includes('应用')) {
        return ['飞手', '驾驶', '操控', '教员', '培训', '植保', '巡检', '航拍', '作业'];
    }
    return [normalized.replace(/技术|工程|管理|专业/g, '')].filter(Boolean);
}
function filterMajorJobRows(rows: TalentDemandRankItem[], majorTitle: string): TalentDemandRankItem[] {
    const keywords = majorJobKeywords(majorTitle);
    if (!keywords.length) return rows;
    const matched = rows.filter(item => keywords.some(keyword => item.title.includes(keyword)));
    return matched.length ? matched : [];
}
function talentRankDataMatchesMajor(data: TalentDemandRankData, majorTitle: string): boolean {
    const scopedMajor = data.scope.major || '';
    if (!scopedMajor || !majorTitle || majorTitle.includes('全专业') || majorTitle.includes('全部专业')) return false;
    return scopedMajor === majorTitle;
}
function majorDemandIndustries(majorTitle: string, supplement: MajorDemandSupplement | null | undefined, fallback: string[]): string[] {
    const scenarios = supplement?.relatedScenarios || [];
    return Array.from(new Set(scenarios.length ? scenarios : fallback)).slice(0, 6);
}
const selectedRegionalMajorJobRows = computed(() => {
    const data = regionalMajorTalentRankData.value || talentRankData.value || fallbackTalentDemandRank;
    const majorTitle = directionSegmentationMajorOption.value?.title || '';
    const isMajorScoped = regionalMajorTalentRankBackendFiltered.value || talentRankDataMatchesMajor(data, majorTitle);
    const regionalRowsHaveDemand = data.regional.some(item => item.count > 0);
    const source = selectedRegionalMajorProvince.value === '全国'
        ? data.national
        : data.regional.length && (!isMajorScoped || regionalRowsHaveDemand) ? data.regional : data.national;
    const rows = isMajorScoped ? [...source] : filterMajorJobRows([...source], majorTitle);
    return rows.sort((a, b) => isMajorScoped ? a.rank - b.rank : b.count - a.count || a.rank - b.rank).slice(0, 5);
});
const selectedRegionalMajorJobCount = computed(() => selectedRegionalMajorJobRows.value.reduce((sum, item) => sum + item.count, 0));
const selectedRegionalMajorTotalJobCount = computed(() => {
    const data = regionalMajorTalentRankData.value || talentRankData.value || fallbackTalentDemandRank;
    if (regionalMajorTalentRankBackendFiltered.value || talentRankDataMatchesMajor(data, directionSegmentationMajorOption.value?.title || '')) {
        return selectedRegionalMajorJobCount.value;
    }
    const total = selectedRegionalMajorProvince.value === '全国'
        ? data.total?.nationalJobCount
        : data.total?.regionalJobCount;
    return typeof total === 'number' ? total : selectedRegionalMajorJobCount.value;
});
const selectedRegionalMajorJobsPerSchool = computed(() => {
    const schoolCount = selectedRegionalMajorProvinceSchoolCount.value;
    return schoolCount ? Number((selectedRegionalMajorTotalJobCount.value / schoolCount).toFixed(1)) : 0;
});
const nationalMajorSchoolCount = computed(() => schoolMajorMapViewData.value.nationalTotal);
const nationalMajorJobRows = computed(() => {
    const data = nationalMajorTalentRankData.value || talentRankData.value || fallbackTalentDemandRank;
    const majorTitle = selectedSchoolMajorOption.value?.title || '';
    const isMajorScoped = talentRankDataMatchesMajor(data, majorTitle);
    const rows = isMajorScoped ? [...data.national] : filterMajorJobRows([...data.national], majorTitle);
    return rows.sort((a, b) => isMajorScoped ? a.rank - b.rank : b.count - a.count || a.rank - b.rank).slice(0, 5);
});
const nationalMajorJobCount = computed(() => nationalMajorJobRows.value.reduce((sum, item) => sum + item.count, 0));
const nationalMajorTotalJobCount = computed(() => {
    const data = nationalMajorTalentRankData.value || talentRankData.value || fallbackTalentDemandRank;
    return typeof data.total?.nationalJobCount === 'number' ? data.total.nationalJobCount : nationalMajorJobCount.value;
});
const nationalMajorJobsPerSchool = computed(() => {
    const schoolCount = nationalMajorSchoolCount.value;
    return schoolCount ? Number((nationalMajorTotalJobCount.value / schoolCount).toFixed(1)) : 0;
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
const regionalMajorDemandIndustries = computed(() =>
    majorDemandIndustries(
        directionSegmentationMajorOption.value?.title || '',
        selectedRegionalMajorDemandSupplement.value,
        regionalMajorDominantIndustries.value
    )
);
const nationalMajorDemandIndustries = computed(() =>
    majorDemandIndustries(
        selectedSchoolMajorOption.value?.title || '',
        selectedNationalMajorDemandSupplement.value,
        selectedNationalMajorSupplement.value?.dominantIndustries || ['低空经济', '无人机制造', '通用航空']
    )
);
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
function resolveMajorDemandSupplement(option: SchoolMajorOption | undefined) {
    const title = option?.title || '';
    return majorDemandSupplements[title] || buildFallbackMajorDemandSupplement(title);
}
const selectedNationalMajorDemandSupplement = computed(() => resolveMajorDemandSupplement(selectedSchoolMajorOption.value));
const selectedRegionalMajorDemandSupplement = computed(() => resolveMajorDemandSupplement(directionSegmentationMajorOption.value));
const nationalMajorLowAltitudeScenarios = computed(() => {
    const scenarios = [
        ...(selectedNationalMajorSupplement.value?.lowAltitudeScenarios || []),
        ...(selectedNationalMajorDemandSupplement.value?.relatedScenarios || [])
    ];
    return Array.from(new Set(scenarios.length ? scenarios : ['低空经济', '无人机应用'])).slice(0, 8);
});
const regionalMajorLowAltitudeScenarios = computed(() => {
    const scenarios = [
        ...(selectedRegionalMajorSupplement.value?.lowAltitudeScenarios || []),
        ...(selectedRegionalMajorDemandSupplement.value?.relatedScenarios || [])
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
    selection: reportSelection.value,
    selectionContext: reportSelectionContext.value,
    task: {
        province: selectedRegionalMajorProvince.value,
        major: directionSegmentationMajorOption.value?.isAggregate ? directionSegmentationMajorOption.value.title : directionSegmentationMajorOption.value?.title || '全专业',
        schoolLevel: reportSelection.value.gradeLabel || selectedSchoolLevel.value,
        analysisType: '省域专业布局与产业发展匹配度分析'
    },
    schoolSupply: {
        schoolCount: selectedRegionalMajorProvinceSchoolCount.value,
        nationalSchoolCount: directionSegmentationMapViewData.value.nationalTotal,
        nationalSharePercent: directionSegmentationMapViewData.value.nationalTotal
            ? Number(((selectedRegionalMajorProvinceSchoolCount.value * 100) / directionSegmentationMapViewData.value.nationalTotal).toFixed(2))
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
        majorSummary: selectedRegionalMajorDemandSupplement.value?.summary || '',
        relatedScenarios: selectedRegionalMajorDemandSupplement.value?.relatedScenarios || [],
        coreCapabilities: selectedRegionalMajorDemandSupplement.value?.coreCapabilities || []
    },
    industryDemand: {
        enterpriseCount: selectedRegionalMajorEnterpriseCount.value,
        jobCount: selectedRegionalMajorTotalJobCount.value,
        dominantIndustries: regionalMajorDemandIndustries.value,
        keyJobTitles: selectedRegionalMajorJobRows.value.map(item => ({ title: item.title, count: item.count })),
        demandDescription: '岗位需求种类和数量用于判断本地产业吸纳能力'
    },
    policyEnvironment: regionalMajorPolicyEnvironment.value,
    comparison: {
        judgementBasis: '岗位需求量与院校数量挂钩，用于判断供给偏密和毕业生外流风险'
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
        selection: reportSelection.value,
        selectionContext: reportSelectionContext.value,
        task: {
            province: '全国',
            major: majorTitle,
            schoolLevel: reportSelection.value.gradeLabel || selectedSchoolLevel.value,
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
            majorSummary: selectedNationalMajorDemandSupplement.value?.summary || '',
            relatedScenarios: selectedNationalMajorDemandSupplement.value?.relatedScenarios || [],
            coreCapabilities: selectedNationalMajorDemandSupplement.value?.coreCapabilities || []
        },
        industryDemand: {
            enterpriseCount: regionalIndustryMapData.value?.total || provinceEnterpriseTotalCount.value,
            jobCount: nationalMajorTotalJobCount.value,
            dominantIndustries: nationalMajorDemandIndustries.value,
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
function isPlainRecord(value: unknown): value is SectionApiData {
    return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function formatSectionApiValue(value: unknown): string {
    if (value === null || value === undefined || value === '') return '--';
    if (typeof value === 'number') return Number.isFinite(value) ? value.toLocaleString('zh-CN') : '--';
    if (typeof value === 'boolean') return value ? '是' : '否';
    if (Array.isArray(value)) return `${value.length.toLocaleString('zh-CN')} 项`;
    if (typeof value === 'object') return '已返回';
    return String(value);
}

function buildSectionMetricRows(data: SectionApiData | null): SectionMetricRow[] {
    if (!data) return [];
    const source = isPlainRecord(data.metrics) ? data.metrics : data;
    return Object.entries(source)
        .filter(([, value]) => value === null || ['string', 'number', 'boolean'].includes(typeof value) || Array.isArray(value))
        .slice(0, 6)
        .map(([label, value]) => ({ label, value: formatSectionApiValue(value) }));
}

function firstRecordValue(rows: unknown, labelKey: string, valueKey: string) {
    if (!Array.isArray(rows) || !isPlainRecord(rows[0])) return '';
    const label = rows[0][labelKey];
    const value = rows[0][valueKey];
    if (!label) return '';
    return value === undefined || value === null ? String(label) : `${String(label)} ${formatSectionApiValue(value)}`;
}

const courseExtensionMetricRows = computed<SectionMetricRow[]>(() => {
    const data = courseExtensionData.value;
    if (!data) return [];
    return [
        { label: '标准专业', value: formatSectionApiValue(data.standardMajorCount) },
        { label: '院校课程样本', value: formatSectionApiValue(data.schoolCourseSampleCount) },
        { label: 'Top课程', value: firstRecordValue(data.topCourses, 'name', 'count') || '--' }
    ];
});
const industryCoopMetricRows = computed<SectionMetricRow[]>(() => {
    const data = industryCoopData.value;
    if (!data) return [];
    return [
        { label: '企业总量', value: formatSectionApiValue(data.enterpriseTotal) },
        { label: 'Top城市', value: firstRecordValue(data.topCities, 'city', 'count') || '--' },
        { label: '产业链分布', value: formatSectionApiValue(data.chainDistribution) }
    ];
});
const certificateSystemMetricRows = computed<SectionMetricRow[]>(() => {
    const data = certificateSystemData.value;
    if (!data) return [];
    return [
        { label: '岗位样本', value: formatSectionApiValue(data.jobSampleCount) },
        { label: 'Top证书', value: firstRecordValue(data.certificateRequirements, 'name', 'count') || '--' },
        { label: '持证要求占比', value: isPlainRecord(data.aggregateMetric) ? `${formatSectionApiValue(data.aggregateMetric.percent)}%` : '--' }
    ];
});
const nationalMajorMatchAnalysisStatusText = computed(() => {
    if (nationalMajorMatchAnalysisLoading.value || nationalMajorMatchAnalysisError.value) return '';
    if (nationalMajorMatchAnalysis.value?.generatedAt) return `生成时间 ${nationalMajorMatchAnalysis.value.generatedAt}`;
    return '';
});
const courseExtensionStatusText = computed(() => {
    if (courseExtensionLoading.value || courseExtensionError.value) return '';
    return courseExtensionData.value ? '' : '';
});
const industryCoopStatusText = computed(() => {
    if (industryCoopLoading.value || industryCoopError.value) return '';
    return industryCoopData.value ? '' : '';
});
const certificateSystemStatusText = computed(() => {
    if (certificateSystemLoading.value || certificateSystemError.value) return '';
    return certificateSystemData.value ? '' : '';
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
const PROVINCE_ADCODE_MAP: Record<string, string> = {
    北京: '110000',
    天津: '120000',
    河北: '130000',
    山西: '140000',
    内蒙古: '150000',
    辽宁: '210000',
    吉林: '220000',
    黑龙江: '230000',
    上海: '310000',
    江苏: '320000',
    浙江: '330000',
    安徽: '340000',
    福建: '350000',
    江西: '360000',
    山东: '370000',
    河南: '410000',
    湖北: '420000',
    湖南: '430000',
    广东: '440000',
    广西: '450000',
    海南: '460000',
    重庆: '500000',
    四川: '510000',
    贵州: '520000',
    云南: '530000',
    西藏: '540000',
    陕西: '610000',
    甘肃: '620000',
    青海: '630000',
    宁夏: '640000',
    新疆: '650000',
    香港: '810000',
    澳门: '820000'
};
const regionalDownloadScopes = ref<string[]>([]);
const savedRegionalDownloadScopes = ref<string[]>([]);
const regionalDownloadPanelOpen = ref(false);
const hasEntranceRegionFilter = computed(() => Boolean(reportSelection.value.regionArea || reportSelection.value.province || reportSelection.value.city || reportSelection.value.district));
const selectedSampleRegionLabel = computed(() => selectedReportRegionLabel.value !== '所选区域' ? selectedReportRegionLabel.value : '所选区域');
const enterpriseTypeScopeLabel = computed(() => {
    const province = String(reportSelection.value.province || enterpriseTypeScopeData.value?.scope?.province || '').trim();
    if (province) return province;
    const region = String(reportSelection.value.regionArea || enterpriseTypeScopeData.value?.scope?.region || '').trim();
    return region && region !== '全国' ? region : selectedSampleRegionLabel.value;
});
const provinceEnterpriseCounts = computed(() => {
    if (sampleDistributionData.value?.provinces?.length) return sampleDistributionData.value.provinces;
    return hasEntranceRegionFilter.value ? [] : fallbackProvinceEnterpriseCounts;
});
const enterpriseDistributionChainData = ref<EnterpriseDistributionChainItem[]>([]);
const provinceEnterpriseMaxCount = computed(() => Math.max(...provinceEnterpriseCounts.value.map(item => item.count), 1));
const provinceEnterpriseTotalCount = computed(() => {
    if (sampleDistributionData.value) return sampleDistributionData.value.total || provinceEnterpriseCounts.value.reduce((sum, item) => sum + item.count, 0);
    return hasEntranceRegionFilter.value ? 0 : provinceEnterpriseCounts.value.reduce((sum, item) => sum + item.count, 0);
});
const topProvinceEnterpriseCounts = computed(() => provinceEnterpriseCounts.value.slice(0, 12));
function isDisplayableEnterpriseTypeCategory(category: string) {
    const text = String(category || '').trim();
    return Boolean(text) && !/^(类型未登记|未知|未登记|未填写|-|—)$/u.test(text);
}
const enterpriseTypeDistribution = computed(() => {
    const source = enterpriseTypeScopeData.value || sampleDistributionData.value;
    if (source?.enterpriseTypes?.length) {
        const rows = source.enterpriseTypes.filter(item => isDisplayableEnterpriseTypeCategory(item.category));
        const total = rows.reduce((sum, item) => sum + Math.max(0, Number(item.count) || 0), 0);
        return rows.map((item, index) => ({
            ...item,
            percent: total ? (Math.max(0, Number(item.count) || 0) / total) * 100 : 0,
            color: distributionPaletteColor(index),
        }));
    }
    return [];
});
const enterpriseTypeTotalCount = computed(() => {
    return enterpriseTypeDistribution.value.reduce((sum, item) => sum + Math.max(0, Number(item.count) || 0), 0);
});
const sampleEnterpriseDistributionTitle = computed(() =>
    '样本企业分布图'
);
const enterpriseDistributionChainMaxCount = computed(() =>
    Math.max(...enterpriseDistributionChainData.value.map(item => item.count), 1)
);
const enterpriseDistributionChainBars = computed(() =>
    enterpriseDistributionChainData.value
        .filter(item => Number.isFinite(item.count) && item.count >= 0)
        .map(item => ({
            ...item,
            heightPercent: Math.max(4, (item.count / enterpriseDistributionChainMaxCount.value) * 100)
        }))
);

function sampleEnterprisePathLabel(item: EnterpriseDistributionChainItem) {
    const label = String(item.label || '').trim();
    if (item.scopeType === 'city' || item.key === 'city') {
        return /市$|地区$|盟$|自治州$/u.test(label) ? label : `${label}市`;
    }
    return label;
}

function sampleEnterpriseScopeLabel() {
    const s = reportSelection.value;
    const parts = [s.province, s.city, s.district]
        .map(value => String(value || '').trim())
        .filter(Boolean);
    if (parts.length) {
        return parts.filter((value, index) => parts.indexOf(value) === index).join('');
    }
    return selectedSampleRegionLabel.value !== '所选区域'
        ? selectedSampleRegionLabel.value
        : (s.regionLabel || s.regionArea || '所选区域');
}

const sampleEnterpriseDistributionDescription = computed(() => {
    const rows = enterpriseDistributionChainBars.value;
    if (!rows.length) {
        return `数据显示，本次调研样本按当前选择链路展示企业样本数量，暂未返回有效链路数据；待后端返回全国、大区、省、市或区县样本后，将自动补齐各层级统计。`;
    }
    const parts = rows.map(item => {
        const label = item.key === 'national' || item.scopeType === 'national'
            ? '全国范围内低空产业企业'
            : sampleEnterprisePathLabel(item);
        return `${label}${item.count.toLocaleString('zh-CN')}家`;
    });
    const scope = sampleEnterpriseScopeLabel();
    return `数据显示，本次调研样本共包含${parts.join('，')}，各层级均积累了充足的样本数量，表明数据库在省级及区域层面具有较高的覆盖度和代表性，能够较好反映${scope}低空经济相关企业用人需求特征。`;
});
const sampleSituationAnalysisSourceText = computed(() => (sampleSituationAnalysisData.value?.sources || []).join('；'));
const sampleSituationDisplayText = computed(() => {
    if (sampleSituationAnalysisLoading.value) return '';
    return sampleEnterpriseDistributionDescription.value;
});
const sampleEnterpriseDistributionAriaLabel = computed(() =>
    `${selectedSampleRegionLabel.value}企业分布柱状图，${enterpriseDistributionChainBars.value.map(item => `${item.label}${item.count}个`).join('、')}`
);
const enterpriseTypeDistributionDescription = computed(() => {
    const rows = enterpriseTypeDistribution.value;
    const topItem = rows[0];
    if (sampleDistributionLoading.value) return '';
    if (!topItem) return `该图按企业登记类型归并展示${enterpriseTypeScopeLabel.value}样本企业结构，当前暂未返回有效企业类型数据。`;
    const second = rows[1];
    const third = rows[2];
    const topThreePercent = rows.slice(0, 3).reduce((sum, item) => sum + item.percent, 0);
    const secondText = second ? `，${second.category}${second.count.toLocaleString('zh-CN')}条、占比${second.percent.toFixed(2)}%` : '';
    const thirdText = third ? `，${third.category}${third.count.toLocaleString('zh-CN')}条、占比${third.percent.toFixed(2)}%` : '';
    return (
        `${enterpriseTypeScopeLabel.value}样本企业登记类型呈现较为明显的主体集中分布特征。`
        + `统计后端按省级口径返回的企业记录${enterpriseTypeTotalCount.value.toLocaleString('zh-CN')}条，其中${topItem.category}${topItem.count.toLocaleString('zh-CN')}条、占比${topItem.percent.toFixed(2)}%，为当前区域低空产业企业的主要组织形态${secondText}${thirdText}。`
        + `前三类企业合计占比${topThreePercent.toFixed(2)}%，说明区域低空经济相关主体主要由头部登记类型承载；其余类型占比相对分散，可用于判断后续产教融合、校企合作和岗位采样时应优先覆盖的企业主体结构。`
    );
});
const enterpriseTypeDistributionAriaLabel = computed(() =>
    `${enterpriseTypeScopeLabel.value}企业类型分布饼图：${enterpriseTypeDistribution.value.map(item => `${item.category}${item.percent.toFixed(2)}%`).join('、')}`
);
const enterpriseTypeEmptyText = computed(() => {
    if (sampleDistributionError.value) return '';
    return `${enterpriseTypeScopeLabel.value}样本企业类型分布暂未返回数据。`;
});
const industryChainFigureDescription = computed(() =>
    `数据实时读取${selectedSampleRegionLabel.value}样本企业的 Chain 字段，样本企业数量 ${industryChainData.value?.physicalTotalCount.toLocaleString('zh-CN') || '0'} 家，分层企业数量 ${industryChainData.value?.totalCount.toLocaleString('zh-CN') || '0'} 家次，未标注企业数量 ${industryChainData.value?.unknownCount.toLocaleString('zh-CN') || '0'} 家；多环节企业按标签分别计入上游、中游、下游，用于说明所选区域产业链环节覆盖情况。`
);
const regionalDownloadSummary = computed(() => {
    const selected = savedRegionalDownloadScopes.value;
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
interface DistributionStackRow {
    jobName?: string;
    positionTitle?: string;
    title?: string;
    total?: number | string;
    buckets?: Record<string, number | string>;
    pct?: Record<string, number | string>;
    sampleTooSmall?: boolean;
}
interface EducationDistributionData {
    generatedAt?: string;
    scope?: { title?: string | null; matchMode?: string };
    total: number;
    distribution: EducationDistributionItem[];
    titleOptions: EducationTitleOption[];
    rows?: DistributionStackRow[];
}
interface EducationDistributionResponse {
    ok: boolean;
    data?: EducationDistributionData;
    error?: string;
}

function emptyDistributionData(): EducationDistributionData {
    return { total: 0, scope: { title: null, matchMode: 'empty' }, distribution: [], titleOptions: [] };
}

const DISTRIBUTION_CHART_PALETTE = ['#24bb9c', '#a2dab7', '#41b7c5', '#4b93c1', '#253394'] as const;

function distributionPaletteColor(index: number): string {
    return DISTRIBUTION_CHART_PALETTE[index % DISTRIBUTION_CHART_PALETTE.length] || DISTRIBUTION_CHART_PALETTE[0];
}

const EDUCATION_LEVEL_COLORS: Record<string, string> = {
    不限学历: distributionPaletteColor(0),
    高中及以下: distributionPaletteColor(1),
    大专: distributionPaletteColor(2),
    本科: distributionPaletteColor(3),
    硕士及上: distributionPaletteColor(4)
};
const EDUCATION_LEVEL_ORDER = ['不限学历', '高中及以下', '大专', '本科', '硕士及上'];
const EDUCATION_STACK_BUCKETS = [
    { key: '不限学历', label: '不限学历', color: EDUCATION_LEVEL_COLORS.不限学历, aliases: ['不限学历', '不限', '学历不限'] },
    { key: '高中及中专技校', label: '高中及中专技校', color: EDUCATION_LEVEL_COLORS.高中及以下, aliases: ['高中及中专技校', '高中及以下', '高中', '中专', '技校'] },
    { key: '大专', label: '大专', color: EDUCATION_LEVEL_COLORS.大专, aliases: ['大专', '专科'] },
    { key: '本科', label: '本科', color: EDUCATION_LEVEL_COLORS.本科, aliases: ['本科'] },
    { key: '硕士及以上', label: '硕士及以上', color: EDUCATION_LEVEL_COLORS.硕士及上, aliases: ['硕士及以上', '硕士及上', '硕士', '博士'] }
];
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
let educationDistributionRequestId = 0;
const educationStackedDistributionData = ref<EducationDistributionData | null>(null);
const educationStackedDistributionLoading = ref(false);
const educationStackedDistributionError = ref('');
let educationStackedDistributionRequestId = 0;

const educationDistributionItems = computed(() => {
    const data = educationDistributionData.value || (hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackEducationDistribution);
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
    () => (educationDistributionData.value || (hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackEducationDistribution)).total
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
const educationDistributionQueryTitle = computed(() => {
    return '';
});
const educationDistributionScopeLabel = computed(() => {
    return `${industryWideRegionScopeLabel()} · 全行业`;
});
const educationPieAriaLabel = computed(() => {
    const scope = educationDistributionScopeLabel.value;
    const detail = educationDistributionItems.value
        .map(item => `${item.level}${item.percent.toFixed(2)}%`)
        .join('、');
    return `${scope}学历层次结构分布饼图：${detail}。`;
});
const educationDistributionStatusText = computed(() => {
    if (educationDistributionLoading.value || educationDistributionError.value) return '';
    if (educationDistributionData.value?.generatedAt) return `更新时间：${educationDistributionData.value.generatedAt}`;
    return '';
});
const educationDistributionDescription = computed(() => {
    const items = educationDistributionItems.value;
    const total = educationDistributionTotal.value;
    const percentOf = (level: string) => items.find(item => item.level === level)?.percent ?? 0;
    const countOf = (level: string) => items.find(item => item.level === level)?.count ?? 0;
    const juniorCollegePercent = percentOf('大专');
    const bachelorPercent = percentOf('本科');
    const lowEducationPercent = percentOf('不限学历') + percentOf('高中及以下');
    const mainLevels = [
        { level: '本科', percent: bachelorPercent, count: countOf('本科') },
        { level: '大专', percent: juniorCollegePercent, count: countOf('大专') }
    ].sort((a, b) => b.percent - a.percent);
    const mainPercent = mainLevels.reduce((sum, item) => sum + item.percent, 0);
    const region = formatRegionalDemandScopeLabel(industryWideRegionScopeLabel());
    const subject = `${region}低空产业企业`;
    const top = educationDistributionTopItem.value;
    if (!total || !items.some(item => item.count > 0 || item.percent > 0)) {
        return `${subject}岗位学历层次样本暂未形成稳定分布，当前图表保留学历层次结构框架，待实时岗位数据返回后用于判断区域岗位对人才培养层次的主要要求。`;
    }
    return (
        `${subject}对岗位人才的学历要求呈现明显的“金字塔”分布特征。`
        + `整体以${mainLevels[0].level}（${mainLevels[0].percent.toFixed(2)}%）和${mainLevels[1].level}（${mainLevels[1].percent.toFixed(2)}%）学历需求为主导，合计占比${mainPercent.toFixed(2)}%，显示出区域岗位对技术技能型人才培养层次的主要要求。`
        + `不限学历的需求占比为${percentOf('不限学历').toFixed(2)}%，高中及以下的需求占比为${percentOf('高中及以下').toFixed(2)}%，两者合计占比${lowEducationPercent.toFixed(2)}%，表明对较低学历的需求相对较少。`
        + `硕士及以上学历的需求占比为${percentOf('硕士及上').toFixed(2)}%，虽然比例${percentOf('硕士及上') >= top.percent ? '较高' : '不高'}，但反映出行业对高端技术人才也有一定需求。`
    );
});

// 人才经验要求饼图（结构同学历饼图，复用 EducationDistribution* 接口）
const EXPERIENCE_LEVEL_COLORS: Record<string, string> = {
    无经验: distributionPaletteColor(0),
    '1-3年': distributionPaletteColor(1),
    '3-5年': distributionPaletteColor(2),
    '5-10年': distributionPaletteColor(3),
    '10年以上': distributionPaletteColor(4)
};
const EXPERIENCE_LEVEL_ORDER = ['无经验', '1-3年', '3-5年', '5-10年', '10年以上'];
const EXPERIENCE_STACK_BUCKETS = [
    { key: '无经验', label: '无经验', color: EXPERIENCE_LEVEL_COLORS.无经验, aliases: ['无经验', '经验不限', '不限经验'] },
    { key: '1-3年', label: '1-3年', color: EXPERIENCE_LEVEL_COLORS['1-3年'], aliases: ['1-3年', '1 - 3年'] },
    { key: '3-5年', label: '3-5年', color: EXPERIENCE_LEVEL_COLORS['3-5年'], aliases: ['3-5年', '3 - 5年'] },
    { key: '5-10年', label: '5-10年', color: EXPERIENCE_LEVEL_COLORS['5-10年'], aliases: ['5-10年', '5 - 10年'] },
    { key: '10年以上', label: '10年以上', color: EXPERIENCE_LEVEL_COLORS['10年以上'], aliases: ['10年以上', '10年及以上'] }
];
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
let experienceDistributionRequestId = 0;
const experienceRowsData = ref<DistributionStackRow[]>([]);
const experienceRowsLoading = ref(false);
const experienceRowsError = ref('');
let experienceRowsRequestId = 0;

const experienceDistributionItems = computed(() => {
    const data = experienceDistributionData.value || (hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackExperienceDistribution);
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
    () => (experienceDistributionData.value || (hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackExperienceDistribution)).total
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
function formatRegionalDemandScopeLabel(region: string) {
    const clean = String(region || '').trim();
    if (!clean || clean === '全国') return clean || '全国';
    return /地区$/u.test(clean) ? clean : `${clean}地区`;
}

const jobDemandScopeLabel = computed(() => reportSelection.value.regionArea || reportSelection.value.province || selectedProvince.value || '全国');
const selectedJobGroupDemandTableTitle = computed(() => {
    return `（${formatJobDemandScopeText()}）选中岗位招聘需求数据表`;
});
const regionalAllJobDemandTableTitle = computed(() => {
    return `（${formatJobDemandScopeText()}）热度前20岗位招聘需求数据表`;
});

function formatJobDemandScopeText(): string {
    const selection = reportSelection.value;
    const macroRegion = inferIndustryWideRegionLabel();
    if (macroRegion && macroRegion !== '全国') return formatRegionalDemandScopeLabel(macroRegion);
    if (selection.regionArea && selection.regionArea !== '全国') return formatRegionalDemandScopeLabel(selection.regionArea);
    if (selection.regionLabel && selection.regionLabel !== '全国' && /地区$/u.test(selection.regionLabel)) return selection.regionLabel;
    if (selection.province) return selection.province;
    if (selection.regionLabel && selection.regionLabel !== '全国') return selection.regionLabel;
    return '全国范围';
}

function jobGroupDemandTalentPhrase(row: JobGroupDisplayRow): string {
    const type = row.type || inferJobGroupType(row.name);
    if (type === '技术支持与销售类') return '客户对接、市场拓展和方案转化';
    if (type === '行业应用类') return '场景化作业执行和行业应用交付';
    if (type === '飞行操控类') return '一线飞行操控、教学培训和现场作业';
    if (type === '装调检修类') return '装备装调、检修维护和运维保障';
    if (type === '研发设计类') return '技术研发、系统设计和测试验证';
    const normalized = normalizeJobTitle(row.name);
    if (/销售|市场|商务|客户|方案/.test(normalized)) return '客户对接、市场拓展和方案转化';
    if (/植保|巡检|测绘|航测|应用|作业/.test(normalized)) return '场景化作业执行和行业应用交付';
    if (/教员|教练|飞手|驾驶|操控|飞行/.test(normalized)) return '一线飞行操控、教学培训和现场作业';
    if (/维修|运维|装调|装配|检修|维护/.test(normalized)) return '装备装调、检修维护和运维保障';
    if (/研发|算法|飞控|测试|工程师|设计|系统/.test(normalized)) return '技术研发、系统设计和测试验证';
    return '低空产业岗位能力供给';
}

function summarizeJobGroupDemandFeature(rows: JobGroupDisplayRow[]): string {
    const phrases = Array.from(new Set(rows.map(jobGroupDemandTalentPhrase).filter(Boolean)));
    if (!phrases.length) return '区域产业岗位需求结构逐步分化';
    if (phrases.length === 1) return `${phrases[0]}需求突出`;
    if (phrases.length === 2) return `${phrases[0]}与${phrases[1]}并重`;
    return `${phrases.slice(0, -1).join('、')}与${phrases[phrases.length - 1]}协同`;
}

const selectedJobGroupDemandAnalysis = computed(() => {
    const rows = getJobGroupRows(jobGroupTableRows)
        .filter(row => typeof row.regionalDemandCount === 'number')
        .sort((a, b) => (b.regionalDemandCount ?? 0) - (a.regionalDemandCount ?? 0))
        .slice(0, 3);
    if (!rows.length) return '';
    const scope = formatJobDemandScopeText();
    const rankText = rows.map(row => `${row.name}（${formatDemandCount(row.regionalDemandCount ?? null)}人）`);
    const ranking = rows.length === 1
        ? rankText[0]
        : `${rankText.slice(0, -1).join('、')}和${rankText[rankText.length - 1]}`;
    const topPhrase = rows.length >= 3 ? '排名前3位的岗位依次为' : '当前可统计的重点岗位主要为';
    const feature = summarizeJobGroupDemandFeature(rows);
    const talentFocus = Array.from(new Set(rows.map(jobGroupDemandTalentPhrase))).slice(0, 3).join('、');
    return `根据重点关注岗位在${scope}的招聘需求量排序，${topPhrase}${ranking}，体现了${scope}低空产业企业“${feature}”的用人特征，即当前阶段对${talentFocus}等落地型人才的需求较为集中。`;
});

function regionalAllJobCategoryLabel(row: JobGroupDisplayRow): string {
    const type = row.type || inferJobGroupType(row.name);
    const normalized = normalizeJobTitle(row.name);
    if (/教员|教练|讲师|培训|教师|老师|助教/.test(normalized)) return '实操教学类';
    if (/飞手|操控|驾驶|飞行|植保|巡检|测绘|航测|航拍|作业/.test(normalized)) return '作业执行类';
    if (/销售|市场|商务|客户|售前|售后|方案/.test(normalized)) return '市场销售类';
    if (/项目经理|运营|产品经理|交付/.test(normalized)) return '项目运营类';
    if (type === '行业应用类') return '应用服务类';
    if (type === '技术支持与销售类') return '市场销售类';
    if (type === '飞行操控类') return '作业执行类';
    if (type === '装调检修类') return '装调运维类';
    if (type === '研发设计类') return '研发设计类';
    return '综合服务类';
}

function isResearchOrDesignJob(row: JobGroupDisplayRow): boolean {
    const type = row.type || inferJobGroupType(row.name);
    const normalized = normalizeJobTitle(row.name);
    return type === '研发设计类' || /研发|算法|Slam|SLAM|飞控|硬件|软件|嵌入式|测试|结构|设计|仿真|系统工程师/.test(normalized);
}

function formatJobDemandList(rows: JobGroupDisplayRow[]): string {
    const items = rows.map(row => `${row.name}（${formatDemandCount(row.regionalDemandCount ?? null)}人）`);
    if (items.length <= 1) return items[0] || '';
    return `${items.slice(0, -1).join('、')}和${items[items.length - 1]}`;
}

const regionalAllJobDemandAnalysis = computed(() => {
    const rows = getRegionalAllJobRows()
        .filter(row => typeof row.regionalDemandCount === 'number')
        .sort((a, b) => (b.regionalDemandCount ?? 0) - (a.regionalDemandCount ?? 0))
        .slice(0, TALENT_RANK_DISPLAY_LIMIT);
    if (!rows.length) return '';
    const scope = formatJobDemandScopeText();
    const categoryCounts = new Map<string, number>();
    for (const row of rows) {
        const label = regionalAllJobCategoryLabel(row);
        categoryCounts.set(label, (categoryCounts.get(label) || 0) + 1);
    }
    const topCategories = Array.from(categoryCounts.entries())
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'zh-CN'))
        .slice(0, 3)
        .map(([label]) => label);
    const categoryText = topCategories.length
        ? `${topCategories.slice(0, -1).join('、')}${topCategories.length > 1 ? '和' : ''}${topCategories[topCategories.length - 1]}`
        : '应用服务类和作业执行类';
    const topRows = rows.slice(0, Math.min(5, rows.length));
    const topText = formatJobDemandList(topRows);
    const researchRows = rows
        .filter(isResearchOrDesignJob)
        .sort((a, b) => {
            const aCount = a.regionalDemandCount ?? Number.MAX_SAFE_INTEGER;
            const bCount = b.regionalDemandCount ?? Number.MAX_SAFE_INTEGER;
            if (aCount !== bCount) return aCount - bCount;
            return (b.regionalDemandRank ?? 0) - (a.regionalDemandRank ?? 0);
        })
        .slice(0, 2);
    const lowRows = researchRows.length ? researchRows : rows.slice(-2);
    const lowText = formatJobDemandList(lowRows);
    const lowTypeText = researchRows.length ? '研发设计类岗位' : '尾部岗位';
    const topPhrase = rows.length >= 20 ? '排序前20的岗位' : '当前可统计岗位';
    const topRankPhrase = topRows.length >= 5 ? '排名前5位的岗位依次为' : '当前排名靠前的岗位主要为';
    const lowClause = lowRows.length
        ? `与此同时，${lowText}等${lowTypeText}需求相对较少，这在一定程度上与${scope}的低空产业生态特征有关：当前本地招聘释放更多集中在运营服务、场景作业、培训交付和市场推广环节，而高端研发与核心技术攻关岗位通常更依赖总部研发中心、整机制造龙头或研发资源富集城市，因此在当前区域口径下释放数量相对有限。`
        : '';
    return `从整体来看，${scope}低空产业企业招聘需求量${topPhrase}多以${categoryText}为主，一线落地型岗位占据主导。其中，${topRankPhrase}${topText}，充分体现了${scope}低空产业企业对具备实操教学能力、飞行作业技能、行业应用交付能力及客户商务沟通能力的一线复合型人才的需求较为迫切。${lowClause}`;
});
const provinceScopeLabel = jobDemandScopeLabel;
const experienceDistributionScopeLabel = computed(() => `${industryWideRegionScopeLabel()} · 全行业`);
const experiencePieAriaLabel = computed(() => {
    const scope = experienceDistributionScopeLabel.value;
    const detail = experienceDistributionItems.value
        .map(item => `${item.level}${item.percent.toFixed(2)}%`)
        .join('、');
    return `${scope}人才经验要求分布饼图：${detail}。`;
});
const experienceDistributionStatusText = computed(() => {
    if (experienceDistributionLoading.value || experienceDistributionError.value) return '';
    if (experienceDistributionData.value?.generatedAt) return `更新时间：${experienceDistributionData.value.generatedAt}`;
    return '';
});
const experienceDistributionDescription = computed(() => {
    const items = experienceDistributionItems.value;
    const total = experienceDistributionTotal.value;
    const percentOf = (level: string) => items.find(item => item.level === level)?.percent ?? 0;
    const entryPercent = percentOf('无经验') + percentOf('1-3年');
    const maturePercent = percentOf('3-5年') + percentOf('5-10年');
    const seniorPercent = percentOf('10年以上');
    const sorted = [...items].sort((a, b) => b.percent - a.percent);
    const top = sorted[0];
    const second = sorted[1];
    const region = formatRegionalDemandScopeLabel(jobDemandScopeLabel.value || reportSelection.value.regionLabel || '当前区域');
    const subject = `${region}低空产业企业`;
    if (!total || !items.some(item => item.count > 0 || item.percent > 0)) {
        return `${subject}岗位经验要求样本暂未形成稳定分布，当前图表保留经验要求结构框架，待实时岗位数据返回后用于识别企业对新手、初级熟练人才和成熟经验型人才的偏好。`;
    }
    return (
        `${subject}岗位经验要求呈现“入门与初级经验岗位占主导、成熟经验岗位补充支撑”的分布特征。`
        + `其中${top.level}占比最高，为${top.percent.toFixed(2)}%，${second.level}占比为${second.percent.toFixed(2)}%，两类合计占比${(top.percent + second.percent).toFixed(2)}%，说明区域企业更倾向于吸纳可经过短期训练上岗或具备基础项目经验的人才。`
        + `无经验与1-3年经验岗位合计占比${entryPercent.toFixed(2)}%，3-5年和5-10年经验岗位合计占比${maturePercent.toFixed(2)}%，反映出区域低空产业既需要一线操作、运维和应用服务人才，也保留一定比例的项目管理、技术支持和复杂场景作业岗位。`
        + `10年以上经验需求占比${seniorPercent.toFixed(2)}%，总体占比相对有限，说明高年限专家型岗位需求存在但不是当前招聘主体。`
    );
});

function readDistributionBucketValue(record: Record<string, number | string> | undefined, aliases: string[]) {
    if (!record) return 0;
    for (const alias of aliases) {
        const value = record[alias];
        if (value !== undefined && value !== null && value !== '') return Number(value) || 0;
    }
    return 0;
}

function normalizeStackedDistributionRows(
    rows: DistributionStackRow[] | undefined,
    buckets: Array<{ key: string; label: string; color: string; aliases: string[] }>,
    options: { keepEmptyRows?: boolean } = {}
) {
    if (!Array.isArray(rows)) return [];
    return rows
        .map((row, index) => {
            const jobName = firstNonEmpty(row.jobName, row.positionTitle, row.title, `岗位${index + 1}`);
            const total = Math.max(0, Number(row.total) || 0);
            const segments = buckets.map(bucket => {
                const count = readDistributionBucketValue(row.buckets, bucket.aliases);
                const percentFromApi = readDistributionBucketValue(row.pct, bucket.aliases);
                return {
                    key: bucket.key,
                    label: bucket.label,
                    color: bucket.color,
                    count,
                    percent: Math.max(0, Math.min(100, percentFromApi))
                };
            });
            const percentTotal = segments.reduce((sum, item) => sum + item.percent, 0);
            const countTotal = segments.reduce((sum, item) => sum + item.count, 0);
            const normalizedSegments = percentTotal > 0
                ? segments.map(item => ({ ...item, percent: (item.percent * 100) / percentTotal }))
                : segments.map(item => ({ ...item, percent: countTotal > 0 ? (item.count * 100) / countTotal : 0 }));
            return {
                key: `${jobName}-${index}`,
                jobName,
                total: total || countTotal,
                sampleTooSmall: Boolean(row.sampleTooSmall),
                segments: normalizedSegments
            };
        })
        .filter(row => {
            if (!row.jobName) return false;
            if (options.keepEmptyRows) return true;
            return row.segments.some(segment => segment.percent > 0 || segment.count > 0);
        })
        .sort((a, b) => {
            const aEmpty = a.total <= 0 ? 1 : 0;
            const bEmpty = b.total <= 0 ? 1 : 0;
            if (aEmpty !== bEmpty) return aEmpty - bEmpty;
            if (b.total !== a.total) return b.total - a.total;
            return a.jobName.localeCompare(b.jobName, 'zh-CN');
        });
}

function shouldShowStackedSegmentLabel(
    row: { segments: Array<{ percent: number; count: number }> },
    segment: { percent: number; label: string }
) {
    const percent = Number(segment.percent) || 0;
    const visibleSegmentCount = row.segments.filter(item => (Number(item.percent) || 0) > 0 || (Number(item.count) || 0) > 0).length;
    if (percent <= 0) return false;
    if (visibleSegmentCount <= 1) return percent >= 12;
    return percent >= 4.5;
}

function stackedSegmentInlineLabel(
    row: { segments: Array<{ percent: number; count: number }> },
    segment: { percent: number; label: string }
) {
    const percent = Number(segment.percent) || 0;
    const label = String(segment.label || '').trim();
    const labelLength = label.length;
    const visibleSegmentCount = row.segments.filter(item => (Number(item.percent) || 0) > 0 || (Number(item.count) || 0) > 0).length;
    const percentText = `${percent.toFixed(1)}%`;
    if (visibleSegmentCount <= 1) return label ? `${percentText} ${label}` : percentText;
    if (labelLength <= 2 && percent >= 10) return `${percentText} ${label}`;
    if (labelLength <= 4 && percent >= 16) return `${percentText} ${label}`;
    if (percent >= 24) return `${percentText} ${label}`;
    return percentText;
}

function stackedSegmentTextColor(color: string): string {
    const normalized = color.replace('#', '').trim();
    if (!/^[\da-f]{6}$/i.test(normalized)) return '#ffffff';
    const red = parseInt(normalized.slice(0, 2), 16);
    const green = parseInt(normalized.slice(2, 4), 16);
    const blue = parseInt(normalized.slice(4, 6), 16);
    const luminance = (red * 299 + green * 587 + blue * 114) / 1000;
    return luminance > 150 ? '#102a43' : '#ffffff';
}

function stackedSegmentTextShadow(color: string): string {
    return stackedSegmentTextColor(color) === '#ffffff'
        ? '0 1px 2px rgba(15, 23, 42, 0.32)'
        : '0 1px 1px rgba(255, 255, 255, 0.55)';
}

const selectedEducationStackedFallbackRows = computed<DistributionStackRow[]>(() => {
    const s = reportSelection.value;
    if (s.positionLabels.length) {
        return s.positionLabels.map((label, index) => ({
            jobName: label,
            positionTitle: label,
            title: label,
            total: 0,
            buckets: {},
            pct: {},
            sampleTooSmall: true
        }));
    }
    if (s.effectivePositionIds.length) {
        return s.effectivePositionIds.map(id => {
            const title = resolveSelectedPositionTitle(id);
            return {
                jobName: title,
                positionTitle: title,
                title,
                total: 0,
                buckets: {},
                pct: {},
                sampleTooSmall: true
            };
        });
    }
    return [];
});
const educationStackedSourceRows = computed(() => {
    const rows = educationStackedDistributionData.value?.rows;
    return Array.isArray(rows) && rows.length ? rows : selectedEducationStackedFallbackRows.value;
});
const educationStackedRows = computed(() => normalizeStackedDistributionRows(educationStackedSourceRows.value, EDUCATION_STACK_BUCKETS, { keepEmptyRows: true }));
function stackedSegmentPercent(
    row: ReturnType<typeof normalizeStackedDistributionRows>[number],
    labels: string[]
) {
    return row.segments
        .filter(segment => labels.includes(segment.label) || labels.includes(segment.key))
        .reduce((sum, segment) => sum + (Number(segment.percent) || 0), 0);
}

function formatStackedJobShare(
    row: ReturnType<typeof normalizeStackedDistributionRows>[number],
    labels: string[]
) {
    return `${row.jobName}（${stackedSegmentPercent(row, labels).toFixed(2)}%）`;
}

const educationStackedDistributionDescription = computed(() => {
    const rows = educationStackedRows.value.filter(row => row.total > 0);
    const region = jobDemandScopeLabel.value || reportSelection.value.regionLabel || '当前区域';
    const subject = `${region}低空产业企业`;
    if (!rows.length) {
        return `${subject}相关岗位的学历层次条状分布图暂未返回有效样本，当前保留选中岗位框架，待数据库查询结果返回后将用于识别不同岗位对大专、本科和硕士及以上学历的差异化需求。`;
    }
    const juniorRows = rows
        .filter(row => stackedSegmentPercent(row, ['大专']) >= 45)
        .sort((a, b) => stackedSegmentPercent(b, ['大专']) - stackedSegmentPercent(a, ['大专']));
    const bachelorRows = rows
        .filter(row => stackedSegmentPercent(row, ['本科']) >= 35)
        .sort((a, b) => stackedSegmentPercent(b, ['本科']) - stackedSegmentPercent(a, ['本科']));
    const masterRows = rows
        .filter(row => stackedSegmentPercent(row, ['硕士及以上', '硕士及上']) >= 10)
        .sort((a, b) => stackedSegmentPercent(b, ['硕士及以上', '硕士及上']) - stackedSegmentPercent(a, ['硕士及以上', '硕士及上']));
    const juniorText = juniorRows.length
        ? `大专需求主导型岗位包括${juniorRows.map(row => formatStackedJobShare(row, ['大专'])).join('、')}，这些岗位多集中在飞行操作、设备维护、数据处理和现场服务等具体执行环节，侧重实操技能、流程规范和任务交付能力。`
        : `大专需求主导型岗位在当前样本中不突出，说明所选岗位对单一大专学历层次的集中度相对有限。`;
    const bachelorText = bachelorRows.length
        ? `本科需求主导型岗位包括${bachelorRows.map(row => formatStackedJobShare(row, ['本科'])).join('、')}，这些岗位更多涉及技术研发、系统调试、项目管理、方案设计和决策支持等复合环节，强调知识整合、工程判断和沟通协调能力。`
        : `本科需求主导型岗位在当前样本中不突出，说明所选岗位的学历结构未明显向本科层级集中。`;
    const masterText = masterRows.length
        ? `硕士及以上需求较高的岗位包括${masterRows.map(row => formatStackedJobShare(row, ['硕士及以上', '硕士及上'])).join('、')}，这类岗位通常对应算法、动力、群飞规划、复杂系统研发等高端技术和创新研究能力要求。`
        : `硕士及以上需求较高的岗位在当前样本中较少，说明高端研究型岗位并非所选岗位结构的主体。`;
    return `${juniorText}${bachelorText}${masterText}总体来看，${subject}岗位对学历要求反映了从基础操作到高级研发的不同层次需求，能够为专业课程深度、实训强度和人才培养定位提供分岗位参考。`;
});
const selectedExperienceStackedFallbackRows = computed<DistributionStackRow[]>(() => selectedEducationStackedFallbackRows.value);
const experienceStackedSourceRows = computed(() => {
    const rows = experienceRowsData.value;
    return Array.isArray(rows) && rows.length ? rows : selectedExperienceStackedFallbackRows.value;
});
const experienceStackedRows = computed(() => normalizeStackedDistributionRows(experienceStackedSourceRows.value, EXPERIENCE_STACK_BUCKETS, { keepEmptyRows: true }));
const experienceStackedDistributionDescription = computed(() => {
    const rows = experienceStackedRows.value.filter(row => row.total > 0);
    const region = jobDemandScopeLabel.value || reportSelection.value.regionLabel || '当前区域';
    const subject = `${region}低空产业企业`;
    if (!rows.length) {
        return `${subject}相关岗位的经验要求条状分布图暂未返回有效样本，当前保留选中岗位框架，待数据库查询结果返回后将用于识别不同岗位对新人培养、熟练作业和高年限经验人才的差异化需求。`;
    }
    const entryRows = rows
        .filter(row => stackedSegmentPercent(row, ['无经验', '1-3年']) >= 50)
        .sort((a, b) => stackedSegmentPercent(b, ['无经验', '1-3年']) - stackedSegmentPercent(a, ['无经验', '1-3年']));
    const matureRows = rows
        .filter(row => stackedSegmentPercent(row, ['3-5年', '5-10年']) >= 35)
        .sort((a, b) => stackedSegmentPercent(b, ['3-5年', '5-10年']) - stackedSegmentPercent(a, ['3-5年', '5-10年']));
    const seniorRows = rows
        .filter(row => stackedSegmentPercent(row, ['10年以上']) >= 8)
        .sort((a, b) => stackedSegmentPercent(b, ['10年以上']) - stackedSegmentPercent(a, ['10年以上']));
    const entryText = entryRows.length
        ? `入门与初级经验需求主导型岗位包括${entryRows.map(row => `${row.jobName}（${stackedSegmentPercent(row, ['无经验', '1-3年']).toFixed(2)}%）`).join('、')}，这些岗位更适合通过校内实训、企业带教和短周期岗前训练实现快速上岗。`
        : `入门与初级经验需求主导型岗位在当前样本中不突出，说明所选岗位对零基础或短经验人才的集中吸纳能力相对有限。`;
    const matureText = matureRows.length
        ? `成熟经验需求较高的岗位包括${matureRows.map(row => `${row.jobName}（${stackedSegmentPercent(row, ['3-5年', '5-10年']).toFixed(2)}%）`).join('、')}，这类岗位通常对应现场复杂任务、项目交付、设备调试和跨环节协同，对独立作业能力和问题处理经验要求更高。`
        : `成熟经验需求较高的岗位在当前样本中较少，说明岗位结构仍以可培养、可迁移的技能需求为主。`;
    const seniorText = seniorRows.length
        ? `10年以上经验占比较高的岗位包括${seniorRows.map(row => `${row.jobName}（${stackedSegmentPercent(row, ['10年以上']).toFixed(2)}%）`).join('、')}，通常反映企业对专家型技术负责人、资深项目管理或复杂系统决策岗位的需求。`
        : `10年以上经验岗位占比整体较低，说明高年限专家型岗位并非当前选中岗位招聘的主体。`;
    return `${entryText}${matureText}${seniorText}总体来看，${subject}岗位经验结构能够反映企业对“可培养新人、熟练技术骨干、专家型人才”的梯度需求，可为实习实训周期、校企联合培养和岗位进阶路径设计提供依据。`;
});
const selectedSalaryStackedFallbackRows = computed<DistributionStackRow[]>(() => selectedEducationStackedFallbackRows.value);
const salaryStackedSourceRows = computed(() => {
    const rows = salaryStackedDistributionData.value?.rows;
    return Array.isArray(rows) && rows.length ? rows : selectedSalaryStackedFallbackRows.value;
});
const salaryStackedRows = computed(() => normalizeStackedDistributionRows(salaryStackedSourceRows.value, SALARY_STACK_BUCKETS, { keepEmptyRows: true }));
const salaryStackedDistributionDescription = computed(() => {
    const rows = salaryStackedRows.value.filter(row => row.total > 0);
    const region = jobDemandScopeLabel.value || reportSelection.value.regionLabel || '当前区域';
    const subject = `${region}低空产业企业`;
    const lowLabels = ['2000以下', '2000-4000'];
    const middleLabels = ['4000-6000', '6000-8000', '8000-10000'];
    const highLabels = ['1.0-1.5万', '1.5-2.0万', '2.0万以上'];
    if (!rows.length) {
        return `${subject}相关岗位的薪资区间条状分布图暂未返回有效样本，当前保留选中岗位框架，待数据库查询结果返回后将用于识别不同岗位的薪酬价格带和人才吸引力差异。`;
    }
    const lowRows = rows
        .filter(row => stackedSegmentPercent(row, lowLabels) >= 35)
        .sort((a, b) => stackedSegmentPercent(b, lowLabels) - stackedSegmentPercent(a, lowLabels));
    const middleRows = rows
        .filter(row => stackedSegmentPercent(row, middleLabels) >= 45)
        .sort((a, b) => stackedSegmentPercent(b, middleLabels) - stackedSegmentPercent(a, middleLabels));
    const highRows = rows
        .filter(row => stackedSegmentPercent(row, highLabels) >= 20)
        .sort((a, b) => stackedSegmentPercent(b, highLabels) - stackedSegmentPercent(a, highLabels));
    const lowText = lowRows.length
        ? `中低薪区间占比较高的岗位包括${lowRows.map(row => `${row.jobName}（${stackedSegmentPercent(row, lowLabels).toFixed(2)}%）`).join('、')}，多对应入门操作、基础服务或区域性辅助岗位，薪酬水平更接近岗位起步阶段。`
        : `中低薪区间占比较高的岗位在当前样本中不突出，说明选中岗位的薪资结构并未明显集中于低价格带。`;
    const middleText = middleRows.length
        ? `主流薪资区间岗位包括${middleRows.map(row => `${row.jobName}（${stackedSegmentPercent(row, middleLabels).toFixed(2)}%）`).join('、')}，这些岗位构成区域低空产业招聘的主体价格带，通常覆盖飞行操控、运维保障、应用服务和常规技术支持等核心用人场景。`
        : `主流薪资区间岗位在当前样本中分布较为分散，说明岗位之间薪酬层级差异较大。`;
    const highText = highRows.length
        ? `高薪区间占比较高的岗位包括${highRows.map(row => `${row.jobName}（${stackedSegmentPercent(row, highLabels).toFixed(2)}%）`).join('、')}，这类岗位通常与研发设计、系统集成、算法优化、项目方案和复杂场景交付相关，对复合能力和技术深度要求更高。`
        : `高薪区间占比较高的岗位在当前样本中较少，说明高薪岗位存在但不是选中岗位结构的主要组成。`;
    return `${lowText}${middleText}${highText}总体来看，${subject}岗位薪资条状分布能够反映不同岗位在人才市场中的价值分层，可为专业人才培养目标、就业岗位定位和校企合作岗位梯队设计提供参考。`;
});
const educationStackedChartRef = ref<HTMLElement | null>(null);
const experienceStackedChartRef = ref<HTMLElement | null>(null);
let educationStackedChart: echarts.ECharts | null = null;
let experienceStackedChart: echarts.ECharts | null = null;
let reportVisualNumberingObserver: MutationObserver | null = null;
let reportVisualNumberingFrame: number | null = null;
let reportVisualNumberingRunning = false;
const REPORT_CHART_FONT_FAMILY = 'HarmonyOS Sans SC, Microsoft YaHei, Arial, sans-serif';
const REPORT_CHART_TEXT_SIZE = 12;

function stackedDistributionChartHeight(rowCount: number) {
    return Math.max(180, rowCount * 38 + 72);
}

function renderStackedDistributionChart(
    chart: echarts.ECharts | null,
    el: HTMLElement | null,
    rows: ReturnType<typeof normalizeStackedDistributionRows>,
    buckets: Array<{ key: string; label: string; color: string }>
) {
    if (!el || !rows.length) {
        chart?.dispose();
        return null;
    }
    const instance = chart && !chart.isDisposed() ? chart : echarts.init(el);
    const labels = rows.map(row => row.jobName);
    const hasPositiveValue = rows.some(row => row.segments.some(segment => segment.percent > 0 || segment.count > 0));
    instance.setOption({
        animation: false,
        color: buckets.map(bucket => bucket.color),
        textStyle: {
            fontFamily: REPORT_CHART_FONT_FAMILY,
            fontSize: REPORT_CHART_TEXT_SIZE,
        },
        grid: { left: 170, right: 34, top: 18, bottom: 28 },
        graphic: hasPositiveValue ? [] : [
            {
                type: 'text',
                left: 'center',
                top: 'middle',
                style: {
                    text: '当前地区暂无学历样本，已保留选中岗位框架',
                    fill: '#64748b',
                    fontFamily: REPORT_CHART_FONT_FAMILY,
                    fontSize: REPORT_CHART_TEXT_SIZE,
                    fontWeight: 700
                }
            }
        ],
        tooltip: {
            trigger: 'axis',
            axisPointer: { type: 'shadow' },
            formatter(params: unknown) {
                const items = Array.isArray(params) ? params : [params];
                const first = items[0] as { dataIndex?: number } | undefined;
                const row = rows[Number(first?.dataIndex) || 0];
                if (!row) return '';
                const lines = [
                    `<strong>${row.jobName}</strong>`,
                    `样本 ${row.total.toLocaleString('zh-CN')} 条${row.sampleTooSmall ? '（样本少）' : ''}`
                ];
                row.segments.forEach(segment => {
                    lines.push(`${segment.label}: ${segment.percent.toFixed(1)}%（${segment.count.toLocaleString('zh-CN')}条）`);
                });
                return lines.join('<br/>');
            }
        },
        xAxis: {
            type: 'value',
            min: 0,
            max: 100,
            axisLabel: {
                formatter: '{value}%',
                fontFamily: REPORT_CHART_FONT_FAMILY,
                fontSize: REPORT_CHART_TEXT_SIZE,
            },
            splitLine: { lineStyle: { color: '#e2e8f0' } }
        },
        yAxis: {
            type: 'category',
            inverse: true,
            data: labels,
            axisTick: { show: false },
            axisLabel: {
                color: '#1e3a5f',
                fontFamily: REPORT_CHART_FONT_FAMILY,
                fontSize: REPORT_CHART_TEXT_SIZE,
                fontWeight: 700,
                width: 150,
                overflow: 'truncate'
            }
        },
        series: buckets.map(bucket => ({
            name: bucket.label,
            type: 'bar',
            stack: 'total',
            barWidth: 20,
            emphasis: { focus: 'series' },
            label: {
                show: true,
                color: '#fff',
                fontFamily: REPORT_CHART_FONT_FAMILY,
                fontSize: REPORT_CHART_TEXT_SIZE,
                fontWeight: 700,
                formatter(params: { value?: number }) {
                    const value = Number(params.value) || 0;
                    return value >= 8 ? `${value.toFixed(1)}%` : '';
                }
            },
            data: rows.map(row => row.segments.find(segment => segment.key === bucket.key)?.percent || 0)
        }))
    }, true);
    return instance;
}

function renderStackedDistributionCharts() {
    educationStackedChart = renderStackedDistributionChart(educationStackedChart, educationStackedChartRef.value, educationStackedRows.value, EDUCATION_STACK_BUCKETS);
    experienceStackedChart = renderStackedDistributionChart(experienceStackedChart, experienceStackedChartRef.value, experienceStackedRows.value, EXPERIENCE_STACK_BUCKETS);
}

function resizeStackedDistributionCharts() {
    educationStackedChart?.resize();
    experienceStackedChart?.resize();
}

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
    if (recruitmentPainpointLoading.value || recruitmentPainpointError.value) return '';
    if (recruitmentPainpointData.value?.updatedAt) return `更新时间：${recruitmentPainpointData.value.updatedAt}`;
    if (recruitmentPainpointData.value?.generatedAt) return `更新时间：${recruitmentPainpointData.value.generatedAt}`;
    return '';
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
    if (graduateSkillGapLoading.value || graduateSkillGapError.value) return '';
    if (graduateSkillGapData.value?.updatedAt) return `更新时间：${graduateSkillGapData.value.updatedAt}`;
    if (graduateSkillGapData.value?.generatedAt) return `更新时间：${graduateSkillGapData.value.generatedAt}`;
    return '';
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
    if (urgentTalentTypesLoading.value || urgentTalentTypesError.value) return '';
    if (urgentTalentTypesData.value?.updatedAt) return `更新时间：${urgentTalentTypesData.value.updatedAt}`;
    if (urgentTalentTypesData.value?.generatedAt) return `更新时间：${urgentTalentTypesData.value.generatedAt}`;
    return '';
});
function urgentTalentScarcityLevel(score: number) {
    if (score >= 50) return '高度紧缺';
    if (score >= 35) return '较为紧缺';
    if (score >= 25) return '一般紧缺';
    return '结构性紧缺';
}
function urgentTalentRequirementText(item: UrgentTalentTypeViewItem) {
    const parts: string[] = [];
    if (item.certificatePercent >= 40) {
        parts.push(`持证要求高，${item.certificatePercent.toFixed(2)}%岗位要求CAAC/AOPA等证照`);
    } else if (item.certificatePercent >= 20) {
        parts.push(`部分岗位要求CAAC/AOPA等证照，占${item.certificatePercent.toFixed(2)}%`);
    }
    if (item.compoundSkillPercent >= 30) {
        parts.push(`复合技能要求突出，${item.compoundSkillPercent.toFixed(2)}%岗位要求数据处理、研发或项目交付能力`);
    } else if (item.compoundSkillPercent >= 10) {
        parts.push(`需具备飞行作业、设备应用或项目协同等复合能力`);
    }
    if (item.avgExperienceYears >= 3) {
        parts.push(`平均要求${item.avgExperienceYears.toFixed(1)}年经验`);
    } else if (item.avgExperienceYears > 0) {
        parts.push(`通常要求${item.avgExperienceYears.toFixed(1)}年左右经验或项目经历`);
    }
    if (item.medianMonthlySalaryYuan >= 12000) {
        parts.push(`薪资中位数${item.medianMonthlySalaryYuan.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}元/月，岗位门槛较高`);
    }
    return parts.length ? parts.join('；') : '以岗位数量需求为主，要求具备对应岗位基础技能与现场作业能力';
}
const urgentTalentRequirementRows = computed(() => {
    const items = Array.isArray(urgentTalentTypesViewData.value.items)
        ? urgentTalentTypesViewData.value.items.slice(0, 8)
        : [];
    return items.map(item => ({
        key: item.key || item.label,
        post: item.label,
        requirement: urgentTalentRequirementText(item),
        score: item.scarcityIndex.toFixed(2),
        level: urgentTalentScarcityLevel(item.scarcityIndex)
    }));
});

interface KeyEnterpriseRecruitmentRow {
    company: string;
    post: string;
    jobName?: string;
    job_name?: string;
    title?: string;
    cleanJobName?: string;
    clean_job_name?: string;
    requirement: string;
    education?: string;
    educationRequirement?: string;
    education_requirement?: string;
    experience?: string;
    experienceRequirement?: string;
    experience_requirement?: string;
    responsibility?: string;
    duty?: string;
    jobDuty?: string;
    job_duty?: string;
    responsibilityRequirement?: string;
    responsibility_requirement?: string;
    salary: string;
    match_score?: number | string;
    score?: number | string;
    similarity?: number | string;
    匹配度?: number | string;
    count?: number;
    source?: string;
}
interface KeyEnterpriseRecruitmentEnterprise {
    id: string;
    name: string;
    aliases: string[];
    rows: KeyEnterpriseRecruitmentRow[];
}
interface KeyEnterpriseRecruitmentData {
    generatedAt: string;
    source?: {
        database?: string;
        table?: string;
        matchFields?: string[];
    };
    enterprises: KeyEnterpriseRecruitmentEnterprise[];
}
interface KeyEnterpriseRecruitmentResponse {
    ok: boolean;
    data?: KeyEnterpriseRecruitmentData;
    error?: string;
}
const fallbackKeyEnterpriseRecruitmentData: Record<string, KeyEnterpriseRecruitmentRow[]> = {
    dji: [
        {
            company: '大疆创新',
            post: '无人机算法工程师',
            requirement: '学历：本科及以上；经验：3-5年；岗位职责：负责无人机感知、定位、避障、航线规划等算法模块研发与工程化落地，参与飞行数据分析、算法调优和跨团队联调，保障产品在复杂场景下的稳定性与安全性。',
            educationRequirement: '本科及以上',
            experienceRequirement: '3-5年',
            responsibilityRequirement: '负责无人机感知、定位、避障、航线规划等算法模块研发与工程化落地，参与飞行数据分析、算法调优和跨团队联调，保障产品在复杂场景下的稳定性与安全性。',
            salary: '年薪 25-55万元'
        },
        {
            company: '大疆创新',
            post: '无人机硬件工程师',
            requirement: '学历：本科及以上；经验：3-5年；岗位职责：负责无人机飞控、图传、传感器及电源等硬件模块方案设计、原理图与PCB评审、样机调试和可靠性验证，协同结构、软件和测试团队完成产品迭代。',
            educationRequirement: '本科及以上',
            experienceRequirement: '3-5年',
            responsibilityRequirement: '负责无人机飞控、图传、传感器及电源等硬件模块方案设计、原理图与PCB评审、样机调试和可靠性验证，协同结构、软件和测试团队完成产品迭代。',
            salary: '年薪 20-42万元'
        },
        {
            company: '大疆创新',
            post: '无人机测试工程师',
            requirement: '学历：本科及以上；经验：1-3年；岗位职责：负责无人机整机、载荷和核心模块的功能测试、环境测试、飞行测试和问题闭环，编写测试方案与报告，推动产品质量和飞行安全持续提升。',
            educationRequirement: '本科及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责无人机整机、载荷和核心模块的功能测试、环境测试、飞行测试和问题闭环，编写测试方案与报告，推动产品质量和飞行安全持续提升。',
            salary: '年薪 12-26万元'
        }
    ],
    jouav: [
        {
            company: '成都纵横',
            post: '无人机售后服务工程师',
            requirement: '学历：大专及以上；经验：1-3年；岗位职责：负责工业无人机交付后的安装调试、客户培训、故障诊断、备件更换和现场技术支持，形成服务记录并推动产品问题闭环改进。',
            educationRequirement: '大专及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责工业无人机交付后的安装调试、客户培训、故障诊断、备件更换和现场技术支持，形成服务记录并推动产品问题闭环改进。',
            salary: '年薪 8-15万元'
        },
        {
            company: '纵横股份',
            post: '无人机项目经理',
            requirement: '学历：本科及以上；经验：3-5年；岗位职责：负责测绘、巡检、应急等工业无人机项目的需求梳理、方案组织、进度管理、客户沟通和交付验收，协调研发、飞行和售后资源保障项目落地。',
            educationRequirement: '本科及以上',
            experienceRequirement: '3-5年',
            responsibilityRequirement: '负责测绘、巡检、应急等工业无人机项目的需求梳理、方案组织、进度管理、客户沟通和交付验收，协调研发、飞行和售后资源保障项目落地。',
            salary: '年薪 15-30万元'
        },
        {
            company: '成都纵横',
            post: '无人机飞行服务工程师',
            requirement: '学历：大专及以上；经验：1-3年；岗位职责：负责垂直起降固定翼等工业无人机外场飞行任务执行、航线规划、飞前检查、数据采集和安全管控，配合完成项目交付与客户培训。',
            educationRequirement: '大专及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责垂直起降固定翼等工业无人机外场飞行任务执行、航线规划、飞前检查、数据采集和安全管控，配合完成项目交付与客户培训。',
            salary: '年薪 8-16万元'
        }
    ],
    ehang: [
        {
            company: '亿航智能',
            post: 'eVTOL飞行运行工程师',
            requirement: '学历：本科及以上；经验：1-3年；岗位职责：负责载人无人驾驶航空器运行准备、飞行任务监控、运行数据记录、现场安全协同和异常情况上报，支持低空交通示范运营和适航运行验证。',
            educationRequirement: '本科及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责载人无人驾驶航空器运行准备、飞行任务监控、运行数据记录、现场安全协同和异常情况上报，支持低空交通示范运营和适航运行验证。',
            salary: '年薪 12-24万元'
        },
        {
            company: '亿航智能',
            post: '低空运营管理专员',
            requirement: '学历：本科及以上；经验：1-3年；岗位职责：负责低空飞行运营计划、场地保障、空域协同、客户接待和运行台账管理，配合建立标准化运营流程和安全管理机制。',
            educationRequirement: '本科及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责低空飞行运营计划、场地保障、空域协同、客户接待和运行台账管理，配合建立标准化运营流程和安全管理机制。',
            salary: '年薪 10-20万元'
        },
        {
            company: '亿航智能',
            post: '无人驾驶航空器测试工程师',
            requirement: '学历：本科及以上；经验：3-5年；岗位职责：负责eVTOL系统测试、地面联调、试飞支持、问题复现和测试报告编制，协同研发团队推进适航验证、可靠性验证和产品改进。',
            educationRequirement: '本科及以上',
            experienceRequirement: '3-5年',
            responsibilityRequirement: '负责eVTOL系统测试、地面联调、试飞支持、问题复现和测试报告编制，协同研发团队推进适航验证、可靠性验证和产品改进。',
            salary: '年薪 18-36万元'
        }
    ],
    xag: [
        {
            company: '极飞科技',
            post: '农业无人机应用工程师',
            requirement: '学历：大专及以上；经验：1-3年；岗位职责：负责农业无人机植保、播撒、巡田等场景的作业方案制定、设备调试、现场执行和客户培训，沉淀作业数据并优化服务流程。',
            educationRequirement: '大专及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责农业无人机植保、播撒、巡田等场景的作业方案制定、设备调试、现场执行和客户培训，沉淀作业数据并优化服务流程。',
            salary: '年薪 8-15万元'
        },
        {
            company: '极飞科技',
            post: '无人机产品测试工程师',
            requirement: '学历：本科及以上；经验：1-3年；岗位职责：负责农业无人机、无人车及载荷设备的功能测试、外场验证、问题记录和版本回归，结合农业作业场景提出产品改进建议。',
            educationRequirement: '本科及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责农业无人机、无人车及载荷设备的功能测试、外场验证、问题记录和版本回归，结合农业作业场景提出产品改进建议。',
            salary: '年薪 10-22万元'
        },
        {
            company: '极飞科技',
            post: '无人机培训讲师',
            requirement: '学历：大专及以上；经验：1-3年；岗位职责：负责农业无人机操作、维护、安全规范和场景应用培训，组织实操演示与考核，帮助客户掌握标准化作业流程。',
            educationRequirement: '大专及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责农业无人机操作、维护、安全规范和场景应用培训，组织实操演示与考核，帮助客户掌握标准化作业流程。',
            salary: '年薪 8-14万元'
        }
    ],
    autoflight: [
        {
            company: '峰飞航空',
            post: 'eVTOL飞行测试工程师',
            requirement: '学历：本科及以上；经验：3-5年；岗位职责：负责eVTOL试飞任务准备、测试科目执行、飞行数据记录、异常问题分析和试飞报告编制，协同研发团队完成飞行性能与安全验证。',
            educationRequirement: '本科及以上',
            experienceRequirement: '3-5年',
            responsibilityRequirement: '负责eVTOL试飞任务准备、测试科目执行、飞行数据记录、异常问题分析和试飞报告编制，协同研发团队完成飞行性能与安全验证。',
            salary: '年薪 18-36万元'
        },
        {
            company: '峰飞航空',
            post: 'UAS操控员',
            requirement: '学历：大专及以上；经验：1-3年；岗位职责：负责大型无人驾驶航空器地面站监控、飞前检查、任务执行、飞后复盘和现场安全保障，配合完成物流、应急及验证飞行任务。',
            educationRequirement: '大专及以上',
            experienceRequirement: '1-3年',
            responsibilityRequirement: '负责大型无人驾驶航空器地面站监控、飞前检查、任务执行、飞后复盘和现场安全保障，配合完成物流、应急及验证飞行任务。',
            salary: '年薪 10-18万元'
        },
        {
            company: '峰飞航空',
            post: '飞行器结构工程师',
            requirement: '学历：本科及以上；经验：3-5年；岗位职责：负责eVTOL机体结构设计、强度校核、样机装配问题分析和结构优化，协同制造、试验和适航团队提升产品可靠性。',
            educationRequirement: '本科及以上',
            experienceRequirement: '3-5年',
            responsibilityRequirement: '负责eVTOL机体结构设计、强度校核、样机装配问题分析和结构优化，协同制造、试验和适航团队提升产品可靠性。',
            salary: '年薪 20-40万元'
        }
    ]
};
const keyEnterpriseRecruitmentLiveData = ref<Record<string, KeyEnterpriseRecruitmentRow[]>>({});
const keyEnterpriseRecruitmentGeneratedAt = ref('');
const keyEnterpriseRecruitmentLoading = ref(false);
const keyEnterpriseRecruitmentError = ref('');

function keyEnterpriseRecruitmentRows(id: string) {
    const rows = fallbackKeyEnterpriseRecruitmentData[id] || [];
    return rows.filter(hasPositiveRecruitmentMatch);
}

function keyEnterpriseRecruitmentTableTitle(topic: Pick<ReportNode, 'id' | 'title'>) {
    const title = String(topic.title || '').replace(/^（\d+）\s*/u, '').trim();
    const matched = [
        '大疆创新',
        '成都纵横',
        '亿航',
        '极飞',
        '峰飞航空'
    ].find(name => title.includes(name));
    return `${matched || title || '重点企业'}企业热门岗位招聘信息表`;
}

function hasPositiveRecruitmentMatch(row: KeyEnterpriseRecruitmentRow) {
    const rawScore = firstNonEmpty(row.match_score, row.score, row.similarity, row.匹配度);
    if (!rawScore) return true;
    const score = Number(rawScore);
    return !Number.isFinite(score) || score !== 0;
}

function displayRecruitmentJobName(row: KeyEnterpriseRecruitmentRow) {
    const rawName = firstNonEmpty(row.cleanJobName, row.clean_job_name, row.jobName, row.job_name, row.title, row.post);
    return cleanRecruitmentJobName(rawName) || '未命名岗位';
}

function formatRecruitmentAnnualSalary(value: string) {
    const raw = String(value || '').trim();
    if (!raw) return '未注明';
    const normalized = raw
        .replace(/[~～—–－至到]/gu, '-')
        .replace(/\s+/g, '')
        .replace(/千/gu, 'K')
        .replace(/ｋ/giu, 'K')
        .replace(/k/gu, 'K');
    const salaryMonths = Number(normalized.match(/(?:·|\*|x|×)?(\d{1,2})薪/u)?.[1] || 12);
    const cleanText = normalized.replace(/(?:·|\*|x|×)?\d{1,2}薪/gu, '');
    const salaryNumbers = [...cleanText.matchAll(/\d+(?:\.\d+)?/gu)].map(match => Number(match[0]));
    if (!salaryNumbers.length) return raw;

    const first = salaryNumbers[0];
    const second = salaryNumbers[1] ?? first;
    if (!Number.isFinite(first) || !Number.isFinite(second)) return raw;

    const hasWan = /万/u.test(cleanText);
    const isAnnual = /年|年度|年薪/u.test(cleanText);
    const hasK = /K/u.test(cleanText);
    const hasYuan = /元/u.test(cleanText);
    const minValue = Math.min(first, second);
    const maxValue = Math.max(first, second);
    let annualMinWan = 0;
    let annualMaxWan = 0;

    if (hasWan) {
        const multiplier = isAnnual ? 1 : salaryMonths;
        annualMinWan = minValue * multiplier;
        annualMaxWan = maxValue * multiplier;
    } else if (hasK) {
        annualMinWan = minValue * 1000 * salaryMonths / 10000;
        annualMaxWan = maxValue * 1000 * salaryMonths / 10000;
    } else if (hasYuan && /天|日/u.test(cleanText)) {
        return raw;
    } else {
        annualMinWan = minValue * salaryMonths / 10000;
        annualMaxWan = maxValue * salaryMonths / 10000;
    }

    if (!annualMinWan || !annualMaxWan || annualMinWan < 0 || annualMaxWan < 0) return raw;
    if (Math.max(annualMinWan, annualMaxWan) > 1000) return raw;
    return `年薪 ${formatAnnualSalaryWan(annualMinWan)}-${formatAnnualSalaryWan(annualMaxWan)}万元`;
}

function formatAnnualSalaryWan(value: number) {
    return Number(value.toFixed(2)).toLocaleString('zh-CN', { maximumFractionDigits: 2 });
}

function cleanRecruitmentJobName(value: string) {
    return String(value || '')
        .replace(/（[^（）]*）/gu, '')
        .replace(/\([^()]*\)/gu, '')
        .replace(/\s+/g, ' ')
        .trim();
}

function splitRecruitmentRequirement(row: KeyEnterpriseRecruitmentRow) {
    const requirement = String(row.requirement || '').trim();
    const education =
        firstNonEmpty(row.education, row.educationRequirement, row.education_requirement) ||
        extractRequirementPart(requirement, ['学历', '学历要求']) ||
        extractRequirementPrefix(requirement, 'education');
    const experience =
        firstNonEmpty(row.experience, row.experienceRequirement, row.experience_requirement) ||
        extractRequirementPart(requirement, ['经验', '经验要求']) ||
        extractRequirementPrefix(requirement, 'experience');
    const responsibility =
        firstNonEmpty(row.responsibility, row.duty, row.jobDuty, row.job_duty, row.responsibilityRequirement, row.responsibility_requirement) ||
        extractRequirementPart(requirement, ['要求', '岗位职责', '职责', '岗位职责要求']) ||
        extractRequirementPrefix(requirement, 'responsibility') ||
        truncateRecruitmentRequirement(requirement);
    return {
        education: education || '未注明',
        experience: experience || '未注明',
        responsibility: responsibility || '未注明'
    };
}

function firstNonEmpty(...values: unknown[]) {
    for (const value of values) {
        const text = String(value || '').trim();
        if (text && !isEmptyRecruitmentDutyText(text)) return text;
    }
    return '';
}

function isEmptyRecruitmentDutyText(text: string) {
    return /^[\d\s.、,，;；:：)）(（-]+$/u.test(String(text || '').trim());
}

function resolveRankPositionCategory(row: Record<string, unknown>, level: 1 | 2) {
    return level === 1
        ? firstNonEmpty(
            row.positionCategoryL1,
            row.position_category_l1,
            row.categoryL1,
            row.category_l1,
            row.l1Title,
            row.l1_title,
            row['岗位分类（一级）'],
            row['一级岗位分类']
        )
        : firstNonEmpty(
            row.positionCategoryL2,
            row.position_category_l2,
            row.categoryL2,
            row.category_l2,
            row.l2Title,
            row.l2_title,
            row['岗位分类（二级）'],
            row['二级岗位分类']
        );
}

function extractRequirementPart(text: string, labels: string[]) {
    for (const label of labels) {
        const pattern = new RegExp(`${label}[：:]\\s*([^；;。\\n]+)`, 'u');
        const match = text.match(pattern);
        if (match?.[1]) return match[1].trim();
    }
    return '';
}

function extractRequirementPrefix(text: string, type: 'education' | 'experience' | 'responsibility') {
    const normalized = text.replace(/\s+/g, '');
    const [prefix, rest = ''] = normalized.split(/[；;]/u, 2);
    if (type === 'responsibility') return rest.replace(/^要求[：:]?/u, '').trim();
    const parts = prefix.split(/[，,、]/u).map(item => item.trim()).filter(Boolean);
    if (type === 'education') {
        return parts.find(item => /学历|本科|硕士|博士|大专|高中|中专|不限|可实习/u.test(item)) || '';
    }
    return parts.find(item => /经验|年|应届|实习|不限/u.test(item) && !/学历/u.test(item)) || '';
}

function truncateRecruitmentRequirement(text: string) {
    const cleaned = text.replace(/\s+/g, ' ').trim();
    if (isEmptyRecruitmentDutyText(cleaned)) return '';
    return cleaned.length > 90 ? `${cleaned.slice(0, 90)}...` : cleaned;
}

function hasLiveKeyEnterpriseRecruitmentRows(id: string) {
    return (keyEnterpriseRecruitmentLiveData.value[id] || []).length > 0;
}
function keyEnterpriseRecruitmentSourceText(id: string) {
    if (fallbackKeyEnterpriseRecruitmentData[id]?.length) {
        return '数据来源：代表企业公开岗位方向整理；已剔除企业名称关键词误匹配样本，薪资统一折算为年薪口径。';
    }
    return '';
}
async function loadKeyEnterpriseRecruitment() {
    keyEnterpriseRecruitmentLoading.value = true;
    keyEnterpriseRecruitmentError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/key-enterprise-recruitment'), window.location.origin);
        applyReportSelectionParams(url);
        url.searchParams.set('limit', '6');
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as KeyEnterpriseRecruitmentResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '重点企业招聘信息查询失败');
        const nextRows: Record<string, KeyEnterpriseRecruitmentRow[]> = {};
        (payload.data.enterprises || []).forEach(enterprise => {
            nextRows[enterprise.id] = Array.isArray(enterprise.rows) ? enterprise.rows : [];
        });
        keyEnterpriseRecruitmentLiveData.value = nextRows;
        keyEnterpriseRecruitmentGeneratedAt.value = payload.data.generatedAt || '';
    } catch (error) {
        keyEnterpriseRecruitmentError.value = normalizeWorkflowError(error);
    } finally {
        keyEnterpriseRecruitmentLoading.value = false;
    }
}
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
const SALARY_STACK_COLORS = ['#d9f7e8', '#b8ecd3', '#8edfc3', '#60cfb4', '#3eb8c4', '#2f91c8', '#2865b5', '#253394'] as const;
const SALARY_STACK_BUCKETS = [
    { key: '2000以下', label: '2000以下', color: SALARY_STACK_COLORS[0], aliases: ['2000以下', '2k以下', '2000元以下'] },
    { key: '2000-4000', label: '2000-4000', color: SALARY_STACK_COLORS[1], aliases: ['2000-4000', '2-4k', '2000-4000元'] },
    { key: '4000-6000', label: '4000-6000', color: SALARY_STACK_COLORS[2], aliases: ['4000-6000', '4-6k', '4000-6000元'] },
    { key: '6000-8000', label: '6000-8000', color: SALARY_STACK_COLORS[3], aliases: ['6000-8000', '6-8k', '6000-8000元'] },
    { key: '8000-10000', label: '8000-10000', color: SALARY_STACK_COLORS[4], aliases: ['8000-10000', '8-10k', '8000-10000元'] },
    { key: '1.0-1.5万', label: '1.0-1.5万', color: SALARY_STACK_COLORS[5], aliases: ['1.0-1.5万', '10-15k', '1.0-1.5万元'] },
    { key: '1.5-2.0万', label: '1.5-2.0万', color: SALARY_STACK_COLORS[6], aliases: ['1.5-2.0万', '15-20k', '1.5-2.0万元'] },
    { key: '2.0万以上', label: '2.0万以上', color: SALARY_STACK_COLORS[7], aliases: ['2.0万以上', '20k以上', '2.0万元以上'] }
];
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
const salaryStackedDistributionData = ref<EducationDistributionData | null>(null);
const salaryStackedDistributionLoading = ref(false);
const salaryStackedDistributionError = ref('');
const selectedSalaryProvince = ref(reportSelection.value.province);
let salaryDistributionRequestId = 0;
let salaryStackedDistributionRequestId = 0;

// 瀑布图：每个柱子从前一区间的累计百分比起跳
const salaryWaterfallBars = computed(() => {
    const data = salaryDistributionData.value || (hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackSalaryDistribution);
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
const salaryDistributionItems = computed(() => {
    return salaryWaterfallBars.value.map((item, index) => ({
        rawLevel: item.level,
        level: item.salaryLabel,
        count: item.count,
        percent: item.percent,
        color: SALARY_STACK_COLORS[index] || SALARY_STACK_COLORS[SALARY_STACK_COLORS.length - 1]
    }));
});
const salaryDistributionTopItem = computed(() => {
    return [...salaryDistributionItems.value].sort((a, b) => b.percent - a.percent)[0] || {
        rawLevel: '',
        level: '暂无数据',
        count: 0,
        percent: 0,
        color: '#d9e3ef'
    };
});
const salaryPieGradient = computed(() => {
    let offset = 0;
    const stops = salaryDistributionItems.value.map(item => {
        const start = offset;
        const end = start + item.percent;
        offset = end;
        return `${item.color} ${start}% ${end}%`;
    });
    return stops.length ? stops.join(', ') : '#eef3f8 0% 100%';
});
const salaryPieAriaLabel = computed(() => {
    const detail = salaryDistributionItems.value
        .map(item => `${item.level}${item.percent.toFixed(2)}%`)
        .join('、');
    return `${salaryDistributionScopeLabel.value}薪资区间分布饼图：${detail}。`;
});
const salaryDistributionTotal = computed(
    () => (salaryDistributionData.value || (hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackSalaryDistribution)).total
);
const salaryDistributionScopeLabel = computed(() => {
    return `${industryWideRegionScopeLabel()} · 全行业`;
});
const salaryDistributionStatusText = computed(() => {
    if (salaryDistributionLoading.value || salaryDistributionError.value) return '';
    if (salaryDistributionData.value?.generatedAt) return `更新时间：${salaryDistributionData.value.generatedAt}`;
    return '';
});
const salaryDistributionDescription = computed(() => {
    const rows = salaryWaterfallBars.value;
    const total = salaryDistributionTotal.value;
    const percentOf = (level: string) => rows.find(item => item.level === level)?.percent ?? 0;
    const lowPercent = percentOf('2k以下') + percentOf('2-4k');
    const midPercent = percentOf('4-6k') + percentOf('6-8k') + percentOf('8-10k');
    const highPercent = percentOf('10-15k') + percentOf('15-20k') + percentOf('20k以上');
    const sorted = [...rows].sort((a, b) => b.percent - a.percent);
    const top = sorted[0];
    const second = sorted[1];
    const region = formatRegionalDemandScopeLabel(jobDemandScopeLabel.value || reportSelection.value.regionLabel || '当前区域');
    const subject = `${region}低空产业企业`;
    if (!total || !rows.some(item => item.count > 0 || item.percent > 0)) {
        return `${subject}岗位薪资区间样本暂未形成稳定分布，当前图表保留薪资结构框架，待实时岗位数据返回后用于观察地区级低空相关岗位的薪酬吸引力和人才市场价格带。`;
    }
    return (
        `${subject}岗位薪资待遇呈现“中位价格带集中、高薪岗位形成补充”的分布特征。`
        + `从样本结构看，${top.salaryLabel}占比最高，为${top.percent.toFixed(2)}%，${second.salaryLabel}占比为${second.percent.toFixed(2)}%，说明当前区域低空相关岗位薪酬主要集中在${top.salaryLabel}至${second.salaryLabel}附近的主流区间。`
        + `低薪区间（2000元以下和2000-4000元）合计占比${lowPercent.toFixed(2)}%，中等薪资区间（4000-10000元）合计占比${midPercent.toFixed(2)}%，高薪区间（1万元以上）合计占比${highPercent.toFixed(2)}%。`
        + `整体来看，薪资结构既体现出飞行操控、运维服务等一线岗位的规模化招聘需求，也反映出研发设计、系统集成、项目管理等高技能岗位对薪酬上限的拉动作用。`
    );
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
    if (salaryTierLoading.value || salaryTierError.value) return '';
    if (salaryTierData.value?.generatedAt) return `更新时间：${salaryTierData.value.generatedAt}`;
    return '';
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

function parseSalaryTierRange(raw: string) {
    const text = String(raw || '').trim();
    const numbers = Array.from(text.matchAll(/\d+(?:\.\d+)?/g)).map(match => Number(match[0])).filter(Number.isFinite);
    if (!numbers.length || /数据空白|暂无|未知/.test(text)) {
        return { min: 0, max: 0, available: false };
    }
    const min = Math.min(...numbers);
    const max = Math.max(...numbers);
    return { min, max, available: max > 0 };
}

const salaryTierChartMax = computed(() => {
    const values = salaryTierDisplayRows.value.flatMap(row => [
        parseSalaryTierRange(row.entrySalary).max,
        parseSalaryTierRange(row.midSalary).max,
        parseSalaryTierRange(row.seniorSalary).max
    ]);
    return Math.max(1, ...values);
});

const salaryTierChartRows = computed(() => {
    const maxValue = salaryTierChartMax.value;
    return salaryTierDisplayRows.value.map(row => {
        const entries = [
            { key: 'entry', label: '入门', text: row.entrySalary, range: parseSalaryTierRange(row.entrySalary) },
            { key: 'mid', label: '成熟', text: row.midSalary, range: parseSalaryTierRange(row.midSalary) },
            { key: 'senior', label: '高级', text: row.seniorSalary, range: parseSalaryTierRange(row.seniorSalary) }
        ];
        return {
            title: row.title,
            growthYears: row.growthYears,
            bars: entries.map(item => ({
                ...item,
                available: item.range.available,
                width: item.range.available ? Math.max(4, Math.min(100, (item.range.max / maxValue) * 100)) : 0
            }))
        };
    });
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
    salaryTierCustomTitles.value = [];
    salaryTierDeletedTitles.value = [];
    await Promise.all([loadSalaryDistribution(), loadSalaryStackedDistribution(), loadSalaryTier()]);
}

const sampleDistributionStatusText = computed(() => {
    if (sampleDistributionLoading.value || sampleDistributionError.value) return '';
    if (sampleDistributionData.value?.generatedAt) return `更新时间：${sampleDistributionData.value.generatedAt}`;
    return '';
});
const surveyPurposeParagraphs = ref<string[]>([]);
const surveyPurposeLoading = ref(false);
const surveyPurposeError = ref('');
const workflowSteps = ref<WorkflowStep[]>([]);

const provinceOptions = ref<string[]>([]);
const cityOptions = ref<string[]>([]);
const districtOptions = ref<string[]>([]);
const selectedProvince = ref(reportSelection.value.province);
const selectedCity = ref(reportSelection.value.city);
const selectedDistrict = ref(reportSelection.value.district);
const regionOptionsLoading = ref(false);
const talentRankData = ref<TalentDemandRankData | null>(null);
const talentRankLoading = ref(false);
const talentRankError = ref('');
const jobGroupRankData = ref<TalentDemandRankData | null>(null);
const jobGroupRankLoading = ref(false);
const jobGroupRankError = ref('');
const regionalAllJobRankData = ref<TalentDemandRankData | null>(null);
const regionalAllJobRankLoading = ref(false);
const regionalAllJobRankError = ref('');
const selectedPositionProfiles = ref<PositionProfile[]>([]);
const regionalJobDemandScopeData = ref<RegionalJobDemandScopeData | null>(null);
const regionalJobDemandScopeLoading = ref(false);
const regionalJobDemandScopeError = ref('');
const jobGroupCustomRows = ref<Array<{ id: number; type: string; name: string }>>([]);
let jobGroupCustomRowId = 0;
const jobGroupDeletedBaseNames = ref<string[]>([]);
let talentRankRequestId = 0;
let talentRankLatestRequestKey = '';
let talentRankAbortController: AbortController | null = null;
let jobGroupRankRequestId = 0;
let regionalAllJobRankRequestId = 0;
let regionalJobDemandScopeRequestId = 0;
const talentRankNonEmptyCache = new Map<string, TalentDemandRankData>();
const TALENT_RANK_DISPLAY_LIMIT = 20;
const TALENT_RANK_FETCH_LIMIT = TALENT_RANK_DISPLAY_LIMIT;

const fallbackProvinceOptions = ['陕西省', '广东省', '北京市', '上海市', '江苏省', '浙江省', '四川省'];
const regionalPolicyProvinceAliases: Record<string, string> = {
    北京: '北京市',
    北京市: '北京市',
    天津: '天津市',
    天津市: '天津市',
    上海: '上海市',
    上海市: '上海市',
    重庆: '重庆市',
    重庆市: '重庆市',
    河北: '河北省',
    河北省: '河北省',
    山西: '山西省',
    山西省: '山西省',
    辽宁: '辽宁省',
    辽宁省: '辽宁省',
    吉林: '吉林省',
    吉林省: '吉林省',
    黑龙江: '黑龙江省',
    黑龙江省: '黑龙江省',
    江苏: '江苏省',
    江苏省: '江苏省',
    浙江: '浙江省',
    浙江省: '浙江省',
    安徽: '安徽省',
    安徽省: '安徽省',
    福建: '福建省',
    福建省: '福建省',
    江西: '江西省',
    江西省: '江西省',
    山东: '山东省',
    山东省: '山东省',
    台湾: '中国台湾',
    台湾省: '中国台湾',
    中国台湾: '中国台湾',
    香港: '中国香港',
    香港特别行政区: '中国香港',
    中国香港: '中国香港',
    澳门: '中国澳门',
    澳门特别行政区: '中国澳门',
    中国澳门: '中国澳门',
    河南: '河南省',
    河南省: '河南省',
    湖北: '湖北省',
    湖北省: '湖北省',
    湖南: '湖南省',
    湖南省: '湖南省',
    广东: '广东省',
    广东省: '广东省',
    海南: '海南省',
    海南省: '海南省',
    四川: '四川省',
    四川省: '四川省',
    贵州: '贵州省',
    贵州省: '贵州省',
    云南: '云南省',
    云南省: '云南省',
    陕西: '陕西省',
    陕西省: '陕西省',
    甘肃: '甘肃省',
    甘肃省: '甘肃省',
    青海: '青海省',
    青海省: '青海省',
    内蒙古: '内蒙古自治区',
    内蒙古自治区: '内蒙古自治区',
    广西: '广西壮族自治区',
    广西壮族自治区: '广西壮族自治区',
    西藏: '西藏自治区',
    西藏自治区: '西藏自治区',
    宁夏: '宁夏回族自治区',
    宁夏回族自治区: '宁夏回族自治区',
    新疆: '新疆维吾尔自治区',
    新疆维吾尔自治区: '新疆维吾尔自治区'
};
const REPORT_MACRO_REGION_PROVINCES: Record<string, string[]> = {
    华北: ['河北省', '山西省', '山东省', '内蒙古自治区', '北京市', '天津市'],
    东北: ['黑龙江省', '吉林省', '辽宁省'],
    华东: ['安徽省', '江苏省', '浙江省', '上海市'],
    华中: ['河南省', '湖北省', '湖南省', '江西省'],
    华南: ['福建省', '广东省', '广西壮族自治区', '海南省'],
    西南: ['云南省', '贵州省', '四川省', '西藏自治区', '重庆市'],
    西北: ['陕西省', '甘肃省', '青海省', '宁夏回族自治区', '新疆维吾尔自治区'],
    中国港澳台: ['中国台湾', '中国香港', '中国澳门']
};
const CITY_TO_MACRO_REGION_HINTS: Record<string, string> = {
    济南: '华北',
    济南市: '华北',
    青岛: '华北',
    青岛市: '华北',
    淄博: '华北',
    淄博市: '华北',
    枣庄: '华北',
    枣庄市: '华北',
    东营: '华北',
    东营市: '华北',
    烟台: '华北',
    烟台市: '华北',
    潍坊: '华北',
    潍坊市: '华北',
    济宁: '华北',
    济宁市: '华北',
    泰安: '华北',
    泰安市: '华北',
    威海: '华北',
    威海市: '华北',
    日照: '华北',
    日照市: '华北',
    临沂: '华北',
    临沂市: '华北',
    德州: '华北',
    德州市: '华北',
    聊城: '华北',
    聊城市: '华北',
    滨州: '华北',
    滨州市: '华北',
    菏泽: '华北',
    菏泽市: '华北',
    南昌: '华中',
    南昌市: '华中',
    景德镇: '华中',
    景德镇市: '华中',
    萍乡: '华中',
    萍乡市: '华中',
    九江: '华中',
    九江市: '华中',
    新余: '华中',
    新余市: '华中',
    鹰潭: '华中',
    鹰潭市: '华中',
    赣州: '华中',
    赣州市: '华中',
    吉安: '华中',
    吉安市: '华中',
    宜春: '华中',
    宜春市: '华中',
    抚州: '华中',
    抚州市: '华中',
    上饶: '华中',
    上饶市: '华中',
    福州: '华南',
    福州市: '华南',
    厦门: '华南',
    厦门市: '华南',
    莆田: '华南',
    莆田市: '华南',
    三明: '华南',
    三明市: '华南',
    泉州: '华南',
    泉州市: '华南',
    漳州: '华南',
    漳州市: '华南',
    南平: '华南',
    南平市: '华南',
    龙岩: '华南',
    龙岩市: '华南',
    宁德: '华南',
    宁德市: '华南',
    桂林: '华南',
    桂林市: '华南',
    南宁: '华南',
    南宁市: '华南',
    柳州: '华南',
    柳州市: '华南',
    北海: '华南',
    北海市: '华南',
    广州: '华南',
    广州市: '华南',
    深圳: '华南',
    深圳市: '华南',
    海口: '华南',
    海口市: '华南',
    三亚: '华南',
    三亚市: '华南'
};

const fallbackTalentDemandRank: TalentDemandRankData = {
    generatedAt: '',
    scope: { province: '全国', city: null },
    total: { nationalJobCount: 23978, regionalJobCount: 0 },
    national: [
        { title: '无人机教员', count: 5806, rank: 1, responsibility: '组织无人机理论、模拟和实飞训练，带教员考证与安全飞行习惯养成。', positionCategoryL1: '整机销售与维保', positionCategoryL2: '培训与教育' },
        { title: '通用飞手', count: 4155, rank: 2, responsibility: '负责无人机飞行作业、航线执行、现场安全检查与飞行数据回收。', positionCategoryL1: '应用服务与运营', positionCategoryL2: '通用飞行作业' },
        { title: '低空销售工程师', count: 1943, rank: 3, responsibility: '面向行业客户销售无人机、机库、平台和低空应用方案，推动商机转化。', positionCategoryL1: '整机销售与维保', positionCategoryL2: '销售与商务拓展' },
        { title: '低空经济项目经理', count: 845, rank: 4, responsibility: '统筹低空经济项目从需求、方案、实施到验收交付的全过程。', positionCategoryL1: '行业应用与解决方案', positionCategoryL2: '项目交付管理' },
        { title: '售前与解决方案', count: 572, rank: 5, responsibility: '负责低空业务需求分析、产品方案设计、客户沟通与项目落地支持。', positionCategoryL1: '行业应用与解决方案', positionCategoryL2: '售前方案' },
        { title: '结构设计工程师', count: 567, rank: 6, responsibility: '负责无人机机体结构、零部件、材料选型、强度校核和量产导入。', positionCategoryL1: '飞行器研发与核心零部件设计', positionCategoryL2: '结构设计' },
        { title: '无人机产品测试工程师', count: 546, rank: 7, responsibility: '制定并执行无人机整机、模块、软件和外场飞行测试，推动缺陷闭环。', positionCategoryL1: '整机研发制造', positionCategoryL2: '测试验证' },
        { title: '飞控系统工程师', count: 494, rank: 8, responsibility: '负责飞控系统架构、软硬件集成、参数配置、联调试飞和问题定位。', positionCategoryL1: '飞行器研发与核心零部件设计', positionCategoryL2: '飞控与导航控制' },
        { title: '测绘综合岗', count: 476, rank: 9, responsibility: '围绕测绘与地理方向，从操控到数据处理，完成完整的作业流程。', positionCategoryL1: '行业应用与解决方案', positionCategoryL2: '测绘遥感' },
        { title: '总体设计工程师', count: 474, rank: 10, responsibility: '负责无人机总体方案、指标分解、系统架构、专业协调和设计权衡。', positionCategoryL1: '飞行器研发与核心零部件设计', positionCategoryL2: '总体设计' },
        { title: '农业植保飞手', count: 451, rank: 11, responsibility: '操作植保无人机完成喷洒、播撒、巡田和农事作业数据记录。', positionCategoryL1: '行业应用与解决方案', positionCategoryL2: '农林植保' },
        { title: '飞控算法工程师', count: 437, rank: 12, responsibility: '研发飞行控制、导航制导、姿态解算、路径跟踪和避障控制算法。', positionCategoryL1: '飞行器研发与核心零部件设计', positionCategoryL2: '飞控与导航控制' },
        { title: '无人机装调工程师', count: 430, rank: 13, responsibility: '负责无人机整机装配、线束连接、参数调试、功能测试和交付前确认。', positionCategoryL1: '整机研发制造', positionCategoryL2: '装配调试' },
        { title: '航拍飞手', count: 382, rank: 14, responsibility: '执行影视、文旅、宣传和活动场景的无人机航拍，完成素材采集与基础交付。', positionCategoryL1: '行业应用与解决方案', positionCategoryL2: '航拍巡检' },
        { title: '无人机硬件工程师', count: 368, rank: 15, responsibility: '负责无人机硬件电路、航电接口、板卡调试、可靠性验证和量产支持。', positionCategoryL1: '飞行器研发与核心零部件设计', positionCategoryL2: '硬件与航电' },
        { title: '无人机产品经理', count: 367, rank: 16, responsibility: '定义无人机产品需求、路线图、PRD、版本迭代和市场化交付材料。', positionCategoryL1: '整机研发制造', positionCategoryL2: '产品管理' },
        { title: '无人机维修工程师', count: 362, rank: 17, responsibility: '负责无人机故障诊断、部件维修、保养巡检、试飞确认和维保记录。', positionCategoryL1: '整机销售与维保', positionCategoryL2: '维修维保' },
        { title: '无人机培训讲师', count: 328, rank: 18, responsibility: '承担无人机课程授课、行业应用培训、教材开发和企业客户培训交付。', positionCategoryL1: '整机销售与维保', positionCategoryL2: '培训与教育' },
        { title: '航测飞手', count: 300, rank: 19, responsibility: '执行无人机航测外业、像控布设、数据处理、成果制图和项目交付。', positionCategoryL1: '行业应用与解决方案', positionCategoryL2: '测绘遥感' },
        { title: '嵌入式软件工程师', count: 272, rank: 20, responsibility: '面向嵌入式软件开发方向承担软件设计、现场执行、数据记录和问题闭环。', positionCategoryL1: '飞行器研发与核心零部件设计', positionCategoryL2: '嵌入式软件' }
    ],
    regional: [],
    otherTitles: []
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

function formatDemandCount(count: number | null) {
    return typeof count === 'number' ? count.toLocaleString('zh-CN') : '—';
}

function formatDemandRank(rank: number | null) {
    return typeof rank === 'number' ? `第 ${rank} 位` : '—';
}

function formatTalentRankResponsibilityValue(value: unknown) {
    const values = Array.isArray(value) ? value : [value];
    return values
        .map(item => String(item || '').trim())
        .filter(item => item && item !== '[NULL]' && item.toLowerCase() !== 'null')
        .join('；');
}

function stripJobDutyTitlePrefix(value: unknown) {
    let text = String(value || '')
        .replace(/^\s*\d+\s*[.．、)]?\s*/u, '')
        .trim();
    const match = text.match(/^([^：:]{1,32})[：:]\s*(.+)$/u);
    if (!match) return text;
    const body = match[2].trim();
    return body || text;
}

function formatJobGroupResponsibilities(values: unknown[] | undefined) {
    const source = Array.isArray(values) && values.length ? values : ['未注明'];
    return source
        .map(stripJobDutyTitlePrefix)
        .map(item => item.trim())
        .filter(Boolean);
}

function profileDutyText(profile?: PositionProfile) {
    const dutyShort = cleanCapabilitySentence(stripJobDutyTitlePrefix(profile?.jobDutyShort || ''));
    if (dutyShort) return dutyShort;
    return (profile?.jobDutyPoints || [])
        .map(item => cleanCapabilitySentence(stripJobDutyTitlePrefix(item)))
        .filter(Boolean)
        .join('；');
}

function resolveJobDutyParagraphForName(name: string, options: { positionId?: number; index?: number } = {}) {
    const profile = getPositionProfileForName(name, options);
    const dutyShort = profileDutyText(profile);
    if (dutyShort) return dutyShort;
    const profileDuties = profile?.jobDutyPoints?.filter(Boolean) || [];
    if (profileDuties.length) return formatJobGroupResponsibilities(profileDuties).join('；');
    const template = getJobGroupTemplate(name);
    if (template?.responsibilities?.length) return formatJobGroupResponsibilities(template.responsibilities).join('；');
    const rowType = template?.type || inferJobGroupType(name);
    const fallback = rowType ? jobGroupFallbackByType[rowType] : undefined;
    if (fallback?.responsibilities?.length) return formatJobGroupResponsibilities(fallback.responsibilities).join('；');
    const rankItem = findTalentRankItemInData(jobGroupRankData.value || talentRankData.value, name);
    const responsibilityText = resolveTalentRankResponsibility(name, rankItem);
    return formatJobGroupResponsibilities([responsibilityText || '未注明']).join('；');
}

function resolveDatabaseJobDutyForName(
    name: string,
    options: { positionId?: number; index?: number; profile?: PositionProfile } = {}
) {
    const profile = options.profile || getPositionProfileForName(name, options);
    return profileDutyText(profile);
}

function resolveTalentRankResponsibility(
    title: string,
    item?: TalentDemandRankItem | TalentDemandOtherTitle
) {
    const profileDuty = profileDutyText(item?.positionProfile);
    if (profileDuty) return profileDuty;
    const selectedProfileDuty = resolveDatabaseJobDutyForName(title);
    if (selectedProfileDuty) return selectedProfileDuty;
    const backendResponsibility = firstNonEmpty(
        formatTalentRankResponsibilityValue(item?.responsibility),
        formatTalentRankResponsibilityValue(item?.duty),
        formatTalentRankResponsibilityValue(item?.jobDuty),
        formatTalentRankResponsibilityValue(item?.job_duty),
        formatTalentRankResponsibilityValue(item?.responsibilities),
        formatTalentRankResponsibilityValue(item?.responsibilityRequirement),
        formatTalentRankResponsibilityValue(item?.responsibility_requirement),
        formatTalentRankResponsibilityValue(item?.description)
    );
    if (backendResponsibility) return backendResponsibility;

    const normalizedTitle = normalizeJobTitle(title);
    const matchByName = (name: string) => {
        const normalizedName = normalizeJobTitle(name);
        return normalizedTitle === normalizedName
            || normalizedTitle.includes(normalizedName)
            || normalizedName.includes(normalizedTitle);
    };
    const group = getJobGroupTemplate(title);
    if (group?.responsibilities?.length) return group.responsibilities.slice(0, 2).join('；');

    const quality = jobQualityRows.find(row => matchByName(row.name));
    if (quality?.responsibility?.length) {
        return quality.responsibility.slice(0, 2).map(stripCapabilitySourceLabel).join('；');
    }

    return '未注明';
}

function buildTalentRankRow(
    title: string,
    data: TalentDemandRankData,
    options: { key: string }
): TalentDemandRankRow {
    const hasSelectedDemandScope = hasSelectedTalentDemandScope(data);
    const scopedItem = findTalentRankItemByTitle(data.regional, title);
    const nationalItem = findTalentRankItemByTitle(data.national, title);
    const otherItem = findTalentOtherTitleByTitle(data.otherTitles, title);
    const countItem = hasSelectedDemandScope ? scopedItem : nationalItem;
    const responsibilityItem = scopedItem || nationalItem || otherItem;
    return {
        key: options.key,
        title,
        nationalCount: countItem?.count ?? null,
        nationalRank: countItem?.rank ?? null,
        responsibility: resolveTalentRankResponsibility(title, responsibilityItem),
        positionCategoryL1: responsibilityItem?.positionCategoryL1 || responsibilityItem?.position_category_l1 || countItem?.positionCategoryL1 || countItem?.position_category_l1 || '',
        positionCategoryL2: responsibilityItem?.positionCategoryL2 || responsibilityItem?.position_category_l2 || countItem?.positionCategoryL2 || countItem?.position_category_l2 || '',
        position_category_l1: responsibilityItem?.positionCategoryL1 || responsibilityItem?.position_category_l1 || countItem?.positionCategoryL1 || countItem?.position_category_l1 || '',
        position_category_l2: responsibilityItem?.positionCategoryL2 || responsibilityItem?.position_category_l2 || countItem?.positionCategoryL2 || countItem?.position_category_l2 || '',
        positionProfile: responsibilityItem?.positionProfile
    };
}

function hasPositiveTalentRankMatch(item: TalentDemandRankItem | TalentDemandOtherTitle) {
    const rawScore = [item.match_score, item.score, item.similarity, item.匹配度]
        .find(value => value !== undefined && value !== null && String(value).trim() !== '');
    if (rawScore === undefined || rawScore === null || String(rawScore).trim() === '') return true;
    const score = Number(rawScore);
    return !Number.isFinite(score) || score > 0;
}

function talentRankDataHasDisplayRows(data: TalentDemandRankData) {
    const items = hasSelectedTalentDemandScope(data) ? data.regional : data.national;
    return items.some(item => hasPositiveTalentRankMatch(item) && Number(item.count) > 0);
}

function hasSelectedTalentDemandScope(data: TalentDemandRankData) {
    const province = String(data.scope.province || '').trim();
    const region = String(data.scope.region || '').trim();
    return Boolean((province && province !== '全国') || (region && region !== '全国'));
}

function buildTalentRankDisplayRows(data: TalentDemandRankData | null): TalentDemandRankRow[] {
    if (!data) return [];
    const seen = new Set<string>();
    const scopedRankItems = hasSelectedTalentDemandScope(data) ? data.regional : data.national;
    const sortedScopedTitles = scopedRankItems
        .filter(item => hasPositiveTalentRankMatch(item) && Number(item.count) > 0)
        .slice()
        .sort((a, b) => {
            if (a.count !== b.count) return b.count - a.count;
            return a.rank - b.rank;
        })
        .map(item => item.title);
    const defaultTitles = sortedScopedTitles
        .filter(title => {
            if (seen.has(title)) return false;
            seen.add(title);
            return true;
        })
        .slice(0, TALENT_RANK_DISPLAY_LIMIT);
    const baseRows = defaultTitles
        .map(title => buildTalentRankRow(title, data, { key: `base-${title}` }))
        .sort((a, b) => {
            const aCount = a.nationalCount ?? -1;
            const bCount = b.nationalCount ?? -1;
            if (aCount !== bCount) return bCount - aCount;
            const aRank = a.nationalRank ?? Number.MAX_SAFE_INTEGER;
            const bRank = b.nationalRank ?? Number.MAX_SAFE_INTEGER;
            return aRank - bRank;
        });

    return baseRows;
}

const talentRankRows = computed<TalentDemandRankRow[]>(() => {
    const liveRows = buildTalentRankDisplayRows(talentRankData.value);
    return liveRows.length ? liveRows : buildTalentRankDisplayRows(fallbackTalentDemandRank);
});

const jobGroupProvinceRankRows = computed<TalentDemandRankRow[]>(() => buildTalentRankDisplayRows(jobGroupRankData.value));

const regionalAllJobRankRows = computed<TalentDemandRankRow[]>(() => {
    const liveRows = buildTalentRankDisplayRows(regionalAllJobRankData.value);
    return liveRows.length ? liveRows : buildTalentRankDisplayRows(fallbackTalentDemandRank);
});

const talentRankTitleOptions = computed(() => {
    const data = talentRankData.value || fallbackTalentDemandRank;
    return Array.from(new Set(data.otherTitles.map(item => item.title)));
});

function getJobGroupTemplate(name: string) {
    return jobGroupTableRows.find(row => row.name === name)
        || jobGroupExtraRows.find(row => row.name === name);
}

function normalizeJobTitle(title: string) {
    return cleanRecruitmentJobName(String(title || ''))
        .replace(/岗位职责$/u, '')
        .replace(/\s+/g, '')
        .replace(/[／/]/g, '/')
        .trim();
}

function getTalentDemandCountForTitle(title: string) {
    if (!title) return null;
    const data = talentRankData.value || fallbackTalentDemandRank;
    const normalizedTitle = normalizeJobTitle(title);
    const matchItem = (items: TalentDemandRankItem[]) => items.find(item => {
        const itemTitle = item.title || '';
        const normalizedItemTitle = normalizeJobTitle(itemTitle);
        return normalizedTitle === normalizedItemTitle
            || normalizedTitle.includes(normalizedItemTitle)
            || normalizedItemTitle.includes(normalizedTitle);
    });
    const regionalItem = matchItem(data.regional);
    if (typeof regionalItem?.count === 'number') return regionalItem.count;
    return null;
}

function findTalentRankItemInData(data: TalentDemandRankData | null, title: string): TalentDemandRankItem | TalentDemandOtherTitle | undefined {
    if (!data || !title) return undefined;
    const normalized = normalizeJobTitle(title);
    const allItems = [
        ...(data.regional || []),
        ...(data.national || []),
        ...(data.otherTitles || [])
    ];
    return allItems.find(item => {
        const itemTitle = normalizeJobTitle(item.title || '');
        const profileTitle = normalizeJobTitle(item.positionProfile?.positionTitle || '');
        return itemTitle === normalized
            || profileTitle === normalized
            || (itemTitle && (normalized.includes(itemTitle) || itemTitle.includes(normalized)))
            || (profileTitle && (normalized.includes(profileTitle) || profileTitle.includes(normalized)));
    });
}

function getClawPositionCategoryByTitle(title: string) {
    const normalized = normalizeJobTitle(title);
    const byId = new Map<number, ClawPositionRow>();
    clawPositionRows.value.forEach(row => {
        const id = Number(row.id || 0);
        if (id) byId.set(id, row);
    });
    const position = clawPositionRows.value.find(row => normalizeJobTitle(row.title || '') === normalized);
    if (!position) return { categoryL1: '', categoryL2: '' };
    const parent = byId.get(Number(position.parent_id || 0));
    const grandParent = parent ? byId.get(Number(parent.parent_id || 0)) : undefined;
    if (Number(position.level || 0) === 3) {
        return {
            categoryL1: grandParent?.title || '',
            categoryL2: parent?.title || ''
        };
    }
    if (Number(position.level || 0) === 2) {
        return {
            categoryL1: parent?.title || '',
            categoryL2: position.title || ''
        };
    }
    return { categoryL1: position.title || '', categoryL2: '' };
}

function selectedJobGroupNames(): string[] {
    const selection = reportSelection.value;
    if (!selection.hasPositionFilter) return [];
    const selectedPositionIds = Array.from(new Set([
        ...selection.effectivePositionIds,
        ...selection.positionL3Ids
    ].filter(id => Number.isFinite(id) && id > 0)));
    const selectedNames = [
        ...selection.positionLabels,
        ...selectedPositionIds.map(resolveSelectedPositionTitle)
    ];
    return Array.from(new Set(selectedNames.map(item => String(item || '').trim()).filter(Boolean)))
        .slice(0, TALENT_RANK_DISPLAY_LIMIT);
}

function talentRankRowMatchesName(row: TalentDemandRankRow, name: string) {
    const normalized = normalizeJobTitle(name);
    const rowTitle = normalizeJobTitle(row.title || '');
    const profileTitle = normalizeJobTitle(row.positionProfile?.positionTitle || '');
    return rowTitle === normalized
        || profileTitle === normalized
        || (rowTitle && (normalized.includes(rowTitle) || rowTitle.includes(normalized)))
        || (profileTitle && (normalized.includes(profileTitle) || profileTitle.includes(normalized)));
}

function buildJobGroupDisplayRowFromRank(rankRow: TalentDemandRankRow, index: number): JobGroupDisplayRow {
    const template = getJobGroupTemplate(rankRow.title);
    const rowType = template?.type || inferJobGroupType(rankRow.title);
    const fallback = rowType ? jobGroupFallbackByType[rowType] : undefined;
    const profileResponsibility = profileDutyText(rankRow.positionProfile);
    const responsibilities = profileResponsibility
        ? [profileResponsibility]
        : template?.responsibilities?.length
        ? template.responsibilities
        : (fallback?.responsibilities?.length ? fallback.responsibilities : [rankRow.responsibility || '未注明']);
    return {
        type: rowType || '未分类',
        name: rankRow.title,
        responsibilities,
        tasks: [],
        key: `province-demand-${rankRow.key}`,
        categoryL1: rankRow.positionCategoryL1 || rankRow.position_category_l1 || '',
        categoryL2: rankRow.positionCategoryL2 || rankRow.position_category_l2 || '',
        regionalDemandCount: rankRow.nationalCount,
        regionalDemandRank: index + 1,
        demandSortCount: rankRow.nationalCount ?? 0
    };
}

function buildZeroDemandJobGroupDisplayRowFromItem(item: TalentDemandRankItem | TalentDemandOtherTitle, index: number): JobGroupDisplayRow {
    const name = item.title || item.positionProfile?.positionTitle || '未命名岗位';
    const template = getJobGroupTemplate(name);
    const rowType = template?.type || inferJobGroupType(name) || '未分类';
    const fallback = jobGroupFallbackByType[rowType];
    const profileResponsibility = profileDutyText(item.positionProfile);
    const responsibilityText = resolveTalentRankResponsibility(name, item);
    const responsibilities = profileResponsibility
        ? [profileResponsibility]
        : template?.responsibilities?.length
        ? template.responsibilities
        : (fallback?.responsibilities?.length ? fallback.responsibilities : [responsibilityText || '未注明']);
    const positionCategory = getClawPositionCategoryByTitle(name);
    return {
        type: rowType,
        name,
        responsibilities,
        tasks: [],
        key: `regional-zero-demand-${index}-${name}`,
        categoryL1: item.positionCategoryL1 || item.position_category_l1 || positionCategory.categoryL1,
        categoryL2: item.positionCategoryL2 || item.position_category_l2 || positionCategory.categoryL2,
        regionalDemandCount: 0,
        regionalDemandRank: null,
        demandSortCount: 0
    };
}

function selectedJobGroupFallbackRows(excludeNames: string[] = []): JobGroupDisplayRow[] {
    const excluded = new Set(excludeNames.map(normalizeJobTitle));
    return selectedJobGroupNames()
        .filter(name => !excluded.has(normalizeJobTitle(name)))
        .map((name, index) => {
            const rankItem = findTalentRankItemInData(jobGroupRankData.value, name);
            const template = getJobGroupTemplate(name);
            const rowType = template?.type || inferJobGroupType(name) || '未分类';
            const fallback = jobGroupFallbackByType[rowType];
            const selectedProfile = getPositionProfileForName(name, { index });
            const profileResponsibility = profileDutyText(rankItem?.positionProfile || selectedProfile);
            const responsibilityText = resolveTalentRankResponsibility(name, rankItem);
            const responsibilities = profileResponsibility
                ? [profileResponsibility]
                : template?.responsibilities?.length
                ? template.responsibilities
                : (fallback?.responsibilities?.length ? fallback.responsibilities : [responsibilityText || '未注明']);
            const positionCategory = getClawPositionCategoryByTitle(name);
            return {
                type: rowType,
                name,
                responsibilities,
                tasks: [],
                key: `selected-zero-demand-${index}-${name}`,
                categoryL1: rankItem?.positionCategoryL1 || rankItem?.position_category_l1 || positionCategory.categoryL1,
                categoryL2: rankItem?.positionCategoryL2 || rankItem?.position_category_l2 || positionCategory.categoryL2,
                regionalDemandCount: 0,
                regionalDemandRank: null,
                demandSortCount: 0
            };
        });
}

function getJobGroupRows(rows: JobGroupRow[] = []): JobGroupDisplayRow[] {
    const topDemandRows = jobGroupProvinceRankRows.value
        .slice()
        .sort((a, b) => {
            const aCount = a.nationalCount ?? -1;
            const bCount = b.nationalCount ?? -1;
            if (aCount !== bCount) return bCount - aCount;
            const aRank = a.nationalRank ?? Number.MAX_SAFE_INTEGER;
            const bRank = b.nationalRank ?? Number.MAX_SAFE_INTEGER;
            return aRank - bRank;
        })
        .slice(0, TALENT_RANK_DISPLAY_LIMIT);
    const positiveRows = topDemandRows.map(buildJobGroupDisplayRowFromRank);
    if (!reportSelection.value.hasPositionFilter) return positiveRows;
    const positiveNames = positiveRows.map(row => row.name);
    const excluded = new Set(positiveNames.map(normalizeJobTitle));
    const zeroDemandRowsFromNational = (jobGroupRankData.value?.national || [])
        .filter(item => hasPositiveTalentRankMatch(item) && Number(item.count) > 0)
        .filter(item => {
            const title = item.title || item.positionProfile?.positionTitle || '';
            const normalized = normalizeJobTitle(title);
            if (!normalized || excluded.has(normalized)) return false;
            excluded.add(normalized);
            return true;
        })
        .map(buildZeroDemandJobGroupDisplayRowFromItem);
    const zeroDemandNames = zeroDemandRowsFromNational.map(row => row.name);
    return [
        ...positiveRows,
        ...zeroDemandRowsFromNational,
        ...selectedJobGroupFallbackRows([...positiveNames, ...zeroDemandNames])
    ].slice(0, TALENT_RANK_DISPLAY_LIMIT);
}

function getRegionalAllJobRows(): JobGroupDisplayRow[] {
    return regionalAllJobRankRows.value
        .slice()
        .sort((a, b) => {
            const aCount = a.nationalCount ?? -1;
            const bCount = b.nationalCount ?? -1;
            if (aCount !== bCount) return bCount - aCount;
            const aRank = a.nationalRank ?? Number.MAX_SAFE_INTEGER;
            const bRank = b.nationalRank ?? Number.MAX_SAFE_INTEGER;
            return aRank - bRank;
        })
        .slice(0, TALENT_RANK_DISPLAY_LIMIT)
        .map((rankRow, index) => {
            const template = getJobGroupTemplate(rankRow.title);
            const rowType = template?.type || inferJobGroupType(rankRow.title) || '未分类';
            const fallback = jobGroupFallbackByType[rowType];
            const profileResponsibility = profileDutyText(rankRow.positionProfile);
            const responsibilities = profileResponsibility
                ? [profileResponsibility]
                : template?.responsibilities?.length
                ? template.responsibilities
                : (fallback?.responsibilities?.length ? fallback.responsibilities : [rankRow.responsibility || '未注明']);
            return {
                type: rowType,
                name: rankRow.title,
                responsibilities,
                tasks: [],
                key: `regional-all-demand-${rankRow.key}`,
                categoryL1: rankRow.positionCategoryL1 || rankRow.position_category_l1 || '',
                categoryL2: rankRow.positionCategoryL2 || rankRow.position_category_l2 || '',
                regionalDemandCount: rankRow.nationalCount,
                regionalDemandRank: index + 1,
                demandSortCount: rankRow.nationalCount ?? 0
            };
        });
}

function normalizeRegionalJobDemandScopeRows(rows: unknown): RegionalJobDemandScopeRow[] {
    if (!Array.isArray(rows)) return [];
    return rows
        .map((row, index) => {
            const item = row as Record<string, unknown>;
            const label = String(item.label || item.city || item.province || item.name || '').trim();
            const count = Number(item.count ?? item.demandCount ?? item['需求人数'] ?? 0);
            if (!label || !Number.isFinite(count) || count <= 0) return null;
            const rawTopTitles = Array.isArray(item.topTitles) ? item.topTitles : [];
            const topTitles = rawTopTitles
                .map(titleItem => {
                    const titleRecord = titleItem as Record<string, unknown>;
                    const title = String(titleRecord.title || '').trim();
                    const titleCount = Number(titleRecord.count || 0);
                    return title && Number.isFinite(titleCount) && titleCount > 0 ? { title, count: titleCount } : null;
                })
                .filter(Boolean) as Array<{ title: string; count: number }>;
            return {
                rank: Number(item.rank || index + 1),
                label,
                city: String(item.city || '').trim() || undefined,
                province: String(item.province || '').trim() || undefined,
                count,
                demandCount: count,
                percent: Number(item.percent || 0),
                topTitles
            };
        })
        .filter(Boolean) as RegionalJobDemandScopeRow[];
}

function normalizeRegionalJobDemandScopeData(data: RegionalJobDemandScopeData): RegionalJobDemandScopeData {
    const rows = normalizeRegionalJobDemandScopeRows(data.rows || data.chartRows || []);
    return {
        ...data,
        rows,
        chartRows: rows,
        totalDemand: Number(data.totalDemand ?? data.total ?? rows.reduce((sum, row) => sum + row.count, 0)),
        total: Number(data.total ?? data.totalDemand ?? rows.reduce((sum, row) => sum + row.count, 0))
    };
}

const regionalJobDemandScopeRows = computed(() => {
    const rows = regionalJobDemandScopeData.value?.chartRows || regionalJobDemandScopeData.value?.rows || [];
    return normalizeRegionalJobDemandScopeRows(rows)
        .sort((a, b) => b.count - a.count);
});

const regionalJobDemandScopeMaxCount = computed(() => Math.max(...regionalJobDemandScopeRows.value.map(row => row.count), 1));

function regionalJobDemandScopeBarHeight(count: number) {
    return Math.max(4, Math.round(count * 100 / regionalJobDemandScopeMaxCount.value));
}

const regionalJobDemandScopeLabel = computed(() => {
    const scope = regionalJobDemandScopeData.value?.scope || {};
    if (scope.scopeType === 'region-province') return `${scope.region || reportSelection.value.regionArea || '所属大区'} · 省份对比`;
    return `${scope.province || reportSelection.value.province || '所选省份'} · 城市对比`;
});

const regionalJobDemandScopeChartTitle = computed(() => {
    const scope = regionalJobDemandScopeData.value?.scope || {};
    return scope.scopeType === 'region-province'
        ? `${scope.region || reportSelection.value.regionArea || '所属大区'}各省岗位需求量`
        : `${scope.province || reportSelection.value.province || '所选省份'}省内城市岗位需求量`;
});

const regionalJobDemandScopeAnalysis = computed(() => {
    const data = regionalJobDemandScopeData.value;
    const rows = regionalJobDemandScopeRows.value;
    if (!data || !rows.length) return '';
    const scope = data.scope || {};
    const major = scope.major || reportSelection.value.majorTitle || '所选专业';
    const total = Number(data.totalDemand || data.total || rows.reduce((sum, row) => sum + row.count, 0));
    const top = rows[0];
    const second = rows[1];
    const third = rows[2];
    const tailRows = rows.slice(3, 8);
    const topPercent = total ? (top.count * 100 / total).toFixed(2) : '0.00';
    const secondText = second ? `${second.label}（${second.count.toLocaleString('zh-CN')}人）` : '';
    const thirdText = third ? `${third.label}（${third.count.toLocaleString('zh-CN')}人）` : '';
    const tailText = tailRows.length
        ? `；${tailRows.map(row => `${row.label}（${row.count.toLocaleString('zh-CN')}人）`).join('、')}等地需求量相对较低，但体现出区域应用场景对低空技术人才的持续吸纳`
        : '';
    if (scope.scopeType === 'region-province') {
        const region = scope.region || reportSelection.value.regionArea || '所属大区';
        return `聚焦${region}范围内省份，${major}相关岗位需求呈现“区域核心省份牵引、多省分布”的格局。${region}低空相关岗位需求量共计${total.toLocaleString('zh-CN')}人，其中${top.label}需求量最高，达到${top.count.toLocaleString('zh-CN')}人，占区域${topPercent}%；${[secondText, thirdText].filter(Boolean).join('和')}位列其后${tailText}。整体来看，${region}${major}岗位分布呈现“核心省份引领、周边省份承接”的显著特征。`;
    }
    const province = scope.province || reportSelection.value.province || '所选省份';
    const cityPairText = [secondText, thirdText].filter(Boolean).join('和');
    return `聚焦于${province}内城市，${major}岗位需求呈现“一核主导、多点分布”的格局。${province}低空相关岗位需求量共计${total.toLocaleString('zh-CN')}人，其中${top.label}作为核心，需求量高达${top.count.toLocaleString('zh-CN')}人，占全省${topPercent}%；${cityPairText ? `${cityPairText}分别位列第二和第三` : '其他城市形成补充'}${tailText}。整体来看，${province}${major}岗位分布呈现“省会或核心城市引领、区域特色场景驱动”的显著特征。`;
});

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

const fallbackPositionTitleById: Record<number, string> = {
    44: '飞控算法工程师',
    45: '飞控系统工程师',
    46: '导航算法工程师',
    47: '组合导航工程师',
    143: '飞行控制律工程师',
    144: '制导控制算法工程师'
};

const clawPositionRows = ref<ClawPositionRow[]>([]);
const clawPositionsLoading = ref(false);

const clawPositionTitleById = computed(() => {
    const map = new Map<number, string>();
    clawPositionRows.value.forEach(row => {
        const id = Number(row.id || 0);
        const title = String(row.title || '').trim();
        if (id && title) map.set(id, title);
    });
    Object.entries(fallbackPositionTitleById).forEach(([id, title]) => {
        if (!map.has(Number(id))) map.set(Number(id), title);
    });
    return map;
});

function resolveSelectedPositionTitle(id: number) {
    return clawPositionTitleById.value.get(Number(id)) || `岗位ID ${id}`;
}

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

const selectedCapabilityJobNames = computed(() => {
    const explicitNames = reportSelection.value.positionLabels.length
        ? reportSelection.value.positionLabels
        : reportSelection.value.effectivePositionIds.map(resolveSelectedPositionTitle);
    const rankedNames = jobGroupProvinceRankRows.value.map(row => row.title).filter(Boolean);
    if (!reportSelection.value.hasPositionFilter) return [];
    return Array.from(new Set([...(explicitNames.length ? explicitNames : rankedNames)]))
        .filter(Boolean)
        .slice(0, TALENT_RANK_DISPLAY_LIMIT);
});
const useSelectedCapabilityJobs = computed(() => reportSelection.value.hasPositionFilter);

async function loadClawPositions() {
    if (clawPositionsLoading.value || clawPositionRows.value.length) return;
    clawPositionsLoading.value = true;
    try {
        const response = await fetch(`${getPolicyContentBaseUrl()}/api/claw/positions?t=${Date.now()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json() as { ok?: boolean; data?: { items?: ClawPositionRow[] } };
        clawPositionRows.value = Array.isArray(payload?.data?.items) ? payload.data.items : [];
    } catch {
        clawPositionRows.value = [];
    } finally {
        clawPositionsLoading.value = false;
    }
}

async function loadSelectedPositionProfiles() {
    const selectedIds = reportSelection.value.effectivePositionIds;
    const selectedTitles = reportSelection.value.positionLabels;
    if (!selectedIds.length && !selectedTitles.length) {
        selectedPositionProfiles.value = [];
        return;
    }
    try {
        const url = new URL(getRegionApiEndpoint('/api/position-capability-profiles'), window.location.origin);
        if (selectedIds.length) url.searchParams.set('position_ids', selectedIds.join(','));
        if (selectedTitles.length) {
            const titleText = selectedTitles.join('、');
            url.searchParams.set('position_titles', titleText);
            url.searchParams.set('job_titles', titleText);
            url.searchParams.set('jobs', titleText);
        }
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString(), { cache: 'no-store' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as { ok?: boolean; data?: { items?: PositionProfile[] } };
        const profiles = Array.isArray(payload?.data?.items)
            ? payload.data.items.filter((profile): profile is PositionProfile => Boolean(profile))
            : [];
        if (profiles.length) {
            selectedPositionProfiles.value = profiles;
            (window as unknown as { __talentPositionProfiles?: PositionProfile[] }).__talentPositionProfiles = profiles;
            await nextTick();
            refreshReportStreamDynamicContent();
        }
    } catch {
        if (!selectedPositionProfiles.value.length) selectedPositionProfiles.value = [];
    }
}

function getPositionProfileForName(name: string, options: { positionId?: number; index?: number } = {}): PositionProfile | undefined {
    const normalized = normalizeJobTitle(name);
    const selectedIndex = selectedCapabilityJobNames.value.findIndex(title => normalizeJobTitle(title) === normalized);
    const selectedIds = reportSelection.value.effectivePositionIds;
    const selectedProfiles = [
        ...arrayValue(selectedPositionProfiles.value),
        ...arrayValue(jobGroupRankData.value?.selectedPositionProfiles),
        ...arrayValue(talentRankData.value?.selectedPositionProfiles),
        ...arrayValue(regionalAllJobRankData.value?.selectedPositionProfiles)
    ];
    const requestedId = Number(options.positionId || 0)
        || (typeof options.index === 'number' ? Number(selectedIds[options.index] || 0) : 0);
    if (requestedId > 0) {
        const profileById = selectedProfiles.find(profile => Number(profile.positionId || 0) === requestedId);
        if (profileById) return profileById;
    }
    const exactProfile = selectedProfiles.find(profile => normalizeJobTitle(profile.positionTitle || '') === normalized);
    if (exactProfile) return exactProfile;
    const selectedProfile = selectedProfiles.find(profile => {
        const profileTitle = normalizeJobTitle(profile.positionTitle || '');
        const profileId = Number(profile.positionId || 0);
        const selectedTitle = profileId > 0 ? normalizeJobTitle(resolveSelectedPositionTitle(profileId)) : '';
        return profileTitle === normalized
            || (profileTitle && (normalized.includes(profileTitle) || profileTitle.includes(normalized)))
            || (selectedTitle && selectedTitle === normalized)
            || (selectedIndex >= 0 && selectedIds[selectedIndex] === profileId);
    });
    if (selectedProfile) return selectedProfile;
    if (requestedId > 0) {
        const profileById = selectedProfiles.find(profile => Number(profile.positionId || 0) === requestedId);
        if (profileById) return profileById;
    }
    const rows = [
        ...arrayValue(jobGroupProvinceRankRows.value),
        ...arrayValue(regionalAllJobRankRows.value),
        ...arrayValue(talentRankRows.value)
    ];
    const match = rows.find(row => {
        const rowTitle = normalizeJobTitle(row.title);
        const profileTitle = normalizeJobTitle(row.positionProfile?.positionTitle || '');
        return rowTitle === normalized
            || profileTitle === normalized
            || (rowTitle && (normalized.includes(rowTitle) || rowTitle.includes(normalized)))
            || (profileTitle && (normalized.includes(profileTitle) || profileTitle.includes(normalized)));
    });
    return match?.positionProfile;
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

function visibleReportParagraphs(paragraphs: string[]) {
    return paragraphs.filter(paragraph => paragraph !== placeholder);
}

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
    positionProfile?: PositionProfile;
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
function findJobCapabilityTemplate(name: string) {
    const normalized = normalizeJobTitle(name);
    const exact = jobCapabilityRows.find(row => normalizeJobTitle(row.name) === normalized);
    if (exact) return exact;
    const contains = jobCapabilityRows.find(row => {
        const rowName = normalizeJobTitle(row.name);
        return normalized.includes(rowName) || rowName.includes(normalized);
    });
    if (contains) return contains;
    const type = inferJobGroupType(name);
    return jobCapabilityRows.find(row => row.type === type) || jobCapabilityRows[0];
}
const jobCapabilityDisplayRows = computed(() => {
    const selectedNames = selectedCapabilityJobNames.value;
    if (useSelectedCapabilityJobs.value) {
        const rows = selectedNames.map((name, index) => {
            const profile = getPositionProfileForName(name, { index });
            const profileSkills = Array.from(new Set([
                ...(profile?.skillFlightPoints || []),
                ...(profile?.skillMaintenancePoints || []),
                ...(profile?.skillDataPoints || []),
                ...(profile?.skillApplicationPoints || []),
                ...(profile?.skillSoftPoints || [])
            ].filter(Boolean))).slice(0, 6);
            const profileQualities = Array.from(new Set([
                ...(profile?.qualitySafetyPoints || []),
                ...(profile?.qualityResponsibilityPoints || []),
                ...(profile?.qualityRigorPoints || []),
                ...(profile?.qualityResiliencePoints || []),
                ...(profile?.qualityTeamworkPoints || [])
            ].filter(Boolean))).slice(0, 5);
            return {
                type: profile?.positionType || '数据库未返回分类',
                name: profile?.positionTitle || name,
                knowledge: profile?.knowledgePoints || [],
                skills: profileSkills,
                qualities: profileQualities,
                certificates: profile?.certificateText || '',
                positionProfile: profile,
                key: `cap-selected-${index}-${name}`,
                editable: false,
                customId: undefined as number | undefined
            };
        });
        (window as unknown as { __talentCapabilityRows?: unknown[] }).__talentCapabilityRows = rows.map(row => ({
            name: row.name,
            profileTitle: row.positionProfile?.positionTitle || '',
            duty: row.positionProfile?.jobDutyShort || '',
            knowledgeCount: row.knowledge.length,
            skillCount: row.skills.length
        }));
        return rows;
    }
    const deleted = new Set(jobCapabilityDeletedBaseNames.value);
    const baseRows = jobCapabilityRows
        .filter(row => !deleted.has(row.name))
        .map(row => ({ ...row, key: `cap-base-${row.name}`, editable: false, customId: undefined as number | undefined }));
    const customRows = jobCapabilityCustomRows.value.map(row => {
        const template = findJobCapabilityTemplate(row.name);
        return {
            type: row.name ? (template?.type || '') : '',
            name: row.name,
            knowledge: template?.knowledge || [],
            skills: template?.skills || [],
            qualities: template?.qualities || [],
            certificates: template?.certificates || '',
            positionProfile: undefined,
            key: `cap-custom-${row.id}`,
            editable: true,
            customId: row.id
        };
    });
    return [...baseRows, ...customRows];
});

function normalizeCapabilityText(text: string) {
    return stripCapabilitySourceLabel(text)
        .replace(/\.{3,}|…+/g, '')
        .replace(/^[0-9一二三四五六七八九十]+[.、．]\s*/u, '')
        .replace(/\s+/g, ' ')
        .trim();
}

function cleanCapabilitySentence(text: string) {
    return normalizeCapabilityText(text)
        .replace(/[。；;，,]\s*$/u, '')
        .trim();
}

function compactCapabilityPoint(text: string) {
    return cleanCapabilitySentence(text);
}

function compactCapabilityList(items: string[], limit = 6) {
    return items
        .map(item => compactCapabilityPoint(item))
        .filter(Boolean)
        .slice(0, limit);
}

function splitCapabilityText(text: string, limit = 6) {
    return String(text || '')
        .split(/[。；;]/u)
        .map(item => compactCapabilityPoint(item))
        .filter(Boolean)
        .slice(0, limit);
}

function splitCertificateRequirements(text: string) {
    const clean = normalizeCapabilityText(text)
        .replace(/【[^】]+】/g, '')
        .replace(/\s+/g, ' ')
        .trim();
    if (!clean) return [];
    return clean
        .split(/[。；;]/u)
        .map(item => item.trim())
        .filter(Boolean)
        .map(item => compactCapabilityPoint(item))
        .filter(item => !/^PDF\s*未/u.test(item))
        .slice(0, 4);
}

function appendCapabilityPeriod(text: string) {
    const clean = cleanCapabilitySentence(text);
    return clean ? `${clean}。` : '';
}

function summarizeCapabilityPoints(
    items: string[],
    fallback: string,
    options: number | { maxItems?: number; maxChars?: number } = 2
) {
    const maxItems = typeof options === 'number' ? options : options.maxItems ?? 2;
    const maxChars = typeof options === 'number' ? Infinity : options.maxChars ?? Infinity;
    const cleanItems = Array.from(new Set(items
        .map(item => cleanCapabilitySentence(item))
        .filter(Boolean)
    ));
    const selected: string[] = [];
    for (const item of cleanItems) {
        if (selected.length >= maxItems) break;
        const nextText = [...selected, item].join('；');
        if (selected.length && sentenceLength(nextText) > maxChars) continue;
        selected.push(item);
    }
    return selected.length ? selected.join('；') : fallback;
}

function sentenceLength(text: string) {
    return text.replace(/[，。；：、,.!?！？;:\s]/g, '').length;
}

function buildCapabilityClause(label: string, items: string[], fallback: string, maxItems = 2) {
    const summary = summarizeCapabilityPoints(items, fallback, maxItems);
    return `${label}方面，${summary.replace(/[。；;]$/u, '')}。`;
}

function joinCapabilitySentences(sentences: string[], minLength = 180, maxLength = 260) {
    const selected: string[] = [];
    for (const sentence of sentences) {
        const clean = appendCapabilityPeriod(sentence);
        if (!clean) continue;
        const nextText = [...selected, clean].join('');
        if (selected.length && sentenceLength(nextText) > maxLength) continue;
        selected.push(clean);
        if (sentenceLength(selected.join('')) >= minLength) break;
    }
    return selected.join('').replace(/\.{3,}|…+/g, '');
}

function buildCapabilityCertificateText(certificates: string, maxItems = 1, maxChars = 82) {
    const certItems = splitCertificateRequirements(certificates);
    if (!certItems.length) return '';
    const certText = summarizeCapabilityPoints(certItems, '', { maxItems, maxChars });
    if (!certText) return '';
    const prefix = /^(无强制|未提出|不要求)/u.test(certText) ? '证书方面，' : '证书方面，通常要求';
    return `${prefix}${certText}。`;
}

function capabilityTypeDescription(type: string) {
    if (type.includes('研发')) return '支撑低空装备研发、系统设计与技术迭代的核心岗位';
    if (type.includes('技术支持') || type.includes('销售')) return '连接产品方案、客户场景与项目交付的复合型岗位';
    if (type.includes('行业应用')) return '面向具体行业场景开展无人机应用服务与成果交付的实践型岗位';
    if (type.includes('装调') || type.includes('检修')) return '保障无人机装配调试、检测维修与设备可靠运行的技术型岗位';
    if (type.includes('飞行')) return '承担飞行操控、现场作业与安全管理任务的关键岗位';
    return '服务低空经济岗位群建设与人才培养的复合型岗位';
}

function buildCapabilityPositionDescription(row: {
    type: string;
    name: string;
    knowledge: string[];
    skills: string[];
    qualities: string[];
    certificates: string;
    positionProfile?: PositionProfile;
}, index?: number) {
    const profile = row.positionProfile || getPositionProfileForName(row.name, { index });
    const dutyShort = resolveDatabaseJobDutyForName(row.name, { index, profile });
    const escapedName = row.name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const dutySentence = dutyShort
        ? `${row.name}主要${dutyShort.replace(new RegExp(`^${escapedName}`), '')}`
        : `${row.name}是${capabilityTypeDescription(row.type)}`;
    const fallbackKnowledge = '低空经济、无人机系统组成、岗位业务流程及相关安全法规';
    const fallbackSkill = '岗位任务执行、设备操作调试、数据处理、现场沟通和应急处置';
    const fallbackQuality = '安全意识、责任心、严谨作风、沟通协作能力和持续学习能力';
    const variants = [
        { knowledge: 2, skill: 2, quality: 2, cert: 2, support: true },
        { knowledge: 2, skill: 2, quality: 1, cert: 1, support: false },
        { knowledge: 1, skill: 2, quality: 1, cert: 1, support: false },
        { knowledge: 1, skill: 1, quality: 1, cert: 1, support: false },
        { knowledge: 1, skill: 1, quality: 1, cert: 0, support: false }
    ];
    const descriptions = variants.map(variant => {
        const knowledgeText = summarizeCapabilityPoints(row.knowledge, fallbackKnowledge, { maxItems: variant.knowledge, maxChars: 86 });
        const skillText = summarizeCapabilityPoints(row.skills, fallbackSkill, { maxItems: variant.skill, maxChars: 96 });
        const qualityText = summarizeCapabilityPoints(row.qualities, fallbackQuality, { maxItems: variant.quality, maxChars: 72 });
        const certSentence = variant.cert ? buildCapabilityCertificateText(row.certificates, variant.cert) : '';
        const supportSentence = variant.support ? `该岗位是${row.type || '低空产业'}人才体系中的重要支撑。` : '';
        return [
            appendCapabilityPeriod(dutySentence),
            `从业者需掌握${knowledgeText}等知识，具备${skillText}等技能；同时应具备${qualityText}等职业素养。`,
            certSentence,
            supportSentence
        ].filter(Boolean).join('').replace(/\.{3,}|…+/g, '');
    });
    return descriptions.find(text => sentenceLength(text) <= 260 && sentenceLength(text) >= 180)
        || descriptions.find(text => sentenceLength(text) <= 260)
        || descriptions[descriptions.length - 1];
}

const jobCapabilityRequirementSections = computed(() => {
    if (!useSelectedCapabilityJobs.value) return [];
    return jobCapabilityDisplayRows.value
        .filter(row => row.name)
        .map((row, index) => {
            const knowledgeItems = compactCapabilityList(row.knowledge);
            const skillItems = compactCapabilityList(row.skills);
            const qualityItems = compactCapabilityList(row.qualities);
            const certificateItems = splitCertificateRequirements(row.certificates);
            const dutyText = resolveDatabaseJobDutyForName(row.name, { index, profile: row.positionProfile });
            return {
                key: `capability-requirement-${index}-${row.name}`,
                name: row.name,
                description: buildCapabilityPositionDescription(row, index),
                groups: [
                    {
                        key: 'responsibility',
                        label: '岗位职责',
                        items: [dutyText || '结合岗位方向，承担任务执行、现场协同、过程记录、问题反馈和成果交付等工作。']
                    },
                    {
                        key: 'knowledge',
                        label: '知识要求',
                        items: knowledgeItems.length ? knowledgeItems : ['掌握低空经济、无人机系统组成、岗位业务流程及相关安全法规等基础知识。']
                    },
                    {
                        key: 'skill',
                        label: '技能要求',
                        items: skillItems.length ? skillItems : ['具备岗位任务执行、设备操作调试、数据处理、现场沟通和应急处置等综合技能。']
                    },
                    {
                        key: 'quality',
                        label: '素养要求',
                        items: qualityItems.length ? qualityItems : ['具备安全意识、责任心、严谨作风、沟通协作能力和持续学习能力。']
                    },
                    {
                        key: 'certificate',
                        label: '证书要求',
                        items: certificateItems.length ? certificateItems : ['结合岗位方向，优先具备CAAC无人机操控员执照、行业培训认证或相关职业技能等级证书。']
                    }
                ]
            };
        });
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
function findJobSkillTemplate(name: string) {
    const normalized = normalizeJobTitle(name);
    const exact = jobSkillRows.find(row => normalizeJobTitle(row.name) === normalized);
    if (exact) return exact;
    const contains = jobSkillRows.find(row => {
        const rowName = normalizeJobTitle(row.name);
        return normalized.includes(rowName) || rowName.includes(normalized);
    });
    if (contains) return contains;
    const type = inferJobGroupType(name);
    const capabilityTemplate = jobCapabilityRows.find(row => row.type === type);
    return jobSkillRows.find(row => normalizeJobTitle(row.name) === normalizeJobTitle(capabilityTemplate?.name || ''))
        || jobSkillRows[0];
}
const jobSkillDisplayRows = computed(() => {
    const selectedNames = selectedCapabilityJobNames.value;
    if (useSelectedCapabilityJobs.value) {
        return selectedNames.map((name, index) => {
            const profile = getPositionProfileForName(name, { index });
            return {
                name: profile?.positionTitle || name,
                flightSkills: profile?.skillFlightPoints || [],
                maintainSkills: profile?.skillMaintenancePoints || [],
                dataSkills: profile?.skillDataPoints || [],
                industrySkills: profile?.skillApplicationPoints || [],
                softSkills: profile?.skillSoftPoints || [],
                key: `skill-selected-${index}-${name}`,
                editable: false,
                customId: undefined as number | undefined
            };
        });
    }
    const deleted = new Set(jobSkillDeletedBaseNames.value);
    const baseRows = jobSkillRows
        .filter(row => !deleted.has(row.name))
        .map(row => ({ ...row, key: `skill-base-${row.name}`, editable: false, customId: undefined as number | undefined }));
    const customRows = jobSkillCustomRows.value.map(row => {
        const template = findJobSkillTemplate(row.name);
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
function findJobQualityTemplate(name: string) {
    const normalized = normalizeJobTitle(name);
    const exact = jobQualityRows.find(row => normalizeJobTitle(row.name) === normalized);
    if (exact) return exact;
    const contains = jobQualityRows.find(row => {
        const rowName = normalizeJobTitle(row.name);
        return normalized.includes(rowName) || rowName.includes(normalized);
    });
    if (contains) return contains;
    const type = inferJobGroupType(name);
    const capabilityTemplate = jobCapabilityRows.find(row => row.type === type);
    return jobQualityRows.find(row => normalizeJobTitle(row.name) === normalizeJobTitle(capabilityTemplate?.name || ''))
        || jobQualityRows[0];
}
const jobQualityDisplayRows = computed(() => {
    const selectedNames = selectedCapabilityJobNames.value;
    if (useSelectedCapabilityJobs.value) {
        return selectedNames.map((name, index) => {
            const profile = getPositionProfileForName(name, { index });
            return {
                name: profile?.positionTitle || name,
                safety: profile?.qualitySafetyPoints || [],
                responsibility: profile?.qualityResponsibilityPoints || [],
                rigor: profile?.qualityRigorPoints || [],
                resilience: profile?.qualityResiliencePoints || [],
                teamwork: profile?.qualityTeamworkPoints || [],
                key: `quality-selected-${index}-${name}`,
                editable: false,
                customId: undefined as number | undefined
            };
        });
    }
    const deleted = new Set(jobQualityDeletedBaseNames.value);
    const baseRows = jobQualityRows
        .filter(row => !deleted.has(row.name))
        .map(row => ({ ...row, key: `quality-base-${row.name}`, editable: false, customId: undefined as number | undefined }));
    const customRows = jobQualityCustomRows.value.map(row => {
        const template = findJobQualityTemplate(row.name);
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

const DIFY_SECTION_IDS: ReadonlyArray<string> = [];

const PROVINCIAL_SECTION_ANALYSIS_ITEMS = [
    { section: 1, id: 'direction-segmentation' },
    { section: 2, id: 'course-extension' },
    { section: 3, id: 'practice-gap' },
    { section: 4, id: 'school-enterprise-cooperation' },
    { section: 5, id: 'certificate-system' },
    { section: 6, id: 'teacher-team' }
] as const;
const CONCLUSION_ANALYSIS_ITEMS = [
    { section: 101, id: 'conclusion-regional-layout' },
    { section: 102, id: 'conclusion-job-demand' },
    { section: 103, id: 'conclusion-education-experience' },
    { section: 104, id: 'conclusion-capability' }
] as const;
const PROVINCIAL_SECTION_ANALYSIS_CONCURRENCY = 1;
const PROVINCIAL_SECTION_NEUTRAL_TITLES: Record<string, string> = {
    'direction-segmentation': '1. 专业方向',
    'course-extension': '2. 课程体系',
    'practice-gap': '3. 实践教学',
    'school-enterprise-cooperation': '4. 校企合作',
    'certificate-system': '5. 证书体系',
    'teacher-team': '6. 师资队伍',
    'conclusion-regional-layout': '1. 低空经济产业空间布局呈现',
    'conclusion-job-demand': '2. 岗位需求呈现',
    'conclusion-education-experience': '3. 学历与经验要求呈现',
    'conclusion-capability': '4. 岗位能力要求呈现'
};
const PROVINCIAL_SECTION_NUMBERS = Object.fromEntries(
    [...PROVINCIAL_SECTION_ANALYSIS_ITEMS, ...CONCLUSION_ANALYSIS_ITEMS].map(({ section, id }) => [id, section > 100 ? section - 100 : section])
) as Record<string, number>;

const applicationFieldStates = ref<Record<string, ApplicationFieldState>>({
    ...Object.fromEntries(APPLICATION_FIELDS.map(field => [field.id, { html: '', loading: false, error: '' }])),
    ...Object.fromEntries(DIFY_SECTION_IDS.map(id => [id, { html: '', loading: false, error: '' }])),
    ...Object.fromEntries(PROVINCIAL_SECTION_ANALYSIS_ITEMS.map(({ id }) => [id, { html: '', loading: false, error: '' }])),
    ...Object.fromEntries(CONCLUSION_ANALYSIS_ITEMS.map(({ id }) => [id, { html: '', loading: false, error: '' }]))
});
const provincialSectionHeadings = ref<Record<string, string>>({});
const provincialSectionAnalysisLastKey = ref('');
const conclusionAnalysisLastKey = ref('');
const provincialSectionAnalysisLoading = computed(() =>
    PROVINCIAL_SECTION_ANALYSIS_ITEMS.some(({ id }) => applicationFieldStates.value[id]?.loading)
);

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
    const normalizedText = text.replace(
        /\[(!\[[^\]]*\]\([^)]+\))\]\((?:https?:\/\/117\.33\.247\.196:5300\/files\/[^)\s]+|https?:\/\/127\.0\.0\.1:8765\/api\/dify\/image\/[^)\s]+)(?:\s+"[^"]*")?\)/g,
        '$1'
    );
    const images: string[] = [];
    let working = normalizedText.replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)/g, (_match, alt: string, url: string, title: string | undefined) => {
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

function normalizeProvincialSectionHeading(id: string, heading: string) {
    const text = heading.trim();
    if (!text) return '';
    const sectionNumber = PROVINCIAL_SECTION_NUMBERS[id];
    if (!sectionNumber) return text;
    return /^\d+[.、]\s*/.test(text) ? text : `${sectionNumber}. ${text}`;
}

function cachedSectionAnalysisUrl(section: number | string) {
    const url = new URL(getRegionApiEndpoint('/api/section-analysis'), window.location.origin);
    url.searchParams.set('section', String(section));
    return url.toString();
}

function applyCachedSectionAnalysis(id: string, payload: { ok?: boolean; data?: { content?: string; heading?: string }; error?: string } | null | undefined) {
    if (!payload?.ok || !payload.data?.content) return false;
    const heading = normalizeProvincialSectionHeading(id, payload.data.heading || '');
    if (heading) {
        provincialSectionHeadings.value = {
            ...provincialSectionHeadings.value,
            [id]: heading
        };
    }
    markDifySuccess(id, payload.data.content);
    return true;
}

async function readCachedSectionAnalysis(section: number | string, id: string) {
    const cached = await readReportTaskCachedResponseAsync(routeReportTask.value, cachedSectionAnalysisUrl(section)) as { ok?: boolean; data?: { content?: string; heading?: string }; error?: string } | null;
    return applyCachedSectionAnalysis(id, cached);
}

function writeCachedSectionAnalysis(section: number | string, id: string, payload: { ok?: boolean; data?: { content?: string; heading?: string }; error?: string }) {
    if (!routeReportTask.value || !payload?.ok || !payload.data?.content) return;
    cacheReportTaskResponse(routeReportTask.value, {
        key: `section-analysis-${section}`,
        label: PROVINCIAL_SECTION_NEUTRAL_TITLES[id] || `章节分析${section}`,
        url: cachedSectionAnalysisUrl(section),
        data: payload
    });
}

function resolveProvincialSectionTitle(id: string, fallbackTitle: string) {
    const fallback = PROVINCIAL_SECTION_NEUTRAL_TITLES[id];
    if (!fallback) return fallbackTitle;
    return provincialSectionHeadings.value[id] || fallback;
}

function resolveReportTopicTitle(topic: ReportNode) {
    return resolveProvincialSectionTitle(topic.id, topic.title);
}

function stripTopLevelNumber(title: string) {
    return title.replace(/^[一二三四五六七八九十]+、\s*/u, '');
}

function topLevelNumberLabel(index: number) {
    return ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十'][index] || String(index + 1);
}

function renumberTopLevelSections(nodes: ReportNode[]): ReportNode[] {
    return nodes.map((node, index) => ({
        ...node,
        title: `${topLevelNumberLabel(index)}、${stripTopLevelNumber(node.title)}`
    }));
}

function filterSchoolMajorConstruction(nodes: ReportNode[]) {
    if (shouldShowSchoolMajorConstruction.value) return nodes;
    return nodes.filter(node => node.id !== 'school-major-construction');
}

const defaultCountermeasureSuggestionChildren: ReportNode[] = [
    {
        id: 'suggestion-positioning',
        title: '1. 专业定位与培养目标调整',
        level: 3,
        paragraphs: [
            '一是明确“应用型技能人才”培养定位。鉴于低空产业岗位以大专和本科学历为主体，且以实操型岗位需求最为迫切，建议将专业人才培养目标定位为面向飞行作业、培训服务、设备维护等一线岗位的高素质技术技能人才，同时兼顾向技术研发方向发展的潜力通道。二是差异化定位各办学层次培养目标。高职院校应重点强化实操技能培养，开设专升本定向班为学生打通学历提升通道；本科院校侧重技术研发与项目管理能力培养，形成错位发展格局。三是适应区域产业特色调整专业方向。结合各地低空经济产业布局，在低空类专业下设置差异化培养方向，如面向测绘遥感产业集聚区聚焦无人机测绘与智慧城市应用方向，面向农业大区聚焦农林植保方向，面向能源富集区聚焦工业巡检方向，实现“一校一特”的专业发展格局。'
        ],
        children: []
    },
    {
        id: 'suggestion-curriculum',
        title: '2. 课程体系与教学内容改革',
        level: 3,
        paragraphs: [
            '一是构建“基础技能+专项能力+综合实践”阶梯式课程体系。第一学年夯实飞行操控、航空理论、维修维护等基本功；第二学年按区域需求与岗位方向分流培养，开设测绘遥感、农业植保、应急救援、航拍影视等特色模块；第三学年聚焦综合实践与岗位对接，引入企业真实项目进行综合实训。二是打造以无人机飞行为核心的技术技能集群课程。系统设计飞行操作、技术支持、数据采集三大关键技术模块，增设性能测试、方案设计、智能巡检等进阶课程，形成从基础操作到高端应用的递进式课程体系。三是强化工具应用与资质认证融合。将民航局CAAC执照、AOPA证书等纳入教学计划，同步开设编程语言、测量设备使用、数据分析软件等专项工具课程，确保学生具备多工具协同应用能力。四是增设特色课程模块。聚焦数字化维修、新能源动力、人工智能等前沿技术方向，纳入无人机教员及技术服务岗位的能力培养体系。'
        ],
        children: []
    },
    {
        id: 'suggestion-practice',
        title: '3. 实践教学体系与条件建设',
        level: 3,
        paragraphs: [
            '一是建设多功能实训基地。按照“校内实训+企业实习+社会服务”三位一体思路，建设飞行操控实训场、智能检测实训室、模拟教学实训中心等校内实践场所，满足基础技能训练需求。二是增设面向区域特色产业的实训项目。结合地方低空经济特色，建设农业植保实训基地、能源设施巡检模拟平台、测绘遥感数据处理中心等专业化实训场所，将地方产业需求转化为教学内容。三是引入企业真实案例开展项目化教学。与无人机企业合作开发基于工作过程的实训项目，将设备组装调试、故障排查、飞行服务等真实工作任务引入课堂，提升学生解决实际问题的能力。四是建立校外实习基地网络。与无人机培训机构、农业服务公司、测绘单位等建立稳定的校外实习基地，确保学生能够积累真实岗位经验，满足用人单位对经验年限的要求。'
        ],
        children: []
    },
    {
        id: 'suggestion-cooperation-faculty',
        title: '4. 校企合作与师资队伍建设',
        level: 3,
        paragraphs: [
            '一是联合龙头企业共建产业学院。与低空经济领域领军企业建立战略合作关系，共同制定人才培养方案、开发模块化课程、建设实训基地，实现人才培养与产业需求精准对接。二是开展订单培养与定向输送。针对无人机教员、农业植保飞手、低空销售工程师等紧缺岗位，与企业签订订单培养协议，按照企业岗位标准定制化培养人才，打通就业直通渠道。三是建设“双师型”教师队伍。定期选派专业教师赴企业挂职锻炼，参与实际项目运营与技术研发，提升教师的行业实践经验与工程应用能力。四是引入行业专家担任兼职教师。聘请无人机企业技术骨干、资深教员、行业培训师等担任兼职教师，承担实践教学与技能指导任务，将行业最新技术与标准带入课堂。'
        ],
        children: []
    },
    {
        id: 'suggestion-quality',
        title: '5. 教学质量评价与持续改进',
        level: 3,
        paragraphs: [
            '一是建立岗位能力导向的评价体系。以行业岗位能力标准为依据，将飞行操作考核、项目实践评价、职业资格取证等纳入学生学业评价体系，推行“以证代考、以赛促学”的多元评价方式。二是建立毕业生跟踪反馈机制。定期开展毕业生就业质量调查与用人单位满意度调研，收集岗位能力需求变化信息，据此动态调整培养方案与课程内容。三是引入第三方评价机构。委托行业组织或专业评价机构对专业办学质量进行独立评估，确保评价结果的客观性与公信力。四是建立教学诊改常态化机制。围绕课程实施、实践教学、师资水平等维度建立教学质量监测指标体系，定期开展诊断与改进，形成“监测-反馈-改进”的闭环管理机制。'
        ],
        children: []
    },
    {
        id: 'suggestion-certificate-training',
        title: '6. 职业资格证书教育与培训',
        level: 3,
        paragraphs: [
            '一是将职业资格证书纳入必修环节。将民航局CAAC民用无人驾驶航空器操控员执照、AOPA驾驶员合格证等行业核心证书纳入人才培养方案，设定为毕业必备条件，实现“课证融通”。二是开设多层次证书培训课程。针对不同岗位需求，开设植保、测绘、巡检、应急等专项作业证书培训课程，以及职业技能等级证书、航空安全培训证书等附加资质培训，满足学生多元化发展需求。三是建设校内考证培训点。积极争取成为民航局认可的无人机驾驶员培训机构与考试点，在校内即可完成培训与考核，降低学生取证成本，提高考证通过率。四是建立证书与学分互认机制。对学生在校期间取得的各类职业资格证书、技能等级证书予以学分认定，鼓励学生在完成学业的同时获取多类资质，增强就业竞争力。五是面向社会开展证书培训服务。依托专业资源面向退役军人、转岗人员、社会学员等开展无人机驾驶员培训与证书考核服务，扩大学校行业影响力，服务区域低空经济人才储备需求。'
        ],
        children: []
    }
];

const bachelorCountermeasureSuggestionChildren: ReportNode[] = [
    {
        id: 'suggestion-positioning',
        title: '1. 专业定位与培养目标调整',
        level: 3,
        paragraphs: [
            '一是明确“高层次复合型人才”培养定位。低空经济是典型的跨学科领域，亟须培养复合型拔尖创新人才。二是差异化定位各专业方向培养目标。低空技术与工程专业应侧重低空飞行器总体设计、智能管控系统开发等技术研发能力培养；低空安全管理专业应侧重低空空域安全管理、低空风险预警防范、违规飞行器反制查处等管理执法能力培养；低空经济与管理专业应侧重低空产业规划、低空物流运营、城市空中交通服务、低空文旅等经济管理能力培养，形成各有侧重、相互支撑的专业集群。三是适应区域产业特色调整培养方向。结合各地低空经济产业布局，在低空类专业下设置差异化培养方向，如面向低空制造产业集聚区聚焦飞行器设计与系统集成方向，面向低空运营示范区聚焦城市空中交通与运营管理方向，面向农业大区聚焦精准农业航空与低空遥感监测方向，实现“一校一特”的专业发展格局。'
        ],
        children: []
    },
    {
        id: 'suggestion-curriculum',
        title: '2. 课程体系与教学内容改革',
        level: 3,
        paragraphs: [
            '一是构建“学科基础+专业核心+交叉融合”阶梯式课程体系。第一学年夯实数学、物理、机械、计算机、电类、力学、控制等公共基础与学科基础；第二学年聚焦专业核心课程，低空技术与工程方向开设低空飞行器总体设计、飞行控制系统、通信与导航、感知与嵌入式等核心课程，低空安全管理方向开设低空安全管理概论、法律法规、无人机侦测/反制技术等核心课程，低空经济与管理方向开设低空经济概论、运输经济学、管理学、低空物流管理等核心课程；第三、四学年聚焦交叉融合与综合实践，开设人工智能及其航空应用、城市空中交通管理、低空数据分析与应用等跨学科课程。二是强化科研训练与创新能力培养。鼓励学生参与低空飞行器设计、智能管控系统开发等科研项目，培养解决复杂工程问题的能力。'
        ],
        children: []
    },
    {
        id: 'suggestion-practice',
        title: '3. 实践教学体系与条件建设',
        level: 3,
        paragraphs: [
            '一是建设多层次实验实践平台。建设低空飞行器设计实验室、飞行控制与仿真实验室、通信导航实验室、无人机侦测/反制实验室等校内实践场所，满足基础与专业实验需求。二是建设产教融合综合实践基地。与低空经济领域龙头企业联合建设产教融合实训基地，将行业技术标准、真实产业项目融入实践教学全过程。三是引入企业真实项目开展项目化教学。与无人机研发企业、低空运营公司等合作开发基于工程实际的项目化课程，将飞行器设计、系统集成、适航测试、运营管理等真实工作任务引入课堂，提升学生解决实际工程问题的能力。四是建立校外实习与联合培养基地网络。与通用航空企业、无人机运营公司、低空物流企业、地方公安机关等单位建立稳定的校外实习基地，确保学生能够积累真实岗位经验。'
        ],
        children: []
    },
    {
        id: 'suggestion-cooperation-faculty',
        title: '4. 校企合作与师资队伍建设',
        level: 3,
        paragraphs: [
            '一是联合龙头企业共建产业学院。与低空经济领域领军企业建立战略合作关系，共同制定人才培养方案、开发模块化课程、建设实训基地，实现人才培养与产业需求精准对接。二是开展联合培养与定向输送。针对紧缺岗位，与企业签订联合培养协议，按照企业岗位标准定制化培养人才，打通就业直通渠道。三是建设高水平教师队伍。定期选派专业教师赴企业挂职锻炼，参与实际项目运营与技术研发，同时引进具有博士学位和科研背景的高层次人才，提升教师的行业实践经验与工程应用能力。'
        ],
        children: []
    },
    {
        id: 'suggestion-quality',
        title: '5. 教学质量评价与持续改进',
        level: 3,
        paragraphs: [
            '一是建立能力导向的多元评价体系。以行业岗位能力标准为依据，将课程考核、项目实践评价、科研训练评估等纳入学生学业评价体系。二是建立毕业生跟踪反馈与行业需求监测机制。定期开展毕业生就业质量调查与用人单位满意度调研，跟踪低空经济产业发展动态与岗位能力需求变化，动态调整培养方案与课程内容。三是引入第三方评价与专业认证。委托行业组织或专业评价机构对专业办学质量进行独立评估；积极参与工程教育专业认证，确保人才培养质量达到行业标准。四是建立教学质量持续改进机制。围绕课程实施、实践教学、师资水平、科研训练等维度建立教学质量监测指标体系，定期开展诊断与改进。'
        ],
        children: []
    },
    {
        id: 'suggestion-certificate-training',
        title: '6. 学历教育与职业资格衔接',
        level: 3,
        paragraphs: [
            '一是鼓励学生考取职业资格证书。包括民航局CAAC民用无人驾驶航空器操控员执照、AOPA驾驶员合格证等行业核心证书。二是建设校内考证培训点。积极争取成为民航局认可的无人机驾驶员培训机构与考试点，在校内即可完成培训与考核，降低学生取证成本，提高考证通过率。三是建立证书与学分互认机制。对学生在校期间取得的各类职业资格证书、技能等级证书予以学分认定，鼓励学生在完成学业的同时获取多类资质，增强就业竞争力。五是面向社会开展培训服务。依托专业资源面向低空经济领域从业人员开展无人机系统设计、适航审定、安全管理、运营管理等专题培训，扩大学校行业影响力。'
        ],
        children: []
    }
];

const secondaryVocationalCountermeasureSuggestionChildren: ReportNode[] = [
    {
        id: 'suggestion-positioning',
        title: '1. 专业定位与培养目标调整',
        level: 3,
        paragraphs: [
            '一是明确“一线技能型人才”培养定位。建议将专业人才培养目标定位为面向无人机驾驶、无人机组装调试、无人机维护维修等一线岗位的技能型人才。二是夯实“宽基础、强技能”的培养规格。中职阶段应坚持基础性与技能性并重，重点培养学生的飞行操控能力、装配调试能力和基础维护能力，同时注重文化基础与职业素养培养。三是适应区域产业特色调整培养方向。结合地方低空经济产业布局，在无人机操控与维护专业下设置差异化培养方向，如面向农业大区聚焦农业植保飞手方向，面向文旅资源富集区聚焦航拍航测方向，面向制造业集聚区聚焦无人机组装与调试方向，实现“一校一特”的专业发展格局。'
        ],
        children: []
    },
    {
        id: 'suggestion-curriculum',
        title: '2. 课程体系与教学内容改革',
        level: 3,
        paragraphs: [
            '一是构建“公共基础+专业基础+专业核心+综合实训”四阶课程体系。第一学年开设公共基础课程与机械制图、电工电子技术等专业基础课程；第二学年聚焦专业核心课程，开设无人机结构与系统、无人机飞行原理、无人机模拟飞行、无人机操控技术、无人机组装与调试等核心课程；第三学年聚焦综合实训与岗位对接，开展真实工作任务实训。二是打造技术技能课程集群。系统设计无人机驾驶、无人机装调、无人机维护三大核心技能模块，形成从基础操作到专项技能的递进式课程体系。三是强化工具应用与安全意识培养。将无人机法律法规、航空安全等纳入教学计划，同步开设测量设备使用、数据处理软件等专项工具课程。四是增设特色课程模块。聚焦农业植保、航拍航测、应急救援等典型应用场景，开设面向区域特色产业需求的专项技能课程。'
        ],
        children: []
    },
    {
        id: 'suggestion-practice',
        title: '3. 实践教学体系与条件建设',
        level: 3,
        paragraphs: [
            '一是建设“理实一体”实训场所。建设无人机模拟飞行实训室、飞行操控实训场、组装调试实训室、维护维修实训室等校内实践场所，满足基础技能训练需求。二是建设面向区域特色产业的实训基地。结合地方低空经济特色，建设农业植保实训基地、航拍航测实训平台等专业化实训场所，将地方产业需求转化为教学内容。三是引入企业真实案例开展项目化教学。与无人机企业合作开发基于工作过程的实训项目，将无人机组装调试、飞行操控、维护维修等真实工作任务引入课堂。四是建立校外实习基地网络。与无人机培训机构、农业服务公司、航拍公司等建立稳定的校外实习基地，确保学生能够积累真实岗位经验。'
        ],
        children: []
    },
    {
        id: 'suggestion-cooperation-faculty',
        title: '4. 校企合作与师资队伍建设',
        level: 3,
        paragraphs: [
            '一是联合本地企业共建实习就业平台。与低空经济领域企业建立合作关系，共同制定人才培养方案、开发实训课程，实现人才培养与岗位需求无缝对接。二是开展订单培养与定向输送。针对无人机驾驶员、装调检修工等紧缺岗位，与企业签订订单培养协议，按照企业岗位标准定制化培养人才。三是建设“双师型”教师队伍。定期选派专业教师赴企业实践锻炼，提升教师的行业实践经验与操作技能水平。四是引入行业技术骨干担任兼职教师。聘请无人机企业技术骨干、资深飞手、行业培训师等担任兼职教师，承担实践教学与技能指导任务。'
        ],
        children: []
    },
    {
        id: 'suggestion-quality',
        title: '5. 教学质量评价与持续改进',
        level: 3,
        paragraphs: [
            '一是建立岗位技能导向的评价体系。以行业岗位技能标准为依据，将飞行操控考核、组装调试评价、维护维修实操等纳入学生学业评价体系，推行“以证代考、以赛促学”的多元评价方式。二是建立毕业生跟踪反馈机制。定期开展毕业生就业质量调查与用人单位满意度调研，动态调整培养方案与课程内容。三是建立教学质量诊改常态化机制。围绕课程实施、实践教学、师资水平等维度建立教学质量监测指标体系，定期开展诊断与改进。'
        ],
        children: []
    },
    {
        id: 'suggestion-certificate-training',
        title: '6. 职业资格证书教育与升学通道',
        level: 3,
        paragraphs: [
            '一是将职业资格证书纳入必修环节。将民航局CAAC民用无人驾驶航空器操控员执照等行业核心证书纳入人才培养方案，鼓励学生取证。二是建设校内考证培训点。积极争取成为民航局认可的无人机驾驶员培训机构与考试点，在校内即可完成培训与考核。三是建立证书与学分互认机制。对学生在校期间取得的各类职业资格证书、技能等级证书予以学分认定，鼓励学生在完成学业的同时获取多类资质。四是畅通升学通道。支持中职学校与高职院校联办“3+2”五年制大专，鼓励有条件的学校开设中高职贯通培养班，为学生打通学历提升通道。五是面向社会开展技能培训服务。依托专业资源面向退役军人、农村转移劳动力、社会学员等开展无人机驾驶员培训，扩大学校行业影响力，服务区域低空经济人才储备需求。'
        ],
        children: []
    }
];

function cloneReportNodes(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => ({
        ...node,
        paragraphs: Array.isArray(node.paragraphs) ? [...node.paragraphs] : node.paragraphs,
        children: Array.isArray(node.children) ? cloneReportNodes(node.children) : []
    }));
}

function reportNodeChildren(node: ReportNode): ReportNode[] {
    return Array.isArray(node.children) ? node.children : [];
}

function arrayValue<T>(value: T[] | null | undefined): T[] {
    return Array.isArray(value) ? value : [];
}

function countermeasureSuggestionChildrenByLevel(): ReportNode[] {
    const level = normalizeSchoolLevelLabel(reportSelection.value.gradeLabel || '');
    if (level === '本科') return cloneReportNodes(bachelorCountermeasureSuggestionChildren);
    if (level === '中职') return cloneReportNodes(secondaryVocationalCountermeasureSuggestionChildren);
    return cloneReportNodes(defaultCountermeasureSuggestionChildren);
}

function createConclusionSuggestionsSection(): ReportNode {
    return {
        id: 'conclusion-suggestions',
        title: '调研结论与对策建议',
        level: 1,
        children: [
            {
                id: 'survey-conclusion',
                title: '（一）调研结论',
                level: 2,
                paragraphs: [],
                children: [
                    { id: 'conclusion-regional-layout', title: '1.低空经济产业空间布局呈现', level: 3, paragraphs: [], children: [] },
                    { id: 'conclusion-job-demand', title: '2.岗位需求呈现', level: 3, paragraphs: [], children: [] },
                    { id: 'conclusion-education-experience', title: '3.学历与经验要求呈现', level: 3, paragraphs: [], children: [] },
                    { id: 'conclusion-capability', title: '4.岗位能力要求呈现', level: 3, paragraphs: [], children: [] }
                ]
            },
            {
                id: 'countermeasure-suggestions',
                title: '（二）对策建议',
                level: 2,
                paragraphs: [],
                children: countermeasureSuggestionChildrenByLevel()
            }
        ]
    };
}

function ensureConclusionSuggestionsSection(nodes: ReportNode[]) {
    const sections = nodes.filter(node => node.id !== 'conclusion-suggestions');
    return [...sections, createConclusionSuggestionsSection()];
}

function resetProvincialSectionAnalyses() {
    provincialSectionAnalysisLastKey.value = '';
    provincialSectionHeadings.value = {};
    applicationFieldStates.value = {
        ...applicationFieldStates.value,
        ...Object.fromEntries(PROVINCIAL_SECTION_ANALYSIS_ITEMS.map(({ id }) => [id, { html: '', loading: false, error: '' }]))
    };
}

function resetConclusionAnalyses() {
    conclusionAnalysisLastKey.value = '';
    applicationFieldStates.value = {
        ...applicationFieldStates.value,
        ...Object.fromEntries(CONCLUSION_ANALYSIS_ITEMS.map(({ id }) => [id, { html: '', loading: false, error: '' }]))
    };
    const nextHeadings = { ...provincialSectionHeadings.value };
    CONCLUSION_ANALYSIS_ITEMS.forEach(({ id }) => {
        delete nextHeadings[id];
    });
    provincialSectionHeadings.value = nextHeadings;
}

async function loadProvincialSectionAnalyses() {
    if (!shouldShowSchoolMajorConstruction.value) {
        resetProvincialSectionAnalyses();
        return;
    }
    const selection = reportSelection.value;
    const province = selection.province || selectedRegionalMajorProvince.value || selectedRegionalMajorAnalysisProvince.value || '全国';
    const major = selection.majorTitle || directionSegmentationMajorOption.value?.title || '全专业';
    const requestKey = `${province}::${major}`;
    const allReady = PROVINCIAL_SECTION_ANALYSIS_ITEMS.every(({ id }) => applicationFieldStates.value[id]?.html);
    if (provincialSectionAnalysisLastKey.value === requestKey && allReady) return;
    provincialSectionAnalysisLastKey.value = requestKey;
    const pendingItems = [];
    for (const item of PROVINCIAL_SECTION_ANALYSIS_ITEMS) {
        if (!await readCachedSectionAnalysis(item.section, item.id)) pendingItems.push(item);
    }
    if (isReportTaskView.value && pendingItems.length) {
        pendingItems.forEach(({ id }) => markDifyError(id, '当前报告快照中缺少该段内容，请返回列表页修复或重新生成。'));
        return;
    }
    pendingItems.forEach(({ id }) => markDifyLoading(id));
    if (!pendingItems.length) return;

    const tasks = pendingItems.map(({ section, id }) => async () => {
        try {
            const response = await fetch(getRegionApiEndpoint('/api/section-analysis'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json; charset=utf-8' },
                body: JSON.stringify({ section, province, major, selection: reportSelection.value, selectionContext: reportSelectionContext.value })
            });
            const payload = (await response.json()) as {
                ok?: boolean;
                data?: { content?: string; heading?: string };
                error?: string;
            };
            if (!response.ok || !payload.ok || !payload.data?.content) {
                throw new Error(payload.error || `HTTP ${response.status}`);
            }
            writeCachedSectionAnalysis(section, id, payload);
            applyCachedSectionAnalysis(id, payload);
        } catch (error) {
            markDifyError(id, error instanceof Error ? error.message : '未知错误');
        }
    });
    await runWithConcurrency(tasks, PROVINCIAL_SECTION_ANALYSIS_CONCURRENCY);
}

async function loadConclusionAnalyses() {
    const selection = reportSelection.value;
    const major = selection.majorTitle || '全专业';
    const requestKey = JSON.stringify({
        region: selection.regionArea || '',
        province: selection.province || '',
        city: selection.city || '',
        district: selection.district || '',
        major,
        positionIds: selection.effectivePositionIds.join(','),
        positionTitles: selection.positionLabel || ''
    });
    const allReady = CONCLUSION_ANALYSIS_ITEMS.every(({ id }) => applicationFieldStates.value[id]?.html);
    if (conclusionAnalysisLastKey.value === requestKey && allReady) return;
    conclusionAnalysisLastKey.value = requestKey;
    const pendingItems = [];
    for (const item of CONCLUSION_ANALYSIS_ITEMS) {
        if (!await readCachedSectionAnalysis(item.section, item.id)) pendingItems.push(item);
    }
    if (isReportTaskView.value && pendingItems.length) {
        pendingItems.forEach(({ id }) => markDifyError(id, '当前报告快照中缺少该段内容，请返回列表页修复或重新生成。'));
        return;
    }
    pendingItems.forEach(({ id }) => markDifyLoading(id));
    if (!pendingItems.length) return;
    const tasks = pendingItems.map(({ section, id }) => async () => {
        try {
            const response = await fetch(getRegionApiEndpoint('/api/section-analysis'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json; charset=utf-8' },
                body: JSON.stringify({
                    section,
                    province: selection.province,
                    major,
                    selection,
                    selectionContext: reportSelectionContext.value,
                    position_ids: selection.effectivePositionIds.join(','),
                    position_l1_ids: selection.positionL1Ids.join(','),
                    position_l2_ids: selection.positionL2Ids.join(','),
                    position_l3_ids: selection.positionL3Ids.join(','),
                    position_titles: selection.positionLabel || ''
                })
            });
            const payload = (await response.json()) as {
                ok?: boolean;
                data?: { content?: string; heading?: string };
                error?: string;
            };
            if (!response.ok || !payload.ok || !payload.data?.content) {
                throw new Error(payload.error || `HTTP ${response.status}`);
            }
            writeCachedSectionAnalysis(section, id, payload);
            applyCachedSectionAnalysis(id, payload);
        } catch (error) {
            markDifyError(id, error instanceof Error ? error.message : '未知错误');
        }
    });
    await runWithConcurrency(tasks, 1);
}

async function loadAllDifyContent(): Promise<void> {
    APPLICATION_FIELDS.forEach(({ id }) => markDifyLoading(id));
    DIFY_SECTION_IDS.forEach(id => markDifyLoading(id));

    const fieldTasks = APPLICATION_FIELDS.map(({ id, label }) => async () => {
        try {
            const resp = await fetch(withReportSelectionContext(getDifyApplicationFieldEndpoint(label, true)));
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
            const resp = await fetch(withReportSelectionContext(getDifySectionEndpoint(id, true)));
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
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applyApplicationFields(rawChildren) : [];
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
    if (livePolicyLoading.value) return [];
    if (liveMacroParagraphs.value.length) return liveMacroParagraphs.value;
    if (generatedMacroBackgroundParagraphs.length) return generatedMacroBackgroundParagraphs;
    return [];
});

function formatPolicyMajorName(majorTitle?: string | null): string {
    const normalized = String(majorTitle || '').trim();
    if (!normalized) return '无人机应用技术专业';
    return /专业$/.test(normalized) ? normalized : `${normalized}专业`;
}

const bachelorEducationPolicyRows = [
    {
        publish_time: '2026年4月',
        department: '教育部',
        title: '《普通高等学校本科专业目录（2026年）》',
        focus_content: '新增38种普通高校本科专业，新设“低空经济与管理”“低空安全管理”2个低空经济相关专业。'
    },
    {
        publish_time: '2026年3月',
        department: '国务院',
        title: '《中华人民共和国国民经济和社会发展第十五个五年规划纲要》',
        focus_content: '提到“推动高等教育提质扩容”。建设200所左右高水平应用型本科高校、在有条件的高校建设若干优质特色学科专业。'
    },
    {
        publish_time: '2025年6月',
        department: '国务院学位委员会',
        title: '《关于做好低空技术与工程交叉学科学位授权点超常布局试点工作的通知》',
        focus_content: '面向低空经济战略领域，打破三年一轮学位授权审核限制，支持清华大学、北京航空航天大学等高校设置“低空技术与工程”目录外一级学科，支持南京航空航天大学等高校设置相应二级学科。'
    },
    {
        publish_time: '2025年3月',
        department: '教育部',
        title: '《普通高等学校本科专业目录（2025年）》',
        focus_content: '增列29种经济社会发展急需的本科专业，面向低空经济快速发展需要，突破集中申报限制，指导北京航空航天大学等6所高校增设“低空技术与工程”专业。'
    },
    {
        publish_time: '2025年1月',
        department: '中共中央、国务院',
        title: '《教育强国建设规划纲要（2024—2035年）》',
        focus_content: '实施一流学科培优行动，推动学科融合发展，超常布局急需学科专业，加强基础学科、新兴学科、交叉学科建设。'
    }
];

const vocationalEducationPolicyRows = [
    {
        publish_time: '2026年3月',
        department: '国务院',
        title: '《中华人民共和国国民经济和社会发展第十五个五年规划纲要》',
        focus_content: '提到“提升职业学校办学能力”。聚焦集成电路、人工智能、低空经济等重点产业和现代服务业，建设200个产教融合实训基地。'
    },
    {
        publish_time: '2026年2月',
        department: '教育部',
        title: '《关于深化职业教育教学关键要素改革的意见》',
        focus_content: '系统推进专业、课程、教材、教师、实习实训等教学关键要素联动改革；到2027年建成职业教育先进标准体系。'
    },
    {
        publish_time: '2025年12月',
        department: '教育部',
        title: '《2025年职业教育专业目录增补清单》',
        focus_content: '新增低空飞行器装备技术、低空安全与技术、低空智联网技术、低空物流技术与运营等7个低空经济领域新专业。'
    },
    {
        publish_time: '2025年2月',
        department: '教育部',
        title: '《职业教育专业教学标准》',
        focus_content: '新修（制）订无人机应用技术、无人机测绘技术、无人机操控与维护、无人机系统应用技术等专业教学标准。'
    },
    {
        publish_time: '2025年1月',
        department: '教育部、财政部',
        title: '《关于实施中国特色高水平高职学校和专业建设计划（2025—2029年）的通知》',
        focus_content: '确立“办学能力高水平，产教融合高质量”的核心导向；第二期“双高计划”正式启动。'
    },
    {
        publish_time: '2025年1月',
        department: '中共中央、国务院',
        title: '《教育强国建设规划纲要（2024—2035年）》',
        focus_content: '明确加快建设现代职业教育体系，培养大国工匠、能工巧匠、高技能人才；塑造多元办学、产教融合新形态，以职普融通拓宽学生成长成才通道，提升职业学校关键办学能力，优化技能人才成长政策环境；建设学习型社会，以教育数字化开辟发展新赛道、塑造发展新优势；提升终身学习公共服务水平。'
    }
];

const macroBackgroundPolicyTables = computed(() => {
    const selectedMajor = formatPolicyMajorName(reportSelection.value.majorTitle);
    const isBachelorLevel = reportSelection.value.gradeLabel === '本科';
    const educationPolicyIntro = isBachelorLevel
        ? `高等教育是低空经济领域高层次复合型人才培养的核心阵地。教育部紧密对接国家低空经济发展战略，通过超常布局急需学科专业、持续优化本科专业目录等举措，系统推进低空相关学科专业建设与人才培养体系建设。为${selectedMajor}人才供需分析与培养定位提供了重要的政策支撑，是本调研在教育维度上的核心依据。`
        : `职业教育是低空经济领域技术技能人才培养的主渠道。教育部紧密对接产业需求，持续推进低空相关专业布局与人才培养体系建设。为${selectedMajor}人才供需分析与培养定位提供了重要的政策支撑，是本调研在教育维度上的核心依据。`;
    return [
        {
            title: '低空经济重点政策一览表',
            intro: `近年来，国家层面密集出台了一系列推动低空经济发展的政策文件。从飞行管理条例法规到产业发展规划、统计分类标准，政策框架日趋完善，低空经济的战略地位持续提升，为${selectedMajor}人才需求的增长奠定了坚实的政策基础，也是本调研开展的重要宏观背景。`,
            rows: [
                {
                    publish_time: '2026年3月',
                    department: '国务院',
                    title: '《中华人民共和国国民经济和社会发展第十五个五年规划纲要》',
                    focus_content: '将低空经济定位为战略性新兴产业、新兴支柱产业，围绕“健康有序发展”提出了战略定位、空域管理、适航审定、安全保障、产业创新、基础设施、场景拓展、法规标准核心要求。'
                },
                {
                    publish_time: '2026年3月',
                    department: '国务院',
                    title: '《政府工作报告》',
                    focus_content: '提出“打造集成电路、航空航天、生物医药、低空经济等新兴支柱产业”。'
                },
                {
                    publish_time: '2026年2月',
                    department: '市场监管总局等十部门',
                    title: '《低空经济标准体系建设指南（2025年版）》',
                    focus_content: '重点围绕低空航空器、低空基础设施、低空空中交通管理、安全监管和应用场景五大核心领域；到2027年标准体系基本建立，到2030年领域标准超过300项。'
                },
                {
                    publish_time: '2026年2月',
                    department: '国家发展改革委、金融监管总局、中国民航局',
                    title: '《关于推动低空保险高质量发展的实施意见》',
                    focus_content: '到2027年无人驾驶航空器责任保险强制投保制度初步建立；到2030年低空保险政策框架基本形成。'
                },
                {
                    publish_time: '2026年2月',
                    department: '工业和信息化部等五部门',
                    title: '《关于加强信息通信业能力建设 支撑低空基础设施发展的实施意见》',
                    focus_content: '提出按需推进低空场景通信网络覆盖等四方面重点任务；到2027年全国低空公共航路地面移动通信网络覆盖率不低于90%。'
                },
                {
                    publish_time: '2025年12月',
                    department: '全国人大常委会',
                    title: '新修订《中华人民共和国民用航空法》',
                    focus_content: '2025年12月27日修订通过，自2026年7月1日起施行。增加无人驾驶航空器适航审定内容；明确划分空域应兼顾低空经济发展需要。'
                },
                {
                    publish_time: '2025年12月',
                    department: '国家发展改革委',
                    title: '《低空经济及其核心产业统计分类（试行）》',
                    focus_content: '明确低空经济概念和范畴，明晰产业边界；包含低空制造业、低空运营业、低空基建与信息服务业、低空配套业4个大类。'
                },
                {
                    publish_time: '2025年3月',
                    department: '国务院',
                    title: '《政府工作报告》',
                    focus_content: '明确提出“推动商业航天、低空经济等新兴产业安全健康发展”。'
                }
            ]
        },
        {
            title: '教育重点政策一览表',
            intro: educationPolicyIntro,
            rows: isBachelorLevel ? bachelorEducationPolicyRows : vocationalEducationPolicyRows
        }
    ];
});

const selectedReportRegionLabel = computed(() => {
    const s = reportSelection.value;
    const normalizedCity = s.city && s.province && s.city !== s.province && `${s.city}市` !== s.province ? s.city : '';
    const parts = [s.province, normalizedCity, s.district].filter((item, index, arr) => item && arr.indexOf(item) === index);
    return parts.length ? parts.join('') : (s.regionArea || '所选区域');
});

const regionalBackgroundProvinceLabel = computed(() => {
    const s = reportSelection.value;
    return s.province || s.regionArea || '所选区域';
});

const regionalPolicyBackgroundParagraphs = computed(() => {
    const content = regionalPolicyBackground.value.trim();
    if (content) return [content];
    return [];
});

const regionalPolicyBackgroundParagraphList = computed(() =>
    regionalPolicyBackground.value
        .split(/\n{1,}/u)
        .map(paragraph => paragraph.trim())
        .filter(Boolean)
);

const regionalPolicyBackgroundEmptyText = computed(() => {
    return '';
});

function applyMacroBackground(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applyMacroBackground(rawChildren) : [];
        if (node.id !== 'macro-background') return { ...node, children };

        return {
            ...node,
            paragraphs: macroBackgroundParagraphs.value,
            policyTables: macroBackgroundPolicyTables.value,
            children
        };
    });
}

function applyRegionalPolicyBackground(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applyRegionalPolicyBackground(rawChildren) : [];
        if (node.id !== 'regional-background') return { ...node, children };
        return {
            ...node,
            title: '2.区域背景',
            paragraphs: regionalPolicyBackgroundParagraphs.value,
            children
        };
    });
}

const surveyPurposeDisplayParagraphs = computed(() => {
    if (surveyPurposeLoading.value || surveyPurposeError.value) return [];
    const s = reportSelection.value;
    const region = selectedReportRegionLabel.value !== '所选区域' ? selectedReportRegionLabel.value : (s.regionLabel || '所选区域');
    const grade = s.gradeLabel || '相关层次';
    const major = s.majorTitle || '相关专业';
    return [
        `本次调研的核心目的在于，立足全国低空产业快速发展的宏观背景，系统摸清${region}低空产业链相关企业的用人需求总量、紧缺岗位结构以及人才能力要求，同时全面了解省内${grade}院校${major}的布局设置、课程体系与实训条件、就业去向等人才供给现状。从而摸清行业现状、精准定位岗位需求、科学构建人才培养方案，为专业增设、人才培养方案调整等提供客观、量化的数据支撑和决策参考。`
    ];
});

function applySurveyPurpose(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applySurveyPurpose(rawChildren) : [];
        if (node.id !== 'survey-purpose') return { ...node, children };

        return {
            ...node,
            paragraphs: surveyPurposeDisplayParagraphs.value,
            children
        };
    });
}

const surveyObjectEnterpriseParagraphs = computed(() => {
    const region = selectedReportRegionLabel.value !== '所选区域' ? selectedReportRegionLabel.value : (reportSelection.value.regionLabel || '所选区域');
    return [
        `本次调研对象面向${region}低空产业链相关主体，重点覆盖从事无人机研发制造、核心零部件配套、装配测试、飞行服务、巡检测绘、农业植保、应急救援、数据处理、低空运营和职业培训等业务的企业。同时，调研纳入互联网招聘平台公开岗位信息，综合观察无人机飞行操控、装调检修、装配测试、数据处理、场景应用、运营服务等岗位的人才需求结构、区域分布和能力标准。`
    ];
});

const surveyObjectSchoolParagraphs = computed(() => {
    const s = reportSelection.value;
    const province = s.province || '所选省份';
    const grade = s.gradeLabel || '相关层次';
    const major = s.majorTitle || '相关专业';
    return [
        `院校调研对象主要为${province}范围内开设${major}的${grade}院校。调研重点关注不同院校在${major}的课程设置、实训条件、毕业生就业方向等方面的基本情况和建设成果，并为后续院校定位专业差异化发展方向，优化课程体系和实训条件提供依据。`
    ];
});

const shouldShowUavApplicationSurveyObjects = computed(() => {
    const majorId = Number(reportSelection.value.majorId) || 0;
    if (majorId > 0) return majorId === 1;
    const code = String(reportSelection.value.majorCode || '').trim();
    if (code) return code === '460609';
    const title = String(reportSelection.value.majorTitle || '').trim();
    return title === '无人机应用技术';
});

function applySurveyObject(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        let children = rawChildren.length ? applySurveyObject(rawChildren) : [];
        if (node.id === 'survey-object' && !shouldShowUavApplicationSurveyObjects.value) {
            children = children.filter(child => !['object-enterprise', 'object-school'].includes(child.id));
            return {
                ...node,
                paragraphs: surveyObjectEnterpriseParagraphs.value,
                children
            };
        }
        if (node.id === 'object-enterprise') {
            return {
                ...node,
                paragraphs: surveyObjectEnterpriseParagraphs.value,
                children
            };
        }
        if (node.id === 'object-school') {
            return {
                ...node,
                paragraphs: surveyObjectSchoolParagraphs.value,
                children
            };
        }
        return { ...node, children };
    });
}

const selectedRegionEnterpriseRecordText = computed(() => {
    const count = Number(sampleDistributionData.value?.total) || 0;
    return count > 0 ? `${count.toLocaleString('zh-CN')} 条` : '暂未返回';
});

const selectedRegionJobRecordText = computed(() => {
    const sampleScope = sampleDistributionData.value?.scope;
    const scopedJobCount = Number(sampleScope?.jobCount ?? sampleScope?.postCount ?? sampleScope?.positionCount) || 0;
    const mapJobCount = Number(talentDemandMapData.value?.total) || 0;
    const count = scopedJobCount || mapJobCount;
    return count > 0 ? `${count.toLocaleString('zh-CN')} 条` : '暂未返回';
});

const sampleEnterpriseParagraphs = computed(() => {
    return [];
});

function applySampleInfo(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applySampleInfo(rawChildren) : [];
        if (node.id !== 'sample-info') return { ...node, children };
        return {
            ...node,
            paragraphs: [],
            children
        };
    });
}

function applyJobGroupTable(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applyJobGroupTable(rawChildren) : [];
        if (node.id !== 'job-group') return { ...node, children };

        return {
            ...node,
            jobGroupRows: jobGroupTableRows,
            children
        };
    });
}

function applyCapabilityRequirementTopics(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applyCapabilityRequirementTopics(rawChildren) : [];
        if (node.id !== 'capability-quality') return { ...node, children };
        return {
            ...node,
            paragraphs: [],
            children: jobCapabilityRequirementSections.value.map((section, index) => ({
                id: `capability-requirement-${index + 1}`,
                title: `${index + 1}.${section.name}`,
                level: 3,
                paragraphs: [],
                capabilityRequirement: section,
                capabilityTableNumber: 13 + index,
                children: []
            }))
        };
    });
}

function applySchoolMajorMapTopic(nodes: ReportNode[]): ReportNode[] {
    return nodes.map(node => {
        const rawChildren = reportNodeChildren(node);
        const children = rawChildren.length ? applySchoolMajorMapTopic(rawChildren) : [];
        if (node.id !== 'national-level') return { ...node, children };
        if (children.some(child => isNationalSchoolMajorMapTopic(child))) return { ...node, paragraphs: [], children };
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
                        paragraphs: regionalPolicyBackgroundParagraphs.value,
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
                        paragraphs: shouldShowUavApplicationSurveyObjects.value ? [] : surveyObjectEnterpriseParagraphs.value,
                        children: shouldShowUavApplicationSurveyObjects.value ? [
                            {
                                id: 'object-enterprise',
                                title: '（1）面向行业企业',
                                level: 4,
                                paragraphs: surveyObjectEnterpriseParagraphs.value,
                                children: []
                            },
                            {
                                id: 'object-school',
                                title: '（2）面向院校',
                                level: 4,
                                paragraphs: surveyObjectSchoolParagraphs.value,
                                children: []
                            }
                        ] : []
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
                                    '通过系统查阅国家及各省市低空经济、通用航空、无人机产业发展规划和职业教育相关政策文件，结合行业协会报告、企业公开资料、岗位职业标准、院校人才培养方案及专业建设资料，梳理无人机产业发展趋势、产业链关键环节、典型岗位类别和岗位能力要求。重点分析无人机飞行操控、装调检修、装配测试、数据处理、行业应用服务等岗位的知识技能结构，以及本科、高职、中职院校在专业设置、课程体系、实训条件和人才培养定位方面的现状，为后续问卷设计、访谈提纲制定和人才需求指标体系构建提供基础依据。'
                                ],
                                children: []
                            },
                            {
                                id: 'data-analysis',
                                title: '（2）大数据分析',
                                level: 4,
                                paragraphs: [
                                    '通过互联网大数据调研方式，进行数据对比与趋势研判，为院校优化专业课程结构、配置实训资源和制定校企协同培养策略提供量化支撑。',
                                    `其中，企业数据以锐思数据库低空经济企业数据为基础，围绕${reportSelection.value.majorTitle || '（老师选定的专业）'}服务面向，对企业名称、经营范围、产业链位置、注册区域、经营状态等字段进行筛选、清洗和归类。`,
                                    '岗位需求数据主要来源于互联网招聘信息采集与清洗结果，覆盖BOSS直聘、智联招聘、拉勾招聘等平台公开发布的无人机相关岗位信息，并围绕岗位名称、招聘地区、薪酬区间、学历要求、经验要求、技能关键词、证书要求和企业类型等字段进行结构化整理。',
                                    '院校专业数据主要来自教育部、各省级教育主管部门、阳光高考平台、职业教育专业目录、院校官网及招生信息公开渠道，用于识别全国不同层次院校低空相关专业开设情况。同时引用中国知网、国务院、教育部、工业和信息化部、人力资源和社会保障部、民航局、各级政府门户网站等权威资料，对政策环境、产业发展趋势、职业教育改革方向、岗位需求结构、能力要求和薪酬水平等内容进行交叉验证，以保证调研结论具有可追溯性和可靠性。'
                                ],
                                children: []
                            }
                        ]
                    },
                    {
                        id: 'sample-info',
                        title: '3.样本情况',
                        level: 3,
                        paragraphs: [],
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
                paragraphs: [],
                children: [
                    { id: 'industry-scale', title: '1.产业规模', level: 3, paragraphs: industryScaleParagraphs, children: [] },
                    {
                        id: 'technology-evolution',
                        title: '2.技术演进',
                        level: 3,
                        paragraphs: [],
                        children: [
                            {
                                id: 'technology-evolution-intelligent-autonomous',
                                title: '（1）智能化与自主化水平持续提升',
                                level: 4,
                                paragraphs: [
                                    '无人机系统正加速从“人在回路”的遥控飞行向“全自主决策”的智能飞行跨越。这一转变的核心在于，人工智能不再仅是辅助功能，而是逐步成为飞行控制与任务执行的大脑。通过嵌入轻量化边缘AI芯片和大模型压缩技术，无人机已能在本地完成复杂环境的三维重建、动态目标识别和航线实时重规划。例如，在电力巡检场景中，基于视觉Transformer架构的算法可实现对销钉级缺陷的自动识别，并自主调整拍摄角度和飞行轨迹。多传感器融合也迈向更深层次，4D毫米波雷达、高光谱成像与惯性导航系统在时间和空间维度上进行硬同步，使得无人机在无GPS信号的隧道、密集林区或城市峡谷中依然能保持厘米级定位。此外，蜂群协同作业技术日趋成熟，基于分布式态势感知和去中心化决策协议，数十架无人机可像鸟群一样自主避让、动态分工，完成大范围应急搜救或农业植保任务，极大提升了复杂场景下的作业效率和容错能力。'
                                ],
                                children: []
                            },
                            {
                                id: 'technology-evolution-endurance-payload',
                                title: '（2）续航动力与载荷能力不断优化',
                                level: 4,
                                paragraphs: [
                                    '续航焦虑和载荷限制曾是制约无人机应用深化的两大瓶颈，如今正被多种颠覆性动力技术打破。高能量密度固态电池已从实验室走向小批量装机，其能量密度突破500Wh/kg，将多旋翼机型的有效滞空时间从30分钟级别大幅提升至1.5小时以上。同时，氢燃料电池动力系统在工业级无人机上日趋普及，特别是金属储氢与空冷电堆技术的轻量化，使得单架次续航可达数小时甚至跨昼夜飞行，在长距离油气管道巡检和紧急物流中展现出不可替代的优势。混合动力方面，油电增程式系统和涡电混合动力推进，使垂直起降固定翼无人机兼具悬停能力与超长航程，能够执行跨海岛、高原等特殊地带的投送任务。动力与载荷的协同进化，让无人机轻松承载合成孔径雷达、多拼相机、激光雷达等重型复杂设备，推动了从“能飞多远”向“能带多重、能做多复杂的事”的深层变革，同时也对模块化载荷快拆结构、智能重心调节和全生命周期动力健康管理提出了更高标准。'
                                ],
                                children: []
                            },
                            {
                                id: 'technology-evolution-networking',
                                title: '（3）通信协同与低空智联网加快发展',
                                level: 4,
                                paragraphs: [
                                    '低空规模化飞行的前提是构建起空地一体的数字神经网络，这便是低空智联网。如今，5G-A技术带来的通感一体化基站，让通信网络不仅能传输数据，还能像雷达一样精确探测和跟踪低空飞行目标，实现对“黑飞”的主动发现和航迹补盲。北斗星基增强与地基增强系统，结合PPP-RTK技术，为无人机提供瞬时厘米级绝对定位，使精准降落和高精度航线共享成为现实。边缘计算节点被部署在机场、楼顶和通信铁塔上，构成低空信息高速的“服务区”，分担端侧的算力压力，实现超低时延的远程操控和实时三维地图下发。在此网络支撑下，无人机系统正从单机独立作业模式转向平台化、网络化协同。跨区域飞行时，统一的身份识别码和跨运营商的漫游切换协议，确保控制权无缝交接和数据回传不中断，使得大规模、多任务的城际物流网络和城市空中交通管理体系具备了坚实的连接底座。'
                                ],
                                children: []
                            },
                            {
                                id: 'technology-evolution-material-reliability',
                                title: '（4）材料轻量化与装备可靠性同步提升',
                                level: 4,
                                paragraphs: [
                                    '无人机机体与结构的进化，是材料科学与先进制造工艺深度耦合的结果。新一代航空级热塑性碳纤维复合材料大面积应用，不仅将结构重量降低30%以上，还带来了可回收重塑和快速焊接修复的环保与便利性。拓扑优化和3D打印一体成型技术，能够制造出仿生骨骼般的异形复杂结构件，在满足极限受力要求的同时，大幅减少连接件和潜在故障点。模块化、开架式设计理念渗透进机翼、动力舱和任务载荷的每个环节，实现了“即插即用”和“按需组合”，显著降低后勤保障压力。面对高温、高湿、盐雾、强风、砂尘等严苛作业环境，无人机在研制过程中就嵌入了环境适应性设计，从航电系统的冗余热备份到电机和电调的主动散热与防水密封，再到仿生疏水涂层防除冰，全面提升了装备在“边缘地带”的可靠性。全生命周期的数字化管理也随之兴起，通过数字孪生模型，可预判结构疲劳和组件剩余寿命，推动维护模式从“定时翻修”向“视情维护”转变。'
                                ],
                                children: []
                            },
                            {
                                id: 'technology-evolution-safety-supervision',
                                title: '（5）安全监管与运行保障技术持续完善',
                                level: 4,
                                paragraphs: [
                                    '当低空逐步成为繁忙的经济活动空间，安全监管体系必须从人工审批过渡到数字治理。电子围栏技术已从简单的静态地理封锁，演进为动态、三维、分时段的数字栅格，能根据实时空域流量和天气风险，向即将闯入的无人机自动发送禁入或绕行指令。远程识别与广播式自动相关监视成为每架合规无人机的标配，如同空中的“电子车牌”，使飞行状态对监管平台完全透明。监管平台本身则进化为集时空大数据、AI风险预测与多方协同处置于一体的“低空大脑”，可在飞行计划阶段就进行冲突预调和风险评分，飞行中基于传感器融合数据实现全区域态势感知，飞行后通过黑匣子数据与区块链存证实现不可篡改的事后追溯和责任认定。数字化监管不仅降低人为疏漏，还为常态化、高密度的城市末端物流配送、空中出租车起降调度等场景，提供了实时响应、动态调配和安全兜底的技术基石。'
                                ],
                                children: []
                            },
                            {
                                id: 'technology-evolution-summary',
                                title: '总体来看',
                                level: 4,
                                paragraphs: [
                                    '低空经济与无人机技术的演进，已不再表现为单一维度的性能指标提升，而是形成了一个“智能装备是终端触手、低空智联网是神经中枢、先进动力材料是骨骼肌体、数字安全监管是免疫系统”的有机整体。这一立体化、全链条的技术协同升级，正深刻重构相关岗位的能力模型。未来人才不再只需要会“飞”或会“修”，更需掌握AI辅助决策系统调试、多源传感器数据融合分析、低空通信网络优化、氢电等新动力系统维护、模块化载荷快速重构以及数字化监管平台操作等综合能力。技术与人的双向进化，将最终决定低空经济从产业爆发期迈向成熟运营期的速度与质量。'
                                ],
                                children: []
                            }
                        ]
                    },
                    {
                        id: 'industry-chain-analysis',
                        title: '3.产业链分析',
                        level: 3,
                        paragraphs: [
                            '从产业链环节来看，无人机产业链上游为无人机设计研发及关键原材料的生产，其中关键原材料包括金属材料和复合材料两大类。中游无人机整机制造包括飞行系统、地面系统、任务载荷系统三个方面，是无人机制造的核心部分，其中飞行系统包含动力系统、导航系统、飞控系统、通信系统和机体制造等，是无人机完成起飞、空中飞行、执行任务和返场回收等整个飞行过程的核心系统。下游应用场景主要包括军用侦察、军用攻击、航空拍摄、灯光表演、农林植保、灾难救援、物流运输、电力巡检等领域。'
                        ],
                        children: []
                    },
                    {
                        id: 'key-enterprise-analysis',
                        title: '4.重点企业分析',
                        level: 3,
                        paragraphs: [placeholder],
                        children: [
                            {
                                id: 'dji',
                                title: '（1）大疆创新',
                                level: 4,
                                paragraphs: [
                                    '深圳市大疆创新科技有限公司（DJI）成立于2006年，总部位于深圳。经过十余年发展，它已从最初的无人机系统拓展出多元化产品体系，在无人机、手持影像系统等领域成为全球领先的品牌，其产品和服务遍布全球100多个国家与地区。大疆创新是消费级无人机市场的绝对领导者，国内消费级市场占比超过90%，全球市场份额长期维持在70%—85%之间。在工业级领域，大疆同样表现强势，农业、测绘、安防等领域的市场占有率超过50%。',
                                    '招聘岗位方面，结合大疆在消费级与行业级无人机领域的产品结构，其代表岗位主要集中在无人机算法工程师、无人机硬件工程师和无人机测试工程师等方向，薪资统一按年薪口径展示。此类岗位更强调感知定位、飞控硬件、整机测试和产品可靠性验证能力，体现出头部无人机制造企业对研发工程化、软硬件协同和质量闭环人才的持续需求。'
                                ],
                                children: []
                            },
                            {
                                id: 'jouav',
                                title: '（2）成都纵横',
                                level: 4,
                                paragraphs: [
                                    '成都纵横自动化技术股份有限公司（Chengdu JOUAV Automation Tech Co., Ltd.，简称JOUAV/纵横股份）成立于2010年，总部位于成都，2021年登陆上交所科创板。公司长期聚焦工业无人机，形成垂直起降固定翼、多旋翼、大型固定翼、无人值守系统、纵横云平台和行业解决方案等产品体系，主攻测绘地理信息、巡检、安防监控、应急、防务、智慧城市、智慧交通、智慧农业等场景。2024年年报称，公司是国内工业无人机领域规模领先、最具市场竞争力的企业之一，并连续两年被德国Drone Industry Insights评为全球民用无人机制造商前五名；同年公司实现营业收入4.742亿元，其中无人机系统收入3.601亿元，销售电动垂直起降固定翼无人机207套、油电混动垂直起降固定翼无人机93套，已为国内上千家用户单位提供产品及服务，并联合伙伴拓展国内外市场。',
                                    '招聘岗位方面，结合纵横股份工业无人机和行业解决方案业务，其代表岗位主要包括无人机售后服务工程师、无人机项目经理和无人机飞行服务工程师，薪资统一按年薪口径展示。岗位能力重点落在设备交付、外场飞行、客户培训、项目组织和售后问题闭环上，反映出工业无人机企业对“能飞、能调、能交付、懂项目”的复合型技术服务人才需求较强。'
                                ],
                                children: []
                            },
                            {
                                id: 'ehang',
                                title: '（3）亿航',
                                level: 4,
                                paragraphs: [
                                    '亿航智能（EHang Holdings Limited，股票代码NASDAQ: EH）成立于2014年，总部位于广州，是面向先进空中交通/城市空中交通的无人驾驶航空器企业。公司从自动驾驶飞行器研发起步，逐步形成载人eVTOL、空中交通运营、物流、智慧城市管理、空中媒体等解决方案，旗舰产品EH216-S为双座无人驾驶载人eVTOL。亿航在eVTOL商业化上具有较强先发优势：其2024年Form 20-F披露，EH216-S于2023年取得中国民航局颁发的全球首个载人无人驾驶eVTOL型号合格证，2024年取得生产许可证；截至2024年12月31日，EH216系列累计交付453架，2024年交付216架，全年收入4.56152亿元，其中空中交通解决方案收入4.43320亿元、占97.2%。截至2025年3月31日，其载人无人驾驶eVTOL已在亚洲、欧洲、美洲19个国家累计完成超过66000次安全试飞或演示飞行。',
                                    '招聘岗位方面，结合亿航在载人无人驾驶航空器和低空交通运营方面的布局，其代表岗位主要包括eVTOL飞行运行工程师、低空运营管理专员和无人驾驶航空器测试工程师，薪资统一按年薪口径展示。与普通小型无人机飞手不同，这类岗位更强调运行安全、场地保障、空域协同、飞行监控和适航验证意识，体现出低空交通商业化阶段对运行管理与测试验证人才的需求。'
                                ],
                                children: []
                            },
                            {
                                id: 'xag',
                                title: '（4）极飞',
                                level: 4,
                                paragraphs: [
                                    '广州极飞科技股份有限公司（XAG，前身为XAircraft团队）创立于2007年，总部位于广州，是以农业机器人和智慧农业解决方案为核心的无人机企业。公司早期从民用多旋翼飞行平台起步，2013—2014年开始聚焦植保无人飞机，随后从农业无人机扩展为农业无人机、遥感/巡田无人机、农业无人车、农机自驾仪、农场物联网和智慧农业管理系统等产品矩阵。极飞官网显示，其产品已进入超过60个国家和地区，并于2023—2024年获工信部"全国制造业单项冠军企业"称号、入选联合国"十大数字农业应用案例"。公开招股问询回复援引Frost & Sullivan数据称，2020年我国农业无人机企业市场规模约12.77亿元，大疆与极飞合计占比92.41%，其中极飞占37.59%，市场排名第二；同一材料披露，按全国作业量测算农业无人机理论市场空间为128.43万台，2020年保有量约10万台、渗透率约7.79%。',
                                    '招聘岗位方面，结合极飞在农业无人机、农业机器人和智慧农业服务中的优势，其代表岗位主要包括农业无人机应用工程师、无人机产品测试工程师和无人机培训讲师，薪资统一按年薪口径展示。岗位能力更强调植保播撒、巡田作业、设备调试、外场验证、用户培训和农业场景理解，适合培养既懂无人机操作又熟悉农田作业、农机协同和农业数字化服务的复合型人才。'
                                ],
                                children: []
                            },
                            {
                                id: 'autoflight',
                                title: '（5）峰飞航空',
                                level: 4,
                                paragraphs: [
                                    '上海峰飞航空科技有限公司成立于2019年，总部位于上海，是聚焦电动垂直起降飞行器和大型无人驾驶航空器的低空交通企业。公司围绕自动驾驶飞行器研发制造，面向空中物流、城市空中交通、应急救援和低空出行等方向布局产品与解决方案，代表产品覆盖吨级eVTOL、物流无人机和相关运行系统，是我国eVTOL与低空物流赛道的重要代表企业之一。',
                                    '招聘岗位方面，结合峰飞航空在eVTOL、低空物流和大型无人驾驶航空器方向的布局，其代表岗位主要包括eVTOL飞行测试工程师、UAS操控员和飞行器结构工程师，薪资统一按年薪口径展示。此类岗位区别于普通航拍或小型多旋翼操作，更强调大型航空器试飞验证、地面站监控、飞前检查、结构可靠性和现场安全协同能力。'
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
                    { id: 'regional-layout', title: '1.产业规模', level: 3, paragraphs: [placeholder], children: [] },
                    {
                        id: 'regional-spatial-layout',
                        title: '2.空间布局',
                        level: 3,
                        paragraphs: [],
                        children: []
                    },
                    {
                        id: 'province-key-enterprises',
                        title: '3.重点企业',
                        level: 3,
                        paragraphs: [],
                        children: []
                    },
                    { id: 'key-application-scenes', title: '4.应用场景', level: 3, paragraphs: [], children: [] }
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
                children: [
                    { id: 'demand-gap', title: '1.全国范围', level: 3, paragraphs: [placeholder], children: [] },
                    { id: 'regional-demand-scope', title: '2.区域范围', level: 3, paragraphs: [placeholder], children: [] }
                ]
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
                    { id: 'salary-treatment', title: '4.岗位薪资待遇', level: 3, paragraphs: [placeholder], children: [] }
                ]
            },
            {
                id: 'capability-quality',
                title: '（三）人才能力与素质要求',
                level: 2,
                paragraphs: [placeholder],
                children: []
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
            }
        ]
    },
    createConclusionSuggestionsSection()
]);

const reportSections = computed<ReportNode[]>(() => {
    const baseSections = generatedReportSections.length ? generatedReportSections : fallbackReportSections.value;
    return renumberTopLevelSections(
        applyApplicationFields(
            ensureConclusionSuggestionsSection(
                filterSchoolMajorConstruction(
                    applySchoolMajorMapTopic(
                        applyCapabilityRequirementTopics(
                            applyJobGroupTable(
                                applySampleInfo(
                                    applySurveyObject(
                                        applySurveyPurpose(
                                            applyRegionalPolicyBackground(applyMacroBackground(baseSections))
                                        )
                                    )
                                )
                            )
                        )
                    )
                )
            )
        )
    );
});

function filterLiveReportNodes(nodes: ReportNode[], visibleIds: ReadonlySet<string>): ReportNode[] {
    return nodes.flatMap(node => {
        const capabilityChildVisible = visibleIds.has('capability-quality')
            && /^capability-requirement-/u.test(node.id);
        const ownVisible = visibleIds.has(node.id) || capabilityChildVisible;
        const children = filterLiveReportNodes(reportNodeChildren(node), visibleIds);
        if (!ownVisible && !children.length) return [];
        if (ownVisible) return [{ ...node, children }];
        return [{
            ...node,
            paragraphs: [],
            policyTables: [],
            jobGroupRows: [],
            htmlContent: '',
            htmlLoading: false,
            htmlError: '',
            children
        }];
    });
}

const shouldGateLiveReportContent = computed(() => Boolean(
    routeTaskId.value && !reportTaskContentReady.value
));

const displayedReportSections = computed<ReportNode[]>(() => {
    if (!shouldGateLiveReportContent.value) return reportSections.value;
    return filterLiveReportNodes(reportSections.value, liveReportVisibleNodeIds.value);
});

const fallbackBasicInfoItems = [
    { label: '报告类型', value: '人才需求调研报告' },
    { label: '专业方向', value: '无人机应用技术' },
    { label: '生成状态', value: '生成完成' },
    { label: '目录章节', value: '5 个一级章节 / 68 个小节' },
    { label: '报告用途', value: '专业建设与人才培养方案优化' }
];

const basicInfoItems = computed(() => {
    const base = generatedBasicInfoItems.length ? generatedBasicInfoItems : fallbackBasicInfoItems;
    const s = reportSelection.value;
    const selectedItems = [
        { label: '专业方向', value: s.majorTitle },
        { label: '学历层次', value: s.gradeLabel || '未限定' },
        { label: '调研地区', value: s.regionLabel },
        { label: '重点岗位', value: s.positionLabel || (s.hasPositionFilter ? '按选择页岗位筛选' : '未限定') }
    ];
    const selectedLabels = new Set(selectedItems.map(item => item.label));
    return [
        ...selectedItems,
        ...base.filter(item => !selectedLabels.has(item.label))
    ];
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
    return [...rows].sort((a, b) => policyDateScore(getPolicyPublishTime(b)) - policyDateScore(getPolicyPublishTime(a)));
}

function getPolicyPublishTime(row: PolicyRow) {
    return String(row.publish_time || row.publishDate || '').trim();
}

function getPolicyDepartment(row: PolicyRow) {
    return String(row.department || row.source_name || '').trim();
}

function getPolicyTitle(row: PolicyRow) {
    return String(row.title || row.policy_name || '').trim();
}

function getPolicyFocusContent(row: PolicyRow) {
    return String(row.focus_content || row.source_content || row.content || '').replace(sourceBlockPattern, '').trim();
}

function normalizePolicyTableRows(rows: PolicyRow[] = []): PolicyTableDisplayRow[] {
    return sortedPolicyRows(rows)
        .map(row => ({
            publishTime: getPolicyPublishTime(row) || '—',
            department: getPolicyDepartment(row) || '—',
            title: getPolicyTitle(row) || '未命名政策',
            focusContent: getPolicyFocusContent(row) || '—'
        }))
        .filter(row => row.title !== '未命名政策' || row.focusContent !== '—');
}

function policyTableRowKey(tableTitle: string, row: PolicyTableDisplayRow, index: number) {
    return `${tableTitle}-${row.publishTime}-${row.department}-${row.title}-${index}`;
}

function asPolicyTableArray(value: unknown): PolicyTable[] {
    if (!Array.isArray(value)) return [];
    return value
        .map((table) => {
            const record = table as Record<string, unknown>;
            const rows = Array.isArray(record.rows)
                ? record.rows
                : Array.isArray(record.policies)
                    ? record.policies
                    : Array.isArray(record.items)
                        ? record.items
                        : [];
            return {
                title: String(record.title || record.tableTitle || record.name || '政策清单').trim(),
                rows: rows as PolicyRow[]
            };
        })
        .filter(table => table.rows.length);
}

function groupNormalizedPolicies(value: unknown): PolicyTable[] {
    if (!Array.isArray(value)) return [];
    const groups = new Map<string, PolicyRow[]>();
    for (const item of value) {
        const row = item as PolicyRow;
        const title = String(row.tableTitle || '政策清单').trim();
        if (!groups.has(title)) groups.set(title, []);
        groups.get(title)!.push(row);
    }
    return Array.from(groups, ([title, rows]) => ({ title, rows })).filter(table => table.rows.length);
}

function normalizePolicyTablesFromPayload(data: Record<string, unknown>): PolicyTable[] {
    const tablePolicies = asPolicyTableArray(data.tablePolicies);
    if (tablePolicies.length) return tablePolicies;
    const policyTables = asPolicyTableArray(data.policyTables);
    if (policyTables.length) return policyTables;
    const normalizedPolicyTables = groupNormalizedPolicies(data.normalizedPolicies);
    if (normalizedPolicyTables.length) return normalizedPolicyTables;
    return asPolicyTableArray(data.storePolicyTables);
}

function readStringField(data: Record<string, unknown>, ...keys: string[]): string {
    for (const key of keys) {
        const value = data[key];
        if (typeof value === 'string' && value.trim()) return value.trim();
    }
    return '';
}

function getNestedDataRecord(data: Record<string, unknown>): Record<string, unknown> {
    return data.data && typeof data.data === 'object' && !Array.isArray(data.data)
        ? data.data as Record<string, unknown>
        : {};
}

function readStringFieldFromRecords(records: Record<string, unknown>[], ...keys: string[]): string {
    for (const record of records) {
        const value = readStringField(record, ...keys);
        if (value) return value;
    }
    return '';
}

function syncRegionalPolicyBackgroundFromPayload(data: Record<string, unknown>) {
    const nestedData = getNestedDataRecord(data);
    const records = [data, nestedData];
    regionalPolicyBackground.value = readStringFieldFromRecords(records, 'regional_policy_background', 'regionalPolicyBackground');
    const sources =
        data.regional_policy_sources ||
        data.regionalPolicySources ||
        nestedData.regional_policy_sources ||
        nestedData.regionalPolicySources;
    regionalPolicySources.value = Array.isArray(sources) ? sources : [];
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

function buildRegionalIndustryTooltip(provinceName: string, data?: RegionalIndustryProvince, scope: 'national' | 'province' = 'national') {
    const title = escapeTooltipText(cleanRegionLabel(provinceName));
    const count = Math.max(0, Number(data?.count) || 0);
    if (!data || count <= 0) {
        return `<div class="regional-industry-tooltip regional-industry-tooltip--empty"><div class="regional-map-tooltip-title">${title}</div><div class="regional-industry-tooltip-empty">暂无该地区企业样本数据。</div></div>`;
    }
    const topTypes = data.enterpriseTypes
        .filter(item => item.count > 0)
        .sort((a, b) => b.count - a.count)
        .slice(0, 8)
        .map(
            item =>
                `<div class="regional-industry-tooltip-row"><span><i style="background:${escapeTooltipText(item.color || '#2f6fdd')}"></i>${escapeTooltipText(item.category)}</span><strong>${item.count.toLocaleString('zh-CN')}家</strong><em>${item.percent.toFixed(2)}%</em></div>`
        )
        .join('');
    const scopeText = scope === 'province' ? '所选省份样本' : '全国样本';
    return [
        '<div class="regional-industry-tooltip">',
        `<div class="regional-map-tooltip-title">${title}</div>`,
        `<div class="regional-industry-tooltip-total">样本企业 <strong>${count.toLocaleString('zh-CN')}</strong> 家，占${scopeText} ${(Number(data.percent) || 0).toFixed(2)}%；企业类型按本地企业命中数量由高到低排列。</div>`,
        `<div class="regional-industry-tooltip-list">${topTypes || '<div class="regional-industry-tooltip-empty">暂无企业类型命中。</div>'}</div>`,
        '</div>'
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

function regionalIndustryKeyBase(name: string) {
    return String(name || '')
        .trim()
        .replace(/\s+/g, '')
        .replace(/省|市|自治区|特别行政区|自治州|地区|盟|壮族|回族|维吾尔/g, '')
        .replace(/(新区|开发区|高新区|区|县)$/u, '');
}

function regionalIndustrySpecificNames(item: RegionalIndustryProvince) {
    const rawProvince = String(item.province || '').trim();
    const provinceKey = regionalIndustryKeyBase(rawProvince);
    const values = [
        item.district,
        item.city,
        item.label,
        item.regionName,
        item.name,
        item.area,
        item.地区,
        item.region
    ]
        .map(value => String(value || '').trim())
        .filter(value => value && regionalIndustryKeyBase(value) !== provinceKey);
    if (!values.length && rawProvince) values.push(rawProvince);
    return Array.from(new Set(values));
}

function regionalIndustryRegionName(item: RegionalIndustryProvince) {
    return regionalIndustrySpecificNames(item)[0] || item.province || item.region || '';
}

function regionalIndustryMatchKeys(name: string) {
    const raw = String(name || '').trim();
    const cleaned = cleanRegionLabel(raw);
    const provinceKey = provinceDataKey(raw);
    const baseKey = regionalIndustryKeyBase(raw);
    return Array.from(new Set([
        raw,
        cleaned,
        provinceKey,
        baseKey,
        `${cleaned}市`,
        `${provinceKey}市`,
        `${baseKey}市`,
        `${cleaned}区`,
        `${provinceKey}区`,
        `${baseKey}区`,
        `${cleaned}县`,
        `${provinceKey}县`,
        `${baseKey}县`
    ].filter(Boolean)));
}

function isProvinceInScopes(provinceName: string, scopes: string[]): boolean {
    if (scopes.includes('全国')) return true;
    const key = provinceDataKey(provinceName);
    return scopes.some(scope => provinceDataKey(scope) === key);
}

function normalizeProvinceNameForMap(name: string) {
    const raw = String(name || '').trim();
    if (!raw) return '';
    const match = fallbackProvinceEnterpriseCounts.find(item => item.province === raw || provinceDataKey(item.province) === provinceDataKey(raw));
    return match?.province || raw;
}

function regionalIndustryProvinceAdcode(province: string) {
    return PROVINCE_ADCODE_MAP[provinceDataKey(province)] || '';
}

function regionalIndustryScopedRows() {
    const data = regionalIndustryScopedMapData.value;
    return data?.chartRows?.length ? data.chartRows : data?.provinces || [];
}

function buildRegionalIndustryScopedMap() {
    const map = new Map<string, RegionalIndustryProvince>();
    regionalIndustryScopedRows().forEach(item => {
        const regionNames = regionalIndustrySpecificNames(item);
        if (!regionNames.length) return;
        item.enterpriseTypes = [...(item.enterpriseTypes || [])].sort((a, b) => b.count - a.count);
        regionNames.forEach(regionName => {
            regionalIndustryMatchKeys(regionName).forEach(key => {
                if (!map.has(key) || item.count > (map.get(key)?.count || 0)) map.set(key, item);
            });
        });
    });
    return map;
}

function buildRegionalIndustryProvinceMap() {
    const map = new Map<string, RegionalIndustryProvince>();
    const provinces =
        (regionalIndustryMapData.value?.provinces?.length
            ? regionalIndustryMapData.value.provinces
            : regionalIndustryMapData.value?.chartRows?.length
              ? regionalIndustryMapData.value.chartRows
              : null) ||
        provinceEnterpriseCounts.value.map(item => ({
            province: item.province,
            count: item.count,
            percent: provinceEnterpriseTotalCount.value ? Number(((item.count * 100) / provinceEnterpriseTotalCount.value).toFixed(2)) : 0,
            enterpriseTypes: []
        }));
    provinces.forEach(item => {
        const regionNames = regionalIndustrySpecificNames(item);
        if (!regionNames.length) return;
        item.enterpriseTypes = [...(item.enterpriseTypes || [])].sort((a, b) => b.count - a.count);
        regionNames.forEach(regionName => {
            regionalIndustryMatchKeys(regionName).forEach(key => {
                if (!map.has(key) || item.count > (map.get(key)?.count || 0)) map.set(key, item);
            });
        });
    });
    return map;
}

function buildRegionalIndustryScopedFallbackRow(selectedProvince: string): RegionalIndustryProvince | undefined {
    const data = regionalIndustryScopedMapData.value;
    const count = Math.max(0, Number(data?.total) || 0);
    if (!data || count <= 0) return undefined;
    const typeTotals = new Map<string, RegionalIndustryType>();
    const sourceTypes = data.enterpriseTypes?.length
        ? data.enterpriseTypes
        : regionalIndustryScopedRows().flatMap(item => item.enterpriseTypes || []);
    sourceTypes.forEach(type => {
        const category = String(type.category || '').trim();
        const typeCount = Math.max(0, Number(type.count) || 0);
        if (!category || typeCount <= 0) return;
        const existing = typeTotals.get(category);
        typeTotals.set(category, {
            category,
            count: (existing?.count || 0) + typeCount,
            percent: 0,
            color: existing?.color || type.color || '#2f6fdd'
        });
    });
    const enterpriseTypes = Array.from(typeTotals.values())
        .map(type => ({
            ...type,
            percent: count ? Number(((type.count * 100) / count).toFixed(2)) : 0
        }))
        .sort((a, b) => b.count - a.count || a.category.localeCompare(b.category, 'zh-CN'));
    return {
        province: selectedProvince,
        label: selectedProvince,
        region: selectedProvince,
        count,
        percent: 100,
        enterpriseTypes
    };
}

function regionalSpatialLayoutPercent(count: number, total: number) {
    return total > 0 ? Number(((count * 100) / total).toFixed(2)) : 0;
}

function regionalSpatialLayoutRegionLabel(row: RegionalIndustryProvince) {
    return cleanRegionLabel(regionalIndustryRegionName(row) || row.city || row.label || row.province || '未知地区');
}

function regionalSpatialLayoutCityText(row: RegionalIndustryProvince, total: number) {
    const count = Math.max(0, Number(row.count) || 0);
    return `${regionalSpatialLayoutRegionLabel(row)}（${count.toLocaleString('zh-CN')}家，${regionalSpatialLayoutPercent(count, total).toFixed(2)}%）`;
}

function regionalSpatialLayoutTypeTotals(rows: RegionalIndustryProvince[], total: number) {
    const typeTotals = new Map<string, RegionalIndustryType>();
    rows.forEach(row => {
        (row.enterpriseTypes || []).forEach(type => {
            const category = String(type.category || '').trim();
            const count = Math.max(0, Number(type.count) || 0);
            if (!category || count <= 0) return;
            const existing = typeTotals.get(category);
            typeTotals.set(category, {
                category,
                count: (existing?.count || 0) + count,
                percent: 0,
                color: existing?.color || type.color || '#2f6fdd'
            });
        });
    });
    return Array.from(typeTotals.values())
        .map(type => ({
            ...type,
            percent: regionalSpatialLayoutPercent(type.count, total)
        }))
        .sort((a, b) => b.count - a.count || a.category.localeCompare(b.category, 'zh-CN'));
}

const regionalSpatialLayoutDescription = computed(() => {
    const province = normalizeProvinceNameForMap(reportSelection.value.province || regionalIndustryFocusedProvince.value);
    const provinceLabel = province || '当前省份';
    if (regionalIndustryScopedMapLoading.value) {
        return '';
    }
    if (regionalIndustryScopedMapError.value) {
        return '';
    }
    const rows = regionalIndustryScopedRows()
        .filter(row => Number(row.count) > 0)
        .slice()
        .sort((a, b) => Number(b.count || 0) - Number(a.count || 0));
    const total = Math.max(0, Number(regionalIndustryScopedMapData.value?.total) || rows.reduce((sum, row) => sum + Math.max(0, Number(row.count) || 0), 0));
    if (!province || !rows.length || total <= 0) {
        return `该图呈现${provinceLabel}低空产业企业在各区市的空间分布情况；当前省内城市样本数据暂未充分返回。`;
    }

    const topCities = rows.slice(0, 4);
    const sparseCities = rows
        .slice()
        .sort((a, b) => Number(a.count || 0) - Number(b.count || 0))
        .filter(row => !topCities.some(top => regionalSpatialLayoutRegionLabel(top) === regionalSpatialLayoutRegionLabel(row)))
        .slice(0, 3);
    const cityText = topCities.map(row => regionalSpatialLayoutCityText(row, total)).join('、');
    const sparseText = sparseCities.map(row => regionalSpatialLayoutRegionLabel(row)).join('、');
    const isJiangsu = provinceDataKey(province) === provinceDataKey('江苏省');
    const clusterArea = isJiangsu ? '苏南及沿江地带' : `${regionalSpatialLayoutRegionLabel(topCities[0])}等核心城市`;
    const sparseArea = isJiangsu ? '苏北地区' : '部分外围城市';
    const gradientFeature = isJiangsu ? '“南密北疏”' : '“核心集聚、外围梯度分布”';

    const typeRows = regionalSpatialLayoutTypeTotals(rows, total);
    const topType = typeRows[0];
    const restTypes = typeRows.slice(1, 4);
    const typeSentence = topType
        ? `在产业类型构成上，${provinceLabel}低空经济企业以${topType.category}为主导，共${topType.count.toLocaleString('zh-CN')}家（${topType.percent.toFixed(2)}%），其后依次为${restTypes.length ? restTypes.map(type => `${type.category}（${type.count.toLocaleString('zh-CN')}家，${type.percent.toFixed(2)}%）`).join('、') : '其他低空相关业态'}，显示该省在低空经济相关环节已形成一定产业链配套。`
        : `在产业类型构成上，${provinceLabel}低空经济企业类型数据仍在补充中，当前主要依据企业空间分布判断区域集聚特征。`;
    const sparseSentence = sparseText ? `而${sparseArea}的${sparseText}等城市分布相对稀疏，` : '';
    const leadType = topType?.category || '应用服务';
    const supportType = restTypes[0]?.category || '产业链配套';
    return `该图呈现了${provinceLabel}${total.toLocaleString('zh-CN')}家低空产业企业在各区市的空间分布情况。从空间格局来看，企业主要集聚于${clusterArea}，包括${cityText}等城市，企业数量较多，${sparseSentence}整体呈现${gradientFeature}的梯度特征。${typeSentence}总体而言，${provinceLabel}低空经济产业呈现出“${leadType}引领、${supportType}支撑”的业态特征，空间上较集中于${topCities.slice(0, 3).map(row => regionalSpatialLayoutRegionLabel(row)).join('、')}等城市。`;
});

function regionalIndustryFill(count: number, maxCount: number) {
    if (!count || !maxCount) return 'rgba(226, 232, 240, 0.72)';
    const ratio = Math.max(0.12, Math.min(1, count / maxCount));
    const lightness = Math.round(74 - ratio * 30);
    return `hsl(214 64% ${lightness}%)`;
}

function appendRegionalIndustryMapHint(svg: SVGSVGElement, selectedProvince: string) {
    const svgNs = 'http://www.w3.org/2000/svg';
    const hint = document.createElementNS(svgNs, 'text');
    hint.setAttribute('x', selectedProvince ? String(regionalMapViewBoxWidth - 14) : '14');
    hint.setAttribute('y', selectedProvince ? String(regionalMapViewBoxHeight - 18) : '26');
    hint.setAttribute('text-anchor', selectedProvince ? 'end' : 'start');
    hint.setAttribute('fill', 'rgba(15, 23, 42, 0.72)');
    hint.setAttribute('font-size', '12');
    hint.setAttribute('font-weight', '800');
    hint.style.paintOrder = 'stroke';
    hint.style.stroke = 'rgba(255,255,255,0.94)';
    hint.style.strokeWidth = '3px';
    hint.textContent = selectedProvince ? '鼠标悬浮 查看区域产业详情/企业类型构成' : '鼠标悬浮 查看地区企业类型构成';
    svg.appendChild(hint);
}

function renderRegionalIndustryProvinceMap(
    container: HTMLElement,
    selectedProvince: string,
    cityGeo: GeoCollection | null,
    provinceGeo: GeoCollection | null
) {
    disposeRegionalMapInteractions();
    container.innerHTML = '';
    const cityFeatures = (Array.isArray(cityGeo?.features) ? cityGeo.features : [])
        .filter(feature => String(feature.properties?.level || '') === 'city' || feature.geometry?.type);
    const provinceFeatures = Array.isArray(provinceGeo?.features) ? provinceGeo.features.filter(feature => feature.geometry?.type) : [];
    const selectedProvinceFeature = provinceFeatures.find(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        return provinceName === selectedProvince || provinceDataKey(provinceName) === provinceDataKey(selectedProvince);
    });
    let cityBounds: GeoBounds | null = null;
    cityFeatures.forEach(feature => {
        const bounds = geometryLngLatBounds(feature.geometry);
        if (!bounds) return;
        cityBounds = cityBounds ? mergeBounds(cityBounds, bounds) : bounds;
    });
    const selectedBounds = selectedProvinceFeature ? geometryLngLatBounds(selectedProvinceFeature.geometry) : null;
    const bounds = cityBounds || selectedBounds;
    if (!bounds) {
        container.innerHTML = `<p class="regional-map-message">${cleanRegionLabel(selectedProvince)}省内地图数据暂不可用。</p>`;
        return;
    }

    const baseBounds = normalizeChinaDisplayBounds(featureCollectionBounds(provinceGeo) || bounds);
    const baseProject = makeBoundedProject(baseBounds, 0.01);
    const [minX, minYRaw] = baseProject(bounds.minLng, bounds.maxLat);
    const [maxX, maxYRaw] = baseProject(bounds.maxLng, bounds.minLat);
    const provinceWidth = Math.max(Math.abs(maxX - minX), 1);
    const provinceHeight = Math.max(Math.abs(maxYRaw - minYRaw), 1);
    const isShanghaiProvinceMap = provinceDataKey(selectedProvince) === provinceDataKey('上海市');
    const zoomMax = isShanghaiProvinceMap ? 13.5 : 5.2;
    const zoomFillRatio = isShanghaiProvinceMap ? 1.12 : 0.74;
    const zoomScale = Math.min(zoomMax, zoomFillRatio * regionalMapViewBoxWidth / provinceWidth, zoomFillRatio * regionalMapViewBoxHeight / provinceHeight);
    const provinceCenterX = (minX + maxX) / 2;
    const provinceCenterY = (minYRaw + maxYRaw) / 2;
    const zoomOffsetX = regionalMapViewBoxWidth / 2 - provinceCenterX * zoomScale;
    const zoomOffsetY = regionalMapViewBoxHeight / 2 - provinceCenterY * zoomScale;
    const project: Projector = (lng, lat) => {
        const [x, y] = baseProject(lng, lat);
        const projectedX = x * zoomScale + zoomOffsetX;
        const projectedY = y * zoomScale + zoomOffsetY;
        return [projectedX, regionalMapViewBoxHeight / 2 + (projectedY - regionalMapViewBoxHeight / 2) * regionalMapVerticalStretch];
    };

    const svgNs = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNs, 'svg');
    svg.setAttribute('viewBox', `0 0 ${regionalMapViewBoxWidth} ${regionalMapViewBoxHeight}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', `${cleanRegionLabel(selectedProvince)}省内低空经济空间布局地图`);
    svg.style.display = 'block';
    svg.style.height = 'auto';
    svg.style.overflow = 'hidden';
    appendSvgRect(svg, { x: '0', y: '0', width: String(regionalMapViewBoxWidth), height: String(regionalMapViewBoxHeight), fill: 'transparent' });

    const backgroundLayer = document.createElementNS(svgNs, 'g');
    svg.appendChild(backgroundLayer);
    provinceFeatures.forEach(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!provinceName || !pathData) return;
        const isFocused = provinceName === selectedProvince || provinceDataKey(provinceName) === provinceDataKey(selectedProvince);
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', isFocused ? 'rgba(219, 234, 254, 0.9)' : 'rgba(203, 213, 225, 0.42)');
        path.setAttribute('stroke', isFocused ? '#2563eb' : 'rgba(148, 163, 184, 0.42)');
        path.setAttribute('stroke-width', isFocused ? '1.8' : '0.72');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.setAttribute('opacity', isFocused ? '1' : '0.28');
        backgroundLayer.appendChild(path);
    });

    const scopedMap = buildRegionalIndustryScopedMap();
    const scopedFallbackData = buildRegionalIndustryScopedFallbackRow(selectedProvince);
    const cityLayer = document.createElementNS(svgNs, 'g');
    const labelLayer = document.createElementNS(svgNs, 'g');
    labelLayer.setAttribute('pointer-events', 'none');
    svg.appendChild(cityLayer);
    svg.appendChild(labelLayer);

    cityFeatures.forEach(feature => {
        const geoName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!geoName || !pathData) return;
        const exactData = regionalIndustryMatchKeys(geoName).map(key => scopedMap.get(key)).find(Boolean);
        const data = exactData || scopedFallbackData;
        const tooltipName = exactData
            ? regionalIndustryRegionName(exactData) || geoName
            : data
              ? `${cleanRegionLabel(geoName)}（${cleanRegionLabel(selectedProvince)}省级汇总）`
              : geoName;
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', exactData ? 'rgba(219, 234, 254, 0.98)' : data ? 'rgba(226, 232, 240, 0.88)' : 'rgba(238, 242, 255, 0.84)');
        path.setAttribute('stroke', '#2563eb');
        path.setAttribute('stroke-width', '1.05');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.dataset.defaultStroke = '#2563eb';
        path.dataset.defaultStrokeWidth = '1.05';
        path.style.cursor = 'pointer';
        path.addEventListener('mouseenter', event => {
            if (regionalMapActiveHoverPath && regionalMapActiveHoverPath !== path) resetRegionalMapHoverPath();
            cityLayer.appendChild(path);
            path.setAttribute('stroke', '#0f172a');
            path.setAttribute('stroke-width', '1.8');
            regionalMapActiveHoverPath = path;
            showRegionalMapTooltip(buildRegionalIndustryTooltip(tooltipName, data, 'province'), event.clientX, event.clientY);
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
        cityLayer.appendChild(path);

        const labelPoint = geometryLabelPointProjected(feature.geometry, project);
        if (!labelPoint) return;
        const label = document.createElementNS(svgNs, 'text');
        label.setAttribute('x', String(labelPoint.x));
        label.setAttribute('y', String(labelPoint.y));
        label.setAttribute('fill', '#1e3a8a');
        label.setAttribute('font-size', '9.6');
        label.setAttribute('font-weight', '800');
        label.setAttribute('text-anchor', 'middle');
        label.setAttribute('dominant-baseline', 'middle');
        label.style.paintOrder = 'stroke';
        label.style.stroke = 'rgba(255, 255, 255, 0.92)';
        label.style.strokeWidth = '2px';
        label.textContent = cleanRegionLabel(geoName);
        labelLayer.appendChild(label);
    });

    appendRegionalIndustryMapHint(svg, selectedProvince);
    if (!cityFeatures.length || regionalIndustryCityGeoLoading.value || regionalIndustryCityGeoError.value) {
        const status = document.createElementNS(svgNs, 'text');
        status.setAttribute('x', String(regionalMapViewBoxWidth / 2));
        status.setAttribute('y', String(regionalMapViewBoxHeight - 48));
        status.setAttribute('text-anchor', 'middle');
        status.setAttribute('fill', '#475569');
        status.setAttribute('font-size', '12');
        status.setAttribute('font-weight', '800');
        status.style.paintOrder = 'stroke';
        status.style.stroke = 'rgba(255,255,255,0.94)';
        status.style.strokeWidth = '3px';
        status.textContent = '';
        svg.appendChild(status);
    }
    svg.addEventListener('mouseleave', () => {
        resetRegionalMapHoverPath();
        hideRegionalMapTooltip();
    });
    container.appendChild(svg);
}

function renderRegionalIndustryMap(container: HTMLElement, provinceGeo: GeoCollection | null) {
    const selectedEntranceProvince = normalizeProvinceNameForMap(regionalIndustryFocusedProvince.value || reportSelection.value.province);
    if (selectedEntranceProvince) {
        renderRegionalIndustryProvinceMap(container, selectedEntranceProvince, regionalIndustryCityGeo.value, provinceGeo);
        return;
    }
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
    svg.setAttribute('aria-label', '区域低空经济空间布局地图');
    svg.style.display = 'block';
    svg.style.height = 'auto';
    svg.style.overflow = 'hidden';
    appendSvgRect(svg, { x: '0', y: '0', width: String(regionalMapViewBoxWidth), height: String(regionalMapViewBoxHeight), fill: 'transparent' });

    appendRegionalIndustryMapHint(svg, '');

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
        const highlightedBySelection = selectedEntranceProvince
            && (provinceName === selectedEntranceProvince || provinceDataKey(provinceName) === provinceDataKey(selectedEntranceProvince));
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', regionalIndustryFill(data?.count || 0, maxCount));
        path.setAttribute('stroke', highlightedBySelection ? '#2563eb' : 'rgba(255, 255, 255, 0.92)');
        path.setAttribute('stroke-width', highlightedBySelection ? '2.4' : '0.9');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.dataset.defaultStroke = highlightedBySelection ? '#2563eb' : 'rgba(255, 255, 255, 0.92)';
        path.dataset.defaultStrokeWidth = highlightedBySelection ? '2.4' : '0.9';
        path.style.cursor = 'pointer';
        path.addEventListener('mouseenter', event => {
            if (regionalMapActiveHoverPath && regionalMapActiveHoverPath !== path) resetRegionalMapHoverPath();
            layer.appendChild(path);
            path.setAttribute('stroke', '#0f172a');
            path.setAttribute('stroke-width', '1.8');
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

function normalizeTalentDemandMapData(data: TalentDemandMapResponse['data']): TalentDemandMapData {
    const rawRows = Array.isArray(data?.provinces)
        ? data.provinces
        : (Array.isArray(data?.chartRows) ? data.chartRows : []);
    const provinces = rawRows
        .map(item => {
            const row = item as Partial<TalentDemandMapProvince> & { label?: unknown };
            const province = String(row.province || row.label || '').trim();
            if (!province) return null;
            const count = Math.max(0, Number(row.count) || 0);
            const percent = Math.max(0, Number(row.percent) || 0);
            const topTitles = Array.isArray(row.topTitles)
                ? row.topTitles
                    .map(titleItem => {
                        const titleRow = titleItem as Partial<TalentDemandMapTopTitle>;
                        const title = String(titleRow.title || '').trim();
                        if (!title) return null;
                        return {
                            title,
                            count: Math.max(0, Number(titleRow.count) || 0),
                            percent: Math.max(0, Number(titleRow.percent) || 0)
                        };
                    })
                    .filter((titleItem): titleItem is TalentDemandMapTopTitle => Boolean(titleItem))
                : [];
            return { province, count, percent, topTitles };
        })
        .filter((item): item is TalentDemandMapProvince => Boolean(item));

    return {
        generatedAt: data?.generatedAt || '',
        total: Math.max(0, Number(data?.total) || provinces.reduce((sum, item) => sum + item.count, 0)),
        source: data?.source || {
            database: '岗位需求地图接口',
            table: '',
            filter: '',
            provinceRule: '',
            unmappedCount: 0,
            note: ''
        },
        provinces
    };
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
            code: String(item.code || '').trim(),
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

const schoolMajorSelectedScopeText = computed(() => {
    const level = selectedSchoolLevel.value === '全层次' ? '各层次' : selectedSchoolLevel.value;
    const option = selectedSchoolMajorOption.value;
    const major = option && !option.isAggregate && option.id !== 0 ? option.title : '低空相关专业';
    return `${level} · ${major}`;
});

function buildSchoolMajorTooltip(provinceName: string, data?: SchoolMajorProvince) {
    if (!data || data.total <= 0) {
        return `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div><div>暂无数据</div>`;
    }
    return [
        `<div class="regional-map-tooltip-title">${escapeTooltipText(cleanRegionLabel(provinceName))}</div>`,
        `<div class="regional-industry-tooltip-row"><span>${escapeTooltipText(schoolMajorSelectedScopeText.value)}</span><strong>${data.total.toLocaleString('zh-CN')}所</strong></div>`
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

    const intro = document.createElementNS(svgNs, 'text');
    intro.setAttribute('x', '14');
    intro.setAttribute('y', '44');
    intro.setAttribute('fill', 'rgba(15, 23, 42, 0.78)');
    intro.setAttribute('font-size', '8.5');
    intro.setAttribute('font-weight', '700');
    intro.style.paintOrder = 'stroke';
    intro.style.stroke = 'rgba(255,255,255,0.94)';
    intro.style.strokeWidth = '2.4px';
    intro.textContent = schoolMajorIntroText.value;
    svg.appendChild(intro);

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

function provinceSchoolDistributionFill(count: number, maxCount: number) {
    if (!count || !maxCount) return 'rgba(226, 232, 240, 0.82)';
    const ratio = Math.max(0.12, Math.min(1, count / maxCount));
    const lightness = Math.round(78 - ratio * 42);
    return `hsl(205 74% ${lightness}%)`;
}

function buildProvinceSchoolDistributionCityMap() {
    const map = new Map<string, { city: string; count: number; schools: string[] }>();
    provinceSchoolDistributionCityRows.value.forEach(row => {
        regionalIndustryMatchKeys(row.city).forEach(key => {
            const current = map.get(key);
            if (!current || row.count > current.count) map.set(key, row);
        });
    });
    return map;
}

function buildProvinceSchoolDistributionTooltip(cityName: string, row?: { city: string; count: number; schools: string[] }) {
    const title = cleanRegionLabel(row?.city || cityName);
    if (!row || row.count <= 0) {
        return `<div class="regional-map-tooltip-title">${escapeTooltipText(title)}</div><div>暂无院校布点数据</div>`;
    }
    const schoolList = row.schools.slice(0, 5)
        .map(name => `<div class="regional-industry-tooltip-row"><span>${escapeTooltipText(name)}</span></div>`)
        .join('');
    return [
        `<div class="regional-map-tooltip-title">${escapeTooltipText(title)}</div>`,
        `<div class="regional-industry-tooltip-row"><span>${escapeTooltipText(provinceSchoolDistributionMapScopeText.value)}</span><strong>${row.count.toLocaleString('zh-CN')}所</strong></div>`,
        schoolList ? `<div class="regional-map-tooltip-subtitle">代表院校</div>${schoolList}` : ''
    ].join('');
}

function appendProvinceSchoolDistributionMapHint(svg: SVGSVGElement, selectedProvince: string) {
    const svgNs = 'http://www.w3.org/2000/svg';
    const hint = document.createElementNS(svgNs, 'text');
    hint.setAttribute('x', String(regionalMapViewBoxWidth - 14));
    hint.setAttribute('y', String(regionalMapViewBoxHeight - 18));
    hint.setAttribute('text-anchor', 'end');
    hint.setAttribute('fill', 'rgba(15, 23, 42, 0.72)');
    hint.setAttribute('font-size', '12');
    hint.setAttribute('font-weight', '800');
    hint.style.paintOrder = 'stroke';
    hint.style.stroke = 'rgba(255,255,255,0.94)';
    hint.style.strokeWidth = '3px';
    hint.textContent = `${cleanRegionLabel(selectedProvince)}省域院校布点 · 鼠标悬浮查看城市明细`;
    svg.appendChild(hint);
}

function renderProvinceSchoolDistributionMap(
    container: HTMLElement,
    selectedProvince: string,
    cityGeo: GeoCollection | null,
    provinceGeo: GeoCollection | null
) {
    disposeRegionalMapInteractions();
    container.innerHTML = '';
    if (!selectedProvince) {
        container.innerHTML = '<p class="regional-map-message">请选择省份后查看省域院校分布图。</p>';
        return;
    }
    const cityFeatures = (Array.isArray(cityGeo?.features) ? cityGeo.features : [])
        .filter(feature => feature.geometry?.type);
    const provinceFeatures = Array.isArray(provinceGeo?.features) ? provinceGeo.features.filter(feature => feature.geometry?.type) : [];
    const selectedProvinceFeature = provinceFeatures.find(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        return provinceName === selectedProvince || provinceDataKey(provinceName) === provinceDataKey(selectedProvince);
    });
    let cityBounds: GeoBounds | null = null;
    cityFeatures.forEach(feature => {
        const bounds = geometryLngLatBounds(feature.geometry);
        if (!bounds) return;
        cityBounds = cityBounds ? mergeBounds(cityBounds, bounds) : bounds;
    });
    const selectedBounds = selectedProvinceFeature ? geometryLngLatBounds(selectedProvinceFeature.geometry) : null;
    const bounds = cityBounds || selectedBounds;
    if (!bounds) {
        container.innerHTML = `<p class="regional-map-message">${cleanRegionLabel(selectedProvince)}省内地图数据暂不可用。</p>`;
        return;
    }

    const baseBounds = normalizeChinaDisplayBounds(featureCollectionBounds(provinceGeo) || bounds);
    const baseProject = makeBoundedProject(baseBounds, 0.01);
    const [minX, minYRaw] = baseProject(bounds.minLng, bounds.maxLat);
    const [maxX, maxYRaw] = baseProject(bounds.maxLng, bounds.minLat);
    const provinceWidth = Math.max(Math.abs(maxX - minX), 1);
    const provinceHeight = Math.max(Math.abs(maxYRaw - minYRaw), 1);
    const isShanghaiProvinceMap = provinceDataKey(selectedProvince) === provinceDataKey('上海市');
    const zoomMax = isShanghaiProvinceMap ? 13.5 : 5.2;
    const zoomFillRatio = isShanghaiProvinceMap ? 1.12 : 0.74;
    const zoomScale = Math.min(zoomMax, zoomFillRatio * regionalMapViewBoxWidth / provinceWidth, zoomFillRatio * regionalMapViewBoxHeight / provinceHeight);
    const provinceCenterX = (minX + maxX) / 2;
    const provinceCenterY = (minYRaw + maxYRaw) / 2;
    const zoomOffsetX = regionalMapViewBoxWidth / 2 - provinceCenterX * zoomScale;
    const zoomOffsetY = regionalMapViewBoxHeight / 2 - provinceCenterY * zoomScale;
    const project: Projector = (lng, lat) => {
        const [x, y] = baseProject(lng, lat);
        const projectedX = x * zoomScale + zoomOffsetX;
        const projectedY = y * zoomScale + zoomOffsetY;
        return [projectedX, regionalMapViewBoxHeight / 2 + (projectedY - regionalMapViewBoxHeight / 2) * regionalMapVerticalStretch];
    };

    const schoolCityMap = buildProvinceSchoolDistributionCityMap();
    const maxCount = Math.max(...provinceSchoolDistributionCityRows.value.map(row => row.count), 1);
    const svgNs = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNs, 'svg');
    svg.setAttribute('viewBox', `0 0 ${regionalMapViewBoxWidth} ${regionalMapViewBoxHeight}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute('width', '100%');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', `${cleanRegionLabel(selectedProvince)}省域院校专业建设市级分布图`);
    svg.style.display = 'block';
    svg.style.height = 'auto';
    svg.style.overflow = 'hidden';
    appendSvgRect(svg, { x: '0', y: '0', width: String(regionalMapViewBoxWidth), height: String(regionalMapViewBoxHeight), fill: 'transparent' });

    const backgroundLayer = document.createElementNS(svgNs, 'g');
    svg.appendChild(backgroundLayer);
    provinceFeatures.forEach(feature => {
        const provinceName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!provinceName || !pathData) return;
        const isFocused = provinceName === selectedProvince || provinceDataKey(provinceName) === provinceDataKey(selectedProvince);
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', isFocused ? 'rgba(219, 234, 254, 0.9)' : 'rgba(203, 213, 225, 0.36)');
        path.setAttribute('stroke', isFocused ? '#2563eb' : 'rgba(148, 163, 184, 0.38)');
        path.setAttribute('stroke-width', isFocused ? '1.8' : '0.72');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.setAttribute('opacity', isFocused ? '1' : '0.22');
        backgroundLayer.appendChild(path);
    });

    const cityLayer = document.createElementNS(svgNs, 'g');
    const labelLayer = document.createElementNS(svgNs, 'g');
    labelLayer.setAttribute('pointer-events', 'none');
    svg.appendChild(cityLayer);
    svg.appendChild(labelLayer);

    cityFeatures.forEach(feature => {
        const geoName = String(feature.properties?.name || '').trim();
        const pathData = geometryToPathProjected(feature.geometry, project);
        if (!geoName || !pathData) return;
        const data = regionalIndustryMatchKeys(geoName).map(key => schoolCityMap.get(key)).find(Boolean);
        const path = document.createElementNS(svgNs, 'path');
        path.setAttribute('d', pathData);
        path.setAttribute('fill', provinceSchoolDistributionFill(data?.count || 0, maxCount));
        path.setAttribute('stroke', '#2563eb');
        path.setAttribute('stroke-width', '1.05');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('vector-effect', 'non-scaling-stroke');
        path.dataset.defaultStroke = '#2563eb';
        path.dataset.defaultStrokeWidth = '1.05';
        path.style.cursor = 'pointer';
        path.addEventListener('mouseenter', event => {
            if (regionalMapActiveHoverPath && regionalMapActiveHoverPath !== path) resetRegionalMapHoverPath();
            cityLayer.appendChild(path);
            path.setAttribute('stroke', '#0f172a');
            path.setAttribute('stroke-width', '1.8');
            regionalMapActiveHoverPath = path;
            showRegionalMapTooltip(buildProvinceSchoolDistributionTooltip(geoName, data), event.clientX, event.clientY);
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
        cityLayer.appendChild(path);

        const labelPoint = geometryLabelPointProjected(feature.geometry, project);
        if (!labelPoint) return;
        const label = document.createElementNS(svgNs, 'text');
        label.setAttribute('x', String(labelPoint.x));
        label.setAttribute('y', String(labelPoint.y - (data?.count ? 3 : 0)));
        label.setAttribute('fill', '#1e3a8a');
        label.setAttribute('font-size', '9.6');
        label.setAttribute('font-weight', '800');
        label.setAttribute('text-anchor', 'middle');
        label.setAttribute('dominant-baseline', 'middle');
        label.style.paintOrder = 'stroke';
        label.style.stroke = 'rgba(255, 255, 255, 0.92)';
        label.style.strokeWidth = '2px';
        label.textContent = cleanRegionLabel(geoName);
        labelLayer.appendChild(label);

        if (data?.count) {
            const countLabel = document.createElementNS(svgNs, 'text');
            countLabel.setAttribute('x', String(labelPoint.x));
            countLabel.setAttribute('y', String(labelPoint.y + 8));
            countLabel.setAttribute('fill', '#0f4c81');
            countLabel.setAttribute('font-size', '8.2');
            countLabel.setAttribute('font-weight', '900');
            countLabel.setAttribute('text-anchor', 'middle');
            countLabel.setAttribute('dominant-baseline', 'middle');
            countLabel.style.paintOrder = 'stroke';
            countLabel.style.stroke = 'rgba(255, 255, 255, 0.94)';
            countLabel.style.strokeWidth = '2px';
            countLabel.textContent = `${data.count}所`;
            labelLayer.appendChild(countLabel);
        }
    });

    appendProvinceSchoolDistributionMapHint(svg, selectedProvince);
    if (!cityFeatures.length || regionalIndustryCityGeoLoading.value || regionalIndustryCityGeoError.value) {
        const status = document.createElementNS(svgNs, 'text');
        status.setAttribute('x', String(regionalMapViewBoxWidth / 2));
        status.setAttribute('y', String(regionalMapViewBoxHeight - 48));
        status.setAttribute('text-anchor', 'middle');
        status.setAttribute('fill', '#475569');
        status.setAttribute('font-size', '12');
        status.setAttribute('font-weight', '800');
        status.style.paintOrder = 'stroke';
        status.style.stroke = 'rgba(255,255,255,0.94)';
        status.style.strokeWidth = '3px';
        status.textContent = '';
        svg.appendChild(status);
    }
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
    host.innerHTML = '<p class="regional-map-message"></p>';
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
            overlay.innerHTML = '<span class="regional-map-loading-spinner" aria-hidden="true"></span>';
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
            overlay.innerHTML = '<span class="regional-map-loading-spinner" aria-hidden="true"></span>';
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
            overlay.innerHTML = '<span class="regional-map-loading-spinner" aria-hidden="true"></span>';
            host.appendChild(overlay);
        } else if (existingOverlay) {
            existingOverlay.remove();
        }
    });
}

function isNationalSchoolMajorMapTopic(topic: Pick<ReportNode, 'id' | 'title'>): boolean {
    const id = String(topic.id || '').trim();
    const title = String(topic.title || '').trim();
    return id === 'national-school-major-map' || /全国院校专业建设分布/u.test(title);
}

function renderProvinceSchoolDistributionMapInline() {
    const hosts = Array.from(mainRef.value?.querySelectorAll<HTMLElement>('[data-province-school-distribution-map-host]') || []);
    if (!hosts.length) return;
    hosts.forEach(host => {
        try {
            const provinceGeo = embeddedProvinceGeoJsonText ? (JSON.parse(embeddedProvinceGeoJsonText) as GeoCollection) : null;
            const province = normalizeProvinceNameForMap(reportSelection.value.province);
            renderProvinceSchoolDistributionMap(host, province, regionalIndustryCityGeo.value, provinceGeo);
        } catch (error) {
            host.innerHTML = '<p class="regional-map-message">省域院校分布图解析失败。</p>';
            return;
        }

        const existingOverlay = host.querySelector<HTMLElement>('.regional-map-loading-overlay');
        if (provinceSchoolDistributionLoading.value || regionalIndustryCityGeoLoading.value) {
            host.style.position = host.style.position || 'relative';
            if (existingOverlay) return;
            const overlay = document.createElement('div');
            overlay.className = 'regional-map-loading-overlay';
            overlay.setAttribute('aria-live', 'polite');
            overlay.innerHTML = '<span class="regional-map-loading-spinner" aria-hidden="true"></span>';
            host.appendChild(overlay);
        } else if (existingOverlay) {
            existingOverlay.remove();
        }
    });
}

const snapshotCatalogItems = computed<CatalogItem[]>(() => {
    const items: CatalogItem[] = [];
    const visit = (nodes: ReportNode[], parentId: string | null = null) => {
        nodes.forEach(node => {
            const children = reportNodeChildren(node);
            if (node.level <= 4 && !hiddenCatalogIds.has(node.id)) {
                items.push({
                    id: node.id,
                    label: resolveProvincialSectionTitle(node.id, node.title),
                    level: node.level,
                    hasChildren: children.some(child => child.level <= 4 && !hiddenCatalogIds.has(child.id)),
                    parentId
                });
            }
            if (children.length) visit(children, hiddenCatalogIds.has(node.id) ? parentId : node.id);
        });
    };
    visit(displayedReportSections.value);
    return items;
});

const catalogItems = computed<CatalogItem[]>(() => {
    const items = snapshotCatalogItems.value;
    if (!shouldGateLiveReportContent.value) return items;
    return items.filter(item => streamVisibleCatalogIds.value.has(item.id));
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

function applyReportSelectionParams(url: URL, options: { includeMajor?: boolean; includeRegion?: boolean; includePositions?: boolean; includeGrade?: boolean; preferRegionArea?: boolean } = {}) {
    const s = reportSelection.value;
    if (options.includeMajor !== false) {
        if (s.majorId) url.searchParams.set('major_id', String(s.majorId));
        if (s.majorTitle) {
            url.searchParams.set('major_title', s.majorTitle);
            url.searchParams.set('major', s.majorTitle);
            url.searchParams.set('professional', s.majorTitle);
        }
    }
    if (options.includeRegion !== false) {
        if (s.regionArea) {
            url.searchParams.set('region', s.regionArea);
            url.searchParams.set('region_area', s.regionArea);
        }
        const useRegionAreaOnly = Boolean(options.preferRegionArea && s.regionArea && s.regionArea !== '全国');
        if (!useRegionAreaOnly) {
            if (s.province) url.searchParams.set('province', s.province);
            if (s.city) url.searchParams.set('city', s.city);
            if (s.district) url.searchParams.set('district', s.district);
        }
    }
    if (options.includePositions !== false) {
        const hasStructuredPositionIds = Boolean(s.positionL1Ids.length || s.positionL2Ids.length || s.effectivePositionIds.length || s.positionL3Ids.length);
        if (s.positionL1Ids.length) url.searchParams.set('position_l1_ids', s.positionL1Ids.join(','));
        if (s.positionL2Ids.length) url.searchParams.set('position_l2_ids', s.positionL2Ids.join(','));
        if (s.effectivePositionIds.length) url.searchParams.set('position_ids', s.effectivePositionIds.join(','));
        if (s.positionL3Ids.length) url.searchParams.set('position_l3_ids', s.positionL3Ids.join(','));
        if (!hasStructuredPositionIds && s.positionLabel) {
            url.searchParams.set('position_titles', s.positionLabel);
            url.searchParams.set('job_titles', s.positionLabel);
            url.searchParams.set('jobs', s.positionLabel);
        }
    }
    if (options.includeGrade !== false && s.grade) {
        url.searchParams.set('grade', s.grade);
        if (s.gradeLabel) url.searchParams.set('grade_label', s.gradeLabel);
    }
}

function normalizeRegionalPolicyProvinceName(value: string): string {
    const cleaned = String(value || '').trim();
    if (!cleaned || cleaned === '全国') return '';
    return regionalPolicyProvinceAliases[cleaned] || '';
}

function resolveRegionalPolicyProvince(s: ReportSelectedContext): string {
    return (
        normalizeRegionalPolicyProvinceName(s.province) ||
        normalizeRegionalPolicyProvinceName(selectedProvince.value) ||
        normalizeRegionalPolicyProvinceName(s.regionArea) ||
        normalizeRegionalPolicyProvinceName(s.regionLabel)
    );
}

function applyRegionalPolicyScopeParams(url: URL): boolean {
    const s = currentReportContext.value;
    const province = resolveRegionalPolicyProvince(s);
    url.searchParams.delete('region');
    url.searchParams.delete('region_area');
    url.searchParams.delete('province');
    url.searchParams.delete('city');
    url.searchParams.delete('district');
    if (!province && !s.city && !s.district) return false;
    if (s.regionArea && normalizeRegionalPolicyProvinceName(s.regionArea) !== province) {
        url.searchParams.set('region', s.regionArea);
        url.searchParams.set('region_area', s.regionArea);
    }
    if (province) url.searchParams.set('province', province);
    if (s.city) url.searchParams.set('city', s.city);
    if (s.district) url.searchParams.set('district', s.district);
    return true;
}

function withReportSelectionContext(endpoint: string) {
    const url = new URL(endpoint, window.location.origin);
    applyReportSelectionParams(url);
    if (reportSelectionContext.value) url.searchParams.set('selection_context', reportSelectionContext.value);
    return url.toString();
}

function normalizeTalentDemandRankItemRows(rows: unknown): TalentDemandRankItem[] {
    if (!Array.isArray(rows)) return [];
    return rows
        .map((item, index) => {
            const row = item as Record<string, unknown>;
            const title = firstNonEmpty(row.title, row.label, row.name, row['岗位名称']);
            if (!title) return null;
            const count = Math.max(0, Number(row.count ?? row.value ?? row.demand ?? row['需求量']) || 0);
            const rank = Math.max(1, Number(row.rank ?? row['排序']) || index + 1);
            const matchScoreValue = row.match_score ?? row.score ?? row.similarity ?? row['匹配度'];
            const hasMatchScore = matchScoreValue !== undefined && matchScoreValue !== null && String(matchScoreValue).trim() !== '';
            const matchScore = hasMatchScore ? Number(matchScoreValue) : null;
            if (hasMatchScore && (!Number.isFinite(matchScore) || Number(matchScore) <= 0)) return null;
            if (count <= 0) return null;
            const positionCategoryL1 = resolveRankPositionCategory(row, 1);
            const positionCategoryL2 = resolveRankPositionCategory(row, 2);
            return {
                ...(row as Partial<TalentDemandRankItem>),
                title,
                count,
                rank,
                positionCategoryL1,
                positionCategoryL2,
                position_category_l1: positionCategoryL1,
                position_category_l2: positionCategoryL2,
                match_score: hasMatchScore ? matchScoreValue as number | string : row.match_score as number | string | undefined,
                score: row.score as number | string | undefined
            };
        })
        .filter((item): item is TalentDemandRankItem => Boolean(item));
}

function normalizeTalentDemandRankData(
    data: (Partial<TalentDemandRankData> & { chartRows?: unknown; scopeLabel?: string; jobSampleCount?: number }) | undefined,
    snapshot?: TalentDemandRankRequestSnapshot
): TalentDemandRankData {
    const rawScope = (data?.scope || {}) as Partial<TalentDemandRankData['scope']>;
    const isNationalScope = !rawScope.province && !rawScope.city && (!rawScope.region || rawScope.region === '全国');
    const scopedProvince = snapshot?.province || rawScope.province || selectedProvince.value || '全国';
    const normalizedNational = normalizeTalentDemandRankItemRows(data?.national);
    const normalizedRegional = normalizeTalentDemandRankItemRows(data?.regional);
    const chartRows = normalizeTalentDemandRankItemRows(data?.chartRows);
    const shouldUseChartRowsAsNational = snapshot?.rankScope === 'national' || isNationalScope;
    const shouldUseChartRowsAsRegional = Boolean(snapshot?.province || snapshot?.regionArea || rawScope.province || (rawScope.region && rawScope.region !== '全国'));
    const national = normalizedNational.length ? normalizedNational : (shouldUseChartRowsAsNational ? chartRows : (shouldUseChartRowsAsRegional ? [] : chartRows));
    const regional = normalizedRegional.length ? normalizedRegional : (shouldUseChartRowsAsRegional ? chartRows : []);
    return {
        generatedAt: data?.generatedAt || '',
        scope: {
            region: rawScope.region || snapshot?.regionArea || (isNationalScope && !snapshot?.province ? '全国' : null),
            province: snapshot ? (snapshot.province || (snapshot.regionArea ? '' : '全国')) : (isNationalScope ? '全国' : scopedProvince),
            city: snapshot ? null : (isNationalScope ? null : rawScope.city || selectedCity.value || null),
            major: rawScope.major || snapshot?.majorTitle || null
        },
        total: {
            nationalJobCount: typeof data?.total?.nationalJobCount === 'number'
                ? data.total.nationalJobCount
                : national.reduce((sum, item) => sum + (Number(item.count) || 0), 0),
            regionalJobCount: typeof data?.total?.regionalJobCount === 'number'
                ? data.total.regionalJobCount
                : regional.reduce((sum, item) => sum + (Number(item.count) || 0), 0)
        },
        national,
        regional,
        otherTitles: Array.isArray(data?.otherTitles)
            ? data.otherTitles.map((item, index) => {
                const row = item as Record<string, unknown>;
                const positionCategoryL1 = resolveRankPositionCategory(row, 1);
                const positionCategoryL2 = resolveRankPositionCategory(row, 2);
                return {
                    ...(item as TalentDemandOtherTitle),
                    title: firstNonEmpty(row.title, row.label, row.name, row['岗位名称']) || String((item as TalentDemandOtherTitle).title || ''),
                    nationalCount: Number(row.nationalCount ?? row.count ?? row.value ?? 0) || 0,
                    nationalRank: Number(row.nationalRank ?? row.rank ?? index + 1) || index + 1,
                    positionCategoryL1,
                    positionCategoryL2,
                    position_category_l1: positionCategoryL1,
                    position_category_l2: positionCategoryL2
                };
            })
            : [],
        selectedPositionProfiles: Array.isArray(data?.selectedPositionProfiles)
            ? data.selectedPositionProfiles.filter((profile): profile is PositionProfile => Boolean(profile))
            : [],
        requestKey: snapshot?.key || data?.requestKey || ''
    };
}

function inferMacroRegionFromProvince(province: string) {
    const normalized = regionalPolicyProvinceAliases[String(province || '').trim()] || String(province || '').trim();
    const key = provinceDataKey(normalized);
    for (const [region, provinces] of Object.entries(REPORT_MACRO_REGION_PROVINCES)) {
        if (provinces.some(item => provinceDataKey(item) === key)) return region;
    }
    return '';
}

function inferIndustryWideRegionLabel() {
    const s = reportSelection.value;
    if (s.regionArea && s.regionArea !== '全国') return s.regionArea;
    const byProvince = inferMacroRegionFromProvince(s.province || selectedProvince.value);
    if (byProvince) return byProvince;
    const city = String(s.city || selectedCity.value || s.regionLabel || '').trim();
    return CITY_TO_MACRO_REGION_HINTS[city] || CITY_TO_MACRO_REGION_HINTS[cleanRegionLabel(city)] || '';
}

function industryWideRegionScopeLabel() {
    return inferIndustryWideRegionLabel() || jobDemandScopeLabel.value || '全国';
}

function applyIndustryWideRegionParams(url: URL) {
    const region = inferIndustryWideRegionLabel();
    if (region) {
        url.searchParams.set('region', region);
        url.searchParams.set('region_area', region);
    } else {
        applyReportSelectionParams(url, {
            preferRegionArea: true,
            includeMajor: false,
            includePositions: false,
            includeGrade: false
        });
    }
    url.searchParams.delete('province');
    url.searchParams.delete('city');
    url.searchParams.delete('district');
    url.searchParams.delete('major_id');
    url.searchParams.delete('major_title');
    url.searchParams.delete('major');
    url.searchParams.delete('professional');
    url.searchParams.delete('grade');
    url.searchParams.delete('grade_label');
    url.searchParams.delete('position_ids');
    url.searchParams.delete('position_l1_ids');
    url.searchParams.delete('position_l2_ids');
    url.searchParams.delete('position_l3_ids');
    url.searchParams.delete('position_titles');
    url.searchParams.delete('job_titles');
    url.searchParams.delete('jobs');
    url.searchParams.delete('selection_context');
    url.searchParams.delete('title');
}

function applyRegionalJobDemandScopeParams(url: URL, options: { includePositionFilters?: boolean } = {}) {
    const s = reportSelection.value;
    if (s.majorId) url.searchParams.set('major_id', String(s.majorId));
    if (s.majorTitle) {
        url.searchParams.set('major_title', s.majorTitle);
        url.searchParams.set('major', s.majorTitle);
        url.searchParams.set('professional', s.majorTitle);
    }
    if (s.regionArea && s.regionArea !== '全国') {
        url.searchParams.set('region', s.regionArea);
        url.searchParams.set('region_area', s.regionArea);
        url.searchParams.delete('province');
        url.searchParams.delete('city');
        url.searchParams.delete('district');
    } else {
        if (s.province) url.searchParams.set('province', s.province);
        if (s.city) url.searchParams.set('city', s.city);
        if (s.district) url.searchParams.set('district', s.district);
    }
    if (options.includePositionFilters !== false) {
        if (s.positionL1Ids.length) url.searchParams.set('position_l1_ids', s.positionL1Ids.join(','));
        if (s.positionL2Ids.length) url.searchParams.set('position_l2_ids', s.positionL2Ids.join(','));
        if (s.effectivePositionIds.length) url.searchParams.set('position_ids', s.effectivePositionIds.join(','));
        if (s.positionL3Ids.length) url.searchParams.set('position_l3_ids', s.positionL3Ids.join(','));
        if (!s.positionL1Ids.length && !s.positionL2Ids.length && !s.effectivePositionIds.length && !s.positionL3Ids.length && s.positionLabel) {
            url.searchParams.set('position_titles', s.positionLabel);
            url.searchParams.set('job_titles', s.positionLabel);
            url.searchParams.set('jobs', s.positionLabel);
        }
    }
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

function buildTalentRankRequestSnapshot(
    limit = TALENT_RANK_FETCH_LIMIT,
    rankScope: 'selected' | 'national' = 'selected',
    options: { includeMajor?: boolean; includePositions?: boolean; forceMacroRegion?: boolean } = {}
): TalentDemandRankRequestSnapshot {
    const s = reportSelection.value;
    const includeMajor = options.includeMajor !== false;
    const includePositions = options.includePositions !== false;
    const forceMacroRegion = options.forceMacroRegion === true;
    const selectedRegionArea = String(s.regionArea || '').trim();
    const macroRegionArea = forceMacroRegion ? inferIndustryWideRegionLabel() : '';
    const province =
        normalizeRegionalPolicyProvinceName(s.province)
        || normalizeRegionalPolicyProvinceName(selectedProvince.value)
        || normalizeRegionalPolicyProvinceName(s.regionLabel)
        || String(s.province || selectedProvince.value || '').trim();
    const useNationalScope = rankScope === 'national';
    const city = useNationalScope || forceMacroRegion ? '' : String(s.city || selectedCity.value || '').trim();
    const district = useNationalScope || forceMacroRegion ? '' : String(s.district || selectedDistrict.value || '').trim();
    const shouldUseRegionArea = rankScope !== 'national' && Boolean(selectedRegionArea && selectedRegionArea !== '全国' && !province && !city && !district);
    const snapshot: TalentDemandRankRequestSnapshot = {
        limit,
        rankScope,
        includeMajor,
        includePositions,
        province: useNationalScope || forceMacroRegion || shouldUseRegionArea || province === '全国' ? '' : province,
        city,
        district,
        regionArea: useNationalScope ? '' : (macroRegionArea || selectedRegionArea),
        selectionContext: useNationalScope || !includePositions ? '' : reportSelectionContext.value,
        majorId: useNationalScope || !includeMajor ? 0 : s.majorId,
        majorTitle: useNationalScope || !includeMajor ? '' : String(s.majorTitle || '').trim(),
        grade: useNationalScope ? '' : String(s.grade || '').trim(),
        gradeLabel: useNationalScope ? '' : String(s.gradeLabel || '').trim(),
        positionLabel: useNationalScope || !includePositions ? '' : String(s.positionLabel || '').trim(),
        positionL1Ids: useNationalScope || !includePositions ? [] : [...s.positionL1Ids],
        positionL2Ids: useNationalScope || !includePositions ? [] : [...s.positionL2Ids],
        positionL3Ids: useNationalScope || !includePositions ? [] : [...s.positionL3Ids],
        effectivePositionIds: useNationalScope || !includePositions ? [] : [...s.effectivePositionIds],
        key: ''
    };
    snapshot.key = JSON.stringify({
        limit: snapshot.limit,
        rankScope: snapshot.rankScope || 'selected',
        includeMajor: snapshot.includeMajor,
        includePositions: snapshot.includePositions,
        province: snapshot.province || '全国',
        city: snapshot.city,
        district: snapshot.district,
        regionArea: snapshot.regionArea,
        selectionContext: snapshot.selectionContext,
        majorId: snapshot.majorId,
        majorTitle: snapshot.majorTitle,
        grade: snapshot.grade,
        positionLabel: snapshot.positionLabel,
        positionL1Ids: snapshot.positionL1Ids,
        positionL2Ids: snapshot.positionL2Ids,
        positionL3Ids: snapshot.positionL3Ids,
        effectivePositionIds: snapshot.effectivePositionIds
    });
    return snapshot;
}

function applyTalentRankSnapshotParams(url: URL, snapshot: TalentDemandRankRequestSnapshot) {
    if (snapshot.rankScope === 'national') {
        url.searchParams.set('scope', 'national');
        url.searchParams.set('limit', String(snapshot.limit));
        url.searchParams.set('t', String(Date.now()));
        return;
    }
    if (snapshot.majorId) url.searchParams.set('major_id', String(snapshot.majorId));
    if (snapshot.majorTitle) {
        url.searchParams.set('major_title', snapshot.majorTitle);
        url.searchParams.set('major', snapshot.majorTitle);
        url.searchParams.set('professional', snapshot.majorTitle);
    }
    if (snapshot.rankScope === 'national') {
        url.searchParams.delete('province');
        url.searchParams.delete('region');
        url.searchParams.delete('region_area');
    } else if (snapshot.province) {
        url.searchParams.set('province', snapshot.province);
    } else if (snapshot.regionArea) {
        url.searchParams.set('region', snapshot.regionArea);
        url.searchParams.set('region_area', snapshot.regionArea);
    }
    if (snapshot.city) url.searchParams.set('city', snapshot.city);
    if (snapshot.district) url.searchParams.set('district', snapshot.district);
    if (snapshot.positionL1Ids.length) url.searchParams.set('position_l1_ids', snapshot.positionL1Ids.join(','));
    if (snapshot.positionL2Ids.length) url.searchParams.set('position_l2_ids', snapshot.positionL2Ids.join(','));
    if (snapshot.effectivePositionIds.length) url.searchParams.set('position_ids', snapshot.effectivePositionIds.join(','));
    if (snapshot.positionL3Ids.length) url.searchParams.set('position_l3_ids', snapshot.positionL3Ids.join(','));
    if (!snapshot.positionL1Ids.length && !snapshot.positionL2Ids.length && !snapshot.effectivePositionIds.length && !snapshot.positionL3Ids.length && snapshot.positionLabel) {
        url.searchParams.set('position_titles', snapshot.positionLabel);
        url.searchParams.set('job_titles', snapshot.positionLabel);
        url.searchParams.set('jobs', snapshot.positionLabel);
    }
    if (snapshot.grade) {
        url.searchParams.set('grade', snapshot.grade);
        if (snapshot.gradeLabel) url.searchParams.set('grade_label', snapshot.gradeLabel);
    }
    if (snapshot.selectionContext) url.searchParams.set('selection_context', snapshot.selectionContext);
    url.searchParams.set('limit', String(snapshot.limit));
    url.searchParams.set('t', String(Date.now()));
}

async function fetchTalentDemandRank(
    snapshot = buildTalentRankRequestSnapshot(TALENT_RANK_FETCH_LIMIT),
    signal?: AbortSignal
) {
    const url = new URL(getRegionApiEndpoint('/api/talent-demand-rank'), window.location.origin);
    applyTalentRankSnapshotParams(url, snapshot);
    const response = await fetch(url.toString(), { signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = (await response.json()) as TalentDemandRankResponse;
    if (!payload.ok || !payload.data) throw new Error(payload.error || '岗位需求排名查询失败');
    const data = normalizeTalentDemandRankData(payload.data, snapshot);
    if (data.selectedPositionProfiles?.length) {
        selectedPositionProfiles.value = data.selectedPositionProfiles;
    }
    return data;
}

async function loadTalentDemandRank() {
    const snapshot = buildTalentRankRequestSnapshot(TALENT_RANK_FETCH_LIMIT, 'national');
    const requestId = ++talentRankRequestId;
    talentRankLatestRequestKey = snapshot.key;
    talentRankAbortController?.abort();
    const abortController = new AbortController();
    talentRankAbortController = abortController;
    talentRankLoading.value = true;
    talentRankError.value = '';
    try {
        const data = await fetchTalentDemandRank(snapshot, abortController.signal);
        if (requestId === talentRankRequestId && talentRankLatestRequestKey === snapshot.key) {
            if (talentRankDataHasDisplayRows(data)) {
                talentRankData.value = data;
                talentRankNonEmptyCache.set(snapshot.key, data);
                talentRankError.value = '';
            } else {
                const cachedData = talentRankNonEmptyCache.get(snapshot.key);
                const currentData = talentRankData.value;
                const reusableData = cachedData && talentRankDataHasDisplayRows(cachedData)
                    ? cachedData
                    : (currentData?.requestKey === snapshot.key && talentRankDataHasDisplayRows(currentData) ? currentData : null);
                if (reusableData) {
                    talentRankData.value = reusableData;
                    talentRankError.value = '';
                } else {
                    talentRankData.value = data;
                    talentRankError.value = '';
                }
            }
        }
    } catch (error) {
        if ((error as { name?: string })?.name === 'AbortError') return;
        if (requestId === talentRankRequestId && talentRankLatestRequestKey === snapshot.key) {
            talentRankError.value = normalizeWorkflowError(error);
            const cachedData = talentRankNonEmptyCache.get(snapshot.key);
            if (cachedData && talentRankDataHasDisplayRows(cachedData)) talentRankData.value = cachedData;
        }
    } finally {
        if (requestId === talentRankRequestId && talentRankLatestRequestKey === snapshot.key) {
            if (talentRankAbortController === abortController) talentRankAbortController = null;
            talentRankLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadJobGroupProvinceRank() {
    const snapshot = buildTalentRankRequestSnapshot(TALENT_RANK_FETCH_LIMIT, 'selected', {
        includeMajor: false,
        includePositions: true,
        forceMacroRegion: true
    });
    const requestId = ++jobGroupRankRequestId;
    jobGroupRankLoading.value = true;
    jobGroupRankError.value = '';
    try {
        const data = await fetchTalentDemandRank(snapshot);
        if (requestId === jobGroupRankRequestId) {
            jobGroupRankData.value = data;
            jobGroupRankError.value = '';
        }
    } catch (error) {
        if (requestId === jobGroupRankRequestId) {
            jobGroupRankError.value = normalizeWorkflowError(error);
            jobGroupRankData.value = null;
        }
    } finally {
        if (requestId === jobGroupRankRequestId) {
            jobGroupRankLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadRegionalAllJobRank() {
    const snapshot = buildTalentRankRequestSnapshot(TALENT_RANK_FETCH_LIMIT, 'selected', {
        includeMajor: false,
        includePositions: false,
        forceMacroRegion: true
    });
    const requestId = ++regionalAllJobRankRequestId;
    regionalAllJobRankLoading.value = true;
    regionalAllJobRankError.value = '';
    try {
        const data = await fetchTalentDemandRank(snapshot);
        if (requestId === regionalAllJobRankRequestId) {
            regionalAllJobRankData.value = data;
            regionalAllJobRankError.value = '';
        }
    } catch (error) {
        if (requestId === regionalAllJobRankRequestId) {
            regionalAllJobRankError.value = normalizeWorkflowError(error);
            regionalAllJobRankData.value = null;
        }
    } finally {
        if (requestId === regionalAllJobRankRequestId) {
            regionalAllJobRankLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadRegionalJobDemandScope() {
    const requestId = ++regionalJobDemandScopeRequestId;
    regionalJobDemandScopeLoading.value = true;
    regionalJobDemandScopeError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/regional-job-demand-scope'), window.location.origin);
        applyRegionalJobDemandScopeParams(url, { includePositionFilters: false });
        url.searchParams.set('limit', String(TALENT_RANK_DISPLAY_LIMIT));
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as RegionalJobDemandScopeResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '区域范围岗位需求查询失败');
        if (requestId === regionalJobDemandScopeRequestId) {
            regionalJobDemandScopeData.value = normalizeRegionalJobDemandScopeData(payload.data);
            regionalJobDemandScopeError.value = '';
        }
    } catch (error) {
        if (requestId === regionalJobDemandScopeRequestId) {
            regionalJobDemandScopeError.value = normalizeWorkflowError(error);
            regionalJobDemandScopeData.value = null;
        }
    } finally {
        if (requestId === regionalJobDemandScopeRequestId) {
            regionalJobDemandScopeLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadProvinceOptions() {
    regionOptionsLoading.value = true;
    try {
        const items = await fetchRegionJson<string>('/api/region/provinces');
        provinceOptions.value = items.length ? items : fallbackProvinceOptions;
    } catch (error) {
        console.warn('省份选项加载失败，使用兜底列表', error);
        provinceOptions.value = fallbackProvinceOptions;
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
        console.warn('城市选项加载失败', error);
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
        console.warn('区县选项加载失败', error);
        districtOptions.value = [];
    } finally {
        regionOptionsLoading.value = false;
    }
}

async function handleProvinceChange() {
    selectedCity.value = '';
    selectedDistrict.value = '';
    selectedSalaryProvince.value = selectedProvince.value;
    districtOptions.value = [];
    await Promise.all([
        loadCityOptions(),
        loadTalentDemandRank(),
        loadJobGroupProvinceRank(),
        loadRegionalAllJobRank(),
        loadRegionalJobDemandScope(),
        loadEducationDistribution(),
        loadExperienceDistribution(),
        loadExperienceDistributionRows(),
        loadSalaryDistribution(),
        loadSalaryStackedDistribution()
    ]);
}

async function handleCityChange() {
    selectedDistrict.value = '';
    await Promise.all([loadTalentDemandRank(), loadJobGroupProvinceRank(), loadRegionalAllJobRank(), loadRegionalJobDemandScope(), loadEducationDistribution(), loadExperienceDistributionRows()]);
}

async function loadLiveMacroBackground(refresh = false) {
    const endpoint = getMacroBackgroundEndpoint();
    livePolicyLoading.value = true;
    livePolicyError.value = '';
    regionalPolicyBackground.value = '';
    regionalPolicySources.value = [];
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url);
        applyRegionalPolicyScopeParams(url);
        url.searchParams.set('refresh', refresh ? '1' : '0');
        url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'Policy service failed');
        liveMacroParagraphs.value = payload.data?.paragraphs || [];
        liveMacroPolicyTables.value = normalizePolicyTablesFromPayload(payload.data || {});
        syncRegionalPolicyBackgroundFromPayload(payload.data || {});
        await loadRegionalPolicyBackground();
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
    regionalPolicyBackground.value = '';
    regionalPolicySources.value = [];
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url);
        applyRegionalPolicyScopeParams(url);
        url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'Policy store service failed');
        const data = payload.data || {};
        liveMacroParagraphs.value = data.paragraphs || [];
        liveMacroPolicyTables.value = normalizePolicyTablesFromPayload(data);
        syncRegionalPolicyBackgroundFromPayload(data);
        await loadRegionalPolicyBackground();
    } catch (error) {
        livePolicyError.value = normalizeWorkflowError(error);
        await loadRegionalPolicyBackground();
    } finally {
        livePolicyLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadRegionalPolicyBackground() {
    const endpoint = getRegionalPolicyBackgroundEndpoint();
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url);
        if (!applyRegionalPolicyScopeParams(url)) {
            regionalPolicyBackground.value = '';
            regionalPolicySources.value = [];
            livePolicyError.value = livePolicyError.value || '区域背景按省份生成，请从选择页选择省份或可识别到省份的城市后生成报告。';
            nextTick(updateActiveSection);
            return;
        }
        url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'Regional policy background service failed');
        syncRegionalPolicyBackgroundFromPayload(payload);
    } catch (error) {
        if (!regionalPolicyBackground.value) {
            livePolicyError.value = livePolicyError.value || normalizeWorkflowError(error);
        }
    } finally {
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

function normalizeSampleChainDistribution(data: SampleDistributionData | null): IndustryChainData | null {
    if (!data) return null;
    const summaryRows = (data.chainDistribution || data.industryChainRows || [])
        .map(item => ({
            layer: String(item.layer || '').trim() || '未标注',
            count: Number(item.count || 0),
            percent: Number(item.percent || 0)
        }))
        .filter(item => Number.isFinite(item.count) && item.count >= 0);
    const detailRows = [
        ...(data.chainCategoryRows || []),
        ...(data.chainIndustryRows || []),
        ...(data.industryChainRows || []),
        ...(data.chainDistribution || []),
        ...(data.categoryRows || []),
        ...(data.industryRows || [])
    ]
        .map(item => {
            const name = String(item.category || item.industry || item.name || item.label || item.type || item.segment || '').trim();
            return {
                layer: String(item.layer || '').trim() || '未标注',
                name,
                count: Number(item.count || 0),
                percent: Number(item.percent || 0),
                companies: normalizeSampleChainCompanies(item)
            };
        })
        .filter(item => item.name && item.layer !== '未标注' && Number.isFinite(item.count) && item.count >= 0);
    if (!detailRows.length) return null;
    const physicalTotal = Number(data.enterpriseTotal || data.total || 0);
    const detailLayerTotal = detailRows.reduce((sum, item) => sum + item.count, 0);
    const layerTotal = Number(data.chainTotal || 0) || summaryRows.reduce((sum, item) => sum + item.count, 0) || detailLayerTotal;
    const unknownCount = Number(data.unknownChainCount || summaryRows.find(item => item.layer === '未标注')?.count || 0);
    const summaryMap = new Map(summaryRows.map(item => [item.layer, item]));
    const detailGroups = new Map<string, typeof detailRows>();
    detailRows.forEach(item => {
        const list = detailGroups.get(item.layer) || [];
        list.push(item);
        detailGroups.set(item.layer, list);
    });
    const layerOrder = ['上游', '中游', '下游'];
    const layers = Array.from(detailGroups.entries())
        .sort(([a], [b]) => {
            const ai = layerOrder.indexOf(a);
            const bi = layerOrder.indexOf(b);
            if (ai !== -1 || bi !== -1) return (ai === -1 ? layerOrder.length : ai) - (bi === -1 ? layerOrder.length : bi);
            return a.localeCompare(b, 'zh-CN');
        })
        .map(([layer, items]) => {
            const summary = summaryMap.get(layer);
            const itemTotal = items.reduce((sum, item) => sum + item.count, 0);
            const count = Number(summary?.count || 0) || itemTotal;
            return {
                key: layer,
                title: layer,
                count,
                percent: layerTotal ? Number(((count * 100) / layerTotal).toFixed(2)) : Number(summary?.percent || 0),
                items: items
                    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, 'zh-CN'))
                    .map(item => ({
                        name: item.name,
                        count: item.count,
                        companies: item.companies
                    }))
            };
        });
    return {
        generatedAt: data.generatedAt || '',
        totalCount: layerTotal,
        physicalTotalCount: physicalTotal,
        unknownCount,
        countingNote: `产业链品类明细来自当前所选区域 /api/sample-distribution 返回的 category/industry rows；多环节企业可能重复计入。`,
        layers
    };
}

function normalizeSampleChainCompanies(item: SampleChainDistribution): string[] {
    const raw = item.companies || item.companySamples || item.sampleCompanies || item.company_names || item.company || [];
    const values = Array.isArray(raw) ? raw : String(raw).split(/[、,，;；]/u);
    return values
        .map(value => String(value || '').trim())
        .filter(Boolean)
        .slice(0, 6);
}

function syncIndustryChainFromSampleDistribution(data: SampleDistributionData | null) {
    const normalized = normalizeSampleChainDistribution(data);
    industryChainData.value = normalized;
    if (!normalized) {
        activeIndustryChainLayer.value = '';
        return;
    }
    if (!normalized.layers.some(layer => layer.key === activeIndustryChainLayer.value)) {
        activeIndustryChainLayer.value = normalized.layers[0]?.key || '';
    }
}

async function loadIndustryChain(refresh = false) {
    const endpoint = getIndustryChainEndpoint();
    industryChainLoading.value = true;
    industryChainError.value = '';
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url);
        url.searchParams.set('refresh', refresh ? '1' : '0');
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as IndustryChainResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '产业链数据查询失败');
        industryChainData.value = payload.data;
        if (!payload.data.layers.some(layer => layer.key === activeIndustryChainLayer.value)) {
            activeIndustryChainLayer.value = payload.data.layers[0]?.key || '';
        }
    } catch (error) {
        industryChainError.value = normalizeWorkflowError(error);
        if (!industryChainData.value && !hasEntranceRegionFilter.value) {
            industryChainData.value = fallbackIndustryChainData;
            if (!fallbackIndustryChainData.layers.some(layer => layer.key === activeIndustryChainLayer.value)) {
                activeIndustryChainLayer.value = fallbackIndustryChainData.layers[0]?.key || '';
            }
        } else if (hasEntranceRegionFilter.value) {
            industryChainData.value = null;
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
    void loadEducationStackedDistribution();
    try {
        const url = new URL(getRegionApiEndpoint('/api/education-distribution'), window.location.origin);
        applyIndustryWideRegionParams(url);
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
                educationDistributionData.value = hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackEducationDistribution;
            }
        }
    } finally {
        if (requestId === educationDistributionRequestId) {
            educationDistributionLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadEducationStackedDistribution() {
    const requestId = ++educationStackedDistributionRequestId;
    educationStackedDistributionLoading.value = true;
    educationStackedDistributionError.value = '';
    try {
        const s = reportSelection.value;
        const url = new URL(getRegionApiEndpoint('/api/education-distribution'), window.location.origin);
        applyReportSelectionParams(url, { preferRegionArea: true });
        if (reportSelectionContext.value) url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as EducationDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '按岗位拆分学历层次结构查询失败');
        if (requestId === educationStackedDistributionRequestId) {
            educationStackedDistributionData.value = payload.data;
        }
    } catch (error) {
        if (requestId === educationStackedDistributionRequestId) {
            educationStackedDistributionError.value = normalizeWorkflowError(error);
            educationStackedDistributionData.value = null;
        }
    } finally {
        if (requestId === educationStackedDistributionRequestId) {
            educationStackedDistributionLoading.value = false;
            nextTick(renderStackedDistributionCharts);
        }
    }
}

async function loadExperienceDistribution() {
    const requestId = ++experienceDistributionRequestId;
    experienceDistributionLoading.value = true;
    experienceDistributionError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/experience-distribution'), window.location.origin);
        applyIndustryWideRegionParams(url);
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
                experienceDistributionData.value = hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackExperienceDistribution;
            }
        }
    } finally {
        if (requestId === experienceDistributionRequestId) {
            experienceDistributionLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadExperienceDistributionRows() {
    const requestId = ++experienceRowsRequestId;
    experienceRowsLoading.value = true;
    experienceRowsError.value = '';
    try {
        const s = reportSelection.value;
        const url = new URL(getRegionApiEndpoint('/api/experience-distribution'), window.location.origin);
        applyReportSelectionParams(url, { preferRegionArea: true });
        if (reportSelectionContext.value) url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as EducationDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '人才经验要求按岗位拆分查询失败');
        if (requestId === experienceRowsRequestId) {
            experienceRowsData.value = Array.isArray(payload.data.rows) ? payload.data.rows : [];
        }
    } catch (error) {
        if (requestId === experienceRowsRequestId) {
            experienceRowsError.value = normalizeWorkflowError(error);
        }
    } finally {
        if (requestId === experienceRowsRequestId) {
            experienceRowsLoading.value = false;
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
        applyReportSelectionParams(url, { preferRegionArea: true });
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
        applyReportSelectionParams(url, { preferRegionArea: true });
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
        applyReportSelectionParams(url, { preferRegionArea: true });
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

function extractSectionApiData(payload: SectionApiResponse | SectionApiData): SectionApiData {
    const body = isPlainRecord((payload as SectionApiResponse).data) ? (payload as SectionApiResponse).data : payload;
    return isPlainRecord(body) ? body : {};
}

async function fetchSectionApiData(path: string, params: Record<string, string | number | undefined>) {
    const url = new URL(getRegionApiEndpoint(path), window.location.origin);
    applyReportSelectionParams(url);
    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== '') url.searchParams.set(key, String(value));
    });
    url.searchParams.set('t', String(Date.now()));
    const response = await fetch(url.toString());
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = (await response.json()) as SectionApiResponse;
    if ((payload.ok === false || payload.success === false) && payload.error) throw new Error(payload.error);
    return extractSectionApiData(payload);
}

async function loadCourseExtensionData() {
    courseExtensionLoading.value = true;
    courseExtensionError.value = '';
    try {
        courseExtensionData.value = await fetchSectionApiData('/api/section-curriculum', {
            major: courseExtensionMajorOption.value?.title || '全专业'
        });
    } catch (error) {
        courseExtensionError.value = normalizeWorkflowError(error);
        courseExtensionData.value = null;
    } finally {
        courseExtensionLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadIndustryCoopData() {
    industryCoopLoading.value = true;
    industryCoopError.value = '';
    try {
        industryCoopData.value = await fetchSectionApiData('/api/section-industry-coop', {
            province: industryCoopProvince.value || '全国'
        });
    } catch (error) {
        industryCoopError.value = normalizeWorkflowError(error);
        industryCoopData.value = null;
    } finally {
        industryCoopLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadCertificateSystemData() {
    certificateSystemLoading.value = true;
    certificateSystemError.value = '';
    try {
        certificateSystemData.value = await fetchSectionApiData('/api/section-certificate', {
            major: certificateSystemMajorOption.value?.title || '全专业'
        });
    } catch (error) {
        certificateSystemError.value = normalizeWorkflowError(error);
        certificateSystemData.value = null;
    } finally {
        certificateSystemLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadSalaryDistribution() {
    const requestId = ++salaryDistributionRequestId;
    salaryDistributionLoading.value = true;
    salaryDistributionError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/salary-distribution'), window.location.origin);
        selectedSalaryProvince.value = reportSelection.value.regionArea || reportSelection.value.province || selectedProvince.value;
        applyIndustryWideRegionParams(url);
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
                salaryDistributionData.value = hasEntranceRegionFilter.value ? emptyDistributionData() : fallbackSalaryDistribution;
            }
        }
    } finally {
        if (requestId === salaryDistributionRequestId) {
            salaryDistributionLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadSalaryStackedDistribution() {
    const requestId = ++salaryStackedDistributionRequestId;
    salaryStackedDistributionLoading.value = true;
    salaryStackedDistributionError.value = '';
    try {
        const s = reportSelection.value;
        const url = new URL(getRegionApiEndpoint('/api/salary-distribution'), window.location.origin);
        applyReportSelectionParams(url, { preferRegionArea: true });
        if (reportSelectionContext.value) url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as EducationDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '按岗位拆分薪资区间查询失败');
        if (requestId === salaryStackedDistributionRequestId) {
            salaryStackedDistributionData.value = payload.data;
        }
    } catch (error) {
        if (requestId === salaryStackedDistributionRequestId) {
            salaryStackedDistributionError.value = normalizeWorkflowError(error);
            salaryStackedDistributionData.value = null;
        }
    } finally {
        if (requestId === salaryStackedDistributionRequestId) {
            salaryStackedDistributionLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadSalaryTier() {
    salaryTierLoading.value = true;
    salaryTierError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/salary-tier'), window.location.origin);
        applyReportSelectionParams(url, { includeRegion: false });
        if (selectedSalaryProvince.value) url.searchParams.set('province', selectedSalaryProvince.value);
        if (reportSelection.value.city) url.searchParams.set('city', reportSelection.value.city);
        if (reportSelection.value.district) url.searchParams.set('district', reportSelection.value.district);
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

function sampleSituationRequestKey(data: SampleDistributionData | null) {
    const s = reportSelection.value;
    return JSON.stringify({
        regionArea: s.regionArea,
        province: s.province,
        city: s.city,
        district: s.district,
        majorId: s.majorId,
        majorTitle: s.majorTitle,
        grade: s.grade,
        positionLabel: s.positionLabel,
        positionL1Ids: s.positionL1Ids,
        positionL2Ids: s.positionL2Ids,
        positionIds: s.effectivePositionIds,
        total: data?.total || 0,
        generatedAt: data?.generatedAt || ''
    });
}

function getSampleSituationRequestEndpoints() {
    const endpoints = getSampleSituationEndpoints();
    if (!sampleSituationResolvedEndpoint) return endpoints;
    return [
        sampleSituationResolvedEndpoint,
        ...endpoints.filter(endpoint => endpoint !== sampleSituationResolvedEndpoint)
    ];
}

function isSampleSituationEndpointUnavailable(error: unknown) {
    const message = error instanceof Error ? error.message : String(error);
    const normalized = message.toLowerCase();
    return normalized.includes('http 404') || normalized.includes('not found');
}

function normalizeSampleSituationAnalysisError(error: unknown) {
    const message = normalizeWorkflowError(error);
    const normalized = message.toLowerCase();
    if (normalized.includes('http 404') || normalized.includes('not found')) {
        return '样本情况说明服务暂不可用，当前图表已按所选区域样本数据展示。';
    }
    if (message.startsWith('样本情况说明')) return message;
    return `样本情况说明生成失败：${message}`;
}

async function requestSampleSituationAnalysis(endpoint: string, data: SampleDistributionData | null) {
    const url = new URL(endpoint, window.location.origin);
    applyReportSelectionParams(url);
    if (reportSelectionContext.value) url.searchParams.set('selection_context', reportSelectionContext.value);
    url.searchParams.set('t', String(Date.now()));
    const response = await fetch(url.toString(), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({
            selection: reportSelection.value,
            selectionContext: reportSelectionContext.value,
            sampleDistribution: data
        })
    });
    const rawText = await response.text();
    let payload: SampleSituationAnalysisResponse = {};
    try {
        payload = rawText ? JSON.parse(rawText) as SampleSituationAnalysisResponse : {};
    } catch {
        payload = { ok: false, error: rawText.slice(0, 120) };
    }
    if (!response.ok || payload.ok === false || payload.success === false) {
        throw new Error(payload.error || payload.message || `HTTP ${response.status}`);
    }
    return payload;
}

async function loadSampleSituationAnalysis(data: SampleDistributionData | null) {
    const requestKey = sampleSituationRequestKey(data);
    if (sampleSituationAnalysisLatestKey === requestKey && (sampleSituationAnalysisLoading.value || sampleSituationAnalysisData.value?.content)) return;
    const requestId = ++sampleSituationAnalysisRequestId;
    sampleSituationAnalysisLatestKey = requestKey;
    sampleSituationAnalysisLoading.value = true;
    sampleSituationAnalysisError.value = '';
    sampleSituationAnalysisData.value = null;
    try {
        let payload: SampleSituationAnalysisResponse | null = null;
        let lastError: unknown = null;
        for (const endpoint of getSampleSituationRequestEndpoints()) {
            try {
                payload = await requestSampleSituationAnalysis(endpoint, data);
                sampleSituationResolvedEndpoint = endpoint;
                lastError = null;
                break;
            } catch (error) {
                lastError = error;
                if (!isSampleSituationEndpointUnavailable(error)) throw error;
            }
        }
        if (!payload) {
            sampleSituationResolvedEndpoint = '';
            throw lastError || new Error('样本情况说明接口暂未就绪');
        }
        const normalized = normalizeSampleSituationAnalysisData(payload);
        if (!normalized) throw new Error('样本情况说明接口暂未返回内容');
        if (requestId === sampleSituationAnalysisRequestId && sampleSituationAnalysisLatestKey === requestKey) {
            sampleSituationAnalysisData.value = normalized;
        }
    } catch (error) {
        if (requestId === sampleSituationAnalysisRequestId && sampleSituationAnalysisLatestKey === requestKey) {
            sampleSituationAnalysisError.value = normalizeSampleSituationAnalysisError(error);
        }
    } finally {
        if (requestId === sampleSituationAnalysisRequestId && sampleSituationAnalysisLatestKey === requestKey) {
            sampleSituationAnalysisLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadSampleDistribution() {
    const endpoint = getSampleDistributionEndpoint();
    sampleDistributionLoading.value = true;
    industryChainLoading.value = true;
    sampleDistributionError.value = '';
    industryChainError.value = '';
    sampleDistributionData.value = null;
    enterpriseTypeScopeData.value = null;
    industryChainData.value = null;
    enterpriseDistributionChainData.value = [];
    activeIndustryChainLayer.value = '';
    sampleSituationAnalysisRequestId += 1;
    sampleSituationAnalysisLatestKey = '';
    sampleSituationAnalysisData.value = null;
    sampleSituationAnalysisError.value = '';
    sampleSituationAnalysisLoading.value = true;
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as SampleDistributionResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '样本分布查询失败');
        sampleDistributionData.value = payload.data;
        enterpriseTypeScopeData.value = await loadEnterpriseTypeScopeDistribution(endpoint).catch(() => payload.data || null);
        const chainRows = normalizeEnterpriseDistributionChainRows(payload.data);
        if (chainRows.length) {
            enterpriseDistributionChainData.value = chainRows;
        } else {
            await loadEnterpriseDistributionChain(endpoint).catch(() => {
                enterpriseDistributionChainData.value = [];
            });
        }
        syncIndustryChainFromSampleDistribution(payload.data);
        if (!industryChainData.value) industryChainError.value = `${selectedSampleRegionLabel.value}产业链分布暂未返回数据。`;
        void loadSampleSituationAnalysis(payload.data);
    } catch (error) {
        sampleDistributionError.value = normalizeWorkflowError(error);
        industryChainError.value = sampleDistributionError.value;
        if (hasEntranceRegionFilter.value) sampleDistributionData.value = null;
        industryChainData.value = null;
        enterpriseDistributionChainData.value = [];
        sampleSituationAnalysisData.value = null;
        sampleSituationAnalysisError.value = '样本分布数据暂不可用';
        sampleSituationAnalysisLoading.value = false;
    } finally {
        sampleDistributionLoading.value = false;
        industryChainLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadEnterpriseTypeScopeDistribution(endpoint = getSampleDistributionEndpoint()) {
    const s = reportSelection.value;
    if (!s.province) return sampleDistributionData.value;
    const url = new URL(endpoint, window.location.origin);
    applyReportSelectionParams(url, { includeMajor: false, includePositions: false, includeGrade: false });
    url.searchParams.delete('city');
    url.searchParams.delete('district');
    url.searchParams.set('province', s.province);
    if (s.regionArea) {
        url.searchParams.set('region', s.regionArea);
        url.searchParams.set('region_area', s.regionArea);
    }
    url.searchParams.set('t', String(Date.now()));
    const response = await fetch(url.toString());
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = (await response.json()) as SampleDistributionResponse;
    if (!payload.ok || !payload.data) throw new Error(payload.error || '省级企业类型分布查询失败');
    return payload.data;
}

function buildEnterpriseDistributionChainScopes() {
    const s = reportSelection.value;
    const scopes: Array<{ key: string; label: string; params: Record<string, string> }> = [
        { key: 'national', label: '全国', params: {} }
    ];
    if (s.regionArea && s.regionArea !== '全国') {
        scopes.push({ key: 'region-area', label: `${s.regionArea}大区`, params: { region: s.regionArea, region_area: s.regionArea } });
    }
    if (s.province) {
        scopes.push({
            key: 'province',
            label: s.province,
            params: {
                ...(s.regionArea ? { region: s.regionArea, region_area: s.regionArea } : {}),
                province: s.province
            }
        });
    }
    if (s.city) {
        scopes.push({
            key: 'city',
            label: cleanRegionLabel(s.city),
            params: {
                ...(s.regionArea ? { region: s.regionArea, region_area: s.regionArea } : {}),
                ...(s.province ? { province: s.province } : {}),
                city: s.city
            }
        });
    }
    if (s.district) {
        scopes.push({
            key: 'district',
            label: cleanRegionLabel(s.district),
            params: {
                ...(s.regionArea ? { region: s.regionArea, region_area: s.regionArea } : {}),
                ...(s.province ? { province: s.province } : {}),
                ...(s.city ? { city: s.city } : {}),
                district: s.district
            }
        });
    }
    return scopes;
}

function normalizeEnterpriseDistributionChainRows(data: SampleDistributionData | null | undefined): EnterpriseDistributionChainItem[] {
    const selectionPathRows = Array.isArray(data?.selectionPathRows) ? data.selectionPathRows : [];
    const rows = selectionPathRows.length ? selectionPathRows : (Array.isArray(data?.chartRows) ? data.chartRows : []);
    return rows
        .map((row, index) => {
            const label = String(row.label || row.province || row.region || '').trim();
            const count = Number(row.count ?? 0);
            if (!label || !Number.isFinite(count)) return null;
            return {
                key: row.scopeType || `${label}-${index}`,
                label,
                count,
                scopeType: row.scopeType
            };
        })
        .filter((row): row is EnterpriseDistributionChainItem => Boolean(row));
}

async function fetchEnterpriseDistributionCount(endpoint: string, params: Record<string, string>) {
    const url = new URL(endpoint, window.location.origin);
    applyReportSelectionParams(url, { includeRegion: false });
    Object.entries(params).forEach(([key, value]) => {
        if (value) url.searchParams.set(key, value);
    });
    url.searchParams.set('t', String(Date.now()));
    const response = await fetch(url.toString());
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = (await response.json()) as SampleDistributionResponse;
    if (!payload.ok || !payload.data) throw new Error(payload.error || '样本分布查询失败');
    return Number(payload.data.total || 0);
}

async function loadEnterpriseDistributionChain(endpoint = getSampleDistributionEndpoint()) {
    const scopes = buildEnterpriseDistributionChainScopes();
    const rows = await Promise.all(scopes.map(async scope => ({
        key: scope.key,
        label: scope.label,
        count: await fetchEnterpriseDistributionCount(endpoint, scope.params).catch(() => 0),
        scopeType: scope.key
    })));
    enterpriseDistributionChainData.value = rows;
}

function normalizeIndustryScaleSources(...values: unknown[]): string[] {
    const sources: string[] = [];
    const push = (value: unknown) => {
        if (!value) return;
        if (Array.isArray(value)) {
            value.forEach(push);
            return;
        }
        if (typeof value === 'object') {
            const record = value as Record<string, unknown>;
            const text = firstNonEmpty(record.title, record.name, record.source, record.url, record.link);
            if (text) sources.push(text);
            return;
        }
        const text = String(value).trim();
        if (text) sources.push(text);
    };
    values.forEach(push);
    return Array.from(new Set(sources)).slice(0, 6);
}

function normalizeSampleSituationAnalysisData(payload: SampleSituationAnalysisResponse): SampleSituationAnalysisData | null {
    const data = payload.data || {};
    const content = firstNonEmpty(data.content, data.paragraph, data.analysis, payload.content, payload.paragraph, payload.analysis);
    if (!content) return null;
    return {
        content,
        sources: normalizeIndustryScaleSources(data.sources, data.source, data.references, data.citations, payload.sources, payload.source, payload.references, payload.citations),
        generatedAt: data.generatedAt || payload.generatedAt,
        fallback: Boolean(data.fallback ?? payload.fallback)
    };
}

function normalizeScenarioParagraphs(...values: unknown[]): string[] {
    const paragraphs: string[] = [];
    const push = (value: unknown) => {
        if (!value) return;
        if (Array.isArray(value)) {
            value.forEach(push);
            return;
        }
        const text = String(value || '').trim();
        if (!text) return;
        text.split(/\n+/).map(item => item.trim()).filter(Boolean).forEach(item => paragraphs.push(item));
    };
    values.forEach(push);
    return Array.from(new Set(paragraphs));
}

function normalizeProvinceApplicationScenarioRows(...values: unknown[]) {
    const rows: ProvinceApplicationScenariosData['rows'] = [];
    const seen = new Set<string>();
    values.forEach(value => {
        if (!Array.isArray(value)) return;
        value.forEach((item, index) => {
            if (!item || typeof item !== 'object') return;
            const record = item as Record<string, unknown>;
            const localIndustry = firstNonEmpty(record.localIndustry, record.local_industry, record.industry, record.local, record['本地产业']);
            const enablement = firstNonEmpty(record.enablement, record.lowAltitudeEnablement, record.low_altitude_enablement, record.technology, record['低空技术赋能点']);
            const demandJobs = firstNonEmpty(record.demandJobs, record.demand_jobs, record.jobs, record.positions, record['需求岗位']);
            if (!localIndustry && !enablement && !demandJobs) return;
            const sequence = firstNonEmpty(record.sequence, record.seq, record.index, record['序号']) || index + 1;
            const dedupeKey = [sequence, localIndustry, enablement, demandJobs]
                .map(valuePart => String(valuePart || '').trim())
                .join('|');
            if (seen.has(dedupeKey)) return;
            seen.add(dedupeKey);
            rows.push({
                sequence,
                localIndustry,
                enablement,
                demandJobs
            });
        });
    });
    return rows;
}

function normalizeProvinceApplicationScenariosData(payload: ProvinceApplicationScenariosResponse, requestedProvince: string): ProvinceApplicationScenariosData | null {
    const data = (payload.data || {}) as Record<string, unknown>;
    const paragraphs = normalizeScenarioParagraphs(
        data.paragraphs,
        data.content,
        data.text,
        data.summary,
        payload.paragraphs,
        payload.content,
        payload.text,
        payload.summary
    );
    const rows = normalizeProvinceApplicationScenarioRows(
        data.rows,
        data.scenarios,
        data.items,
        payload.rows,
        payload.scenarios,
        payload.items
    );
    if (!paragraphs.length && !rows.length) return null;
    return {
        province: firstNonEmpty(data.province, payload.province, requestedProvince) || requestedProvince,
        paragraphs,
        rows,
        source: data.source || payload.source,
        generatedAt: firstNonEmpty(data.generatedAt, payload.generatedAt)
    };
}

function normalizeIndustryScaleApiData(payload: IndustryScaleApiResponse): IndustryScaleApiData | null {
    const data = payload.data || {};
    const content = firstNonEmpty(data.content, data.dataDescription, data.data_description, payload.content);
    const analysis = firstNonEmpty(data.analysis, data.summary, payload.analysis);
    if (!content && !analysis) return null;
    return {
        content,
        analysis,
        sources: normalizeIndustryScaleSources(data.sources, data.source, data.references, data.citation, data.citations, payload.sources, payload.source),
        scope: data.scope,
        filter: data.filter,
        generatedAt: data.generatedAt
    };
}

function normalizeNationalDemandAnalysisData(payload: NationalDemandAnalysisResponse): NationalDemandAnalysisData | null {
    const data = payload.data || {};
    const content = firstNonEmpty(data.content, data.paragraph, data.analysis, payload.content, payload.paragraph, payload.analysis);
    if (!content) return null;
    return {
        content,
        sources: normalizeIndustryScaleSources(data.sources, data.source, data.references, data.citations, payload.sources, payload.source, payload.references, payload.citations),
        fallback: Boolean(data.fallback ?? payload.fallback),
        generatedAt: data.generatedAt || payload.generatedAt
    };
}

async function loadIndustryScaleApiContent() {
    industryScaleApiLoading.value = true;
    industryScaleApiError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/industry-scale'), window.location.origin);
        applyReportSelectionParams(url);
        url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as IndustryScaleApiResponse;
        if (payload.ok === false || payload.success === false) throw new Error(payload.error || payload.message || '产业规模内容生成失败');
        industryScaleApiData.value = normalizeIndustryScaleApiData(payload);
        if (!industryScaleApiData.value) {
            throw new Error('产业规模接口未返回有效正文');
        }
    } catch (error) {
        industryScaleApiError.value = normalizeWorkflowError(error);
        industryScaleApiData.value = null;
    } finally {
        industryScaleApiLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadNationalDemandAnalysis() {
    nationalDemandAnalysisLoading.value = true;
    nationalDemandAnalysisError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/talent-demand-national-analysis'), window.location.origin);
        url.searchParams.set('scope', 'national');
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as NationalDemandAnalysisResponse;
        if (payload.ok === false || payload.success === false) throw new Error(payload.error || payload.message || '全国人才需求分布分析生成失败');
        nationalDemandAnalysisData.value = normalizeNationalDemandAnalysisData(payload);
        if (!nationalDemandAnalysisData.value) nationalDemandAnalysisError.value = '全国人才需求分布分析暂未生成';
    } catch (error) {
        nationalDemandAnalysisError.value = normalizeWorkflowError(error);
        nationalDemandAnalysisData.value = null;
    } finally {
        nationalDemandAnalysisLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadRegionalIndustryMap() {
    const endpoint = getRegionalIndustryMapEndpoint();
    regionalIndustryMapLoading.value = true;
    regionalIndustryMapError.value = '';
    nextTick(renderRegionalIndustryMapInline);
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as RegionalIndustryMapResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '区域产业地图数据查询失败');
        regionalIndustryMapData.value = payload.data;
    } catch (error) {
        regionalIndustryMapError.value = normalizeWorkflowError(error);
        if (hasEntranceRegionFilter.value) regionalIndustryMapData.value = null;
    } finally {
        regionalIndustryMapLoading.value = false;
        nextTick(renderRegionalIndustryMapInline);
    }
}

async function loadRegionalIndustryScopedMap() {
    const s = reportSelection.value;
    const province = normalizeProvinceNameForMap(s.province);
    if (!province) {
        regionalIndustryScopedMapData.value = null;
        regionalIndustryScopedMapError.value = '';
        return;
    }
    const endpoint = getRegionalIndustryMapEndpoint();
    regionalIndustryScopedMapLoading.value = true;
    regionalIndustryScopedMapError.value = '';
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url, { includeRegion: false });
        url.searchParams.set('province', province);
        if (!s.regionArea) url.searchParams.set('region_area', province);
        if (s.regionArea) url.searchParams.set('region', s.regionArea);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as RegionalIndustryMapResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '省内产业地图数据查询失败');
        regionalIndustryScopedMapData.value = payload.data;
    } catch (error) {
        regionalIndustryScopedMapError.value = normalizeWorkflowError(error);
        regionalIndustryScopedMapData.value = null;
    } finally {
        regionalIndustryScopedMapLoading.value = false;
        nextTick(renderRegionalIndustryMapInline);
    }
}

async function loadRegionalIndustryCityGeo() {
    const province = normalizeProvinceNameForMap(reportSelection.value.province);
    if (!province) {
        regionalIndustryCityGeo.value = null;
        regionalIndustryCityGeoProvince.value = '';
        regionalIndustryCityGeoError.value = '';
        nextTick(renderProvinceSchoolDistributionMapInline);
        return;
    }
    if (regionalIndustryCityGeoProvince.value === province && regionalIndustryCityGeo.value) {
        nextTick(renderProvinceSchoolDistributionMapInline);
        return;
    }
    regionalIndustryCityGeoLoading.value = true;
    regionalIndustryCityGeoError.value = '';
    regionalIndustryCityGeoProvince.value = province;
    nextTick(renderRegionalIndustryMapInline);
    nextTick(renderProvinceSchoolDistributionMapInline);
    try {
        if (provinceDataKey(province) === provinceDataKey('陕西省')) {
            regionalIndustryCityGeo.value = JSON.parse(embeddedGeoJsonText) as GeoCollection;
            return;
        }
        const url = new URL(getRegionApiEndpoint('/api/regional-industry-city-geo'), window.location.origin);
        url.searchParams.set('province', province);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString(), { cache: 'no-store' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json() as { ok?: boolean; data?: GeoCollection; error?: string };
        if (payload.ok === false) throw new Error(payload.error || '省内市级地图数据查询失败');
        const geo = (payload.data || payload) as GeoCollection;
        if (!Array.isArray(geo.features) || !geo.features.length) throw new Error('省内市级地图数据为空');
        regionalIndustryCityGeo.value = geo;
    } catch (error) {
        regionalIndustryCityGeo.value = null;
        regionalIndustryCityGeoError.value = normalizeWorkflowError(error);
    } finally {
        regionalIndustryCityGeoLoading.value = false;
        nextTick(renderRegionalIndustryMapInline);
        nextTick(renderProvinceSchoolDistributionMapInline);
    }
}

async function loadProvinceKeyEnterprises() {
    const province = reportSelection.value.province || selectedProvince.value;
    provinceKeyEnterprisesLoading.value = true;
    provinceKeyEnterprisesError.value = '';
    try {
        if (!province) throw new Error('缺少省份参数');
        const url = new URL(getRegionApiEndpoint('/api/province-key-enterprises'), window.location.origin);
        url.searchParams.set('province', province);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as ProvinceKeyEnterprisesResponse;
        if (!payload.ok || !Array.isArray(payload.rows)) throw new Error(payload.error || '省级重点企业查询失败');
        provinceKeyEnterprisesData.value = {
            province: payload.province || province,
            total: Number(payload.total) || payload.rows.length,
            rows: payload.rows,
            source: payload.source,
            filter: payload.filter
        };
    } catch (error) {
        provinceKeyEnterprisesError.value = normalizeWorkflowError(error);
        provinceKeyEnterprisesData.value = null;
    } finally {
        provinceKeyEnterprisesLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadProvinceApplicationScenarios() {
    const province = reportSelection.value.province || selectedProvince.value;
    provinceApplicationScenariosLoading.value = true;
    provinceApplicationScenariosError.value = '';
    try {
        if (!province) throw new Error('缺少省份参数');
        const url = new URL(getRegionApiEndpoint('/api/province-application-scenarios'), window.location.origin);
        url.searchParams.set('province', province);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as ProvinceApplicationScenariosResponse;
        if (payload.ok === false || payload.success === false) throw new Error(payload.error || payload.message || '省级应用场景查询失败');
        provinceApplicationScenariosData.value = normalizeProvinceApplicationScenariosData(payload, province);
        if (!provinceApplicationScenariosData.value) provinceApplicationScenariosError.value = '省级应用场景暂无内容';
    } catch (error) {
        provinceApplicationScenariosError.value = normalizeWorkflowError(error);
        provinceApplicationScenariosData.value = null;
    } finally {
        provinceApplicationScenariosLoading.value = false;
        nextTick(updateActiveSection);
    }
}

async function loadTalentDemandMap() {
    const endpoint = getTalentDemandMapEndpoint();
    talentDemandMapLoading.value = true;
    talentDemandMapError.value = '';
    nextTick(renderTalentDemandMapInline);
    let requestUrl = '';
    try {
        const url = new URL(endpoint, window.location.origin);
        url.searchParams.set('scope', 'national');
        url.searchParams.set('t', String(Date.now()));
        requestUrl = url.toString();
        const response = await fetch(requestUrl);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as TalentDemandMapResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '人才需求总量地图数据查询失败');
        const mapData = normalizeTalentDemandMapData(payload.data);
        talentDemandMapData.value = mapData;
        if (!mapData.provinces.length) {
            talentDemandMapError.value = `全国人才需求地图接口返回空省级数据：${requestUrl}；响应：${JSON.stringify(payload).slice(0, 500)}`;
        }
    } catch (error) {
        talentDemandMapError.value = `${normalizeWorkflowError(error)}${requestUrl ? `；请求：${requestUrl}` : ''}`;
    } finally {
        talentDemandMapLoading.value = false;
        nextTick(renderTalentDemandMapInline);
    }
}

async function loadSchoolMajorMap() {
    if (!shouldShowSchoolMajorConstruction.value) {
        schoolMajorMapLoading.value = false;
        schoolMajorMapError.value = '';
        schoolMajorMapData.value = null;
        return;
    }
    schoolMajorMapLoading.value = true;
    schoolMajorMapError.value = '';
    nextTick(renderSchoolMajorMapInline);
    try {
        const loadOne = async (majorId: number): Promise<SchoolMajorMapData> => {
            const url = new URL(getRegionApiEndpoint('/api/school-major-map'), window.location.origin);
            applyReportSelectionParams(url, { includeMajor: false, includePositions: false });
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
        const effectiveMajorId = resolveEffectiveSchoolMajorId();
        if (effectiveMajorId > 0) {
            const data = await loadOne(effectiveMajorId);
            schoolMajorMapData.value = data;
        } else if (selectedSchoolLevel.value === '全层次') {
            const data = await loadOne(0);
            schoolMajorMapData.value = data;
        } else {
            const aggregateMajors = selectedSchoolLevelMajors.value;
            const maps = await Promise.all(aggregateMajors.map(major => loadOne(major.id)));
            schoolMajorMapData.value = mergeSchoolMajorMaps(
                maps,
                [
                    { ...schoolMajorSelectableOptions.value[0], schoolCount: maps.reduce((sum, item) => sum + item.nationalTotal, 0) },
                    ...aggregateMajors.map(major => {
                        const match = maps.find(item => item.filter?.majorId === major.id);
                        return match ? { ...major, schoolCount: match.nationalTotal } : major;
                    })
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

async function loadProvinceSchoolDistribution() {
    const requestId = ++provinceSchoolDistributionRequestId;
    const selection = reportSelection.value;
    provinceSchoolDistributionError.value = '';
    const effectiveMajorId = resolveEffectiveSchoolMajorId();
    if (!shouldShowSchoolMajorConstruction.value) {
        provinceSchoolDistributionData.value = null;
        provinceSchoolDistributionAnalysisData.value = null;
        provinceSchoolDistributionAnalysisError.value = '';
        provinceSchoolDistributionLoading.value = false;
        nextTick(renderProvinceSchoolDistributionMapInline);
        return;
    }
    if (!selection.province || !effectiveMajorId) {
        provinceSchoolDistributionData.value = null;
        provinceSchoolDistributionAnalysisData.value = null;
        provinceSchoolDistributionAnalysisError.value = '';
        nextTick(renderProvinceSchoolDistributionMapInline);
        return;
    }
    provinceSchoolDistributionLoading.value = true;
    try {
        const buildUrl = (majorId: number) => {
            const url = new URL(getRegionApiEndpoint('/api/claw/school-distribution'), window.location.origin);
            if (majorId > 0) url.searchParams.set('major_id', String(majorId));
            url.searchParams.set('province', selection.province);
            url.searchParams.set('limit', '20000');
            if (selectedSchoolLevelApiType.value) {
                url.searchParams.set('school_level', selectedSchoolLevelApiType.value);
            } else if (selection.gradeLabel) {
                url.searchParams.set('school_level', selection.gradeLabel);
            }
            url.searchParams.set('t', String(Date.now()));
            return url;
        };
        const response = await fetch(buildUrl(effectiveMajorId).toString());
        const payload = (await response.json()) as ProvinceSchoolDistributionResponse;
        if (!response.ok || !payload.ok || !payload.data) {
            throw new Error(payload.error || `HTTP ${response.status}`);
        }
        if (requestId === provinceSchoolDistributionRequestId) {
            const exactData = {
                ...payload.data,
                list: Array.isArray(payload.data.list) ? payload.data.list : [],
                school_details: Array.isArray(payload.data.school_details) ? payload.data.school_details : [],
                school_detail_total: Math.max(0, Number(payload.data.school_detail_total || 0)),
                school_detail_limit: Math.max(1, Math.min(Number(payload.data.school_detail_limit || 10), 10))
            };
            provinceSchoolDistributionData.value = exactData;
            void loadProvinceSchoolDistributionAnalysis(effectiveMajorId);
            nextTick(renderProvinceSchoolDistributionMapInline);
        }
    } catch (error) {
        if (requestId === provinceSchoolDistributionRequestId) {
            provinceSchoolDistributionError.value = normalizeWorkflowError(error);
            provinceSchoolDistributionData.value = null;
            provinceSchoolDistributionAnalysisData.value = null;
            provinceSchoolDistributionAnalysisError.value = '';
            nextTick(renderProvinceSchoolDistributionMapInline);
        }
    } finally {
        if (requestId === provinceSchoolDistributionRequestId) {
            provinceSchoolDistributionLoading.value = false;
            nextTick(renderProvinceSchoolDistributionMapInline);
            nextTick(updateActiveSection);
        }
    }
}

async function loadProvinceSchoolDistributionAnalysis(effectiveMajorId = resolveEffectiveSchoolMajorId()) {
    const requestId = ++provinceSchoolDistributionAnalysisRequestId;
    const selection = reportSelection.value;
    provinceSchoolDistributionAnalysisError.value = '';
    provinceSchoolDistributionAnalysisData.value = null;
    if (!selection.province || !effectiveMajorId || provinceSchoolDistributionTotal.value <= 0) {
        provinceSchoolDistributionAnalysisLoading.value = false;
        return;
    }
    provinceSchoolDistributionAnalysisLoading.value = true;
    try {
        const url = new URL(getRegionApiEndpoint('/api/province-school-distribution-analysis/deepseek'), window.location.origin);
        url.searchParams.set('major_id', String(effectiveMajorId));
        url.searchParams.set('province', selection.province);
        url.searchParams.set('major_title', selection.majorTitle || selectedSchoolMajorOption.value?.title || '');
        if (selectedSchoolLevelApiType.value) {
            url.searchParams.set('school_level', selectedSchoolLevelApiType.value);
        } else if (selection.gradeLabel) {
            url.searchParams.set('school_level', selection.gradeLabel);
        }
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        const payload = (await response.json()) as ProvinceSchoolDistributionAnalysisResponse;
        if (!response.ok || !payload.ok || !payload.data) {
            throw new Error(payload.error || `HTTP ${response.status}`);
        }
        if (requestId === provinceSchoolDistributionAnalysisRequestId) {
            provinceSchoolDistributionAnalysisData.value = payload.data;
        }
    } catch (error) {
        if (requestId === provinceSchoolDistributionAnalysisRequestId) {
            provinceSchoolDistributionAnalysisError.value = normalizeWorkflowError(error);
            provinceSchoolDistributionAnalysisData.value = null;
        }
    } finally {
        if (requestId === provinceSchoolDistributionAnalysisRequestId) {
            provinceSchoolDistributionAnalysisLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadDirectionSegmentationMap() {
    directionSegmentationMapLoading.value = true;
    directionSegmentationMapError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/school-major-map'), window.location.origin);
        applyReportSelectionParams(url, { includeMajor: false, includePositions: false });
        if (directionSegmentationMajorId.value > 0) url.searchParams.set('major_id', String(directionSegmentationMajorId.value));
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as SchoolMajorMapResponse;
        if (!payload.success || !Array.isArray(payload.provinces)) throw new Error(payload.error || '院校专业建设地图数据查询失败');
        const data = normalizeSchoolMajorMap(payload);
        directionSegmentationMapData.value = data;
    } catch (error) {
        directionSegmentationMapError.value = normalizeWorkflowError(error);
        directionSegmentationMapData.value = fallbackSchoolMajorMap;
    } finally {
        directionSegmentationMapLoading.value = false;
        nextTick(updateActiveSection);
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

async function loadNationalMajorTalentRank() {
    const majorTitle = selectedSchoolMajorOption.value?.title || '';
    const requestId = ++nationalMajorTalentRankRequestId;
    nationalMajorTalentRankLoading.value = true;
    nationalMajorTalentRankError.value = '';
    try {
        const url = new URL(getRegionApiEndpoint('/api/talent-demand-rank'), window.location.origin);
        applyReportSelectionParams(url, { includeRegion: false });
        if (majorTitle && !majorTitle.includes('全专业') && !majorTitle.includes('全部专业')) {
            url.searchParams.set('major', majorTitle);
        }
        url.searchParams.set('limit', String(TALENT_RANK_DISPLAY_LIMIT));
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as TalentDemandRankResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '岗位需求排名查询失败');
        if (requestId === nationalMajorTalentRankRequestId) {
            nationalMajorTalentRankData.value = normalizeTalentDemandRankData({
                ...payload.data,
                scope: {
                    province: '全国',
                    city: null,
                    major: majorTitle && !majorTitle.includes('全专业') && !majorTitle.includes('全部专业') ? majorTitle : null
                }
            });
        }
    } catch (error) {
        if (requestId === nationalMajorTalentRankRequestId) {
            nationalMajorTalentRankError.value = normalizeWorkflowError(error);
            nationalMajorTalentRankData.value = {
                ...fallbackTalentDemandRank,
                scope: { province: '全国', city: null, major: majorTitle && !majorTitle.includes('全专业') && !majorTitle.includes('全部专业') ? majorTitle : null }
            };
        }
    } finally {
        if (requestId === nationalMajorTalentRankRequestId) {
            nationalMajorTalentRankLoading.value = false;
            nextTick(updateActiveSection);
        }
    }
}

async function loadRegionalMajorTalentRank() {
    const province = selectedRegionalMajorProvince.value;
    const majorTitle = directionSegmentationMajorOption.value?.title || '';
    const shouldUseBackendMajorFilter = Boolean(majorTitle && !majorTitle.includes('全专业') && !majorTitle.includes('全部专业'));
    const requestId = ++regionalMajorTalentRankRequestId;
    regionalMajorTalentRankLoading.value = true;
    regionalMajorTalentRankError.value = '';
    regionalMajorTalentRankBackendFiltered.value = shouldUseBackendMajorFilter;
    try {
        const url = new URL(getRegionApiEndpoint('/api/talent-demand-rank'), window.location.origin);
        applyReportSelectionParams(url, { includeRegion: false, includeMajor: false });
        if (province && province !== '全国') url.searchParams.set('province', province);
        if (shouldUseBackendMajorFilter) {
            url.searchParams.set('major', majorTitle);
        }
        url.searchParams.set('limit', String(TALENT_RANK_DISPLAY_LIMIT));
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = (await response.json()) as TalentDemandRankResponse;
        if (!payload.ok || !payload.data) throw new Error(payload.error || '岗位需求排名查询失败');
        if (requestId === regionalMajorTalentRankRequestId) {
            regionalMajorTalentRankBackendFiltered.value = shouldUseBackendMajorFilter;
            regionalMajorTalentRankData.value = normalizeTalentDemandRankData({
                ...payload.data,
                scope: {
                    province,
                    city: null,
                    major: shouldUseBackendMajorFilter ? majorTitle : null
                }
            });
        }
    } catch (error) {
        if (requestId === regionalMajorTalentRankRequestId) {
            regionalMajorTalentRankBackendFiltered.value = false;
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

function loadSampleDataModules(refreshIndustryChain = false) {
    loadIndustryScaleApiContent();
    loadSampleDistribution();
    loadRegionalIndustryMap();
    loadRegionalIndustryScopedMap();
    loadRegionalIndustryCityGeo();
    loadProvinceKeyEnterprises();
    loadProvinceApplicationScenarios();
    loadNationalDemandAnalysis();
    loadTalentDemandMap();
    loadSchoolMajorMap();
    loadProvinceSchoolDistribution();
    loadDirectionSegmentationMap();
}

function escapeHtmlForExport(text: string): string {
    return String(text || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function formatExportTypeHeaderHtml(text: string): string {
    return escapeHtmlForExport(text)
        .replace(/-/g, '<br>')
        .replace(/（/g, '<br>（');
}

function buildNationalIndustryTableHtml(): string {
    const provinces = regionalIndustryMapData.value?.provinces || [];
    const savedScopes: string[] = [];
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

function buildRegionalIndustryTypeMatrixTableHtml(): string {
    const province = normalizeProvinceNameForMap(reportSelection.value.province || regionalIndustryFocusedProvince.value);
    const provinceLabel = province || '所选省份';
    const rows = regionalIndustryScopedRows()
        .filter(row => Number(row.count) > 0)
        .slice()
        .sort((a, b) => Number(b.count || 0) - Number(a.count || 0));
    const total = Math.max(
        0,
        Number(regionalIndustryScopedMapData.value?.total) || rows.reduce((sum, row) => sum + Math.max(0, Number(row.count) || 0), 0)
    );
    const generatedAt = regionalIndustryScopedMapData.value?.generatedAt || regionalIndustryMapData.value?.generatedAt || '';

    if (!rows.length) {
        return `<div class="export-table-block export-table-block--regional-type-matrix"><h5 class="export-table-title">图5替代表 · ${escapeHtmlForExport(provinceLabel)}各地区低空产业企业类型构成表</h5><div class="export-empty-row">暂无可导出的地区企业类型构成数据。</div></div>`;
    }

    const typeTotals = regionalSpatialLayoutTypeTotals(rows, total).filter(type => isDisplayableEnterpriseTypeCategory(type.category));
    const maxTypeColumns = 8;
    const visibleTypes = typeTotals.slice(0, maxTypeColumns);
    const hiddenTypes = typeTotals.slice(maxTypeColumns);
    const hasOtherColumn = hiddenTypes.length > 0;
    const visibleTypeSet = new Set(visibleTypes.map(type => type.category));
    const headerCells = visibleTypes
        .map(type => `<th class="export-type-head"><span>${formatExportTypeHeaderHtml(type.category)}</span></th>`)
        .join('');
    const otherHeader = hasOtherColumn ? `<th class="export-type-head"><span>${formatExportTypeHeaderHtml('其他企业类型')}</span></th>` : '';

    const bodyRows = rows
        .map((row, index) => {
            const rowTotal = Math.max(0, Number(row.count) || 0);
            const typeMap = new Map<string, number>();
            (row.enterpriseTypes || []).forEach(type => {
                const category = String(type.category || '').trim();
                const count = Math.max(0, Number(type.count) || 0);
                if (!isDisplayableEnterpriseTypeCategory(category) || count <= 0) return;
                typeMap.set(category, (typeMap.get(category) || 0) + count);
            });
            const cells = visibleTypes
                .map(type => {
                    const count = typeMap.get(type.category) || 0;
                    const percent = rowTotal ? (count * 100) / rowTotal : 0;
                    return `<td class="export-type-value">${count ? `<span>${count.toLocaleString('zh-CN')}家</span><span>${percent.toFixed(2)}%</span>` : '—'}</td>`;
                })
                .join('');
            const otherCount = hasOtherColumn
                ? Array.from(typeMap.entries()).reduce((sum, [category, count]) => sum + (visibleTypeSet.has(category) ? 0 : count), 0)
                : 0;
            const otherCell = hasOtherColumn
                ? `<td class="export-type-value">${otherCount ? `<span>${otherCount.toLocaleString('zh-CN')}家</span><span>${rowTotal ? ((otherCount * 100) / rowTotal).toFixed(2) : '0.00'}%</span>` : '—'}</td>`
                : '';
            const areaPercent = total ? (rowTotal * 100) / total : 0;
            return `<tr><td class="export-col-rank">${index + 1}</td><td class="export-col-region">${escapeHtmlForExport(regionalSpatialLayoutRegionLabel(row))}</td><td class="export-col-count">${rowTotal.toLocaleString('zh-CN')}</td><td class="export-col-percent">${areaPercent.toFixed(2)}%</td>${cells}${otherCell}</tr>`;
        })
        .join('');

    const totalRowCells = visibleTypes
        .map(type => `<td class="export-type-value"><span>${type.count.toLocaleString('zh-CN')}家</span><span>${type.percent.toFixed(2)}%</span></td>`)
        .join('');
    const otherTotal = hiddenTypes.reduce((sum, type) => sum + Math.max(0, Number(type.count) || 0), 0);
    const otherTotalCell = hasOtherColumn
        ? `<td class="export-type-value"><span>${otherTotal.toLocaleString('zh-CN')}家</span><span>${total ? ((otherTotal * 100) / total).toFixed(2) : '0.00'}%</span></td>`
        : '';
    const meta = [
        `数据来源：锐思数据库，样本企业 ${total.toLocaleString('zh-CN')} 家`,
        generatedAt ? `更新时间 ${escapeHtmlForExport(generatedAt)}` : '',
        hasOtherColumn ? `企业类型按${provinceLabel}命中数量降序展示前 ${maxTypeColumns} 类，其余归入“其他企业类型”列` : `企业类型按${provinceLabel}命中数量降序展示`,
        '同一企业命中多个类型时可重复计入'
    ].filter(Boolean).join('，') + '。';
    return `<div class="export-table-block export-table-block--regional-type-matrix"><h5 class="export-table-title">图5替代表 · ${escapeHtmlForExport(provinceLabel)}各地区低空产业企业类型构成表</h5><div class="export-table-meta">${meta}</div><table class="export-table export-table--regional-type-matrix"><thead><tr><th class="export-col-rank">序号</th><th class="export-col-region">地区</th><th class="export-col-count">地区企业数</th><th class="export-col-percent">省内占比</th>${headerCells}${otherHeader}</tr></thead><tbody>${bodyRows}<tr class="export-table-total-row"><td colspan="2">合计</td><td class="export-col-count">${total.toLocaleString('zh-CN')}</td><td class="export-col-percent">100.00%</td>${totalRowCells}${otherTotalCell}</tr></tbody></table></div>`;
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

interface ExportPatchedTableBody {
    tbody: HTMLTableSectionElement;
    html: string;
}

interface PreparedReportExportDom {
    scopes: string[];
    scopeSuffix: string;
    cleanup: () => void;
}

function patchExportTableBody(tbody: HTMLTableSectionElement | null, rowsHtml: string): ExportPatchedTableBody | null {
    if (!tbody || !rowsHtml.trim()) return null;
    const previousHtml = tbody.innerHTML;
    tbody.innerHTML = rowsHtml;
    return { tbody, html: previousHtml };
}

function isElementInPendingReportStream(element: Element | null): boolean {
    return Boolean(element?.closest('.report-stream-item.is-pending'));
}

function isElementReadyForReportExport(element: Element | null): boolean {
    return Boolean(element) && !isElementInPendingReportStream(element);
}

function buildTalentRankExportRowsHtml(rows: TalentDemandRankRow[]): string {
    return rows
        .slice(0, TALENT_RANK_DISPLAY_LIMIT)
        .map((row, index) => (
            `<tr><td>${index + 1}</td><td><span>${escapeHtmlForExport(row.title)}</span></td><td>${escapeHtmlForExport(formatDemandCount(row.nationalCount))}</td><td class="talent-demand-duty-cell">${escapeHtmlForExport(row.responsibility)}</td></tr>`
        ))
        .join('');
}

function buildJobGroupExportRowsHtml(rows: JobGroupDisplayRow[]): string {
    return rows
        .slice(0, TALENT_RANK_DISPLAY_LIMIT)
        .map(row => {
            return [
                '<tr>',
                `<td class="job-group-table-type"><span>${escapeHtmlForExport(row.categoryL1 || '未标注')}</span></td>`,
                `<td class="job-group-table-type"><span>${escapeHtmlForExport(row.categoryL2 || '未标注')}</span></td>`,
                `<td class="job-group-table-name"><span>${escapeHtmlForExport(row.name)}</span></td>`,
                `<td class="job-group-demand-count">${escapeHtmlForExport(formatDemandCount(row.regionalDemandCount ?? null))}</td>`,
                `<td class="job-group-demand-rank">${escapeHtmlForExport(formatDemandRank(row.regionalDemandRank ?? null))}</td>`,
                '</tr>'
            ].join('');
        })
        .join('');
}

function patchDemandTablesForExport(reportRoot: HTMLElement): ExportPatchedTableBody[] {
    const patches: ExportPatchedTableBody[] = [];
    const nationalRows = talentRankRows.value.length
        ? talentRankRows.value
        : buildTalentRankDisplayRows(talentRankNonEmptyCache.get('export-national') || talentRankData.value || null);
    const talentRowsBody = reportRoot.querySelector<HTMLTableSectionElement>('.talent-demand-rank-table tbody');
    if (isElementReadyForReportExport(talentRowsBody)) {
        const talentRowsPatch = patchExportTableBody(
            talentRowsBody,
            buildTalentRankExportRowsHtml(nationalRows)
        );
        if (talentRowsPatch) patches.push(talentRowsPatch);
    }

    const selectedJobRowsBody = reportRoot.querySelector<HTMLTableSectionElement>('.job-group-table:not(.regional-all-job-table) tbody');
    if (isElementReadyForReportExport(selectedJobRowsBody)) {
        const selectedJobRowsPatch = patchExportTableBody(
            selectedJobRowsBody,
            buildJobGroupExportRowsHtml(getJobGroupRows(jobGroupTableRows))
        );
        if (selectedJobRowsPatch) patches.push(selectedJobRowsPatch);
    }

    const regionalAllJobRowsBody = reportRoot.querySelector<HTMLTableSectionElement>('.regional-all-job-table tbody');
    if (isElementReadyForReportExport(regionalAllJobRowsBody)) {
        const regionalAllJobRowsPatch = patchExportTableBody(
            regionalAllJobRowsBody,
            buildJobGroupExportRowsHtml(getRegionalAllJobRows())
        );
        if (regionalAllJobRowsPatch) patches.push(regionalAllJobRowsPatch);
    }

    return patches;
}

function prepareReportExportDom(reportRoot: HTMLElement, scopeOverride?: string[]): PreparedReportExportDom {
    const sourceScopes = scopeOverride || regionalDownloadScopes.value;
    const scopes = [...sourceScopes];
    const previousExpandedIndustryNode = expandedIndustryNode.value;
    exportingReport.value = true;
    const regionalIndustryHosts = Array.from(reportRoot.querySelectorAll<HTMLElement>('[data-regional-industry-map-host]'))
        .filter(host => !host.matches('[data-province-school-distribution-map-host]'))
        .filter(isElementReadyForReportExport);
    const shaanxiHosts = Array.from(reportRoot.querySelectorAll<HTMLElement>('.regional-map-host:not(.regional-industry-map-host):not([data-school-major-map-host]):not([data-province-school-distribution-map-host])'))
        .filter(isElementReadyForReportExport);
    const insertedRegionalIndustryPlaceholders: HTMLElement[] = [];
    const insertedShaanxiPlaceholders: HTMLElement[] = [];
    const patchedDemandTableBodies = patchDemandTablesForExport(reportRoot);
    const regionalIndustryTypeTableHtml = buildRegionalIndustryTypeMatrixTableHtml();
    const shaanxiTableHtml = scopes.map(buildRegionalBackgroundTableHtml).join('');
    regionalIndustryHosts.forEach(host => {
        const placeholder = document.createElement('div');
        placeholder.className = 'export-print-table-host';
        placeholder.innerHTML = regionalIndustryTypeTableHtml;
        host.parentElement?.insertBefore(placeholder, host);
        host.dataset.exportHidden = '1';
        insertedRegionalIndustryPlaceholders.push(placeholder);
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

    let cleaned = false;
    return {
        scopes,
        scopeSuffix: scopes.length === 1 ? scopes[0] : '多区域',
        cleanup: () => {
            if (cleaned) return;
            cleaned = true;
            exportingReport.value = false;
            expandedIndustryNode.value = previousExpandedIndustryNode;
            insertedRegionalIndustryPlaceholders.forEach(node => node.remove());
            insertedShaanxiPlaceholders.forEach(node => node.remove());
            patchedDemandTableBodies.forEach(patch => { patch.tbody.innerHTML = patch.html; });
            regionalIndustryHosts.forEach(host => { delete host.dataset.exportHidden; });
            shaanxiHosts.forEach(host => { delete host.dataset.exportHidden; });
            downloadBars.forEach(bar => bar.classList.remove('export-hidden-on-print'));
        }
    };
}

function formatExportDateStamp(): string {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, '0');
    const d = String(now.getDate()).padStart(2, '0');
    return `${y}${m}${d}`;
}

const REPORT_STREAM_SELECTOR = [
    '.section-level-1 > h2',
    '.section-level-2',
    '.section-level-2 > h3',
    '.topic-heading-row',
    '.section-level-4 > h5',
    '.report-paragraph',
    '.chart-explain-text',
    '.policy-layout-block',
    '.industry-scale-figure',
    '.regional-industry-map-inline',
    '.province-school-distribution-map-block',
    '.province-school-detail-table-block',
    '.sample-province-chart',
    '.sample-type-chart',
    '.stacked-distribution-panel',
    '.regional-job-demand-chart',
    '.regional-major-match-analysis',
    '.school-major-data-table-wrap',
    '.talent-rank-table-wrap',
    '.urgent-talent-table-wrap',
    '.key-enterprise-recruitment',
    '.dify-content',
    '.industry-chain-figure',
    '.industry-chain-explorer',
    '.job-capability-position-section',
    '.policy-data-table tbody tr',
    '.key-enterprise-recruitment-table tbody tr',
    '.job-group-table tbody tr',
    '.talent-rank-table tbody tr',
    '.urgent-talent-table tbody tr',
    '.school-major-data-table tbody tr',
    '.province-school-detail-table tbody tr',
    '.job-capability-table tbody tr',
].join(',');

function reportStreamReducedMotion(): boolean {
    return typeof window !== 'undefined'
        && typeof window.matchMedia === 'function'
        && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function reportStreamRoot(): HTMLElement | null {
    return mainRef.value?.querySelector<HTMLElement>('.report-article') || null;
}

function reportStreamLabelFor(element: HTMLElement): string {
    const text = element.textContent?.replace(/\s+/g, ' ').trim() || '';
    if (element.matches('tr')) return '生成表格数据';
    if (element.matches('figure,.sample-type-chart,.sample-province-chart,.stacked-distribution-panel,.regional-job-demand-chart')) return '绘制图表';
    if (element.matches('.regional-industry-map-inline,.province-school-distribution-map-block')) return '绘制区域地图';
    if (element.matches('.policy-layout-block,.key-enterprise-recruitment,.school-major-data-table-wrap,.province-school-detail-table-block,.talent-rank-table-wrap,.urgent-talent-table-wrap')) return '生成数据表';
    if (element.matches('.dify-content')) return '生成分析内容';
    return text ? `生成 ${text.slice(0, 18)}` : '生成报告内容';
}

function isReportStreamTypewriterElement(element: HTMLElement): boolean {
    if (element.matches('tr')) return false;
    if (element.matches('.section-level-2')) return false;
    if (element.closest('table')) return false;
    if (element.childElementCount > 0) return false;
    if (!element.textContent?.trim()) return false;
    return element.matches([
        '.section-level-1 > h2',
        '.section-level-2 > h3',
        '.section-level-4 > h5',
        '.topic-heading-row',
        '.report-paragraph',
        '.chart-explain-text',
    ].join(','));
}

function isReportStreamSectionGate(element: HTMLElement): boolean {
    return element.matches('.section-level-2');
}

function reportStreamCharDelay(element: HTMLElement, text: string): number {
    if (element.matches('.section-level-1 > h2,.section-level-2 > h3,.section-level-4 > h5,.topic-heading-row')) return reportStreamPlaybackDelay(20);
    if (text.length > 260) return reportStreamPlaybackDelay(7);
    if (text.length > 140) return reportStreamPlaybackDelay(9);
    return reportStreamPlaybackDelay(12);
}

function isReportStreamVisualBlock(element: HTMLElement): boolean {
    return element.matches([
        'figure',
        '.industry-scale-figure',
        '.regional-industry-map-inline',
        '.province-school-distribution-map-block',
        '.province-school-detail-table-block',
        '.sample-province-chart',
        '.sample-type-chart',
        '.stacked-distribution-panel',
        '.regional-job-demand-chart',
        '.school-major-data-table-wrap',
        '.talent-rank-table-wrap',
        '.urgent-talent-table-wrap',
        '.key-enterprise-recruitment',
        '.industry-chain-figure',
        '.industry-chain-explorer',
    ].join(','));
}

function isReportStreamBlockingVisualBlock(element: HTMLElement): boolean {
    if (element.matches('.dify-content') && element.querySelector('img')) return true;
    return element.matches([
        'figure',
        '.industry-scale-figure',
        '.regional-industry-map-inline',
        '.province-school-distribution-map-block',
        '.sample-province-chart',
        '.sample-type-chart',
        '.stacked-distribution-panel',
        '.regional-job-demand-chart',
        '.industry-chain-figure',
        '.industry-chain-explorer',
    ].join(','));
}

function isReportStreamTableBlock(element: HTMLElement): boolean {
    return Boolean(element.querySelector('tbody tr'));
}

function reportStreamVisualHasLoadingState(element: HTMLElement): boolean {
    if (element.querySelector('[aria-busy="true"],.regional-map-loading-overlay,.dify-content--loading,.is-loading')) return true;
    const images = Array.from(element.querySelectorAll<HTMLImageElement>('img'));
    if (images.some(image => !image.complete || image.naturalWidth <= 0)) return true;
    const text = element.textContent?.replace(/\s+/g, '') || '';
    return /正在|查询中|读取中|加载中|生成中|请稍候|等待后端返回/.test(text);
}

function reportStreamVisualHasRenderedOutput(element: HTMLElement): boolean {
    const images = Array.from(element.querySelectorAll<HTMLImageElement>('img'));
    if (images.length) return images.every(image => image.complete && image.naturalWidth > 0);
    if (element.querySelector('svg,canvas,img')) return true;
    if (element.querySelector('.industry-scale-trend-chart,.enterprise-chain-chart,.sample-type-chart-body,.stacked-distribution-echart,.regional-job-demand-body,.regional-map-message')) return true;
    const host = element.querySelector<HTMLElement>('.regional-map-host');
    if (host && host.children.length > 0 && !host.querySelector('.regional-map-loading-overlay')) return true;
    return element.textContent?.trim().length > 0;
}

function scheduleReportStreamVisualRefresh(): void {
    if (reportStreamVisualRefreshFrame !== null) return;
    reportStreamVisualRefreshFrame = window.requestAnimationFrame(() => {
        reportStreamVisualRefreshFrame = null;
        nextTick(() => {
            resizeStackedDistributionCharts();
            renderRegionalBackgroundMap();
            renderRegionalIndustryMapInline();
            renderTalentDemandMapInline();
            renderSchoolMajorMapInline();
            renderProvinceSchoolDistributionMapInline();
        });
    });
}

function collectReportStreamElements(root = reportStreamRoot()): HTMLElement[] {
    if (!root) return [];
    return Array.from(root.querySelectorAll<HTMLElement>(REPORT_STREAM_SELECTOR))
        .filter(element => !element.closest('[data-export-hidden],.export-print-table-host,.report-auto-caption,.export-download-bar'))
        .sort((a, b) => {
            if (a.contains(b)) return 1;
            if (b.contains(a)) return -1;
            return 0;
        });
}

function prepareReportStreamElement(element: HTMLElement, visible = false): void {
    reportStreamSeenElements.add(element);
    element.dataset.reportStreamBlock = '1';
    element.classList.add('report-stream-item');
    element.classList.toggle('report-stream-row', element.matches('tr'));
    if (element.matches('tr') && !element.closest('.job-capability-single-table') && !reportStreamOriginalHtml.has(element)) {
        reportStreamOriginalHtml.set(element, element.innerHTML);
    }
    if (isReportStreamTypewriterElement(element)) {
        const currentText = element.textContent || reportStreamOriginalText.get(element) || '';
        if (currentText.trim()) reportStreamOriginalText.set(element, currentText);
    }
    if (visible) {
        const originalHtml = reportStreamOriginalHtml.get(element);
        if (originalHtml !== undefined) element.innerHTML = originalHtml;
        const originalText = reportStreamOriginalText.get(element);
        if (originalText !== undefined) element.textContent = originalText;
        element.classList.remove('is-pending');
        element.classList.add('is-visible');
    } else {
        if (reportStreamOriginalText.has(element)) element.textContent = '';
        element.classList.add('is-pending');
        element.classList.remove('is-visible');
    }
}

function finishReportStream(): void {
    const root = reportStreamRoot();
    if (!root) return;
    if (liveReportActive.value && !reportTaskContentReady.value) {
        reportStreamBooting.value = false;
        reportStreamCurrentLabel.value = '等待后续内容';
        syncCatalogCompletionFromVisibleHeadings();
        return;
    }
    reportStreamBooting.value = false;
    root.querySelectorAll<HTMLElement>('[data-report-stream-block]').forEach(element => {
        const originalHtml = reportStreamOriginalHtml.get(element);
        if (originalHtml !== undefined) element.innerHTML = originalHtml;
        const originalText = reportStreamOriginalText.get(element);
        if (originalText !== undefined) element.textContent = originalText;
        element.classList.remove('is-pending');
        element.classList.add('is-visible');
    });
    const allElements = collectReportStreamElements(root);
    allElements.forEach(element => prepareReportStreamElement(element, true));
    reportStreamCompleted.value = true;
    reportStreamCurrentLabel.value = '报告已生成';
    reportStreamTotalCount.value = allElements.length || reportStreamTotalCount.value || reportStreamQueue.length;
    reportStreamVisibleCount.value = reportStreamTotalCount.value;
    markAllCatalogCompleted();
    scheduleReportStreamVisualRefresh();
}

function refreshReportStreamDynamicContent(): void {
    const root = reportStreamRoot();
    if (!root) return;
    root.querySelectorAll<HTMLElement>('.job-capability-table-wrap [data-report-stream-block], .job-capability-position-description[data-report-stream-block]').forEach(element => {
        reportStreamSeenElements.delete(element);
        element.removeAttribute('data-report-stream-block');
        element.classList.remove('report-stream-item', 'report-stream-row', 'is-pending', 'is-visible');
    });
    if (reportStreamStarted.value) window.requestAnimationFrame(appendNewReportStreamBlocks);
}

function revealInitialReportStreamBlocks(count = 12): void {
    const initialElements = reportStreamQueue.slice(0, count);
    initialElements.forEach(element => prepareReportStreamElement(element, true));
    reportStreamCursor = Math.max(reportStreamCursor, initialElements.length);
    reportStreamVisibleCount.value = Math.max(reportStreamVisibleCount.value, initialElements.length);
}

function clearReportStreamTimer(): void {
    if (reportStreamTimer !== null) {
        window.clearTimeout(reportStreamTimer);
        reportStreamTimer = null;
    }
    if (reportStreamStartTimer !== null) {
        window.clearTimeout(reportStreamStartTimer);
        reportStreamStartTimer = null;
    }
    if (reportStreamTypingTimer !== null) {
        window.clearTimeout(reportStreamTypingTimer);
        reportStreamTypingTimer = null;
    }
}

function clearReportStreamBootingTimer(): void {
    if (reportStreamBootingTimer !== null) {
        window.clearTimeout(reportStreamBootingTimer);
        reportStreamBootingTimer = null;
    }
}

function clearReportStreamVisualRefresh(): void {
    if (reportStreamVisualRefreshFrame !== null) {
        window.cancelAnimationFrame(reportStreamVisualRefreshFrame);
        reportStreamVisualRefreshFrame = null;
    }
}

function revealReportStreamElement(element: HTMLElement): void {
    const originalHtml = reportStreamOriginalHtml.get(element);
    if (originalHtml !== undefined) element.innerHTML = originalHtml;
    element.classList.remove('is-pending');
    element.classList.add('is-visible');
    syncCatalogWithStreamElement(element);
    if (isReportStreamVisualBlock(element)) scheduleReportStreamVisualRefresh();
}

function updateReportStreamProgress(element: HTMLElement): void {
    reportStreamVisibleCount.value = Math.min(reportStreamCursor, reportStreamQueue.length) + reportStreamInstantVisibleCount.value;
    reportStreamTotalCount.value = Math.max(reportStreamTotalCount.value, reportStreamQueue.length + reportStreamInstantVisibleCount.value);
    reportStreamCurrentLabel.value = reportStreamLabelFor(element);
}

function revealReportStreamElementInstantly(element: HTMLElement): void {
    const originalHtml = reportStreamOriginalHtml.get(element);
    if (originalHtml !== undefined) element.innerHTML = originalHtml;
    const originalText = reportStreamOriginalText.get(element);
    if (originalText !== undefined) element.textContent = originalText;
    revealReportStreamElement(element);
}

function revealReportStreamTextElement(element: HTMLElement, onDone: () => void): void {
    const originalText = reportStreamOriginalText.get(element);
    if (!originalText) {
        revealReportStreamElement(element);
        onDone();
        return;
    }
    element.textContent = '';
    revealReportStreamElement(element);
    const delay = reportStreamCharDelay(element, originalText);
    let index = 0;
    const step = () => {
        if (reportStreamCompleted.value) return;
        index += 1;
        element.textContent = originalText.slice(0, index);
        if (index < originalText.length) {
            reportStreamTypingTimer = window.setTimeout(step, delay);
            return;
        }
        reportStreamTypingTimer = null;
        onDone();
    };
    reportStreamTypingTimer = window.setTimeout(step, delay);
}

function waitForReportStreamVisualReady(element: HTMLElement, onDone: () => void, startedAt = Date.now()): void {
    scheduleReportStreamVisualRefresh();
    const elapsed = Date.now() - startedAt;
    const minWaitSatisfied = elapsed >= REPORT_STREAM_VISUAL_MIN_WAIT_MS;
    const ready = !reportStreamVisualHasLoadingState(element) && reportStreamVisualHasRenderedOutput(element);
    if ((minWaitSatisfied && ready) || elapsed >= REPORT_STREAM_VISUAL_MAX_WAIT_MS || reportStreamCompleted.value) {
        onDone();
        return;
    }
    reportStreamTimer = window.setTimeout(
        () => waitForReportStreamVisualReady(element, onDone, startedAt),
        REPORT_STREAM_VISUAL_POLL_MS
    );
}

function fastForwardReportStreamBlocks(blockCount: number): void {
    if (reportStreamCompleted.value || blockCount <= 0) return;
    clearReportStreamTimer();
    let revealed = 0;
    while (reportStreamCursor < reportStreamQueue.length && revealed < blockCount) {
        const element = reportStreamQueue[reportStreamCursor];
        if (!element) break;
        revealReportStreamElementInstantly(element);
        reportStreamCursor += 1;
        revealed += 1;
    }
    if (revealed) {
        const lastElement = reportStreamQueue[Math.max(0, reportStreamCursor - 1)];
        if (lastElement) updateReportStreamProgress(lastElement);
    }
    if (reportStreamCursor >= reportStreamQueue.length) {
        finishReportStream();
        return;
    }
    reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, reportStreamPlaybackDelay(80));
}

function handleReportVisibilityChange(): void {
    if (!reportStreamStarted.value || reportStreamCompleted.value) return;
    if (document.hidden) {
        reportStreamHiddenAt = Date.now();
        return;
    }
    if (!reportStreamHiddenAt) return;
    const hiddenMs = Date.now() - reportStreamHiddenAt;
    reportStreamHiddenAt = 0;
    const blocksToReveal = Math.min(80, Math.max(1, Math.floor(hiddenMs / 180)));
    fastForwardReportStreamBlocks(blocksToReveal);
}

function revealReportStreamTableRowBatch(firstRow: HTMLElement): void {
    const table = firstRow.closest('table');
    const batchSize = 1;
    let revealed = 0;
    while (reportStreamCursor < reportStreamQueue.length && revealed < batchSize) {
        const row = reportStreamQueue[reportStreamCursor];
        if (!row?.matches('tr') || row.closest('table') !== table) break;
        revealReportStreamElement(row);
        reportStreamCursor += 1;
        revealed += 1;
    }
}

function revealReportStreamTableRowsInside(element: HTMLElement, onDone: () => void): void {
    const rows = Array.from(element.querySelectorAll<HTMLElement>('tbody tr'));
    if (!rows.length) {
        onDone();
        return;
    }
    rows.forEach(row => {
        const originalHtml = reportStreamOriginalHtml.get(row);
        if (originalHtml !== undefined) row.innerHTML = originalHtml;
        row.dataset.reportStreamBlock = '1';
        row.classList.add('report-stream-item', 'report-stream-row', 'is-pending');
        row.classList.remove('is-visible');
    });
    let index = 0;
    const revealRow = () => {
        if (reportStreamCompleted.value) return;
        const row = rows[index];
        if (!row) {
            onDone();
            return;
        }
        revealReportStreamElement(row);
        index += 1;
        reportStreamTimer = window.setTimeout(
            revealRow,
            rows.length > 12 ? reportStreamPlaybackDelay(58) : reportStreamPlaybackDelay(82)
        );
    };
    reportStreamTimer = window.setTimeout(revealRow, reportStreamPlaybackDelay(80));
}

function revealNextReportStreamBlock(): void {
    clearReportStreamTimer();
    if (reportStreamCompleted.value) return;
    const element = reportStreamQueue[reportStreamCursor];
    if (!element) {
        finishReportStream();
        return;
    }
    if (element.matches('tr')) {
        revealReportStreamTableRowBatch(element);
        updateReportStreamProgress(element);
        const rowDelay = reportStreamQueue.length > 240
            ? reportStreamPlaybackDelay(58)
            : reportStreamPlaybackDelay(82);
        reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, rowDelay);
        return;
    }
    if (reportStreamOriginalText.has(element)) {
        reportStreamCursor += 1;
        updateReportStreamProgress(element);
        revealReportStreamTextElement(element, () => {
            reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, reportStreamPlaybackDelay(90));
        });
        return;
    }
    revealReportStreamElement(element);
    reportStreamCursor += 1;
    updateReportStreamProgress(element);
    if (isReportStreamTableBlock(element)) {
        reportStreamQueue = reportStreamQueue.filter((queuedElement, index) => (
            index < reportStreamCursor
            || !queuedElement.matches('tr')
            || !element.contains(queuedElement)
        ));
        revealReportStreamTableRowsInside(element, () => {
            reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, reportStreamPlaybackDelay(110));
        });
        return;
    }
    if (isReportStreamBlockingVisualBlock(element)) {
        waitForReportStreamVisualReady(element, () => {
            reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, reportStreamPlaybackDelay(110));
        });
        return;
    }
    const delay = reportStreamPlaybackDelay(isReportStreamVisualBlock(element) ? 180 : 110);
    reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, delay);
}

function shouldShowNewReportStreamBlockImmediately(): boolean {
    if (reportStreamCompleted.value) return true;
    return false;
}

function appendNewReportStreamBlocks(): void {
    if (!reportStreamStarted.value) return;
    if (reportStreamBooting.value) return;
    const root = reportStreamRoot();
    if (!root) return;
    const additions = collectReportStreamElements(root).filter(element => !reportStreamSeenElements.has(element));
    if (!additions.length) return;
    const queued: HTMLElement[] = [];
    let visibleImmediately = 0;
    additions
        .sort((a, b) => {
            if (a.contains(b)) return 1;
            if (b.contains(a)) return -1;
            return 0;
        })
        .forEach(element => {
        let visibleNow = shouldShowNewReportStreamBlockImmediately();
        if (!reportStreamCompleted.value && (isReportStreamTypewriterElement(element) || element.matches('tr'))) {
            visibleNow = false;
        }
        prepareReportStreamElement(element, visibleNow);
        if (visibleNow) {
            visibleImmediately += 1;
            if (isReportStreamVisualBlock(element)) scheduleReportStreamVisualRefresh();
            return;
        }
        queued.push(element);
    });
    if (visibleImmediately) {
        reportStreamInstantVisibleCount.value += visibleImmediately;
        reportStreamVisibleCount.value += visibleImmediately;
        reportStreamTotalCount.value = reportStreamQueue.length + reportStreamInstantVisibleCount.value;
    }
    if (!reportStreamCompleted.value && queued.length) {
        reportStreamQueue.push(...queued.sort((a, b) => {
            if (a.contains(b)) return -1;
            if (b.contains(a)) return 1;
            return 0;
        }));
        reportStreamTotalCount.value = reportStreamQueue.length + reportStreamInstantVisibleCount.value;
        if (reportStreamTimer === null && reportStreamTypingTimer === null) revealNextReportStreamBlock();
    }
}

function setupReportStreamObserver(): void {
    const root = reportStreamRoot();
    if (!root) return;
    reportStreamObserver?.disconnect();
    reportStreamObserver = new MutationObserver(() => {
        window.requestAnimationFrame(appendNewReportStreamBlocks);
    });
    reportStreamObserver.observe(root, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ['class', 'style'],
    });
}

function startReportStream(options: { restart?: boolean } = {}): void {
    const root = reportStreamRoot();
    if (!root) {
        reportStreamBooting.value = false;
        return;
    }
    clearReportStreamTimer();
    clearReportStreamBootingTimer();
    if (reportStreamReducedMotion()) {
        reportStreamingEnabled.value = false;
        reportStreamStarted.value = false;
        reportStreamBootingTimer = window.setTimeout(() => {
            reportStreamBootingTimer = null;
            reportStreamStarted.value = true;
            finishReportStream();
        }, REPORT_STREAM_CURTAIN_MS);
        return;
    }
    reportStreamingEnabled.value = true;
    reportStreamBooting.value = true;
    reportStreamStarted.value = false;
    reportStreamCompleted.value = false;
    completedCatalogIds.value = new Set();
    reportStreamVisibleCount.value = 0;
    reportStreamInstantVisibleCount.value = 0;
    reportStreamCurrentLabel.value = options.restart ? '重新生成报告' : '准备生成报告';
    reportStreamCursor = 0;
    reportStreamQueue = collectReportStreamElements(root);
    reportStreamQueue.forEach(element => prepareReportStreamElement(element, false));
    reportStreamQueue.sort((a, b) => {
        if (a.contains(b)) return -1;
        if (b.contains(a)) return 1;
        return 0;
    });
    reportStreamTotalCount.value = reportStreamQueue.length;
    revealInitialReportStreamBlocks();
    setupReportStreamObserver();
    reportStreamBootingTimer = window.setTimeout(() => {
        reportStreamBootingTimer = null;
        reportStreamBooting.value = false;
        reportStreamStarted.value = true;
        reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, reportStreamPlaybackDelay(40));
    }, REPORT_STREAM_CURTAIN_MS);
}

function skipReportStream(): void {
    clearReportStreamTimer();
    if (!reportStreamStarted.value) reportStreamStarted.value = true;
    finishReportStream();
}

function showCriticalReportSnapshotImmediately(): void {
    clearReportStreamTimer();
    clearReportStreamBootingTimer();
    if (reportStreamStartTimer !== null) {
        window.clearTimeout(reportStreamStartTimer);
        reportStreamStartTimer = null;
    }
    reportStreamingEnabled.value = false;
    reportStreamBooting.value = false;
    reportStreamStarted.value = true;
    reportStreamCompleted.value = false;
    const root = reportStreamRoot();
    const elements = root ? collectReportStreamElements(root) : [];
    elements.forEach(revealReportStreamElement);
    reportStreamCurrentLabel.value = '关键数据已就绪';
    reportStreamTotalCount.value = elements.length;
    reportStreamVisibleCount.value = elements.length;
    reportStreamInstantVisibleCount.value = elements.length;
    nextTick(() => {
        renderTalentDemandMapInline();
        renderStackedDistributionCharts();
        scheduleReportVisualNumbering();
        updateActiveSection();
    });
}

function showCompleteReportImmediately(): void {
    clearReportStreamTimer();
    clearReportStreamBootingTimer();
    if (reportStreamStartTimer !== null) {
        window.clearTimeout(reportStreamStartTimer);
        reportStreamStartTimer = null;
    }
    reportStreamingEnabled.value = false;
    reportStreamBooting.value = false;
    reportStreamStarted.value = true;
    reportStreamCompleted.value = true;
    const root = reportStreamRoot();
    const elements = root ? collectReportStreamElements(root) : [];
    elements.forEach(element => {
        revealReportStreamElement(element);
        reportStreamSeenElements.add(element);
    });
    reportStreamQueue = [];
    reportStreamCursor = 0;
    reportStreamTotalCount.value = elements.length;
    reportStreamVisibleCount.value = elements.length;
    reportStreamInstantVisibleCount.value = elements.length;
    reportStreamCurrentLabel.value = '完整报告';
    markAllCatalogCompleted();
    nextTick(() => {
        renderRegionalBackgroundMap();
        renderRegionalIndustryMapInline();
        renderTalentDemandMapInline();
        renderSchoolMajorMapInline();
        renderProvinceSchoolDistributionMapInline();
        renderStackedDistributionCharts();
        scheduleReportVisualNumbering();
        updateActiveSection();
        maybeAutoDownloadReport();
    });
}

function maybeAutoDownloadReport(): void {
    if (!routeDownloadReport.value) return;
    if (!shouldBypassReportStream.value) return;
    const key = `${completedReportTask.value?.id || ''}:${route.fullPath}`;
    if (!completedReportTask.value || autoDownloadReportKey === key) return;
    autoDownloadReportKey = key;
    window.setTimeout(() => {
        void triggerReportDownload(savedRegionalDownloadScopes.value);
    }, 260);
}

function liveReportKeysInclude(keys: ReadonlySet<string>, ...candidates: string[]) {
    return candidates.some(key => keys.has(key));
}

async function loadLiveReportSnapshotData(newItemKeys: readonly string[]): Promise<void> {
    if (!newItemKeys.length) return;
    const keys = new Set(newItemKeys);
    const jobs = new Map<string, () => Promise<unknown>>();
    const enqueue = (id: string, job: () => Promise<unknown>) => jobs.set(id, job);

    if (keys.has('policy-store')) enqueue('policy-store', loadPolicyStoreFromJson);
    if (keys.has('regional-policy-background')) enqueue('regional-policy-background', loadRegionalPolicyBackground);
    if (keys.has('survey-purpose')) enqueue('survey-purpose', loadSurveyPurpose);
    if (liveReportKeysInclude(keys, 'sample-distribution', 'sample-distribution-province')) {
        enqueue('sample-distribution', loadSampleDistribution);
    }
    if (keys.has('industry-scale')) enqueue('industry-scale', loadIndustryScaleApiContent);
    if (keys.has('claw-positions')) enqueue('claw-positions', loadClawPositions);
    if (keys.has('position-capability-profiles')) enqueue('position-capability-profiles', loadSelectedPositionProfiles);
    if (keys.has('key-enterprise-recruitment')) enqueue('key-enterprise-recruitment', loadKeyEnterpriseRecruitment);
    if (keys.has('national-demand-analysis')) enqueue('national-demand-analysis', loadNationalDemandAnalysis);
    if (keys.has('talent-demand-map')) enqueue('talent-demand-map', loadTalentDemandMap);
    if (keys.has('national-rank')) enqueue('national-rank', loadTalentDemandRank);
    if (keys.has('selected-job-rank')) enqueue('selected-job-rank', loadJobGroupProvinceRank);
    if (keys.has('regional-all-job-rank')) enqueue('regional-all-job-rank', loadRegionalAllJobRank);
    if (keys.has('regional-job-scope')) enqueue('regional-job-scope', loadRegionalJobDemandScope);
    if (liveReportKeysInclude(keys, 'education-industry', 'education-selected')) {
        enqueue('education-distribution', loadEducationDistribution);
        enqueue('education-stacked', loadEducationStackedDistribution);
    }
    if (liveReportKeysInclude(keys, 'experience-industry', 'experience-selected')) {
        enqueue('experience-distribution', loadExperienceDistribution);
        enqueue('experience-rows', loadExperienceDistributionRows);
    }
    if (liveReportKeysInclude(keys, 'salary-industry', 'salary-selected')) {
        enqueue('salary-distribution', loadSalaryDistribution);
        enqueue('salary-stacked', loadSalaryStackedDistribution);
        enqueue('salary-tier', loadSalaryTier);
    }
    if (keys.has('regional-industry-map')) enqueue('regional-industry-map', loadRegionalIndustryMap);
    if (keys.has('regional-industry-scoped-map')) enqueue('regional-industry-scoped-map', loadRegionalIndustryScopedMap);
    if (keys.has('regional-industry-city-geo')) enqueue('regional-industry-city-geo', loadRegionalIndustryCityGeo);
    if (keys.has('province-key-enterprises')) enqueue('province-key-enterprises', loadProvinceKeyEnterprises);
    if (keys.has('province-application-scenarios')) enqueue('province-application-scenarios', loadProvinceApplicationScenarios);
    if (keys.has('school-major-map')) enqueue('school-major-map', loadSchoolMajorMap);
    if (keys.has('province-school-distribution')) enqueue('province-school-distribution', loadProvinceSchoolDistribution);
    if (keys.has('province-school-analysis')) {
        enqueue('province-school-analysis', () => loadProvinceSchoolDistributionAnalysis());
    }
    if (newItemKeys.some(key => key.startsWith('dify-'))) enqueue('dify-content', loadAllDifyContent);
    if (newItemKeys.some(key => /^section-analysis-[1-6]$/u.test(key))) {
        enqueue('provincial-section-analysis', loadProvincialSectionAnalyses);
    }
    if (newItemKeys.some(key => /^section-analysis-10[1-4]$/u.test(key))) {
        enqueue('conclusion-analysis', loadConclusionAnalyses);
    }

    await Promise.allSettled(Array.from(jobs.values(), job => job()));
    await nextTick();
    renderRegionalBackgroundMap();
    renderRegionalIndustryMapInline();
    renderTalentDemandMapInline();
    renderSchoolMajorMapInline();
    renderProvinceSchoolDistributionMapInline();
    renderStackedDistributionCharts();
    scheduleReportVisualNumbering();
}

function clearLiveReportPollTimer() {
    if (liveReportPollTimer !== null) {
        window.clearTimeout(liveReportPollTimer);
        liveReportPollTimer = null;
    }
}

function showInitialLiveReportContentImmediately() {
    const root = reportStreamRoot();
    const elements = root ? collectReportStreamElements(root) : [];
    elements.forEach(element => prepareReportStreamElement(element, true));
    reportStreamQueue = [];
    reportStreamCursor = 0;
    reportStreamVisibleCount.value = elements.length;
    reportStreamTotalCount.value = elements.length;
    reportStreamInstantVisibleCount.value = elements.length;
    syncCatalogCompletionFromVisibleHeadings();
    setupReportStreamObserver();
}

function commitLiveReportProgress(progress: LiveReportProgress): boolean {
    const current = {
        percent: liveReportPercent.value,
        visibleNodeIds: liveReportVisibleNodeIds.value
    };
    const next = advanceLiveReportProgress(current, progress);
    if (next === current) return false;
    liveReportPercent.value = next.percent;
    liveReportVisibleNodeIds.value = new Set(next.visibleNodeIds);
    return true;
}

function collectReportNodeIds(nodes: ReportNode[], target = new Set<string>()): Set<string> {
    nodes.forEach(node => {
        target.add(node.id);
        collectReportNodeIds(reportNodeChildren(node), target);
    });
    return target;
}

function commitCompleteLiveReportProgress(): void {
    liveReportVisibleNodeIds.value = collectReportNodeIds(reportSections.value);
    liveReportPercent.value = 100;
}

function stopLiveReport(options: { reset?: boolean } = {}) {
    liveReportRunToken += 1;
    clearLiveReportPollTimer();
    clearReportStreamTimer();
    liveReportRefreshPromise = null;
    liveReportInitializing.value = false;
    if (options.reset) {
        reportStreamObserver?.disconnect();
        reportStreamQueue = [];
        reportStreamCursor = 0;
        liveReportTaskId = '';
        liveReportActive.value = false;
        liveReportPercent.value = 0;
        liveReportManifest.value = null;
        liveReportVisibleNodeIds.value = new Set();
        streamVisibleCatalogIds.value = new Set();
        reportTaskContentReady.value = false;
        liveReportError.value = '';
        liveReportConnectionFailures.value = 0;
    }
}

function scheduleLiveReportRefresh(token: number, delay = 1500) {
    clearLiveReportPollTimer();
    if (!liveReportActive.value || token !== liveReportRunToken) return;
    liveReportPollTimer = window.setTimeout(() => {
        liveReportPollTimer = null;
        void refreshLiveReportSnapshot(token);
    }, delay);
}

async function finishLiveReportSnapshot(task: ReportTask, token: number) {
    try {
        const bundled = await hydrateReportTaskSnapshotBundle(task.id, true);
        if (token !== liveReportRunToken) return;
        hydratedBackendReportTask.value = bundled.task;
    } catch (bundleError) {
        console.warn('[talent-report] final snapshot bundle not ready, using complete item snapshots', bundleError);
        await hydrateReportTaskSnapshot(task, true);
        if (token !== liveReportRunToken) return;
    }
    commitCompleteLiveReportProgress();
    liveReportError.value = '';
    liveReportInitializing.value = false;
    await nextTick();
    showCompleteReportImmediately();
    reportTaskContentReady.value = true;
    liveReportActive.value = false;
    clearLiveReportPollTimer();
}

async function refreshLiveReportSnapshot(token: number): Promise<void> {
    if (!routeTaskId.value || token !== liveReportRunToken || !liveReportActive.value) return;
    if (liveReportRefreshPromise) return liveReportRefreshPromise;
    const taskId = routeTaskId.value;
    const refreshPromise = (async () => {
        try {
            const [snapshot, refreshedTask] = await Promise.all([
                hydratePartialReportTaskSnapshot(taskId),
                refreshReportTaskFromBackend(taskId)
            ]);
            if (token !== liveReportRunToken || !liveReportActive.value) return;
            if (refreshedTask) hydratedBackendReportTask.value = refreshedTask;
            const firstHydration = liveReportManifest.value === null;
            liveReportManifest.value = snapshot.manifest;
            await loadLiveReportSnapshotData(firstHydration ? snapshot.availableItemKeys : snapshot.newItemKeys);
            if (token !== liveReportRunToken || !liveReportActive.value) return;
            const progress = calculateLiveReportProgress(snapshot.manifest);
            commitLiveReportProgress({
                ...progress,
                percent: refreshedTask?.status === 'completed'
                    ? progress.percent
                    : Math.min(99, progress.percent)
            });
            liveReportError.value = refreshedTask?.status === 'failed'
                ? refreshedTask.error || refreshedTask.currentStep || '报告生成已暂停'
                : '';
            liveReportConnectionFailures.value = 0;
            liveReportInitializing.value = false;
            await nextTick();
            if (firstHydration) {
                showInitialLiveReportContentImmediately();
            } else {
                setupReportStreamObserver();
                appendNewReportStreamBlocks();
                syncCatalogCompletionFromVisibleHeadings();
            }
            updateActiveSection();
            if (refreshedTask?.status === 'completed' && snapshot.manifest.snapshotReady) {
                await finishLiveReportSnapshot(refreshedTask, token);
                return;
            }
            scheduleLiveReportRefresh(token);
        } catch (error) {
            if (token !== liveReportRunToken || !liveReportActive.value) return;
            liveReportConnectionFailures.value += 1;
            liveReportInitializing.value = false;
            liveReportError.value = error instanceof Error ? error.message : String(error);
            const retryDelay = Math.min(10000, 1500 * (2 ** Math.min(liveReportConnectionFailures.value - 1, 3)));
            scheduleLiveReportRefresh(token, retryDelay);
        }
    })();
    liveReportRefreshPromise = refreshPromise;
    try {
        await refreshPromise;
    } finally {
        if (liveReportRefreshPromise === refreshPromise) liveReportRefreshPromise = null;
    }
}

function startLiveReport() {
    const taskId = routeTaskId.value;
    if (!taskId) return;
    if (liveReportActive.value && liveReportTaskId === taskId) {
        reportStreamBooting.value = false;
        return;
    }
    stopLiveReport({ reset: true });
    liveReportTaskId = taskId;
    liveReportActive.value = true;
    liveReportInitializing.value = true;
    reportStreamBooting.value = false;
    reportStreamStarted.value = true;
    reportStreamCompleted.value = false;
    reportStreamQueue = [];
    reportStreamCursor = 0;
    reportStreamVisibleCount.value = 0;
    reportStreamTotalCount.value = 0;
    reportStreamInstantVisibleCount.value = 0;
    const token = liveReportRunToken;
    void refreshLiveReportSnapshot(token);
}

interface CompletedReportHydrationOptions {
    showCurtain?: boolean;
}

async function ensureCompletedReportHydrated(options: CompletedReportHydrationOptions = {}): Promise<boolean> {
    let task = routeReportTask.value;
    if (!task && routeTaskId.value) {
        await hydrateRouteReportTaskFromBackend();
        task = routeReportTask.value;
    }
    if (!task) {
        completedTaskHydrationError.value = '未找到对应的报告任务';
        return false;
    }
    const hydrationKey = `${task.id}:${route.fullPath}`;
    if (completedTaskHydrationKey === hydrationKey && completedTaskHydrationPromise) {
        return completedTaskHydrationPromise;
    }
    if (completedTaskHydrationKey === hydrationKey && !completedTaskHydrating.value) {
        const ready = !completedTaskHydrationError.value;
        if (ready) commitCompleteLiveReportProgress();
        return completedTaskHydrationPromise || Promise.resolve(ready);
    }
    completedTaskHydrationKey = hydrationKey;
    completedTaskHydrationError.value = '';
    completedTaskCriticalReady.value = false;
    if (options.showCurtain) completedTaskHydrating.value = true;
    completedTaskHydrationPromise = (async () => {
        if (task.backendTask) {
            const startedAt = Date.now();
            let currentTask = task;
            while (currentTask.status !== 'completed') {
                if (currentTask.status === 'failed') {
                    throw new Error(currentTask.error || '报告快照生成失败，请返回列表页重试');
                }
                if (Date.now() - startedAt >= 10 * 60 * 1000) {
                    throw new Error('等待报告快照生成超时，请返回列表页查看任务状态');
                }
                completedTaskHydrationStatus.value = currentTask.currentStep || `正在生成报告快照（${currentTask.completedSteps}/${currentTask.totalSteps}）`;
                await new Promise(resolve => window.setTimeout(resolve, 1500));
                const refreshed = await refreshReportTaskFromBackend(currentTask.id);
                if (refreshed) {
                    currentTask = refreshed;
                    hydratedBackendReportTask.value = refreshed;
                }
            }
            completedTaskHydrationStatus.value = '正在读取报告快照';
            await hydrateReportTaskSnapshot(currentTask);
        }
        completedTaskHydrationStatus.value = '正在恢复关键正文与数据';
        await Promise.all([
            loadSampleDistribution(),
            loadIndustryScaleApiContent(),
            loadNationalDemandAnalysis(),
            loadTalentDemandMap(),
            loadSelectedPositionProfiles(),
            loadTalentDemandRank(),
            loadJobGroupProvinceRank(),
            loadRegionalAllJobRank(),
            loadRegionalJobDemandScope(),
            loadEducationDistribution(),
            loadExperienceDistribution(),
            loadExperienceDistributionRows(),
            loadSalaryDistribution(),
            loadSalaryStackedDistribution(),
            loadPolicyStoreFromJson(),
            loadClawPositions()
        ]);
        await nextTick();
        renderTalentDemandMapInline();
        renderStackedDistributionCharts();
        completedTaskCriticalReady.value = true;
        completedTaskHydrationStatus.value = '关键数据已就绪，正在恢复地图和后部章节';
        showCriticalReportSnapshotImmediately();
        await new Promise(resolve => window.requestAnimationFrame(() => resolve(null)));
        await Promise.all([
            loadRegionalIndustryMap(),
            loadRegionalIndustryScopedMap(),
            loadProvinceKeyEnterprises(),
            loadProvinceApplicationScenarios(),
            loadSalaryTier(),
            loadKeyEnterpriseRecruitment(),
            loadSchoolMajorMap(),
            loadProvinceSchoolDistribution(),
            loadRegionalIndustryCityGeo(),
            loadAllDifyContent(),
            loadProvincialSectionAnalyses(),
            loadConclusionAnalyses()
        ]);
        await nextTick();
        renderRegionalBackgroundMap();
        renderRegionalIndustryMapInline();
        renderTalentDemandMapInline();
        renderSchoolMajorMapInline();
        renderProvinceSchoolDistributionMapInline();
        renderStackedDistributionCharts();
        await new Promise(resolve => window.requestAnimationFrame(() => resolve(null)));
        commitCompleteLiveReportProgress();
        return true;
    })();
    try {
        return await completedTaskHydrationPromise;
    } catch (error) {
        completedTaskHydrationError.value = error instanceof Error ? error.message : String(error);
        console.error('[talent-report] snapshot hydration failed', error);
        completedTaskHydrationKey = '';
        return false;
    } finally {
        if (options.showCurtain) completedTaskHydrating.value = false;
        completedTaskHydrationPromise = null;
    }
}

async function showCompletedReportSnapshotWhenReady(): Promise<void> {
    const ready = await ensureCompletedReportHydrated({ showCurtain: true });
    if (!ready) return;
    await nextTick();
    showCompleteReportImmediately();
    reportTaskContentReady.value = true;
}

function waitForReportExportFrame(): Promise<void> {
    return new Promise(resolve => {
        let resolved = false;
        const finish = () => {
            if (resolved) return;
            resolved = true;
            resolve();
        };
        window.setTimeout(finish, 120);
        window.requestAnimationFrame(() => {
            window.requestAnimationFrame(finish);
        });
    });
}

function promiseWithTimeout<T>(task: Promise<T>, timeoutMs: number, message: string): Promise<T> {
    return new Promise((resolve, reject) => {
        const timer = window.setTimeout(() => {
            reject(new Error(message));
        }, timeoutMs);
        task.then(
            value => {
                window.clearTimeout(timer);
                resolve(value);
            },
            error => {
                window.clearTimeout(timer);
                reject(error);
            }
        );
    });
}

async function ensureReportExportDataReady(): Promise<void> {
    const withTimeout = <T>(task: Promise<T>, timeoutMs = 25000): Promise<T | null> => Promise.race([
        task,
        new Promise<null>(resolve => window.setTimeout(() => resolve(null), timeoutMs))
    ]);

    if (!talentRankRows.value.length) {
        const nationalData = await withTimeout(fetchTalentDemandRank(buildTalentRankRequestSnapshot(TALENT_RANK_FETCH_LIMIT, 'national')));
        if (nationalData && talentRankDataHasDisplayRows(nationalData)) {
            talentRankData.value = nationalData;
            talentRankNonEmptyCache.set('export-national', nationalData);
            talentRankNonEmptyCache.set(nationalData.requestKey || 'export-national', nationalData);
            talentRankError.value = '';
        }
    }

    if (!regionalAllJobRankRows.value.length) {
        const regionalAllData = await withTimeout(fetchTalentDemandRank(buildTalentRankRequestSnapshot(TALENT_RANK_FETCH_LIMIT, 'selected', {
            includeMajor: false,
            includePositions: false,
            forceMacroRegion: true
        })));
        if (regionalAllData && talentRankDataHasDisplayRows(regionalAllData)) {
            regionalAllJobRankData.value = regionalAllData;
            regionalAllJobRankError.value = '';
        }
    }

    if (!getJobGroupRows(jobGroupTableRows).length) {
        const selectedJobData = await withTimeout(fetchTalentDemandRank(buildTalentRankRequestSnapshot(TALENT_RANK_FETCH_LIMIT, 'selected', {
            includeMajor: false,
            includePositions: true,
            forceMacroRegion: true
        })), 12000);
        if (selectedJobData && talentRankDataHasDisplayRows(selectedJobData)) {
            jobGroupRankData.value = selectedJobData;
            jobGroupRankError.value = '';
        }
    }

    if (!regionalJobDemandScopeRows.value.length && regionalJobDemandScopeLoading.value) {
        await withTimeout(loadRegionalJobDemandScope(), 8000);
    }
    if (!provinceSchoolDistributionCityRows.value.length && provinceSchoolDistributionLoading.value) {
        await withTimeout(loadProvinceSchoolDistribution(), 12000);
    }
    if (reportSelection.value.province && !regionalIndustryScopedRows().length) {
        await withTimeout(loadRegionalIndustryScopedMap(), 12000);
    } else if (regionalIndustryScopedMapLoading.value) {
        await withTimeout(loadRegionalIndustryScopedMap(), 8000);
    }
    await nextTick();
    renderSchoolMajorMapInline();
    renderProvinceSchoolDistributionMapInline();
    await waitForReportExportFrame();
}

function scheduleReportStreamStart(restart = false): void {
    clearReportStreamTimer();
    clearReportStreamBootingTimer();
    if (shouldBypassReportStream.value) {
        reportStreamBooting.value = true;
        if (isLiveGeneratingTaskView.value || (routeTaskId.value && !routeReportTask.value)) {
            nextTick(startLiveReport);
        } else {
            stopLiveReport({ reset: true });
            nextTick(() => void showCompletedReportSnapshotWhenReady());
        }
        return;
    }
    stopLiveReport({ reset: true });
    reportStreamStartTimer = window.setTimeout(() => {
        reportStreamStartTimer = null;
        nextTick(() => startReportStream({ restart }));
    }, restart ? reportStreamPlaybackDelay(120) : 0);
}

async function triggerReportDownload(scopeOverride?: string[]): Promise<void> {
    if (liveReportActive.value) {
        window.alert('报告仍在生成，完整内容生成后才可预览或下载。');
        return;
    }
    try {
        await ensureReportExportDataReady();
        await waitForReportExportFrame();
    } catch (error) {
        throw error;
    }
    const sourceScopes = scopeOverride || regionalDownloadScopes.value;
    const scopes = [...sourceScopes];
    const reportRoot = mainRef.value || document.querySelector<HTMLElement>('.report-main');
    if (!reportRoot) {
        window.print();
        return;
    }
    const preparedExport = prepareReportExportDom(reportRoot, scopes);
    document.body.classList.add('exporting-report');
    const originalTitle = document.title;
    document.title = `${reportTitle.value}-${preparedExport.scopeSuffix}-${formatExportDateStamp()}`;
    let cleaned = false;
    let fallbackCleanupTimer: number | null = null;
    const cleanup = () => {
        if (cleaned) return;
        cleaned = true;
        if (fallbackCleanupTimer !== null) {
            window.clearTimeout(fallbackCleanupTimer);
            fallbackCleanupTimer = null;
        }
        document.body.classList.remove('exporting-report');
        preparedExport.cleanup();
        document.title = originalTitle;
        window.removeEventListener('afterprint', cleanup);
        if (reportStreamStarted.value && !reportStreamCompleted.value && reportStreamTimer === null && reportStreamTypingTimer === null) {
            reportStreamTimer = window.setTimeout(revealNextReportStreamBlock, reportStreamPlaybackDelay(80));
        }
    };
    window.addEventListener('afterprint', cleanup);
    try {
        await nextTick();
        await waitForReportExportFrame();
        fallbackCleanupTimer = window.setTimeout(cleanup, 120000);
        window.print();
    } catch (error) {
        cleanup();
        throw error;
    }
}

function saveRegionalDownloadScopes(): void {
    savedRegionalDownloadScopes.value = [...regionalDownloadScopes.value];
    regionalDownloadPanelOpen.value = false;
    nextTick(renderRegionalBackgroundMap);
}

function resetRegionalDownloadScopesDraft(): void {
    regionalDownloadScopes.value = [...savedRegionalDownloadScopes.value];
}

function downloadFullReport(): void {
    triggerReportDownload(savedRegionalDownloadScopes.value);
}

function canvasHasVisibleInk(canvas: HTMLCanvasElement): boolean {
    const context = canvas.getContext('2d');
    if (!context || canvas.width <= 0 || canvas.height <= 0) return false;
    const sampleColumns = 28;
    const sampleRows = 42;
    const radius = 2;
    let inkPixels = 0;
    for (let row = 0; row < sampleRows; row += 1) {
        for (let col = 0; col < sampleColumns; col += 1) {
            const x = Math.min(canvas.width - 1, Math.max(0, Math.floor((canvas.width * (col + 0.5)) / sampleColumns)));
            const y = Math.min(canvas.height - 1, Math.max(0, Math.floor((canvas.height * (row + 0.5)) / sampleRows)));
            const pixels = context.getImageData(
                Math.max(0, x - radius),
                Math.max(0, y - radius),
                Math.min(radius * 2 + 1, canvas.width - Math.max(0, x - radius)),
                Math.min(radius * 2 + 1, canvas.height - Math.max(0, y - radius))
            ).data;
            for (let index = 0; index < pixels.length; index += 4) {
                const alpha = pixels[index + 3];
                if (alpha <= 12) continue;
                const red = pixels[index];
                const green = pixels[index + 1];
                const blue = pixels[index + 2];
                if (red < 242 || green < 242 || blue < 242) {
                    inkPixels += 1;
                    if (inkPixels >= 24) return true;
                }
            }
        }
    }
    return false;
}

function preparePdfMvpClone(reportClone: HTMLElement): void {
    reportClone.classList.remove('report-stream-booting');
    reportClone.classList.add('pdf-mvp-export-article');
    reportClone.style.width = '1240px';
    reportClone.style.maxWidth = 'none';
    reportClone.style.margin = '0';
    reportClone.style.padding = '0';
    reportClone.style.opacity = '1';
    reportClone.style.transform = 'none';
    reportClone.style.filter = 'none';
    reportClone.querySelectorAll<HTMLElement>('.report-stream-curtain, .report-stream-status, .export-download-bar, .floating-tools').forEach(node => node.remove());
    reportClone.querySelectorAll<HTMLElement>('[data-export-hidden]').forEach(node => node.remove());
    reportClone.querySelectorAll<HTMLElement>('.export-print-table-host').forEach(node => {
        node.style.display = 'block';
    });
    reportClone.querySelectorAll<HTMLElement>('.report-stream-item.is-visible').forEach(node => {
        node.style.opacity = '1';
        node.style.transform = 'none';
        node.style.filter = 'none';
        node.style.animation = 'none';
        node.style.transition = 'none';
        if (node.matches('tr')) node.style.display = 'table-row';
        else node.style.display = '';
    });
    reportClone.querySelectorAll<HTMLElement>('.report-stream-item.is-pending').forEach(node => {
        node.style.display = 'none';
    });
}

async function generatePdfMvpFile(onProgress: (label: string) => void = () => undefined): Promise<void> {
    const reportRoot = mainRef.value?.querySelector<HTMLElement>('.report-article');
    if (!reportRoot) {
        throw new Error('未找到报告正文，暂无法生成 PDF。');
    }
    onProgress('准备中');
    document.body.classList.add('exporting-report');
    const originalTitle = document.title;
    const originalBodyOverflow = document.body.style.overflow;
    const originalScrollTop = mainRef.value?.scrollTop || 0;
    let exportHost: HTMLDivElement | null = null;
    let preparedExport: PreparedReportExportDom | null = null;
    try {
        await ensureReportExportDataReady();
        await nextTick();
        await waitForReportExportFrame();
        preparedExport = prepareReportExportDom(reportRoot, savedRegionalDownloadScopes.value);
        document.title = `${reportTitle.value}-${preparedExport.scopeSuffix}-${formatExportDateStamp()}`;
        await nextTick();
        await waitForReportExportFrame();
        document.body.style.overflow = 'visible';
        exportHost = document.createElement('div');
        exportHost.className = 'pdf-mvp-export-host';
        exportHost.setAttribute('aria-hidden', 'true');
        const reportClone = reportRoot.cloneNode(true) as HTMLElement;
        preparePdfMvpClone(reportClone);
        exportHost.appendChild(reportClone);
        document.body.appendChild(exportHost);
        await nextTick();
        await waitForReportExportFrame();
        const [{ default: html2canvas }, { jsPDF }] = await promiseWithTimeout(Promise.all([
            import('html2canvas'),
            import('jspdf')
        ]), 15000, 'PDF 生成组件加载超时，请刷新页面后重试。');
        const pdf = new jsPDF({
            orientation: 'portrait',
            unit: 'mm',
            format: 'a4',
            compress: true
        });
        const pageWidth = pdf.internal.pageSize.getWidth();
        const pageHeight = pdf.internal.pageSize.getHeight();
        const margin = 8;
        const contentWidth = pageWidth - margin * 2;
        const contentHeight = pageHeight - margin * 2;
        const exportWidth = 1240;
        const pageCssHeight = Math.max(1, Math.floor(exportWidth * (contentHeight / contentWidth)));
        const totalHeight = Math.max(1, Math.ceil(reportClone.scrollHeight));
        const maxCanvasHeight = 32000;
        const maxCanvasArea = 90000000;
        const renderScale = Math.min(
            1.18,
            maxCanvasHeight / totalHeight,
            Math.sqrt(maxCanvasArea / (exportWidth * totalHeight))
        );
        if (renderScale < 0.68 || pageCssHeight * renderScale > 32760) {
            throw new Error('报告内容过长，直接生成 PDF 可能超出浏览器画布上限，请先使用“预览及下载报告”。');
        }
        await waitForReportExportFrame();
        const pageCanvas = document.createElement('canvas');
        const pageContext = pageCanvas.getContext('2d');
        if (!pageContext) throw new Error('无法创建 PDF 分页画布。');
        const pagePixelWidth = Math.max(1, Math.floor(exportWidth * renderScale));
        const pagePixelHeight = Math.max(1, Math.floor(pagePixelWidth * (contentHeight / contentWidth)));
        pageCanvas.width = pagePixelWidth;
        pageCanvas.height = pagePixelHeight;
        let offsetY = 0;
        let pageIndex = 0;
        let hasVisibleContent = false;
        const totalPages = Math.max(1, Math.ceil(totalHeight / pageCssHeight));
        const pagesPerRenderChunk = 4;
        while (offsetY < totalHeight) {
            const chunkStartPage = pageIndex + 1;
            const chunkCssHeight = Math.min(pageCssHeight * pagesPerRenderChunk, totalHeight - offsetY);
            const chunkPageCount = Math.max(1, Math.ceil(chunkCssHeight / pageCssHeight));
            const chunkEndPage = Math.min(totalPages, pageIndex + chunkPageCount);
            onProgress(`生成中 ${chunkStartPage}-${chunkEndPage}/${totalPages}`);
            await nextTick();
            const chunkCanvas = await promiseWithTimeout(html2canvas(reportClone, {
                backgroundColor: '#ffffff',
                scale: renderScale,
                useCORS: true,
                logging: false,
                x: 0,
                y: offsetY,
                width: exportWidth,
                height: chunkCssHeight,
                windowWidth: exportWidth,
                windowHeight: chunkCssHeight,
                scrollX: 0,
                scrollY: 0
            }), 60000, 'PDF 当前分块渲染超过 60 秒仍未完成，已自动取消，请稍后重试或使用“预览及下载报告”。');
            if (chunkCanvas.width <= 0 || chunkCanvas.height <= 0) {
                throw new Error('PDF 截图画布为空，请稍后等报告内容生成后重试。');
            }
            if (!hasVisibleContent && canvasHasVisibleInk(chunkCanvas)) {
                hasVisibleContent = true;
            }
            let chunkPageOffset = 0;
            while (chunkPageOffset < chunkCssHeight && pageIndex < totalPages) {
                const sourceY = Math.max(0, Math.floor(chunkPageOffset * renderScale));
                const sourceHeight = Math.min(pagePixelHeight, chunkCanvas.height - sourceY);
                pageContext.fillStyle = '#ffffff';
                pageContext.fillRect(0, 0, pageCanvas.width, pageCanvas.height);
                pageContext.drawImage(
                    chunkCanvas,
                    0,
                    sourceY,
                    chunkCanvas.width,
                    sourceHeight,
                    0,
                    0,
                    pageCanvas.width,
                    sourceHeight
                );
                if (pageIndex > 0) pdf.addPage();
                const imageData = pageCanvas.toDataURL('image/jpeg', 0.96);
                pdf.addImage(imageData, 'JPEG', margin, margin, contentWidth, contentHeight);
                chunkPageOffset += pageCssHeight;
                pageIndex += 1;
            }
            offsetY += chunkCssHeight;
            await waitForReportExportFrame();
        }
        if (!hasVisibleContent) {
            throw new Error('PDF 截图内容为空白，已取消保存。请等待报告出现正文后重试。');
        }
        onProgress('下载中');
        await nextTick();
        const scope = preparedExport.scopeSuffix || reportSelection.value.regionLabel || reportSelection.value.regionArea || reportSelection.value.province || '报告';
        const fileName = `${reportTitle.value}-${scope}-${formatExportDateStamp()}.pdf`;
        pdf.save(fileName);
    } catch (error) {
        console.error('[PDF MVP] export failed', error);
        throw error;
    } finally {
        exportHost?.remove();
        document.body.style.overflow = originalBodyOverflow;
        document.body.classList.remove('exporting-report');
        preparedExport?.cleanup();
        exportingReport.value = false;
        document.title = originalTitle;
        if (mainRef.value) mainRef.value.scrollTop = originalScrollTop;
    }
}

async function downloadPdfMvp(): Promise<void> {
    if (pdfMvpExporting.value) return;
    pdfMvpExporting.value = true;
    pdfMvpProgressLabel.value = '准备中';
    try {
        await generatePdfMvpFile(label => {
            pdfMvpProgressLabel.value = label;
        });
    } catch (error) {
        window.alert(`PDF生成失败：${normalizeWorkflowError(error)}`);
    } finally {
        pdfMvpProgressLabel.value = '';
        pdfMvpExporting.value = false;
    }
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
    regionalPolicyBackground.value = '';
    regionalPolicySources.value = [];
    try {
        const url = new URL(endpoint, window.location.origin);
        applyReportSelectionParams(url);
        applyRegionalPolicyScopeParams(url);
        url.searchParams.set('refresh', '1');
        url.searchParams.set('selection_context', reportSelectionContext.value);
        url.searchParams.set('t', String(Date.now()));
        const response = await fetch(url.toString());
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'Policy service failed');
        updateWorkflowStep('generate', 'done', '内容生成完成');
        updateWorkflowStep('clean', 'done', `清洗完成，保留 ${payload.data?.policyCount || 0} 条`);
        updateWorkflowStep('layout', 'done', '排版整理完成');
        updateWorkflowStep('present', 'done', '页面呈现完成');
        liveMacroParagraphs.value = payload.data?.paragraphs || [];
        liveMacroPolicyTables.value = normalizePolicyTablesFromPayload(payload.data || {});
        syncRegionalPolicyBackgroundFromPayload(payload.data || {});
        await loadRegionalPolicyBackground();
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
    regionalPolicyBackground.value = '';
    regionalPolicySources.value = [];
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

    const streamUrl = new URL(streamEndpoint, window.location.origin);
    applyReportSelectionParams(streamUrl);
    applyRegionalPolicyScopeParams(streamUrl);
    streamUrl.searchParams.set('refresh', '1');
    streamUrl.searchParams.set('selection_context', reportSelectionContext.value);
    streamUrl.searchParams.set('t', String(Date.now()));
    workflowSource = new EventSource(streamUrl.toString());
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
            liveMacroPolicyTables.value = normalizePolicyTablesFromPayload(message.payload || {});
            syncRegionalPolicyBackgroundFromPayload(message.payload || {});
            void loadRegionalPolicyBackground();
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

function setActivePanel(panel: 'basic' | 'outline'): void {
    activePanel.value = panel;
    if (reportStreamStarted.value && !reportStreamCompleted.value) {
        fastForwardReportStreamBlocks(panel === 'outline' ? 2 : 1);
    }
    if (panel === 'outline') scrollCatalogToActive();
}

function markAllCatalogCompleted(): void {
    const allIds = new Set(snapshotCatalogItems.value.map(item => item.id));
    streamVisibleCatalogIds.value = allIds;
    completedCatalogIds.value = new Set(allIds);
}

function catalogHeadingElement(section: HTMLElement): HTMLElement | null {
    return section.querySelector<HTMLElement>(':scope > h2, :scope > h3, :scope > h5, :scope > .topic-heading-row');
}

function isCatalogHeadingVisible(itemId: string): boolean {
    const section = document.getElementById(itemId);
    if (!(section instanceof HTMLElement)) return false;
    const heading = catalogHeadingElement(section);
    return Boolean(heading?.classList.contains('is-visible'));
}

function syncCatalogCompletionFromVisibleHeadings(): void {
    if (reportStreamCompleted.value && reportTaskContentReady.value) {
        markAllCatalogCompleted();
        return;
    }
    const visible = new Set<string>();
    const committed = streamVisibleCatalogIds.value;
    for (const item of snapshotCatalogItems.value) {
        if (!committed.has(item.id) && !isCatalogHeadingVisible(item.id)) break;
        visible.add(item.id);
    }
    streamVisibleCatalogIds.value = visible;
    completedCatalogIds.value = new Set(visible);
}

function syncCatalogWithStreamElement(element: HTMLElement): void {
    const catalogIds = new Set(snapshotCatalogItems.value.map(item => item.id));
    const section = element.closest<HTMLElement>('[data-report-section]');
    let current: HTMLElement | null = section;
    while (current) {
        if (current.id && catalogIds.has(current.id)) {
            if (activeId.value !== current.id) {
                activeId.value = current.id;
                scrollCatalogToActive();
            }
            syncCatalogCompletionFromVisibleHeadings();
            return;
        }
        current = current.parentElement?.closest<HTMLElement>('[data-report-section]') || null;
    }
    syncCatalogCompletionFromVisibleHeadings();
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
    if (reportStreamStarted.value && !reportStreamCompleted.value) return;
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
    regionalDownloadPanelOpen.value = false;
}

function toggleRegionalDownloadPanel(): void {
    if (!regionalDownloadPanelOpen.value) {
        resetRegionalDownloadScopesDraft();
        regionalDownloadPanelOpen.value = true;
        return;
    }
    resetRegionalDownloadScopesDraft();
    regionalDownloadPanelOpen.value = false;
}

const REPORT_FIGURE_SELECTOR = [
    '.industry-scale-figure',
    'figure:not(.industry-scale-panel)',
    '.province-school-distribution-map-block',
    '.regional-industry-map-inline',
    '.talent-demand-map-inline',
    '.stacked-distribution-panel',
    '.school-major-map-host',
].join(',');
const REPORT_TABLE_TITLE_SELECTOR = 'h3,h4,h5,h6,.job-group-hot-title,.export-table-title';

function stripReportVisualNumberPrefix(value: string): string {
    return value
        .replace(/^\s*(?:图表|图|表)\s*\d+(?:\s*[-—－]\s*\d+)?\s*[:：.．、-]?\s*/u, '')
        .trim();
}

function isReportVisualVisible(element: HTMLElement): boolean {
    return element.getClientRects().length > 0;
}

function getTopLevelReportVisuals(root: HTMLElement, selector: string): HTMLElement[] {
    const candidates = Array.from(root.querySelectorAll<HTMLElement>(selector))
        .filter(isReportVisualVisible);
    const candidateSet = new Set(candidates);
    return candidates.filter(element => {
        if (element.classList.contains('stacked-distribution-panel')) return true;
        const parentCandidate = element.parentElement?.closest(selector);
        return !parentCandidate || !candidateSet.has(parentCandidate as HTMLElement);
    });
}

function findFigureCaptionTarget(element: HTMLElement): HTMLElement | null {
    const heading = element.querySelector<HTMLElement>(
        ':scope > .industry-scale-figure-head h4, :scope > .stacked-distribution-head strong, :scope > h4, :scope > h5, :scope > h6, :scope > header h4, :scope > header h5, :scope > header h6'
    );
    if (heading) return heading;
    const figcaption = element.querySelector<HTMLElement>(':scope > figcaption');
    if (!figcaption) return null;
    return figcaption.querySelector<HTMLElement>(':scope > span[id]') || figcaption;
}

function findPreviousTitleSibling(element: HTMLElement | null): HTMLElement | null {
    let current = element?.previousElementSibling as HTMLElement | null;
    while (current) {
        if (current.matches(REPORT_TABLE_TITLE_SELECTOR)) return current;
        if (
            !current.classList.contains('regional-industry-map-status')
            && !current.classList.contains('talent-rank-meta')
            && !current.classList.contains('job-group-demand-analysis')
        ) {
            break;
        }
        current = current.previousElementSibling as HTMLElement | null;
    }
    return null;
}

function findTableCaptionTarget(table: HTMLTableElement): HTMLElement | null {
    const capabilityWrapper = table.closest<HTMLElement>('.job-capability-table-wrap');
    if (capabilityWrapper) {
        const heading = capabilityWrapper.querySelector<HTMLElement>(':scope > .job-capability-single-title');
        if (heading) return heading;
    }
    const policyBlock = table.closest<HTMLElement>('.policy-layout-block');
    if (policyBlock) {
        const heading = policyBlock.querySelector<HTMLElement>(':scope > h4, :scope > h5');
        if (heading) return heading;
    }
    const keyEnterpriseBlock = table.closest<HTMLElement>('.key-enterprise-recruitment');
    if (keyEnterpriseBlock) {
        const heading = keyEnterpriseBlock.querySelector<HTMLElement>(':scope > h6');
        if (heading) return heading;
    }
    const siblingTitle = findPreviousTitleSibling(table) || findPreviousTitleSibling(table.parentElement as HTMLElement | null);
    if (siblingTitle) return siblingTitle;
    const rankPanel = table.closest<HTMLElement>('.talent-rank-panel');
    if (rankPanel) {
        const heading = rankPanel.querySelector<HTMLElement>('.talent-rank-head h5');
        if (heading) return heading;
    }
    return null;
}

function applyReportVisualNumber(target: HTMLElement, kind: '图' | '表', index: number, fallbackTitle: string): void {
    target.classList.toggle('report-numbered-figure-title', kind === '图');
    target.classList.toggle('report-numbered-table-title', kind === '表');
    const cleanTitle = stripReportVisualNumberPrefix(target.textContent || fallbackTitle) || fallbackTitle;
    const nextText = `${kind}${index} ${cleanTitle}`;
    if ((target.textContent || '').trim() !== nextText) {
        target.textContent = nextText;
    }
}

function insertedReportCaption(kind: '图' | '表', index: number, title: string): HTMLElement {
    const caption = document.createElement('div');
    caption.className = `report-auto-caption report-auto-caption--${kind === '图' ? 'figure' : 'table'}`;
    caption.dataset.reportAutoCaption = '1';
    caption.textContent = `${kind}${index} ${stripReportVisualNumberPrefix(title) || (kind === '图' ? '图示' : '数据表')}`;
    return caption;
}

function visualFallbackTitle(element: HTMLElement, kind: '图' | '表'): string {
    const ariaLabel = element.getAttribute('aria-label') || element.querySelector<HTMLElement>('[aria-label]')?.getAttribute('aria-label') || '';
    if (ariaLabel) return stripReportVisualNumberPrefix(ariaLabel);
    return kind === '图' ? '图示' : '数据表';
}

function tableFallbackTitle(table: HTMLTableElement): string {
    const wrapper = table.closest<HTMLElement>('.policy-table-wrap, .talent-rank-table-wrap, .urgent-talent-table-wrap, .school-major-data-table-wrap, .key-enterprise-recruitment, .export-table-block');
    return visualFallbackTitle(wrapper || table, '表').replace(/表格$/u, '表') || '数据表';
}

function renumberReportVisuals(): void {
    const root = mainRef.value;
    if (!root || reportVisualNumberingRunning) return;
    reportVisualNumberingRunning = true;
    reportVisualNumberingObserver?.disconnect();
    try {
        root.querySelectorAll<HTMLElement>('.report-auto-caption[data-report-auto-caption="1"]').forEach(node => node.remove());
        root.querySelectorAll<HTMLElement>('.report-numbered-figure-title,.report-numbered-table-title').forEach(node => {
            node.classList.remove('report-numbered-figure-title', 'report-numbered-table-title');
        });

        const figures = getTopLevelReportVisuals(root, REPORT_FIGURE_SELECTOR);
        figures.forEach((figure, index) => {
            const captionTarget = findFigureCaptionTarget(figure);
            const fallbackTitle = visualFallbackTitle(figure, '图');
            if (captionTarget) {
                applyReportVisualNumber(captionTarget, '图', index + 1, fallbackTitle);
                return;
            }
            figure.parentElement?.insertBefore(insertedReportCaption('图', index + 1, fallbackTitle), figure);
        });

        const tables = Array.from(root.querySelectorAll<HTMLTableElement>('table'))
            .filter(table => !table.closest('.report-auto-caption'))
            .filter(isReportVisualVisible);
        tables.forEach((table, index) => {
            const captionTarget = findTableCaptionTarget(table);
            const fallbackTitle = tableFallbackTitle(table);
            if (captionTarget) {
                applyReportVisualNumber(captionTarget, '表', index + 1, fallbackTitle);
                return;
            }
            const wrapper = table.closest<HTMLElement>('.policy-table-wrap, .talent-rank-table-wrap, .urgent-talent-table-wrap, .school-major-data-table-wrap, .export-table-block') || table;
            wrapper.parentElement?.insertBefore(insertedReportCaption('表', index + 1, fallbackTitle), wrapper);
        });
    } finally {
        reportVisualNumberingRunning = false;
        if (reportVisualNumberingObserver && mainRef.value) {
            reportVisualNumberingObserver.observe(mainRef.value, {
                childList: true,
                subtree: true,
                characterData: true,
            });
        }
    }
}

function scheduleReportVisualNumbering(): void {
    if (reportVisualNumberingFrame !== null) return;
    reportVisualNumberingFrame = window.requestAnimationFrame(() => {
        reportVisualNumberingFrame = null;
        renumberReportVisuals();
    });
}

function setupReportVisualNumberingObserver(): void {
    if (!mainRef.value) return;
    reportVisualNumberingObserver?.disconnect();
    reportVisualNumberingObserver = new MutationObserver(() => {
        if (!reportVisualNumberingRunning) scheduleReportVisualNumbering();
    });
    reportVisualNumberingObserver.observe(mainRef.value, {
        childList: true,
        subtree: true,
        characterData: true,
    });
    scheduleReportVisualNumbering();
}

async function hydrateRouteReportTaskFromBackend(): Promise<void> {
    const taskId = routeTaskId.value;
    if (!taskId) return;
    try {
        let task: ReportTask | null = null;
        try {
            const bundled = await hydrateReportTaskSnapshotBundle(taskId);
            task = bundled.task;
        } catch (bundleError) {
            console.warn('[talent-report] fast snapshot bootstrap unavailable, reading task metadata', bundleError);
            task = await refreshReportTaskFromBackend(taskId);
        }
        if (task?.selection) {
            hydratedBackendReportTask.value = task;
            const nextQuery: Record<string, string> = {};
            Object.entries(route.query || {}).forEach(([key, value]) => {
                const text = Array.isArray(value) ? String(value[0] || '').trim() : String(value || '').trim();
                if (text) nextQuery[key] = text;
            });
            Object.entries(task.selection).forEach(([key, value]) => {
                const text = String(value || '').trim();
                if (text && !nextQuery[key]) nextQuery[key] = text;
            });
            if (task.id && !nextQuery.task_id) nextQuery.task_id = task.id;
            const changed = Object.entries(nextQuery).some(([key, value]) => queryStringValue(key) !== value);
            if (changed) {
                await router.replace({ path: route.path, query: nextQuery });
            }
            window.localStorage.setItem(REPORT_SELECTION_STORAGE_KEY, JSON.stringify({
                ...task.selection,
                regionArea: task.selection.region_area || task.selection.region || '',
                province: task.selection.province || '',
                city: task.selection.city || '',
                district: task.selection.district || '',
                positionL3Ids: String(task.selection.position_l3_ids || task.selection.position_ids || '')
                    .split(',')
                    .map(item => Number(item.trim()))
                    .filter(item => Number.isFinite(item) && item > 0),
                positionLabel: task.selection.position_titles || '',
                gradeLabel: task.selection.grade_label || ''
            }));
        }
    } catch (error) {
        console.warn('[talent-report] failed to hydrate backend report task', error);
    }
}

onMounted(() => {
    mainRef.value?.addEventListener('scroll', updateActiveSection, { passive: true });
    document.addEventListener('mousedown', handleRegionalDownloadOutsideClick);
    document.addEventListener('visibilitychange', handleReportVisibilityChange);
    updateActiveSection();
    nextTick(renderRegionalBackgroundMap);
    nextTick(renderRegionalIndustryMapInline);
    nextTick(renderTalentDemandMapInline);
    nextTick(renderSchoolMajorMapInline);
    nextTick(renderProvinceSchoolDistributionMapInline);
    nextTick(renderStackedDistributionCharts);
    nextTick(setupReportVisualNumberingObserver);
    window.addEventListener('resize', resizeStackedDistributionCharts);
    loadSurveyPurpose();
    if (selectedProvince.value) void loadCityOptions();
    if (selectedProvince.value && selectedCity.value) void loadDistrictOptions();
    loadProvinceOptions();
    if (!isReportTaskView.value) {
        loadPolicyStoreFromJson();
        loadClawPositions();
        loadSelectedPositionProfiles();
        loadSampleDataModules();
        loadTalentDemandRank();
        loadJobGroupProvinceRank();
        loadRegionalAllJobRank();
        loadRegionalJobDemandScope();
        loadEducationDistribution();
        loadExperienceDistribution();
        loadExperienceDistributionRows();
        loadKeyEnterpriseRecruitment();
        loadSalaryDistribution();
        loadSalaryStackedDistribution();
        loadSalaryTier();
        loadSchoolMajorMap();
        loadProvinceSchoolDistribution();
        loadAllDifyContent();
        void loadProvincialSectionAnalyses();
        void loadConclusionAnalyses();
    }
    void hydrateRouteReportTaskFromBackend().finally(() => {
        nextTick(() => scheduleReportStreamStart());
    });
});

watch(
    reportSections,
    () => {
        nextTick(renderRegionalBackgroundMap);
        nextTick(renderRegionalIndustryMapInline);
        nextTick(renderTalentDemandMapInline);
        nextTick(renderSchoolMajorMapInline);
        nextTick(renderProvinceSchoolDistributionMapInline);
        nextTick(renderStackedDistributionCharts);
    },
    { flush: 'post' }
);

watch(
    [educationStackedRows, experienceStackedRows, salaryStackedRows],
    () => nextTick(renderStackedDistributionCharts),
    { flush: 'post' }
);

watch(
    () => route.fullPath,
    () => {
        syncSchoolMajorSelectionFromReport();
        selectedProvince.value = reportSelection.value.province;
        selectedCity.value = reportSelection.value.city;
        selectedDistrict.value = reportSelection.value.district;
        selectedSalaryProvince.value = reportSelection.value.province;
        if (!isReportTaskView.value) {
            loadSampleDistribution();
            loadIndustryScaleApiContent();
            loadNationalDemandAnalysis();
            loadTalentDemandMap();
            loadProvinceApplicationScenarios();
            loadSelectedPositionProfiles();
            loadTalentDemandRank();
            loadJobGroupProvinceRank();
            loadRegionalAllJobRank();
            loadRegionalJobDemandScope();
            loadEducationDistribution();
            loadExperienceDistribution();
            loadExperienceDistributionRows();
            loadSalaryDistribution();
            loadSalaryStackedDistribution();
            loadSchoolMajorMap();
            loadProvinceSchoolDistribution();
            loadRegionalIndustryCityGeo();
            resetProvincialSectionAnalyses();
            resetConclusionAnalyses();
            void loadProvincialSectionAnalyses();
            void loadConclusionAnalyses();
        }
        nextTick(renderProvinceSchoolDistributionMapInline);
        nextTick(() => {
            if (shouldBypassReportStream.value) {
                scheduleReportStreamStart();
                return;
            }
            skipReportStream();
        });
    }
);

watch(selectedSchoolLevel, () => {
    selectedSchoolMajorId.value = reportSelection.value.majorId || 0;
    nationalMajorMatchAnalysis.value = null;
    nationalMajorMatchAnalysisError.value = '';
    loadSchoolMajorMap();
    loadProvinceSchoolDistribution();
});

watch(regionalMajorAnalysisProvinceOptions, options => {
    if (!options.length) return;
    if (!selectedRegionalMajorAnalysisProvince.value || !options.includes(selectedRegionalMajorAnalysisProvince.value)) {
        selectedRegionalMajorAnalysisProvince.value = options[0];
    }
});

watch([selectedRegionalMajorAnalysisProvince, regionalMajorTalentRankData, regionalIndustryMapData], () => {
    nationalMajorMatchAnalysis.value = null;
    nationalMajorMatchAnalysisError.value = '';
});

watch(selectedSchoolMajorOption, () => {
    nationalMajorMatchAnalysis.value = null;
    nationalMajorMatchAnalysisError.value = '';
    loadProvinceSchoolDistribution();
});

onBeforeUnmount(() => {
    talentRankAbortController?.abort();
    mainRef.value?.removeEventListener('scroll', updateActiveSection);
    window.removeEventListener('resize', resizeStackedDistributionCharts);
    document.removeEventListener('mousedown', handleRegionalDownloadOutsideClick);
    document.removeEventListener('visibilitychange', handleReportVisibilityChange);
    reportVisualNumberingObserver?.disconnect();
    if (reportVisualNumberingFrame !== null) {
        window.cancelAnimationFrame(reportVisualNumberingFrame);
        reportVisualNumberingFrame = null;
    }
    clearReportStreamTimer();
    clearReportStreamBootingTimer();
    clearReportStreamVisualRefresh();
    stopLiveReport({ reset: true });
    reportStreamObserver?.disconnect();
    workflowSource?.close();
    educationStackedChart?.dispose();
    experienceStackedChart?.dispose();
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
    grid-template-rows: minmax(0, 1fr);
    height: 100vh;
    overflow: hidden;
    background: #ffffff;
    color: #0f1826;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", "PingFang SC", Arial, sans-serif;
}

.report-sidebar {
    position: relative;
    grid-column: 1;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    height: 100%;
    overflow: hidden;
    padding-top: 16px;
    border-right: 1px solid #dfe6ee;
    background: #e9eef4;
}

.sidebar-generation-progress {
    flex: 0 0 auto;
    margin: 0 18px 2px;
}

.sidebar-generation-progress-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 7px;
    color: #415166;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.4;
}

.sidebar-generation-progress-head strong {
    color: #0f69ff;
    font-size: 14px;
    font-weight: 900;
}

.sidebar-generation-progress-track {
    height: 7px;
    overflow: hidden;
    border-radius: 999px;
    background: rgba(164, 177, 194, 0.42);
    box-shadow: inset 0 1px 2px rgba(49, 65, 85, 0.12);
}

.sidebar-generation-progress-track span {
    display: block;
    width: 0;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, #5133ff 0%, #29b4ed 52%, #72e6c1 100%);
    box-shadow: 0 0 10px rgba(41, 180, 237, 0.28);
    transition: width 260ms ease-out;
}

.completion {
    flex: 0 0 auto;
    padding: 18px 12px 18px;
    text-align: center;
}

.completion-ring {
    position: relative;
    width: 58px;
    height: 58px;
    margin: 0 auto 8px;
}

.completion-ring::after {
    content: "";
    position: absolute;
    inset: 8px;
    border-radius: 999px;
    background: radial-gradient(circle, rgba(50, 200, 221, 0.2), rgba(50, 200, 221, 0) 68%);
    opacity: 0;
    transform: scale(0.82);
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
    transition: opacity 180ms ease;
}

.completion.is-generating .completion-ring {
    animation: completion-breathe 1.45s ease-in-out infinite;
}

.completion.is-generating .completion-ring::after {
    animation: completion-core-pulse 1.45s ease-in-out infinite;
}

.completion.is-generating .completion-ring svg {
    animation: completion-orbit 1.2s linear infinite;
}

.completion.is-generating .completion-ring circle {
    fill: #eef8ff;
    stroke: #3d8bff;
    stroke-linecap: round;
    stroke-dasharray: 118 52;
}

.completion.is-generating .completion-ring path {
    opacity: 0;
}

.completion.is-complete .completion-ring svg {
    animation: completion-pop 260ms ease both;
}

.completion-text {
    color: #172033;
    font-size: 14px;
    font-weight: 700;
    line-height: 1.4;
}

.completion.is-generating .completion-text {
    color: #1f4f86;
}

@keyframes completion-orbit {
    to {
        transform: rotate(360deg);
    }
}

@keyframes completion-breathe {
    0%,
    100% {
        filter: drop-shadow(0 0 0 rgba(61, 139, 255, 0));
        transform: scale(1);
    }
    50% {
        filter: drop-shadow(0 6px 12px rgba(61, 139, 255, 0.2));
        transform: scale(1.045);
    }
}

@keyframes completion-core-pulse {
    0%,
    100% {
        opacity: 0.22;
        transform: scale(0.78);
    }
    50% {
        opacity: 0.68;
        transform: scale(1.08);
    }
}

@keyframes completion-pop {
    0% {
        transform: scale(0.94);
    }
    70% {
        transform: scale(1.05);
    }
    100% {
        transform: scale(1);
    }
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

.catalog-panel {
    position: relative;
    flex: 1 1 auto;
    display: flex;
    flex-direction: column;
    min-height: 0;
    overflow: hidden;
    margin: 0 12px;
    padding-bottom: 54px;
}

.catalog-nav {
    flex: 1 1 auto;
    min-height: 0;
    padding: 0 10px 72px 0;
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

.catalog-stream-enter-active {
    transition:
        opacity var(--report-stream-playback-duration, 90ms) ease-out,
        transform var(--report-stream-playback-duration, 90ms) ease-out;
}

.catalog-stream-enter-from {
    opacity: 0;
    transform: translateY(5px);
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
    fill: transparent;
    stroke: #a9b7c8;
    stroke-width: 1.8;
}

.catalog-status path {
    opacity: 0;
}

.catalog-status.done circle {
    fill: #0f69ff;
    stroke: #0f69ff;
}

.catalog-status path {
    fill: none;
    stroke: #ffffff;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-width: 2;
}

.catalog-status.done path {
    opacity: 1;
}

.catalog-download-dock {
    position: absolute;
    right: 0;
    bottom: 0;
    left: 0;
    z-index: 5;
    flex: 0 0 auto;
    padding: 10px 0 0;
    background: linear-gradient(180deg, rgba(233, 238, 244, 0) 0%, #e9eef4 30%, #e9eef4 100%);
}

.catalog-download-dock::before {
    content: "";
    bottom: 0;
    display: block;
    height: 1px;
}

.download-button {
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    height: 36px;
    margin: 0;
    border: 0;
    background: linear-gradient(90deg, #5133ff 0%, #29b4ed 48%, #86efba 100%);
    color: #ffffff;
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
}

.download-button + .download-button {
    margin-top: 7px;
}

.download-button:disabled {
    cursor: wait;
    opacity: 0.72;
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
    position: relative;
    grid-column: 2;
    min-width: 0;
    height: 100vh;
    overflow-y: auto;
    background:
        radial-gradient(circle at 42% 12%, rgba(255, 226, 226, 0.5), transparent 12%),
        linear-gradient(90deg, #f7fdff 0%, #ffffff 34%, #ffffff 67%, #f3fdff 100%);
    scroll-behavior: smooth;
}

.report-stream-curtain {
    position: fixed;
    top: 66px;
    right: 0;
    bottom: 0;
    left: 450px;
    z-index: 19;
    background: #ffffff;
    pointer-events: none;
}

.report-topbar {
    position: fixed;
    top: 0;
    left: 450px;
    z-index: 20;
    width: calc(100% - 450px);
    height: 66px;
    display: grid;
    place-items: center;
    border-top: 4px solid #2d3e2a;
    background: rgba(255, 255, 255, 0.96);
    box-shadow: 0 1px 10px rgba(33, 53, 80, 0.08);
}

.report-topbar h1 {
    margin: 0;
    max-width: calc(100% - 520px);
    overflow: hidden;
    color: #000000;
    font-size: 20px;
    font-weight: 900;
    line-height: 1.4;
    letter-spacing: 0;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.report-stream-status {
    position: absolute;
    right: 28px;
    z-index: 1;
    display: inline-flex;
    align-items: center;
    max-width: min(420px, 34vw);
    min-height: 34px;
    gap: 8px;
    padding: 5px 6px 5px 12px;
    border: 1px solid #dbe6f0;
    border-radius: 999px;
    background: rgba(247, 252, 255, 0.96);
    color: #31516f;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.35;
    box-shadow: 0 6px 18px rgba(42, 75, 104, 0.08);
}

@media (max-width: 1120px) {
    .report-topbar {
        height: 86px;
        grid-template-rows: 1fr auto;
        padding: 8px 18px 7px;
    }

    .report-topbar h1 {
        max-width: 100%;
        font-size: 18px;
    }

    .report-stream-status {
        position: static;
        max-width: min(100%, 520px);
    }

    .report-stream-curtain {
        top: 86px;
    }

    .report-article {
        padding-top: 96px;
    }
}

.report-stream-status.done {
    color: #246255;
    background: rgba(244, 253, 249, 0.96);
}

.report-stream-status-dot {
    flex: 0 0 auto;
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: #24bb9c;
    box-shadow: 0 0 0 5px rgba(36, 187, 156, 0.14);
    animation: report-stream-pulse 1.6s ease-in-out infinite;
}

.report-stream-status.done .report-stream-status-dot {
    animation: none;
}

.report-stream-skip {
    flex: 0 0 auto;
    min-height: 24px;
    padding: 0 10px;
    border: 1px solid #cddce8;
    border-radius: 999px;
    background: #ffffff;
    color: #143653;
    font-size: 12px;
    font-weight: 800;
    cursor: pointer;
}

.report-stream-skip:hover {
    border-color: #8ebbd7;
    background: #f2f9fd;
}

.report-article {
    width: min(1180px, calc(100% - 120px));
    margin: 0 auto;
    padding: 72px 0 72px;
}

.report-article.live-report-active .report-section {
    animation: live-report-content-enter 220ms ease both;
}

.live-report-tail {
    box-sizing: border-box;
    width: min(1180px, calc(100% - 120px));
    min-height: 48px;
    margin: -48px auto 72px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    border-top: 1px solid #dfe8f0;
    color: #60758a;
    font-size: 13px;
    font-weight: 700;
}

.live-report-tail-dot {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: #24bb9c;
    box-shadow: 0 0 0 5px rgba(36, 187, 156, 0.12);
    animation: report-stream-pulse 1.6s ease-in-out infinite;
}

@keyframes live-report-content-enter {
    from {
        opacity: 0;
        transform: translateY(8px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.report-article.report-stream-booting {
    opacity: 0;
    pointer-events: none;
}

.report-article.report-streaming .report-stream-item {
    transition:
        opacity 220ms ease,
        transform 260ms ease,
        filter 260ms ease;
}

.report-article.report-streaming .report-stream-item.is-pending {
    display: none !important;
    opacity: 0;
    transform: translateY(8px);
    filter: blur(1px);
}

.report-article.report-streaming .report-stream-item.is-visible,
.report-article.report-stream-complete .report-stream-item {
    animation: report-stream-enter var(--report-stream-playback-duration, 90ms) ease both;
    opacity: 1;
    transform: translateY(0);
    filter: none;
}

.report-article.report-streaming tr.report-stream-row.is-pending {
    display: none !important;
    opacity: 0;
    transform: translateY(4px);
}

@keyframes report-stream-enter {
    from {
        opacity: 0;
        transform: translateY(6px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

@keyframes report-stream-pulse {
    0%,
    100% {
        box-shadow: 0 0 0 4px rgba(36, 187, 156, 0.12);
        transform: scale(1);
    }
    50% {
        box-shadow: 0 0 0 7px rgba(36, 187, 156, 0.04);
        transform: scale(1.08);
    }
}

@media (prefers-reduced-motion: reduce) {
    .report-stream-status-dot,
    .report-article.report-streaming .report-stream-item,
    .report-article.live-report-active .report-section,
    .live-report-tail-dot {
        animation: none !important;
        transition: none !important;
    }
}

:global(body.exporting-report .report-stream-status) {
    display: none !important;
}

:global(body.exporting-report .report-stream-item.is-visible),
:global(body.exporting-report .report-article.report-stream-complete .report-stream-item) {
    display: revert !important;
    opacity: 1 !important;
    transform: none !important;
    filter: none !important;
    animation: none !important;
    transition: none !important;
}

:global(body.exporting-report tr.report-stream-item.is-visible),
:global(body.exporting-report .report-article.report-stream-complete tr.report-stream-item) {
    display: table-row !important;
}

:global(body.exporting-report .report-stream-item.is-pending) {
    display: none !important;
}

:global(body.exporting-report tr.report-stream-item.is-pending) {
    display: none !important;
}

:global(body.exporting-report .report-article) {
    opacity: 1 !important;
    pointer-events: auto !important;
}

:global(body.exporting-report .report-stream-curtain) {
    display: none !important;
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

.industry-scale-figure {
    width: min(720px, 92%);
    margin: 18px auto 22px;
    padding: 10px 18px 16px;
    border: 0;
    background: #ffffff;
    page-break-inside: avoid;
    break-inside: avoid;
}

.industry-scale-figure-head {
    display: grid;
    gap: 3px;
    margin: 0 0 10px;
    text-align: center;
}

.industry-scale-figure-head h4 {
    margin: 0;
    color: #0f2747;
    font-size: 15px;
    font-weight: 900;
    line-height: 1.4;
}

.industry-scale-figure-head p {
    margin: 0;
    color: #475569;
    font-size: 11px;
    font-weight: 700;
    line-height: 1.5;
    text-indent: 0;
}

.industry-scale-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.05fr) minmax(0, 1.15fr);
    gap: 14px;
}

.industry-scale-panel {
    margin: 0;
    padding: 0;
    border: 0;
    background: #ffffff;
}

.industry-scale-panel figcaption {
    margin: 0 0 12px;
    color: #111827;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.4;
    text-align: center;
}

.industry-scale-panel--metrics {
    grid-column: 1 / -1;
}

.industry-scale-trend-chart {
    position: relative;
    display: grid;
    grid-template-columns: 54px minmax(0, 1fr);
    height: 292px;
    padding: 8px 18px 24px 6px;
}

.industry-scale-axis-title {
    position: absolute;
    left: -16px;
    top: 130px;
    color: #334155;
    font-size: 11px;
    font-weight: 800;
    line-height: 1;
    transform: rotate(-90deg);
    transform-origin: center;
}

.industry-scale-trend-y-axis {
    display: grid;
    grid-template-rows: repeat(6, 1fr);
    align-items: start;
    height: 230px;
    padding: 0 8px 0 0;
    color: #6b7280;
    font-size: 11px;
    font-weight: 700;
    text-align: right;
}

.industry-scale-trend-bars {
    display: grid;
    grid-template-columns: repeat(5, minmax(42px, 1fr));
    align-items: end;
    gap: 30px;
    height: 230px;
    padding: 0 22px;
    border-left: 1px solid #475569;
    border-bottom: 1px solid #475569;
    background:
        linear-gradient(to top, rgba(226, 232, 240, 0.72) 1px, transparent 1px) 0 0 / 100% 20%,
        #ffffff;
}

.industry-scale-trend-item {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-end;
    height: 100%;
    min-width: 0;
    padding-top: 24px;
}

.industry-scale-trend-value {
    position: absolute;
    left: 50%;
    bottom: calc(var(--bar-height, 0%) + 6px);
    transform: translateX(-50%);
    color: #374151;
    font-size: 11px;
    font-weight: 900;
    line-height: 1.25;
    text-align: center;
    font-variant-numeric: tabular-nums;
}

.industry-scale-trend-bar {
    display: block;
    width: min(34px, 70%);
    background: linear-gradient(180deg, #d84635 0%, #b91f16 100%);
}

.industry-scale-trend-item strong {
    position: absolute;
    left: 50%;
    bottom: -22px;
    transform: translateX(-50%);
    color: #0f172a;
    font-size: 11px;
    font-weight: 900;
}

.operator-region-bars {
    display: grid;
    gap: 10px;
    padding: 10px 0 0;
}

.operator-region-row {
    display: grid;
    grid-template-columns: 46px minmax(0, 1fr) 64px;
    align-items: center;
    gap: 10px;
    min-height: 24px;
}

.operator-region-name,
.operator-region-row strong {
    color: #0f172a;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.2;
}

.operator-region-row strong {
    text-align: right;
    font-variant-numeric: tabular-nums;
}

.operator-region-track {
    display: block;
    height: 16px;
    border: 1px solid #cbd5e1;
    background: #ffffff;
}

.operator-region-bar {
    display: block;
    height: 100%;
    background: #0f766e;
}

.aviation-metric-cards {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 10px;
}

.aviation-metric-card {
    display: grid;
    gap: 4px;
    min-height: 84px;
    align-content: center;
    padding: 12px 10px;
    border: 1px solid #94a3b8;
    background: #ffffff;
    text-align: center;
}

.aviation-metric-card strong {
    color: #0f2747;
    font-size: 19px;
    font-weight: 900;
    line-height: 1.25;
}

.aviation-metric-card span {
    color: #334155;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.35;
}

.sample-province-chart {
    margin: 20px 0 24px;
    padding: 0;
    border-top: 0;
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

.enterprise-chain-chart {
    position: relative;
    margin: 14px 0 4px;
    padding: 18px 18px 24px 42px;
    border: 1px solid #d6dee8;
    background: #ffffff;
}

.enterprise-chain-yaxis {
    position: absolute;
    top: 16px;
    left: 14px;
    color: #1f2937;
    font-size: 13px;
    font-weight: 800;
}

.enterprise-chain-plot {
    position: relative;
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: minmax(96px, 1fr);
    align-items: end;
    gap: 28px;
    height: 210px;
    padding: 0 16px;
    border-left: 1px solid #6b7280;
    border-bottom: 1px solid #6b7280;
    background:
        linear-gradient(to top, rgba(148, 163, 184, 0.25) 1px, transparent 1px) 0 0 / 100% 25%,
        #ffffff;
}

.enterprise-chain-column {
    position: relative;
    display: grid;
    grid-template-rows: 28px 1fr 28px;
    align-items: end;
    justify-items: center;
    height: 100%;
    min-width: 0;
}

.enterprise-chain-value {
    align-self: start;
    color: #111827;
    font-size: 13px;
    font-weight: 900;
    line-height: 1.2;
    font-variant-numeric: tabular-nums;
}

.enterprise-chain-bar-wrap {
    display: flex;
    align-items: flex-end;
    justify-content: center;
    width: 100%;
    height: 100%;
}

.enterprise-chain-bar {
    display: block;
    width: min(58px, 64%);
    background: #0f4c81;
}

.enterprise-chain-label {
    align-self: end;
    max-width: 100%;
    color: #1f2937;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.25;
    text-align: center;
    white-space: nowrap;
}

.enterprise-chain-xaxis {
    position: absolute;
    right: 16px;
    bottom: 5px;
    color: #1f2937;
    font-size: 13px;
    font-weight: 800;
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
    border-top: 0;
    border-bottom: 1px solid #c9d4df;
    background: transparent;
}

.sample-enterprise-type-chart {
    border-top: 0;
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

.salary-tier-table-wrap,
.salary-tier-chart-wrap {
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

.salary-tier-chart-wrap {
    border: 1px solid #d6e2f0;
    background: #f8fbff;
}

.salary-tier-chart-wrap .salary-tier-caption {
    margin: 0;
    padding: 8px 12px;
    border-bottom: 1px solid #d6e2f0;
    background: #ffffff;
}

.salary-tier-chart-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 10px 18px;
    padding: 8px 12px;
    border-bottom: 1px solid #d6e2f0;
    color: #41566b;
    font-size: 12px;
    font-weight: 800;
}

.salary-tier-chart-legend span {
    display: inline-flex;
    align-items: center;
    gap: 5px;
}

.salary-tier-dot {
    width: 10px;
    height: 10px;
    border-radius: 2px;
}

.salary-tier-dot--entry {
    background: #a8b2bf;
}

.salary-tier-dot--mid {
    background: #8fc6dc;
}

.salary-tier-dot--senior {
    background: #2f6f9f;
}

.salary-tier-chart {
    display: grid;
}

.salary-tier-chart-row {
    display: grid;
    grid-template-columns: minmax(130px, 18%) minmax(0, 1fr);
    gap: 0 12px;
    padding: 8px 12px;
    border-bottom: 1px solid #d6e2f0;
    background: #ffffff;
}

.salary-tier-chart-row:nth-child(even) {
    background: #f4f8fd;
}

.salary-tier-chart-row:last-child {
    border-bottom: 0;
}

.salary-tier-chart-title {
    display: grid;
    align-content: center;
    gap: 3px;
    min-width: 0;
    color: #1e3a5f;
}

.salary-tier-chart-title strong {
    overflow: hidden;
    font-size: 13px;
    font-weight: 900;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.salary-tier-chart-title span {
    color: #64748b;
    font-size: 11px;
    font-weight: 700;
}

.salary-tier-bars {
    display: grid;
    gap: 4px;
    min-width: 0;
}

.salary-tier-bar-line {
    display: grid;
    grid-template-columns: 40px minmax(0, 1fr);
    align-items: center;
    gap: 8px;
    min-height: 18px;
}

.salary-tier-stage {
    color: #52667f;
    font-size: 11px;
    font-weight: 800;
    text-align: right;
}

.salary-tier-bar-track {
    position: relative;
    height: 16px;
    overflow: hidden;
    background: #e8eef6;
}

.salary-tier-bar {
    position: absolute;
    inset: 0 auto 0 0;
    min-width: 0;
}

.salary-tier-bar-line--entry .salary-tier-bar {
    background: #a8b2bf;
}

.salary-tier-bar-line--mid .salary-tier-bar {
    background: #8fc6dc;
}

.salary-tier-bar-line--senior .salary-tier-bar {
    background: #2f6f9f;
}

.salary-tier-bar.is-empty {
    width: 100% !important;
    background: repeating-linear-gradient(
        135deg,
        #f1f5f9 0,
        #f1f5f9 8px,
        #dbe4ef 8px,
        #dbe4ef 16px
    );
}

.salary-tier-bar-track em {
    position: absolute;
    inset: 0 6px 0 auto;
    display: inline-flex;
    align-items: center;
    color: #102a43;
    font-size: 11px;
    font-style: normal;
    font-weight: 900;
    line-height: 16px;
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

.chart-explain-text,
.chart-empty-text {
    margin: 8px 0 12px;
    color: #334155;
    font-size: 14px;
    font-weight: 600;
    line-height: 1.75;
    text-align: justify;
}

.chart-empty-text {
    color: #64748b;
}

.report-article .chart-explain-text {
    margin: 0 0 14px;
    color: #07101e;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif;
    font-size: 16px !important;
    font-weight: 700;
    line-height: 2;
    text-align: justify;
    text-indent: 2em;
    letter-spacing: 0;
}

.report-article .chart-explain-text.stacked-distribution-analysis {
    margin: 14px 0 10px;
}

.sample-type-pie-layout {
    display: grid;
    grid-template-columns: 220px minmax(320px, 1fr);
    align-items: center;
    gap: 24px;
    padding: 18px 0 4px;
}

.salary-pie-layout {
    margin-top: 18px;
    padding-top: 18px;
    border-top: 1px solid #d7e0ea;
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
    color: #07101e;
    font-size: 16px;
    font-weight: 700;
    line-height: 2;
    letter-spacing: 0;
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

.dify-content :deep(.dify-paragraph),
.dify-content :deep(p:not([class])),
.dify-content .dify-paragraph,
.dify-content p:not([class]) {
    margin: 0 0 13px;
    color: #07101e;
    font-size: 16px;
    font-weight: 700;
    line-height: 2;
    text-align: justify;
    text-indent: 2em;
    letter-spacing: 0;
}

.dify-content :deep(.dify-image) {
    display: block;
    margin: 14px auto 18px;
    max-width: min(680px, 100%);
    width: auto;
    max-height: 520px;
    height: auto;
    object-fit: contain;
    border-radius: 6px;
    border: 1px solid #e2e8f0;
    background: #f8fafc;
}

.dify-content .dify-list {
    margin: 6px 0 14px;
    padding-left: 1.6em;
    list-style: disc;
}

.dify-content :deep(.dify-list-item),
.dify-content :deep(li:not([class])),
.dify-content .dify-list-item,
.dify-content li:not([class]) {
    margin: 4px 0;
    color: #07101e;
    font-size: 16px;
    font-weight: 700;
    line-height: 2;
    text-align: justify;
    letter-spacing: 0;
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
    padding: 0;
    border: 0;
    border-radius: 0;
    background: transparent;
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
    padding-top: 0;
    border-top: 0;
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

.report-auto-caption {
    margin: 14px 0 10px;
    color: #000000;
    font-size: 16px;
    font-weight: 900;
    line-height: 1.45;
    text-align: center;
}

.report-auto-caption--table {
    margin-top: 18px;
}

:global(.pdf-mvp-export-host) {
    position: absolute;
    top: 0;
    left: -20000px;
    z-index: -1;
    width: 1240px;
    min-height: 100vh;
    overflow: visible;
    background: #ffffff;
    pointer-events: none;
}

.report-cache-hydrating-text {
    position: absolute;
    top: 26px;
    right: 32px;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: #246255;
    font-size: 13px;
    font-weight: 800;
}

.report-cache-hydrating-text::before {
    content: "";
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: #24bb9c;
    box-shadow: 0 0 0 5px rgba(36, 187, 156, 0.14);
    animation: report-stream-pulse 1.6s ease-in-out infinite;
}

.report-snapshot-error {
    position: sticky;
    top: 72px;
    z-index: 18;
    display: flex;
    align-items: flex-start;
    gap: 12px;
    margin: 16px 28px 0;
    padding: 12px 16px;
    border: 1px solid #f0b86e;
    border-left: 4px solid #d97706;
    background: #fff8eb;
    color: #7c3f00;
    font-size: 13px;
    line-height: 1.6;
}

.report-snapshot-error strong {
    flex: 0 0 auto;
    color: #8f3f00;
}

:global(.pdf-mvp-export-host .report-article) {
    display: block !important;
    width: 1180px !important;
    max-width: none !important;
    min-height: 1px !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
    background: #ffffff !important;
    opacity: 1 !important;
    pointer-events: auto !important;
}

:global(.pdf-mvp-export-host .export-print-table-host) {
    display: block !important;
}

:global(.pdf-mvp-export-host .export-table-block) {
    margin: 8px 0 18px;
}

:global(.pdf-mvp-export-host .export-table-title) {
    margin: 0 0 6px;
    color: #1e3a8a;
    font-size: 14px;
    font-weight: 800;
}

:global(.pdf-mvp-export-host .export-table-meta) {
    margin: 0 0 8px;
    color: #475569;
    font-size: 12px;
    line-height: 1.6;
}

:global(.pdf-mvp-export-host .export-table) {
    width: 100%;
    border-collapse: collapse;
    color: #1f2937;
    font-size: 12px;
    line-height: 1.55;
}

:global(.pdf-mvp-export-host .export-table th),
:global(.pdf-mvp-export-host .export-table td) {
    padding: 6px 8px;
    border: 1px solid rgba(100, 116, 139, 0.55);
    color: #1f2937;
    text-align: left;
    vertical-align: top;
}

:global(.pdf-mvp-export-host .export-table thead th) {
    background: rgba(99, 102, 241, 0.12);
    color: #1e3a8a;
    font-weight: 800;
}

:global(.pdf-mvp-export-host .export-table tbody tr:nth-child(even) td) {
    background: rgba(241, 245, 249, 0.6);
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix) {
    table-layout: fixed;
    font-size: 9.8px;
    line-height: 1.25;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix th),
:global(.pdf-mvp-export-host .export-table--regional-type-matrix td) {
    padding: 3px 4px;
    text-align: center;
    vertical-align: middle;
    word-break: normal;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-col-rank) {
    width: 28px;
    text-align: center;
    white-space: nowrap;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-col-region) {
    width: 54px;
    text-align: left;
    white-space: normal;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-col-count),
:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-col-percent) {
    width: 48px;
    white-space: nowrap;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-type-head) {
    width: 54px;
    height: 42px;
    padding: 4px 3px;
    text-align: center;
    vertical-align: middle;
    white-space: normal;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-type-head span) {
    display: block;
    overflow-wrap: normal;
    line-height: 1.15;
    letter-spacing: 0;
    text-orientation: mixed;
    word-break: keep-all;
    writing-mode: horizontal-tb;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-type-value) {
    width: 54px;
    padding: 3px 2px;
    white-space: nowrap;
}

:global(.pdf-mvp-export-host .export-table--regional-type-matrix .export-type-value span) {
    display: block;
    line-height: 1.25;
}

:global(.pdf-mvp-export-host .export-table-total-row td) {
    background: rgba(37, 99, 235, 0.09) !important;
    color: #1e3a8a;
    font-weight: 800;
}

:global(.pdf-mvp-export-host .export-province-type-grid) {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 12px;
}

:global(.pdf-mvp-export-host .export-province-type-block) {
    border: 1px solid rgba(100, 116, 139, 0.45);
    background: #ffffff;
    break-inside: avoid;
}

:global(.pdf-mvp-export-host .export-province-type-head) {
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

:global(.pdf-mvp-export-host .export-province-type-head strong) {
    font-size: 13px;
    font-weight: 900;
}

:global(.pdf-mvp-export-host .export-province-type-head span) {
    color: #334155;
    font-weight: 800;
    white-space: nowrap;
}

:global(.pdf-mvp-export-host .export-table--province-types) {
    border-collapse: collapse;
    font-size: 11px;
    line-height: 1.35;
}

:global(.pdf-mvp-export-host .export-table--province-types th),
:global(.pdf-mvp-export-host .export-table--province-types td) {
    padding: 4px 6px;
    border-color: rgba(148, 163, 184, 0.42);
}

:global(.pdf-mvp-export-host .export-empty-row) {
    color: #94a3b8;
    text-align: center !important;
    font-style: italic;
}

:global(.pdf-mvp-export-host .report-stream-item.is-pending) {
    display: none !important;
}

:global(.pdf-mvp-export-host .report-stream-item.is-visible),
:global(.pdf-mvp-export-host .report-article.report-stream-complete .report-stream-item) {
    display: revert !important;
    opacity: 1 !important;
    transform: none !important;
    filter: none !important;
    animation: none !important;
    transition: none !important;
}

:global(.pdf-mvp-export-host tr.report-stream-item.is-visible),
:global(.pdf-mvp-export-host .report-article.report-stream-complete tr.report-stream-item) {
    display: table-row !important;
}

.report-numbered-table-title,
.report-numbered-figure-title,
.report-auto-caption--figure,
.report-auto-caption--table {
    display: block !important;
    width: 100% !important;
    margin: 18px 0 12px !important;
    padding: 0 !important;
    border: 0 !important;
    background: transparent !important;
    color: #000000 !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 16px !important;
    font-weight: 900 !important;
    line-height: 1.45 !important;
    text-align: center !important;
    text-indent: 0 !important;
}

.talent-rank-head:has(.report-numbered-table-title) {
    display: block;
    margin: 18px 0 12px;
    text-align: center;
}

.talent-rank-head:has(.report-numbered-table-title) .talent-rank-kicker {
    display: none;
}

.policy-layout-block > h4,
.policy-layout-block > h5 {
    margin: 0 0 16px;
    color: #000000;
    font-size: 22px;
    font-weight: 900;
    line-height: 1.45;
}

.policy-table-intro {
    margin: 0 0 12px;
    color: #07101e;
    font-size: 15px;
    font-weight: 700;
    line-height: 1.8;
    text-align: justify;
    text-indent: 2em;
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

.policy-table-wrap {
    width: 100%;
    margin: 0 0 18px;
    overflow-x: auto;
}

.policy-data-table {
    width: 100%;
    min-width: 920px;
    border-collapse: collapse;
    table-layout: fixed;
    background: #ffffff;
}

.policy-data-table th,
.policy-data-table td {
    border: 1px solid #1e293b;
    padding: 10px 12px;
    color: #07101e;
    font-size: 14px;
    line-height: 1.65;
    text-align: center;
    vertical-align: middle;
    word-break: break-word;
    overflow-wrap: anywhere;
}

.policy-data-table th {
    background: #203d68;
    color: #ffffff;
    font-size: 14px;
    font-weight: 900;
    line-height: 1.45;
    text-align: center;
}

.policy-data-table th:nth-child(1),
.policy-data-table td:nth-child(1) {
    width: 13%;
    text-align: center;
}

.policy-data-table th:nth-child(2),
.policy-data-table td:nth-child(2) {
    width: 16%;
    text-align: center;
}

.policy-data-table th:nth-child(3),
.policy-data-table td:nth-child(3) {
    width: 27%;
    font-weight: 800;
    text-align: center;
}

.policy-data-table th:nth-child(4),
.policy-data-table td:nth-child(4) {
    width: 44%;
    vertical-align: middle;
}

.policy-data-table th:nth-child(4) {
    text-align: center;
}

.policy-data-table td:nth-child(4) {
    text-align: left;
}

.policy-focus-cell {
    white-space: normal;
    overflow-wrap: anywhere;
    text-align: left;
    vertical-align: middle;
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

.school-major-map-block .school-major-map-host {
    display: flex;
    justify-content: center;
    width: 100%;
    max-width: 1040px;
    min-height: 620px;
    margin: 8px auto 18px;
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
    display: block;
    width: min(100%, 1040px);
    min-height: 620px;
    margin: 0 auto;
}

.province-school-distribution-map-block {
    margin: 10px 0 18px;
}

.province-school-distribution-map-block .province-school-distribution-map-host {
    display: flex;
    justify-content: center;
    width: 100%;
    max-width: 1040px;
    min-height: 620px;
    margin: 8px auto 18px;
}

.province-school-distribution-empty {
    margin: 10px 0 0;
    padding: 14px 16px;
    color: #475569;
    background: #f8fafc;
    border: 1px solid #dbe5f1;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.7;
}

.province-school-distribution-map-host svg {
    display: block;
    width: min(100%, 1040px);
    min-height: 620px;
    margin: 0 auto;
}

.province-school-detail-table-block {
    width: 100%;
    margin: 18px 0 26px;
}

.province-school-detail-table-head {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 10px;
}

.province-school-detail-table-head h4 {
    margin: 0;
    color: #1f3f60;
    font-size: 18px;
    font-weight: 900;
    line-height: 1.5;
}

.province-school-detail-table-head p {
    max-width: 62%;
    margin: 0;
    color: #64748b;
    font-size: 12px;
    line-height: 1.6;
    text-align: right;
}

.province-school-detail-table-scroll {
    width: 100%;
    overflow-x: auto;
    border: 1px solid #cbd8e6;
    border-radius: 6px;
    background: #ffffff;
    scrollbar-gutter: stable;
    -webkit-overflow-scrolling: touch;
}

.province-school-detail-table-scroll:focus-visible {
    outline: 2px solid #2f77bd;
    outline-offset: 2px;
}

.province-school-detail-table {
    width: 2780px;
    min-width: 2780px;
    table-layout: fixed;
    border-collapse: collapse;
    color: #334155;
    font-size: 12px;
    line-height: 1.65;
}

.province-school-detail-col--school { width: 180px; }
.province-school-detail-col--city { width: 100px; }
.province-school-detail-col--college { width: 180px; }
.province-school-detail-col--date { width: 140px; }
.province-school-detail-col--objective { width: 340px; }
.province-school-detail-col--courses { width: 340px; }
.province-school-detail-col--training { width: 340px; }
.province-school-detail-col--cooperation { width: 360px; }
.province-school-detail-col--achievements { width: 460px; }
.province-school-detail-col--teachers { width: 340px; }

.province-school-detail-table th,
.province-school-detail-table td {
    padding: 11px 12px;
    border-right: 1px solid #d8e2ec;
    border-bottom: 1px solid #d8e2ec;
    vertical-align: top;
    text-align: left;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.province-school-detail-table tr > :last-child {
    border-right: 0;
}

.province-school-detail-table tbody tr:last-child > * {
    border-bottom: 0;
}

.province-school-detail-table thead th {
    position: sticky;
    top: 0;
    z-index: 2;
    padding: 12px;
    color: #ffffff;
    background: #255a91;
    border-right-color: rgba(255, 255, 255, 0.22);
    font-weight: 900;
    text-align: center;
    vertical-align: middle;
}

.province-school-detail-table tbody th {
    position: sticky;
    left: 0;
    z-index: 1;
    color: #1e3a56;
    background: #f4f8fc;
    font-weight: 800;
}

.province-school-detail-table tbody tr:nth-child(even) td {
    background: #f8fafc;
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

.regional-major-analysis-controls--single {
    grid-template-columns: minmax(240px, 420px);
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

.regional-section-placeholder {
    margin: 12px 0 0;
    color: #334155;
    font-size: 14px;
    font-weight: 600;
    line-height: 1.85;
}

.regional-industry-scale-block {
    margin: 8px 0 18px;
}

.industry-scale-source-text {
    margin: 4px 0 12px;
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.6;
    text-indent: 0;
}

.national-demand-analysis-text {
    margin: 8px 0 10px;
}

.national-demand-analysis-text--muted {
    color: #64748b;
    font-size: 14px;
    font-weight: 700;
    line-height: 1.8;
}

.national-demand-analysis-source {
    margin: 0 0 10px;
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.6;
    text-indent: 0;
}

.stacked-distribution-panel {
    margin-top: 14px;
    padding-top: 0;
    border-top: 0;
}

.stacked-distribution-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 6px;
}

.stacked-distribution-head strong {
    color: #0f172a;
    font-size: 15px;
    font-weight: 900;
}

.stacked-distribution-head span {
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
}

.stacked-distribution-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 5px 12px;
    margin-bottom: 8px;
    color: #475569;
    font-size: 12px;
    font-weight: 700;
}

.stacked-distribution-legend span {
    display: inline-flex;
    align-items: center;
    gap: 5px;
}

.stacked-distribution-legend i {
    width: 10px;
    height: 10px;
    border-radius: 2px;
}

.stacked-distribution-list {
    display: grid;
    gap: 8px;
}

.stacked-distribution-echart {
    width: 100%;
    min-height: 180px;
}

.stacked-distribution-row {
    position: relative;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(112px, 18%) minmax(0, 1fr);
    align-items: center;
    gap: 0 7px;
    min-height: 24px;
    line-height: 18px;
    padding: 3px 0;
}

.stacked-distribution-label {
    display: block;
    min-width: 0;
}

.stacked-distribution-label strong {
    display: block;
    color: #1e3a5f;
    font-size: 11px;
    font-weight: 800;
    line-height: 20px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.stacked-distribution-label span,
.stacked-distribution-row small {
    color: #64748b;
    font-size: 9px;
    font-weight: 700;
    line-height: 1.05;
}

.stacked-distribution-bar {
    display: flex;
    width: 100%;
    min-width: 0;
    height: 20px;
    overflow: visible;
    border-radius: 0;
    background: #eef2f7;
}

.stacked-distribution-bar.is-empty {
    border: 1px dashed #9aa7b6;
    border-radius: 0;
    background: repeating-linear-gradient(
        135deg,
        #f1f5f9 0,
        #f1f5f9 8px,
        #e2e8f0 8px,
        #e2e8f0 16px
    );
}

.stacked-distribution-segment {
    position: relative;
    display: grid;
    place-items: center;
    min-width: 0;
    height: 100%;
    box-sizing: border-box;
    overflow: hidden;
    padding: 0 2px;
    color: #ffffff;
    font-size: 8px;
    font-weight: 900;
    text-shadow: 0 1px 2px rgba(15, 23, 42, 0.32);
}

.stacked-distribution-segment::after {
    position: absolute;
    left: 50%;
    bottom: calc(100% + 6px);
    z-index: 12;
    max-width: 220px;
    padding: 5px 8px;
    border-radius: 4px;
    background: rgba(15, 35, 58, 0.96);
    box-shadow: 0 6px 16px rgba(15, 35, 58, 0.2);
    color: #ffffff;
    content: attr(data-tooltip);
    font-size: 11px;
    font-weight: 800;
    line-height: 1.25;
    opacity: 0;
    pointer-events: none;
    text-shadow: none;
    transform: translateX(-50%);
    white-space: nowrap;
}

.stacked-distribution-segment:hover::after,
.stacked-distribution-segment:focus-visible::after {
    opacity: 1;
}

.stacked-distribution-segment em {
    display: block;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    font-style: normal;
    white-space: nowrap;
}

.stacked-distribution-row small {
    display: none;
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
    .province-school-detail-table-head {
        align-items: flex-start;
        flex-direction: column;
        gap: 6px;
    }

    .province-school-detail-table-head p {
        max-width: 100%;
        text-align: left;
    }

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
    width: min(510px, calc(100vw - 24px));
    padding: 12px 14px;
    border: 1px solid #d7dee8;
    border-radius: 8px;
    background: #ffffff;
    color: #1e293b;
    font-size: 13px;
    font-weight: 600;
    line-height: 1.48;
    pointer-events: none;
    box-shadow: 0 10px 26px rgba(15, 23, 42, 0.14);
    transition: max-height 0.32s ease, box-shadow 0.28s ease;
}

:global(.regional-map-tooltip-title) {
    margin-bottom: 7px;
    color: #000000;
    font-size: 15px;
    font-weight: 900;
    line-height: 1.25;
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

:global(.regional-map-tooltip-subtitle) {
    margin: 8px 0 4px;
    color: #475569;
    font-size: 12px;
    font-weight: 900;
    line-height: 1.3;
}

:global(.regional-industry-tooltip-total) {
    margin-bottom: 9px;
    color: #334155;
    font-weight: 700;
    line-height: 1.45;
}

:global(.regional-industry-tooltip-total strong) {
    color: #0f172a;
    font-size: 15px;
    font-weight: 900;
}

:global(.regional-industry-tooltip-list) {
    display: grid;
    gap: 4px;
}

:global(.regional-industry-tooltip-row) {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 76px 66px;
    gap: 8px;
    align-items: center;
    min-height: 22px;
    color: #334155;
    font-size: 13px;
    line-height: 1.35;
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
    text-align: right;
}

:global(.regional-industry-tooltip-row em) {
    color: #71809a;
    font-style: normal;
    font-weight: 800;
    white-space: nowrap;
    text-align: right;
}

:global(.regional-industry-tooltip-empty) {
    color: #64748b;
    font-weight: 700;
    line-height: 1.45;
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

    .report-topbar {
        left: 390px;
        width: calc(100% - 390px);
    }

    .report-article {
        width: min(980px, calc(100% - 64px));
    }
}

@media (max-width: 640px) {
    .talent-report-page {
        display: flex;
        flex-direction: column;
        width: 100%;
        max-width: 100vw;
        height: auto;
        min-height: 100vh;
        overflow-x: clip;
        overflow-y: visible;
    }

    .report-main {
        grid-column: auto;
        max-width: 100%;
        overflow-x: clip;
    }

    .report-topbar {
        left: 0;
        width: 100%;
    }

    .report-sidebar {
        display: flex;
        flex-direction: column;
        height: 46vh;
        max-height: 46vh;
        min-height: 360px;
        overflow: hidden;
        padding-top: 16px;
        border-right: 0;
        border-bottom: 1px solid #dfe6ee;
    }

    .catalog-panel {
        flex: 1 1 auto;
        min-height: 0;
        overflow: hidden;
        padding-bottom: 54px;
    }

    .catalog-nav {
        flex: 1 1 auto;
        min-height: 0;
        max-height: 100%;
        padding-bottom: 92px;
        overflow-y: auto;
    }

    .catalog-download-dock {
        position: absolute;
        right: 0;
        bottom: 0;
        left: 0;
    }

    .completion {
        padding-top: 14px;
    }

    .report-main {
        height: auto;
        min-height: 54vh;
        overflow-x: clip;
        overflow-y: visible;
    }

    .report-topbar {
        height: 88px;
        padding: 8px 12px 7px;
    }

    .report-topbar h1 {
        padding: 0 16px;
        font-size: 17px;
        text-align: center;
    }

    .report-stream-status {
        max-width: 100%;
        min-height: 30px;
        padding: 4px 5px 4px 10px;
        font-size: 11px;
    }

    .report-stream-curtain {
        top: 88px;
        left: 0;
    }

    .report-article {
        width: calc(100% - 28px);
        padding-top: 98px;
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

}

.talent-rank-panel {
    margin: 18px 0 28px;
    padding: 18px;
    background: linear-gradient(180deg, #fbfdff 0%, #f5f8fd 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.86);
}

.talent-demand-rank-panel {
    background: transparent;
    box-shadow: none;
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

.talent-demand-rank-panel .talent-rank-head {
    border-bottom: 0;
    padding-bottom: 0;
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

.talent-demand-rank-table-wrap {
    width: min(88%, 860px);
    max-width: 100%;
    margin: 0 auto;
    border-top: 0;
}

.talent-demand-rank-table {
    width: 100%;
    min-width: 0;
    table-layout: fixed;
}

.talent-demand-rank-table-wrap .row-delete-button,
.talent-demand-rank-table-wrap .talent-rank-add-row {
    display: none;
}

.talent-demand-rank-table th:first-child,
.talent-demand-rank-table td:first-child {
    width: 14%;
    text-align: center;
}

.talent-demand-rank-table th:nth-child(2),
.talent-demand-rank-table td:nth-child(2) {
    width: 26%;
}

.talent-demand-rank-table th:nth-child(3),
.talent-demand-rank-table td:nth-child(3) {
    width: 18%;
}

.talent-demand-rank-table th:nth-child(4),
.talent-demand-rank-table td:nth-child(4) {
    width: 42%;
}

.talent-demand-duty-cell {
    text-align: left;
    white-space: normal;
    word-break: break-word;
}

.regional-job-demand-scope {
    margin: 8px 0 22px;
}

.regional-job-demand-chart {
    width: min(86%, 820px);
    margin: 18px auto 8px;
    padding: 0 4px;
}

.regional-job-demand-chart figcaption {
    margin-bottom: 8px;
    color: #334155;
    font-size: 13px;
    font-weight: 900;
    text-align: center;
}

.regional-job-demand-unit {
    margin: 0 0 4px 2px;
    color: #6b7280;
    font-size: 12px;
    font-weight: 800;
}

.regional-job-demand-bars {
    display: grid;
    grid-template-columns: repeat(var(--regional-bar-count, 10), minmax(34px, 1fr));
    align-items: end;
    gap: 10px;
    min-height: 300px;
    padding: 24px 8px 0;
    border-bottom: 1px solid #d9e2ee;
    background:
        linear-gradient(to top, rgba(226, 232, 240, 0.78) 1px, transparent 1px) 0 0 / 100% 20%;
}

.regional-job-demand-bar-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-end;
    min-width: 0;
    height: 300px;
}

.regional-job-demand-value {
    margin-bottom: 4px;
    color: #374151;
    font-size: 12px;
    font-weight: 900;
    line-height: 1;
}

.regional-job-demand-bar {
    width: min(42px, 78%);
    min-height: 3px;
    background: #29456f;
}

.regional-job-demand-bar-item strong {
    display: block;
    width: 100%;
    margin-top: 8px;
    color: #4b5563;
    font-size: 12px;
    font-weight: 900;
    line-height: 1.15;
    text-align: center;
    word-break: keep-all;
}

.province-key-enterprises {
    margin: 8px 0 18px;
}

.province-key-enterprises .report-paragraph {
    margin-bottom: 10px;
}

.sample-chart-body-text {
    margin: 10px 0 14px !important;
}

.province-key-enterprises-table {
    min-width: 860px;
    table-layout: fixed;
}

.province-key-enterprises-table th:first-child,
.province-key-enterprises-table td:first-child {
    width: 64px;
    text-align: center;
}

.province-key-enterprises-table th:nth-child(2),
.province-key-enterprises-table td:nth-child(2) {
    width: 21%;
}

.province-key-enterprises-table th:nth-child(3),
.province-key-enterprises-table td:nth-child(3),
.province-key-enterprises-table th:nth-child(5),
.province-key-enterprises-table td:nth-child(5) {
    width: 27%;
}

.province-key-enterprises-table th:nth-child(4),
.province-key-enterprises-table td:nth-child(4) {
    width: 18%;
    text-align: center;
    vertical-align: middle;
}

.province-key-enterprises-table td:nth-child(2),
.province-key-enterprises-table td:nth-child(3),
.province-key-enterprises-table td:nth-child(5) {
    text-align: left;
    white-space: normal;
    word-break: break-word;
}

.province-key-enterprises-table td:nth-child(4) {
    white-space: normal;
    word-break: break-word;
}

.province-application-scenarios {
    margin: 8px 0 18px;
}

.province-application-scenarios-table {
    min-width: 860px;
    table-layout: fixed;
}

.province-application-scenarios-table th:first-child,
.province-application-scenarios-table td:first-child {
    width: 64px;
    text-align: center;
}

.province-application-scenarios-table th:nth-child(2),
.province-application-scenarios-table td:nth-child(2) {
    width: 25%;
}

.province-application-scenarios-table th:nth-child(3),
.province-application-scenarios-table td:nth-child(3) {
    width: 38%;
}

.province-application-scenarios-table th:nth-child(4),
.province-application-scenarios-table td:nth-child(4) {
    width: 28%;
}

.province-application-scenarios-table td:nth-child(2),
.province-application-scenarios-table td:nth-child(3),
.province-application-scenarios-table td:nth-child(4) {
    text-align: left;
    vertical-align: top;
    white-space: normal;
    word-break: break-word;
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

.province-application-scenarios-table tbody td:first-child,
.province-key-enterprises-table td:first-child {
    text-align: center;
    vertical-align: middle;
}

.talent-demand-rank-table tbody td:first-child,
.talent-demand-rank-table th:first-child {
    text-align: center;
    vertical-align: middle;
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

.urgent-talent-table-wrap {
    width: 100%;
    overflow-x: auto;
}

.urgent-talent-table {
    width: 100%;
    min-width: 760px;
    border-collapse: collapse;
    table-layout: fixed;
    background: #ffffff;
}

.urgent-talent-table th,
.urgent-talent-table td {
    border: 1px solid #0f172a;
    padding: 10px 12px;
    color: #0f172a;
    font-size: 14px;
    line-height: 1.7;
    vertical-align: middle;
}

.regional-policy-background {
    margin: 10px 0 18px;
}

.regional-policy-background-text,
.regional-policy-background-empty {
    margin: 0;
    color: #07101e;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.82;
    text-align: justify;
    text-indent: 2em;
}

.regional-policy-background-text + .regional-policy-background-text {
    margin-top: 12px;
}

.regional-policy-background-empty {
    color: #64748b;
    font-weight: 600;
}

.report-paragraph,
.policy-table-intro,
.policy-paragraph,
.regional-policy-background-text,
.regional-major-analysis-content p,
.school-major-map-analysis,
.national-demand-analysis-text,
.school-province-distribution-paragraph,
.chart-explain-text {
    margin: 0 0 14px;
    color: #07101e;
    font-size: 16px;
    font-weight: 700;
    line-height: 2;
    text-align: justify;
    text-indent: 2em;
    letter-spacing: 0;
}

.report-paragraph:last-child,
.policy-table-intro:last-child,
.policy-paragraph:last-child,
.regional-policy-background-text:last-child,
.regional-major-analysis-content p:last-child,
.school-major-map-analysis:last-child,
.national-demand-analysis-text:last-child,
.school-province-distribution-paragraph:last-child,
.chart-explain-text:last-child {
    margin-bottom: 0;
}

.urgent-talent-table th {
    background: #203d68;
    color: #ffffff;
    font-weight: 900;
    text-align: center;
}

.urgent-talent-table th:nth-child(1),
.urgent-talent-table td:nth-child(1) {
    width: 24%;
    font-weight: 900;
    text-align: center;
}

.urgent-talent-table th:nth-child(2),
.urgent-talent-table td:nth-child(2) {
    width: 54%;
}

.urgent-talent-table th:nth-child(3),
.urgent-talent-table td:nth-child(3) {
    width: 22%;
    text-align: center;
}

.urgent-talent-table td:nth-child(3) {
    font-weight: 800;
}

.urgent-talent-table td:nth-child(3) span {
    display: block;
    margin-top: 2px;
    color: #334155;
    font-size: 13px;
}

.key-enterprise-recruitment {
    margin: 10px 0 18px;
}

.key-enterprise-recruitment h6 {
    margin: 0 0 8px;
    color: #17345c;
    font-size: 14px;
    font-weight: 900;
    line-height: 1.5;
}

.key-enterprise-recruitment-table {
    width: 100%;
    min-width: 900px;
    border-collapse: collapse;
    table-layout: fixed;
    background: #ffffff;
}

.key-enterprise-recruitment-table th,
.key-enterprise-recruitment-table td {
    border: 1px solid #0f172a;
    padding: 9px 10px;
    color: #0f172a;
    font-size: 13px;
    line-height: 1.65;
    vertical-align: middle;
}

.key-enterprise-recruitment-table th {
    background: #203d68;
    color: #ffffff;
    font-weight: 900;
    text-align: center;
}

.key-enterprise-recruitment-table th:nth-child(1),
.key-enterprise-recruitment-table td:nth-child(1) {
    width: 18%;
    font-weight: 900;
}

.key-enterprise-recruitment-table th:nth-child(2),
.key-enterprise-recruitment-table td:nth-child(2) {
    width: 13%;
    font-weight: 800;
    text-align: center;
}

.key-enterprise-recruitment-table th:nth-child(3),
.key-enterprise-recruitment-table td:nth-child(3) {
    width: 13%;
    text-align: center;
}

.key-enterprise-recruitment-table th:nth-child(4),
.key-enterprise-recruitment-table td:nth-child(4) {
    width: 40%;
    overflow-wrap: anywhere;
}

.key-enterprise-recruitment-table th:nth-child(5),
.key-enterprise-recruitment-table td:nth-child(5) {
    width: 16%;
    text-align: center;
    font-weight: 900;
}

.key-enterprise-recruitment-source {
    margin: 6px 0 0;
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.6;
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

.job-group-demand-analysis {
    margin: 0 0 12px;
}

.job-capability-position-list {
    margin: 4px 0 24px;
}

.job-capability-position-section {
    margin: 0 0 28px;
}

.job-capability-position-heading {
    margin: 6px 0 10px;
    color: #07101e;
    font-size: 18px;
    font-weight: 900;
    line-height: 1.7;
    text-indent: 0;
}

.job-capability-position-description {
    margin-bottom: 14px;
}

.job-capability-single-title {
    margin: 0 0 8px;
    color: #000000;
    font-size: 16px;
    font-weight: 900;
    line-height: 1.45;
    text-align: center;
}

.job-capability-single-table {
    width: 100%;
    min-width: 0;
    table-layout: fixed;
    border-color: #000000;
}

.job-capability-single-col--category {
    width: 13%;
}

.job-capability-single-col--content {
    width: 87%;
}

.job-capability-single-table th,
.job-capability-single-table td {
    border-color: #000000;
    color: #000000;
    white-space: normal;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.job-capability-single-table .job-capability-single-content {
    color: #000000;
    font-weight: 700;
    text-align: left !important;
    vertical-align: middle;
}

.job-capability-single-group-row {
    break-inside: avoid;
    page-break-inside: avoid;
}

.job-capability-single-category {
    text-align: center !important;
    vertical-align: middle;
    font-weight: 900;
    line-height: 1.55;
    white-space: normal;
}

.job-capability-single-category--merged {
    background: #f8fbff;
}

.job-capability-single-content {
    text-align: left !important;
    line-height: 1.75;
}

.job-capability-single-content--group {
    padding: 0 !important;
    vertical-align: top !important;
}

.job-capability-single-requirement {
    display: flex;
    align-items: center;
    min-height: 42px;
    padding: 8px 10px;
    border-top: 1px solid #000000;
    color: #000000;
    font-weight: 700;
    line-height: 1.65;
    text-align: left;
    white-space: normal;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.job-capability-single-requirement:first-child {
    border-top: 0;
}

.job-group-table {
    width: 100%;
    min-width: 0;
    table-layout: fixed;
}

.job-group-table-inner-wrap {
    overflow-x: hidden;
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

.job-group-table-col--category-primary,
.job-group-table-col--category-secondary {
    width: 20%;
}

.job-group-table-col--name {
    width: 22%;
}

.job-group-table-col--demand {
    width: 18%;
}

.job-group-table-col--rank {
    width: 20%;
}

.job-group-hot-title {
    padding: 0 0 10px;
    color: #0f2f55;
    font-size: 15px;
    font-weight: 900;
    line-height: 1.6;
}

.job-group-all-title {
    margin-top: 22px;
    padding-top: 14px;
    border-top: 1px solid #cbd8e5;
}

.job-group-table th {
    padding-right: 8px;
    padding-left: 8px;
    text-align: left;
    white-space: normal;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.job-group-table td {
    padding-right: 8px;
    padding-left: 8px;
    text-align: left;
    vertical-align: top;
    white-space: normal;
    overflow-wrap: anywhere;
    word-break: break-word;
}

.job-group-demand-count,
.job-group-demand-rank {
    text-align: center !important;
    vertical-align: middle !important;
    color: #17345c;
    font-weight: 900;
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

.export-table--regional-type-matrix {
    table-layout: fixed;
    font-size: 9.8px;
    line-height: 1.25;
}

.export-table--regional-type-matrix th,
.export-table--regional-type-matrix td {
    padding: 3px 4px;
    text-align: center;
    vertical-align: middle;
    word-break: normal;
}

.export-table--regional-type-matrix .export-col-rank {
    width: 28px;
    text-align: center;
    white-space: nowrap;
}

.export-table--regional-type-matrix .export-col-region {
    width: 54px;
    text-align: left;
    white-space: normal;
}

.export-table--regional-type-matrix .export-col-count,
.export-table--regional-type-matrix .export-col-percent {
    width: 48px;
    white-space: nowrap;
}

.export-table--regional-type-matrix .export-type-head {
    width: 54px;
    height: 42px;
    padding: 4px 3px;
    vertical-align: middle;
    text-align: center;
    white-space: normal;
}

.export-table--regional-type-matrix .export-type-head span {
    display: block;
    writing-mode: horizontal-tb;
    text-orientation: mixed;
    line-height: 1.15;
    letter-spacing: 0;
    word-break: keep-all;
    overflow-wrap: normal;
}

.export-table--regional-type-matrix .export-type-value {
    width: 54px;
    padding: 3px 2px;
    white-space: nowrap;
}

.export-table--regional-type-matrix .export-type-value span {
    display: block;
    line-height: 1.25;
}

.export-table-total-row td {
    background: rgba(37, 99, 235, 0.09) !important;
    color: #1e3a8a;
    font-weight: 800;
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

.report-article figure,
.report-article .industry-scale-figure,
.report-article .sample-type-chart,
.report-article .sample-province-chart,
.report-article .stacked-distribution-panel,
.report-article .regional-job-demand-chart {
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif;
}

.report-article figure *,
.report-article .industry-scale-figure *,
.report-article .sample-type-chart *,
.report-article .sample-province-chart *,
.report-article .stacked-distribution-panel *,
.report-article .regional-job-demand-chart * {
    font-family: inherit !important;
    font-size: 12px !important;
}

.report-numbered-table-title,
.report-numbered-figure-title,
.report-auto-caption--figure,
.report-auto-caption--table {
    font-size: 16px !important;
}

.report-numbered-figure-title,
.report-auto-caption--figure,
.report-article .industry-scale-figure-head h4,
.report-article .industry-scale-panel figcaption,
.report-article .sample-province-chart figcaption > span,
.report-article .sample-type-chart figcaption > span,
.report-article .stacked-distribution-head strong,
.report-article .regional-job-demand-chart figcaption,
.report-article .industry-chain-figure > h5 {
    color: #000000 !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 16px !important;
    font-weight: 900 !important;
    line-height: 1.45 !important;
    text-align: center !important;
    text-indent: 0 !important;
}

.report-article .industry-scale-figure-head p,
.report-article .sample-province-chart figcaption small,
.report-article .sample-type-chart figcaption small {
    color: #475569 !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 12px !important;
    font-weight: 700 !important;
    line-height: 1.5 !important;
    text-align: center !important;
    text-indent: 0 !important;
}

.report-article .chart-explain-text {
    margin: 0 0 14px !important;
    color: #07101e !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 16px !important;
    font-weight: 700 !important;
    line-height: 2 !important;
    text-align: justify !important;
    text-indent: 2em !important;
    letter-spacing: 0 !important;
}

.report-article .chart-explain-text.stacked-distribution-analysis {
    margin: 14px 0 10px !important;
}

.report-article table {
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif;
}

.report-article table th,
.report-article table td {
    font-family: inherit !important;
    font-size: 14px !important;
    line-height: 1.65 !important;
}

.report-article table th {
    font-weight: 900 !important;
}

.report-article table td {
    font-weight: 700 !important;
}

</style>

<style lang="scss">
/* 全局打印样式 (非 scoped)，仅在 body.exporting-report + @media print 下生效 */
.report-auto-caption {
    margin: 14px 0 10px;
    color: #000000;
    font-size: 16px;
    font-weight: 900;
    line-height: 1.45;
    text-align: center;
}

.report-auto-caption--table {
    margin-top: 18px;
}

.report-numbered-table-title,
.report-numbered-figure-title,
.report-auto-caption--figure,
.report-auto-caption--table {
    display: block !important;
    width: 100% !important;
    margin: 18px 0 12px !important;
    padding: 0 !important;
    border: 0 !important;
    background: transparent !important;
    color: #000000 !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 16px !important;
    font-weight: 900 !important;
    line-height: 1.45 !important;
    text-align: center !important;
    text-indent: 0 !important;
}

.talent-rank-head:has(.report-numbered-table-title) {
    display: block;
    margin: 18px 0 12px;
    text-align: center;
}

.talent-rank-head:has(.report-numbered-table-title) .talent-rank-kicker {
    display: none;
}

.report-article figure,
.report-article .industry-scale-figure,
.report-article .sample-type-chart,
.report-article .sample-province-chart,
.report-article .stacked-distribution-panel,
.report-article .regional-job-demand-chart,
.regional-map-tooltip,
.regional-map-tooltip-full {
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif;
}

.report-article figure *,
.report-article .industry-scale-figure *,
.report-article .sample-type-chart *,
.report-article .sample-province-chart *,
.report-article .stacked-distribution-panel *,
.report-article .regional-job-demand-chart *,
.regional-map-tooltip *,
.regional-map-tooltip-full * {
    font-family: inherit !important;
    font-size: 12px !important;
}

.report-numbered-table-title,
.report-numbered-figure-title,
.report-auto-caption--figure,
.report-auto-caption--table {
    font-size: 16px !important;
}

.report-numbered-figure-title,
.report-auto-caption--figure,
.report-article .industry-scale-figure-head h4,
.report-article .industry-scale-panel figcaption,
.report-article .sample-province-chart figcaption > span,
.report-article .sample-type-chart figcaption > span,
.report-article .stacked-distribution-head strong,
.report-article .regional-job-demand-chart figcaption,
.report-article .industry-chain-figure > h5 {
    color: #000000 !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 16px !important;
    font-weight: 900 !important;
    line-height: 1.45 !important;
    text-align: center !important;
    text-indent: 0 !important;
}

.report-article .industry-scale-figure-head p,
.report-article .sample-province-chart figcaption small,
.report-article .sample-type-chart figcaption small {
    color: #475569 !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 12px !important;
    font-weight: 700 !important;
    line-height: 1.5 !important;
    text-align: center !important;
    text-indent: 0 !important;
}

.report-article .chart-explain-text {
    margin: 0 0 14px !important;
    color: #07101e !important;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif !important;
    font-size: 16px !important;
    font-weight: 700 !important;
    line-height: 2 !important;
    text-align: justify !important;
    text-indent: 2em !important;
    letter-spacing: 0 !important;
}

.report-article .chart-explain-text.stacked-distribution-analysis {
    margin: 14px 0 10px !important;
}

.report-article table,
.export-table {
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", Arial, sans-serif;
}

.report-article table th,
.report-article table td,
.export-table th,
.export-table td {
    font-family: inherit !important;
    font-size: 14px !important;
    line-height: 1.65 !important;
}

.export-table--regional-type-matrix {
    table-layout: fixed !important;
    width: 100% !important;
    border-collapse: collapse !important;
    font-size: 9.8px !important;
    line-height: 1.25 !important;
}

.export-table--regional-type-matrix th,
.export-table--regional-type-matrix td {
    padding: 3px 4px !important;
    text-align: center !important;
    vertical-align: middle !important;
    word-break: normal !important;
    line-height: 1.25 !important;
    font-size: 9.8px !important;
}

.export-table--regional-type-matrix .export-col-rank {
    width: 28px !important;
    text-align: center !important;
    white-space: nowrap !important;
}

.export-table--regional-type-matrix .export-col-region {
    width: 54px !important;
    text-align: left !important;
    white-space: normal !important;
}

.export-table--regional-type-matrix .export-col-count,
.export-table--regional-type-matrix .export-col-percent {
    width: 48px !important;
    white-space: nowrap !important;
}

.export-table--regional-type-matrix .export-type-head {
    width: 54px !important;
    height: 42px !important;
    padding: 4px 3px !important;
    vertical-align: middle !important;
    text-align: center !important;
    white-space: normal !important;
}

.export-table--regional-type-matrix .export-type-head span {
    display: block !important;
    writing-mode: horizontal-tb !important;
    text-orientation: mixed !important;
    line-height: 1.15 !important;
    letter-spacing: 0 !important;
    word-break: keep-all !important;
    overflow-wrap: normal !important;
}

.export-table--regional-type-matrix .export-type-value {
    width: 54px !important;
    padding: 3px 2px !important;
    white-space: nowrap !important;
}

.export-table--regional-type-matrix .export-type-value span {
    display: block !important;
    line-height: 1.25 !important;
    font-size: 9.8px !important;
}

.report-article table th,
.export-table th {
    font-weight: 900 !important;
}

.report-article table td,
.export-table td {
    font-weight: 700 !important;
}

@media print {
    .talent-report-page {
        display: block !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        background: #ffffff !important;
    }

    .report-main {
        display: block !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        padding: 0 !important;
        margin: 0 !important;
        width: 100% !important;
        max-width: 100% !important;
        background: #ffffff !important;
        box-shadow: none !important;
    }

    .report-article {
        display: block !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        opacity: 1 !important;
        pointer-events: auto !important;
    }

    .report-stream-curtain,
    .report-stream-status,
    .report-topbar,
    .report-sidebar,
    .floating-tools {
        display: none !important;
    }

    .report-stream-item.is-visible,
    .report-article.report-stream-complete .report-stream-item {
        display: revert !important;
        opacity: 1 !important;
        transform: none !important;
        filter: none !important;
        animation: none !important;
        transition: none !important;
    }

    tr.report-stream-item.is-visible,
    .report-article.report-stream-complete tr.report-stream-item {
        display: table-row !important;
    }

    .report-stream-item.is-pending,
    tr.report-stream-item.is-pending {
        display: none !important;
    }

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

    body.exporting-report [data-export-hidden] {
        display: none !important;
    }

    body.exporting-report .export-print-table-host {
        display: block !important;
        page-break-inside: auto;
        break-inside: auto;
    }

    body.exporting-report .school-major-map-host {
        display: flex !important;
        justify-content: center !important;
        width: 100% !important;
        max-width: 1040px !important;
        min-height: 620px !important;
        margin: 8px auto 18px !important;
        page-break-inside: avoid;
        break-inside: avoid;
    }

    body.exporting-report .school-major-map-host svg {
        display: block !important;
        width: min(100%, 1040px) !important;
        height: auto !important;
        min-height: 620px !important;
        margin: 0 auto !important;
    }

    body.exporting-report .province-school-distribution-map-host {
        display: flex !important;
        justify-content: center !important;
        width: 100% !important;
        max-width: 1040px !important;
        min-height: 620px !important;
        margin: 8px auto 18px !important;
        page-break-inside: avoid;
        break-inside: avoid;
    }

    body.exporting-report .province-school-distribution-map-host svg {
        display: block !important;
        width: min(100%, 1040px) !important;
        height: auto !important;
        min-height: 620px !important;
        margin: 0 auto !important;
    }

    body.exporting-report .province-school-detail-table-block {
        width: 100% !important;
        margin: 14px 0 20px !important;
        page-break-inside: auto;
        break-inside: auto;
    }

    body.exporting-report .province-school-detail-table-head {
        align-items: flex-end !important;
        flex-direction: row !important;
    }

    body.exporting-report .province-school-detail-table-head p {
        max-width: 62% !important;
        text-align: right !important;
    }

    body.exporting-report .province-school-detail-table-scroll {
        width: 100% !important;
        overflow: visible !important;
        border-radius: 0 !important;
    }

    body.exporting-report .province-school-detail-table {
        width: 100% !important;
        min-width: 0 !important;
        table-layout: fixed !important;
        font-size: 8px !important;
        line-height: 1.45 !important;
    }

    body.exporting-report .province-school-detail-col--school { width: 8% !important; }
    body.exporting-report .province-school-detail-col--city { width: 5% !important; }
    body.exporting-report .province-school-detail-col--college { width: 7% !important; }
    body.exporting-report .province-school-detail-col--date { width: 6% !important; }
    body.exporting-report .province-school-detail-col--objective { width: 13% !important; }
    body.exporting-report .province-school-detail-col--courses { width: 12% !important; }
    body.exporting-report .province-school-detail-col--training { width: 12% !important; }
    body.exporting-report .province-school-detail-col--cooperation { width: 13% !important; }
    body.exporting-report .province-school-detail-col--achievements { width: 15% !important; }
    body.exporting-report .province-school-detail-col--teachers { width: 9% !important; }

    body.exporting-report .province-school-detail-table th,
    body.exporting-report .province-school-detail-table td {
        position: static !important;
        padding: 5px 6px !important;
        white-space: pre-wrap !important;
        overflow: visible !important;
        text-overflow: clip !important;
        overflow-wrap: anywhere !important;
        word-break: break-word !important;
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

    body.exporting-report .dify-content .dify-image {
        display: block !important;
        max-width: min(680px, 100%) !important;
        width: auto !important;
        max-height: 520px !important;
        height: auto !important;
        object-fit: contain !important;
        margin: 14px auto 18px !important;
        page-break-inside: avoid;
        break-inside: avoid;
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

    @page {
        size: A4 landscape;
        margin: 14mm 12mm;
    }
}
</style>







