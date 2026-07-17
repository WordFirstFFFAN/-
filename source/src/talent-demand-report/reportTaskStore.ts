import { getPolicyContentBaseUrl, getSampleDistributionEndpoint } from './policyContentApi';
import { sha256HexPortable } from './reportSnapshotSha256';

export type ReportTaskStatus = 'generating' | 'completed' | 'failed';

export interface ReportTaskSelection {
    major_id?: string;
    major_title?: string;
    region?: string;
    region_area?: string;
    province?: string;
    city?: string;
    district?: string;
    position_ids?: string;
    position_l3_ids?: string;
    position_titles?: string;
    grade?: string;
    grade_label?: string;
}

export interface ReportTaskCacheItem {
    key: string;
    label: string;
    url: string;
    ok: boolean;
    cachedAt: string;
    error?: string;
    data?: unknown;
    dataStorage?: 'cache-storage';
    cacheStorageKey?: string;
}

export interface ReportTaskSnapshotManifestItem {
    key: string;
    label: string;
    method: string;
    url: string;
    status: string;
    attemptCount: number;
    error?: string;
    hasSnapshot: boolean;
    payloadSha256?: string;
    uncompressedBytes: number;
    compressedBytes: number;
    schemaVersion: number;
    priorityGroup: 'critical' | 'normal' | 'deferred';
}

export interface ReportTaskSnapshotManifest {
    reportId: string;
    tenantId?: string;
    ownerId?: string;
    status: ReportTaskStatus;
    snapshotReady: boolean;
    snapshotCount: number;
    requiredCount: number;
    totalUncompressedBytes: number;
    totalCompressedBytes: number;
    items: ReportTaskSnapshotManifestItem[];
    updatedAt?: string;
}

interface ReportTaskSnapshotBundle {
    schemaVersion: number;
    reportId: string;
    tenantId?: string;
    generatedAt?: string;
    task: unknown;
    manifest: ReportTaskSnapshotManifest;
    items: Record<string, unknown>;
}

export interface HydratedReportTaskSnapshotBundle {
    task: ReportTask;
    manifest: ReportTaskSnapshotManifest;
}

export interface HydratedPartialReportTaskSnapshot {
    manifest: ReportTaskSnapshotManifest;
    availableItemKeys: string[];
    newItemKeys: string[];
}

export interface ReportTask {
    id: string;
    selection: ReportTaskSelection;
    title: string;
    regionLabel: string;
    majorLabel: string;
    gradeLabel: string;
    positionLabel: string;
    status: ReportTaskStatus;
    progress: number;
    completedSteps: number;
    processedSteps?: number;
    totalSteps: number;
    currentStep: string;
    createdAt: string;
    updatedAt: string;
    reportPath: string;
    reportUrl: string;
    cacheKey: string;
    error?: string;
    backendTask?: boolean;
    tenantId?: string;
    ownerId?: string;
}

interface ReportTaskPrefetchItem {
    key: string;
    label: string;
    url: URL;
    method?: 'GET' | 'POST';
    body?: unknown;
    timeoutMs?: number;
}

const REPORT_TASK_LIST_STORAGE_KEY = 'talent-demand-report.tasks.v1';
const REPORT_TASK_CACHE_STORAGE_KEY = 'talent-demand-report.task-cache.v2';
const REPORT_TASK_CACHE_ITEM_STORAGE_PREFIX = 'talent-demand-report.task-cache.v3.';
const REPORT_TASK_RESPONSE_CACHE_NAME = 'talent-demand-report-response-cache-v1';
const REPORT_TASK_COMPLETION_STORAGE_KEY = 'talent-demand-report.completed-tasks.v1';
const REPORT_TASK_CACHE_CLEANUP_STORAGE_KEY = 'talent-demand-report.snapshot-only-cache-cleanup.v1';
const REPORT_TASK_PREFETCH_TIMEOUT_MS = 25000;
const REPORT_TASK_SLOW_TEXT_PREFETCH_TIMEOUT_MS = 90000;
const REPORT_TASK_PREFETCH_CONCURRENCY = 4;
const LEGACY_REPORT_TASK_CACHE_STORAGE_KEYS = [
    'talent-demand-report.task-cache.v1',
    REPORT_TASK_CACHE_STORAGE_KEY,
    'talent-demand-report.user-id.v1'
];
const REPORT_SELECTION_STORAGE_KEY = 'talent-demand-report.selection.v1';
const REPORT_PATH = '/admin/drone_data_platform_talent_demand_report_keyjobs';
const SELECT_PATH = '/admin/drone_data_platform_talent_demand_select';
const REPORT_PROVINCE_ALIASES: Record<string, string> = {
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
    台湾: '台湾省',
    台湾省: '台湾省',
    内蒙古: '内蒙古自治区',
    内蒙古自治区: '内蒙古自治区',
    广西: '广西壮族自治区',
    广西壮族自治区: '广西壮族自治区',
    西藏: '西藏自治区',
    西藏自治区: '西藏自治区',
    宁夏: '宁夏回族自治区',
    宁夏回族自治区: '宁夏回族自治区',
    新疆: '新疆维吾尔自治区',
    新疆维吾尔自治区: '新疆维吾尔自治区',
    香港: '香港特别行政区',
    香港特别行政区: '香港特别行政区',
    澳门: '澳门特别行政区',
    澳门特别行政区: '澳门特别行政区'
};

type TaskListener = (tasks: ReportTask[]) => void;

interface CreateReportTaskOptions {
    forceNew?: boolean;
}

interface ReportTaskCompletionLock {
    taskId: string;
    cacheKey: string;
    completedAt: string;
}

const listeners = new Set<TaskListener>();
const inFlightTasks = new Set<string>();
let fetchCacheInstalled = false;
let legacyResponseCacheCleanupStarted = false;
const retryTimers = new Map<string, number>();
const taskCacheRowsMemo = new Map<string, { raw: string; rows: ReportTaskCacheItem[] }>();
const taskCacheUrlIndexMemo = new Map<string, Map<string, ReportTaskCacheItem>>();
let legacyTaskCacheMigrated = false;
let backendRefreshInFlight: Promise<ReportTask[]> | null = null;
const reportTaskSnapshotManifests = new Map<string, ReportTaskSnapshotManifest>();
const reportTaskSnapshotPayloads = new Map<string, Map<string, unknown>>();
const reportTaskSnapshotUrlIndexes = new Map<string, Map<string, string>>();
const reportTaskSnapshotHydrations = new Map<string, Promise<ReportTaskSnapshotManifest>>();
const reportTaskSnapshotBundleHydrations = new Map<string, Promise<HydratedReportTaskSnapshotBundle>>();

function nowIso() {
    return new Date().toISOString();
}

function readJson<T>(key: string, fallback: T): T {
    try {
        const raw = window.localStorage.getItem(key);
        if (!raw) return fallback;
        return JSON.parse(raw) as T;
    } catch {
        return fallback;
    }
}

function writeJson(key: string, value: unknown) {
    try {
        window.localStorage.setItem(key, JSON.stringify(value));
        if (key === REPORT_TASK_CACHE_STORAGE_KEY) invalidateTaskCacheMemo();
    } catch {
        // localStorage may be full or unavailable; the report page can still query live data.
    }
}

function reportTaskApiUrl(path: string) {
    return `${getPolicyContentBaseUrl()}${path}`;
}

function normalizeBackendReportTask(raw: unknown): ReportTask | null {
    const record = readPayloadRecord(raw);
    const id = String(record.reportId || record.id || '').trim();
    const selection = normalizeBackendSelection(record.selection);
    if (!id || !selection) return null;
    return {
        id,
        selection,
        title: String(record.title || `${selection.major_title || '未选择专业'}专业人才需求调研报告`),
        regionLabel: String(record.regionLabel || formatRegion(selection)),
        majorLabel: String(record.majorLabel || selection.major_title || '未选择专业'),
        gradeLabel: String(record.gradeLabel || formatGrade(selection)),
        positionLabel: String(record.positionLabel || formatPositions(selection)),
        status: normalizeBackendStatus(record.status),
        progress: Number(record.progress || 0),
        completedSteps: Number(record.completedSteps || 0),
        processedSteps: Number(record.processedSteps || record.completedSteps || 0),
        totalSteps: Number(record.totalSteps || 0),
        currentStep: String(record.currentStep || ''),
        createdAt: String(record.createdAt || nowIso()),
        updatedAt: String(record.updatedAt || nowIso()),
        reportPath: String(record.reportPath || REPORT_PATH),
        reportUrl: String(record.reportUrl || appendTaskIdToReportUrl(buildReportUrl(selection), id)),
        cacheKey: String(record.cacheKey || id),
        error: String(record.error || ''),
        backendTask: true,
        tenantId: String(record.tenantId || ''),
        ownerId: String(record.ownerId || '')
    };
}

function normalizeBackendSelection(value: unknown): ReportTaskSelection | null {
    const record = readPayloadRecord(value);
    const selection: ReportTaskSelection = {};
    [
        'major_id',
        'major_title',
        'region',
        'region_area',
        'province',
        'city',
        'district',
        'position_ids',
        'position_l3_ids',
        'position_titles',
        'grade',
        'grade_label'
    ].forEach(key => {
        const text = String(record[key] || '').trim();
        if (text) (selection as Record<string, string>)[key] = text;
    });
    return Object.keys(selection).length ? selection : null;
}

function normalizeBackendStatus(value: unknown): ReportTaskStatus {
    const text = String(value || '').trim();
    if (text === 'completed' || text === 'failed' || text === 'generating') return text;
    return 'generating';
}

function mergeBackendTasks(tasks: ReportTask[]) {
    const localTasks = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    const backendIds = new Set(tasks.map(task => task.id));
    const pendingBackendLocal = (Array.isArray(localTasks) ? localTasks : []).filter(task =>
        task.backendTask
        && /^pending-/u.test(task.id)
        && !backendIds.has(task.id)
    );
    saveTasks([...tasks, ...pendingBackendLocal].slice(0, 20));
    return getReportTasks();
}

