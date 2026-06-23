<template>
    <div class="tdr-page">
        <header class="tdr-nav">
            <button type="button" class="tdr-nav-brand" @click="backToHome">无人机专业大数据平台</button>
            <nav class="tdr-nav-links" aria-label="页面导航">
                <RouterLink to="/admin/drone_data_platform">首页</RouterLink>
                <RouterLink to="/admin/drone_data_platform_talent_demand_report">报告正文</RouterLink>
            </nav>
        </header>

        <div class="tdr-body">
            <div class="tdr-topbar">
                <button type="button" class="tdr-back-home" @click="backToHome">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                        <path d="M19 12H5M12 19l-7-7 7-7" stroke-linecap="round" stroke-linejoin="round" />
                    </svg>
                    返回首页
                </button>
            </div>

            <header class="tdr-hero">
                <h1 class="tdr-hero-title">人才需求调研报告</h1>
                <p class="tdr-hero-sub">
                    基于全国院校数据与行业调研，AI 智能生成专业人才需求分析报告
                </p>
                <div class="tdr-hero-tags">
                    <span
                        v-for="tag in heroTags"
                        :key="tag.text"
                        class="tdr-hero-tag"
                        :class="`tdr-hero-tag--${tag.variant}`"
                    >
                        {{ tag.text }}
                    </span>
                </div>
            </header>

            <section class="tdr-card">
                <div class="tdr-card-head">
                    <div class="tdr-card-head-line" />
                    <span class="tdr-card-head-text">配置报告参数</span>
                    <div class="tdr-card-head-line" />
                </div>

                <div class="tdr-form">
                    <div class="tdr-field">
                        <div class="tdr-field-head">
                            <svg class="tdr-field-icon tdr-field-icon--indigo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                                <path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z" />
                                <path d="M22 10v6" />
                                <path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5" />
                            </svg>
                            <span class="tdr-field-label">选择学历层次</span>
                        </div>
                        <div class="tdr-segment">
                            <button
                                v-for="item in gradeOptions"
                                :key="item.value"
                                type="button"
                                class="tdr-segment-btn"
                                :class="{ 'tdr-segment-btn--active': selectedGrade === item.value }"
                                @click="onGradeChange(item.value)"
                            >
                                <span class="tdr-segment-btn-shine" />
                                <span class="tdr-segment-btn-text">{{ item.label }}</span>
                            </button>
                        </div>
                    </div>

                    <div class="tdr-field-row">
                        <div class="tdr-field tdr-field--half">
                            <div class="tdr-field-head">
                                <svg class="tdr-field-icon tdr-field-icon--indigo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                                    <path d="M12 7v14" />
                                    <path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z" />
                                </svg>
                                <span class="tdr-field-label">选择专业</span>
                            </div>
                            <el-select
                                v-model="selectedMajorId"
                                class="tdr-select"
                                :class="{ 'tdr-select--placeholder': selectedMajorId == null }"
                                placeholder="请选择专业"
                                filterable
                                clearable
                                :loading="majorsLoading"
                                :disabled="majorsLoading || !majors.length"
                            >
                                <el-option
                                    v-for="m in majors"
                                    :key="m.id"
                                    :label="m.title"
                                    :value="m.id"
                                />
                            </el-select>
                        </div>
                        <div class="tdr-field tdr-field--half">
                            <div class="tdr-field-head">
                                <svg class="tdr-field-icon tdr-field-icon--violet" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                                    <path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0" />
                                    <circle cx="12" cy="10" r="3" />
                                </svg>
                                <span class="tdr-field-label">选择地区</span>
                            </div>
                            <div class="tdr-region-selects">
                                <el-select
                                    v-model="selectedProvince"
                                    class="tdr-select"
                                    :class="{ 'tdr-select--placeholder': !selectedProvince }"
                                    placeholder="省"
                                    filterable
                                    clearable
                                    :loading="provincesLoading"
                                    @change="onProvinceChange"
                                >
                                    <el-option
                                        v-for="opt in filteredProvinceOptions"
                                        :key="opt.value"
                                        :label="opt.shortLabel"
                                        :value="opt.value"
                                    />
                                </el-select>
                                <el-select
                                    v-model="selectedCity"
                                    class="tdr-select"
                                    :class="{ 'tdr-select--placeholder': !selectedCity }"
                                    placeholder="市"
                                    filterable
                                    clearable
                                    :disabled="!selectedProvince"
                                    :loading="citiesLoading"
                                >
                                    <el-option
                                        v-for="opt in cityOptions"
                                        :key="opt.value"
                                        :label="opt.shortLabel"
                                        :value="opt.value"
                                    />
                                </el-select>
                                <el-select
                                    v-model="selectedArea"
                                    class="tdr-select tdr-select--readonly"
                                    :class="{ 'tdr-select--placeholder': selectedArea === '全国' }"
                                    placeholder="地区"
                                    disabled
                                >
                                    <el-option :label="selectedArea" :value="selectedArea" />
                                </el-select>
                            </div>
                            <p v-if="regionValidationMessage" class="tdr-field-hint tdr-field-hint--warning">
                                {{ regionValidationMessage }}
                            </p>
                        </div>
                    </div>

                    <div class="tdr-field tdr-field--positions">
                        <div class="tdr-field-head">
                            <svg class="tdr-field-icon tdr-field-icon--indigo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                                <rect width="20" height="14" x="2" y="7" rx="2" ry="2" />
                                <path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" />
                            </svg>
                            <span class="tdr-field-label">重点关注岗位</span>
                            <span class="tdr-position-count" :class="{ 'tdr-position-count--full': selectedPositionCount >= MAX_SELECTED_POSITION_COUNT }">
                                已选 {{ selectedPositionCount }}/{{ MAX_SELECTED_POSITION_COUNT }}
                            </span>
                        </div>
                        <div v-if="positionsLoading" class="tdr-hint">岗位加载中…</div>
                        <template v-else>
                            <el-cascader
                                v-model="selectedPositionPaths"
                                class="tdr-position-cascader"
                                :options="positionTreeOptions"
                                :props="positionCascaderProps"
                                placeholder="请选择准确岗位"
                                clearable
                                filterable
                                :show-all-levels="false"
                                :disabled="!positionTreeOptions.length"
                                @change="onPositionPathsChange"
                            >
                                <template #default="{ data }">
                                    <span
                                        class="tdr-position-option"
                                        :class="{
                                            'tdr-position-option--branch': hasPositionOptionChildren(data),
                                            'tdr-position-option--included': data.includedByParent
                                        }"
                                    >
                                        <span class="tdr-position-option-label">{{ data.label }}</span>
                                        <span v-if="data.includedByParent" class="tdr-position-option-lock">已包含</span>
                                    </span>
                                </template>
                            </el-cascader>
                            <div class="tdr-position-progress" aria-label="三级岗位选择进度">
                                <span class="tdr-position-progress-bar" :style="{ width: `${selectedPositionProgress}%` }"></span>
                            </div>
                        </template>
                    </div>

                </div>

                <button
                    type="button"
                    class="tdr-generate"
                    :class="{ 'tdr-generate--ready': canGenerate }"
                    :disabled="!canGenerate"
                    @click="generateReport"
                >
                    <span class="tdr-generate-shine" />
                    <span class="tdr-generate-inner">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                            <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z" />
                            <path d="M20 3v4M22 5h-4M4 17v2M5 18H3" />
                        </svg>
                        <span>{{ canGenerate ? 'AI 生成报告' : '请完善上方选项' }}</span>
                    </span>
                </button>
                <p class="tdr-footnote">
                    {{ canGenerate ? '报告基于实时数据生成，预计耗时 10–30 秒' : generateDisabledHint }}
                </p>
            </section>

            <div class="tdr-stats">
                <div v-for="item in bottomStats" :key="item.label" class="tdr-stat">
                    <div class="tdr-stat-top">
                        <span class="tdr-stat-icon" :class="`tdr-stat-icon--${item.variant}`">
                            <svg v-if="item.variant === 'indigo'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                                <line x1="18" x2="18" y1="20" y2="10" />
                                <line x1="12" x2="12" y1="20" y2="4" />
                                <line x1="6" x2="6" y1="20" y2="14" />
                            </svg>
                            <svg v-else-if="item.variant === 'violet'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                                <path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z" />
                                <path d="M22 10v6" />
                                <path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5" />
                            </svg>
                            <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                                <path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0" />
                                <circle cx="12" cy="10" r="3" />
                            </svg>
                        </span>
                        <span class="tdr-stat-val">{{ item.value }}</span>
                    </div>
                    <span class="tdr-stat-lbl">{{ item.label }}</span>
                </div>
            </div>
        </div>
    </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { RouterLink, useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import { clawMajorSelect, type ClawMajorSelectRow } from '@/app/api/claw/major';
import { getPolicyContentBaseUrl } from '@/talent-demand-report/policyContentApi';

const REPORT_PATH = '/admin/drone_data_platform_talent_demand_report';
const HOME_PATH = '/admin/drone_data_platform';
const REPORT_SELECTION_STORAGE_KEY = 'talent-demand-report.selection.v1';

const GRADE_OPTIONS = [
    { value: '1', label: '本科' },
    { value: '2', label: '职本' },
    { value: '3', label: '高职' },
    { value: '4', label: '中职' },
    { value: '5', label: '技工' }
] as const;
const GRADE_TO_SCHOOL_LEVEL: Record<string, string> = {
    '1': '普通本科',
    '2': '职业本科',
    '3': '高职专科',
    '4': '中等职业学校',
    '5': '技工'
};
const heroTags = [
    { text: '实时数据', variant: 'indigo' },
    { text: '智能分析', variant: 'violet' },
    { text: '一键生成', variant: 'amber' }
] as const;

const AREA_OPTIONS = ['全国', '华北', '东北', '华东', '华中', '华南', '西南', '西北'] as const;
type AreaOption = typeof AREA_OPTIONS[number];
const AREA_PROVINCE_MAP: Record<Exclude<AreaOption, '全国'>, string[]> = {
    华北: ['北京市', '天津市', '河北省', '山西省', '内蒙古自治区'],
    东北: ['辽宁省', '吉林省', '黑龙江省'],
    华东: ['上海市', '江苏省', '浙江省', '安徽省', '福建省', '山东省'],
    华中: ['河南省', '湖北省', '湖南省', '江西省'],
    华南: ['广东省', '广西壮族自治区', '海南省'],
    西南: ['重庆市', '四川省', '贵州省', '云南省', '西藏自治区'],
    西北: ['陕西省', '甘肃省', '青海省', '宁夏回族自治区', '新疆维吾尔自治区']
};
const PROVINCE_AREA_MAP = Object.entries(AREA_PROVINCE_MAP).reduce<Record<string, AreaOption>>((map, [area, provinces]) => {
    provinces.forEach((province) => {
        map[province] = area as AreaOption;
    });
    return map;
}, {});

interface ProvinceOption {
    value: string;
    shortLabel: string;
}

type RegionApiItem = string | { name?: string; province?: string; city?: string; district?: string; value?: string };

interface ClawPositionManageRow {
    id: number;
    title: string;
    level: number;
    parent_id?: number;
}

interface PositionCascaderOption {
    value: number;
    label: string;
    disabled?: boolean;
    includedByParent?: boolean;
    children?: PositionCascaderOption[];
}

interface HomeSummaryData {
    job_positions?: number;
    graduate_prev_year_total?: number;
    school_province_count?: number;
}

const router = useRouter();

const gradeOptions = GRADE_OPTIONS;
const majors = ref<ClawMajorSelectRow[]>([]);
const majorsLoading = ref(true);
const selectedMajorId = ref<number | null>(null);
const selectedGrade = ref<string>(GRADE_OPTIONS[0].value);

const selectedArea = ref<AreaOption>('全国');
const provinceOptions = ref<ProvinceOption[]>([]);
const cityOptions = ref<ProvinceOption[]>([]);
const provincesLoading = ref(false);
const citiesLoading = ref(false);
const selectedProvince = ref('');
const selectedCity = ref('');

const positionRows = ref<ClawPositionManageRow[]>([]);
const positionsLoading = ref(false);
const selectedPositionPaths = ref<number[][]>([]);
const selectedL1Ids = ref<number[]>([]);
const selectedL2Ids = ref<number[]>([]);
const selectedL3Ids = ref<number[]>([]);
const MAX_SELECTED_POSITION_COUNT = 10;
const positionCascaderProps = {
    multiple: true,
    checkStrictly: false,
    emitPath: true,
    value: 'value',
    label: 'label',
    children: 'children'
};

const homeSummary = ref<HomeSummaryData | null>(null);

const selectedGradeLabel = computed(() =>
    GRADE_OPTIONS.find((item) => item.value === selectedGrade.value)?.label || ''
);

const filteredProvinceOptions = computed(() => {
    if (provinceOptions.value.length) return provinceOptions.value;
    const fallback = Object.values(AREA_PROVINCE_MAP).flat();
    return Array.from(new Set(fallback)).map((name) => ({ value: name, shortLabel: cleanProvinceToolbarLabel(name) }));
});

const l1Positions = computed(() =>
    positionRows.value.filter((row) => Number(row.level || 0) === 1)
);

const l2Positions = computed(() => {
    const rows = positionRows.value.filter((row) => Number(row.level || 0) === 2);
    if (!selectedL1Ids.value.length) return rows;
    const parentIds = new Set(selectedL1Ids.value);
    return rows.filter((row) => parentIds.has(Number(row.parent_id || 0)));
});

const l3Positions = computed(() => {
    const rows = positionRows.value.filter((row) => Number(row.level || 0) === 3);
    if (selectedL2Ids.value.length) {
        const parentIds = new Set(selectedL2Ids.value);
        return rows.filter((row) => parentIds.has(Number(row.parent_id || 0)));
    }
    if (selectedL1Ids.value.length) {
        const l2Ids = new Set(l2Positions.value.map((row) => Number(row.id || 0)));
        return rows.filter((row) => l2Ids.has(Number(row.parent_id || 0)));
    }
    return rows;
});

const positionParentMap = computed(() => {
    const map = new Map<number, number>();
    positionRows.value.forEach((row) => {
        const id = Number(row.id || 0);
        const parentId = Number(row.parent_id || 0);
        if (id && parentId) map.set(id, parentId);
    });
    return map;
});

const positionChildrenMap = computed(() => {
    const map = new Map<number, ClawPositionManageRow[]>();
    positionRows.value.forEach((row) => {
        const parentId = Number(row.parent_id || 0);
        if (!parentId) return;
        const rows = map.get(parentId) || [];
        rows.push(row);
        map.set(parentId, rows);
    });
    return map;
});

const selectedParentPositionIds = computed(() => {
    const ids = new Set<number>();
    selectedPositionPaths.value.forEach((path) => {
        const id = path[path.length - 1];
        if (id && (positionChildrenMap.value.get(id)?.length || 0) > 0) ids.add(id);
    });
    return ids;
});

const parentIncludedPositionIds = computed(() => {
    const ids = new Set<number>();
    const visitChildren = (parentId: number) => {
        (positionChildrenMap.value.get(parentId) || []).forEach((child) => {
            const childId = Number(child.id || 0);
            if (!childId || ids.has(childId)) return;
            ids.add(childId);
            visitChildren(childId);
        });
    };
    selectedParentPositionIds.value.forEach((id) => visitChildren(id));
    return ids;
});

const selectedPositionLeafIds = computed(() =>
    selectedL3Ids.value
);
const selectedPositionCount = computed(() => selectedL3Ids.value.length);
const selectedPositionProgress = computed(() =>
    Math.min(100, Math.round((selectedPositionCount.value / MAX_SELECTED_POSITION_COUNT) * 100))
);

const effectiveSelectedL2Ids = computed(() => {
    const ids = new Set<number>(selectedL2Ids.value);
    const selectedParentIds = new Set(selectedParentPositionIds.value);
    positionRows.value.forEach((row) => {
        if (Number(row.level || 0) !== 2) return;
        const rowId = Number(row.id || 0);
        let parentId = Number(row.parent_id || 0);
        while (parentId) {
            if (selectedParentIds.has(parentId)) {
                ids.add(rowId);
                return;
            }
            parentId = positionParentMap.value.get(parentId) || 0;
        }
    });
    return Array.from(ids);
});

const positionTreeOptions = computed<PositionCascaderOption[]>(() => {
    const l2ByParent = new Map<number, ClawPositionManageRow[]>();
    const l3ByParent = new Map<number, ClawPositionManageRow[]>();
    positionRows.value.forEach((row) => {
        const level = Number(row.level || 0);
        const parentId = Number(row.parent_id || 0);
        if (level === 2) {
            const rows = l2ByParent.get(parentId) || [];
            rows.push(row);
            l2ByParent.set(parentId, rows);
        } else if (level === 3) {
            const rows = l3ByParent.get(parentId) || [];
            rows.push(row);
            l3ByParent.set(parentId, rows);
        }
    });
    return l1Positions.value.map((l1) => ({
        value: l1.id,
        label: l1.title,
        children: (l2ByParent.get(l1.id) || []).map((l2) => {
            const l2Included = parentIncludedPositionIds.value.has(l2.id);
            return {
                value: l2.id,
                label: l2.title,
                disabled: l2Included,
                includedByParent: l2Included,
                children: (l3ByParent.get(l2.id) || []).map((l3) => {
                    const l3Included = parentIncludedPositionIds.value.has(l3.id);
                    return {
                        value: l3.id,
                        label: l3.title,
                        disabled: l3Included,
                        includedByParent: l3Included
                    };
                })
            };
        })
    }));
});

const effectiveSelectedL3Ids = computed(() => {
    const ids = new Set<number>();
    const explicitlySelectedIds = new Set(selectedPositionLeafIds.value);
    positionRows.value.forEach((row) => {
        const rowId = Number(row.id || 0);
        if (!rowId || !explicitlySelectedIds.has(rowId)) return;
        if (Number(row.level || 0) === 3) ids.add(rowId);
    });
    const selectedParentIds = new Set(selectedParentPositionIds.value);
    positionRows.value.forEach((row) => {
        if (Number(row.level || 0) !== 3) return;
        const rowId = Number(row.id || 0);
        let parentId = Number(row.parent_id || 0);
        while (parentId) {
            if (selectedParentIds.has(parentId)) {
                ids.add(rowId);
                return;
            }
            parentId = positionParentMap.value.get(parentId) || 0;
        }
    });
    return Array.from(ids);
});

const selectedMajorTitle = computed(() => {
    const hit = majors.value.find((m) => m.id === selectedMajorId.value);
    return hit?.title || '';
});

const selectedRegionLabel = computed(() => {
    if (selectedCity.value) return cleanProvinceToolbarLabel(selectedCity.value);
    if (selectedProvince.value) {
        return cleanProvinceToolbarLabel(selectedProvince.value);
    }
    if (selectedArea.value && selectedArea.value !== '全国') return selectedArea.value;
    return '全国';
});

const focusPositionTitle = computed(() => {
    return selectedPositionLeafIds.value
        .map((id) => positionRows.value.find((row) => Number(row.id || 0) === id)?.title || '')
        .filter(Boolean)
        .join('、');
});

const summaryText = computed(() => {
    const region = selectedRegionLabel.value;
    const major = selectedMajorTitle.value || '未选择专业';
    const gradeLabel = selectedGradeLabel.value;
    const focus = focusPositionTitle.value;
    const focusPart = focus ? `，重点关注岗位：${focus}` : '';
    return `将生成 ${region} 地区「${major}」（${gradeLabel}）人才需求调研报告${focusPart}`;
});

const regionValidationMessage = computed(() => {
    return '';
});

const canGenerate = computed(() => selectedMajorId.value != null && !regionValidationMessage.value);

const generateDisabledHint = computed(() => {
    if (!selectedMajorId.value) return '请选择学历层次、专业和地区后生成报告';
    return regionValidationMessage.value || '请完善上方选项后生成报告';
});

const bottomStats = computed(() => {
    const s = homeSummary.value;
    const intZh = (n: number) => new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 0 }).format(Math.max(0, Math.round(n)));
    const formatWan = (n: number) => {
        if (!n) return '—';
        if (n >= 10000) return `${(n / 10000).toFixed(1).replace(/\.0$/, '')}万`;
        return intZh(n);
    };
    return [
        { value: s?.job_positions ? `${intZh(s.job_positions)}+` : '320+', label: '调研企业', variant: 'indigo' },
        { value: s ? formatWan(s.graduate_prev_year_total) : '10.1万', label: '年需求人才', variant: 'violet' },
        { value: s ? String(s.school_province_count || 31) : '31', label: '覆盖省份', variant: 'amber' }
    ];
});

