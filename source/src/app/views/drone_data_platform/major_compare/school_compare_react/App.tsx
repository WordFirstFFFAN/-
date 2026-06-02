import { useEffect, useMemo, useRef, useState } from 'react';
import { clawMajorSelect, type ClawMajorSelectRow } from '@/app/api/claw/major';
import {
  clawSchoolCompare,
  clawSchoolDistribution,
  type ClawSchoolManageRow,
  type ClawSchoolRow,
} from '@/app/api/claw/school';
import { ComparisonSections } from './features/compare/components/ComparisonSections';
import { HistorySidebar } from './features/compare/components/HistorySidebar';
import { MaterialsSection } from './features/compare/components/MaterialsSection';
import { useSchoolCompareState } from './features/compare/hooks/useSchoolCompareState';
import type { ComparisonLayout, School } from './types/school';

function buildDefaultComparison(): ComparisonLayout {
  return { schoolIds: [null, null, null] };
}

function filterLayoutsBySchools(layouts: ComparisonLayout[], schools: School[]) {
  const ids = new Set(schools.map((school) => school.id));
  return layouts.filter((layout) => {
    const selectedIds = layout.schoolIds.filter((schoolId): schoolId is string => schoolId !== null);
    return selectedIds.length >= 2 && selectedIds.every((schoolId) => ids.has(schoolId));
  });
}