async function fetchBackendTasks() {
    const url = new URL(reportTaskApiUrl('/api/talent-report/tasks'), window.location.origin);
    url.searchParams.set('limit', '20');
    const response = await fetch(url.toString(), { cache: 'no-store' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (payload?.ok === false) throw new Error(payload.error || '报告任务列表读取失败');
    const rows = Array.isArray(payload?.data) ? payload.data : [];
    return rows.map(normalizeBackendReportTask).filter(Boolean) as ReportTask[];
}

export async function refreshReportTasksFromBackend() {
    if (backendRefreshInFlight) return backendRefreshInFlight;
    backendRefreshInFlight = fetchBackendTasks()
        .then(tasks => mergeBackendTasks(tasks))
        .finally(() => {
            backendRefreshInFlight = null;
        });
    return backendRefreshInFlight;
}

export async function refreshReportTaskFromBackend(taskId: string) {
    const id = String(taskId || '').trim();
    if (!id) return null;
    const url = new URL(reportTaskApiUrl('/api/talent-report/task'), window.location.origin);
    url.searchParams.set('reportId', id);
    const response = await fetch(url.toString(), { cache: 'no-store' });
    const payload = await response.json().catch(() => null);
    if (!response.ok || payload?.ok === false) throw new Error(payload?.error || `HTTP ${response.status}`);
    const task = normalizeBackendReportTask(payload?.data);
    if (!task) throw new Error('报告任务读取接口未返回有效任务');
    const current = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    saveTasks([task, ...(Array.isArray(current) ? current : []).filter(item => item.id !== task.id)].slice(0, 20));
    return task;
}

async function createBackendReportTask(selection: ReportTaskSelection, options: CreateReportTaskOptions = {}) {
    const response = await fetch(reportTaskApiUrl('/api/talent-report/task'), {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({
            forceNew: Boolean(options.forceNew),
            selection
        })
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok || payload?.ok === false) throw new Error(payload?.error || `HTTP ${response.status}`);
    const task = normalizeBackendReportTask(payload?.data);
    if (!task) throw new Error('报告任务创建接口未返回有效任务');
    const current = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    const next = [task, ...(Array.isArray(current) ? current : []).filter(item => item.id !== task.id)].slice(0, 20);
    saveTasks(next);
    return task;
}

async function startBackendReportTask(taskId: string) {
    const response = await fetch(reportTaskApiUrl('/api/talent-report/task/start'), {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({ reportId: taskId })
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok || payload?.ok === false) throw new Error(payload?.error || `HTTP ${response.status}`);
    const task = normalizeBackendReportTask(payload?.data);
    if (task) {
        const current = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
        saveTasks([task, ...(Array.isArray(current) ? current : []).filter(item => item.id !== task.id)].slice(0, 20));
    }
    return task;
}

async function deleteBackendReportTask(taskId: string) {
    const response = await fetch(reportTaskApiUrl('/api/talent-report/task/delete'), {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({ reportId: taskId })
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok || payload?.ok === false) throw new Error(payload?.error || `HTTP ${response.status}`);
}

export async function fetchReportTaskSnapshotManifest(taskId: string) {
    const url = new URL(reportTaskApiUrl('/api/talent-report/task/snapshot/manifest'), window.location.origin);
    url.searchParams.set('reportId', taskId);
    const response = await fetch(url.toString(), { cache: 'no-store' });
    const payload = await response.json().catch(() => null);
    if (!response.ok || payload?.ok === false) throw new Error(payload?.error || `HTTP ${response.status}`);
    const manifest = payload?.data as ReportTaskSnapshotManifest | undefined;
    if (!manifest || manifest.reportId !== taskId || !Array.isArray(manifest.items)) {
        throw new Error('报告快照清单接口未返回有效数据');
    }
    return manifest;
}

async function fetchReportTaskSnapshotBatch(taskId: string, itemKeys: string[]) {
    const response = await fetch(reportTaskApiUrl('/api/talent-report/task/snapshot/items'), {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({
            reportId: taskId,
            itemKeys
        })
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok || payload?.ok === false) throw new Error(payload?.error || `HTTP ${response.status}`);
    const data = payload?.data as { items?: Record<string, unknown>; errors?: Record<string, string> } | undefined;
    const errors = data?.errors || {};
    if (Object.keys(errors).length) {
        const first = Object.entries(errors)[0];
        throw new Error(`报告快照 ${first[0]} 读取失败：${first[1]}`);
    }
    return data?.items || {};
}

function validateReportTaskSnapshotManifest(taskId: string, manifest: ReportTaskSnapshotManifest) {
    if (!manifest || manifest.reportId !== taskId || !Array.isArray(manifest.items)) {
        throw new Error('报告快照清单接口未返回有效数据');
    }
    if (manifest.status === 'failed') {
        throw new Error('报告快照生成失败，请返回列表页重试');
    }
    if (manifest.status !== 'completed' || !manifest.snapshotReady) {
        throw new Error(`报告快照仍在生成（${manifest.snapshotCount}/${manifest.requiredCount}）`);
    }
    const unavailableItems = manifest.items.filter(item => item.status !== 'completed' || !item.hasSnapshot);
    if (unavailableItems.length) {
        throw new Error(`报告快照缺少 ${unavailableItems.length} 项必需数据`);
    }
}

function registerReportTaskSnapshot(
    taskId: string,
    manifest: ReportTaskSnapshotManifest,
    items: Record<string, unknown>
) {
    validateReportTaskSnapshotManifest(taskId, manifest);
    const availableItems = manifest.items.filter(item => item.status === 'completed' && item.hasSnapshot);
    const expectedKeys = new Set(availableItems.map(item => item.key));
    const actualKeys = Object.keys(items);
    if (actualKeys.length !== expectedKeys.size || actualKeys.some(key => !expectedKeys.has(key))) {
        throw new Error(`报告快照读取不完整（${actualKeys.length}/${expectedKeys.size}）`);
    }
    const payloads = new Map<string, unknown>(Object.entries(items));
    const urlIndex = new Map<string, string>();
    availableItems.forEach(item => {
        if (item.url) urlIndex.set(normalizeCacheUrl(item.url), item.key);
    });
    reportTaskSnapshotManifests.set(taskId, manifest);
    reportTaskSnapshotPayloads.set(taskId, payloads);
    reportTaskSnapshotUrlIndexes.set(taskId, urlIndex);
}

function mergePartialReportTaskSnapshot(
    taskId: string,
    manifest: ReportTaskSnapshotManifest,
    items: Record<string, unknown>
) {
    if (!manifest || manifest.reportId !== taskId || !Array.isArray(manifest.items)) {
        throw new Error('报告快照清单接口未返回有效数据');
    }
    const availableItems = manifest.items.filter(item => item.status === 'completed' && item.hasSnapshot);
    const availableKeys = new Set(availableItems.map(item => item.key));
    const actualKeys = Object.keys(items);
    if (actualKeys.some(key => !availableKeys.has(key))) {
        throw new Error('增量报告快照包含未完成数据项');
    }
    const payloads = reportTaskSnapshotPayloads.get(taskId) || new Map<string, unknown>();
    actualKeys.forEach(key => payloads.set(key, items[key]));
    const urlIndex = reportTaskSnapshotUrlIndexes.get(taskId) || new Map<string, string>();
    availableItems.forEach(item => {
        if (item.url && payloads.has(item.key)) urlIndex.set(normalizeCacheUrl(item.url), item.key);
    });
    reportTaskSnapshotManifests.set(taskId, manifest);
    reportTaskSnapshotPayloads.set(taskId, payloads);
    reportTaskSnapshotUrlIndexes.set(taskId, urlIndex);
}

export function getRegisteredReportTaskSnapshotKeys(taskId: string) {
    return new Set(reportTaskSnapshotPayloads.get(taskId)?.keys() || []);
}

export async function hydratePartialReportTaskSnapshot(taskId: string): Promise<HydratedPartialReportTaskSnapshot> {
    const id = String(taskId || '').trim();
    if (!id) throw new Error('报告任务 ID 为空');
    const manifest = await fetchReportTaskSnapshotManifest(id);
    const availableItems = manifest.items.filter(item => item.status === 'completed' && item.hasSnapshot);
    const registeredKeys = getRegisteredReportTaskSnapshotKeys(id);
    const newItemKeys = availableItems
        .map(item => item.key)
        .filter(key => !registeredKeys.has(key));
    const batches: string[][] = [];
    for (let index = 0; index < newItemKeys.length; index += 12) {
        batches.push(newItemKeys.slice(index, index + 12));
    }
    const batchResults = await Promise.all(batches.map(keys => fetchReportTaskSnapshotBatch(id, keys)));
    const items: Record<string, unknown> = {};
    batchResults.forEach(batch => Object.assign(items, batch));
    mergePartialReportTaskSnapshot(id, manifest, items);
    return {
        manifest,
        availableItemKeys: availableItems.map(item => item.key),
        newItemKeys
    };
}

async function sha256Hex(value: ArrayBuffer) {
    if (globalThis.crypto?.subtle) {
        try {
            const digest = await globalThis.crypto.subtle.digest('SHA-256', value);
            return Array.from(new Uint8Array(digest))
                .map(byte => byte.toString(16).padStart(2, '0'))
                .join('');
        } catch {
            // Plain HTTP and older browsers may expose crypto without usable SubtleCrypto.
        }
    }
    return sha256HexPortable(value);
}

async function fetchReportTaskSnapshotBundle(taskId: string, force = false) {
    const url = new URL(reportTaskApiUrl('/api/talent-report/task/snapshot/bundle'), window.location.origin);
    url.searchParams.set('reportId', taskId);
    const response = await fetch(url.toString(), { cache: force ? 'reload' : 'default' });
    if (!response.ok) {
        const errorPayload = await response.json().catch(() => null);
        throw new Error(errorPayload?.error || `HTTP ${response.status}`);
    }
    const expectedSha256 = String(response.headers.get('X-Report-Snapshot-Sha256') || '').trim().toLowerCase();
    const body = await response.arrayBuffer();
    const actualSha256 = await sha256Hex(body);
    if (expectedSha256 && actualSha256 && expectedSha256 !== actualSha256) {
        throw new Error('报告快照包 SHA-256 校验失败');
    }
    let bundle: ReportTaskSnapshotBundle;
    try {
        bundle = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(body)) as ReportTaskSnapshotBundle;
    } catch {
        throw new Error('报告快照包不是有效 UTF-8 JSON');
    }
    if (Number(bundle?.schemaVersion || 0) !== 1) throw new Error('报告快照包格式版本不受支持');
    if (String(bundle?.reportId || '') !== taskId) throw new Error('报告快照包任务 ID 不匹配');
    if (!bundle.items || typeof bundle.items !== 'object' || Array.isArray(bundle.items)) {
        throw new Error('报告快照包数据项无效');
    }
    const task = normalizeBackendReportTask(bundle.task);
    if (!task || task.id !== taskId) throw new Error('报告快照包未返回有效任务');
    registerReportTaskSnapshot(taskId, bundle.manifest, bundle.items);
    const current = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    saveTasks([task, ...(Array.isArray(current) ? current : []).filter(item => item.id !== task.id)].slice(0, 20));
    return { task, manifest: bundle.manifest };
}

export async function hydrateReportTaskSnapshotBundle(taskId: string, force = false) {
    const id = String(taskId || '').trim();
    if (!id) throw new Error('报告任务 ID 为空');
    if (!force) {
        const existing = reportTaskSnapshotBundleHydrations.get(id);
        if (existing) return existing;
    }
    const hydration = fetchReportTaskSnapshotBundle(id, force);
    reportTaskSnapshotBundleHydrations.set(id, hydration);
    try {
        return await hydration;
    } catch (error) {
        reportTaskSnapshotBundleHydrations.delete(id);
        throw error;
    }
}

async function hydrateReportTaskSnapshotFromItems(taskId: string) {
    const manifest = await fetchReportTaskSnapshotManifest(taskId);
    validateReportTaskSnapshotManifest(taskId, manifest);
    const availableItems = manifest.items.filter(item => item.status === 'completed' && item.hasSnapshot);
    const orderedItems = [...availableItems].sort((left, right) => {
        const order = { critical: 0, normal: 1, deferred: 2 } as const;
        return order[left.priorityGroup] - order[right.priorityGroup];
    });
    const batches: string[][] = [];
    for (let index = 0; index < orderedItems.length; index += 12) {
        batches.push(orderedItems.slice(index, index + 12).map(item => item.key));
    }
    const batchResults = await Promise.all(batches.map(keys => fetchReportTaskSnapshotBatch(taskId, keys)));
    const items: Record<string, unknown> = {};
    batchResults.forEach(batch => Object.assign(items, batch));
    registerReportTaskSnapshot(taskId, manifest, items);
    return manifest;
}

export async function hydrateReportTaskSnapshot(task: ReportTask | string, force = false) {
    const taskId = typeof task === 'string' ? task : task.id;
    if (!taskId) throw new Error('报告任务 ID 为空');
    if (!force) {
        const registered = reportTaskSnapshotManifests.get(taskId);
        if (registered?.status === 'completed' && registered.snapshotReady) return registered;
        const existing = reportTaskSnapshotHydrations.get(taskId);
        if (existing) return existing;
    }
    const hydration = (async () => {
        try {
            const bundled = await hydrateReportTaskSnapshotBundle(taskId, force);
            return bundled.manifest;
        } catch (bundleError) {
            console.warn('[talent-report] snapshot bundle unavailable, using item snapshots', bundleError);
        }
        return hydrateReportTaskSnapshotFromItems(taskId);
    })();
    reportTaskSnapshotHydrations.set(taskId, hydration);
    try {
        return await hydration;
    } catch (error) {
        reportTaskSnapshotHydrations.delete(taskId);
        throw error;
    }
}

function invalidateTaskCacheMemo() {
    taskCacheRowsMemo.clear();
    taskCacheUrlIndexMemo.clear();
}

function taskCacheStorageKey(cacheKey: string) {
    return `${REPORT_TASK_CACHE_ITEM_STORAGE_PREFIX}${encodeURIComponent(cacheKey)}`;
}

function responseCacheStorageKey(cacheKey: string, itemKey: string) {
    return `tdr-cache://${encodeURIComponent(cacheKey)}/${encodeURIComponent(itemKey)}`;
}

async function writeResponseCacheStorage(cacheKey: string, itemKey: string, data: unknown) {
    if (typeof window === 'undefined' || !('caches' in window)) return '';
    const cacheStorageKey = responseCacheStorageKey(cacheKey, itemKey);
    const cache = await window.caches.open(REPORT_TASK_RESPONSE_CACHE_NAME);
    await cache.put(cacheStorageKey, createCachedJsonResponse(data));
    return cacheStorageKey;
}

async function readResponseCacheStorage(cacheStorageKey: string): Promise<unknown | null> {
    if (typeof window === 'undefined' || !('caches' in window) || !cacheStorageKey) return null;
    try {
        const cache = await window.caches.open(REPORT_TASK_RESPONSE_CACHE_NAME);
        const response = await cache.match(cacheStorageKey);
        return response ? await response.json() : null;
    } catch {
        return null;
    }
}

function stripCacheItemData(item: ReportTaskCacheItem): ReportTaskCacheItem {
    if (!item.dataStorage) return item;
    const { data: _data, ...rest } = item;
    return rest;
}

function reportTaskCacheStorageKeys() {
    const keys: string[] = [];
    try {
        for (let index = 0; index < window.localStorage.length; index += 1) {
            const key = window.localStorage.key(index);
            if (key?.startsWith(REPORT_TASK_CACHE_ITEM_STORAGE_PREFIX)) keys.push(key);
        }
    } catch {
        // Storage enumeration can fail in restricted browser modes.
    }
    return keys;
}

function activeReportTaskCacheKeys() {
    const tasks = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    return new Set((Array.isArray(tasks) ? tasks : []).map(task => task.cacheKey).filter(Boolean));
}

function reclaimReportTaskCacheStorage(protectedCacheKey: string) {
    try {
        window.localStorage.removeItem(REPORT_TASK_CACHE_STORAGE_KEY);
        LEGACY_REPORT_TASK_CACHE_STORAGE_KEYS.forEach(key => window.localStorage.removeItem(key));
        const activeKeys = activeReportTaskCacheKeys();
        reportTaskCacheStorageKeys().forEach(storageKey => {
            const encoded = storageKey.slice(REPORT_TASK_CACHE_ITEM_STORAGE_PREFIX.length);
            let cacheKey = '';
            try {
                cacheKey = decodeURIComponent(encoded);
            } catch {
                cacheKey = encoded;
            }
            if (cacheKey && cacheKey !== protectedCacheKey && !activeKeys.has(cacheKey)) {
                window.localStorage.removeItem(storageKey);
            }
        });
        invalidateTaskCacheMemo();
    } catch {
        // If storage cleanup fails, the write path will report the actual cache write failure.
    }
}

function writeTaskCacheRows(cacheKey: string, rows: ReportTaskCacheItem[]) {
    const rowsForStorage = rows.map(stripCacheItemData);
    const raw = JSON.stringify(rowsForStorage);
    taskCacheRowsMemo.set(cacheKey, { raw, rows: rowsForStorage });
    taskCacheUrlIndexMemo.delete(cacheKey);
    const key = taskCacheStorageKey(cacheKey);
    try {
        window.localStorage.setItem(key, raw);
        return window.localStorage.getItem(key) === raw;
    } catch {
        reclaimReportTaskCacheStorage(cacheKey);
        try {
            window.localStorage.setItem(key, raw);
            return window.localStorage.getItem(key) === raw;
        } catch {
            return false;
        }
    }
}

function migrateLegacyTaskCacheStore() {
    if (legacyTaskCacheMigrated) return;
    legacyTaskCacheMigrated = true;
    try {
        const raw = window.localStorage.getItem(REPORT_TASK_CACHE_STORAGE_KEY);
        if (!raw) return;
        const all = JSON.parse(raw) as Record<string, ReportTaskCacheItem[]>;
        Object.entries(all).forEach(([cacheKey, rows]) => {
            if (Array.isArray(rows)) writeTaskCacheRows(cacheKey, rows);
        });
        window.localStorage.removeItem(REPORT_TASK_CACHE_STORAGE_KEY);
    } catch {
        // Corrupt or oversized legacy cache should not block the report page.
    }
}

function readTaskCacheRows(cacheKey: string): ReportTaskCacheItem[] {
    if (!cacheKey) return [];
    try {
        const key = taskCacheStorageKey(cacheKey);
        let raw = window.localStorage.getItem(key);
        if (raw === null) {
            migrateLegacyTaskCacheStore();
            raw = window.localStorage.getItem(key);
        }
        if (raw === null) return [];
        const memo = taskCacheRowsMemo.get(cacheKey);
        if (memo && memo.raw === raw) return memo.rows;
        const rows = JSON.parse(raw) as ReportTaskCacheItem[];
        const normalizedRows = Array.isArray(rows) ? rows : [];
        taskCacheRowsMemo.set(cacheKey, { raw, rows: normalizedRows });
        return normalizedRows;
    } catch {
        taskCacheRowsMemo.delete(cacheKey);
        taskCacheUrlIndexMemo.delete(cacheKey);
        return [];
    }
}

function clearLegacyReportTaskCaches() {
    try {
        if (window.localStorage.getItem(REPORT_TASK_CACHE_CLEANUP_STORAGE_KEY) !== '1') {
            LEGACY_REPORT_TASK_CACHE_STORAGE_KEYS.forEach(key => window.localStorage.removeItem(key));
            reportTaskCacheStorageKeys().forEach(key => window.localStorage.removeItem(key));
            window.localStorage.setItem(REPORT_TASK_CACHE_CLEANUP_STORAGE_KEY, '1');
            invalidateTaskCacheMemo();
        }
    } catch {
        // Storage cleanup must not block snapshot-backed report loading.
    }
    if (!legacyResponseCacheCleanupStarted && 'caches' in window) {
        legacyResponseCacheCleanupStarted = true;
        void window.caches.delete(REPORT_TASK_RESPONSE_CACHE_NAME).catch(() => false);
    }
}

if (typeof window !== 'undefined') {
    clearLegacyReportTaskCaches();
}

function stableSelectionKey(selection: ReportTaskSelection) {
    const normalized: Record<string, string> = {};
    Object.keys(selection)
        .sort()
        .forEach(key => {
            const value = String((selection as Record<string, unknown>)[key] || '').trim();
            if (value) normalized[key] = value;
        });
    return JSON.stringify(normalized);
}

function emitTaskChange() {
    const tasks = getReportTasks();
    listeners.forEach(listener => listener(tasks));
}

function saveTasks(tasks: ReportTask[]) {
    writeJson(REPORT_TASK_LIST_STORAGE_KEY, tasks);
    emitTaskChange();
}

function scheduleReportTaskRetry(taskId: string, delayMs = 8000) {
    if (retryTimers.has(taskId)) return;
    const timer = window.setTimeout(() => {
        retryTimers.delete(taskId);
        const task = getReportTaskById(taskId);
        if (task && isReportTaskCacheComplete(task)) return;
        startReportTaskPrefetch(taskId);
    }, delayMs);
    retryTimers.set(taskId, timer);
}

function formatGrade(selection: ReportTaskSelection) {
    const map: Record<string, string> = {
        '1': '本科',
        '2': '职本',
        '3': '高职',
        '4': '中职',
        '5': '技工'
    };
    return selection.grade_label || map[String(selection.grade || '')] || '未选择层级';
}

function formatRegion(selection: ReportTaskSelection) {
    return selection.city || selection.province || selection.region_area || selection.region || '全国';
}

function formatPositions(selection: ReportTaskSelection) {
    const value = String(selection.position_titles || '').trim();
    if (!value) return '未限定岗位';
    const parts = value.split(/[、,，]/u).map(item => item.trim()).filter(Boolean);
    if (parts.length <= 3) return parts.join('、');
    return `${parts.slice(0, 3).join('、')}等${parts.length}个岗位`;
}

function isCorruptSelectionText(value: string | undefined) {
    const text = String(value || '').trim();
    return Boolean(text) && /^[?\uFFFD]+$/u.test(text);
}

function normalizeReportProvinceName(value: string | undefined) {
    const text = String(value || '').trim();
    return REPORT_PROVINCE_ALIASES[text] || '';
}

function isValidReportProvinceName(value: string | undefined) {
    return Boolean(normalizeReportProvinceName(value));
}

function getInvalidReportSelectionReason(selection: ReportTaskSelection) {
    const invalidFields = ([
        ['major_title', selection.major_title],
        ['region', selection.region],
        ['region_area', selection.region_area],
        ['province', selection.province],
        ['city', selection.city],
        ['position_titles', selection.position_titles]
    ] as const)
        .filter(([, value]) => isCorruptSelectionText(value))
        .map(([key]) => key);
    if (selection.province && !isCorruptSelectionText(selection.province) && !isValidReportProvinceName(selection.province)) {
        invalidFields.push('province');
    }
    if (!invalidFields.length) return '';
    return `报告筛选参数疑似编码损坏：${invalidFields.join('、')}，已停止自动补缓存。请从选择页重新创建报告。`;
}

function buildReportUrl(selection: ReportTaskSelection) {
    const params = new URLSearchParams();
    Object.entries(selection).forEach(([key, value]) => {
        const text = String(value || '').trim();
        if (text) params.set(key, text);
    });
    const query = params.toString();
    return query ? `${REPORT_PATH}?${query}` : REPORT_PATH;
}

function appendTaskIdToReportUrl(reportUrl: string, taskId: string) {
    const url = new URL(reportUrl, window.location.origin);
    url.searchParams.set('task_id', taskId);
    return `${url.pathname}?${url.searchParams.toString()}`;
}

function persistReportSelection(selection: ReportTaskSelection) {
    const payload = {
        ...selection,
        regionArea: selection.region_area || selection.region || '',
        province: selection.province || '',
        city: selection.city || '',
        savedAt: nowIso()
    };
    const serialized = JSON.stringify(payload);
    try {
        window.sessionStorage.setItem(REPORT_SELECTION_STORAGE_KEY, serialized);
        window.localStorage.setItem(REPORT_SELECTION_STORAGE_KEY, serialized);
    } catch {
        // Query params remain the primary transport.
    }
}

function readCompletionLocks() {
    const locks = readJson<Record<string, ReportTaskCompletionLock>>(REPORT_TASK_COMPLETION_STORAGE_KEY, {});
    return locks && typeof locks === 'object' ? locks : {};
}

function writeCompletionLocks(locks: Record<string, ReportTaskCompletionLock>) {
    writeJson(REPORT_TASK_COMPLETION_STORAGE_KEY, locks);
}

function completionLockKeys(task: Pick<ReportTask, 'id' | 'cacheKey'>) {
    return Array.from(new Set([task.id, task.cacheKey].filter(Boolean)));
}

function hasCompletionLock(task: Pick<ReportTask, 'id' | 'cacheKey'>) {
    const locks = readCompletionLocks();
    return completionLockKeys(task).some(key => Boolean(locks[key]));
}

function markTaskCompleted(task: Pick<ReportTask, 'id' | 'cacheKey'>) {
    const locks = readCompletionLocks();
    const existing = completionLockKeys(task).map(key => locks[key]).find(Boolean);
    const lock: ReportTaskCompletionLock = existing || {
        taskId: task.id,
        cacheKey: task.cacheKey,
        completedAt: nowIso()
    };
    completionLockKeys(task).forEach(key => {
        locks[key] = lock;
    });
    writeCompletionLocks(locks);
}

function clearTaskCompletionLock(task: Pick<ReportTask, 'id' | 'cacheKey'>) {
    const locks = readCompletionLocks();
    completionLockKeys(task).forEach(key => {
        delete locks[key];
    });
    writeCompletionLocks(locks);
}

function forceCompletedTask(task: ReportTask, totalSteps = task.totalSteps || task.completedSteps || 0): ReportTask {
    const completedSteps = Number(totalSteps || task.completedSteps || 0);
    return {
        ...task,
        status: 'completed',
        progress: 100,
        totalSteps: Number(totalSteps || completedSteps || 0),
        completedSteps,
        processedSteps: completedSteps,
        currentStep: '报告数据缓存完成',
        error: ''
    };
}

function updateTask(taskId: string, patch: Partial<ReportTask>) {
    const tasks = getReportTasks();
    const next = tasks.map(task => {
        if (task.id !== taskId) return task;
        const merged = { ...task, ...patch, updatedAt: nowIso() };
        const cacheComplete = getMissingPrefetchItems(merged).length === 0;
        if (cacheComplete && (hasCompletionLock(task) || taskLooksComplete(task) || taskLooksComplete(merged) || merged.status === 'completed')) {
            markTaskCompleted(merged);
            return forceCompletedTask(merged);
        }
        if (!cacheComplete && (hasCompletionLock(task) || merged.status === 'completed')) {
            clearTaskCompletionLock(merged);
            return {
                ...merged,
                status: 'generating',
                progress: Math.min(Number(merged.progress || 0), 99),
                processedSteps: Math.max(Number(merged.processedSteps || 0), Number(merged.completedSteps || 0)),
                currentStep: '缓存缺项，正在补齐报告数据',
                error: merged.error || ''
            };
        }
        return merged;
    });
    saveTasks(next);
}

function cachePayload(task: ReportTask, item: ReportTaskCacheItem) {
    const list = readTaskCacheRows(task.cacheKey);
    const next = [...list.filter(row => row.key !== item.key), item];
    return writeTaskCacheRows(task.cacheKey, next);
}

async function cachePrefetchPayload(task: ReportTask, item: ReportTaskCacheItem) {
    let nextItem = item;
    if (item.ok && item.data !== undefined) {
        try {
            const cacheStorageKey = await writeResponseCacheStorage(task.cacheKey, item.key, item.data);
            if (cacheStorageKey) {
                nextItem = {
                    ...item,
                    data: undefined,
                    dataStorage: 'cache-storage',
                    cacheStorageKey
                };
            }
        } catch {
            nextItem = item;
        }
    }
    return cachePayload(task, nextItem);
}

export function cacheReportTaskResponse(
    task: ReportTask | string | null | undefined,
    item: Omit<ReportTaskCacheItem, 'cachedAt' | 'ok'> & { ok?: boolean; cachedAt?: string }
) {
    if (typeof task !== 'string' && task?.backendTask) return;
    const cacheKey = typeof task === 'string' ? task : task?.cacheKey;
    if (!cacheKey) return;
    const list = readTaskCacheRows(cacheKey);
    const nextItem: ReportTaskCacheItem = {
        ...item,
        ok: item.ok ?? true,
        cachedAt: item.cachedAt || nowIso()
    };
    const next = [...list.filter(row => row.key !== nextItem.key), nextItem];
    return writeTaskCacheRows(cacheKey, next);
}

function normalizeCacheUrl(value: string) {
    try {
        const url = new URL(value, window.location.origin);
        url.searchParams.delete('t');
        url.searchParams.delete('selection_context');
        if (url.pathname.endsWith('/api/sample-distribution')) {
            [
                'major_id',
                'major_title',
                'major',
                'professional',
                'grade',
                'grade_label',
                'position_l1_ids',
                'position_l2_ids',
                'position_l3_ids',
                'position_ids',
                'position_titles',
                'job_titles',
                'jobs'
            ].forEach(key => url.searchParams.delete(key));
        }
        if (url.pathname.endsWith('/api/province-key-enterprises')) {
            [
                'region',
                'region_area',
                'city',
                'district',
                'major_id',
                'major_title',
                'major',
                'professional',
                'grade',
                'grade_label',
                'position_l1_ids',
                'position_l2_ids',
                'position_l3_ids',
                'position_ids',
                'position_titles',
                'job_titles',
                'jobs'
            ].forEach(key => url.searchParams.delete(key));
        }
        if (url.pathname.endsWith('/api/dify/application-field')) {
            const allowed = new Set(['query', 'refresh']);
            Array.from(url.searchParams.keys()).forEach(key => {
                if (!allowed.has(key)) url.searchParams.delete(key);
            });
        }
        if (url.pathname.endsWith('/api/dify/section')) {
            const allowed = new Set(['id', 'refresh']);
            Array.from(url.searchParams.keys()).forEach(key => {
                if (!allowed.has(key)) url.searchParams.delete(key);
            });
        }
        const params = Array.from(url.searchParams.entries())
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([key, val]) => `${encodeURIComponent(key)}=${encodeURIComponent(val)}`)
            .join('&');
        return `${url.pathname}?${params}`;
    } catch {
        return value;
    }
}

function isNationalScopeRequest(url: URL) {
    return url.searchParams.get('scope') === 'national';
}

function hasPositionFilterParams(url: URL) {
    return Boolean(
        url.searchParams.get('position_ids')
        || url.searchParams.get('position_l3_ids')
        || url.searchParams.get('position_titles')
        || url.searchParams.get('job_titles')
        || url.searchParams.get('jobs')
    );
}

function isIndustryWideDistributionRequest(url: URL) {
    return !hasPositionFilterParams(url)
        && !url.searchParams.get('major_id')
        && !url.searchParams.get('major_title')
        && !url.searchParams.get('major')
        && !url.searchParams.get('professional');
}

function inferCacheItemKeyFromUrl(value: string) {
    try {
        const url = new URL(value, window.location.origin);
        const path = url.pathname;
        if (path.endsWith('/api/regional-policy-background')) return 'regional-policy-background';
        if (path.endsWith('/api/policy-store')) return 'policy-store';
        if (path.endsWith('/api/survey-purpose')) return 'survey-purpose';
        if (path.endsWith('/api/industry-scale')) return 'industry-scale';
        if (path.endsWith('/api/talent-demand-national-analysis') || path.endsWith('/api/national-demand-analysis')) return 'national-demand-analysis';
        if (path.endsWith('/api/talent-demand-map')) return 'talent-demand-map';
        if (path.endsWith('/api/talent-demand-rank')) {
            if (isNationalScopeRequest(url)) return 'national-rank';
            return hasPositionFilterParams(url) ? 'selected-job-rank' : 'regional-all-job-rank';
        }
        if (path.endsWith('/api/regional-job-demand-scope')) return 'regional-job-scope';
        if (path.endsWith('/api/education-distribution')) {
            return isIndustryWideDistributionRequest(url) ? 'education-industry' : 'education-selected';
        }
        if (path.endsWith('/api/experience-distribution')) {
            return isIndustryWideDistributionRequest(url) ? 'experience-industry' : 'experience-selected';
        }
        if (path.endsWith('/api/salary-distribution')) {
            return isIndustryWideDistributionRequest(url) ? 'salary-industry' : 'salary-selected';
        }
        if (path.endsWith('/api/sample-distribution')) {
            return url.searchParams.get('city') || url.searchParams.get('district') ? 'sample-distribution' : 'sample-distribution-province';
        }
        if (path.endsWith('/api/province-key-enterprises')) return 'province-key-enterprises';
        if (path.endsWith('/api/province-application-scenarios')) return 'province-application-scenarios';
        if (path.endsWith('/api/key-enterprise-recruitment')) return 'key-enterprise-recruitment';
        if (path.endsWith('/api/regional-industry-map')) {
            return url.searchParams.get('province') && !url.searchParams.get('city') && !url.searchParams.get('district')
                ? 'regional-industry-scoped-map'
                : 'regional-industry-map';
        }
        if (path.endsWith('/api/regional-industry-city-geo')) return 'regional-industry-city-geo';
        if (path.endsWith('/api/school-major-map')) return 'school-major-map';
        if (path.endsWith('/api/claw/school-distribution')) return 'province-school-distribution';
        if (path.endsWith('/api/province-school-distribution-analysis/deepseek')) return 'province-school-analysis';
        if (path.endsWith('/api/position-capability-profiles')) return 'position-capability-profiles';
        if (path.endsWith('/api/section-analysis')) {
            const section = url.searchParams.get('section');
            return section ? `section-analysis-${section}` : '';
        }
        if (path.endsWith('/api/claw/positions')) return 'claw-positions';
        if (path.endsWith('/api/dify/application-field')) {
            const fields = ['农林植保', '物流配送', '工业巡检', '地理测绘', '安防监控', '应急救援', '文旅体育'];
            const index = fields.indexOf(url.searchParams.get('query') || '');
            return index >= 0 ? `dify-application-field-${index + 1}` : '';
        }
        if (path.endsWith('/api/dify/section')) {
            const sectionId = url.searchParams.get('id') || '';
            return sectionId ? `dify-section-${sectionId}` : '';
        }
        return '';
    } catch {
        return '';
    }
}

function findCachedItemByUrlOrKey(rows: ReportTaskCacheItem[], value: string) {
    const target = normalizeCacheUrl(value);
    const urlHit = rows.find(item => item.ok && normalizeCacheUrl(item.url) === target);
    if (urlHit) return urlHit;
    const inferredKey = inferCacheItemKeyFromUrl(value);
    if (!inferredKey) return undefined;
    return rows.find(item => item.ok && item.key === inferredKey);
}

async function readCachedItemData(item: ReportTaskCacheItem): Promise<unknown | null> {
    if (!isCachedItemUsable(item)) return null;
    if (item.dataStorage === 'cache-storage') {
        return readResponseCacheStorage(item.cacheStorageKey || '');
    }
    return item.data ?? null;
}

async function readCachedResponseByUrl(value: string): Promise<unknown | null> {
    const tasks = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    const cacheKeys = Array.from(new Set(tasks.filter(task => !task.backendTask).map(task => task.cacheKey).filter(Boolean)));
    for (const cacheKey of cacheKeys) {
        const rows = readTaskCacheRows(cacheKey);
        const hit = findCachedItemByUrlOrKey(rows, value);
        if (hit) {
            const data = await readCachedItemData(hit);
            if (data !== null) return data;
        }
    }
    return null;
}

function readBackendReportTaskSnapshot(taskId: string, value: string): unknown | null {
    const payloads = reportTaskSnapshotPayloads.get(taskId);
    if (!payloads) return null;
    const urlIndex = reportTaskSnapshotUrlIndexes.get(taskId);
    const exactKey = urlIndex?.get(normalizeCacheUrl(value));
    const itemKey = exactKey || inferCacheItemKeyFromUrl(value);
    return itemKey && payloads.has(itemKey) ? payloads.get(itemKey) ?? null : null;
}

export function readReportTaskCachedResponse(task: ReportTask | string | null | undefined, value: string): unknown | null {
    if (typeof task !== 'string' && task?.backendTask) return readBackendReportTaskSnapshot(task.id, value);
    const cacheKey = typeof task === 'string' ? task : task?.cacheKey;
    if (!cacheKey) return null;
    const target = normalizeCacheUrl(value);
    let index = taskCacheUrlIndexMemo.get(cacheKey);
    if (!index) {
        const rows = readTaskCacheRows(cacheKey);
        index = new Map();
        rows.forEach(item => {
            if (item.ok) index!.set(normalizeCacheUrl(item.url), item);
        });
        taskCacheUrlIndexMemo.set(cacheKey, index);
    }
    const hit = index.get(target);
    if (!hit) {
        const inferredKey = inferCacheItemKeyFromUrl(value);
        if (!inferredKey) return null;
        const keyHit = readTaskCacheRows(cacheKey).find(item => item.ok && item.key === inferredKey);
        if (!keyHit || keyHit.dataStorage === 'cache-storage') return null;
        return isCachedItemUsable(keyHit) ? keyHit.data ?? null : null;
    }
    if (hit.dataStorage === 'cache-storage') return null;
    return isCachedItemUsable(hit) ? hit.data ?? null : null;
}

export async function readReportTaskCachedResponseAsync(task: ReportTask | string | null | undefined, value: string): Promise<unknown | null> {
    if (typeof task !== 'string' && task?.backendTask) {
        let cached = readBackendReportTaskSnapshot(task.id, value);
        if (cached !== null) return cached;
        const registered = reportTaskSnapshotManifests.get(task.id);
        if (registered && (registered.status !== 'completed' || !registered.snapshotReady)) return null;
        await hydrateReportTaskSnapshot(task);
        cached = readBackendReportTaskSnapshot(task.id, value);
        return cached;
    }
    const cacheKey = typeof task === 'string' ? task : task?.cacheKey;
    if (!cacheKey) return null;
    const rows = readTaskCacheRows(cacheKey);
    const hit = findCachedItemByUrlOrKey(rows, value);
    return hit ? readCachedItemData(hit) : null;
}

function getTaskCacheRows(task: ReportTask) {
    return readTaskCacheRows(task.cacheKey);
}

function readPayloadRecord(value: unknown): Record<string, unknown> {
    return value && typeof value === 'object' ? value as Record<string, unknown> : {};
}

function readResponseDataRecord(value: unknown): Record<string, unknown> {
    const payload = readPayloadRecord(value);
    const data = payload.data;
    return data && typeof data === 'object' ? data as Record<string, unknown> : payload;
}

function isSampleDistributionPayloadComplete(data: unknown) {
    const record = readResponseDataRecord(data);
    const total = Number(record.total || record.enterpriseTotal || 0);
    if (total <= 0) return true;
    const rowGroups = [
        record.enterpriseTypes,
        record.chartRows,
        record.selectionPathRows,
        record.chainCategoryRows,
        record.chainIndustryRows,
        record.categoryRows,
        record.industryRows,
        record.chainDistribution,
        record.industryChainRows,
        record.provinces
    ];
    return rowGroups.some(rows => Array.isArray(rows) && rows.some(row => {
        const item = readPayloadRecord(row);
        return Math.max(0, Number(item.count || item.value || item.total || 0)) > 0;
    }));
}

function isPrefetchRequestSuccessful(data: unknown) {
    const payload = readPayloadRecord(data);
    if ('raw' in payload) return false;
    return payload.ok !== false && payload.success !== false;
}

function isIndustryScalePayloadComplete(data: unknown) {
    const record = readResponseDataRecord(data);
    const content = String(record.content || record.dataDescription || record.data_description || '').trim();
    const analysis = String(record.analysis || record.summary || '').trim();
    return Boolean(content || analysis);
}

function isCachedItemUsable(item: ReportTaskCacheItem) {
    if (item.ok && item.dataStorage === 'cache-storage' && item.cacheStorageKey) return true;
    if (!item.ok || !isPrefetchRequestSuccessful(item.data)) return false;
    if (item.key === 'industry-scale') {
        return isIndustryScalePayloadComplete(item.data);
    }
    if (item.key === 'sample-distribution' || item.key === 'sample-distribution-province') {
        return isSampleDistributionPayloadComplete(item.data);
    }
    return true;
}

function taskLooksComplete(task: ReportTask) {
    const progress = Number(task.progress || 0);
    const completedSteps = Number(task.completedSteps || 0);
    const totalSteps = Number(task.totalSteps || 0);
    const currentStep = String(task.currentStep || '');
    return progress >= 100
        && totalSteps > 0
        && completedSteps >= totalSteps
        && /报告数据缓存完成|缓存完成/u.test(currentStep)
        && !/未完成|待重试/u.test(currentStep);
}

function getUsableCachedPrefetchKeys(task: ReportTask) {
    return new Set(getTaskCacheRows(task)
        .filter(isCachedItemUsable)
        .map(row => row.key));
}

function getMissingPrefetchItems(task: ReportTask) {
    const okKeys = getUsableCachedPrefetchKeys(task);
    return buildPrefetchPlan(task.selection).filter(item => !okKeys.has(item.key));
}

export function isReportTaskCacheComplete(task: ReportTask) {
    if (task.backendTask) {
        return task.status === 'completed' && Number(task.progress || 0) >= 100;
    }
    return getMissingPrefetchItems(task).length === 0;
}

function hydrateReportTaskProgress(task: ReportTask): ReportTask {
    if (task.backendTask) {
        return {
            ...task,
            progress: Math.min(Number(task.progress || 0), task.status === 'completed' ? 100 : 99),
            completedSteps: Number(task.completedSteps || 0),
            processedSteps: Number(task.processedSteps || task.completedSteps || 0),
            totalSteps: Number(task.totalSteps || 0)
        };
    }
    const invalidReason = getInvalidReportSelectionReason(task.selection);
    if (invalidReason) {
        clearTaskCompletionLock(task);
        return {
            ...task,
            status: 'failed',
            progress: Math.min(Number(task.progress || 0), 99),
            currentStep: '筛选参数损坏，需重新创建报告',
            error: invalidReason
        };
    }
    const plan = buildPrefetchPlan(task.selection);
    const totalSteps = plan.length || task.totalSteps || 0;
    const okKeys = getUsableCachedPrefetchKeys(task);
    const cachedCompletedSteps = totalSteps
        ? plan.filter(item => okKeys.has(item.key)).length
        : task.completedSteps || 0;
    const cacheComplete = totalSteps > 0 && cachedCompletedSteps >= totalSteps;
    if (cacheComplete) {
        markTaskCompleted(task);
        return forceCompletedTask(task, totalSteps || Number(task.completedSteps || 0));
    }
    const completedSteps = cachedCompletedSteps;
    const progress = totalSteps ? Math.round((completedSteps / totalSteps) * 100) : task.progress || 0;
    if (hasCompletionLock(task) || task.status === 'completed' || taskLooksComplete(task)) {
        clearTaskCompletionLock(task);
    }
    return {
        ...task,
        status: task.status === 'completed' ? 'generating' : task.status,
        totalSteps,
        completedSteps,
        processedSteps: Math.max(Number(task.processedSteps || 0), completedSteps),
        progress: Math.min(Math.max(progress, Number(task.progress || 0)), 99),
        currentStep: completedSteps > 0 ? '缓存缺项，正在补齐报告数据' : (task.currentStep || '等待开始缓存')
    };
}

export function repairReportTaskStatuses() {
    const rawTasks = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    if (!Array.isArray(rawTasks) || !rawTasks.length) return getReportTasks();
    const hydrated = rawTasks.map(hydrateReportTaskProgress);
    const changed = hydrated.some((task, index) => {
        const raw = rawTasks[index];
        return raw.status !== task.status
            || raw.progress !== task.progress
            || raw.completedSteps !== task.completedSteps
            || raw.totalSteps !== task.totalSteps
            || raw.currentStep !== task.currentStep;
    });
    if (changed) saveTasks(hydrated);
    return hydrated;
}

export function createCachedJsonResponse(data: unknown) {
    return new Response(JSON.stringify(data), {
        status: 200,
        headers: {
            'Content-Type': 'application/json; charset=utf-8',
            'X-Talent-Report-Cache': '1'
        }
    });
}

function apiUrl(path: string, selection: ReportTaskSelection, mode: 'report' | 'industryWide' | 'regionalJobs' | 'nationalRank' = 'report') {
    const url = new URL(`${getPolicyContentBaseUrl()}${path}`, window.location.origin);
    if (mode === 'nationalRank') {
        url.searchParams.set('scope', 'national');
        url.searchParams.set('limit', '20');
        return url;
    }
    if (mode === 'industryWide') {
        const region = selection.region_area || selection.region;
        if (region && region !== '全国') {
            url.searchParams.set('region', region);
            url.searchParams.set('region_area', region);
        }
        return url;
    }
    if (selection.major_id) url.searchParams.set('major_id', selection.major_id);
    if (selection.major_title) {
        url.searchParams.set('major_title', selection.major_title);
        url.searchParams.set('major', selection.major_title);
        url.searchParams.set('professional', selection.major_title);
    }
    const region = selection.region_area || selection.region;
    if (mode === 'regionalJobs' && region && region !== '全国') {
        url.searchParams.set('region', region);
        url.searchParams.set('region_area', region);
    } else {
        if (region) {
            url.searchParams.set('region', region);
            url.searchParams.set('region_area', region);
        }
        if (selection.province) url.searchParams.set('province', selection.province);
        if (selection.city) url.searchParams.set('city', selection.city);
        if (selection.district) url.searchParams.set('district', selection.district);
    }
    if (selection.position_ids) url.searchParams.set('position_ids', selection.position_ids);
    if (selection.position_l3_ids || selection.position_ids) url.searchParams.set('position_l3_ids', selection.position_l3_ids || selection.position_ids || '');
    if (selection.position_titles) {
        url.searchParams.set('position_titles', selection.position_titles);
        url.searchParams.set('job_titles', selection.position_titles);
        url.searchParams.set('jobs', selection.position_titles);
    }
    if (selection.grade) url.searchParams.set('grade', selection.grade);
    if (selection.grade_label) url.searchParams.set('grade_label', selection.grade_label);
    return url;
}

function apiUrlWithSelectionContext(path: string, selection: ReportTaskSelection) {
    const url = apiUrl(path, selection, 'report');
    url.searchParams.set('selection_context', buildSelectionContext(selection));
    return url;
}

function nationalScopeApiUrl(path: string) {
    const url = new URL(`${getPolicyContentBaseUrl()}${path}`, window.location.origin);
    url.searchParams.set('scope', 'national');
    return url;
}

function provinceOnlyApiUrl(path: string, selection: ReportTaskSelection) {
    const url = new URL(`${getPolicyContentBaseUrl()}${path}`, window.location.origin);
    const province = normalizeReportProvinceName(selection.province);
    if (province) url.searchParams.set('province', province);
    return url;
}

function provinceScopedIndustryMapUrl(selection: ReportTaskSelection) {
    const url = new URL(`${getPolicyContentBaseUrl()}/api/regional-industry-map`, window.location.origin);
    const province = normalizeReportProvinceName(selection.province);
    if (province) url.searchParams.set('province', province);
    if (selection.region_area || selection.region) {
        url.searchParams.set('region', selection.region_area || selection.region || '');
    } else if (province) {
        url.searchParams.set('region_area', province);
    }
    return url;
}

function regionalJobDemandScopeUrl(selection: ReportTaskSelection) {
    const url = new URL(`${getPolicyContentBaseUrl()}/api/regional-job-demand-scope`, window.location.origin);
    if (selection.major_id) url.searchParams.set('major_id', selection.major_id);
    if (selection.major_title) {
        url.searchParams.set('major_title', selection.major_title);
        url.searchParams.set('major', selection.major_title);
        url.searchParams.set('professional', selection.major_title);
    }
    const region = selection.region_area || selection.region;
    if (region && region !== '全国') {
        url.searchParams.set('region', region);
        url.searchParams.set('region_area', region);
    } else {
        if (selection.province) url.searchParams.set('province', selection.province);
        if (selection.city) url.searchParams.set('city', selection.city);
        if (selection.district) url.searchParams.set('district', selection.district);
    }
    url.searchParams.set('limit', '20');
    return url;
}

function selectedSchoolLevel(selection: ReportTaskSelection) {
    return selection.grade_label || ({
        '1': '本科',
        '2': '职本',
        '3': '高职',
        '4': '中职',
        '5': '技工'
    } as Record<string, string>)[String(selection.grade || '')] || '';
}

function selectedSchoolLevelApiType(selection: ReportTaskSelection) {
    const label = selectedSchoolLevel(selection);
    return ({
        '本科': '普通本科',
        '职本': '职业本科',
        '高职': '高职专科',
        '中职': '中等职业学校'
    } as Record<string, string>)[label] || label;
}

function numberList(value: string | undefined) {
    return String(value || '')
        .split(',')
        .map(item => Number(item.trim()))
        .filter(item => Number.isFinite(item) && item > 0);
}

function positionTitleList(selection: ReportTaskSelection) {
    return String(selection.position_titles || '')
        .split(/[、,，]/u)
        .map(item => item.trim())
        .filter(Boolean);
}

function reportSelectionContextObject(selection: ReportTaskSelection) {
    const positionIds = numberList(selection.position_l3_ids || selection.position_ids);
    const titles = positionTitleList(selection);
    return {
        majorId: Number(selection.major_id || 0),
        majorTitle: selection.major_title || '',
        grade: selection.grade || '',
        gradeLabel: selectedSchoolLevel(selection),
        regionArea: selection.region_area || selection.region || '',
        province: selection.province || '',
        city: selection.city || '',
        district: selection.district || '',
        regionLabel: selection.district || selection.city || selection.province || selection.region_area || selection.region || '全国',
        positionL1Ids: [],
        positionL2Ids: [],
        positionL3Ids: positionIds,
        effectivePositionIds: positionIds,
        positionLabels: titles,
        positionLabel: titles.join('、'),
        hasPositionFilter: Boolean(positionIds.length || titles.length)
    };
}

function reportSelectionContextText(selection: ReportTaskSelection) {
    const context = reportSelectionContextObject(selection);
    return [
        context.majorTitle ? `专业：${context.majorTitle}` : '',
        context.gradeLabel ? `学历层次：${context.gradeLabel}` : '',
        context.regionArea ? `大区：${context.regionArea}` : '',
        `地区：${context.regionLabel}`,
        context.positionLabel ? `重点岗位：${context.positionLabel}` : '',
        context.effectivePositionIds.length ? `有效岗位三级ID：${context.effectivePositionIds.join(',')}` : ''
    ].filter(Boolean).join('；');
}

function schoolMajorMapUrl(selection: ReportTaskSelection) {
    const url = apiUrl('/api/school-major-map', { ...selection, major_title: '', position_ids: '', position_l3_ids: '', position_titles: '' }, 'report');
    if (selectedSchoolLevelApiType(selection)) url.searchParams.set('school_level', selectedSchoolLevelApiType(selection));
    return url;
}

function selectedDistributionUrl(path: string, selection: ReportTaskSelection) {
    const url = new URL(`${getPolicyContentBaseUrl()}${path}`, window.location.origin);
    if (selection.major_id) url.searchParams.set('major_id', selection.major_id);
    if (selection.major_title) {
        url.searchParams.set('major_title', selection.major_title);
        url.searchParams.set('major', selection.major_title);
        url.searchParams.set('professional', selection.major_title);
    }
    const region = selection.region_area || selection.region;
    if (region) {
        url.searchParams.set('region', region);
        url.searchParams.set('region_area', region);
    }
    if (!region || region === '全国') {
        if (selection.province) url.searchParams.set('province', selection.province);
        if (selection.city) url.searchParams.set('city', selection.city);
        if (selection.district) url.searchParams.set('district', selection.district);
    }
    if (selection.position_ids) url.searchParams.set('position_ids', selection.position_ids);
    if (selection.position_l3_ids || selection.position_ids) url.searchParams.set('position_l3_ids', selection.position_l3_ids || selection.position_ids || '');
    if (selection.position_titles) {
        url.searchParams.set('position_titles', selection.position_titles);
        url.searchParams.set('job_titles', selection.position_titles);
        url.searchParams.set('jobs', selection.position_titles);
    }
    if (selection.grade) url.searchParams.set('grade', selection.grade);
    if (selection.grade_label) url.searchParams.set('grade_label', selection.grade_label);
    url.searchParams.set('selection_context', buildSelectionContext(selection));
    return url;
}

function talentRankUrl(selection: ReportTaskSelection, rankScope: 'national' | 'selected', options: { includeMajor?: boolean; includePositions?: boolean; forceMacroRegion?: boolean } = {}) {
    const url = new URL(`${getPolicyContentBaseUrl()}/api/talent-demand-rank`, window.location.origin);
    url.searchParams.set('limit', '20');
    if (rankScope === 'national') {
        url.searchParams.set('scope', 'national');
        return url;
    }
    const includeMajor = options.includeMajor !== false;
    const includePositions = options.includePositions !== false;
    const region = selection.region_area || selection.region;
    if (options.forceMacroRegion && region && region !== '全国') {
        url.searchParams.set('region', region);
        url.searchParams.set('region_area', region);
    } else {
        if (region) {
            url.searchParams.set('region', region);
            url.searchParams.set('region_area', region);
        }
        if (selection.province) url.searchParams.set('province', selection.province);
        if (selection.city) url.searchParams.set('city', selection.city);
        if (selection.district) url.searchParams.set('district', selection.district);
    }
    if (includeMajor) {
        if (selection.major_id) url.searchParams.set('major_id', selection.major_id);
        if (selection.major_title) {
            url.searchParams.set('major_title', selection.major_title);
            url.searchParams.set('major', selection.major_title);
            url.searchParams.set('professional', selection.major_title);
        }
    }
    if (includePositions) {
        if (selection.position_ids) url.searchParams.set('position_ids', selection.position_ids);
        if (selection.position_l3_ids || selection.position_ids) url.searchParams.set('position_l3_ids', selection.position_l3_ids || selection.position_ids || '');
        if (selection.position_titles) {
            url.searchParams.set('position_titles', selection.position_titles);
            url.searchParams.set('job_titles', selection.position_titles);
            url.searchParams.set('jobs', selection.position_titles);
        }
        url.searchParams.set('selection_context', buildSelectionContext(selection));
    }
    if (selection.grade) url.searchParams.set('grade', selection.grade);
    if (selection.grade_label) url.searchParams.set('grade_label', selection.grade_label);
    return url;
}

function provinceSchoolDistributionUrl(selection: ReportTaskSelection, majorId = selection.major_id || '') {
    const url = new URL(`${getPolicyContentBaseUrl()}/api/claw/school-distribution`, window.location.origin);
    if (majorId) url.searchParams.set('major_id', String(majorId));
    const province = normalizeReportProvinceName(selection.province);
    if (province) url.searchParams.set('province', province);
    url.searchParams.set('limit', '20000');
    if (selectedSchoolLevelApiType(selection)) url.searchParams.set('school_level', selectedSchoolLevelApiType(selection));
    return url;
}

function provinceSchoolAnalysisUrl(selection: ReportTaskSelection) {
    const url = new URL(`${getPolicyContentBaseUrl()}/api/province-school-distribution-analysis/deepseek`, window.location.origin);
    if (selection.major_id) url.searchParams.set('major_id', selection.major_id);
    const province = normalizeReportProvinceName(selection.province);
    if (province) url.searchParams.set('province', province);
    if (selection.major_title) url.searchParams.set('major_title', selection.major_title);
    if (selectedSchoolLevelApiType(selection)) url.searchParams.set('school_level', selectedSchoolLevelApiType(selection));
    return url;
}

function buildSelectionContext(selection: ReportTaskSelection) {
    const positionIds = (selection.position_l3_ids || selection.position_ids || '')
        .split(',')
        .map(item => Number(item.trim()))
        .filter(item => Number.isFinite(item) && item > 0);
    const titles = String(selection.position_titles || '')
        .split(/[、,，]/u)
        .map(item => item.trim())
        .filter(Boolean);
    return JSON.stringify({
        majorId: Number(selection.major_id || 0),
        majorTitle: selection.major_title || '',
        grade: selection.grade || '',
        gradeLabel: selectedSchoolLevel(selection),
        regionArea: selection.region_area || selection.region || '',
        province: selection.province || '',
        city: selection.city || '',
        district: selection.district || '',
        positionL1Ids: [],
        positionL2Ids: [],
        positionL3Ids: positionIds,
        effectivePositionIds: positionIds,
        positionLabels: titles,
        positionLabel: titles.join('、'),
        hasPositionFilter: Boolean(positionIds.length || titles.length)
    });
}

function sampleDistributionUrl(selection: ReportTaskSelection) {
    const url = new URL(getSampleDistributionEndpoint(), window.location.origin);
    const region = selection.region_area || selection.region;
    if (region) {
        url.searchParams.set('region', region);
        url.searchParams.set('region_area', region);
    }
    if (selection.province) url.searchParams.set('province', selection.province);
    if (selection.city) url.searchParams.set('city', selection.city);
    if (selection.district) url.searchParams.set('district', selection.district);
    return url;
}

function positionCapabilityProfilesUrl(selection: ReportTaskSelection) {
    const url = new URL(`${getPolicyContentBaseUrl()}/api/position-capability-profiles`, window.location.origin);
    const positionIds = numberList(selection.position_l3_ids || selection.position_ids);
    const titles = positionTitleList(selection);
    if (positionIds.length) url.searchParams.set('position_ids', positionIds.join(','));
    if (titles.length) {
        const titleText = titles.join('、');
        url.searchParams.set('position_titles', titleText);
        url.searchParams.set('job_titles', titleText);
        url.searchParams.set('jobs', titleText);
    }
    return url;
}

function positionCapabilityProfilesPrefetchItems(selection: ReportTaskSelection): ReportTaskPrefetchItem[] {
    const positionIds = numberList(selection.position_l3_ids || selection.position_ids);
    const titles = positionTitleList(selection);
    if (!positionIds.length && !titles.length) return [];
    return [{
        key: 'position-capability-profiles',
        label: '岗位能力画像',
        url: positionCapabilityProfilesUrl(selection)
    }];
}

function sectionAnalysisUrl(section: number) {
    const url = new URL(`${getPolicyContentBaseUrl()}/api/section-analysis`, window.location.origin);
    url.searchParams.set('section', String(section));
    return url;
}

function conclusionSectionAnalysisPrefetchItems(selection: ReportTaskSelection): ReportTaskPrefetchItem[] {
    const context = reportSelectionContextObject(selection);
    const commonBody = {
        province: context.province,
        region: context.regionArea,
        city: context.city,
        district: context.district,
        major: context.majorTitle || '全专业',
        selection: context,
        selectionContext: reportSelectionContextText(selection),
        position_ids: context.effectivePositionIds.join(','),
        position_l1_ids: context.positionL1Ids.join(','),
        position_l2_ids: context.positionL2Ids.join(','),
        position_l3_ids: context.positionL3Ids.join(','),
        position_titles: context.positionLabel || ''
    };
    return [
        { section: 101, id: 'conclusion-regional-layout', label: '结论：空间布局' },
        { section: 102, id: 'conclusion-job-demand', label: '结论：岗位需求' },
        { section: 103, id: 'conclusion-education-experience', label: '结论：学历经验' },
        { section: 104, id: 'conclusion-capability', label: '结论：岗位能力' }
    ].map(item => ({
        key: `section-analysis-${item.section}`,
        label: item.label,
        url: sectionAnalysisUrl(item.section),
        method: 'POST' as const,
        body: { ...commonBody, section: item.section },
        timeoutMs: item.section === 101 ? REPORT_TASK_SLOW_TEXT_PREFETCH_TIMEOUT_MS : undefined
    }));
}

function buildPrefetchPlan(selection: ReportTaskSelection) {
    return [
        { key: 'regional-policy-background', label: '区域背景', url: apiUrlWithSelectionContext('/api/regional-policy-background', selection) },
        { key: 'industry-scale', label: '产业规模分析', url: apiUrlWithSelectionContext('/api/industry-scale', selection) },
        { key: 'national-demand-analysis', label: '全国需求分析', url: nationalScopeApiUrl('/api/talent-demand-national-analysis') },
        { key: 'talent-demand-map', label: '全国岗位地图', url: nationalScopeApiUrl('/api/talent-demand-map') },
        { key: 'national-rank', label: '全国岗位需求', url: talentRankUrl(selection, 'national') },
        { key: 'selected-job-rank', label: '选中岗位需求', url: talentRankUrl(selection, 'selected', { includeMajor: false, includePositions: true, forceMacroRegion: true }) },
        { key: 'regional-all-job-rank', label: '区域全部岗位', url: talentRankUrl(selection, 'selected', { includeMajor: false, includePositions: false, forceMacroRegion: true }) },
        { key: 'regional-job-scope', label: '区域岗位分布', url: regionalJobDemandScopeUrl(selection) },
        { key: 'education-industry', label: '学历层次结构', url: apiUrl('/api/education-distribution', selection, 'industryWide') },
        { key: 'education-selected', label: '岗位学历分布', url: selectedDistributionUrl('/api/education-distribution', selection) },
        { key: 'experience-industry', label: '经验要求结构', url: apiUrl('/api/experience-distribution', selection, 'industryWide') },
        { key: 'experience-selected', label: '岗位经验分布', url: selectedDistributionUrl('/api/experience-distribution', selection) },
        { key: 'salary-industry', label: '薪资待遇结构', url: apiUrl('/api/salary-distribution', selection, 'industryWide') },
        { key: 'salary-selected', label: '岗位薪资分布', url: selectedDistributionUrl('/api/salary-distribution', selection) },
        { key: 'sample-distribution', label: '样本企业分布', url: sampleDistributionUrl(selection) },
        { key: 'sample-distribution-province', label: '省级企业类型', url: sampleDistributionUrl({ ...selection, city: '', district: '', major_id: '', major_title: '', grade: '', position_ids: '', position_l3_ids: '', position_titles: '' }) },
        { key: 'province-key-enterprises', label: '省级重点企业', url: provinceOnlyApiUrl('/api/province-key-enterprises', selection) },
        { key: 'province-application-scenarios', label: '省级应用场景', url: provinceOnlyApiUrl('/api/province-application-scenarios', selection) },
        { key: 'key-enterprise-recruitment', label: '重点企业招聘', url: apiUrl('/api/key-enterprise-recruitment', selection, 'report') },
        { key: 'regional-industry-map', label: '区域产业地图', url: apiUrl('/api/regional-industry-map', selection, 'report') },
        { key: 'regional-industry-scoped-map', label: '省级空间布局', url: provinceScopedIndustryMapUrl(selection) },
        { key: 'regional-industry-city-geo', label: '省内市级底图', url: provinceOnlyApiUrl('/api/regional-industry-city-geo', selection) },
        { key: 'school-major-map', label: '全国院校专业分布', url: schoolMajorMapUrl(selection) },
        { key: 'province-school-distribution', label: '省域院校分布', url: provinceSchoolDistributionUrl(selection) },
        { key: 'province-school-analysis', label: '省域院校分析', url: provinceSchoolAnalysisUrl(selection) },
        ...positionCapabilityProfilesPrefetchItems(selection),
        ...conclusionSectionAnalysisPrefetchItems(selection),
        { key: 'claw-positions', label: '岗位分类树', url: new URL(`${getPolicyContentBaseUrl()}/api/claw/positions`, window.location.origin) }
    ];
}

async function fetchJson(item: ReportTaskPrefetchItem) {
    const url = new URL(item.url.toString());
    url.searchParams.set('t', String(Date.now()));
    const method = item.method || 'GET';
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), item.timeoutMs || REPORT_TASK_PREFETCH_TIMEOUT_MS);
    try {
        const response = await fetch(url.toString(), {
            method,
            cache: 'no-store',
            headers: method === 'POST' ? { 'Content-Type': 'application/json; charset=utf-8' } : undefined,
            body: method === 'POST' ? JSON.stringify(item.body || {}) : undefined,
            signal: controller.signal
        });
        const text = await response.text();
        let data: unknown = null;
        try {
            data = text ? JSON.parse(text) : null;
        } catch {
            data = { raw: text.slice(0, 300) };
        }
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        if (readPayloadRecord(data).raw) throw new Error('接口未返回 JSON 数据');
        return data;
    } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') {
            throw new Error(`${item.label}请求超时`);
        }
        throw error;
    } finally {
        window.clearTimeout(timeout);
    }
}

