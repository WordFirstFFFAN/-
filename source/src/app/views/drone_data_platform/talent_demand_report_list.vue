<template>
    <div class="tdr-list-page">
        <header class="tdr-list-nav">
            <button type="button" class="tdr-list-brand" @click="backToHome">无人机专业大数据平台</button>
            <button type="button" class="tdr-list-back" @click="backToHome">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <path d="M19 12H5M12 19l-7-7 7-7" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                返回首页
            </button>
        </header>

        <main class="tdr-list-body">
            <header class="tdr-list-hero">
                <h1>人才需求调研报告</h1>
                <p>基于全国院校数据与行业调研，AI 智能生成专业人才需求分析报告</p>
                <div class="tdr-list-tags" aria-hidden="true">
                    <span>实时数据</span>
                    <span>智能分析</span>
                    <span>一键生成</span>
                </div>
            </header>

            <TalentDemandSelect
                embedded
                class="tdr-list-generator"
                @task-created="handleTaskCreated"
            />

            <section ref="taskListPanel" class="tdr-list-panel" aria-label="报告列表">
                <div class="tdr-list-panel-head">
                    <div></div>
                    <span>报告任务列表</span>
                    <div></div>
                </div>

                <div v-if="tasks.length" class="tdr-task-list">
                    <article
                        v-for="task in tasks"
                        :key="task.id"
                        class="tdr-task-row"
                        :class="`tdr-task-row--${task.status}`"
                    >
                        <button
                            type="button"
                            class="tdr-task-main"
                            :disabled="taskAwaitingServer(task)"
                            @click="openReport(task)"
                        >
                            <span class="tdr-task-status">
                                <span class="tdr-task-status-dot"></span>
                            </span>
                            <span class="tdr-task-info">
                                <strong>{{ task.title }}</strong>
                                <span>{{ task.gradeLabel }} · {{ task.regionLabel }} · {{ task.positionLabel }}</span>
                            </span>
                        </button>

                        <div class="tdr-task-meta">
                            <div class="tdr-task-selected">
                                <span>{{ task.majorLabel }}</span>
                                <span>{{ formatTime(task.createdAt) }}</span>
                            </div>
                            <div class="tdr-task-progress">
                                <div class="tdr-task-progress-top">
                                    <strong>{{ statusLabel(task) }}</strong>
                                    <span>{{ progressSteps(task) }}/{{ task.totalSteps }} · {{ displayTaskProgress(task) }}%</span>
                                </div>
                                <div class="tdr-task-progress-track" aria-hidden="true">
                                    <span :style="{ width: `${displayTaskProgress(task)}%` }"></span>
                                </div>
                                <p>{{ task.currentStep }}</p>
                            </div>
                            <div class="tdr-task-actions">
                                <button
                                    type="button"
                                    class="tdr-task-open"
                                    :disabled="taskAwaitingServer(task)"
                                    @click="openReport(task)"
                                >
                                    {{ taskActionLabel(task) }}
                                </button>
                                <button
                                    v-if="taskReady(task)"
                                    type="button"
                                    class="tdr-task-open tdr-task-download"
                                    @click="downloadReport(task)"
                                >
                                    下载报告
                                </button>
                            </div>
                        </div>
                        <button
                            type="button"
                            class="tdr-task-delete"
                            title="删除报告"
                            aria-label="删除报告"
                            @click.stop="deleteTask(task)"
                        >
                            ×
                        </button>
                    </article>
                </div>

                <div v-else class="tdr-empty">
                    <span>暂无报告任务</span>
                    <small>请在上方配置参数并生成报告，任务进度会显示在这里。</small>
                </div>
            </section>

            <div class="tdr-list-stats">
                <div>
                    <strong>{{ tasks.length || 0 }}</strong>
                    <span>报告任务</span>
                </div>
                <div>
                    <strong>{{ completedCount }}</strong>
                    <span>已完成</span>
                </div>
                <div>
                    <strong>{{ generatingCount }}</strong>
                    <span>生成中</span>
                </div>
            </div>
        </main>
    </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import TalentDemandSelect from './talent_demand_select.vue';
import {
    deleteReportTask,
    ensureReportTaskCache,
    fetchReportTaskSnapshotManifest,
    getReportTasks,
    isReportTaskCacheComplete,
    prepareReportTaskForOpen,
    refreshReportTasksFromBackend,
    repairReportTaskStatuses,
    subscribeReportTasks,
    type ReportTask
} from '@/talent-demand-report/reportTaskStore';
import { calculateLiveReportProgress } from '@/talent-demand-report/liveReportProgress';

const HOME_PATH = '/admin/drone_data_platform';

