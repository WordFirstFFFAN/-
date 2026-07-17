import type { ReportTaskSnapshotManifest } from './reportTaskStore';

export interface LiveReportContentBlock {
    id: string;
    nodeIds: readonly string[];
    dependencies: readonly string[];
    weight: number;
    optional?: boolean;
    activationKey?: string;
}

export interface LiveReportProgress {
    percent: number;
    visibleBlockIds: ReadonlySet<string>;
    visibleNodeIds: ReadonlySet<string>;
    completedSnapshotKeys: ReadonlySet<string>;
    blockedBy: string | null;
    visibleWeight: number;
    totalWeight: number;
}

export interface CommittedLiveReportProgress {
    percent: number;
    visibleNodeIds: ReadonlySet<string>;
}

const block = (
    id: string,
    dependencies: readonly string[],
    weight: number,
    nodeIds: readonly string[] = [id],
    optional = false,
    activationKey?: string
): LiveReportContentBlock => ({ id, nodeIds, dependencies, weight, optional, activationKey });

export const LIVE_REPORT_CONTENT_BLOCKS: readonly LiveReportContentBlock[] = [
    block('macro-background', ['policy-store'], 9),
    block('regional-background', ['regional-policy-background'], 7),
    block('survey-purpose', ['survey-purpose'], 4),
    block('survey-object', ['sample-distribution'], 4, ['survey-object', 'object-enterprise', 'object-school']),
    block('literature-research', [], 3),
    block('data-analysis', [], 7),
    block('sample-info', ['sample-distribution', 'sample-distribution-province'], 8),
    block('industry-scale', ['industry-scale'], 9),
    block('technology-evolution-intelligent-autonomous', [], 4),
    block('technology-evolution-endurance-payload', [], 4),
    block('technology-evolution-networking', [], 4),
    block('technology-evolution-material-reliability', [], 4),
    block('technology-evolution-safety-supervision', [], 4),
    block('technology-evolution-summary', [], 3),
    block('industry-chain-analysis', ['claw-positions'], 8),
    block(
        'key-enterprise-analysis',
        ['key-enterprise-recruitment'],
        10,
        ['key-enterprise-analysis', 'dji', 'jouav', 'ehang', 'xag', 'autoflight']
    ),
    block('regional-layout', ['national-demand-analysis'], 5),
    block('regional-spatial-layout', ['regional-industry-map', 'regional-industry-scoped-map', 'regional-industry-city-geo'], 10),
    block('province-key-enterprises', ['province-key-enterprises'], 7),
    block('agriculture-plant-protection', ['dify-application-field-1'], 4),
    block('logistics-delivery', ['dify-application-field-2'], 4),
    block('industrial-inspection', ['dify-application-field-3'], 4),
    block('geographic-mapping', ['dify-application-field-4'], 4),
    block('security-monitoring', ['dify-application-field-5'], 4),
    block('emergency-rescue', ['dify-application-field-6'], 4),
    block('culture-tourism-sports', ['dify-application-field-7'], 4),
    block('demand-gap', ['national-demand-analysis', 'talent-demand-map', 'national-rank'], 10),
    block('regional-demand-scope', ['selected-job-rank', 'regional-all-job-rank', 'regional-job-scope'], 9),
    block('job-group', ['selected-job-rank'], 8),
    block('education-structure', ['education-industry', 'education-selected'], 7),
    block('experience-requirement', ['experience-industry', 'experience-selected'], 7),
    block('salary-treatment', ['salary-industry', 'salary-selected'], 7),
    block('capability-quality', ['position-capability-profiles'], 12, ['capability-quality'], true),
    block('national-school-major-map', ['school-major-map'], 10, ['national-school-major-map'], false, 'section-analysis-1'),
    block(
        'provincial-level',
        ['province-school-distribution', 'province-school-analysis', 'regional-industry-city-geo'],
        12,
        ['provincial-level'],
        false,
        'section-analysis-1'
    ),
    block('direction-segmentation', ['section-analysis-1'], 5, ['direction-segmentation'], true),
    block('course-extension', ['section-analysis-2'], 5, ['course-extension'], true),
    block('practice-gap', ['section-analysis-3'], 5, ['practice-gap'], true),
    block('school-enterprise-cooperation', ['section-analysis-4'], 5, ['school-enterprise-cooperation'], true),
    block('certificate-system', ['section-analysis-5'], 5, ['certificate-system'], true),
    block('teacher-team', ['section-analysis-6'], 5, ['teacher-team'], true),
    block('conclusion-regional-layout', ['section-analysis-101'], 5),
    block('conclusion-job-demand', ['section-analysis-102'], 5),
    block('conclusion-education-experience', ['section-analysis-103'], 5),
    block('conclusion-capability', ['section-analysis-104'], 5),
    block('suggestion-positioning', [], 7),
    block('suggestion-curriculum', [], 7),
    block('suggestion-practice', [], 7),
    block('suggestion-cooperation-faculty', [], 7),
    block('suggestion-quality', [], 7),
    block('suggestion-certificate-training', [], 7)
];

