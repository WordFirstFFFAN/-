import { Fragment, useEffect, useRef, useState } from 'react';
import type { School, SchoolField, SchoolSection } from '../../../types/school';
import { AddSchoolCard } from './AddSchoolCard';
import { SchoolPickerPanel } from './SchoolPickerPanel';
import { SchoolSearchInput } from './SchoolSearchInput';

type ComparisonSectionsProps = {
  majorSelector: React.ReactNode;
  schools: School[];
  schoolsBySlot: [School | null, School | null, School | null];
  schoolIds: [string | null, string | null, string | null];
  hasThirdSchool: boolean;
  onSelectSchool: (index: 0 | 1 | 2, schoolId: string) => void;
  onSwapSchools: (from: 0 | 1 | 2, to: 0 | 1 | 2) => void;
  onRemoveThirdSchool: () => void;
};

const SLOT_LABELS = ['学校 1', '学校 2', '第三所学校'] as const;

const COMPARISON_SCHEMA = [
  {
    id: 'major-basic',
    title: '专业基本信息',
    labels: ['所属二级学院', '开办时间', '是否为国家（省）级双高专业', '是否为定向军士培养专业'],
  },
  {
    id: 'admission',
    title: '招生概况',
    labels: ['招生规模', '招生趋势', '录取分数', '首培线', '生源质量'],
  },
  {
    id: 'faculty',
    title: '师资队伍\n建设',
    labels: [
      '专任教师总数',
      '高级职称人数',
      '双师型教师占比',
      '领军人才情况',
      '企业兼职教师数量',
      '教师教学能力大赛获奖情况',
      '是否拥有国家（省）级教师教学创新团队',
    ],
  },
  {
    id: 'major-construction',
    title: '专业建设成果',
    labels: [
      '专业培养目标',
      '开设课程',
      '精品课程建设情况',
      '规划教材建设情况',
      '专业教学资源库建设情况',
      '实训条件',
      '教学成果奖',
      '是否建设产业学院',
      '是否组建“两体”',
      '是否开展订单式和现代学徒制培养',
      '国际化建设情况',
    ],
  },
  {
    id: 'talent-outcome',
    title: '人才培养成果',
    labels: ['毕业生总数', '职业技能培训开展', '技能大赛获奖情况', '就业方向', '就业情况', '升学情况'],
  },
  {
    id: 'research',
    title: '科研\n与\n社会服务',
    labels: ['承接科研项目与经费', '社会服务项目', '参与标准制定', '论文发表', '专利软著'],
  },
] as const;

function getSectionMap(sections: SchoolSection[]) {
  return new Map(sections.map((section) => [section.id, section]));
}

function getFieldMap(items: SchoolField[]) {
  return new Map(items.map((item) => [item.label, item.value]));
}

const SECTION_ALIASES: Record<string, string[]> = {
  'major-basic': ['basic', 'programs'],
  'major-construction': ['teaching', 'programs'],
  'talent-outcome': ['employment', 'innovation'],
  research: ['research', 'innovation'],
};

const FIELD_ALIASES: Record<string, string[]> = {
  '招生规模': ['招生规模与趋势'],
  '招生趋势': ['招生规模与趋势'],
  '录取分数': ['分数参考'],
  '首培线': ['分数参考'],
  '专任教师总数': ['教师队伍'],
  '高级职称人数': ['教师队伍'],
  '双师型教师占比': ['教师队伍'],
  '教师教学能力大赛获奖情况': ['教学团队建设'],
  '专业培养目标': ['特色方向', '专业特色'],
  '开设课程': ['优势专业', '专业信息'],
  '精品课程建设情况': ['精品课程及规划教材'],
  '规划教材建设情况': ['精品课程及规划教材'],
  '实训条件': ['实训条件'],
  '职业技能培训开展': ['职业技能培训'],
  '技能大赛获奖情况': ['权威赛事获奖'],
  '就业方向': ['高质量就业'],
  '就业情况': ['就业核心指标'],
  '升学情况': ['升学深造'],
  '承接科研项目与经费': ['科研项目与经费'],
  '社会服务项目': ['产教融合与社会服务'],
  '参与标准制定': ['行业标准建设'],
  '论文发表': ['科研成果'],
  '专利软著': ['创新创业及知识产权', '科研成果'],
};

function getFieldValue(fieldMap: Map<string, string>, label: string) {
  const value = fieldMap.get(label);
  if (value) return value;
  for (const alias of FIELD_ALIASES[label] ?? []) {
    const aliasValue = fieldMap.get(alias);
    if (aliasValue) return aliasValue;
  }
  return undefined;
}

function getSectionFieldMaps(school: School, sectionId: string) {
  const sectionMap = getSectionMap(school.sections);
  return [sectionId, ...(SECTION_ALIASES[sectionId] ?? [])]
    .map((id) => sectionMap.get(id))
    .filter((section): section is SchoolSection => Boolean(section))
    .map((section) => getFieldMap(section.items));
}

function getSchoolFieldValue(school: School, sectionId: string, label: string) {
  for (const fieldMap of getSectionFieldMaps(school, sectionId)) {
    const value = getFieldValue(fieldMap, label);
    if (value && value.trim() !== '' && value !== '暂无信息') {
      return value;
    }
  }
  return undefined;
}

