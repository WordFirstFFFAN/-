<template>
    <main class="script-dashboard-page">
        <section class="dashboard-hero" aria-labelledby="dashboard-title">
            <div>
                <p class="eyebrow">Script Service Admin</p>
                <h1 id="dashboard-title">脚本服务后台管理</h1>
                <p class="hero-copy">集中管理数据分析脚本，手动触发重跑、查看日志，并维护每日定时规则。</p>
            </div>
            <div class="service-pill" :class="serviceStatus.state" role="status" aria-live="polite">
                <span class="status-dot" aria-hidden="true"></span>
                <strong>{{ serviceStatus.label }}</strong>
                <small>{{ lastUpdatedText }}</small>
            </div>
        </section>

        <section class="status-grid" aria-label="服务状态">
            <article v-for="card in statusCards" :key="card.label" class="status-card">
                <span class="card-label">{{ card.label }}</span>
                <strong>{{ card.value }}</strong>
                <small>{{ card.hint }}</small>
            </article>
        </section>

        <section class="dashboard-layout">
            <article class="workflow-panel">
                <div class="panel-head">
                    <div>
                        <p class="panel-kicker">Script Control</p>
                        <h2>数据分析脚本</h2>
                    </div>
                    <button class="ghost-button" type="button" :disabled="scriptsLoading" :aria-busy="scriptsLoading" @click="loadScripts">
                        {{ scriptsLoading ? '刷新中' : '刷新列表' }}
                    </button>
                </div>

                <p v-if="scriptsError" class="error-message" role="alert">{{ scriptsError }}</p>

                <div v-else class="script-list" aria-live="polite">
                    <article v-for="script in scripts" :key="script.scriptKey" class="script-card">
                        <div class="script-card-head">
                            <div>
                                <div class="script-title-row">
                                    <h3>{{ script.displayName }}</h3>
                                    <span class="script-status" :class="scriptStatusTone(script)">
                                        {{ scriptStatusLabel(script) }}
                                    </span>
                                </div>
                                <p>{{ script.description || script.scriptPath }}</p>
                            </div>
                            <button
                                class="run-button"
                                type="button"
                                :disabled="script.running || scriptActionLoading[script.scriptKey] || !script.exists"
                                :aria-busy="scriptActionLoading[script.scriptKey]"
                                @click="runScript(script)"
                            >
                                {{ script.running ? '运行中' : scriptActionLoading[script.scriptKey] ? '触发中…' : '手动触发' }}
                            </button>
                        </div>

                        <dl class="script-meta">
                            <div>
                                <dt>上次运行</dt>
                                <dd>{{ formatDateTime(script.lastRunAt) }}</dd>
                            </div>
                            <div>
                                <dt>退出码</dt>
                                <dd>{{ script.exitCode ?? '暂无' }}</dd>
                            </div>
                            <div>
                                <dt>脚本文件</dt>
                                <dd>{{ script.exists ? '已找到' : '缺失' }}</dd>
                            </div>
                            <div>
                                <dt>日志路径</dt>
                                <dd>{{ script.logPath || '暂无' }}</dd>
                            </div>
                        </dl>

                        <p v-if="script.progress?.message || script.error" class="script-progress" :class="scriptStatusTone(script)">
                            {{ script.progress?.message || script.error }}
                        </p>
                        <p v-if="scriptActionMessage[script.scriptKey]" class="success-message" role="status">
                            {{ scriptActionMessage[script.scriptKey] }}
                        </p>

                        <div class="script-actions">
                            <button class="ghost-button" type="button" @click="loadScriptLogs(script)">
                                查看日志
                            </button>
                            <button class="ghost-button" type="button" @click="toggleSchedulePanel(script)">
                                定时设置
                            </button>
                        </div>

                        <div v-if="activeLogScriptKey === script.scriptKey" class="script-log-panel">
                            <div class="script-subhead">
                                <strong>最近日志</strong>
                                <button class="ghost-button" type="button" :disabled="scriptLogsLoading" @click="loadScriptLogs(script)">
                                    {{ scriptLogsLoading ? '读取中' : '刷新日志' }}
                                </button>
                            </div>
                            <p v-if="scriptLogsError" class="error-message" role="alert">{{ scriptLogsError }}</p>
                            <pre v-else>{{ scriptLogText || '暂无日志' }}</pre>
                        </div>

                        <form v-if="activeScheduleScriptKey === script.scriptKey && scriptScheduleDrafts[script.scriptKey]" class="script-schedule-panel" @submit.prevent="saveScriptSchedule(script)">
                            <label class="schedule-toggle">
                                <input v-model="scriptScheduleDrafts[script.scriptKey].enabled" type="checkbox" />
                                <span>启用每日定时</span>
                            </label>
                            <label>
                                <span>执行时间</span>
                                <input v-model="scriptScheduleDrafts[script.scriptKey].dailyTime" type="time" />
                            </label>
                            <button class="run-button" type="submit" :disabled="scheduleSaving[script.scriptKey]">
                                {{ scheduleSaving[script.scriptKey] ? '保存中…' : '保存定时' }}
                            </button>
                            <p v-if="scriptScheduleDrafts[script.scriptKey].windowsTaskCommand" class="schedule-command">
                                {{ scriptScheduleDrafts[script.scriptKey].windowsTaskCommand }}
                            </p>
                        </form>
                    </article>
                </div>
                <p v-if="!scripts.length && !scriptsError" class="empty-message">暂无脚本注册信息</p>
            </article>

            <article class="logs-panel">
                <div class="panel-head compact">
                    <div>
                        <p class="panel-kicker">Service Logs</p>
                        <h2>最近服务日志</h2>
                    </div>
                    <button class="ghost-button" type="button" :disabled="logsLoading" :aria-busy="logsLoading" @click="loadLogs">
                        {{ logsLoading ? '刷新中' : '刷新' }}
                    </button>
                </div>

                <p v-if="logsError" class="error-message" role="alert">{{ logsError }}</p>
                <ul v-else class="log-list" aria-live="polite">
                    <li v-for="log in serviceLogs" :key="`${log.time}-${log.message}`" :class="log.level">
                        <time>{{ log.time }}</time>
                        <span>{{ log.level }}</span>
                        <p>{{ log.message }}</p>
                    </li>
                </ul>
                <p v-if="!serviceLogs.length && !logsError" class="empty-message">暂无数据</p>
            </article>
        </section>

        <section class="results-panel" aria-labelledby="results-title">
            <div class="panel-head">
                <div>
                    <p class="panel-kicker">Script Results</p>
                    <h2 id="results-title">脚本产出内容</h2>
                </div>
                <button class="ghost-button" type="button" :disabled="storeLoading" :aria-busy="storeLoading" @click="loadPolicyStore">
                    {{ storeLoading ? '刷新中' : '刷新内容' }}
                </button>
            </div>

            <p v-if="storeError" class="error-message" role="alert">{{ storeError }}</p>
            <div v-else>
                <div class="result-summary" aria-label="脚本产出摘要">
                    <div>
                        <span>选出内容</span>
                        <strong>{{ selectedPolicyCount }} 条</strong>
                    </div>
                    <div>
                        <span>JSON 库库存</span>
                        <strong>{{ storedPolicyCount }} 条</strong>
                    </div>
                    <div>
                        <span>生成时间</span>
                        <strong>{{ policyStore?.generatedAt || '暂无' }}</strong>
                    </div>
                    <div>
                        <span>库存更新时间</span>
                        <strong>{{ policyStore?.storeUpdatedAt || '暂无' }}</strong>
                    </div>
                </div>

                <div class="results-layout">
                    <article class="result-column">
                        <div class="result-head">
                            <h3>选出的内容</h3>
                            <span>每类最新 10 条</span>
                        </div>
                        <div v-if="selectedPolicyTables.length" class="policy-result-list">
                            <section v-for="table in selectedPolicyTables" :key="`selected-${table.title}`" class="policy-result-group">
                                <h4>{{ table.title }} <span>{{ table.rows.length }} 条</span></h4>
                                <div class="policy-result-table">
                                    <div class="policy-result-row head">
                                        <span>发布时间</span>
                                        <span>政策名称</span>
                                        <span>主要内容</span>
                                    </div>
                                    <div
                                        v-for="row in table.rows"
                                        :key="`selected-${table.title}-${row.publishDate}-${row.title}`"
                                        class="policy-result-row"
                                    >
                                        <time>{{ row.publishDate || '未知' }}</time>
                                        <a v-if="firstPolicyUrl(row)" :href="firstPolicyUrl(row)" target="_blank" rel="noopener noreferrer">
                                            {{ row.title }}
                                        </a>
                                        <span v-else>{{ row.title }}</span>
                                        <p>{{ cleanPolicyContent(row.content) }}</p>
                                    </div>
                                </div>
                            </section>
                        </div>
                        <p v-else class="empty-message">暂无选出内容</p>
                    </article>

                    <article class="result-column">
                        <div class="result-head">
                            <h3>JSON 库</h3>
                            <span>每类最多 30 条</span>
                        </div>
                        <div v-if="storedPolicyTables.length" class="policy-result-list">
                            <section v-for="table in storedPolicyTables" :key="`store-${table.title}`" class="policy-result-group">
                                <h4>{{ table.title }} <span>{{ table.rows.length }} 条</span></h4>
                                <div class="policy-result-table compact">
                                    <div class="policy-result-row head">
                                        <span>发布时间</span>
                                        <span>政策名称</span>
                                        <span>主要内容</span>
                                    </div>
                                    <div
                                        v-for="row in table.rows"
                                        :key="`store-${table.title}-${row.publishDate}-${row.title}`"
                                        class="policy-result-row"
                                    >
                                        <time>{{ row.publishDate || '未知' }}</time>
                                        <a v-if="firstPolicyUrl(row)" :href="firstPolicyUrl(row)" target="_blank" rel="noopener noreferrer">
                                            {{ row.title }}
                                        </a>
                                        <span v-else>{{ row.title }}</span>
                                        <p>{{ cleanPolicyContent(row.content) }}</p>
                                    </div>
                                </div>
                            </section>
                        </div>
                        <p v-else class="empty-message">暂无 JSON 库内容</p>
                    </article>
                </div>
            </div>
        </section>
    </main>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { getPolicyContentBaseUrl } from '@/talent-demand-report/policyContentApi';

