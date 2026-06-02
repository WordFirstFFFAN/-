import { useEffect, useMemo, useRef, useState } from 'react';
import type { ComparisonLayout, ComparisonPair, School } from '../../../types/school';
import {
  appendRecentComparison,
  deleteRecentComparison,
  deleteSavedComparison,
  readRecentComparisonLayouts,
  readSavedComparisonLayouts,
  saveComparison,
} from '../storage/comparisonStorage';

function pairToLayout(comparison: ComparisonPair | ComparisonLayout): ComparisonLayout {
  if ('schoolIds' in comparison) {
    return {
      schoolIds: [comparison.schoolIds[0], comparison.schoolIds[1], comparison.schoolIds[2] ?? null],
    };
  }

  return {
    schoolIds: [comparison.leftSchoolId, comparison.rightSchoolId, null],
  };
}

function layoutToPair(layout: ComparisonLayout): ComparisonPair {
  return {
    leftSchoolId: layout.schoolIds[0],
    rightSchoolId: layout.schoolIds[1],
  };
}

function normalizeLayoutForSchools(layout: ComparisonLayout, schools: School[]): ComparisonLayout {
  const availableIds = new Set(schools.map((school) => school.id));
  const firstId = layout.schoolIds[0] && availableIds.has(layout.schoolIds[0]) ? layout.schoolIds[0] : null;
  let secondId = layout.schoolIds[1] && availableIds.has(layout.schoolIds[1]) ? layout.schoolIds[1] : null;

  if (secondId === firstId) secondId = null;

  const thirdId = layout.schoolIds[2] && availableIds.has(layout.schoolIds[2]) && layout.schoolIds[2] !== firstId && layout.schoolIds[2] !== secondId
    ? layout.schoolIds[2]
    : null;

  return { schoolIds: [firstId, secondId, thirdId] };
}

function sameLayout(a: ComparisonLayout, b: ComparisonLayout) {
  return a.schoolIds[0] === b.schoolIds[0] && a.schoolIds[1] === b.schoolIds[1] && a.schoolIds[2] === b.schoolIds[2];
}

function hasComparableSchools(layout: ComparisonLayout) {
  return layout.schoolIds.filter((schoolId) => schoolId !== null).length >= 2;
}

type SharedHookState = {
  leftSchool: School | null;
  rightSchool: School | null;
  leftSchoolId: string | null;
  rightSchoolId: string | null;
  schoolIds: ComparisonLayout['schoolIds'];
  hasThirdSchool: boolean;
  selectSchool: (slotIndex: 0 | 1 | 2, nextSchoolId: string) => void;
  removeThirdSchool: () => void;
  selectLeftSchool: (nextSchoolId: string) => void;
  selectRightSchool: (nextSchoolId: string) => void;
  swapSchools: (fromIndex?: 0 | 1 | 2, toIndex?: 0 | 1 | 2) => void;
  saveCurrentComparison: () => void;
  deleteSavedComparison: (targetComparison: ComparisonPair | ComparisonLayout) => void;
  deleteRecentComparison: (targetComparison: ComparisonPair | ComparisonLayout) => void;
  restoreComparison: (nextComparison: ComparisonPair | ComparisonLayout) => void;
  recentComparisonPairs: ComparisonPair[];
  savedComparisonPairs: ComparisonPair[];
};

type LayoutHookState = SharedHookState & {
  recentComparisons: ComparisonLayout[];
  savedComparisons: ComparisonLayout[];
};

type PairCompatibleHookState = SharedHookState & {
  recentComparisons: ComparisonPair[];
  savedComparisons: ComparisonPair[];
};

type LayoutOptions = {
  schools: School[];
  defaultComparison: ComparisonLayout;
  majorId?: number;
  majorTitle?: string;
};

type PairOptions = {
  schools: School[];
  defaultComparison: ComparisonPair;
  majorId?: number;
  majorTitle?: string;
};