export function ComparisonSections({
  majorSelector,
  schools,
  schoolsBySlot,
  schoolIds,
  hasThirdSchool,
  onSelectSchool,
  onSwapSchools,
  onRemoveThirdSchool,
}: ComparisonSectionsProps) {
  const [openPickerSlot, setOpenPickerSlot] = useState<0 | 1 | 2 | null>(null);
  const schoolsGridRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (openPickerSlot === null) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (schoolsGridRef.current && !schoolsGridRef.current.contains(e.target as Node)) {
        setOpenPickerSlot(null);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [openPickerSlot]);

  const togglePicker = (slot: 0 | 1 | 2) =>
    setOpenPickerSlot((prev) => (prev === slot ? null : slot));

  const handlePickerSelect = (slot: 0 | 1 | 2, schoolId: string) => {
    onSelectSchool(slot, schoolId);
    setOpenPickerSlot(null);
  };

  return (
    <section className="comparison-sections" aria-label="学校对比内容">
      {majorSelector}
      <div className="comparison-sections__schools" ref={schoolsGridRef}>
        <div className="comparison-sections__school-name-heading">院校名称</div>
        {schoolsBySlot.map((school, index) =>
          school ? (
            <div className="comparison-sections__school-header" key={school.id}>
              <SchoolSearchInput
                schools={schools}
                takenIds={schoolIds.filter((_, i) => i !== index)}
                currentSchool={school}
                onSelect={(schoolId) => handlePickerSelect(index as 0 | 1 | 2, schoolId)}
              />
              <div className="comparison-sections__school-switcher">
                {index > 0 ? (
                  <button
                    type="button"
                    className="comparison-sections__swap-btn"
                    aria-label={`${school.name}左移`}
                    onClick={() => onSwapSchools(index as 0 | 1 | 2, (index - 1) as 0 | 1 | 2)}
                  >
                    ‹
                  </button>
                ) : (
                  <button
                    type="button"
                    className="comparison-sections__swap-btn comparison-sections__swap-btn--disabled"
                    disabled
                    aria-hidden="true"
                    tabIndex={-1}
                  >
                    ‹
                  </button>
                )}
                <button
                  type="button"
                  className="comparison-sections__school-change"
                  aria-label={`切换${SLOT_LABELS[index]}`}
                  aria-expanded={openPickerSlot === index}
                  onClick={() => togglePicker(index as 0 | 1 | 2)}
                >
                  <span className="comparison-sections__school-change-label">换校</span>
                  <span className="comparison-sections__school-change-chevron" aria-hidden="true">
                    {openPickerSlot === index ? '˄' : '˅'}
                  </span>
                </button>
                {index === 2 ? (
                  <button
                    type="button"
                    className="comparison-sections__swap-btn comparison-sections__swap-btn--remove"
                    aria-label="移除第三所学校"
                    onClick={onRemoveThirdSchool}
                  >
                    ×
                  </button>
                ) : index < (hasThirdSchool ? 2 : 1) && schoolsBySlot[index + 1] ? (
                  <button
                    type="button"
                    className="comparison-sections__swap-btn"
                    aria-label={`${school.name}右移`}
                    onClick={() => onSwapSchools(index as 0 | 1 | 2, (index + 1) as 0 | 1 | 2)}
                  >
                    ›
                  </button>
                ) : (
                  <button
                    type="button"
                    className="comparison-sections__swap-btn comparison-sections__swap-btn--disabled"
                    disabled
                    aria-hidden="true"
                    tabIndex={-1}
                  >
                    ›
                  </button>
                )}
              </div>
              {openPickerSlot === index && (
                <SchoolPickerPanel
                  schools={schools}
                  takenIds={schoolIds.filter((_, i) => i !== index)}
                  onSelect={(schoolId) => handlePickerSelect(index as 0 | 1 | 2, schoolId)}
                />
              )}
            </div>
          ) : (
            <div className="comparison-sections__school-header comparison-sections__school-header--add" key={`placeholder-${index}`}>
              <AddSchoolCard
                schools={schools}
                takenIds={schoolIds.filter((_, i) => i !== index)}
                onSelect={(schoolId) => handlePickerSelect(index as 0 | 1 | 2, schoolId)}
              />
            </div>
          ),
        )}
      </div>

      {COMPARISON_SCHEMA.map((schemaSec) => {
        const visibleLabels = schemaSec.labels;
        return (
          <article className="comparison-sections__group" key={schemaSec.id}>
            <div
              className="comparison-sections__category"
              style={{ gridRow: `1 / span ${visibleLabels.length}` }}
            >
              {schemaSec.title}
            </div>
            {visibleLabels.map((label) => (
              <Fragment key={label}>
                <strong className="comparison-sections__label">{label}</strong>
                {schoolsBySlot.map((school, slotIndex) => {
                  const isLast = slotIndex === 2;
                  if (!school) {
                    return (
                      <span
                        className={`comparison-sections__value${isLast ? ' comparison-sections__value--last' : ''}`}
                        key={`${schemaSec.id}-${label}-empty-${slotIndex}`}
                      />
                    );
                  }
                  const value = getSchoolFieldValue(school, schemaSec.id, label) ?? '暂无信息';
                  const parts = value.split(/[；;]/).map((p) => p.trim()).filter(Boolean);
                  return (
                    <span
                      className={`comparison-sections__value${isLast ? ' comparison-sections__value--last' : ''}`}
                      key={`${schemaSec.id}-${label}-${school.id}-${slotIndex}`}
                    >
                      {parts.length > 1
                        ? parts.map((part, i) => <span key={i} style={{ display: 'block' }}>{part}</span>)
                        : value}
                    </span>
                  );
                })}
              </Fragment>
            ))}
          </article>
        );
      })}
    </section>
  );
}