interface ServiceStatus {
    uptime: string;
    lastRunAt: string;
    nextRunAt: string;
    policyCount: number;
    state: 'healthy' | 'warning' | 'error';
    label: string;
}

interface WorkflowStep {
    key: string;
    label: string;
    status: 'queued' | 'running' | 'done' | 'error';
    message: string;
    time: string;
}

interface ServiceLog {
    time: string;
    level: 'info' | 'warning' | 'error';
    message: string;
}

interface AdminWorkflowStep {
    step: string;
    status: 'queued' | 'running' | 'done' | 'error' | string;
    message?: string;
    at?: string;
    keptRows?: number;
    droppedRows?: number;
}

interface AdminWorkflow {
    status: 'running' | 'idle' | string;
    running: boolean;
    jobId?: string | null;
    trigger?: string | null;
    startedAt?: string | null;
    finishedAt?: string | null;
    error?: string | null;
    steps?: AdminWorkflowStep[];
}

interface AdminStatusResponse {
    ok: boolean;
    service?: {
        host?: string;
        port?: number;
        startedAt?: string;
        uptimeSeconds?: number;
        nextRunSeconds?: number;
        nextRunAt?: string;
        storeExists?: boolean;
        apiKeyConfigured?: boolean;
    };
    store?: {
        generatedAt?: string;
        storeUpdatedAt?: string;
        policyCount?: number;
        storePolicyCount?: number;
    };
    workflow?: AdminWorkflow;
}

interface WorkflowStatusResponse {
    ok: boolean;
    workflow?: AdminWorkflow;
}

interface RunWorkflowResponse {
    ok: boolean;
    jobId?: string;
    status?: string;
    error?: string;
}

