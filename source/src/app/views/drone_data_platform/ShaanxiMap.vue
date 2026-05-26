<template>
    <figure class="shaanxi-map-card" aria-labelledby="shaanxi-map-title">
        <div class="map-copy">
            <p id="shaanxi-map-title" class="map-kicker">陕西省低空产业区域分布</p>
            <p class="map-summary">悬停或聚焦地市区域，查看城市类型、代表项目与产业优势。</p>
            <div class="yangling-note">
                <strong>{{ yanglingNode.cityName }} · {{ yanglingNode.type }}</strong>
                <span>{{ yanglingNode.advantage }}</span>
                <ul>
                    <li v-for="project in yanglingNode.projects" :key="project">{{ project }}</li>
                </ul>
            </div>
        </div>
        <div class="map-stage" @mouseleave="clearActiveCity">
            <svg
                class="map-svg"
                viewBox="0 0 360 520"
                role="img"
                aria-describedby="shaanxi-map-description"
            >
                <title>陕西省各地市产业优势地图</title>
                <desc id="shaanxi-map-description">陕西省十个地市的 SVG 区域地图，蓝色区域可悬停查看产业优势；杨凌示范区作为农业低空应用节点在图侧单列。</desc>
                <g class="map-shadow" aria-hidden="true">
                    <path
                        v-for="city in cityRegions"
                        :key="`${city.cityName}-shadow`"
                        :d="city.d"
                    />
                </g>
                <g>
                    <path
                        v-for="city in cityRegions"
                        :key="city.cityName"
                        class="city-region"
                        :class="{ active: activeCity?.cityName === city.cityName }"
                        :d="city.d"
                        :fill="city.fill"
                        tabindex="0"
                        role="button"
                        :aria-label="city.ariaLabel"
                        @click="setActiveCity(city)"
                        @mouseenter="setActiveCity(city)"
                        @focus="setActiveCity(city)"
                        @keydown.enter.prevent="setActiveCity(city)"
                        @keydown.space.prevent="setActiveCity(city)"
                        @blur="clearActiveCity"
                    />
                </g>
                <g class="city-labels" aria-hidden="true">
                    <text
                        v-for="city in cityRegions"
                        :key="`${city.cityName}-label`"
                        :x="city.labelX"
                        :y="city.labelY"
                    >
                        {{ city.cityName }}
                    </text>
                </g>
            </svg>
            <div v-if="activeCity" class="map-tooltip" role="status" aria-live="polite">
                <strong>{{ activeCity.displayName }}</strong>
                <div class="map-badges" aria-label="城市类型与补充标签">
                    <span>{{ activeCity.type }}</span>
                    <span v-for="tag in activeCity.tags" :key="tag" class="scene-tag">{{ tag }}</span>
                </div>
                <span>{{ activeCity.advantage }}</span>
                <ul>
                    <li v-for="project in activeCity.projects" :key="project">{{ project }}</li>
                </ul>
            </div>
        </div>
    </figure>
</template>

<script setup lang="ts">
import { ref } from 'vue';

interface CityData {
    cityName: string;
    type: string;
    advantage: string;
    projects: string[];
}

interface CityRegion extends CityData {
    displayName: string;
    tags: string[];
    ariaLabel: string;
    d: string;
    fill: string;
    labelX: number;
    labelY: number;
}

