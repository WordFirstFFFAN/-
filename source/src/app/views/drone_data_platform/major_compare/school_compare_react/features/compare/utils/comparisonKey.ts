import type { ComparisonLayout } from '../../../types/school';

export function createComparisonKey(layout: ComparisonLayout): string {
  return layout.schoolIds.map((schoolId) => schoolId ?? '__empty__').join('::');
}

export function isSameComparison(a: ComparisonLayout, b: ComparisonLayout): boolean {
  return createComparisonKey(a) === createComparisonKey(b);
}