const router = useRouter();
const tasks = ref<ReportTask[]>(getReportTasks());
const taskListPanel = ref<HTMLElement | null>(null);
let unsubscribe: (() => void) | null = null;
let reportPageWarmPromise: Promise<unknown> | null = null;
let resumeTimer: number | null = null;
let resumeRunning = false;
const liveTaskProgress = ref<Record<string, number>>({});

const completedCount = computed(() => tasks.value.filter(taskReady).length);
const generatingCount = computed(() => tasks.value.filter(task => !taskReady(task)).length);

function backToHome() {
    router.push(HOME_PATH);
}

function runWhenIdle(callback: () => void) {
    const idleWindow = window as Window & {
        requestIdleCallback?: (callback: () => void, options?: { timeout?: number }) => number;
    };
    if (idleWindow.requestIdleCallback) {
        idleWindow.requestIdleCallback(callback, { timeout: 2000 });
        return;
    }
    window.setTimeout(callback, 500);
}

function warmReportPageAssets() {
    if (reportPageWarmPromise) return;
    reportPageWarmPromise = import('./talent_demand_report.vue').catch(() => null);
}

function navigateWithFallback(target: string) {
    router.push(target).catch(() => {
        window.location.assign(target);
    });
    window.setTimeout(() => {
        const current = `${window.location.pathname}${window.location.search}`;
        if (current !== target) window.location.assign(target);
    }, 120);
}

function handleTaskCreated(_task: ReportTask) {
    tasks.value = getReportTasks();
    scheduleTaskResume(250);
    window.requestAnimationFrame(() => {
        taskListPanel.value?.scrollIntoView({
            behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
            block: 'start'
        });
    });
}

function openReport(task: ReportTask) {
    if (taskAwaitingServer(task)) return;
    warmReportPageAssets();
    if (!task.backendTask && !isReportTaskCacheComplete(task)) {
        ensureReportTaskCache(task.id);
        return;
    }
    if (task.backendTask && !taskReady(task)) ensureReportTaskCache(task.id);
    prepareReportTaskForOpen(task);
    navigateWithFallback(task.reportUrl);
}

function withDownloadFlag(reportUrl: string) {
    const url = new URL(reportUrl, window.location.origin);
    url.searchParams.set('download_report', '1');
    return `${url.pathname}?${url.searchParams.toString()}`;
}

function downloadReport(task: ReportTask) {
    warmReportPageAssets();
    if (!isReportTaskCacheComplete(task)) {
        ensureReportTaskCache(task.id);
        return;
    }
    prepareReportTaskForOpen(task);
    navigateWithFallback(withDownloadFlag(task.reportUrl));
}

function deleteTask(task: ReportTask) {
    const confirmed = window.confirm(`确定删除「${task.title}」吗？删除后该报告任务和本地缓存数据都会清除。`);
    if (!confirmed) return;
    deleteReportTask(task.id);
    tasks.value = getReportTasks();
}

function statusLabel(task: ReportTask) {
    if (taskReady(task)) return '已完成';
    if (task.status === 'failed') return '生成失败';
    return '生成中';
}

function progressSteps(task: ReportTask) {
    if (task.backendTask) return Number(task.completedSteps || 0);
    return Math.max(Number(task.processedSteps || 0), Number(task.completedSteps || 0));
}

function taskAwaitingServer(task: ReportTask) {
    return Boolean(task.backendTask && /^pending-/u.test(task.id));
}

function taskActionLabel(task: ReportTask) {
    if (taskAwaitingServer(task)) return '正在创建';
    if (taskReady(task)) return '查看报告';
    if (task.status === 'failed') return '查看并重试';
    return '查看生成中报告';
}

function displayTaskProgress(task: ReportTask) {
    if (taskReady(task)) return 100;
    const livePercent = liveTaskProgress.value[task.id];
    if (Number.isFinite(livePercent)) return Math.min(99, Math.max(0, Math.round(livePercent)));
    return Math.min(99, Math.max(0, Number(task.progress || 0)));
}

function taskReady(task: ReportTask) {
    return (task.status === 'completed' && isReportTaskCacheComplete(task))
        || (task.progress >= 100
            && task.completedSteps >= task.totalSteps
            && /报告数据生成完成|报告数据缓存完成|缓存完成/u.test(task.currentStep || '')
            && !/未完成|待重试/u.test(task.currentStep || ''));
}

function formatTime(value: string) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '刚刚';
    const mm = String(date.getMonth() + 1).padStart(2, '0');
    const dd = String(date.getDate()).padStart(2, '0');
    const hh = String(date.getHours()).padStart(2, '0');
    const mi = String(date.getMinutes()).padStart(2, '0');
    return `${mm}-${dd} ${hh}:${mi}`;
}

