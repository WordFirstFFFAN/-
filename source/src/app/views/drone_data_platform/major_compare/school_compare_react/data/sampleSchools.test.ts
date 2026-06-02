import { DEFAULT_COMPARISON_LAYOUT, sampleSchools } from './sampleSchools';

describe('sampleSchools', () => {
  it('provides at least four sample schools', () => {
    expect(sampleSchools.length).toBeGreaterThanOrEqual(4);
  });

  it('provides a default progressive layout with two schools and an empty third slot', () => {
    expect(DEFAULT_COMPARISON_LAYOUT.schoolIds).toEqual([
      'qinglan-university',
      'xinghai-tech',
      null,
    ]);
  });

  it('uses distinct real schools in the occupied default slots', () => {
    const occupiedIds = DEFAULT_COMPARISON_LAYOUT.schoolIds.filter(
      (schoolId): schoolId is string => schoolId !== null,
    );

    expect(new Set(occupiedIds).size).toBe(occupiedIds.length);
    expect(occupiedIds.every((schoolId) => sampleSchools.some((school) => school.id === schoolId))).toBe(true);
  });

  it('keeps the legacy default comparison export aligned for existing callers', async () => {
    const { DEFAULT_COMPARISON } = await import('./sampleSchools');

    expect(DEFAULT_COMPARISON).toEqual({
      leftSchoolId: 'qinglan-university',
      rightSchoolId: 'xinghai-tech',
    });
  });
});