const cityData: CityData[] = [
    {
        cityName: "西安",
        type: "核心研发制造",
        advantage: "航空航天科研院所集聚，无人机产业链主企业（因诺航空、爱生集团），西咸新区民用无人机试飞基地，阎良航空基地，低空经济技术攻关与产业化基地。",
        projects: ["因诺航空低空经济基地", "西咸新区民用无人机试飞基地", "秦创原无人机产业创新聚集区"]
    },
    {
        cityName: "榆林",
        type: "试验测试/适航物流",
        advantage: "首批国家级民用无人驾驶航空试验区（支线物流），靖边5000平方公里隔离试验空域，已服务100余家单位4000余架次测试，榆林—西安城际低空物流航线首航。",
        projects: ["国家（榆林）民用无人驾驶航空试验区", "靖边无人机试验测试中心", "HH-100支线物流示范"]
    },
    {
        cityName: "汉中",
        type: "航空制造底盘",
        advantage: "陕飞（中型运输机/特种飞机主要研制生产基地），汉中航空经济技术开发区入园航空装备制造企业约450户，城固航空产业聚集区。",
        projects: ["陕西飞机工业有限责任公司", "汉中航空经济技术开发区", "城固航空产业聚集区"]
    },
    {
        cityName: "商洛",
        type: "工业无人机制造",
        advantage: "丹凤通用机场空域优势，中天禹辰年产能5.75万架无人机，国飞领翼无人机制造，环秦岭航空智能科技装备产业园，低空监管平台。",
        projects: ["中天禹辰智能制造产业园", "国飞领翼无人机制造", "丹凤通用机场"]
    },
    {
        cityName: "铜川",
        type: "新兴空域/货运无人机",
        advantage: "耀州区专属低空飞行空域（706平方公里），B类通用机场，“红色耀州YZ-01”中大型固定翼货运无人机，低空经济综合服务平台。",
        projects: ["耀州区低空经济产业园", "YZ-01货运无人机", "铜川低空经济综合服务平台"]
    },
    {
        cityName: "宝鸡",
        type: "材料/配套/应用培育",
        advantage: "“中国钛谷”钛及钛合金材料支撑无人机轻量化结构件，低空经济产业园，全省首条5G-A商飞航线，凤翔机场和陵塬通用机场。",
        projects: ["宝鸡低空经济产业园", "宝鸡低空智能飞行研究院", "5G-A商飞航线"]
    },
    {
        cityName: "渭南",
        type: "通航试飞/智造培育",
        advantage: "蒲城内府通用机场，民机科研试飞基地，华鹰航空无人机生产总装基地落地高新区，承接西工大/西安交大无人机试验试飞。",
        projects: ["华鹰航空无人机生产总装基地", "蒲城内府通用机场", "民机科研试飞基地"]
    },
    {
        cityName: "延安",
        type: "应急巡检/能源场景",
        advantage: "油气管道智能巡逻无人机系统，林草巡检/城市消防/应急救援应用，安塞华佰科技涡喷发动机+特种无人机生产线（年产2000台）。",
        projects: ["安塞华佰科技涡喷发动机项目", "长留无人机管道巡逻系统", "延安市中电星原科技"]
    },
    {
        cityName: "咸阳",
        type: "试飞/运营服务",
        advantage: "西咸新区陕西首家民用无人机试飞基地（101亩，获批空域78.5平方公里），低空物流空地协同无人配送示范，秦创原无人机产业创新聚集区。",
        projects: ["西咸新区民用无人机试飞基地", "空地协同无人配送示范", "秦创原无人机产业创新聚集区"]
    },
    {
        cityName: "安康",
        type: "场景应用培育",
        advantage: "山区地形适合末端物流/医疗配送/应急巡查无人机应用，汉阴县域“低空巡管服务平台”和“空中一张网”，低空经济研发暨应用运营项目。",
        projects: ["汉阴无人机服务队", "县域低空巡管服务平台", "安康高新区低空经济应用"]
    },
    {
        cityName: "杨凌",
        type: "农业低空应用",
        advantage: "国家级农业高新技术产业示范区，植保无人机/遥感航测/农业物联网试验推广，西北农林科技大学农科教支撑，智慧农业示范园。",
        projects: ["杨凌智慧农业示范园", "植保无人机推广基地", "西北农林科技大学农科教"]
    },
];

const typeColorMap: Record<string, string> = {
    "核心研发制造": "#1a56db",
    "试验测试/适航物流": "#2563eb",
    "航空制造底盘": "#2563eb",
    "工业无人机制造": "#2563eb",
    "新兴空域/货运无人机": "#2563eb",
    "材料/配套/应用培育": "#3b82f6",
    "通航试飞/智造培育": "#3b82f6",
    "应急巡检/能源场景": "#3b82f6",
    "试飞/运营服务": "#3b82f6",
    "场景应用培育": "#93c5fd",
    "农业低空应用": "#93c5fd",
};


function buildDisplayName(cityName: string) {
    if (cityName === '咸阳') return '咸阳（含西咸新区承载）';
    return cityName;
}

function buildDisplayTags(city: CityData) {
    if (city.cityName === '咸阳') return ['咸阳（含西咸新区承载）'];
    if (city.cityName === '安康' || city.cityName === '杨凌') return ['应用场景型/培育型'];
    return [];
}

function buildAriaLabel(city: CityRegion) {
    const tagText = city.tags.length ? `，${city.tags.join('，')}` : '';
    return `${city.displayName}：${city.type}${tagText}，${city.advantage}`;
}