async function refreshLiveTaskProgress(currentTasks: ReportTask[]) {
    const targets = currentTasks.filter(task => (
        task.backendTask
        && !taskAwaitingServer(task)
        && !taskReady(task)
    ));
    const results = await Promise.allSettled(targets.map(async task => {
        const manifest = await fetchReportTaskSnapshotManifest(task.id);
        return [task.id, calculateLiveReportProgress(manifest).percent] as const;
    }));
    const next = { ...liveTaskProgress.value };
    currentTasks.filter(taskReady).forEach(task => { next[task.id] = 100; });
    results.forEach(result => {
        if (result.status === 'fulfilled') next[result.value[0]] = result.value[1];
    });
    liveTaskProgress.value = next;
}

async function resumeIncompleteTasks() {
    if (resumeRunning) return;
    resumeRunning = true;
    try {
        let currentTasks = repairReportTaskStatuses();
        tasks.value = currentTasks;
        try {
            currentTasks = await refreshReportTasksFromBackend();
            tasks.value = currentTasks;
        } catch {
            // Keep the last local task snapshot while the backend reconnects.
        }
        await refreshLiveTaskProgress(currentTasks);
        currentTasks
            .filter(task => task.status === 'generating' && !isReportTaskCacheComplete(task))
            .forEach(task => {
                ensureReportTaskCache(task.id);
            });
    } finally {
        resumeRunning = false;
    }
}

function scheduleTaskResume(delay?: number) {
    if (resumeTimer !== null) window.clearTimeout(resumeTimer);
    const hasGeneratingTask = tasks.value.some(task => !taskReady(task));
    resumeTimer = window.setTimeout(async () => {
        resumeTimer = null;
        await resumeIncompleteTasks();
        scheduleTaskResume();
    }, delay ?? (hasGeneratingTask ? 2000 : 10000));
}

onMounted(() => {
    warmReportPageAssets();
    void resumeIncompleteTasks().finally(() => scheduleTaskResume());
    unsubscribe = subscribeReportTasks(next => {
        tasks.value = next;
        if (next.length) warmReportPageAssets();
        scheduleTaskResume();
    });
    runWhenIdle(warmReportPageAssets);
});

