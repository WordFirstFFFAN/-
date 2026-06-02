import {
  appendRecentComparison,
  readRecentComparisonLayouts,
  readSavedComparisonLayouts,
  saveComparison,
} from './comparisonStorage';
import { createComparisonKey } from '../utils/comparisonKey';

describe('comparisonStorage', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('creates different keys for the same schools in different orders', () => {
    expect(
      createComparisonKey({ schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] }),
    ).not.toBe(
      createComparisonKey({ schoolIds: ['xinghai-tech', 'qinglan-university', 'jinxiu-normal'] }),
    );
  });

  it('keeps a two-school layout distinct from a three-school layout', () => {
    expect(
      createComparisonKey({ schoolIds: ['qinglan-university', 'xinghai-tech', null] }),
    ).not.toBe(
      createComparisonKey({ schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] }),
    );
  });

  it('stores recent layouts with newest-first de-duplication', () => {
    appendRecentComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', null] });
    appendRecentComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] });
    appendRecentComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', null] });

    expect(readRecentComparisonLayouts()).toEqual([
      { schoolIds: ['qinglan-university', 'xinghai-tech', null] },
      { schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] },
    ]);
  });

  it('stores saved layouts without duplicates', () => {
    saveComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', null] });
    saveComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', null] });
    saveComparison({ schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] });

    expect(readSavedComparisonLayouts()).toEqual([
      { schoolIds: ['qinglan-university', 'xinghai-tech', 'jinxiu-normal'] },
      { schoolIds: ['qinglan-university', 'xinghai-tech', null] },
    ]);
  });
});