interface ScriptSchedule {
    enabled: boolean;
    mode?: string;
    dailyTime?: string;
    cron?: string;
    updatedAt?: string;
    windowsTaskCommand?: string;
}

interface AdminScript {
    scriptKey: string;
    displayName: string;
    description?: string;
    scriptPath?: string;
    exists?: boolean;
    running: boolean;
    status?: string;
    lastRunAt?: string | null;
    startedAt?: string | null;
    finishedAt?: string | null;
    exitCode?: number | null;
    error?: string | null;
    progress?: {
        status?: string;
        message?: string;
    };
    logPath?: string;
    schedule?: ScriptSchedule;
}

interface AdminScriptsResponse {
    ok: boolean;
    scripts?: AdminScript[];
    error?: string;
}

interface RunScriptResponse {
    ok: boolean;
    scriptKey?: string;
    jobId?: string;
    status?: string;
    error?: string;
}

interface ScriptStatusResponse {
    ok: boolean;
    script?: AdminScript;
    error?: string;
}

interface ScriptLogsResponse {
    ok: boolean;
    scriptKey?: string;
    logPath?: string;
    lines?: string[];
    text?: string;
    error?: string;
}

interface ScriptScheduleResponse {
    ok: boolean;
    scriptKey?: string;
    schedule?: ScriptSchedule;
    schedules?: Record<string, ScriptSchedule>;
    error?: string;
}

interface AdminLogsResponse {
    ok: boolean;
    name?: string;
    lines?: string[];
    text?: string;
}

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

interface AdminStorePayload {
    paragraphs?: string[];
    policyTables?: PolicyTable[];
    storePolicyTables?: PolicyTable[];
    policyCount?: number;
    storePolicyCount?: number;
    generatedAt?: string;
    storeUpdatedAt?: string;
    storePath?: string;
}

interface AdminStoreResponse {
    ok: boolean;
    data?: AdminStorePayload;
}

class HttpError extends Error {
    status: number;
    payload: unknown;

    constructor(status: number, payload: unknown) {
        super(`HTTP ${status}`);
        this.status = status;
        this.payload = payload;
    }
}

const adminEndpoint = getPolicyContentBaseUrl();
const triggerLoading = ref(false);
const logsLoading = ref(false);
const workflowError = ref('');
const logsError = ref('');
const triggerMessage = ref('');
const storeLoading = ref(false);
const storeError = ref('');
const policyStore = ref<AdminStorePayload | null>(null);
const lastUpdatedAt = ref(new Date());
const router = useRouter();
let pollTimer: number | null = null;
let scriptsPollTimer: number | null = null;
const runningPollMs = 2000;

const serviceStatus = ref<ServiceStatus>({
    uptime: '\u6682\u65e0',
    lastRunAt: '\u6682\u65e0',
    nextRunAt: '\u6682\u65e0',
    policyCount: 0,
    state: 'healthy',
    label: '\u7b49\u5f85\u8fde\u63a5'
});

const workflowSteps = ref<WorkflowStep[]>([]);

const scripts = ref<AdminScript[]>([]);
const scriptsLoading = ref(false);
const scriptsError = ref('');
const scriptActionLoading = ref<Record<string, boolean>>({});
const scriptActionMessage = ref<Record<string, string>>({});
const activeLogScriptKey = ref('');
const scriptLogsLoading = ref(false);
const scriptLogsError = ref('');
const scriptLogText = ref('');
const activeScheduleScriptKey = ref('');
const scriptScheduleDrafts = ref<Record<string, ScriptSchedule>>({});
const scheduleSaving = ref<Record<string, boolean>>({});

const serviceLogs = ref<ServiceLog[]>([]);

const selectedPolicyTables = computed(() => policyStore.value?.policyTables || []);
const storedPolicyTables = computed(() => policyStore.value?.storePolicyTables || []);
const selectedPolicyCount = computed(() => policyStore.value?.policyCount ?? countPolicyRows(selectedPolicyTables.value));
const storedPolicyCount = computed(() => policyStore.value?.storePolicyCount ?? countPolicyRows(storedPolicyTables.value));

const statusCards = computed(() => [
    { label: '\u8fd0\u884c\u65f6\u95f4', value: serviceStatus.value.uptime, hint: 'policy_content_server' },
    { label: '\u4e0a\u6b21\u8fd0\u884c', value: serviceStatus.value.lastRunAt, hint: '\u6700\u8fd1\u4e00\u6b21\u811a\u672c\u5b8c\u6210/\u542f\u52a8\u65f6\u95f4' },
    { label: '\u4e0b\u6b21\u8ba1\u5212', value: serviceStatus.value.nextRunAt, hint: '\u8ba1\u5212\u4efb\u52a1\u8c03\u5ea6\u65f6\u95f4' },
    { label: '\u811a\u672c\u6570\u91cf', value: `${scripts.value.length || 0} \u4e2a`, hint: '\u5f53\u524d\u7eb3\u5165\u540e\u53f0\u7ba1\u7406\u7684\u811a\u672c' }
]);

const lastUpdatedText = computed(() => `\u66f4\u65b0\u4e8e ${lastUpdatedAt.value.toLocaleTimeString('zh-CN', { hour12: false })}`);

function getAdminToken() {
    const queryToken = new URLSearchParams(window.location.search).get('token');
    if (queryToken) {
        window.sessionStorage.setItem('POLICY_ADMIN_TOKEN', queryToken);
        removeTokenFromUrl();
        return queryToken;
    }
    return window.sessionStorage.getItem('POLICY_ADMIN_TOKEN');
}

function removeTokenFromUrl() {
    void router.replace({ query: {} });
}

async function adminFetch(path: string, options: RequestInit = {}) {
    const headers = new Headers(options.headers);
    const adminToken = getAdminToken();
    if (adminToken) headers.set('X-Admin-Token', adminToken);
    const response = await fetch(`${adminEndpoint}${path}`, { ...options, headers });
    const payload = await safeReadJson(response);
    if (!response.ok) throw new HttpError(response.status, payload);
    return payload;
}

