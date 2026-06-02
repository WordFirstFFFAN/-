import { useMemo, useState } from 'react';
import type { School } from '../../../types/school';

type SchoolPickerPanelProps = {
  schools: School[];
  takenIds: (string | null)[];
  onSelect: (schoolId: string) => void;
  inline?: boolean;
};

type RegionHierarchy = Map<string, Map<string, School[]>>;

const PROVINCE_INITIAL: Record<string, string> = {
  '安徽': 'A', '澳门': 'A',
  '北京': 'B',
  '重庆': 'C',
  '福建': 'F',
  '甘肃': 'G', '广东': 'G', '广西': 'G', '贵州': 'G',
  '海南': 'H', '河北': 'H', '河南': 'H', '黑龙江': 'H', '湖北': 'H', '湖南': 'H',
  '吉林': 'J', '江苏': 'J', '江西': 'J',
  '辽宁': 'L',
  '内蒙古': 'N', '宁夏': 'N',
  '青海': 'Q',
  '山东': 'S', '山西': 'S', '陕西': 'S', '上海': 'S', '四川': 'S',
  '天津': 'T', '台湾': 'T',
  '西藏': 'X', '新疆': 'X', '香港': 'X',
  '云南': 'Y',
  '浙江': 'Z',
};

function normalizeProvinceName(province: string): string {
  return province
    .replace(/特别行政区$/, '')
    .replace(/壮族自治区$/, '')
    .replace(/回族自治区$/, '')
    .replace(/维吾尔自治区$/, '')
    .replace(/自治区$/, '')
    .replace(/生产建设兵团$/, '')
    .replace(/[省市]$/, '');
}

function getProvinceInitial(province: string): string {
  return PROVINCE_INITIAL[normalizeProvinceName(province)] ?? '#';
}

function getField(school: School, sectionId: string, label: string): string {
  return (
    school.sections
      .find((s) => s.id === sectionId)
      ?.items.find((item) => item.label === label)?.value ?? ''
  );
}

function buildHierarchy(schools: School[]): RegionHierarchy {
  const hierarchy: RegionHierarchy = new Map();
  for (const school of schools) {
    const region = getField(school, 'basic', '地区');
    const parts = region.split(' · ');
    const province = parts[0];
    const city = parts.length >= 2 ? parts[1] : province;
    if (!hierarchy.has(province)) hierarchy.set(province, new Map());
    const cityMap = hierarchy.get(province)!;
    if (!cityMap.has(city)) cityMap.set(city, []);
    cityMap.get(city)!.push(school);
  }
  return hierarchy;
}