const cityRegions: CityRegion[] = [
    {
        ...cityData.find(city => city.cityName === "西安")!,
        displayName: buildDisplayName("西安"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "西安")!),
        ariaLabel: '',
        d: "M260.8,343.7 L259.5,342.3 L247.3,341.2 L243.4,338.7 L243.7,333.1 L239.6,328.8 L239.6,325.2 L243.0,323.8 L241.9,314.4 L240.8,312.7 L238.1,313.0 L236.7,315.3 L226.9,315.7 L224.9,318.8 L224.9,321.7 L214.1,323.1 L215.2,324.5 L214.5,331.3 L205.3,335.1 L204.9,338.8 L199.3,340.1 L198.8,342.2 L196.3,340.6 L185.7,344.1 L177.6,344.7 L160.0,342.8 L158.4,350.1 L155.0,353.7 L155.4,357.0 L153.0,356.2 L149.4,357.6 L147.3,356.4 L141.7,360.4 L141.3,365.1 L138.9,370.1 L140.6,372.3 L149.9,374.0 L152.7,370.8 L161.5,373.1 L168.9,372.9 L178.6,368.2 L182.0,369.9 L186.7,367.6 L192.5,369.9 L196.3,365.4 L202.5,365.5 L203.8,367.9 L209.4,366.4 L212.2,363.8 L217.2,362.9 L219.8,360.6 L223.0,361.5 L223.8,363.3 L246.5,365.0 L251.4,362.2 L252.0,359.6 L247.9,357.2 L249.9,352.3 L253.8,351.7 L255.2,350.0 L260.0,350.4 L262.4,346.8 L264.8,347.0 L260.3,345.2 Z M226.9,367.3 L225.8,368.3 Z",
        fill: typeColorMap["核心研发制造"],
        labelX: 207.3,
        labelY: 349.6
    },
    {
        ...cityData.find(city => city.cityName === "榆林")!,
        displayName: buildDisplayName("榆林"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "榆林")!),
        ariaLabel: '',
        d: "M299.6,182.5 L297.5,179.7 L300.9,180.6 L300.0,178.6 L302.0,178.3 L313.8,164.5 L315.4,164.2 L315.7,160.5 L312.2,159.6 L312.0,157.7 L313.0,155.4 L318.7,154.6 L321.6,147.9 L319.8,143.6 L321.6,142.2 L316.2,139.0 L319.3,136.8 L314.9,134.8 L309.5,126.8 L305.7,125.2 L304.4,120.3 L305.6,115.3 L304.8,111.7 L308.3,109.8 L308.9,105.2 L314.2,104.2 L319.0,101.0 L321.7,96.1 L326.2,96.1 L326.0,92.8 L328.2,92.1 L328.9,88.6 L326.6,85.9 L334.1,73.4 L334.1,68.1 L332.4,65.8 L341.6,60.4 L348.0,46.5 L344.5,45.8 L344.6,43.7 L343.0,44.6 L342.6,42.6 L339.9,43.3 L338.6,40.1 L337.3,40.7 L337.0,38.0 L342.2,33.0 L341.5,29.9 L339.4,31.5 L335.9,31.0 L327.2,34.4 L315.4,48.5 L310.0,47.6 L305.6,41.8 L304.3,43.1 L300.6,41.9 L300.2,44.2 L297.6,46.0 L290.2,40.4 L291.3,39.6 L282.9,38.0 L283.1,41.3 L286.0,43.5 L287.5,47.7 L275.8,52.0 L273.0,51.8 L269.5,48.3 L267.5,49.6 L272.8,53.2 L269.0,55.9 L270.6,57.9 L267.0,56.9 L256.0,64.3 L256.7,67.9 L253.2,72.6 L248.9,75.5 L246.6,73.9 L240.3,80.5 L236.5,81.6 L236.0,84.0 L238.2,85.7 L236.1,87.6 L232.9,86.2 L219.9,97.2 L219.8,100.0 L217.2,101.6 L214.5,107.1 L215.4,108.0 L213.2,110.4 L214.7,113.5 L220.5,116.7 L219.7,119.3 L220.8,121.2 L219.0,121.3 L217.8,124.3 L213.0,127.1 L209.9,121.7 L204.9,119.8 L206.6,122.8 L205.0,126.4 L203.8,141.0 L195.1,142.9 L189.5,140.6 L177.8,144.0 L172.8,142.1 L166.2,144.6 L159.8,143.0 L157.3,135.0 L143.3,131.6 L139.9,129.1 L137.9,130.5 L136.2,135.6 L135.0,134.7 L129.1,136.2 L127.2,140.6 L122.6,140.6 L124.5,143.0 L118.2,145.3 L121.7,147.1 L120.2,150.6 L116.6,152.8 L115.0,161.3 L118.0,167.0 L115.8,167.6 L118.5,169.3 L119.7,171.9 L117.9,175.1 L116.2,173.5 L115.7,175.1 L118.2,186.0 L127.9,186.3 L131.1,188.7 L131.5,190.9 L137.3,191.5 L142.2,189.2 L142.2,185.6 L140.5,182.4 L143.9,180.9 L141.0,179.9 L140.6,181.1 L138.5,177.5 L140.7,178.0 L142.0,176.6 L139.4,173.8 L142.9,172.9 L143.5,172.0 L142.3,171.4 L145.0,167.5 L146.6,166.6 L149.6,168.0 L151.9,176.0 L156.0,176.2 L160.3,173.5 L164.3,173.3 L165.6,169.0 L168.5,169.5 L168.6,171.3 L170.8,170.9 L174.8,165.7 L171.0,162.0 L177.0,160.0 L179.5,157.3 L182.2,158.7 L182.8,157.2 L184.0,162.6 L186.8,164.3 L184.8,166.1 L188.5,167.4 L190.4,171.4 L190.0,178.6 L186.8,179.4 L187.6,180.9 L191.0,181.7 L196.4,178.6 L198.6,181.1 L203.2,182.4 L206.0,179.2 L201.6,176.2 L202.2,174.3 L209.9,172.1 L208.2,168.9 L208.7,165.6 L210.3,168.0 L213.9,167.3 L217.6,163.2 L220.1,164.3 L223.6,162.1 L226.9,163.2 L227.2,161.8 L231.0,162.3 L234.7,160.2 L236.8,160.7 L236.0,159.1 L239.3,155.4 L245.5,151.8 L253.8,156.4 L259.9,156.1 L259.7,157.6 L261.9,158.0 L264.2,163.1 L262.5,162.8 L261.3,165.1 L269.6,164.7 L270.4,162.6 L270.9,163.8 L276.8,165.5 L275.9,169.0 L272.5,168.9 L274.6,173.3 L276.6,173.2 L275.8,175.4 L277.1,179.2 L280.3,181.8 L281.9,182.5 L286.3,180.2 L291.4,182.8 L295.7,182.4 L296.3,184.2 L297.8,183.4 Z",
        fill: typeColorMap["试验测试/适航物流"],
        labelX: 235.1,
        labelY: 129.6
    },
    {
        ...cityData.find(city => city.cityName === "汉中")!,
        displayName: buildDisplayName("汉中"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "汉中")!),
        ariaLabel: '',
        d: "M161.5,373.1 L152.7,370.8 L149.9,374.0 L140.6,372.3 L139.3,373.7 L136.7,372.8 L123.3,376.5 L117.8,373.0 L117.8,369.7 L119.9,367.0 L110.9,370.6 L109.5,368.5 L107.5,369.1 L108.0,367.0 L104.7,366.5 L103.7,363.7 L102.6,363.5 L101.6,368.1 L91.5,363.5 L90.6,366.2 L89.3,365.8 L88.6,367.2 L88.1,374.7 L81.0,373.6 L82.8,375.0 L79.1,376.0 L77.7,380.0 L74.3,381.2 L73.2,384.6 L68.2,383.1 L66.8,378.4 L62.1,380.2 L57.8,379.7 L52.5,382.6 L50.2,380.5 L47.9,381.2 L49.2,379.6 L46.6,378.5 L43.2,379.8 L40.4,378.8 L32.3,385.9 L31.6,392.2 L24.6,392.3 L27.3,395.3 L26.8,397.1 L29.5,399.2 L37.0,400.7 L39.6,402.8 L39.7,405.5 L38.5,405.6 L37.4,402.9 L35.5,406.2 L37.1,405.9 L37.9,407.9 L36.8,408.4 L36.8,414.9 L33.5,418.1 L31.5,417.4 L20.8,421.4 L17.7,421.7 L13.2,419.2 L12.0,420.0 L14.5,426.8 L15.7,426.7 L16.1,430.6 L17.4,430.3 L18.0,432.1 L25.2,428.6 L28.1,428.1 L28.7,429.1 L31.2,427.9 L31.7,424.7 L39.8,423.3 L42.3,424.5 L42.8,422.8 L47.0,424.8 L47.1,426.4 L45.3,427.2 L48.6,430.9 L57.9,433.7 L62.1,433.7 L66.1,436.9 L68.0,434.4 L70.7,435.0 L75.9,432.7 L80.3,432.6 L84.3,429.8 L87.1,429.8 L87.4,432.2 L92.5,430.5 L95.1,431.8 L103.9,431.5 L106.3,437.8 L104.7,441.2 L107.4,444.7 L111.0,445.6 L113.4,448.6 L115.4,449.4 L118.3,444.3 L122.0,441.4 L125.4,442.0 L126.7,448.5 L128.6,448.1 L130.6,450.6 L138.0,448.8 L141.8,453.7 L144.0,453.2 L148.8,459.9 L150.6,461.1 L152.0,460.4 L158.1,464.3 L159.8,462.6 L159.5,460.5 L163.5,459.3 L166.6,460.1 L168.9,457.8 L164.8,451.2 L166.3,450.6 L165.1,447.6 L168.7,447.9 L174.7,443.9 L172.9,439.6 L169.3,437.4 L173.9,437.0 L173.3,432.9 L171.7,432.4 L172.4,431.1 L169.4,428.1 L165.9,427.5 L162.9,421.7 L165.7,417.8 L166.4,414.0 L163.6,409.1 L164.6,402.2 L162.5,402.6 L159.6,399.5 L163.8,391.1 L166.7,390.8 L167.6,389.3 L167.2,387.4 L161.9,384.2 L161.4,374.8 Z M46.1,428.3 L46.0,428.6 Z",
        fill: typeColorMap["航空制造底盘"],
        labelX: 96.7,
        labelY: 410.1
    },
    {
        ...cityData.find(city => city.cityName === "商洛")!,
        displayName: buildDisplayName("商洛"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "商洛")!),
        ariaLabel: '',
        d: "M227.6,367.1 L225.8,368.3 L226.3,363.6 L219.8,360.6 L217.2,362.9 L212.2,363.8 L207.2,368.3 L212.3,369.3 L213.6,372.1 L212.3,374.5 L209.7,373.7 L206.6,376.6 L205.0,376.3 L206.7,378.4 L202.2,383.2 L196.5,382.5 L192.7,387.7 L192.4,397.1 L197.0,395.6 L198.5,398.5 L201.6,397.9 L205.5,400.2 L212.7,407.2 L220.2,402.0 L224.0,405.2 L229.5,403.2 L235.1,404.7 L236.6,406.6 L242.4,405.6 L246.8,400.6 L252.2,400.7 L252.7,398.5 L259.5,401.0 L266.1,400.1 L277.5,403.4 L284.8,402.3 L289.8,405.2 L294.7,405.2 L296.3,403.9 L302.7,404.5 L306.7,399.6 L308.9,399.9 L309.8,404.7 L311.1,406.0 L313.2,405.3 L316.2,408.8 L317.7,406.7 L323.3,405.2 L323.7,402.7 L329.0,402.6 L331.6,399.6 L333.4,399.6 L333.6,395.6 L335.1,395.2 L333.4,389.1 L335.1,387.2 L333.8,380.7 L324.3,375.8 L320.8,368.0 L318.4,367.9 L314.2,364.8 L310.9,364.8 L309.4,362.7 L314.6,359.2 L311.6,354.1 L309.4,354.7 L309.7,350.2 L312.6,346.7 L300.9,342.0 L300.4,339.1 L304.2,337.4 L302.9,332.2 L291.8,333.3 L284.6,330.9 L278.7,332.0 L275.6,334.6 L277.5,337.2 L275.6,338.4 L276.6,342.1 L275.0,343.2 L273.1,343.9 L272.6,341.9 L270.5,342.7 L265.0,339.3 L263.0,340.8 L263.6,343.0 L262.1,341.4 L260.2,342.1 L260.3,345.2 L264.8,347.0 L262.4,346.8 L260.0,350.4 L255.2,350.0 L253.8,351.7 L249.9,352.3 L247.9,357.2 L252.0,359.6 L251.4,362.2 L246.5,365.0 L234.3,364.5 L231.5,363.1 L228.9,363.9 Z M227.6,367.1 L228.9,363.9 L226.3,363.6 L227.1,367.3 Z M335.1,386.6 L335.1,387.2 Z",
        fill: typeColorMap["工业无人机制造"],
        labelX: 269.2,
        labelY: 373.1
    },
    {
        ...cityData.find(city => city.cityName === "铜川")!,
        displayName: buildDisplayName("铜川"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "铜川")!),
        ariaLabel: '',
        d: "M209.1,277.6 L209.4,278.7 L202.2,280.6 L197.5,285.4 L195.4,288.1 L197.1,290.2 L192.9,291.8 L195.0,291.9 L192.4,295.2 L198.6,304.7 L203.1,305.2 L206.4,309.1 L211.1,308.8 L212.0,307.4 L215.2,308.1 L214.9,304.7 L220.4,304.2 L222.3,302.4 L221.7,300.3 L229.2,297.5 L229.8,295.0 L232.0,294.8 L232.8,291.9 L240.6,292.4 L241.7,293.7 L242.7,292.5 L242.1,288.0 L237.9,288.1 L233.3,283.1 L238.3,281.0 L240.0,278.5 L244.6,277.9 L245.6,274.6 L243.5,271.2 L244.7,270.1 L244.0,268.0 L231.0,267.1 L227.3,263.8 L219.8,265.7 L216.0,272.2 L210.8,277.3 Z",
        fill: typeColorMap["新兴空域/货运无人机"],
        labelX: 221.1,
        labelY: 287.0
    },
    {
        ...cityData.find(city => city.cityName === "宝鸡")!,
        displayName: buildDisplayName("宝鸡"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "宝鸡")!),
        ariaLabel: '',
        d: "M160.0,342.8 L157.8,343.2 L158.1,340.6 L155.5,339.3 L155.7,337.3 L161.5,337.1 L157.2,322.5 L158.1,320.4 L160.2,319.5 L159.3,313.7 L155.4,308.1 L155.6,305.7 L150.1,306.8 L147.9,299.3 L139.3,300.6 L137.3,302.5 L136.2,299.8 L133.4,299.4 L130.6,303.0 L118.8,301.3 L113.0,304.8 L109.5,301.0 L106.0,300.1 L104.8,296.3 L100.7,296.0 L99.4,293.7 L83.3,291.6 L80.2,293.7 L73.3,292.8 L72.0,296.1 L70.1,296.5 L70.9,298.0 L69.8,298.9 L71.8,304.0 L74.0,305.8 L75.2,311.2 L68.4,314.9 L67.4,316.3 L68.9,318.7 L66.2,317.9 L59.9,322.3 L61.5,323.0 L61.1,325.9 L70.1,325.6 L76.6,328.9 L78.8,333.2 L83.5,334.6 L81.9,336.6 L82.8,338.6 L80.3,341.9 L72.3,339.1 L70.6,341.2 L70.5,342.2 L73.8,342.0 L75.7,347.4 L74.3,349.5 L70.9,350.0 L69.4,357.7 L65.6,361.4 L66.6,363.9 L69.3,363.4 L70.4,365.1 L68.5,368.4 L70.1,370.2 L69.8,373.2 L72.8,373.9 L76.4,380.7 L79.4,377.4 L79.1,376.0 L82.8,375.0 L81.0,373.6 L88.1,374.7 L88.6,367.2 L89.3,365.8 L90.6,366.2 L91.5,363.5 L101.6,368.1 L102.6,363.5 L103.7,363.7 L104.7,366.5 L108.0,367.0 L107.5,369.1 L109.5,368.5 L110.9,370.6 L119.9,367.0 L117.8,369.7 L117.8,373.0 L123.3,376.5 L136.7,372.8 L139.3,373.7 L140.6,372.3 L138.9,370.1 L141.3,365.1 L141.7,360.4 L147.3,356.4 L149.4,357.6 L153.0,356.2 L155.4,357.0 L155.0,353.7 L158.4,350.1 L160.1,343.9 Z",
        fill: typeColorMap["材料/配套/应用培育"],
        labelX: 107.8,
        labelY: 335.3
    },
    {
        ...cityData.find(city => city.cityName === "渭南")!,
        displayName: buildDisplayName("渭南"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "渭南")!),
        ariaLabel: '',
        d: "M300.3,332.2 L296.2,325.9 L298.8,323.6 L296.6,323.0 L297.3,321.1 L292.4,320.4 L289.0,317.0 L288.6,304.7 L293.9,297.4 L297.0,289.9 L297.0,283.0 L301.4,278.6 L305.1,269.5 L310.7,260.8 L307.2,247.9 L299.2,250.4 L296.8,253.5 L291.6,256.2 L284.7,256.3 L282.9,258.3 L288.6,260.7 L291.7,264.6 L291.1,266.3 L288.1,265.8 L288.6,267.9 L280.3,274.0 L276.0,273.9 L275.0,272.3 L274.2,273.8 L269.4,273.7 L264.3,271.8 L257.5,273.8 L248.7,271.8 L244.6,277.9 L240.0,278.5 L238.3,281.0 L233.3,283.1 L237.9,288.1 L242.1,288.0 L242.7,292.5 L241.7,293.7 L240.6,292.4 L232.8,291.9 L232.0,294.8 L229.8,295.0 L229.2,297.5 L221.7,300.3 L222.3,302.4 L220.4,304.2 L214.9,304.7 L215.2,308.1 L219.4,312.2 L218.5,315.0 L219.5,316.0 L220.8,314.5 L233.5,316.0 L240.8,312.7 L243.0,323.8 L239.6,325.2 L239.6,328.8 L243.7,333.1 L243.4,338.7 L247.3,341.2 L259.5,342.3 L260.8,343.7 L260.2,342.1 L262.1,341.4 L263.6,343.0 L263.0,340.8 L265.0,339.3 L270.5,342.7 L272.6,341.9 L273.1,343.9 L276.6,342.1 L275.6,338.4 L277.5,337.2 L275.6,334.6 L278.7,332.0 L284.6,330.9 L291.8,333.3 L297.9,332.3 Z",
        fill: typeColorMap["通航试飞/智造培育"],
        labelX: 264.2,
        labelY: 300.2
    },
    {
        ...cityData.find(city => city.cityName === "延安")!,
        displayName: buildDisplayName("延安"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "延安")!),
        ariaLabel: '',
        d: "M307.2,247.9 L307.3,246.6 L305.0,246.4 L305.2,240.8 L301.5,231.6 L303.0,223.0 L302.0,220.2 L303.9,214.6 L302.8,212.9 L304.5,210.8 L304.5,208.3 L304.2,205.6 L298.2,199.8 L299.0,198.7 L300.5,199.6 L301.5,196.9 L299.8,197.2 L300.4,195.7 L297.6,194.1 L299.7,192.7 L299.9,189.4 L297.1,187.8 L299.0,187.2 L300.0,183.4 L299.6,182.5 L296.3,184.2 L295.7,182.4 L291.4,182.8 L286.3,180.2 L281.9,182.5 L280.3,181.8 L277.1,179.2 L275.8,175.4 L276.6,173.2 L274.6,173.3 L272.5,168.9 L275.9,169.0 L276.8,165.5 L270.9,163.8 L270.4,162.6 L269.6,164.7 L261.3,165.1 L262.5,162.8 L264.2,163.1 L261.9,158.0 L259.7,157.6 L259.9,156.1 L253.8,156.4 L245.5,151.8 L239.3,155.4 L236.0,159.1 L236.8,160.7 L234.7,160.2 L231.0,162.3 L227.2,161.8 L226.9,163.2 L223.6,162.1 L220.1,164.3 L217.6,163.2 L213.9,167.3 L210.3,168.0 L208.7,165.6 L208.2,168.9 L209.9,172.1 L202.2,174.3 L201.6,176.2 L206.0,179.2 L203.2,182.4 L198.6,181.1 L196.4,178.6 L191.0,181.7 L187.6,180.9 L186.8,179.4 L190.0,178.6 L190.4,171.4 L188.5,167.4 L184.8,166.1 L186.8,164.3 L184.0,162.6 L182.8,157.2 L182.2,158.7 L179.5,157.3 L177.0,160.0 L171.0,162.0 L174.8,165.7 L170.8,170.9 L168.6,171.3 L168.5,169.5 L165.6,169.0 L164.3,173.3 L160.3,173.5 L156.0,176.2 L151.9,176.0 L149.6,168.0 L146.6,166.6 L145.0,167.5 L142.3,171.4 L143.5,172.0 L142.9,172.9 L139.4,173.8 L142.0,176.6 L140.7,178.0 L138.5,177.5 L140.6,181.1 L141.0,179.9 L143.9,180.9 L140.5,182.4 L142.2,185.6 L142.2,189.2 L139.2,190.7 L152.9,195.4 L154.7,200.9 L157.2,201.2 L158.6,199.4 L159.7,201.5 L158.5,202.1 L161.1,204.5 L163.0,203.5 L163.8,205.0 L167.9,206.4 L169.9,202.6 L171.4,202.5 L170.3,203.9 L171.0,206.0 L179.4,207.4 L181.8,213.2 L187.4,214.7 L188.2,211.6 L194.5,214.0 L196.4,216.9 L196.1,224.5 L200.0,231.2 L196.7,242.1 L192.7,242.2 L187.5,246.8 L189.2,249.6 L188.9,259.1 L189.9,262.4 L194.7,266.2 L203.2,269.3 L205.3,275.6 L207.2,275.5 L209.1,277.6 L212.3,276.5 L219.8,265.7 L227.3,263.8 L231.0,267.1 L244.0,268.0 L244.7,270.1 L243.5,271.2 L245.7,276.9 L248.7,271.8 L257.5,273.8 L264.3,271.8 L269.4,273.7 L274.2,273.8 L275.0,272.3 L276.0,273.9 L280.3,274.0 L288.6,267.9 L288.1,265.8 L291.1,266.3 L291.7,264.6 L288.6,260.7 L282.9,258.3 L284.7,256.3 L291.6,256.2 L296.8,253.5 L299.2,250.4 L304.9,248.3 Z",
        fill: typeColorMap["应急巡检/能源场景"],
        labelX: 224.0,
        labelY: 205.4
    },
    {
        ...cityData.find(city => city.cityName === "咸阳")!,
        displayName: buildDisplayName("咸阳"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "咸阳")!),
        ariaLabel: '',
        d: "M147.9,299.3 L150.1,306.8 L155.6,305.7 L155.4,308.1 L159.3,313.7 L160.2,319.5 L158.1,320.4 L157.2,322.5 L161.5,337.1 L155.7,337.3 L155.5,339.3 L158.1,340.6 L157.8,343.2 L163.4,342.6 L177.6,344.7 L185.7,344.1 L196.3,340.6 L198.8,342.2 L199.3,340.1 L204.9,338.8 L205.3,335.1 L214.5,331.3 L215.2,324.5 L214.1,323.1 L224.9,321.7 L224.9,318.8 L226.9,315.7 L220.8,314.5 L219.5,316.0 L218.5,315.0 L219.4,312.2 L215.2,308.1 L212.0,307.4 L211.1,308.8 L206.4,309.1 L203.1,305.2 L198.6,304.7 L192.4,295.2 L195.0,291.9 L192.9,291.8 L197.1,290.2 L195.4,288.1 L202.2,280.6 L209.4,278.7 L207.2,275.5 L205.3,275.6 L203.2,269.3 L194.7,266.2 L193.8,268.4 L195.2,273.3 L194.3,278.4 L191.5,280.7 L190.1,280.0 L186.9,281.7 L178.5,280.2 L172.3,282.8 L169.7,279.8 L161.2,282.9 L155.4,283.4 L156.1,282.5 L154.7,282.1 L150.6,282.8 L143.5,279.5 L141.8,280.1 L143.0,282.1 L138.0,283.7 L141.8,287.9 L142.2,291.0 L146.8,295.8 L149.5,296.3 L150.1,298.5 Z",
        fill: typeColorMap["试飞/运营服务"],
        labelX: 183.1,
        labelY: 305.3
    },
    {
        ...cityData.find(city => city.cityName === "安康")!,
        displayName: buildDisplayName("安康"),
        tags: buildDisplayTags(cityData.find(city => city.cityName === "安康")!),
        ariaLabel: '',
        d: "M242.4,405.6 L236.6,406.6 L235.1,404.7 L229.5,403.2 L224.0,405.2 L220.2,402.0 L212.7,407.2 L205.5,400.2 L201.6,397.9 L198.5,398.5 L197.0,395.6 L192.4,397.1 L192.7,387.7 L195.3,385.3 L194.9,383.4 L202.2,383.2 L206.7,378.4 L205.0,376.3 L206.6,376.6 L209.7,373.7 L212.3,374.5 L213.6,372.1 L212.3,369.3 L207.8,369.1 L207.4,366.9 L203.8,367.9 L202.5,365.5 L196.3,365.4 L192.5,369.9 L186.7,367.6 L182.0,369.9 L178.6,368.2 L172.0,372.1 L161.5,373.1 L161.9,384.2 L167.2,387.4 L167.6,389.3 L166.7,390.8 L163.8,391.1 L159.6,399.5 L162.5,402.6 L164.6,402.2 L163.6,409.1 L166.4,414.0 L165.7,417.8 L162.9,421.7 L165.9,427.5 L169.4,428.1 L172.4,431.1 L171.7,432.4 L173.3,432.9 L173.9,437.0 L169.3,437.4 L172.9,439.6 L174.6,442.6 L174.7,443.9 L168.7,447.9 L165.1,447.6 L166.3,450.6 L164.8,451.2 L168.9,457.8 L167.5,459.0 L168.8,459.9 L172.8,456.9 L176.6,459.4 L185.9,457.1 L188.0,458.6 L188.2,461.2 L190.5,462.6 L198.1,466.9 L202.0,467.1 L202.3,468.6 L211.1,473.8 L216.0,474.1 L226.5,480.2 L228.2,483.6 L232.7,484.5 L233.2,485.9 L231.6,486.5 L233.2,489.4 L251.0,488.9 L252.1,487.9 L251.3,485.2 L254.0,483.9 L250.9,478.7 L253.6,475.1 L251.1,471.4 L253.1,466.7 L251.0,463.5 L252.0,461.3 L248.9,459.8 L245.7,455.4 L247.5,447.6 L251.1,442.8 L253.9,441.3 L252.9,438.3 L269.9,438.3 L276.8,440.9 L280.3,438.7 L280.1,437.1 L284.8,438.2 L287.2,436.0 L284.2,432.6 L284.5,428.1 L282.6,427.5 L283.5,426.0 L281.8,424.7 L274.5,421.2 L266.8,419.8 L264.0,421.6 L261.4,419.8 L263.2,410.6 L256.9,407.7 L250.4,408.1 L244.1,406.3 Z",
        fill: typeColorMap["场景应用培育"],
        labelX: 211.9,
        labelY: 424.0
    },
].map(city => ({ ...city, ariaLabel: buildAriaLabel(city) }));

