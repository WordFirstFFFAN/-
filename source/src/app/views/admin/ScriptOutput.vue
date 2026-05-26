<template>
    <main class="script-output-page">
        <header class="page-head">
            <RouterLink class="back-link" to="/">返回首页</RouterLink>
            <div>
                <p class="eyebrow">Script Output</p>
                <h1>脚本产出内容</h1>
                <p>展示当前生成模块中的政策内容；脚本服务可用时，会同步显示后台存储与输出文件。</p>
            </div>
            <button type="button" class="refresh-button" :disabled="loading" @click="loadRemoteOutput">
                {{ loading ? '刷新中' : '刷新' }}
            </button>
        </header>

        <section class="status-strip" aria-label="产出状态">
            <div>
                <span>内容来源</span>
                <strong>{{ sourceLabel }}</strong>
            </div>
            <div>
                <span>政策数量</span>
                <strong>{{ policyCount }}</strong>
            </div>
            <div>
                <span>生成时间</span>
                <strong>{{ generatedAt || '暂无' }}</strong>
            </div>
        </section>

        <p v-if="errorMessage" class="notice" role="status">{{ errorMessage }}</p>

        <section class="content-layout">
            <article class="output-panel">
                <div class="panel-head">
                    <h2>政策段落</h2>
                </div>
                <p v-if="!paragraphs.length" class="empty-text">暂无段落内容。</p>
                <p v-for="paragraph in paragraphs" :key="paragraph" class="paragraph">{{ paragraph }}</p>
            </article>

            <article class="output-panel">
                <div class="panel-head">
                    <h2>政策表格</h2>
                </div>
                <p v-if="!policyTables.length" class="empty-text">暂无政策表格。</p>
                <section v-for="table in policyTables" :key="table.title" class="policy-table">
                    <h3>{{ table.title }}</h3>
                    <div v-for="row in table.rows" :key="`${table.title}-${row.title}`" class="policy-row">
                        <time>{{ row.publishDate || '日期未知' }}</time>
                        <strong>{{ row.title }}</strong>
                        <p>{{ cleanContent(row.content) }}</p>
                        <a
                            v-for="url in row.urls || []"
                            :key="url"
                            :href="url"
                            target="_blank"
                            rel="noopener noreferrer"
                        >
                            原文链接
                        </a>
                    </div>
                </section>
            </article>

            <article class="output-panel files-panel">
                <div class="panel-head">
                    <h2>输出文件</h2>
                </div>
                <p v-if="!files.length" class="empty-text">脚本服务未返回输出文件列表。</p>
                <button
                    v-for="file in files"
                    :key="file.name"
                    type="button"
                    class="file-row"
                    @click="loadFile(file.name)"
                >
                    <span>{{ file.name }}</span>
                    <small>{{ formatSize(file.size) }} · {{ file.modifiedAt }}</small>
                </button>
                <pre v-if="selectedFileText" class="file-preview">{{ selectedFileText }}</pre>
            </article>
        </section>
    </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import {
    generatedMacroBackgroundParagraphs,
    generatedMacroBackgroundPolicyTables
} from '@/app/views/drone_data_platform/generated_report_content'
import { getPolicyContentBaseUrl } from '@/talent-demand-report/policyContentApi'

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

interface OutputFile {
    name: string;
    size: number;
    modifiedAt: string;
}

interface StorePayload {
    paragraphs?: string[];
    policyTables?: PolicyTable[];
    policyCount?: number;
    storePolicyCount?: number;
    generatedAt?: string;
}

const loading = ref(false)
const errorMessage = ref('')
const remoteStore = ref<StorePayload | null>(null)
const files = ref<OutputFile[]>([])
const selectedFileText = ref('')

const paragraphs = computed(() => remoteStore.value?.paragraphs?.length
    ? remoteStore.value.paragraphs
    : generatedMacroBackgroundParagraphs)

const policyTables = computed(() => remoteStore.value?.policyTables?.length
    ? remoteStore.value.policyTables
    : generatedMacroBackgroundPolicyTables)

const policyCount = computed(() => remoteStore.value?.policyCount || remoteStore.value?.storePolicyCount || countPolicyRows(policyTables.value))
const generatedAt = computed(() => remoteStore.value?.generatedAt || '')
const sourceLabel = computed(() => remoteStore.value ? '脚本服务 store' : '前端生成模块')

function countPolicyRows(tables: PolicyTable[]) {
    return tables.reduce((total, table) => total + table.rows.length, 0)
}

function cleanContent(content: string) {
    return content.replace(/【\s*来源:[\s\S]*?】/g, '').trim()
}

function formatSize(size: number) {
    if (size < 1024) return `${size} B`
    if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
    return `${(size / 1024 / 1024).toFixed(1)} MB`
}

async function requestJson<T>(path: string): Promise<T> {
    const response = await fetch(`${getPolicyContentBaseUrl()}${path}`)
    const payload = await response.json()
    if (!response.ok || payload.ok === false) throw new Error(payload.error || `HTTP ${response.status}`)
    return payload as T
}