export function getReportTasks(): ReportTask[] {
    clearLegacyReportTaskCaches();
    const tasks = readJson<ReportTask[]>(REPORT_TASK_LIST_STORAGE_KEY, []);
    return Array.isArray(tasks) ? tasks.filter(task => task?.backendTask).map(hydrateReportTaskProgress) : [];
}

export function getReportTaskById(taskId: string) {
    if (!taskId) return null;
    return getReportTasks().find(task => task.id === taskId) || null;
}

export function getReportTaskBySelection(selection: ReportTaskSelection) {
    const cacheKey = stableSelectionKey(selection);
    return getReportTasks().find(task => task.cacheKey === cacheKey) || null;
}

export function deleteReportTask(taskId: string) {
    if (!taskId) return;
    const task = getReportTaskById(taskId);
    if (!task) return;
    const timer = retryTimers.get(taskId);
    if (timer) {
        window.clearTimeout(timer);
        retryTimers.delete(taskId);
    }
    inFlightTasks.delete(taskId);
    const tasks = getReportTasks().filter(item => item.id !== taskId);
    clearTaskCompletionLock(task);
    writeTaskCacheRows(task.cacheKey, []);
    saveTasks(tasks);
    if (task.backendTask) {
        void deleteBackendReportTask(taskId).catch(() => null);
    }
}