async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
    const payload = await adminFetch(path, options);
    return payload as T;
}

async function safeReadJson(response: Response) {
    try {
        return await response.json();
    } catch (_error) {
        return null;
    }
}

function normalizeError(error: unknown, fallback: string) {
    if (error instanceof HttpError) {
        if (error.status === 401 || error.status === 403) {
            return `${fallback}\uff08HTTP ${error.status}\uff1a\u8bf7\u914d\u7f6e POLICY_ADMIN_TOKEN\uff0c\u5e76\u901a\u8fc7 /admin?token=... \u6216 sessionStorage \u63d0\u4f9b\u540e\u53f0 token\u3002\uff09`;
        }
        const payload = error.payload as { error?: string } | null;
        return payload?.error ? `${fallback}\uff08${payload.error}\uff09` : `${fallback}\uff08HTTP ${error.status}\uff09`;
    }
    if (error instanceof Error && error.message) return `${fallback}\uff08${error.message}\uff09`;
    return fallback;
}

function formatDateTime(value?: string | null) {
    return value || '\u6682\u65e0';
}

function formatDuration(seconds?: number) {
    if (seconds === undefined || seconds < 0) return '\u6682\u65e0';
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    if (days) return `${days} \u5929 ${hours} \u5c0f\u65f6`;
    if (hours) return `${hours} \u5c0f\u65f6 ${minutes} \u5206\u949f`;
    return `${Math.max(1, minutes)} \u5206\u949f`;
}

function normalizeWorkflowStatus(status?: string): WorkflowStep['status'] {
    if (status === 'queued' || status === 'running' || status === 'done' || status === 'error') return status;
    if (status === 'idle') return 'done';
    return 'queued';
}

function formatStepMessage(step: AdminWorkflowStep) {
    const metrics = [
        step.keptRows !== undefined ? `\u4fdd\u7559 ${step.keptRows} \u6761` : '',
        step.droppedRows !== undefined ? `\u5254\u9664 ${step.droppedRows} \u6761` : ''
    ].filter(Boolean);
    return [step.message || '\u7b49\u5f85\u540e\u53f0\u8fd4\u56de\u6b65\u9aa4\u8be6\u60c5\u3002', metrics.join('\uff0c')].filter(Boolean).join('\uff1b');
}

function mapWorkflowSteps(workflow?: AdminWorkflow) {
    if (!workflow?.steps?.length) return;
    workflowSteps.value = workflow.steps.map((step, index) => ({
        key: `${step.step}-${index}`,
        label: step.step,
        status: normalizeWorkflowStatus(step.status),
        message: formatStepMessage(step),
        time: step.at || '--:--'
    }));
}

function applyWorkflow(workflow?: AdminWorkflow) {
    if (!workflow) return;
    serviceStatus.value = {
        ...serviceStatus.value,
        state: workflow.error ? 'error' : workflow.running ? 'warning' : 'healthy',
        label: workflow.running ? `\u5de5\u4f5c\u6d41\u8fd0\u884c\u4e2d${workflow.jobId ? `\uff1a${workflow.jobId}` : ''}` : '\u670d\u52a1\u8fd0\u884c\u4e2d',
        lastRunAt: formatDateTime(workflow.finishedAt || workflow.startedAt)
    };
    mapWorkflowSteps(workflow);
    workflowError.value = workflow.error || '';
    syncWorkflowPolling(workflow);
}

function applyStatus(data: AdminStatusResponse) {
    const service = data.service;
    const store = data.store;
    serviceStatus.value = {
        uptime: formatDuration(service?.uptimeSeconds),
        lastRunAt: formatDateTime(data.workflow?.finishedAt || data.workflow?.startedAt || store?.storeUpdatedAt || store?.generatedAt),
        nextRunAt: formatDateTime(service?.nextRunAt),
        policyCount: store?.storePolicyCount ?? store?.policyCount ?? 0,
        state: data.workflow?.error ? 'error' : data.workflow?.running ? 'warning' : 'healthy',
        label: data.workflow?.running ? '\u5de5\u4f5c\u6d41\u8fd0\u884c\u4e2d' : service?.storeExists ? '\u670d\u52a1\u8fd0\u884c\u4e2d' : '\u7b49\u5f85\u5e93\u5b58\u6587\u4ef6'
    };
    applyWorkflow(data.workflow);
    lastUpdatedAt.value = new Date();
}

function parseLogLine(line: string): ServiceLog {
    const levelMatch = line.match(/\b(ERROR|WARN|WARNING|INFO|DEBUG)\b/i);
    const timeMatch = line.match(/\d{2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}/);
    const levelText = levelMatch?.[1]?.toLowerCase();
    return {
        time: timeMatch?.[0] || '--:--',
        level: levelText === 'error' ? 'error' : levelText?.startsWith('warn') ? 'warning' : 'info',
        message: line
    };
}

function countPolicyRows(tables: PolicyTable[]) {
    return tables.reduce((total, table) => total + table.rows.length, 0);
}

function cleanPolicyContent(content: string) {
    return content.replace(/【\s*来源[:：][\s\S]*?】/g, '').trim();
}

