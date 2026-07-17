const debugPort = Number(process.argv[2] || 9223);
const timeoutMs = Number(process.argv[3] || 180000);
const mode = String(process.argv[4] || 'stream');

const tabs = await fetch(`http://127.0.0.1:${debugPort}/json`).then(response => response.json());
const tab = tabs.find(item => item.type === 'page');
if (!tab?.webSocketDebuggerUrl) throw new Error('No debuggable page was found');

const socket = new WebSocket(tab.webSocketDebuggerUrl);
const pending = new Map();
let commandId = 0;

socket.addEventListener('message', event => {
    const message = JSON.parse(String(event.data || '{}'));
    if (!message.id || !pending.has(message.id)) return;
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(new Error(message.error.message || 'CDP command failed'));
    else resolve(message.result);
});

await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', reject, { once: true });
});

function call(method, params = {}) {
    const id = ++commandId;
    socket.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
}

async function evaluate(expression) {
    const result = await call('Runtime.evaluate', {
        expression,
        awaitPromise: true,
        returnByValue: true
    });
    return result.result?.value;
}

await call('Runtime.enable');

if (mode === 'screenshot') {
    await call('Page.enable');
    await new Promise(resolve => setTimeout(resolve, 3000));
    const outputPath = String(process.argv[5] || 'live-report-browser-probe.png');
    const capture = await call('Page.captureScreenshot', {
        format: 'png',
        captureBeyondViewport: false,
        fromSurface: true
    });
    const { writeFile } = await import('node:fs/promises');
    await writeFile(outputPath, Buffer.from(capture.data, 'base64'));
    socket.close();
    console.log(JSON.stringify({ outputPath }, null, 2));
    process.exit(0);
}

if (mode === 'reopen') {
    await new Promise(resolve => setTimeout(resolve, 4000));
    const listState = await evaluate(`(() => {
        const card = document.querySelector('.tdr-task-row');
        return {
            title: card?.querySelector('.tdr-task-info strong')?.textContent?.trim() || '',
            status: card?.querySelector('.tdr-task-progress-top strong')?.textContent?.trim() || '',
            progress: card?.querySelector('.tdr-task-progress-top span')?.textContent?.trim() || '',
            action: card?.querySelector('.tdr-task-open')?.textContent?.trim() || ''
        };
    })()`);
    await evaluate(`document.querySelector('.tdr-task-row .tdr-task-open')?.click()`);
    await new Promise(resolve => setTimeout(resolve, 6000));
    const reportState = await evaluate(`(() => ({
        href: location.href,
        status: document.querySelector('.report-stream-status')?.textContent?.replace(/\\s+/g, ' ').trim() || '',
        sectionCount: document.querySelectorAll('.report-article [data-report-section]').length,
        downloadDisabled: Boolean(document.querySelector('.download-button--preview')?.disabled),
        snapshotError: document.querySelector('.report-snapshot-error')?.textContent?.replace(/\\s+/g, ' ').trim() || ''
    }))()`);
    socket.close();
    console.log(JSON.stringify({ listState, reportState }, null, 2));
    process.exit(0);
}

if (mode === 'inspect') {
    await new Promise(resolve => setTimeout(resolve, 7000));
    const state = await evaluate(`(() => ({
        href: location.href,
        status: document.querySelector('.report-stream-status')?.textContent?.replace(/\\s+/g, ' ').trim() || '',
        playbackDuration: getComputedStyle(document.querySelector('.talent-report-page')).getPropertyValue('--report-stream-playback-duration').trim(),
        contentAnimationDuration: (() => {
            const item = document.querySelector('.report-stream-item.is-visible');
            return item ? getComputedStyle(item).animationDuration : '';
        })(),
        sidebarProgress: Number(document.querySelector('.sidebar-generation-progress [role="progressbar"]')?.getAttribute('aria-valuenow') || 0),
        progressAboveCompletion: (() => {
            const progress = document.querySelector('.sidebar-generation-progress');
            const completion = document.querySelector('.completion');
            return Boolean(progress && completion && (progress.compareDocumentPosition(completion) & Node.DOCUMENT_POSITION_FOLLOWING));
        })(),
        sectionCount: document.querySelectorAll('.report-article [data-report-section]').length,
        catalogCount: document.querySelectorAll('.catalog-item').length,
        hasTail: Boolean(document.querySelector('.live-report-tail')),
        downloadDisabled: Boolean(document.querySelector('.download-button--preview')?.disabled),
        snapshotError: document.querySelector('.report-snapshot-error')?.textContent?.replace(/\\s+/g, ' ').trim() || '',
        apiResources: performance.getEntriesByType('resource').map(entry => entry.name).filter(name => name.includes('/api/'))
    }))()`);
    socket.close();
    console.log(JSON.stringify(state, null, 2));
    process.exit(0);
}