export function subscribeReportTasks(listener: TaskListener) {
    listeners.add(listener);
    listener(getReportTasks());
    void refreshReportTasksFromBackend().catch(() => null);
    return () => listeners.delete(listener);
}

export function getCreateReportPath() {
    return SELECT_PATH;
}

export function createReportTask(selection: ReportTaskSelection, options: CreateReportTaskOptions = {}) {
    const invalidReason = getInvalidReportSelectionReason(selection);
    if (invalidReason) {
        throw new Error(invalidReason);
    }
    const now = nowIso();
    const localTaskId = `pending-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const optimisticTask: ReportTask = {
        id: localTaskId,
        selection,
        title: `${selection.major_title || '未选择专业'}专业人才需求调研报告`,
        regionLabel: formatRegion(selection),
        majorLabel: selection.major_title || '未选择专业',
        gradeLabel: formatGrade(selection),
        positionLabel: formatPositions(selection),
        status: 'generating',
        progress: 0,
        completedSteps: 0,
        processedSteps: 0,
        totalSteps: buildPrefetchPlan(selection).length,
        currentStep: '正在提交报告任务',
        createdAt: now,
        updatedAt: now,
        reportPath: REPORT_PATH,
        reportUrl: appendTaskIdToReportUrl(buildReportUrl(selection), localTaskId),
        cacheKey: stableSelectionKey(selection),
        backendTask: true
    };
    saveTasks([optimisticTask, ...getReportTasks()].slice(0, 20));
    persistReportSelection(selection);
    void createBackendReportTask(selection, options)
        .then(task => {
            saveTasks([task, ...getReportTasks().filter(item => item.id !== localTaskId && item.id !== task.id)].slice(0, 20));
        })
        .catch(error => {
            updateTask(localTaskId, {
                status: 'failed',
                currentStep: '报告任务提交失败',
                error: error instanceof Error ? error.message : String(error)
            });
        });
    return optimisticTask;
}

export function prepareReportTaskForOpen(task: ReportTask) {
    persistReportSelection(task.selection);
}

export function ensureReportTaskCache(taskId: string) {
    const task = getReportTasks().find(item => item.id === taskId);
    if (!task) return;
    if (task.backendTask) {
        if (task.status !== 'completed') {
            void startBackendReportTask(taskId).catch(error => {
                updateTask(taskId, {
                    status: 'failed',
                    currentStep: '报告任务启动失败',
                    error: error instanceof Error ? error.message : String(error)
                });
            });
        }
        return;
    }
    const invalidReason = getInvalidReportSelectionReason(task.selection);
    if (invalidReason) {
        updateTask(taskId, {
            status: 'failed',
            currentStep: '筛选参数损坏，需重新创建报告',
            error: invalidReason
        });
        return;
    }
    if (isReportTaskCacheComplete(task)) {
        markTaskCompleted(task);
        updateTask(taskId, {
            status: 'completed',
            progress: 100,
            completedSteps: task.totalSteps || task.completedSteps,
            processedSteps: task.totalSteps || task.completedSteps,
            totalSteps: task.totalSteps,
            currentStep: '报告数据缓存完成',
            error: ''
        });
        return;
    }
    if (inFlightTasks.has(taskId)) return;
    clearTaskCompletionLock(task);
    updateTask(taskId, {
        status: 'generating',
        currentStep: '缓存缺项，正在补齐报告数据'
    });
    startReportTaskPrefetch(taskId);
}

export function installReportTaskFetchCache() {
    if (fetchCacheInstalled || typeof window === 'undefined') return;
    clearLegacyReportTaskCaches();
    fetchCacheInstalled = true;
    const originalFetch = window.fetch.bind(window);
    window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
        const method = String(init?.method || (input instanceof Request ? input.method : 'GET') || 'GET').toUpperCase();
        if (method === 'GET') {
            const url = typeof input === 'string'
                ? input
                : input instanceof URL
                    ? input.toString()
                    : input.url;
            const cached = await readCachedResponseByUrl(url);
            if (cached !== null) {
                return createCachedJsonResponse(cached);
            }
        }
        return originalFetch(input, init);
    };
}

export async function startReportTaskPrefetch(taskId: string) {
    if (inFlightTasks.has(taskId)) return;
    const task = getReportTasks().find(item => item.id === taskId);
    if (!task) return;
    if (task.backendTask) {
        if (task.status !== 'completed') await startBackendReportTask(taskId);
        return;
    }
    const invalidReason = getInvalidReportSelectionReason(task.selection);
    if (invalidReason) {
        clearTaskCompletionLock(task);
        updateTask(taskId, {
            status: 'failed',
            currentStep: '筛选参数损坏，需重新创建报告',
            error: invalidReason
        });
        return;
    }
    if (isReportTaskCacheComplete(task)) {
        markTaskCompleted(task);
        updateTask(taskId, {
            status: 'completed',
            progress: 100,
            completedSteps: task.totalSteps || task.completedSteps,
            totalSteps: task.totalSteps,
            currentStep: '报告数据缓存完成',
            error: ''
        });
        return;
    }
    clearTaskCompletionLock(task);
    inFlightTasks.add(taskId);
    const fullPlan = buildPrefetchPlan(task.selection);
    const plan = getMissingPrefetchItems(task);
    if (!plan.length) {
        markTaskCompleted(task);
        updateTask(taskId, {
            status: 'completed',
            progress: 100,
            completedSteps: fullPlan.length,
            processedSteps: fullPlan.length,
            totalSteps: fullPlan.length,
            currentStep: '报告数据缓存完成',
            error: ''
        });
        inFlightTasks.delete(taskId);
        return;
    }
    const totalSteps = fullPlan.length || plan.length;
    const completedCountForTask = (value: ReportTask) => {
        const usableKeys = getUsableCachedPrefetchKeys(value);
        return fullPlan.filter(item => usableKeys.has(item.key)).length;
    };
    let completed = completedCountForTask(task);
    updateTask(taskId, {
        status: 'generating',
        totalSteps,
        completedSteps: completed,
        progress: totalSteps ? Math.min(Math.round((completed / totalSteps) * 100), 99) : 0,
        currentStep: completed > 0 ? '继续缓存报告数据' : '开始缓存报告数据',
        error: ''
    });
    let failed = 0;
    let processed = Math.max(Number(task.processedSteps || 0), completed);
    let cursor = 0;
    const runOne = async (item: ReportTaskPrefetchItem) => {
        const latest = getReportTaskById(taskId);
        if (latest && isReportTaskCacheComplete(latest)) {
            return;
        }
        updateTask(taskId, {
            currentStep: `正在缓存${item.label}`,
            completedSteps: completed,
            processedSteps: processed,
            progress: totalSteps ? Math.min(Math.round((Math.max(processed, completed) / totalSteps) * 100), 99) : 0
        });
        try {
            const data = await fetchJson(item);
            if (!isPrefetchRequestSuccessful(data)) throw new Error(`${item.label}接口返回失败状态`);
            const cacheItem: ReportTaskCacheItem = {
                key: item.key,
                label: item.label,
                url: item.url.toString(),
                ok: true,
                cachedAt: nowIso(),
                data
            };
            if (!isCachedItemUsable(cacheItem)) throw new Error(`${item.label}接口返回空数据`);
            if (!await cachePrefetchPayload(task, cacheItem)) throw new Error(`${item.label}浏览器缓存写入失败`);
        } catch (error) {
            failed += 1;
            const errorMessage = error instanceof Error ? error.message : String(error);
            cachePayload(task, {
                key: item.key,
                label: item.label,
                url: item.url.toString(),
                ok: false,
                cachedAt: nowIso(),
                error: errorMessage
            });
        }
        processed = Math.min(totalSteps, processed + 1);
        completed = completedCountForTask(getReportTaskById(taskId) || task);
        updateTask(taskId, {
            completedSteps: completed,
            processedSteps: Math.max(processed, completed),
            progress: totalSteps ? Math.min(Math.round((Math.max(processed, completed) / totalSteps) * 100), 99) : 0
        });
    };
    const workers = Array.from({ length: Math.min(REPORT_TASK_PREFETCH_CONCURRENCY, plan.length) }, async () => {
        while (cursor < plan.length) {
            const item = plan[cursor];
            cursor += 1;
            await runOne(item);
        }
    });
    await Promise.all(workers);
    const latestAfterPrefetch = getReportTaskById(taskId);
    const cacheCompleteAfterPrefetch = latestAfterPrefetch ? isReportTaskCacheComplete(latestAfterPrefetch) : false;
    completed = latestAfterPrefetch ? completedCountForTask(latestAfterPrefetch) : completed;
    if (cacheCompleteAfterPrefetch) markTaskCompleted({ id: taskId, cacheKey: task.cacheKey });
    updateTask(taskId, !cacheCompleteAfterPrefetch
        ? {
            status: 'generating',
            progress: totalSteps ? Math.min(Math.round((Math.max(processed, completed) / totalSteps) * 100), 99) : 0,
            completedSteps: completed,
            processedSteps: Math.max(processed, completed),
            totalSteps,
            currentStep: `缓存未完成，${Math.max(failed, getMissingPrefetchItems(latestAfterPrefetch || task).length)}项待重试`,
            error: `${Math.max(failed, getMissingPrefetchItems(latestAfterPrefetch || task).length)}项数据缓存失败或为空，列表页将继续重试补齐。`
        }
        : {
            status: 'completed',
            progress: 100,
            completedSteps: totalSteps,
            processedSteps: totalSteps,
            totalSteps,
            currentStep: '报告数据缓存完成',
            error: ''
        });
    inFlightTasks.delete(taskId);
    if (!cacheCompleteAfterPrefetch) scheduleReportTaskRetry(taskId);
}