export function SchoolPickerPanel({ schools, takenIds, onSelect, inline = false }: SchoolPickerPanelProps) {
  const cls = inline ? 'school-picker school-picker--inline' : 'school-picker';
  const [selectedProvince, setSelectedProvince] = useState<string | null>(null);
  const [selectedCity, setSelectedCity] = useState<string | null>(null);
  const [letterFilter, setLetterFilter] = useState<string | null>(null);

  const availableSchools = useMemo(
    () => schools.filter((s) => !takenIds.includes(s.id)),
    [schools, takenIds],
  );
  const hierarchy = useMemo(() => buildHierarchy(availableSchools), [availableSchools]);

  const goToProvinces = () => {
    setSelectedProvince(null);
    setSelectedCity(null);
  };

  const goToProvince = (province: string) => {
    const cityMap = hierarchy.get(province)!;
    const cities = [...cityMap.keys()];
    // Direct municipalities: city name equals province name — skip city level
    if (cities.length === 1 && cities[0] === province) {
      setSelectedProvince(province);
      setSelectedCity(province);
    } else {
      setSelectedProvince(province);
      setSelectedCity(null);
    }
  };

  // Level 3: schools in selected city
  if (selectedProvince !== null && selectedCity !== null) {
    const schoolsInCity = hierarchy.get(selectedProvince)?.get(selectedCity) ?? [];
    const isMunicipality = selectedCity === selectedProvince;

    return (
      <div className={cls}>
        <div className="school-picker__breadcrumb">
          <button type="button" className="school-picker__breadcrumb-item" onClick={goToProvinces}>
            省份
          </button>
          <span className="school-picker__breadcrumb-sep">›</span>
          {isMunicipality ? (
            <span className="school-picker__breadcrumb-current">{selectedProvince}</span>
          ) : (
            <>
              <button
                type="button"
                className="school-picker__breadcrumb-item"
                onClick={() => setSelectedCity(null)}
              >
                {selectedProvince}
              </button>
              <span className="school-picker__breadcrumb-sep">›</span>
              <span className="school-picker__breadcrumb-current">{selectedCity}</span>
            </>
          )}
        </div>
        <ul className="school-picker__list" role="listbox">
          {schoolsInCity.map((school) => {
            const type = getField(school, 'basic', '学校性质').split(' · ')[0];
            return (
              <li key={school.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={false}
                  className="school-picker__option"
                  onClick={() => onSelect(school.id)}
                >
                  <span className="school-picker__option-name">{school.name}</span>
                  {type && <span className="school-picker__option-meta">{type}</span>}
                </button>
              </li>
            );
          })}
          {schoolsInCity.length === 0 && (
            <li className="school-picker__empty">该城市暂无院校</li>
          )}
        </ul>
      </div>
    );
  }

  // Level 2: cities in selected province
  if (selectedProvince !== null) {
    const cityMap = hierarchy.get(selectedProvince) ?? new Map<string, School[]>();
    const cities = [...cityMap.keys()].sort((a, b) => a.localeCompare(b, 'zh'));

    return (
      <div className={cls}>
        <div className="school-picker__breadcrumb">
          <button type="button" className="school-picker__breadcrumb-item" onClick={goToProvinces}>
            省份
          </button>
          <span className="school-picker__breadcrumb-sep">›</span>
          <span className="school-picker__breadcrumb-current">{selectedProvince}</span>
        </div>
        <ul className="school-picker__list" role="listbox">
          {cities.map((city) => {
            const count = (cityMap.get(city) ?? []).length;
            return (
              <li key={city}>
                <button
                  type="button"
                  className="school-picker__option"
                  onClick={() => setSelectedCity(city)}
                >
                  <span className="school-picker__option-name">{city}</span>
                  <span className="school-picker__option-meta">{count} 所</span>
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    );
  }

  // Level 1: province list with vertical letter quick-select
  const provinces = [...hierarchy.keys()].sort((a, b) => a.localeCompare(b, 'zh'));
  const availableInitials = new Set(provinces.map(getProvinceInitial));
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('').filter((letter) => availableInitials.has(letter));
  const filteredProvinces = letterFilter
    ? provinces.filter((p) => getProvinceInitial(p) === letterFilter)
    : provinces;

  return (
    <div className="school-picker">
      <div className="school-picker__section-label">选择省份</div>
      <div className="school-picker__province-layout">
        <div className="school-picker__letter-col">
          {letters.map((letter) => {
            const active = letterFilter === letter;
            return (
              <button
                key={letter}
                type="button"
                className={[
                  'school-picker__letter-btn',
                  active && 'school-picker__letter-btn--active',
                ].filter(Boolean).join(' ')}
                onClick={() => setLetterFilter(active ? null : letter)}
              >
                {letter}
              </button>
            );
          })}
        </div>
        <ul className="school-picker__list" role="listbox">
          {filteredProvinces.map((province) => {
            const cityMap = hierarchy.get(province)!;
            const total = [...cityMap.values()].reduce((sum, arr) => sum + arr.length, 0);
            return (
              <li key={province}>
                <button
                  type="button"
                  className="school-picker__option"
                  onClick={() => goToProvince(province)}
                >
                  <span className="school-picker__option-name">{province}</span>
                  <span className="school-picker__option-meta">{total} 所</span>
                </button>
              </li>
            );
          })}
          {filteredProvinces.length === 0 && (
            <li className="school-picker__empty">该字母暂无省份</li>
          )}
        </ul>
      </div>
    </div>
  );
}