function firstPolicyUrl(row: PolicyRow) {
    return row.urls?.find(url => /^https?:\/\//.test(url)) || '';
}

function scriptStatusLabel(script: AdminScript) {
    if (script.running) return '运行中';
    if (!script.exists) return '文件缺失';
    const status = script.status || script.progress?.status || 'never_run';
    if (status === 'never_run') return '从未运行';
    if (status === 'success' || status === 'done' || status === '成功') return '成功';
    if (status === 'failed' || status === 'error' || status === '失败') return '失败';
    return status;
}

function scriptStatusTone(script: AdminScript) {
    if (script.running) return 'running';
    if (!script.exists) return 'failed';
    const status = script.status || script.progress?.status;
    if (status === 'success' || status === 'done' || status === '成功') return 'success';
    if (status === 'failed' || status === 'error' || status === '失败') return 'failed';
    return 'idle';
}

function normalizeSchedule(schedule?: ScriptSchedule): ScriptSchedule {
    return {
        enabled: Boolean(schedule?.enabled),
        mode: schedule?.mode || 'daily',
        dailyTime: schedule?.dailyTime || '03:00',
        cron: schedule?.cron || '',
        updatedAt: schedule?.updatedAt,
        windowsTaskCommand: schedule?.windowsTaskCommand
    };
}

function mergeScriptList(nextScripts: AdminScript[]) {
    scripts.value = nextScripts.map(script => ({
        ...script,
        schedule: normalizeSchedule(script.schedule)
    }));
    scripts.value.forEach(script => {
        if (!scriptScheduleDrafts.value[script.scriptKey]) {
            scriptScheduleDrafts.value = {
                ...scriptScheduleDrafts.value,
                [script.scriptKey]: normalizeSchedule(script.schedule)
            };
        }
    });
    syncScriptsPolling();
}

function updateScript(nextScript: AdminScript) {
    const normalized = { ...nextScript, schedule: normalizeSchedule(nextScript.schedule) };
    const exists = scripts.value.some(script => script.scriptKey === normalized.scriptKey);
    scripts.value = exists
        ? scripts.value.map(script => (script.scriptKey === normalized.scriptKey ? { ...script, ...normalized } : script))
        : [...scripts.value, normalized];
    if (normalized.schedule) {
        scriptScheduleDrafts.value = {
            ...scriptScheduleDrafts.value,
            [normalized.scriptKey]: normalizeSchedule(normalized.schedule)
        };
    }
    syncScriptsPolling();
}

function applyScriptsToServiceStatus() {
    const running = scripts.value.find(script => script.running);
    const failed = scripts.value.find(script => scriptStatusTone(script) === 'failed');
    const latest = [...scripts.value]
        .map(script => script.finishedAt || script.lastRunAt || script.startedAt || '')
        .filter(Boolean)
        .sort()
        .pop();
    serviceStatus.value = {
        ...serviceStatus.value,
        lastRunAt: formatDateTime(latest),
        state: failed ? 'error' : running ? 'warning' : serviceStatus.value.state,
        label: running ? `脚本运行中：${running.displayName}` : failed ? '存在失败脚本' : serviceStatus.value.label
    };
}

function stopScriptsPolling() {
    if (scriptsPollTimer !== null) {
        window.clearInterval(scriptsPollTimer);
        scriptsPollTimer = null;
    }
}

function syncScriptsPolling() {
    const runningScripts = scripts.value.filter(script => script.running);
    if (runningScripts.length) {
        if (scriptsPollTimer === null) {
            scriptsPollTimer = window.setInterval(() => {
                void Promise.all(scripts.value.filter(script => script.running).map(loadScriptStatus));
            }, runningPollMs);
        }
        return;
    }
    stopScriptsPolling();
}

function stopWorkflowPolling() {
    if (pollTimer !== null) {
        window.clearInterval(pollTimer);
        pollTimer = null;
    }
}

function syncWorkflowPolling(workflow?: AdminWorkflow) {
    if (workflow?.running) {
        if (pollTimer === null) pollTimer = window.setInterval(() => void loadWorkflowStatus(), runningPollMs);
        return;
    }
    stopWorkflowPolling();
}

async function runWorkflow() {
    triggerLoading.value = true;
    workflowError.value = '';
    triggerMessage.value = '';
    try {
        const data = await requestJson<RunWorkflowResponse>('/api/admin/run-workflow', { method: 'POST' });
        triggerMessage.value = `\u5de5\u4f5c\u6d41\u5df2\u89e6\u53d1${data.jobId ? `\uff1a${data.jobId}` : ''}\uff0c\u6b63\u5728\u7b49\u5f85\u72b6\u6001\u8f6e\u8be2\u66f4\u65b0\u3002`;
        syncWorkflowPolling({ status: 'running', running: true, jobId: data.jobId, steps: [] });
        await loadWorkflowStatus();
        await loadPolicyStore();
    } catch (error) {
        if (error instanceof HttpError && error.status === 409) {
            const payload = error.payload as RunWorkflowResponse | null;
            triggerMessage.value = `\u5df2\u6709\u5de5\u4f5c\u6d41\u6b63\u5728\u8fd0\u884c${payload?.jobId ? `\uff1a${payload.jobId}` : ''}\u3002`;
            syncWorkflowPolling({ status: 'running', running: true, jobId: payload?.jobId, steps: [] });
            await loadWorkflowStatus();
        } else {
            workflowError.value = normalizeError(error, '\u6682\u672a\u8fde\u63a5\u540e\u53f0 API\uff0c\u8bf7\u786e\u8ba4 8765 \u7aef\u53e3\u670d\u52a1\u662f\u5426\u53ef\u7528\u3002');
        }
    } finally {
        triggerLoading.value = false;
    }
}

async function loadAdminStatus() {
    try {
        const data = await requestJson<AdminStatusResponse>('/api/admin/status');
        if (data.ok) applyStatus(data);
    } catch (error) {
        workflowError.value = normalizeError(error, '\u540e\u53f0\u72b6\u6001\u63a5\u53e3\u6682\u4e0d\u53ef\u7528\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u3002');
    }
}

async function loadWorkflowStatus() {
    try {
        const data = await requestJson<WorkflowStatusResponse>('/api/admin/workflow-status');
        if (data.ok) applyWorkflow(data.workflow);
        lastUpdatedAt.value = new Date();
    } catch (error) {
        workflowError.value = normalizeError(error, '\u540e\u53f0\u5de5\u4f5c\u6d41\u63a5\u53e3\u6682\u4e0d\u53ef\u7528\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u3002');
    }
}

async function loadScripts() {
    scriptsLoading.value = true;
    scriptsError.value = '';
    try {
        const data = await requestJson<AdminScriptsResponse>('/api/admin/scripts');
        if (data.ok) {
            mergeScriptList(data.scripts || []);
            applyScriptsToServiceStatus();
            lastUpdatedAt.value = new Date();
        }
    } catch (error) {
        scriptsError.value = normalizeError(error, '脚本列表接口暂不可用，请确认 8765 端口服务是否已更新。');
    } finally {
        scriptsLoading.value = false;
    }
}

async function loadScriptStatus(script: AdminScript) {
    try {
        const data = await requestJson<ScriptStatusResponse>(`/api/admin/scripts/status?scriptKey=${encodeURIComponent(script.scriptKey)}`);
        if (data.ok && data.script) {
            updateScript(data.script);
            applyScriptsToServiceStatus();
            lastUpdatedAt.value = new Date();
        }
    } catch (error) {
        scriptsError.value = normalizeError(error, `脚本「${script.displayName}」状态接口暂不可用。`);
    }
}

async function runScript(script: AdminScript) {
    scriptActionLoading.value = { ...scriptActionLoading.value, [script.scriptKey]: true };
    scriptActionMessage.value = { ...scriptActionMessage.value, [script.scriptKey]: '' };
    scriptsError.value = '';
    try {
        const data = await requestJson<RunScriptResponse>('/api/admin/scripts/run', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ scriptKey: script.scriptKey })
        });
        scriptActionMessage.value = {
            ...scriptActionMessage.value,
            [script.scriptKey]: `已触发${data.jobId ? `：${data.jobId}` : ''}，正在轮询状态。`
        };
        updateScript({ ...script, running: true, status: data.status || 'running' });
        await loadScriptStatus(script);
    } catch (error) {
        if (error instanceof HttpError && error.status === 409) {
            const payload = error.payload as RunScriptResponse | null;
            scriptActionMessage.value = {
                ...scriptActionMessage.value,
                [script.scriptKey]: `脚本已在运行${payload?.jobId ? `：${payload.jobId}` : ''}。`
            };
            updateScript({ ...script, running: true, status: 'running' });
            await loadScriptStatus(script);
        } else {
            scriptsError.value = normalizeError(error, `脚本「${script.displayName}」触发失败。`);
        }
    } finally {
        scriptActionLoading.value = { ...scriptActionLoading.value, [script.scriptKey]: false };
    }
}