function resetPositionSelection() {
    selectedL1Ids.value = [];
    selectedL2Ids.value = [];
    selectedL3Ids.value = [];
}

function toggleNumberSelection(source: number[], id: number): number[] {
    if (source.includes(id)) return source.filter((itemId) => itemId !== id);
    return [...source, id];
}

function uniqueNumbers(values: Array<number | undefined>): number[] {
    return Array.from(new Set(values.filter((value): value is number => typeof value === 'number' && Number.isFinite(value))));
}

function normalizePositionPaths(value: unknown): number[][] {
    if (!Array.isArray(value)) return [];
    return value
        .map((path) => Array.isArray(path) ? path.map((item) => Number(item)).filter((item) => Number.isFinite(item)) : [])
        .filter((path) => path.length > 0);
}

function removePathsIncludedBySelectedParent(paths: number[][]): number[][] {
    const selectedLeafIds = new Set(paths.map((path) => path[path.length - 1]).filter(Boolean));
    return paths.filter((path) => !path.slice(0, -1).some((id) => selectedLeafIds.has(id)));
}

function isLeafPositionId(id: number): boolean {
    const row = positionRows.value.find((item) => Number(item.id || 0) === id);
    return Number(row?.level || 0) === 3;
}

function normalizeLeafPositionPaths(paths: number[][]): number[][] {
    return paths
        .filter((path) => {
            const leafId = path[path.length - 1];
            return path.length >= 3 && isLeafPositionId(leafId);
        })
        .map((path) => path.slice(0, 3));
}

