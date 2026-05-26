<template>
  <div class="talent-report-page">
    <aside class="report-sidebar" aria-label="???????">
      <div class="completion">
        <div class="completion-ring" aria-hidden="true">
          <svg viewBox="0 0 64 64" focusable="false">
            <circle cx="32" cy="32" r="27" />
            <path d="M21.5 32.3 28.8 39.5 43.4 24.7" />
          </svg>
        </div>
        <div class="completion-text">?????</div>
      </div>

      <div class="tab-switch" role="tablist" aria-label="??????">
        <button type="button" role="tab" :class="{ active: activePanel === 'basic' }" @click="activePanel = 'basic'">
          ????
        </button>
        <button type="button" role="tab" :class="{ active: activePanel === 'outline' }" @click="activePanel = 'outline'">
          ????
        </button>
      </div>

      <section v-if="activePanel === 'basic'" class="basic-info-panel" aria-label="??????">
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
          <div class="progress-head"><span>????</span><strong>100%</strong></div>
          <div class="progress-track" aria-hidden="true"><span></span></div>
          <div class="progress-meta">?????????????????????????</div>
        </div>
      </section>

      <nav v-else class="catalog-nav" aria-label="????">
        <button
          v-for="item in catalogItems"
          :key="item.id"
          type="button"
          class="catalog-item"
          :class="[`level-${item.level}`, { active: activeId === item.id }]"
          @click="scrollToSection(item.id)"
        >
          <span v-if="item.hasChildren" class="catalog-caret" aria-hidden="true"></span>
          <span v-else class="catalog-caret placeholder" aria-hidden="true"></span>
          <span class="catalog-text">{{ item.label }}</span>
          <span class="catalog-status" aria-hidden="true">
            <svg viewBox="0 0 16 16" focusable="false"><circle cx="8" cy="8" r="7" /><path d="m4.8 8.1 2 2 4.4-4.5" /></svg>
          </span>
        </button>
      </nav>

      <button class="download-button" type="button"><span aria-hidden="true">?</span> ????</button>
      <div class="floating-tools" aria-hidden="true"><span>?</span><span>?</span></div>
    </aside>

    <main class="report-main">
      <header class="report-topbar"><h1>{{ reportTitle }}</h1></header>

      <article class="report-article">
        <section v-for="chapter in reportSections" :id="chapter.id" :key="chapter.id" class="report-section section-level-1">
          <h2>{{ chapter.title }}</h2>
          <p v-for="paragraph in chapter.paragraphs" :key="paragraph" class="report-paragraph">{{ paragraph }}</p>

          <section v-for="section in chapter.children" :id="section.id" :key="section.id" class="report-section section-level-2">
            <h3>{{ section.title }}</h3>
            <p v-for="paragraph in section.paragraphs" :key="paragraph" class="report-paragraph">{{ paragraph }}</p>

            <section v-for="topic in section.children" :id="topic.id" :key="topic.id" class="report-section section-level-3">
              <h4>{{ topic.title }}</h4>
              <p v-for="paragraph in topic.paragraphs" :key="paragraph" class="report-paragraph" :class="{ 'purpose-text': topic.id === 'survey-purpose' }">
                {{ paragraph }}
              </p>

              <div v-if="topic.id === 'regional-background'" class="regional-map-block">
                <div class="map-block-copy">
                  <p class="eyebrow">???????????????</p>
                  <h5>??????????????????</h5>
                  <p>????????????????????????????</p>
                  <div class="legend">
                    <span><i class="legend-dot base"></i>????</span>
                    <span><i class="legend-dot active"></i>????</span>
                  </div>
                </div>

                <div class="map-stage" @mouseleave="activeCityId = 'xian'">
                  <svg class="map-svg" viewBox="0 0 520 920" role="img" aria-label="????????????">
                    <defs>
                      <linearGradient id="cityFill" x1="0" x2="1" y1="0" y2="1">
                        <stop offset="0%" stop-color="#124982" />
                        <stop offset="100%" stop-color="#072a56" />
                      </linearGradient>
                      <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
                        <feGaussianBlur stdDeviation="7" result="blur" />
                        <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
                      </filter>
                    </defs>

                    <path class="province-shadow" :d="provinceOutline" />
                    <g v-for="city in cities" :key="city.id">
                      <path
                        class="city-path"
                        :class="{ active: activeCityId === city.id }"
                        :d="city.path"
                        :style="{ '--delay': city.delay + 'ms', '--city-color': city.color }"
                        tabindex="0"
                        @mouseenter="activeCityId = city.id"
                        @focus="activeCityId = city.id"
                      />
                      <text class="city-label" :class="{ active: activeCityId === city.id }" :x="city.label.x" :y="city.label.y" text-anchor="middle">
                        {{ city.mapLabel ?? city.name }}
                      </text>
                    </g>
                  </svg>

                  <aside class="floating-tooltip" :style="tooltipStyle">
                    <span class="tooltip-kicker">{{ activeCity.type }}</span>
                    <h5>{{ activeCity.displayName ?? activeCity.name }}</h5>
                    <p>{{ activeCity.advantage }}</p>
                    <div class="tag-row">
                      <span v-for="tag in activeCity.sceneTags" :key="tag" class="scene-tag">{{ tag }}</span>
                      <span v-for="project in activeCity.projects" :key="project">{{ project }}</span>
                    </div>
                  </aside>
                </div>
              </div>
            </section>
          </section>
        </section>
      </article>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'

