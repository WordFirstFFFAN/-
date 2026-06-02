import type { ComparisonLayout, ComparisonPair } from '../../../types/school';
import { isSameComparison } from '../utils/comparisonKey';

const RECENT_KEY = 'school-compare:recent';
const SAVED_KEY = 'school-compare:saved';
const RECENT_LIMIT = 8;

function pairToLayout(pair: ComparisonPair): ComparisonLayout {
  return {
    schoolIds: [pair.leftSchoolId, pair.rightSchoolId, null],
  };
}

function layoutToPair(layout: ComparisonLayout): ComparisonPair {
  return {
    leftSchoolId: layout.schoolIds[0],
    rightSchoolId: layout.schoolIds[1],
  };
}

function isLayout(value: unknown): value is ComparisonLayout {
  return Boolean(
    value &&
      typeof value === 'object' &&
      'schoolIds' in value &&
      Array.isArray((value as { schoolIds?: unknown }).schoolIds),
  );
}

function isPair(value: unknown): value is ComparisonPair {
  return Boolean(
    value &&
      typeof value === 'object' &&
      'leftSchoolId' in value &&
      'rightSchoolId' in value,
  );
}

function normalizeEntry(entry: unknown): ComparisonLayout | null {
  if (isLayout(entry)) {
    const layout = entry as ComparisonLayout;
    return {
      schoolIds: [layout.schoolIds[0], layout.schoolIds[1], layout.schoolIds[2] ?? null],
      majorId: typeof layout.majorId === 'number' ? layout.majorId : undefined,
      majorTitle: typeof layout.majorTitle === 'string' ? layout.majorTitle : undefined,
      schoolNames: Array.isArray(layout.schoolNames)
        ? [layout.schoolNames[0] ?? null, layout.schoolNames[1] ?? null, layout.schoolNames[2] ?? null]
        : undefined,
    };
  }

  if (isPair(entry)) {
    return pairToLayout(entry);
  }

  return null;
}

function readList(key: string): ComparisonLayout[] {
  const raw = localStorage.getItem(key);
  if (!raw) {
    return [];
  }

  return (JSON.parse(raw) as unknown[])
    .map((entry) => normalizeEntry(entry))
    .filter((entry): entry is ComparisonLayout => entry !== null);
}

function writeList(key: string, layouts: ComparisonLayout[]) {
  localStorage.setItem(key, JSON.stringify(layouts));
}

export function readRecentComparisonLayouts(): ComparisonLayout[] {
  return readList(RECENT_KEY);
}

export function readSavedComparisonLayouts(): ComparisonLayout[] {
  return readList(SAVED_KEY);
}

export function readRecentComparisons(): ComparisonPair[] {
  return readRecentComparisonLayouts().map(layoutToPair);
}

export function readSavedComparisons(): ComparisonPair[] {
  return readSavedComparisonLayouts().map(layoutToPair);
}

export function appendRecentComparison(nextComparison: ComparisonLayout | ComparisonPair) {
  const nextLayout = isLayout(nextComparison) ? nextComparison : pairToLayout(nextComparison);
  const existing = readRecentComparisonLayouts().filter((layout) => !isSameComparison(layout, nextLayout));
  writeList(RECENT_KEY, [nextLayout, ...existing].slice(0, RECENT_LIMIT));
}

export function saveComparison(nextComparison: ComparisonLayout | ComparisonPair) {
  const nextLayout = isLayout(nextComparison) ? nextComparison : pairToLayout(nextComparison);
  const existing = readSavedComparisonLayouts().filter((layout) => !isSameComparison(layout, nextLayout));
  writeList(SAVED_KEY, [nextLayout, ...existing]);
}

export function deleteRecentComparison(targetComparison: ComparisonLayout | ComparisonPair) {
  const targetLayout = isLayout(targetComparison) ? targetComparison : pairToLayout(targetComparison);
  writeList(RECENT_KEY, readRecentComparisonLayouts().filter((layout) => !isSameComparison(layout, targetLayout)));
}

export function deleteSavedComparison(targetComparison: ComparisonLayout | ComparisonPair) {
  const targetLayout = isLayout(targetComparison) ? targetComparison : pairToLayout(targetComparison);
  writeList(SAVED_KEY, readSavedComparisonLayouts().filter((layout) => !isSameComparison(layout, targetLayout)));
}

export { pairToLayout, layoutToPair };