const readMetrics = () => evaluate(`(() => ({
    href: location.href,
    status: document.querySelector('.report-stream-status')?.textContent?.replace(/\\s+/g, ' ').trim() || '',
    sidebarProgress: Number(document.querySelector('.sidebar-generation-progress [role="progressbar"]')?.getAttribute('aria-valuenow') || 0),
    progressAboveCompletion: (() => {
        const progress = document.querySelector('.sidebar-generation-progress');
        const completion = document.querySelector('.completion');
        return Boolean(progress && completion && (progress.compareDocumentPosition(completion) & Node.DOCUMENT_POSITION_FOLLOWING));
    })(),
    sectionCount: document.querySelectorAll('.report-article [data-report-section]').length,
    catalogCount: document.querySelectorAll('.catalog-item').length,
    catalogIds: Array.from(document.querySelectorAll('.catalog-item')).map(item => item.getAttribute('data-catalog-id') || ''),
    catalogLabels: Array.from(document.querySelectorAll('.catalog-item')).map(item => item.textContent?.replace(/\\s+/g, ' ').trim() || ''),
    visibleHeadingIds: Array.from(document.querySelectorAll('[data-report-section]')).filter(section => {
        const heading = Array.from(section.children).find(child => child.matches('h2,h3,h5,.topic-heading-row'));
        return Boolean(heading?.classList.contains('is-visible'));
    }).map(section => section.id),
    catalogAheadIds: Array.from(document.querySelectorAll('.catalog-item')).map(item => item.getAttribute('data-catalog-id') || '').filter(id => {
        const section = id ? document.getElementById(id) : null;
        const heading = section ? Array.from(section.children).find(child => child.matches('h2,h3,h5,.topic-heading-row')) : null;
        return !heading?.classList.contains('is-visible');
    }),
    hasTail: Boolean(document.querySelector('.live-report-tail')),
    downloadDisabled: Boolean(document.querySelector('.download-button--preview')?.disabled),
    snapshotError: document.querySelector('.report-snapshot-error')?.textContent?.replace(/\\s+/g, ' ').trim() || ''
}))()`);

const startedAt = Date.now();
let firstPartial = null;
let finalState = null;
let previousState = null;
const regressions = [];
while (Date.now() - startedAt < timeoutMs) {
    const metrics = await readMetrics();
    if (!firstPartial && metrics.hasTail && metrics.sectionCount > 0) firstPartial = metrics;
    if (previousState) {
        const retainedPrefix = previousState.catalogIds.every((item, index) => metrics.catalogIds[index] === item);
        if (metrics.sidebarProgress < previousState.sidebarProgress) {
            regressions.push(`progress:${previousState.sidebarProgress}->${metrics.sidebarProgress}`);
        }
        if (metrics.sectionCount < previousState.sectionCount) {
            regressions.push(`sections:${previousState.sectionCount}->${metrics.sectionCount}`);
        }
        if (!retainedPrefix) {
            regressions.push(`catalog-prefix:${previousState.catalogCount}->${metrics.catalogCount}`);
        }
    }
    if (metrics.catalogAheadIds.length) {
        regressions.push(`catalog-ahead:${metrics.catalogAheadIds.join(',')}`);
    }
    finalState = metrics;
    previousState = metrics;
    if (!metrics.hasTail && !metrics.downloadDisabled && /完整报告|已显示完整/u.test(metrics.status)) break;
    await new Promise(resolve => setTimeout(resolve, 2000));
}

const network = await evaluate(`performance.getEntriesByType('resource')
    .map(entry => entry.name)
    .filter(name => name.includes('/api/'))`);
socket.close();

console.log(JSON.stringify({
    elapsedMs: Date.now() - startedAt,
    firstPartial,
    finalState,
    regressions,
    apiResources: network,
    completed: Boolean(
        finalState
        && finalState.sidebarProgress === 100
        && finalState.progressAboveCompletion
        && regressions.length === 0
        && !finalState.hasTail
        && !finalState.downloadDisabled
        && /完整报告|已显示完整/u.test(finalState.status)
    )
}, null, 2));