async function loadScriptLogs(script: AdminScript) {
    activeLogScriptKey.value = script.scriptKey;
    scriptLogsLoading.value = true;
    scriptLogsError.value = '';
    try {
        const data = await requestJson<ScriptLogsResponse>(`/api/admin/scripts/logs?scriptKey=${encodeURIComponent(script.scriptKey)}&lines=80`);
        if (data.ok) {
            scriptLogText.value = data.text || (data.lines || []).join('\n');
        }
    } catch (error) {
        scriptLogsError.value = normalizeError(error, `脚本「${script.displayName}」日志接口暂不可用。`);
    } finally {
        scriptLogsLoading.value = false;
    }
}

function toggleSchedulePanel(script: AdminScript) {
    activeScheduleScriptKey.value = activeScheduleScriptKey.value === script.scriptKey ? '' : script.scriptKey;
    scriptScheduleDrafts.value = {
        ...scriptScheduleDrafts.value,
        [script.scriptKey]: normalizeSchedule(script.schedule)
    };
}

async function saveScriptSchedule(script: AdminScript) {
    const draft = normalizeSchedule(scriptScheduleDrafts.value[script.scriptKey]);
    scheduleSaving.value = { ...scheduleSaving.value, [script.scriptKey]: true };
    scriptsError.value = '';
    try {
        const data = await requestJson<ScriptScheduleResponse>('/api/admin/scripts/schedule', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                scriptKey: script.scriptKey,
                schedule: {
                    enabled: draft.enabled,
                    mode: 'daily',
                    dailyTime: draft.dailyTime || '03:00',
                    cron: draft.cron || ''
                }
            })
        });
        if (data.ok && data.schedule) {
            scriptScheduleDrafts.value = {
                ...scriptScheduleDrafts.value,
                [script.scriptKey]: normalizeSchedule(data.schedule)
            };
            updateScript({ ...script, schedule: data.schedule });
            scriptActionMessage.value = {
                ...scriptActionMessage.value,
                [script.scriptKey]: '定时配置已保存。'
            };
        }
    } catch (error) {
        scriptsError.value = normalizeError(error, `脚本「${script.displayName}」定时配置保存失败。`);
    } finally {
        scheduleSaving.value = { ...scheduleSaving.value, [script.scriptKey]: false };
    }
}

async function loadLogs() {
    logsLoading.value = true;
    logsError.value = '';
    try {
        const data = await requestJson<AdminLogsResponse>('/api/admin/logs?lines=50');
        if (data.ok && data.lines?.length) serviceLogs.value = data.lines.map(parseLogLine);
    } catch (error) {
        logsError.value = normalizeError(error, '\u540e\u53f0\u65e5\u5fd7\u63a5\u53e3\u6682\u4e0d\u53ef\u7528\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u3002');
    } finally {
        logsLoading.value = false;
    }
}

async function loadPolicyStore() {
    storeLoading.value = true;
    storeError.value = '';
    try {
        const data = await requestJson<AdminStoreResponse>('/api/admin/store');
        if (data.ok) policyStore.value = data.data || null;
    } catch (error) {
        storeError.value = normalizeError(error, '脚本结果接口暂不可用，请确认后台服务是否启动。');
    } finally {
        storeLoading.value = false;
    }
}

onMounted(() => {
    void loadAdminStatus();
    void loadScripts();
    void loadLogs();
    void loadPolicyStore();
    // Script polling starts only while backend reports a running job.
});

onBeforeUnmount(() => {
    stopWorkflowPolling();
    stopScriptsPolling();
});
</script>