const yanglingNode = cityData.find(city => city.cityName === '杨凌')!;
const yanglingTags = buildDisplayTags(yanglingNode);
const activeCity = ref<CityRegion | null>(cityRegions[0]);

function setActiveCity(city: CityRegion) {
    activeCity.value = city;
}

function clearActiveCity() {
    activeCity.value = null;
}
</script>

<style scoped lang="scss">
.shaanxi-map-card {
    display: grid;
    grid-template-columns: minmax(180px, 0.74fr) minmax(260px, 1fr);
    gap: 22px;
    align-items: center;
    margin: 18px 0 24px;
    padding: 22px;
    border: 1px solid #d6e6f7;
    border-radius: 18px;
    background: linear-gradient(135deg, rgba(239, 247, 255, 0.96), rgba(255, 255, 255, 0.92));
    box-shadow: 0 18px 42px rgba(30, 86, 154, 0.12);
}

.map-copy {
    align-self: start;
}

.map-kicker {
    margin: 0 0 8px;
    color: #0a4388;
    font-size: 18px;
    font-weight: 900;
    line-height: 1.45;
}

.map-summary {
    margin: 0;
    color: #475569;
    font-size: 14px;
    font-weight: 700;
    line-height: 1.7;
}

.yangling-note {
    margin: 12px 0 0;
    padding: 12px 14px;
    border: 1px solid #bfdbfe;
    border-left: 4px solid #93c5fd;
    border-radius: 12px;
    background: rgba(239, 246, 255, 0.9);
    color: #1e3a5f;
}