function manifestItemKeys(manifest: ReportTaskSnapshotManifest) {
    return new Set(manifest.items.map(item => item.key));
}

export function activeLiveReportBlocks(
    manifest: ReportTaskSnapshotManifest,
    blocks: readonly LiveReportContentBlock[] = LIVE_REPORT_CONTENT_BLOCKS
) {
    const itemKeys = manifestItemKeys(manifest);
    return blocks.filter(item => (
        !item.optional || item.dependencies.some(key => itemKeys.has(key))
    )).filter(item => !item.activationKey || itemKeys.has(item.activationKey));
}

export function completedLiveReportSnapshotKeys(manifest: ReportTaskSnapshotManifest) {
    return new Set(manifest.items
        .filter(item => item.status === 'completed' && item.hasSnapshot)
        .map(item => item.key));
}

export function calculateLiveReportProgress(
    manifest: ReportTaskSnapshotManifest,
    blocks: readonly LiveReportContentBlock[] = LIVE_REPORT_CONTENT_BLOCKS
): LiveReportProgress {
    const activeBlocks = activeLiveReportBlocks(manifest, blocks);
    const completedSnapshotKeys = completedLiveReportSnapshotKeys(manifest);
    const visibleBlockIds = new Set<string>();
    const visibleNodeIds = new Set<string>();
    const totalWeight = activeBlocks.reduce((sum, item) => sum + Math.max(0, item.weight), 0);
    let visibleWeight = 0;
    let blockedBy: string | null = null;

    for (const item of activeBlocks) {
        const ready = item.dependencies.every(key => completedSnapshotKeys.has(key));
        if (!ready) {
            blockedBy = item.dependencies.find(key => !completedSnapshotKeys.has(key)) || item.id;
            break;
        }
        visibleBlockIds.add(item.id);
        item.nodeIds.forEach(id => visibleNodeIds.add(id));
        visibleWeight += Math.max(0, item.weight);
    }

    const percent = totalWeight > 0
        ? Math.min(100, Math.max(0, Math.round((visibleWeight / totalWeight) * 100)))
        : 0;
    return {
        percent,
        visibleBlockIds,
        visibleNodeIds,
        completedSnapshotKeys,
        blockedBy,
        visibleWeight,
        totalWeight
    };
}

export function advanceLiveReportProgress(
    current: CommittedLiveReportProgress,
    candidate: CommittedLiveReportProgress
): CommittedLiveReportProgress {
    if (candidate.percent < current.percent) return current;
    for (const id of current.visibleNodeIds) {
        if (!candidate.visibleNodeIds.has(id)) return current;
    }
    if (
        candidate.visibleNodeIds.size === current.visibleNodeIds.size
        && candidate.percent === current.percent
    ) {
        return current;
    }
    return {
        percent: candidate.percent,
        visibleNodeIds: new Set(candidate.visibleNodeIds)
    };
}
