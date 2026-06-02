import { renderHook, act } from '@testing-library/react';
import { DEFAULT_COMPARISON_LAYOUT, sampleSchools } from '../../../data/sampleSchools';
import { useSchoolCompareState } from './useSchoolCompareState';

describe('useSchoolCompareState', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('starts in two-school mode with an empty third slot', () => {
    const { result } = renderHook(() =>
      useSchoolCompareState({
        schools: sampleSchools,
        defaultComparison: DEFAULT_COMPARISON_LAYOUT,
      }),
    );

    expect(result.current.schoolIds).toEqual(['qinglan-university', 'xinghai-tech', null]);
    expect(result.current.hasThirdSchool).toBe(false);
  });

  it('adds a third school and enters three-school mode', () => {
    const { result } = renderHook(() =>
      useSchoolCompareState({
        schools: sampleSchools,
        defaultComparison: DEFAULT_COMPARISON_LAYOUT,
      }),
    );

    act(() => {
      result.current.selectSchool(2, 'jinxiu-normal');
    });

    expect(result.current.schoolIds).toEqual(['qinglan-university', 'xinghai-tech', 'jinxiu-normal']);
    expect(result.current.hasThirdSchool).toBe(true);
  });

  it('removes the third school and returns to two-school mode', () => {
    const { result } = renderHook(() =>
      useSchoolCompareState({
        schools: sampleSchools,
        defaultComparison: DEFAULT_COMPARISON_LAYOUT,
      }),
    );

    act(() => {
      result.current.selectSchool(2, 'jinxiu-normal');
      result.current.removeThirdSchool();
    });

    expect(result.current.schoolIds).toEqual(['qinglan-university', 'xinghai-tech', null]);
    expect(result.current.hasThirdSchool).toBe(false);
  });

  it('prevents duplicate schools across all occupied slots', () => {
    const { result } = renderHook(() =>
      useSchoolCompareState({
        schools: sampleSchools,
        defaultComparison: DEFAULT_COMPARISON_LAYOUT,
      }),
    );

    act(() => {
      result.current.selectSchool(2, 'qinglan-university');
    });

    expect(result.current.schoolIds).toEqual(['qinglan-university', 'xinghai-tech', null]);
  });

  it('swaps adjacent slots in three-school mode', () => {
    const { result } = renderHook(() =>
      useSchoolCompareState({
        schools: sampleSchools,
        defaultComparison: DEFAULT_COMPARISON_LAYOUT,
      }),
    );

    act(() => {
      result.current.selectSchool(2, 'jinxiu-normal');
      result.current.swapSchools(1, 2);
    });

    expect(result.current.schoolIds).toEqual(['qinglan-university', 'jinxiu-normal', 'xinghai-tech']);
  });

  it('restores a two-school layout with an empty third slot', () => {
    const { result } = renderHook(() =>
      useSchoolCompareState({
        schools: sampleSchools,
        defaultComparison: DEFAULT_COMPARISON_LAYOUT,
      }),
    );

    act(() => {
      result.current.restoreComparison({ schoolIds: ['yuanbo-finance', 'qinglan-university', null] });
    });

    expect(result.current.schoolIds).toEqual(['yuanbo-finance', 'qinglan-university', null]);
    expect(result.current.hasThirdSchool).toBe(false);
  });

  it('saves and restores three-school layouts through local storage', () => {
    const { result } = renderHook(() =>
      useSchoolCompareState({
        schools: sampleSchools,
        defaultComparison: DEFAULT_COMPARISON_LAYOUT,
      }),
    );

    act(() => {
      result.current.selectSchool(2, 'jinxiu-normal');
      result.current.saveCurrentComparison();
      result.current.restoreComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', null] });
      result.current.restoreComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] });
    });

    expect(result.current.schoolIds).toEqual(['qinglan-university', 'xinghai-tech', 'jinxiu-normal']);
    expect(result.current.savedComparisons).toEqual([
      { schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] },
    ]);
  });
});