.yangling-note strong,
.yangling-note span {
    display: block;
}

.yangling-note strong {
    margin-bottom: 6px;
    color: #0a4388;
    font-size: 14px;
    font-weight: 900;
}

.yangling-note span {
    font-size: 13px;
    font-weight: 700;
    line-height: 1.6;
}

.yangling-note ul {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 10px 0 0;
    padding: 0;
    list-style: none;
}

.yangling-note li {
    padding: 3px 8px;
    border-radius: 999px;
    background: #dbeafe;
    color: #0f5bb5;
    font-size: 12px;
    font-weight: 900;
}

.map-stage {
    position: relative;
    min-height: 440px;
}

.map-svg {
    display: block;
    width: min(100%, 360px);
    height: auto;
    margin: 0 auto;
    overflow: visible;
}

.map-shadow path {
    fill: rgba(15, 70, 145, 0.18);
    transform: translate(7px, 9px);
}

.city-region {
    stroke: #ffffff;
    stroke-linejoin: round;
    stroke-width: 1.8;
    cursor: pointer;
    filter: drop-shadow(0 7px 12px rgba(17, 66, 133, 0.16));
    transition: fill 180ms ease, filter 180ms ease, transform 180ms ease;
}

.city-region:hover,
.city-region:focus-visible,
.city-region.active {
    fill: #60a5fa;
    filter: drop-shadow(0 10px 16px rgba(21, 91, 176, 0.26));
    outline: none;
    transform: translateY(-2px);
}