function hasPositionOptionChildren(data: PositionCascaderOption): boolean {
    return Array.isArray(data.children) && data.children.length > 0;
}

function onPositionPathsChange(value: unknown) {
    const paths = normalizeLeafPositionPaths(removePathsIncludedBySelectedParent(normalizePositionPaths(value)));
    if (paths.length > MAX_SELECTED_POSITION_COUNT) {
        selectedPositionPaths.value = paths.slice(0, MAX_SELECTED_POSITION_COUNT);
        selectedL1Ids.value = [];
        selectedL2Ids.value = [];
        selectedL3Ids.value = uniqueNumbers(selectedPositionPaths.value.map((path) => path[2]));
        ElMessage.warning(`三级岗位最多选择 ${MAX_SELECTED_POSITION_COUNT} 个`);
        return;
    }
    selectedPositionPaths.value = paths;
    selectedL1Ids.value = [];
    selectedL2Ids.value = [];
    selectedL3Ids.value = uniqueNumbers(paths.map((path) => path[2]));
}

function onL1SelectAll() {
    resetPositionSelection();
}

function onL2SelectAll() {
    selectedL2Ids.value = [];
    selectedL3Ids.value = [];
}

function onL3SelectAll() {
    selectedL3Ids.value = [];
}

/** 岗位类型（三级）多选：再次点击取消选中 */
function onL3Toggle(id: number) {
    selectedL3Ids.value = toggleNumberSelection(selectedL3Ids.value, id);
}