async function loadRemoteOutput() {
    loading.value = true
    errorMessage.value = ''
    selectedFileText.value = ''
    try {
        const storePayload = await requestJson<{ ok: boolean; data: StorePayload }>('/api/admin/store')
        remoteStore.value = storePayload.data || null
        const filesPayload = await requestJson<{ ok: boolean; files: OutputFile[] }>('/api/admin/files')
        files.value = filesPayload.files || []
    } catch (error) {
        errorMessage.value = `未连接到脚本服务，当前显示前端内置生成内容。${error instanceof Error ? error.message : ''}`
        remoteStore.value = null
        files.value = []
    } finally {
        loading.value = false
    }
}

async function loadFile(name: string) {
    selectedFileText.value = ''
    try {
        const payload = await requestJson<{ ok: boolean; text: string }>(`/api/admin/file?name=${encodeURIComponent(name)}`)
        selectedFileText.value = payload.text || ''
    } catch (error) {
        selectedFileText.value = error instanceof Error ? error.message : '文件读取失败'
    }
}

onMounted(loadRemoteOutput)
</script>

<style scoped>
.script-output-page {
    min-height: 100vh;
    padding: 34px 28px 56px;
    background: #f6f8fb;
    color: #172033;
    font-family: "Microsoft YaHei", "PingFang SC", Arial, sans-serif;
}

.page-head,
.status-strip,
.content-layout {
    width: min(1120px, 100%);
    margin: 0 auto;
}

.page-head {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: 22px;
    align-items: start;
    margin-bottom: 18px;
}

.back-link,
.refresh-button {
    height: 36px;
    padding: 0 14px;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    background: #ffffff;
    color: #1f3f7a;
    font-size: 14px;
    font-weight: 800;
    text-decoration: none;
}

.back-link {
    display: inline-grid;
    place-items: center;
}

.refresh-button {
    cursor: pointer;
}

.refresh-button:disabled {
    cursor: wait;
    opacity: 0.7;
}

.eyebrow {
    margin: 0 0 8px;
    color: #3366cc;
    font-size: 13px;
    font-weight: 900;
}

h1,
h2,
h3,
p {
    margin-top: 0;
}

h1 {
    margin-bottom: 8px;
    color: #111827;
    font-size: 32px;
    line-height: 1.25;
}

.page-head p {
    margin-bottom: 0;
    color: #64748b;
    font-size: 15px;
    line-height: 1.7;
}

.status-strip {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1px;
    overflow: hidden;
    border: 1px solid #dce4ef;
    border-radius: 8px;
    background: #dce4ef;
}

.status-strip div {
    padding: 16px 18px;
    background: #ffffff;
}

.status-strip span {
    display: block;
    margin-bottom: 7px;
    color: #64748b;
    font-size: 13px;
}

.status-strip strong {
    color: #111827;
    font-size: 18px;
}

.notice {
    width: min(1120px, 100%);
    margin: 14px auto 0;
    padding: 12px 14px;
    border: 1px solid #f1d7a7;
    border-radius: 8px;
    background: #fff7e8;
    color: #805600;
    font-size: 14px;
}

.content-layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
    margin-top: 16px;
}

.output-panel {
    padding: 22px;
    border: 1px solid #dce4ef;
    border-radius: 8px;
    background: #ffffff;
}

.panel-head {
    margin-bottom: 16px;
}

h2 {
    margin-bottom: 0;
    color: #111827;
    font-size: 21px;
    line-height: 1.35;
}

.paragraph {
    margin-bottom: 12px;
    color: #263246;
    font-size: 15px;
    line-height: 1.8;
}

.empty-text {
    margin-bottom: 0;
    color: #94a3b8;
    font-size: 14px;
}

.policy-table + .policy-table {
    margin-top: 22px;
}

h3 {
    margin-bottom: 12px;
    color: #1f3f7a;
    font-size: 17px;
}

.policy-row {
    padding: 14px 0;
    border-top: 1px solid #edf2f7;
}

.policy-row time {
    display: block;
    margin-bottom: 6px;
    color: #64748b;
    font-size: 13px;
}

.policy-row strong {
    display: block;
    margin-bottom: 8px;
    color: #111827;
    font-size: 16px;
    line-height: 1.5;
}

.policy-row p {
    margin-bottom: 8px;
    color: #334155;
    font-size: 14px;
    line-height: 1.75;
}

.policy-row a {
    color: #2458c9;
    font-size: 14px;
    font-weight: 800;
}

.files-panel {
    display: grid;
    gap: 10px;
}

.file-row {
    display: grid;
    gap: 5px;
    width: 100%;
    padding: 12px 14px;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background: #f8fafc;
    color: #172033;
    text-align: left;
    cursor: pointer;
}

.file-row span {
    font-size: 14px;
    font-weight: 800;
}

.file-row small {
    color: #64748b;
    font-size: 12px;
}

.file-preview {
    max-height: 420px;
    margin: 8px 0 0;
    padding: 14px;
    overflow: auto;
    border-radius: 8px;
    background: #111827;
    color: #e5e7eb;
    font-size: 12px;
    line-height: 1.7;
    white-space: pre-wrap;
}

@media (max-width: 820px) {
    .script-output-page {
        padding: 22px 16px 38px;
    }

    .page-head {
        grid-template-columns: 1fr;
    }

    .status-strip {
        grid-template-columns: 1fr;
    }
}
</style>