.city-region:focus-visible {
    stroke: #0b3b78;
    stroke-width: 2.4;
}

.city-labels text {
    fill: #ffffff;
    font-size: 12px;
    font-weight: 900;
    paint-order: stroke;
    pointer-events: none;
    stroke: rgba(7, 45, 96, 0.48);
    stroke-width: 2.8px;
    text-anchor: middle;
}

.map-tooltip {
    position: absolute;
    right: 4px;
    bottom: 10px;
    width: min(270px, calc(100% - 18px));
    padding: 14px 16px;
    border: 1px solid rgba(191, 219, 254, 0.95);
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.97);
    box-shadow: 0 14px 34px rgba(15, 45, 82, 0.18);
    color: #0f172a;
}

.map-tooltip strong {
    display: block;
    margin-bottom: 8px;
    color: #0a4388;
    font-size: 17px;
    font-weight: 900;
}

.map-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 8px;
}

.map-badges span {
    padding: 3px 8px;
    border-radius: 999px;
    background: #dbeafe;
    color: #0a4388;
    font-size: 12px;
    font-weight: 900;
}

.map-badges .scene-tag {
    border: 1px solid #93c5fd;
    background: #eff6ff;
    color: #1d4ed8;
}

.map-tooltip > span {
    display: block;
    color: #334155;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.55;
}

.map-tooltip ul {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 10px 0 0;
    padding: 0;
    list-style: none;
}

.map-tooltip li {
    padding: 3px 8px;
    border-radius: 999px;
    background: #eef6ff;
    color: #0f5bb5;
    font-size: 12px;
    font-weight: 900;
}

@media (max-width: 720px) {
    .shaanxi-map-card {
        grid-template-columns: 1fr;
        padding: 18px;
    }

    .map-stage {
        min-height: 390px;
    }

    .map-svg {
        width: min(100%, 300px);
    }

    .map-tooltip {
        position: static;
        width: auto;
        margin-top: 10px;
    }
}
</style>