function cleanValue(value: unknown) {
  return String(value ?? '')
    .replace(/\s*(?:source\s*=\s*|来源|源)?【来源:[^】]*】/gi, '')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

function field(label: string, value: unknown) {
  return { label, value: cleanValue(value) || '暂无信息' };
}

function mapSchoolRow(row: ClawSchoolRow): School {
  const region = [row.province, row.city].filter(Boolean).join(' · ');
  return {
    id: String(row.id),
    name: row.title,
    sections: [
      {
        id: 'major-basic',
        title: '专业基本信息',
        items: [
          field('学校代码', row.code),
          field('所属二级学院', ''),
          field('开办时间', ''),
          field('是否为国家（省）级双高专业', ''),
          field('是否为定向军士培养专业', ''),
        ],
      },
      {
        id: 'basic',
        title: '基本信息',
        items: [
          field('地区', region),
          field('具体地址', [row.province, row.city, row.county].filter(Boolean).join('')),
        ],
      },
    ],
    materials: [],
  };
}

function mapCompareRow(row: ClawSchoolManageRow): School {
  const region = [row.province, row.city].filter(Boolean).join(' · ');
  const majorText = (row.major_info || [])
    .map((item) => [item.major_name, item.major_code, item.major_category].filter(Boolean).join(' / '))
    .join('；');

  return {
    id: String(row.id),
    name: row.title,
    sections: [
      {
        id: 'major-basic',
        title: '专业基本信息',
        items: [
          field('学校代码', row.code),
          field('所属二级学院', row.college),
          field('开办时间', row.establish_date),
          field('是否为国家（省）级双高专业', row.is_double_high),
          field('是否为定向军士培养专业', row.is_military_oriented),
          field('专业信息', majorText),
        ],
      },
      {
        id: 'basic',
        title: '基本信息',
        items: [
          field('地区', region),
          field('具体地址', [row.province, row.city, row.county].filter(Boolean).join('')),
          field('专业信息', majorText),
        ],
      },
      {
        id: 'admission',
        title: '招生概况',
        items: [
          field('招生规模', row.enrollment_scale),
          field('招生趋势', row.enrollment_trend),
          field('录取分数', row.admission_score),
          field('首培线', row.provincial_control_line),
          field('生源质量', row.student_quality),
        ],
      },
      {
        id: 'faculty',
        title: '师资队伍建设',
        items: [
          field('专任教师总数', row.full_time_teachers),
          field('高级职称人数', row.senior_title_count),
          field('双师型教师占比', row.double_qualified_ratio),
          field('领军人才情况', row.leading_talent),
          field('企业兼职教师数量', row.enterprise_part_time_count),
          field('教师教学能力大赛获奖情况', row.teaching_competition_awards),
          field('是否拥有国家（省）级教师教学创新团队', row.has_teaching_innovation_team),
        ],
      },
      {
        id: 'major-construction',
        title: '专业建设成果',
        items: [
          field('专业培养目标', row.training_objective),
          field('开设课程', row.courses),
          field('精品课程建设情况', row.premium_courses),
          field('规划教材建设情况', row.planning_textbooks),
          field('专业教学资源库建设情况', row.resource_database),
          field('实训条件', row.training_conditions),
          field('教学成果奖', row.teaching_achievement_awards),
          field('是否建设产业学院', row.has_industry_college),
          field('是否组建“两体”', row.has_two_integration),
          field('是否开展订单式和现代学徒制培养', row.has_apprenticeship),
          field('国际化建设情况', row.internationalization),
        ],
      },
      {
        id: 'talent-outcome',
        title: '人才培养成果',
        items: [
          field('毕业生总数', row.total_graduates),
          field('职业技能培训开展', row.vocational_training),
          field('技能大赛获奖情况', row.skill_competition_awards),
          field('就业方向', row.employment_direction),
          field('就业情况', row.employment_status),
          field('升学情况', row.further_education),
        ],
      },
      {
        id: 'research',
        title: '科研与社会服务',
        items: [
          field('承接科研项目与经费', row.research_projects),
          field('社会服务项目', row.social_service),
          field('参与标准制定', row.standard_setting),
          field('论文发表', row.paper_count),
          field('专利软著', row.patent_count),
        ],
      },
    ],
    materials: [],
  };
}

function mergeComparedSchools(baseSchools: School[], detailRows: ClawSchoolManageRow[]) {
  const detailMap = new Map(detailRows.map((row) => [String(row.id), mapCompareRow(row)]));
  return baseSchools.map((school) => detailMap.get(school.id) ?? school);
}

function MajorSelectControl({
  groups,
  selectedMajorId,
  selectedMajorTitle,
  onChange,
}: {
  groups: Array<{ level: string; options: ClawMajorSelectRow[] }>;
  selectedMajorId: number;
  selectedMajorTitle: string;
  onChange: (majorId: number) => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const groupRefs = useRef<Record<string, HTMLLIElement | null>>({});

  useEffect(() => {
    if (!isOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isOpen]);

  const handleSelect = (majorId: number) => {
    onChange(majorId);
    setIsOpen(false);
  };

  const jumpToGroup = (level: string) => {
    const menu = menuRef.current;
    const groupNode = groupRefs.current[level];
    if (!menu || !groupNode) return;
    menu.scrollTo({
      top: Math.max(0, groupNode.offsetTop - 42),
      behavior: 'smooth',
    });
  };

  return (
    <div className="major-selector-bar__major-cell" ref={containerRef}>
      <button
        type="button"
        className="major-selector-bar__major-button"
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        onClick={() => setIsOpen((open) => !open)}
      >
        <span>{selectedMajorTitle || '请选择专业'}</span>
        <span className="major-selector-bar__chevron" aria-hidden="true">⌄</span>
      </button>
      {isOpen && (
        <div className="major-selector-bar__menu" role="listbox" ref={menuRef}>
          <div className="major-selector-bar__menu-jump" aria-label="按学校类型跳转">
            {groups.map((group) => (
              <button
                type="button"
                className="major-selector-bar__menu-jump-btn"
                key={group.level}
                onClick={() => jumpToGroup(group.level)}
              >
                {group.level}
              </button>
            ))}
          </div>
          <ul className="major-selector-bar__menu-list">
            {groups.map((group) => (
              <li
                className="major-selector-bar__menu-group"
                key={group.level}
                ref={(node) => {
                  groupRefs.current[group.level] = node;
                }}
              >
                <div className="major-selector-bar__menu-heading">{group.level}</div>
                <ul className="major-selector-bar__menu-group-list">
                  {group.options.map((option) => (
                    <li key={option.id}>
                      <button
                        type="button"
                        role="option"
                        aria-selected={option.id === selectedMajorId}
                        className={[
                          'major-selector-bar__menu-option',
                          option.id === selectedMajorId && 'major-selector-bar__menu-option--active',
                        ].filter(Boolean).join(' ')}
                        onClick={() => handleSelect(option.id)}
                      >
                        {option.title}
                      </button>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function SchoolCompareWorkspace({
  schools,
  majorSelector,
  majorId,
  majorTitle,
  pendingRestore,
  onRequestMajorRestore,
  onPendingRestoreApplied,
}: {
  schools: School[];
  majorSelector: React.ReactNode;
  majorId: number;
  majorTitle?: string;
  pendingRestore: ComparisonLayout | null;
  onRequestMajorRestore: (layout: ComparisonLayout) => void;
  onPendingRestoreApplied: () => void;
}) {
  const defaultComparison = useMemo(() => buildDefaultComparison(), []);
  const state = useSchoolCompareState({
    schools,
    defaultComparison,
    majorId: majorId || undefined,
    majorTitle,
  });
  const selectedIds = useMemo(
    () => state.schoolIds.filter((id): id is string => Boolean(id)),
    [state.schoolIds],
  );
  const [detailRows, setDetailRows] = useState<ClawSchoolManageRow[]>([]);
  const [detailError, setDetailError] = useState('');

  useEffect(() => {
    let disposed = false;
    setDetailError('');
    if (majorId <= 0 || selectedIds.length === 0) {
      setDetailRows([]);
      return () => {
        disposed = true;
      };
    }
    clawSchoolCompare(selectedIds.map((id) => Number(id)).filter((id) => id > 0), undefined, majorId)
      .then((res) => {
        if (!disposed) setDetailRows(res.data);
      })
      .catch((error) => {
        if (!disposed) {
          setDetailRows([]);
          setDetailError(error instanceof Error ? error.message : '院校详情加载失败');
        }
      });
    return () => {
      disposed = true;
    };
  }, [majorId, selectedIds.join(',')]);

  const leftSchoolId = state.schoolIds[0];
  const rightSchoolId = state.schoolIds[1];
  const thirdSchoolId = state.schoolIds[2];
  const leftSchool = leftSchoolId ? schools.find((s) => s.id === leftSchoolId) ?? null : null;
  const rightSchool = rightSchoolId ? schools.find((s) => s.id === rightSchoolId) ?? null : null;
  const thirdSchool = thirdSchoolId
    ? schools.find((s) => s.id === thirdSchoolId) ?? null
    : null;
  const schoolsBySlot: [School | null, School | null, School | null] = [leftSchool, rightSchool, thirdSchool];
  const hydratedSchools = mergeComparedSchools(schools, detailRows);
  const hydratedById = new Map(hydratedSchools.map((school) => [school.id, school]));
  const hydratedSchoolsBySlot: [School | null, School | null, School | null] = [
    leftSchool ? hydratedById.get(leftSchool.id) ?? leftSchool : null,
    rightSchool ? hydratedById.get(rightSchool.id) ?? rightSchool : null,
    thirdSchool ? hydratedById.get(thirdSchool.id) ?? thirdSchool : null,
  ];
  const recentComparisons = filterLayoutsBySchools(state.recentComparisons, schools);
  const savedComparisons = state.savedComparisons.filter((layout) =>
    layout.schoolIds.filter((schoolId) => schoolId !== null).length >= 2
  );

  useEffect(() => {
    if (!pendingRestore || pendingRestore.majorId !== majorId || schools.length === 0) {
      return;
    }
    state.restoreComparison(pendingRestore);
    onPendingRestoreApplied();
  }, [majorId, onPendingRestoreApplied, pendingRestore, schools.length, state]);

  const handleRestoreComparison = (layout: ComparisonLayout) => {
    if (layout.majorId && layout.majorId !== majorId) {
      onRequestMajorRestore(layout);
      return;
    }
    state.restoreComparison(layout);
  };

  return (
    <div className="app-layout">
      <HistorySidebar
        schools={schools}
        recentComparisons={recentComparisons}
        savedComparisons={savedComparisons}
        onSave={state.saveCurrentComparison}
        onRestoreComparison={handleRestoreComparison}
        onDeleteSavedComparison={state.deleteSavedComparison}
        onDeleteRecentComparison={state.deleteRecentComparison}
      />

      <div
        className="app-main-panel"
        style={!state.hasThirdSchool ? { '--third-col': '0.5fr' } as React.CSSProperties : undefined}
      >
        {detailError && <div className="major-load-error">院校详情加载失败：{detailError}</div>}
        <ComparisonSections
          majorSelector={majorSelector}
          schools={hydratedSchools}
          schoolsBySlot={hydratedSchoolsBySlot}
          schoolIds={state.schoolIds}
          hasThirdSchool={state.hasThirdSchool}
          onSelectSchool={state.selectSchool}
          onSwapSchools={state.swapSchools}
          onRemoveThirdSchool={state.removeThirdSchool}
        />
        <MaterialsSection
          schoolsBySlot={hydratedSchoolsBySlot}
          hasThirdSchool={state.hasThirdSchool}
        />
      </div>
    </div>
  );
}

export default function App() {
  const [majorOptions, setMajorOptions] = useState<ClawMajorSelectRow[]>([]);
  const [selectedMajorId, setSelectedMajorId] = useState(0);
  const [pendingRestore, setPendingRestore] = useState<ComparisonLayout | null>(null);
  const [schoolsForMajor, setSchoolsForMajor] = useState<School[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const selectedMajor = majorOptions.find((major) => major.id === selectedMajorId);
  const groupedMajorOptions = useMemo(() => {
    const preferredOrder = ['本科', '职本', '高职', '中职'];
    const levelSet = new Set(majorOptions.map((major) => major.grade || '其他'));
    const orderedLevels = [
      ...preferredOrder.filter((level) => levelSet.has(level)),
      ...[...levelSet].filter((level) => !preferredOrder.includes(level)).sort((a, b) => a.localeCompare(b, 'zh')),
    ];
    return orderedLevels
      .map((level) => ({
        level,
        options: majorOptions.filter((major) => (major.grade || '其他') === level),
      }))
      .filter((group) => group.options.length > 0);
  }, [majorOptions]);

  useEffect(() => {
    let disposed = false;
    setLoading(true);
    setError('');
    clawMajorSelect({ limit: 500 })
      .then((res) => {
        if (disposed) return;
        setMajorOptions(res.data);
      })
      .catch((requestError) => {
        if (!disposed) setError(requestError instanceof Error ? requestError.message : '专业列表加载失败');
      })
      .finally(() => {
        if (!disposed) setLoading(false);
      });
    return () => {
      disposed = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedMajorId) {
      setSchoolsForMajor([]);
      return;
    }
    let disposed = false;
    setError('');
    setSchoolsForMajor([]);
    clawSchoolDistribution({ major_id: selectedMajorId, limit: 10000 })
      .then((res) => {
        if (!disposed) setSchoolsForMajor(res.data.list.map(mapSchoolRow));
      })
      .catch((requestError) => {
        if (!disposed) {
          setSchoolsForMajor([]);
          setError(requestError instanceof Error ? requestError.message : '院校列表加载失败');
        }
      });
    return () => {
      disposed = true;
    };
  }, [selectedMajorId]);

  const handleRequestMajorRestore = (layout: ComparisonLayout) => {
    if (!layout.majorId) return;
    setPendingRestore(layout);
    setSelectedMajorId(layout.majorId);
  };

  return (
    <main className="app-shell">
      <header className="app-header">
        <h1>专业数据全景分析</h1>
      </header>

      {loading ? (
        <div className="major-empty-state">正在加载院校专业数据...</div>
      ) : error ? (
        <div className="major-empty-state">数据加载失败：{error}</div>
      ) : !selectedMajorId || schoolsForMajor.length >= 2 ? (
        <SchoolCompareWorkspace
          key={selectedMajorId || 'empty-major'}
          schools={schoolsForMajor}
          majorId={selectedMajorId}
          majorTitle={selectedMajor?.title}
          pendingRestore={pendingRestore}
          onRequestMajorRestore={handleRequestMajorRestore}
          onPendingRestoreApplied={() => setPendingRestore(null)}
          majorSelector={(
            <section className="major-selector-bar" aria-label="学校层级与专业选择">
              <div className="major-selector-bar__label-cell">专业选择</div>
              <MajorSelectControl
                groups={groupedMajorOptions}
                selectedMajorId={selectedMajorId}
                selectedMajorTitle={selectedMajor?.title || ''}
                onChange={setSelectedMajorId}
              />
            </section>
          )}
        />
      ) : (
        <div className="major-empty-state">当前专业可比较院校不足 2 所，请切换专业。</div>
      )}
    </main>
  );
}