function onGradeChange(grade: string) {
    if (selectedGrade.value === grade) return;
    selectedGrade.value = grade;
    selectedMajorId.value = null;
    void loadMajors();
}

function onL1Toggle(id: number) {
    selectedL1Ids.value = toggleNumberSelection(selectedL1Ids.value, id);
    selectedL2Ids.value = [];
    selectedL3Ids.value = [];
}

function onL2Toggle(id: number) {
    selectedL2Ids.value = toggleNumberSelection(selectedL2Ids.value, id);
    selectedL3Ids.value = [];
}

async function loadMajors() {
    majorsLoading.value = true;
    try {
        const res = (await clawMajorSelect({
            limit: 2000,
            schoolLevel: GRADE_TO_SCHOOL_LEVEL[selectedGrade.value] || ''
        })) as { data?: ClawMajorSelectRow[] };
        majors.value = Array.isArray(res?.data) ? res.data : [];
    } catch {
        majors.value = [];
    } finally {
        majorsLoading.value = false;
    }
}

async function loadProvinces() {
    provincesLoading.value = true;
    try {
        const response = await fetch(`${getPolicyContentBaseUrl()}/api/region/provinces`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json() as {
            ok?: boolean;
            data?: { items?: RegionApiItem[] };
            items?: RegionApiItem[];
        };
        provinceOptions.value = parseRegionOptions(payload);
    } catch {
        provinceOptions.value = [];
    } finally {
        provincesLoading.value = false;
    }
}

async function loadCities() {
    cityOptions.value = [];
    if (!selectedProvince.value) return;
    citiesLoading.value = true;
    try {
        const params = new URLSearchParams({ province: selectedProvince.value });
        const response = await fetch(`${getPolicyContentBaseUrl()}/api/region/cities?${params.toString()}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json() as {
            ok?: boolean;
            data?: { items?: RegionApiItem[] };
            items?: RegionApiItem[];
        };
        cityOptions.value = parseRegionOptions(payload);
    } catch {
        cityOptions.value = [];
    } finally {
        citiesLoading.value = false;
    }
}

function resolveAreaByProvince(province: string): AreaOption {
    return PROVINCE_AREA_MAP[province] || '全国';
}

function onProvinceChange() {
    selectedCity.value = '';
    selectedArea.value = resolveAreaByProvince(selectedProvince.value);
    void loadCities();
}

async function loadPositions() {
    positionsLoading.value = true;
    try {
        const response = await fetch(`${getPolicyContentBaseUrl()}/api/claw/positions`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json() as { ok?: boolean; data?: { items?: ClawPositionManageRow[] } };
        positionRows.value = Array.isArray(payload?.data?.items) ? payload.data.items : [];
    } catch {
        positionRows.value = [];
    } finally {
        positionsLoading.value = false;
    }
}

async function loadHomeSummary() {
    homeSummary.value = null;
}

function backToHome() {
    router.push(HOME_PATH);
}

function persistReportSelection(query: Record<string, string>) {
    const payload = {
        ...query,
        regionArea: query.region_area || query.region || '',
        province: query.province || '',
        city: query.city || '',
        savedAt: new Date().toISOString()
    };
    const serialized = JSON.stringify(payload);
    try {
        window.sessionStorage.setItem(REPORT_SELECTION_STORAGE_KEY, serialized);
        window.localStorage.setItem(REPORT_SELECTION_STORAGE_KEY, serialized);
    } catch {
        // Storage can be unavailable in privacy modes; query params remain the primary transport.
    }
}

function generateReport() {
    if (!canGenerate.value) return;
    const query: Record<string, string> = {};
    if (selectedMajorId.value != null) query.major_id = String(selectedMajorId.value);
    if (selectedMajorTitle.value) query.major_title = selectedMajorTitle.value;
    if (selectedArea.value) {
        query.region = selectedArea.value;
        if (selectedArea.value !== '全国') query.region_area = selectedArea.value;
    }
    if (selectedProvince.value) {
        query.province = selectedProvince.value;
    }
    if (selectedCity.value) query.city = selectedCity.value;
    if (effectiveSelectedL3Ids.value.length) {
        query.position_ids = effectiveSelectedL3Ids.value.join(',');
    }
    if (focusPositionTitle.value) query.position_titles = focusPositionTitle.value;
    if (selectedGrade.value) query.grade = selectedGrade.value;
    persistReportSelection(query);
    router.push({ path: REPORT_PATH, query });
}

onMounted(() => {
    void loadMajors();
    void loadProvinces();
    void loadPositions();
    void loadHomeSummary();
});

function cleanProvinceToolbarLabel(name: string): string {
    return String(name || '').replace(/省$|市$|壮族自治区$|回族自治区$|维吾尔自治区$|自治区$|特别行政区$/u, '');
}

function parseRegionOptions(payload: { data?: { items?: RegionApiItem[] }; items?: RegionApiItem[] }): ProvinceOption[] {
    const rows = Array.isArray(payload?.data?.items) ? payload.data!.items! : Array.isArray(payload?.items) ? payload.items! : [];
    return rows
        .map((row) => {
            if (typeof row === 'string') return row;
            return String(row?.name || row?.province || row?.city || row?.district || row?.value || '').trim();
        })
        .filter(Boolean)
        .map((name) => ({ value: name, shortLabel: cleanProvinceToolbarLabel(name) }));
}
</script>

<style scoped lang="scss">
.tdr-page {
    min-height: 100vh;
    background: linear-gradient(180deg, #f8fafc 0%, #eef2ff 40%, #f5f3ff 100%);
}

.tdr-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
    min-height: 64px;
    padding: 0 28px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.22);
    background: rgba(255, 255, 255, 0.86);
    backdrop-filter: blur(14px);
}

.tdr-nav-brand {
    border: 0;
    background: transparent;
    color: #1e293b;
    font: inherit;
    font-size: 16px;
    font-weight: 800;
    cursor: pointer;
}

.tdr-nav-links {
    display: inline-flex;
    align-items: center;
    gap: 18px;

    a {
        color: #64748b;
        font-size: 14px;
        font-weight: 700;
        text-decoration: none;
    }

    a:hover {
        color: #6366f1;
    }
}

.tdr-body {
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
    max-width: 1080px;
    min-height: calc(100vh - 64px);
    margin: 0 auto;
    padding: 12px 24px 32px;
}

.tdr-topbar {
    display: flex;
    justify-content: flex-end;
    width: 100%;
    margin-bottom: 0;
}

.tdr-back-home {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    border: none;
    background: transparent;
    color: #64748b;
    font-size: 14px;
    cursor: pointer;
    padding: 6px 0;
    font-family: inherit;

    svg {
        width: 16px;
        height: 16px;
    }

    &:hover {
        color: #6366f1;
    }
}

.tdr-hero {
    width: 100%;
    text-align: center;
    margin-bottom: 12px;
}

.tdr-hero-title {
    margin: 0 0 6px;
    font-size: 28px;
    font-weight: 700;
    color: #1e293b;
    letter-spacing: -0.02em;
}

.tdr-hero-sub {
    margin: 0 auto;
    max-width: 560px;
    font-size: 14px;
    line-height: 1.625;
    color: #64748b;
}

.tdr-hero-tags {
    display: flex;
    justify-content: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 8px;
}

.tdr-hero-tag {
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 500;
}

.tdr-hero-tag--indigo {
    background: rgba(99, 102, 241, 0.07);
    border: 1px solid rgba(99, 102, 241, 0.145);
    color: #6366f1;
}

.tdr-hero-tag--violet {
    background: rgba(139, 92, 246, 0.07);
    border: 1px solid rgba(139, 92, 246, 0.145);
    color: #8b5cf6;
}

.tdr-hero-tag--amber {
    background: rgba(245, 158, 11, 0.07);
    border: 1px solid rgba(245, 158, 11, 0.145);
    color: #f59e0b;
}

.tdr-card {
    width: 100%;
    padding: 24px 32px 28px;
    border-radius: 24px;
    background: rgba(255, 255, 255, 0.9);
    border: 1.5px solid rgba(99, 102, 241, 0.15);
    box-shadow:
        rgba(99, 102, 241, 0.1) 0 8px 40px,
        rgba(0, 0, 0, 0.04) 0 2px 8px;
    backdrop-filter: blur(12px);
}

.tdr-card-head {
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 18px;
}

.tdr-card-head-line {
    flex: 1;
    height: 1px;
    background: linear-gradient(to right, transparent, #c7d2fe, transparent);
}

.tdr-card-head-text {
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #94a3b8;
    white-space: nowrap;
}

.tdr-form {
    display: flex;
    flex-direction: column;
    gap: 18px;
}

.tdr-field {
    margin: 0;
}

.tdr-field-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
}

.tdr-field-head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 10px;
}

.tdr-field-icon {
    width: 16px;
    height: 16px;
    flex-shrink: 0;
}

.tdr-field-icon--indigo {
    color: #6366f1;
}

.tdr-field-icon--violet {
    color: #8b5cf6;
}

.tdr-field-label {
    font-size: 14px;
    font-weight: 600;
    letter-spacing: 0.02em;
    color: #475569;
}

.tdr-field-hint {
    margin: 8px 0 0;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.5;
}

.tdr-field-hint--warning {
    color: #b45309;
}

.tdr-segment {
    display: grid;
    grid-template-columns: repeat(5, minmax(64px, 1fr));
    gap: 10px;
    min-width: 0;
}

.tdr-segment-btn {
    position: relative;
    overflow: hidden;
    min-width: 0;
    padding: 12px 8px;
    border-radius: 12px;
    border: 1.5px solid #e2e8f0;
    background: #fff;
    color: #64748b;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
    font-family: inherit;
    box-shadow: rgba(0, 0, 0, 0.05) 0 1px 4px;
    transition: all 0.2s ease;
}

.tdr-segment-btn-text {
    position: relative;
    z-index: 1;
    white-space: nowrap;
}

.tdr-segment-btn-shine {
    display: none;
}

.tdr-segment-btn:hover:not(.tdr-segment-btn--active) {
    border-color: #c7d2fe;
    color: #6366f1;
}

.tdr-segment-btn--active {
    border-color: #6366f1;
    background: linear-gradient(135deg, rgb(99, 102, 241), rgba(99, 102, 241, 0.867));
    color: #fff;
    box-shadow: rgba(99, 102, 241, 0.19) 0 4px 16px;
    transform: translateY(-1px);
}

.tdr-segment-btn--active .tdr-segment-btn-shine {
    display: block;
    position: absolute;
    inset: 0;
    opacity: 0.2;
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.3) 0%, transparent 60%);
}

.tdr-select {
    width: 100%;

    :deep(.el-select__wrapper) {
        min-height: 56px;
        padding: 12px 20px;
        border-radius: 16px;
        border: 1.5px solid #e2e8f0;
        box-shadow: rgba(0, 0, 0, 0.06) 0 1px 4px;
        background: #fff;
        box-sizing: border-box;
    }

    :deep(.el-select__wrapper.is-focused) {
        border-color: rgba(99, 102, 241, 0.45);
        box-shadow: rgba(99, 102, 241, 0.12) 0 0 0 3px;
    }

    :deep(.el-select__placeholder) {
        color: #94a3b8;
        font-size: 16px;
        font-weight: 400;
    }

    :deep(.el-select__selected-item) {
        color: #1e293b;
        font-size: 16px;
        font-weight: 600;
    }

    &.tdr-select--placeholder {
        :deep(.el-select__placeholder),
        :deep(.el-select__selected-item) {
            color: #94a3b8;
            font-weight: 400;
        }

        :deep(input.el-select__input) {
            color: #94a3b8;
        }
    }

    :deep(.el-select__caret) {
        color: #94a3b8;
    }
}

.tdr-select--readonly {
    :deep(.el-select__wrapper.is-disabled) {
        cursor: default;
        background: #f8fafc;
        border-color: #e2e8f0;
        box-shadow: none;
    }

    :deep(.el-select__wrapper.is-focused),
    :deep(.el-select__wrapper.is-hovering),
    :deep(.el-select__wrapper:hover) {
        border-color: #e2e8f0;
        box-shadow: none;
    }

    :deep(.el-select__selected-item),
    :deep(.el-select__placeholder) {
        color: #64748b;
        font-weight: 700;
    }

    :deep(.el-select__suffix),
    :deep(.el-select__suffix-inner),
    :deep(.el-select__caret),
    :deep(.el-icon) {
        display: none;
    }
}

.tdr-region-selects {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
}

:global(.tdr-select--readonly .el-select__suffix),
:global(.tdr-select--readonly .el-select__suffix-inner),
:global(.tdr-select--readonly .el-select__caret),
:global(.tdr-select--readonly .el-icon) {
    display: none !important;
}

.tdr-position-count {
    margin-left: 8px;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(99, 102, 241, 0.08);
    color: #4f46e5;
    font-size: 12px;
    font-weight: 700;
    line-height: 18px;
}

.tdr-position-count--full {
    background: rgba(245, 158, 11, 0.14);
    color: #b45309;
}

.tdr-position-cascader.el-cascader,
:global(.tdr-position-cascader.el-cascader) {
    display: block !important;
    width: 100% !important;
    max-width: none !important;
}

.tdr-position-cascader {
    :deep(.el-input) {
        display: block;
        width: 100% !important;
        max-width: none !important;
    }

    :deep(.el-input__wrapper) {
        display: flex;
        flex-wrap: wrap;
        width: 100% !important;
        max-width: none !important;
        min-height: 64px;
        align-items: flex-start;
        align-content: flex-start;
        padding: 10px 44px 10px 16px;
        border-radius: 14px;
        border: 1.5px solid #e2e8f0;
        box-shadow: rgba(0, 0, 0, 0.06) 0 1px 4px;
        background: #fff;
        box-sizing: border-box;
    }

    :deep(.el-input__wrapper.is-focus) {
        border-color: rgba(99, 102, 241, 0.45);
        box-shadow: rgba(99, 102, 241, 0.12) 0 0 0 3px;
    }

    :deep(.el-cascader__tags) {
        position: static;
        top: auto;
        transform: none;
        display: flex;
        flex: 1 1 auto;
        flex-direction: row;
        align-items: center;
        gap: 6px;
        width: 100%;
        max-width: 100%;
        min-width: 0;
        padding: 2px 0;
        line-height: 1.4;
        flex-wrap: wrap;
    }

    :deep(.el-tag) {
        flex: 0 1 auto;
        max-width: min(360px, 100%);
        height: 28px;
        margin: 0;
        border-radius: 999px;
        background: rgba(99, 102, 241, 0.08);
        border-color: rgba(99, 102, 241, 0.18);
        color: #4f46e5;
    }

    :deep(.el-tag__content) {
        min-width: 0;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    :deep(.el-cascader__search-input) {
        min-width: 180px;
        flex: 1 0 180px;
        margin: 0;
    }

    :deep(.el-input__inner) {
        min-width: 180px;
    }
}

.tdr-position-progress {
    height: 4px;
    margin-top: 8px;
    overflow: hidden;
    border-radius: 999px;
    background: rgba(148, 163, 184, 0.18);
}

.tdr-position-progress-bar {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, #7c3aed, #4b93c1);
    transition: width 0.18s ease;
}

:global(.tdr-position-option) {
    display: inline-flex;
    align-items: center;
    min-width: 0;
    max-width: 100%;
    gap: 8px;
}

:global(.tdr-position-option-label) {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

:global(.el-cascader-node:has(.tdr-position-option--branch) .el-checkbox) {
    display: none;
}

:global(.el-cascader-node:has(.tdr-position-option--branch) .el-cascader-node__label) {
    padding-left: 0;
}

:global(.tdr-position-option--included) {
    color: #94a3b8;
}

:global(.el-cascader-node:has(.tdr-position-option--included)) {
    color: #94a3b8;
}

:global(.el-cascader-node:has(.tdr-position-option--included) .el-checkbox__inner) {
    background-color: rgba(148, 163, 184, 0.72);
    border-color: rgba(148, 163, 184, 0.72);
}

:global(.el-cascader-node:has(.tdr-position-option--included) .el-checkbox__inner::after) {
    border-color: #fff;
    transform: rotate(45deg) scaleY(1);
}

:global(.tdr-position-option--included::before) {
    content: '';
    width: 6px;
    height: 10px;
    flex: 0 0 auto;
    border: solid #94a3b8;
    border-width: 0 1.5px 1.5px 0;
    transform: rotate(45deg) translateY(-1px);
}

:global(.tdr-position-option-lock) {
    flex: 0 0 auto;
    padding: 1px 6px;
    border-radius: 999px;
    background: rgba(148, 163, 184, 0.14);
    color: #94a3b8;
    font-size: 12px;
    line-height: 18px;
}

.tdr-field--positions {
    width: 100%;
    padding-top: 4px;
}

.tdr-hint {
    font-size: 14px;
    color: #94a3b8;
}

.tdr-generate {
    position: relative;
    overflow: hidden;
    display: block;
    width: 100%;
    margin-top: 24px;
    padding: 16px 20px;
    border: none;
    border-radius: 16px;
    background: linear-gradient(135deg, rgb(199, 210, 254), rgb(221, 214, 254));
    color: #fff;
    font-size: 16px;
    font-weight: 700;
    cursor: not-allowed;
    font-family: inherit;
    box-shadow: none;
    transition: all 0.3s ease;
}

.tdr-generate-shine {
    display: none;
}

.tdr-generate-inner {
    position: relative;
    z-index: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;

    svg {
        width: 20px;
        height: 20px;
    }
}

.tdr-generate--ready {
    cursor: pointer;
    background: linear-gradient(135deg, rgb(99, 102, 241), rgb(139, 92, 246));
    box-shadow: rgba(99, 102, 241, 0.28) 0 8px 24px;

    &:hover {
        filter: brightness(1.04);
        transform: translateY(-1px);
    }
}

.tdr-generate--ready .tdr-generate-shine {
    display: block;
    position: absolute;
    inset: 0;
    border-radius: 16px;
    opacity: 0;
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.25), transparent 60%);
}

.tdr-footnote {
    margin: 12px 0 0;
    text-align: center;
    font-size: 12px;
    color: #94a3b8;
}

.tdr-stats {
    display: flex;
    align-items: center;
    justify-content: center;
    flex-wrap: wrap;
    gap: 40px;
    width: 100%;
    margin-top: 40px;
}

.tdr-stat {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
}

.tdr-stat-top {
    display: flex;
    align-items: center;
    gap: 6px;
}

.tdr-stat-icon {
    display: inline-flex;

    svg {
        width: 16px;
        height: 16px;
    }
}

.tdr-stat-icon--indigo {
    color: #6366f1;
}

.tdr-stat-icon--violet {
    color: #8b5cf6;
}

.tdr-stat-icon--amber {
    color: #f59e0b;
}

.tdr-stat-val {
    font-size: 20px;
    font-weight: 700;
    color: #1e293b;
}

.tdr-stat-lbl {
    font-size: 12px;
    color: #94a3b8;
}

@media (max-width: 768px) {
    .tdr-body {
        padding: 12px 16px 32px;
        min-height: auto;
    }

    .tdr-card {
        padding: 24px 20px;
    }

    .tdr-segment {
        grid-template-columns: repeat(5, minmax(64px, 1fr));
    }

    .tdr-field-row {
        grid-template-columns: 1fr;
    }

    .tdr-stats {
        gap: 24px;
    }
}
</style>