type CityType = '核心研发制造' | '试验测试/适航物流' | '航空制造底盘' | '工业无人机制造' | '新兴空域/货运无人机' | '材料/配套/应用培育' | '通航试飞/智造培育' | '应急巡检/能源场景' | '试飞/运营服务' | '场景应用培育' | '农业低空应用'

type City = {
  id: string
  name: string
  displayName?: string
  mapLabel?: string
  type: CityType
  advantage: string
  projects: string[]
  sceneTags?: string[]
  color: string
  path: string
  label: { x: number; y: number }
  tooltip: { x: number; y: number }
  delay: number
}


type ReportNode = {
  id: string
  title: string
  level: number
  paragraphs?: string[]
  children: ReportNode[]
}

const activePanel = ref<'basic' | 'outline'>('outline')
const activeId = ref('regional-background')

const reportTitle = '?????????????????'

const basicInfoItems = [
  { label: '????', value: '????????' },
  { label: '????', value: '???????' },
  { label: '????', value: '???' },
  { label: '????', value: '????' },
  { label: '????', value: '?????????????' },
]

const surveyPurposeText =
  '????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????????'

const reportSections: ReportNode[] = [
  {
    id: 'survey-overview',
    title: '??????',
    level: 1,
    children: [
      {
        id: 'survey-background-purpose',
        title: '??????????',
        level: 2,
        children: [
          {
            id: 'macro-background',
            title: '1.????',
            level: 3,
            paragraphs: [
              '??????????????????????????????????????????????????????',
              '????????????????????????????????????????????????',
            ],
            children: [],
          },
          {
            id: 'regional-background',
            title: '2.????',
            level: 3,
            paragraphs: [
              '??????????????????????????????????????????????????????????????????????????????????',
            ],
            children: [],
          },
          {
            id: 'survey-purpose',
            title: '3.????',
            level: 3,
            paragraphs: [surveyPurposeText],
            children: [],
          },
        ],
      },
      {
        id: 'survey-object-method',
        title: '??????????',
        level: 2,
        children: [
          { id: 'survey-object', title: '1.????', level: 3, paragraphs: ['????????????????????????????????????????????????????????????????'], children: [] },
          { id: 'survey-method', title: '2.????', level: 3, paragraphs: ['??????????????????????????????????????????????'], children: [] },
        ],
      },
    ],
  },
  {
    id: 'industry-status',
    title: '????????????????',
    level: 1,
    children: [
      { id: 'national-status', title: '???????????????', level: 2, paragraphs: ['???????????????????????????????????????'], children: [] },
      { id: 'regional-status', title: '???????????????', level: 2, paragraphs: ['?????????????????????????????????????????????????'], children: [] },
    ],
  },
  {
    id: 'talent-demand',
    title: '???????????????',
    level: 1,
    children: [
      { id: 'job-demand', title: '???????', level: 2, paragraphs: ['?????????????????????????????????????????'], children: [] },
      { id: 'ability-demand', title: '???????', level: 2, paragraphs: ['????????????????????????????????????????'], children: [] },
    ],
  },
]