<style scoped lang="scss">
.script-dashboard-page {
    min-height: 100vh;
    padding: 48px min(5vw, 64px);
    color: #0f172a;
    background:
        radial-gradient(circle at 12% 16%, rgba(15, 105, 255, 0.16), transparent 30%),
        linear-gradient(135deg, #f5f9ff 0%, #edf4fb 48%, #f8fbff 100%);
    font-family: "PingFang SC", "Microsoft YaHei", Arial, sans-serif;
}

.dashboard-hero,
.status-grid,
.dashboard-layout,
.results-panel {
    width: min(1180px, 100%);
    margin: 0 auto;
}

.dashboard-hero {
    display: flex;
    gap: 24px;
    align-items: flex-end;
    justify-content: space-between;
    margin-bottom: 26px;
}

.eyebrow,
.panel-kicker {
    margin: 0 0 8px;
    color: #0f69ff;
    font-size: 12px;
    font-weight: 900;
    letter-spacing: 0.16em;
    text-transform: uppercase;
}

h1,
h2,
p {
    margin: 0;
}

h1 {
    color: #07101e;
    font-size: clamp(32px, 4vw, 52px);
    font-weight: 900;
    letter-spacing: -0.04em;
    line-height: 1.08;
}

.hero-copy {
    max-width: 620px;
    margin-top: 14px;
    color: #475569;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.7;
}

.service-pill {
    display: grid;
    grid-template-columns: 10px auto;
    gap: 4px 10px;
    align-items: center;
    min-width: 190px;
    padding: 14px 16px;
    border: 1px solid #cfe0f3;
    border-radius: 16px;
    background: rgba(255, 255, 255, 0.82);
    box-shadow: 0 14px 32px rgba(15, 45, 82, 0.1);
}

.status-dot {
    width: 10px;
    height: 10px;
    border-radius: 999px;
    background: #22a06b;
}

.service-pill.warning .status-dot {
    background: #f59e0b;
}

.service-pill.error .status-dot {
    background: #d92d20;
}

.service-pill strong,
.service-pill small {
    grid-column: 2;
}

.service-pill small {
    color: #64748b;
    font-size: 12px;
    font-weight: 800;
}

.status-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 18px;
}

.status-card,
.workflow-panel,
.logs-panel,
.results-panel {
    border: 1px solid #d6e6f7;
    border-radius: 20px;
    background: rgba(255, 255, 255, 0.9);
    box-shadow: 0 18px 42px rgba(30, 86, 154, 0.1);
}

.status-card {
    padding: 18px;
}

.card-label {
    color: #64748b;
    font-size: 13px;
    font-weight: 900;
}

.status-card strong {
    display: block;
    margin: 9px 0 6px;
    color: #0a4388;
    font-size: 23px;
    font-weight: 900;
}

.status-card small {
    color: #64748b;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.45;
}

.dashboard-layout {
    display: grid;
    grid-template-columns: minmax(0, 1.25fr) minmax(320px, 0.75fr);
    gap: 18px;
    margin-bottom: 18px;
}

.workflow-panel,
.logs-panel,
.results-panel {
    padding: 22px;
}

.panel-head {
    display: flex;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 18px;
}

.panel-head.compact {
    margin-bottom: 14px;
}

.panel-head h2 {
    color: #07101e;
    font-size: 22px;
    font-weight: 900;
}

.run-button,
.ghost-button {
    min-height: 40px;
    border: 0;
    border-radius: 999px;
    font-weight: 900;
    cursor: pointer;
}