export function useSchoolCompareState(options: LayoutOptions): LayoutHookState;
export function useSchoolCompareState(options: PairOptions): PairCompatibleHookState;
export function useSchoolCompareState({
  schools,
  defaultComparison,
  majorId,
  majorTitle,
}: LayoutOptions | PairOptions) {
  const defaultLayout = useMemo(() => pairToLayout(defaultComparison), [defaultComparison]);
  const usesPairCompatibility = !('schoolIds' in defaultComparison);
  const [schoolIds, setSchoolIds] = useState<ComparisonLayout['schoolIds']>(defaultLayout.schoolIds);
  const [recentComparisonLayouts, setRecentComparisonLayouts] = useState<ComparisonLayout[]>([]);
  const [savedComparisonLayouts, setSavedComparisonLayouts] = useState<ComparisonLayout[]>([]);
  const schoolIdsRef = useRef<ComparisonLayout['schoolIds']>(defaultLayout.schoolIds);

  useEffect(() => {
    schoolIdsRef.current = schoolIds;
  }, [schoolIds]);

  useEffect(() => {
    const recent = readRecentComparisonLayouts();
    const saved = readSavedComparisonLayouts();

    schoolIdsRef.current = defaultLayout.schoolIds;
    setSchoolIds(defaultLayout.schoolIds);

    if (recent.length === 0 && hasComparableSchools(defaultLayout)) {
      appendRecentComparison(defaultLayout);
      setRecentComparisonLayouts([defaultLayout]);
    } else {
      setRecentComparisonLayouts(recent);
    }

    setSavedComparisonLayouts(saved);
  }, [defaultLayout]);

  const safeLayout = useMemo(
    () => normalizeLayoutForSchools({ schoolIds }, schools),
    [schools, schoolIds],
  );
  const safeSchoolIds = safeLayout.schoolIds;
  const hasThirdSchool = safeSchoolIds[2] !== null;

  useEffect(() => {
    if (!sameLayout({ schoolIds }, safeLayout)) {
      schoolIdsRef.current = safeLayout.schoolIds;
      setSchoolIds(safeLayout.schoolIds);
    }
  }, [safeLayout, schoolIds]);

  const leftSchool = useMemo(() => safeSchoolIds[0] ? schools.find((candidate) => candidate.id === safeSchoolIds[0]) ?? null : null, [schools, safeSchoolIds]);
  const rightSchool = useMemo(() => safeSchoolIds[1] ? schools.find((candidate) => candidate.id === safeSchoolIds[1]) ?? null : null, [schools, safeSchoolIds]);

  const recentComparisonPairs = useMemo(
    () => recentComparisonLayouts.map(layoutToPair),
    [recentComparisonLayouts],
  );
  const savedComparisonPairs = useMemo(
    () => savedComparisonLayouts.map(layoutToPair),
    [savedComparisonLayouts],
  );

  function syncRecent(nextLayout: ComparisonLayout) {
    if (!hasComparableSchools(nextLayout)) {
      return;
    }
    appendRecentComparison(nextLayout);
    setRecentComparisonLayouts(readRecentComparisonLayouts());
  }

  function updateLayout(nextLayout: ComparisonLayout) {
    schoolIdsRef.current = nextLayout.schoolIds;
    setSchoolIds(nextLayout.schoolIds);
    syncRecent(nextLayout);
  }

  function selectSchool(slotIndex: 0 | 1 | 2, nextSchoolId: string) {
    const currentSchoolIds = schoolIdsRef.current;
    const currentSchoolId = currentSchoolIds[slotIndex];

    if (currentSchoolId === nextSchoolId) {
      return;
    }

    if (currentSchoolIds.some((schoolId, index) => index !== slotIndex && schoolId === nextSchoolId)) {
      return;
    }

    const nextSchoolIds: ComparisonLayout['schoolIds'] = [...currentSchoolIds];
    nextSchoolIds[slotIndex] = nextSchoolId;
    updateLayout({ schoolIds: nextSchoolIds });
  }

  function removeThirdSchool() {
    const currentSchoolIds = schoolIdsRef.current;
    updateLayout({ schoolIds: [currentSchoolIds[0], currentSchoolIds[1], null] });
  }

  function swapSchools(fromIndex: 0 | 1 | 2 = 0, toIndex: 0 | 1 | 2 = 1) {
    const currentSchoolIds = schoolIdsRef.current;

    if (fromIndex === toIndex) {
      return;
    }

    if (
      (fromIndex === 0 && toIndex === 1) ||
      (fromIndex === 1 && toIndex === 0)
    ) {
      updateLayout({ schoolIds: [currentSchoolIds[1], currentSchoolIds[0], currentSchoolIds[2]] });
      return;
    }

    const thirdSchoolId = currentSchoolIds[2];
    if (thirdSchoolId === null) {
      return;
    }

    if (
      (fromIndex === 1 && toIndex === 2) ||
      (fromIndex === 2 && toIndex === 1)
    ) {
      updateLayout({ schoolIds: [currentSchoolIds[0], thirdSchoolId, currentSchoolIds[1]] });
      return;
    }

    if (
      (fromIndex === 0 && toIndex === 2) ||
      (fromIndex === 2 && toIndex === 0)
    ) {
      updateLayout({ schoolIds: [thirdSchoolId, currentSchoolIds[1], currentSchoolIds[0]] });
    }
  }

  function saveCurrentComparison() {
    if (!hasComparableSchools({ schoolIds: schoolIdsRef.current })) {
      return;
    }
    const schoolNames = schoolIdsRef.current.map((schoolId) => {
      if (!schoolId) return null;
      return schools.find((school) => school.id === schoolId)?.name ?? schoolId;
    }) as ComparisonLayout['schoolNames'];
    saveComparison({
      schoolIds: schoolIdsRef.current,
      majorId,
      majorTitle,
      schoolNames,
    });
    setSavedComparisonLayouts(readSavedComparisonLayouts());
  }

  function removeSavedComparison(targetComparison: ComparisonPair | ComparisonLayout) {
    deleteSavedComparison(targetComparison);
    setSavedComparisonLayouts(readSavedComparisonLayouts());
  }

  function removeRecentComparison(targetComparison: ComparisonPair | ComparisonLayout) {
    deleteRecentComparison(targetComparison);
    setRecentComparisonLayouts(readRecentComparisonLayouts());
  }

  function restoreComparison(nextComparison: ComparisonPair | ComparisonLayout) {
    updateLayout(pairToLayout(nextComparison));
  }

  function selectLeftSchool(nextSchoolId: string) {
    selectSchool(0, nextSchoolId);
  }

  function selectRightSchool(nextSchoolId: string) {
    selectSchool(1, nextSchoolId);
  }

  const sharedState: SharedHookState = {
    leftSchool,
    rightSchool,
    leftSchoolId: safeSchoolIds[0],
    rightSchoolId: safeSchoolIds[1],
    schoolIds: safeSchoolIds,
    hasThirdSchool,
    selectSchool,
    removeThirdSchool,
    selectLeftSchool,
    selectRightSchool,
    swapSchools,
    saveCurrentComparison,
    deleteSavedComparison: removeSavedComparison,
    deleteRecentComparison: removeRecentComparison,
    restoreComparison,
    recentComparisonPairs,
    savedComparisonPairs,
  };

  if (usesPairCompatibility) {
    return {
      ...sharedState,
      recentComparisons: recentComparisonPairs,
      savedComparisons: savedComparisonPairs,
    };
  }

  return {
    ...sharedState,
    recentComparisons: recentComparisonLayouts,
    savedComparisons: savedComparisonLayouts,
  };
}