const catalogItems = computed(() => {
  const items: Array<{ id: string; label: string; level: number; hasChildren: boolean }> = []
  const walk = (nodes: ReportNode[]) => {
    nodes.forEach((node) => {
      items.push({ id: node.id, label: node.title, level: node.level, hasChildren: node.children.length > 0 })
      if (node.children.length) walk(node.children)
    })
  }
  walk(reportSections)
  return items
})

const scrollToSection = (id: string) => {
  activePanel.value = 'outline'
  activeId.value = id
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

const typeColors: Record<CityType, string> = {
  核心研发制造: '#1a56db',
  '试验测试/适航物流': '#2563eb',
  航空制造底盘: '#2563eb',
  工业无人机制造: '#2563eb',
  '新兴空域/货运无人机': '#2563eb',
  '材料/配套/应用培育': '#3b82f6',
  '通航试飞/智造培育': '#3b82f6',
  '应急巡检/能源场景': '#3b82f6',
  '试飞/运营服务': '#3b82f6',
  场景应用培育: '#93c5fd',
  农业低空应用: '#93c5fd',
}

const provinceOutline = 'M282 28 C229 52 206 103 214 159 C170 185 154 245 179 297 C133 336 127 404 166 452 C126 506 129 578 175 621 C154 675 185 742 238 764 C250 823 302 873 362 886 C418 850 436 781 413 721 C464 681 470 606 430 558 C466 500 455 424 405 386 C421 322 389 255 333 234 C341 155 330 82 282 28 Z'

const cities: City[] = [
  {
    id: 'yulin',
    name: '榆林',
    type: '试验测试/适航物流',
    advantage: '首批国家级民用无人驾驶航空试验区（支线物流），靖边5000平方公里隔离试验空域，已服务100余家单位4000余架次测试，榆林—西安城际低空物流航线首航。',
    projects: ['国家（榆林）民用无人驾驶航空试验区', '靖边无人机试验测试中心'],
    color: typeColors['试验测试/适航物流'],
    path: 'M270 42 C232 62 215 103 224 150 C253 165 295 166 328 149 C326 104 309 63 270 42 Z',
    label: { x: 276, y: 110 },
    tooltip: { x: 338, y: 86 },
    delay: 0,
  },
  {
    id: 'yanan',
    name: '延安',
    type: '应急巡检/能源场景',
    advantage: '油气管道智能巡逻无人机系统，林草巡检/城市消防/应急救援应用，安塞华佰科技涡喷发动机+特种无人机生产线（年产2000台）。',
    projects: ['安塞华佰科技涡喷发动机项目', '长留无人机管道巡逻系统', '延安市中电星原科技'],
    color: typeColors['应急巡检/能源场景'],
    path: 'M224 158 C254 176 298 176 330 158 C342 196 333 231 304 251 C269 267 223 258 196 229 C184 197 193 173 224 158 Z',
    label: { x: 264, y: 214 },
    tooltip: { x: 350, y: 196 },
    delay: 70,
  },
  {
    id: 'tongchuan',
    name: '铜川',
    type: '新兴空域/货运无人机',
    advantage: '耀州区专属低空飞行空域（706平方公里），B类通用机场，"红色耀州YZ-01"中大型固定翼货运无人机，低空经济综合服务平台。',
    projects: ['耀州区低空经济产业园', 'YZ-01货运无人机', '铜川低空经济综合服务平台'],
    color: typeColors['新兴空域/货运无人机'],
    path: 'M218 252 C244 266 279 270 305 254 C317 278 310 307 284 320 C250 333 215 321 198 294 C190 276 198 260 218 252 Z',
    label: { x: 252, y: 294 },
    tooltip: { x: 334, y: 284 },
    delay: 140,
  },
  {
    id: 'baoji',
    name: '宝鸡',
    type: '材料/配套/应用培育',
    advantage: '"中国钛谷"钛及钛合金材料支撑无人机轻量化结构件，低空经济产业园，全省首条5G-A商飞航线。',
    projects: ['宝鸡低空经济产业园', '中国钛谷', '5G-A商飞航线'],
    color: typeColors['材料/配套/应用培育'],
    path: 'M154 318 C187 291 221 303 238 332 C228 363 198 383 164 377 C134 366 125 340 154 318 Z',
    label: { x: 178, y: 348 },
    tooltip: { x: 38, y: 350 },
    delay: 210,
  },
  {
    id: 'xian',
    name: '西安',
    type: '核心研发制造',
    advantage: '航空航天科研院所集聚，无人机产业链主企业（因诺航空、爱生集团），西咸新区民用无人机试飞基地，阎良航空基地。',
    projects: ['因诺航空低空经济基地', '西咸新区民用无人机试飞基地', '秦创原无人机产业创新聚集区'],
    color: typeColors['核心研发制造'],
    path: 'M242 327 C274 311 313 322 332 352 C319 383 283 397 249 383 C230 365 226 344 242 327 Z',
    label: { x: 286, y: 362 },
    tooltip: { x: 350, y: 356 },
    delay: 280,
  },
  {
    id: 'xianyang',
    name: '咸阳',
    displayName: '咸阳（含西咸新区承载）',
    mapLabel: '咸阳（含西咸新区承载）',
    type: '试飞/运营服务',
    advantage: '西咸新区陕西首家民用无人机试飞基地（101亩，获批空域78.5平方公里），低空物流空地协同无人配送示范。',
    projects: ['西咸新区民用无人机试飞基地', '空地协同无人配送示范'],
    color: typeColors['试飞/运营服务'],
    path: 'M202 378 C227 383 253 397 264 422 C241 446 202 451 176 430 C162 407 174 386 202 378 Z',
    label: { x: 218, y: 420 },
    tooltip: { x: 42, y: 430 },
    delay: 350,
  },
  {
    id: 'weinan',
    name: '渭南',
    type: '通航试飞/智造培育',
    advantage: '蒲城内府通用机场，民机科研试飞基地，华鹰航空无人机生产总装基地落地高新区。',
    projects: ['华鹰航空无人机生产总装基地', '蒲城内府通用机场', '民机科研试飞基地'],
    color: typeColors['通航试飞/智造培育'],
    path: 'M328 384 C363 369 399 386 414 418 C400 451 359 465 325 447 C303 425 306 399 328 384 Z',
    label: { x: 364, y: 424 },
    tooltip: { x: 350, y: 462 },
    delay: 420,
  },
  {
    id: 'yangling',
    name: '杨凌',
    type: '农业低空应用',
    advantage: '国家级农业高新技术产业示范区，植保无人机/遥感航测/农业物联网试验推广，西北农林科技大学农科教支撑。',
    projects: ['杨凌智慧农业示范园', '植保无人机推广基地', '西北农林科技大学农科教'],
    sceneTags: ['应用场景型/培育型'],
    color: typeColors['农业低空应用'],
    path: 'M242 406 C259 402 277 411 284 427 C272 443 249 445 235 431 C228 420 230 411 242 406 Z',
    label: { x: 258, y: 431 },
    tooltip: { x: 340, y: 430 },
    delay: 490,
  },
  {
    id: 'hanzhong',
    name: '汉中',
    type: '航空制造底盘',
    advantage: '陕飞（中型运输机/特种飞机主要研制生产基地），汉中航空经济技术开发区入园航空装备制造企业约450户，城固航空产业聚集区。',
    projects: ['陕西飞机工业有限责任公司', '汉中航空经济技术开发区', '城固航空产业聚集区'],
    color: typeColors['航空制造底盘'],
    path: 'M174 465 C208 449 251 459 276 490 C266 532 225 558 184 545 C149 525 143 489 174 465 Z',
    label: { x: 212, y: 512 },
    tooltip: { x: 44, y: 526 },
    delay: 560,
  },
  {
    id: 'ankang',
    name: '安康',
    type: '场景应用培育',
    advantage: '山区地形适合末端物流/医疗配送/应急巡查，汉阴县域"低空巡管服务平台"和"空中一张网"。',
    projects: ['汉阴无人机服务队', '县域低空巡管服务平台', '空中一张网'],
    sceneTags: ['应用场景型/培育型'],
    color: typeColors['场景应用培育'],
    path: 'M286 474 C326 456 376 470 405 506 C397 555 352 586 305 573 C272 548 263 507 286 474 Z',
    label: { x: 340, y: 530 },
    tooltip: { x: 344, y: 574 },
    delay: 630,
  },
  {
    id: 'shangluo',
    name: '商洛',
    type: '工业无人机制造',
    advantage: '丹凤通用机场空域优势，中天禹辰年产能5.75万架无人机，国飞领翼无人机制造，环秦岭航空智能科技装备产业园。',
    projects: ['中天禹辰智能制造产业园', '国飞领翼无人机制造', '环秦岭航空智能科技装备产业园'],
    color: typeColors['工业无人机制造'],
    path: 'M264 591 C304 576 356 591 390 628 C385 683 341 725 290 718 C250 694 239 626 264 591 Z',
    label: { x: 318, y: 654 },
    tooltip: { x: 342, y: 690 },
    delay: 700,
  },
]
const activeCityId = ref('xian')

const activeCity = computed(() => cities.find((city) => city.id === activeCityId.value) ?? cities[0])

const tooltipStyle = computed(() => ({
  left: `${activeCity.value.tooltip.x}px`,
  top: `${activeCity.value.tooltip.y}px`,
}))
</script>

<style scoped>
.talent-report-page {
  display: grid;
  grid-template-columns: 450px minmax(0, 1fr);
  height: 100vh;
  overflow: hidden;
  background: #fff;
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

.completion { flex: 0 0 auto; padding: 20px 12px 18px; text-align: center; }
.completion-ring { width: 58px; height: 58px; margin: 0 auto 8px; }
.completion-ring svg { display: block; width: 100%; height: 100%; }
.completion-ring circle { fill: #eaf6ff; stroke: #4f52ff; stroke-width: 5; }
.completion-ring path { fill: none; stroke: #32c8dd; stroke-linecap: round; stroke-linejoin: round; stroke-width: 6; }
.completion-text { color: #172033; font-size: 14px; font-weight: 700; line-height: 1.4; }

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
  cursor: pointer;
}

.tab-switch .active { background: #fff; color: #263246; box-shadow: 0 1px 2px rgba(24, 35, 52, 0.08); }
.basic-info-panel { flex: 1 1 auto; min-height: 0; margin: 0 12px; overflow-y: auto; }
.basic-info-card, .progress-card { border-radius: 8px; background: rgba(255,255,255,.78); box-shadow: 0 1px 2px rgba(24,35,52,.06); }
.basic-info-card { padding: 16px 16px 14px; }
.basic-info-title { margin-bottom: 14px; color: #152033; font-size: 16px; font-weight: 800; line-height: 1.45; }
.basic-info-list { margin: 0; }
.basic-info-list div { display: grid; grid-template-columns: 76px minmax(0, 1fr); gap: 12px; padding: 11px 0; border-top: 1px solid #e4e9ef; }
.basic-info-list dt, .basic-info-list dd { margin: 0; font-size: 14px; line-height: 1.45; }
.basic-info-list dt { color: #69778a; }
.basic-info-list dd { color: #253144; font-weight: 700; }
.progress-card { margin-top: 12px; padding: 15px 16px; }
.progress-head { display: flex; align-items: center; justify-content: space-between; color: #253144; font-size: 14px; font-weight: 700; }
.progress-head strong { color: #0f69ff; }
.progress-track { height: 8px; margin: 12px 0 10px; overflow: hidden; border-radius: 999px; background: #dde5ee; }
.progress-track span { display: block; width: 100%; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #5133ff 0%, #29b4ed 52%, #86efba 100%); }
.progress-meta { color: #6a7787; font-size: 13px; line-height: 1.5; }

.catalog-nav { flex: 1 1 auto; min-height: 0; margin: 0 12px; padding: 0 10px 10px 0; overflow-y: auto; scrollbar-color: #8f8f8f transparent; }
.catalog-nav::-webkit-scrollbar, .report-main::-webkit-scrollbar { width: 14px; }
.catalog-nav::-webkit-scrollbar-thumb, .report-main::-webkit-scrollbar-thumb { border: 4px solid transparent; border-radius: 999px; background: #8b8b8b; background-clip: content-box; }
.catalog-item { display: grid; grid-template-columns: 18px minmax(0, 1fr) 18px; align-items: center; width: 100%; min-height: 26px; padding: 1px 4px 1px 0; border: 0; border-radius: 4px; background: transparent; color: #415166; font-size: 16px; line-height: 1.35; text-align: left; cursor: pointer; }
.catalog-item:hover, .catalog-item.active { background: rgba(255,255,255,.65); color: #1d2b3e; }
.catalog-item.level-2 { padding-left: 24px; }
.catalog-item.level-3 { padding-left: 48px; }
.catalog-item.level-4 { padding-left: 70px; font-size: 14px; }
.catalog-caret { width: 0; height: 0; margin-left: 8px; border-top: 5px solid #c0c7cf; border-right: 5px solid transparent; border-left: 5px solid transparent; }
.catalog-caret.placeholder { border: 0; }
.catalog-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.catalog-status svg { display: block; width: 16px; height: 16px; }
.catalog-status circle { fill: #55cdf0; stroke: none; }
.catalog-status path { fill: none; stroke: #fff; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.download-button { margin: 16px 28px 26px; height: 42px; border: 0; border-radius: 5px; background: #0f6bff; color: #fff; font-size: 15px; font-weight: 700; cursor: pointer; }
.floating-tools { position: absolute; right: 14px; bottom: 82px; display: grid; gap: 8px; }
.floating-tools span { display: grid; place-items: center; width: 32px; height: 32px; border-radius: 50%; color: #fff; background: #9aa5b1; }

.report-main { height: 100vh; overflow-y: auto; background: #fff; }
.report-topbar { position: sticky; top: 0; z-index: 5; display: flex; align-items: center; min-height: 76px; padding: 0 64px; border-bottom: 1px solid #edf1f6; background: rgba(255,255,255,.94); backdrop-filter: blur(10px); }
.report-topbar h1 { margin: 0; color: #172033; font-size: 22px; font-weight: 800; }
.report-article { max-width: 980px; margin: 0 auto; padding: 42px 56px 96px; }
.report-section { scroll-margin-top: 96px; }
.section-level-1 { margin-top: 24px; }
.section-level-1 > h2 { margin: 0 0 28px; color: #151f2f; font-size: 30px; font-weight: 800; line-height: 1.35; }
.section-level-2 { margin-top: 32px; }
.section-level-2 > h3 { margin: 0 0 20px; color: #182234; font-size: 24px; font-weight: 800; line-height: 1.4; }
.section-level-3 { margin-top: 28px; }
.section-level-3 > h4 { margin: 0 0 16px; color: #1d2a3d; font-size: 20px; font-weight: 800; line-height: 1.45; }
.report-paragraph { margin: 0 0 14px; color: #263548; font-size: 16px; line-height: 2; text-indent: 2em; }
.purpose-text { padding: 18px 22px; border-left: 4px solid #1d74ff; border-radius: 0 12px 12px 0; background: #f4f8ff; color: #1f3556; font-weight: 600; text-indent: 0; }

.regional-map-block {
  display: grid;
  grid-template-columns: minmax(220px, .72fr) minmax(430px, 1.28fr);
  gap: 24px;
  margin: 22px 0 8px;
  padding: 26px 24px;
  border-radius: 24px;
  color: #eaf6ff;
  background: radial-gradient(circle at 80% 12%, rgba(47,154,255,.28), transparent 30%), linear-gradient(135deg, #07152f 0%, #09224a 55%, #041126 100%);
  box-shadow: 0 24px 54px rgba(12, 42, 86, .18);
}
.map-block-copy { align-self: center; }
.eyebrow { margin: 0 0 12px; color: #75d7ff; font-size: 12px; font-weight: 800; letter-spacing: .12em; }
.map-block-copy h5 { margin: 0; color: #fff; font-size: 25px; line-height: 1.3; letter-spacing: -.04em; }
.map-block-copy p { margin: 16px 0 0; color: rgba(234,246,255,.74); font-size: 14px; line-height: 1.8; }
.legend { display: flex; flex-wrap: wrap; gap: 18px; margin-top: 24px; color: rgba(234,246,255,.72); font-size: 13px; }
.legend span { display: inline-flex; align-items: center; gap: 8px; }
.legend-dot { width: 10px; height: 10px; border-radius: 999px; }
.legend-dot.base { background: #165993; }
.legend-dot.active { background: #32dcff; box-shadow: 0 0 18px rgba(50,220,255,.82); }
.map-stage { position: relative; min-height: 680px; overflow: visible; }
.map-stage::before { position: absolute; inset: 58px 16px 72px 52px; content: ''; background: radial-gradient(ellipse, rgba(58,186,255,.22), transparent 62%); filter: blur(24px); }
.map-svg { position: relative; z-index: 1; width: min(100%, 500px); height: 680px; filter: drop-shadow(0 28px 48px rgba(0,10,32,.52)); }
.province-shadow { fill: rgba(35,161,255,.08); stroke: rgba(122,215,255,.2); stroke-width: 8; }
.city-path { cursor: pointer; fill: var(--city-color, #2563eb); stroke: rgba(160,223,255,.68); stroke-width: 2.2; opacity: 0; transform: translateY(12px); transform-origin: center; animation: city-enter 560ms cubic-bezier(.2,.9,.2,1) forwards; animation-delay: var(--delay); transition: fill 180ms ease, stroke 180ms ease, stroke-width 180ms ease, filter 180ms ease, transform 180ms ease; }
.city-path:hover, .city-path.active { fill: #28c8ff; stroke: #c9f6ff; stroke-width: 3.8; filter: url(#glow); transform: translateY(-4px) scale(1.015); }
.city-path:focus-visible { outline: 2px solid #8feeff; outline-offset: 4px; }
.city-label { pointer-events: none; fill: rgba(235,249,255,.82); font-size: 18px; font-weight: 700; letter-spacing: .08em; text-shadow: 0 2px 10px rgba(1,8,24,.9); transition: fill 180ms ease, transform 180ms ease; }
.city-label.active { fill: #fff; transform: translateY(-2px); }
.floating-tooltip { position: absolute; z-index: 3; width: 255px; padding: 18px 18px 16px; border: 1px solid rgba(136,224,255,.42); border-radius: 22px; background: rgba(6,25,55,.86); box-shadow: 0 24px 58px rgba(0,10,32,.44), inset 0 1px 0 rgba(255,255,255,.12); backdrop-filter: blur(16px); transform: translate(-50%, -50%); transition: left 220ms ease, top 220ms ease; }
.tooltip-kicker { color: #70dcff; font-size: 12px; font-weight: 800; letter-spacing: .14em; }
.floating-tooltip h5 { margin: 8px 0; color: #fff; font-size: 26px; letter-spacing: -.04em; }
.floating-tooltip p { margin: 0; color: rgba(234,246,255,.78); font-size: 14px; line-height: 1.65; }
.tag-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.tag-row span { padding: 5px 9px; border: 1px solid rgba(102,210,255,.34); border-radius: 999px; color: #bdefff; background: rgba(56,184,255,.12); font-size: 12px; }
.tag-row .scene-tag { border-color: rgba(147,197,253,.68); color: #dbeafe; background: rgba(147,197,253,.2); }

@keyframes city-enter { to { opacity: 1; transform: translateY(0); } }

@media (max-width: 1100px) {
  .talent-report-page { grid-template-columns: 320px minmax(0, 1fr); }
  .report-topbar { padding: 0 28px; }
  .report-article { padding: 32px 28px 72px; }
  .regional-map-block { grid-template-columns: 1fr; }
  .floating-tooltip { right: 12px; bottom: 18px; left: auto !important; top: auto !important; transform: none; }
}
</style>