onBeforeUnmount(() => {
    unsubscribe?.();
    if (resumeTimer !== null) {
        window.clearTimeout(resumeTimer);
        resumeTimer = null;
    }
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

.tdr-list-page {
    min-height: 100vh;
    background: linear-gradient(180deg, #f8fbff 0%, #eef2ff 100%);
    color: #0f2142;
    font-family: "HarmonyOS Sans SC", "Microsoft YaHei", sans-serif;
}

.tdr-list-nav {
    height: 64px;
    padding: 0 11.8vw;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid rgba(148, 163, 184, 0.18);
}

.tdr-list-brand,
.tdr-list-back,
.tdr-task-main,
.tdr-task-open,
.tdr-task-delete {
    border: 0;
    background: transparent;
    font: inherit;
    cursor: pointer;
}

.tdr-list-brand {
    font-size: 13px;
    color: #52637f;
}

.tdr-list-back {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    color: #52637f;
    font-size: 14px;
}

.tdr-list-back svg {
    width: 16px;
    height: 16px;
}

.tdr-list-body {
    width: min(1120px, calc(100vw - 48px));
    margin: 0 auto;
    padding: 42px 0 72px;
}

.tdr-list-hero {
    text-align: center;
}

.tdr-list-hero h1 {
    margin: 0;
    font-size: 28px;
    line-height: 1.2;
    color: #071a3a;
    font-weight: 800;
}

.tdr-list-hero p {
    margin: 12px 0 0;
    color: #61728d;
    font-size: 14px;
}

.tdr-list-tags {
    display: flex;
    justify-content: center;
    gap: 10px;
    margin-top: 12px;
}

.tdr-list-tags span {
    padding: 4px 13px;
    border-radius: 999px;
    background: #eef1ff;
    border: 1px solid #d9ddff;
    color: #5b63df;
    font-size: 12px;
}

.tdr-list-tags span:nth-child(2) {
    color: #725de8;
    background: #f3efff;
    border-color: #ded5ff;
}

.tdr-list-tags span:nth-child(3) {
    color: #d87b15;
    background: #fff6e9;
    border-color: #ffe0ab;
}

.tdr-list-generator {
    margin-top: 18px;
}

.tdr-list-panel {
    margin-top: 18px;
    padding: 26px 32px 32px;
    background: rgba(255, 255, 255, 0.94);
    border: 1px solid rgba(207, 216, 239, 0.82);
    border-radius: 20px;
    box-shadow: 0 26px 62px rgba(83, 101, 180, 0.16);
}

.tdr-list-panel-head {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 18px;
    margin-bottom: 24px;
    color: #8290aa;
    font-size: 13px;
}

.tdr-list-panel-head div {
    height: 1px;
    background: linear-gradient(90deg, transparent, #dbe3f5);
}

.tdr-list-panel-head div:last-child {
    background: linear-gradient(90deg, #dbe3f5, transparent);
}

.tdr-task-list {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
    align-items: stretch;
    margin-top: 18px;
}

.tdr-task-row {
    position: relative;
    box-sizing: border-box;
    min-height: 270px;
    padding: 22px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    border: 1px solid #dfe7f5;
    border-radius: 16px;
    background: #fff;
}

.tdr-task-main {
    width: 100%;
    min-width: 0;
    display: grid;
    grid-template-columns: 18px minmax(0, 1fr);
    gap: 12px;
    align-items: start;
    padding: 2px 20px 0 0;
    text-align: left;
}

.tdr-task-main:disabled,
.tdr-task-open:disabled {
    cursor: wait;
    opacity: 0.58;
}

.tdr-task-status {
    width: 12px;
    height: 12px;
    margin-top: 5px;
    border-radius: 999px;
    display: grid;
    place-items: center;
    background: rgba(99, 102, 241, 0.14);
}

.tdr-task-status-dot {
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: #6b67f6;
}

.tdr-task-row--completed .tdr-task-status-dot {
    background: #24bb9c;
}

.tdr-task-row--failed .tdr-task-status-dot {
    background: #dd6a73;
}

.tdr-task-info {
    display: grid;
    gap: 7px;
    min-width: 0;
}

.tdr-task-info strong,
.tdr-task-info span {
    overflow: hidden;
    text-overflow: ellipsis;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    white-space: normal;
}

.tdr-task-info strong {
    font-size: 16px;
    line-height: 1.45;
    font-weight: 800;
    color: #12244a;
    -webkit-line-clamp: 2;
}

.tdr-task-info span {
    font-size: 13px;
    line-height: 1.6;
    color: #64738d;
    -webkit-line-clamp: 2;
}

.tdr-task-meta {
    min-width: 0;
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 15px;
}

.tdr-task-selected {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 14px;
    align-items: center;
    padding-top: 14px;
    border-top: 1px solid #edf1f8;
    color: #64738d;
    font-size: 12px;
}

.tdr-task-selected span:first-child {
    color: #273657;
    font-weight: 700;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.tdr-task-progress {
    display: grid;
    gap: 7px;
}

.tdr-task-progress-top {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    font-size: 12px;
}

.tdr-task-progress-top strong {
    color: #253394;
}

.tdr-task-progress-top span,
.tdr-task-progress p {
    margin: 0;
    color: #75839a;
}

.tdr-task-progress-track {
    height: 7px;
    overflow: hidden;
    border-radius: 999px;
    background: #edf1fa;
}

.tdr-task-progress-track span {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, #6d7cff, #24bb9c);
    transition: width 220ms ease;
}

.tdr-task-progress p {
    font-size: 12px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.tdr-task-open {
    height: 36px;
    border-radius: 999px;
    color: #fff;
    background: linear-gradient(135deg, #6968f4, #8b73ff);
    font-size: 13px;
    font-weight: 800;
}

.tdr-task-actions {
    display: flex;
    gap: 8px;
    justify-content: stretch;
    align-items: center;
    margin-top: auto;
}

.tdr-task-actions .tdr-task-open {
    min-width: 0;
    flex: 1;
    padding: 0 13px;
}

.tdr-task-download {
    background: linear-gradient(135deg, #24bb9c, #4b93c1);
}

.tdr-task-delete {
    position: absolute;
    top: 8px;
    right: 8px;
    width: 22px;
    height: 22px;
    padding: 0;
    border: 1px solid #fecdd3;
    border-radius: 999px;
    color: #be123c;
    background: #fff5f7;
    font-size: 18px;
    font-weight: 800;
    line-height: 18px;
    box-shadow: 0 8px 18px rgba(190, 18, 60, 0.08);
    z-index: 2;
}

.tdr-task-delete:hover {
    border-color: #fb7185;
    background: #ffe4e9;
    transform: translateY(-1px);
}

.tdr-empty {
    margin-top: 18px;
    padding: 34px;
    display: grid;
    gap: 8px;
    justify-items: center;
    color: #8a96ab;
    border-radius: 16px;
    background: #f8faff;
}

.tdr-empty span {
    color: #52637f;
    font-weight: 700;
}

.tdr-empty small {
    font-size: 13px;
}

.tdr-list-stats {
    display: flex;
    justify-content: center;
    gap: 46px;
    margin-top: 30px;
    color: #61718d;
}

.tdr-list-stats div {
    display: grid;
    gap: 6px;
    text-align: center;
}

.tdr-list-stats strong {
    color: #071a3a;
    font-size: 20px;
}

.tdr-list-stats span {
    font-size: 12px;
}

@media (max-width: 980px) {
    .tdr-list-nav {
        padding: 0 24px;
    }

    .tdr-task-list {
        grid-template-columns: 1fr;
    }

    .tdr-task-row {
        min-height: 250px;
    }
}
</style>