.run-button {
    padding: 0 18px;
    background: linear-gradient(90deg, #0f69ff, #29b4ed);
    color: #ffffff;
    box-shadow: 0 10px 22px rgba(15, 105, 255, 0.24);
}

.ghost-button {
    padding: 0 14px;
    border: 1px solid #bcd2eb;
    background: #eef6ff;
    color: #0f5bb5;
}

.run-button:disabled,
.ghost-button:disabled {
    cursor: wait;
    opacity: 0.68;
}

.empty-message {
    margin-top: 12px;
    color: #64748b;
    font-size: 13px;
    font-weight: 800;
}

.error-message,
.success-message {
    margin-bottom: 14px;
    padding: 10px 12px;
    border-radius: 12px;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.5;
}

.error-message {
    border: 1px solid #f1b6b6;
    background: #fff1f1;
    color: #b42318;
}

.success-message {
    border: 1px solid #b7e7cf;
    background: #effaf4;
    color: #176b44;
}

.workflow-steps,
.log-list {
    margin: 0;
    padding: 0;
    list-style: none;
}

.workflow-steps {
    display: grid;
    gap: 12px;
}

.workflow-steps li {
    display: grid;
    grid-template-columns: 14px minmax(0, 1fr) auto;
    gap: 12px;
    align-items: start;
    padding: 14px;
    border: 1px solid #dbe8f6;
    border-radius: 14px;
    background: #f8fbff;
}

.step-marker {
    width: 10px;
    height: 10px;
    margin-top: 5px;
    border-radius: 999px;
    background: #aeb9c8;
}

.workflow-steps li.running .step-marker,
.workflow-steps li.queued .step-marker {
    background: #0f69ff;
}

.workflow-steps li.done .step-marker {
    background: #22a06b;
}

.workflow-steps li.error .step-marker {
    background: #d92d20;
}

.workflow-steps strong {
    display: block;
    margin-bottom: 5px;
    color: #0c2240;
    font-size: 15px;
    font-weight: 900;
}

.workflow-steps p,
.workflow-steps time,
.log-list p,
.log-list time,
.log-list span {
    color: #64748b;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.5;
}

.workflow-steps time {
    white-space: nowrap;
}

.script-list {
    display: grid;
    gap: 14px;
}

.script-card {
    display: grid;
    gap: 12px;
    padding: 16px;
    border: 1px solid #dbe8f6;
    border-radius: 16px;
    background: #f8fbff;
}

.script-card-head,
.script-title-row,
.script-actions,
.script-subhead,
.script-schedule-panel {
    display: flex;
    gap: 12px;
    align-items: center;
}

.script-card-head {
    justify-content: space-between;
}

.script-title-row {
    flex-wrap: wrap;
    margin-bottom: 4px;
}

.script-title-row h3 {
    margin: 0;
    color: #0c2240;
    font-size: 18px;
    font-weight: 900;
}

.script-card-head p,
.script-progress,
.schedule-command {
    color: #64748b;
    font-size: 13px;
    font-weight: 700;
    line-height: 1.55;
}

.script-status {
    padding: 4px 9px;
    border-radius: 999px;
    background: #e8eef6;
    color: #475569;
    font-size: 12px;
    font-weight: 900;
}

.script-status.success,
.script-progress.success {
    background: #e7f7ee;
    color: #176b44;
}

.script-status.failed,
.script-progress.failed {
    background: #fff1f1;
    color: #b42318;
}

.script-status.running,
.script-progress.running {
    background: #edf5ff;
    color: #0f5bb5;
}

.script-meta {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 8px;
    margin: 0;
}

.script-meta div {
    min-width: 0;
    padding: 10px;
    border: 1px solid #e1ecf7;
    border-radius: 12px;
    background: #ffffff;
}

.script-meta dt {
    margin-bottom: 4px;
    color: #64748b;
    font-size: 12px;
    font-weight: 900;
}

.script-meta dd {
    overflow: hidden;
    margin: 0;
    color: #0c2240;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.45;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.script-actions {
    flex-wrap: wrap;
}

.script-log-panel,
.script-schedule-panel {
    padding: 13px;
    border: 1px solid #dbe8f6;
    border-radius: 14px;
    background: #ffffff;
}

.script-log-panel {
    display: grid;
    gap: 10px;
}

.script-subhead {
    justify-content: space-between;
}

.script-subhead strong {
    color: #0c2240;
    font-size: 14px;
    font-weight: 900;
}

.script-log-panel pre {
    max-height: 260px;
    overflow: auto;
    margin: 0;
    padding: 12px;
    border-radius: 10px;
    background: #0f172a;
    color: #dbeafe;
    font-family: Consolas, "SFMono-Regular", monospace;
    font-size: 12px;
    line-height: 1.65;
    white-space: pre-wrap;
}

.script-schedule-panel {
    flex-wrap: wrap;
}

.script-schedule-panel label {
    display: grid;
    gap: 5px;
    color: #64748b;
    font-size: 12px;
    font-weight: 900;
}

.script-schedule-panel input[type='time'] {
    height: 36px;
    padding: 0 10px;
    border: 1px solid #bcd2eb;
    border-radius: 10px;
    background: #ffffff;
    color: #0c2240;
    font: inherit;
    font-weight: 800;
}

.schedule-toggle {
    display: flex !important;
    grid-auto-flow: column;
    gap: 8px !important;
    align-items: center;
}

.schedule-toggle input {
    width: 16px;
    height: 16px;
}

.schedule-command {
    flex-basis: 100%;
    overflow-wrap: anywhere;
}

.log-list {
    display: grid;
    gap: 10px;
}

.log-list li {
    display: grid;
    grid-template-columns: 74px 68px minmax(0, 1fr);
    gap: 8px;
    align-items: start;
    padding: 11px 12px;
    border-radius: 12px;
    background: #f8fbff;
}

.log-list span {
    color: #0f5bb5;
    text-transform: uppercase;
}

.log-list li.warning span {
    color: #a15c00;
}

.log-list li.error span {
    color: #b42318;
}

.result-summary {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
    margin-bottom: 16px;
}

.result-summary div {
    min-width: 0;
    padding: 13px 14px;
    border: 1px solid #dbe8f6;
    border-radius: 12px;
    background: #f8fbff;
}

.result-summary span {
    display: block;
    margin-bottom: 6px;
    color: #64748b;
    font-size: 12px;
    font-weight: 900;
}

.result-summary strong {
    display: block;
    overflow: hidden;
    color: #0c2240;
    font-size: 16px;
    font-weight: 900;
    line-height: 1.45;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.results-layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 16px;
}

.result-column {
    min-width: 0;
}

.result-head {
    display: flex;
    gap: 10px;
    align-items: baseline;
    justify-content: space-between;
    margin-bottom: 12px;
}

.result-head h3 {
    margin: 0;
    color: #07101e;
    font-size: 18px;
    font-weight: 900;
}

.result-head span {
    color: #64748b;
    font-size: 12px;
    font-weight: 900;
}

.policy-result-list {
    display: grid;
    gap: 14px;
}

.policy-result-group h4 {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 0 0 8px;
    color: #0c2240;
    font-size: 15px;
    font-weight: 900;
}

.policy-result-group h4 span {
    color: #64748b;
    font-size: 12px;
}

.policy-result-table {
    max-height: 460px;
    overflow: auto;
    border: 1px solid #dbe8f6;
    border-radius: 12px;
    background: #ffffff;
}

.policy-result-row {
    display: grid;
    grid-template-columns: 92px minmax(150px, 0.9fr) minmax(220px, 1.4fr);
    min-width: 660px;
    border-bottom: 1px solid #e7edf5;
}

.policy-result-row:last-child {
    border-bottom: 0;
}

.policy-result-row.head {
    position: sticky;
    top: 0;
    z-index: 1;
    background: #eef6ff;
}

.policy-result-row > span,
.policy-result-row time,
.policy-result-row a,
.policy-result-row p {
    min-width: 0;
    margin: 0;
    padding: 9px 10px;
    border-right: 1px solid #e7edf5;
    color: #334155;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.55;
}

.policy-result-row > :last-child {
    border-right: 0;
}

.policy-result-row.head span {
    color: #0c2240;
    font-weight: 900;
}

.policy-result-row a {
    color: #0f5bb5;
    text-decoration: none;
}

.policy-result-row a:hover,
.policy-result-row a:focus-visible {
    text-decoration: underline;
}

.policy-result-row p {
    display: -webkit-box;
    overflow: hidden;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 4;
}

@media (max-width: 940px) {
    .dashboard-hero,
    .dashboard-layout {
        grid-template-columns: 1fr;
    }

    .dashboard-hero {
        display: grid;
        align-items: stretch;
    }

    .status-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .results-layout,
    .result-summary {
        grid-template-columns: 1fr;
    }
}

@media (max-width: 620px) {
    .script-dashboard-page {
        padding: 32px 18px;
    }

    .status-grid,
    .dashboard-layout {
        grid-template-columns: 1fr;
    }

    .panel-head,
    .workflow-steps li,
    .log-list li {
        grid-template-columns: 1fr;
    }
}
</style>
