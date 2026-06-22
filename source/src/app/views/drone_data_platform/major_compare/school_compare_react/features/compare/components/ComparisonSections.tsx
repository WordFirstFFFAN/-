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

function splitEmploymentItems(content: string) {
  return content
    .replace(/[。]+/g, '\n')
    .split(/[\n；;]+/)
    .flatMap((line) => {
      const trimmed = line.trim();
      if (!trimmed) return [];
      return trimmed
        .split(/[、，,]+/)
        .map((item) => item.trim())
        .filter(Boolean);
    });
}

// 通用就业方向分组标题识别（词库来自数据库 ylt_claw_school_major.employment_direction 真实写法统计）：
// 1) 岗位/方向类：就业岗位 / 工作岗位 / 就业方向 / 未来发展岗位 / 岗位群 / 发展岗位 / 岗位工种 / 岗位包括 / 职业类别
//    （含「装配技术方向就业岗位：」「典型岗位工种：」「主要职业类别：」「主要岗位包括：」等）
// 2) 领域/去向类：领域就业 / 就业去向 / 主要去向（「毕业生可在以下领域就业：」等）
// 3) 单位/企业类：就业单位 / 用人单位 / 合作企业 / 实习单位（公司名独立成组，不混进岗位）
// 通用模式：以上述词收尾、长度较短的短语 + 冒号。无标题的混杂段则不拆（见下）。
const EMPLOYMENT_HEADING_PATTERN =
  /([^。；;:：\n]{0,18}?(?:就业岗位|工作岗位|就业方向|未来发展岗位|岗位群|岗位（群）|岗位\(群\)|发展岗位|岗位工种|岗位包括|职业类别|职业类型|领域就业|就业领域|就业去向|主要去向|就业单位|用人单位|合作企业|实习单位|实习就业|岗位类别))[:：]/g;

// 无显式冒号标题时，按一行内容的特征推断分组语义标题。
function inferLineTitle(line: string): string {
  // 引导/方向行：以「面向」开头，或以「等岗位群/等领域/等方向」结尾
  if (/^面向|等岗位群|等岗位（群）|等岗位\(群\)|等领域|等方向/.test(line)) {
    return '就业方向';
  }
  const items = splitEmploymentItems(line);
  if (items.length === 0) return '工作岗位';
  // 企业/单位行：含企业标识，且基本不含岗位词
  const companyHits = items.filter((i) =>
    /(有限公司|股份|集团|研究院|事务所|传播|文化|航空|科技|发展)$|公司|研究院|集团/.test(i),
  ).length;
  const jobHits = items.filter((i) => /工程师|技术员|分析师|师$|岗位|飞手|教员|员$|经理|负责人/.test(i)).length;
  if (companyHits >= Math.max(1, Math.ceil(items.length * 0.5)) && jobHits < companyHits) {
    return '就业单位';
  }
  // 技术研发类：工程师/技术员/分析师/设计师占多数
  const engHits = items.filter((i) => /工程师|技术员|分析师|设计师|架构师/.test(i)).length;
  if (engHits >= Math.max(2, Math.ceil(items.length * 0.4))) {
    return '技术研发岗位';
  }
  // 操作/作业类：飞手/教员/调试/航拍/航测/操控/装配/维修/驾驶等
  const opHits = items.filter((i) => /飞手|教员|调试|航拍|航测|操控|作业|装配|维修|驾驶|巡检|植保/.test(i)).length;
  if (opHits >= Math.max(2, Math.ceil(items.length * 0.4))) {
    return '操作与作业岗位';
  }
  return '工作岗位';
}

// 无冒号标题、但有换行分段的混杂文字：按行分组，每行推断语义标题后再拆条。
function getEmploymentBlocksByLine(value: string) {
  const lines = value
    .split(/[\n。]+/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length <= 1) {
    // 连换行都没有的纯长串：无法判断层级，不拆。
    return null;
  }
  const usedTitles = new Map<string, number>();
  const blocks = lines
    .map((line) => {
      const items = splitEmploymentItems(line);
      if (items.length === 0) return null;
      let title = inferLineTitle(line);
      // 同名标题去重（出现第二次的「工作岗位」标为「工作岗位（续）」），避免 key 冲突。
      const count = usedTitles.get(title) ?? 0;
      usedTitles.set(title, count + 1);
      if (count > 0) title = `${title}（续${count}）`;
      return { title, items };
    })
    .filter((b): b is { title: string; items: string[] } => b !== null && b.items.length > 0);
  return blocks.length > 0 ? blocks : null;
}

function getEmploymentBlocks(value: string) {
  const normalized = value
    .replace(/就业方向为/g, '就业方向：')
    .replace(/工作岗位主要有[:：]/g, '\n工作岗位：\n')
    .replace(/未来工作发展岗位主要有[:：]/g, '\n未来发展岗位：\n');
  const matches = [...normalized.matchAll(EMPLOYMENT_HEADING_PATTERN)];

  // 无显式冒号标题：若文字有换行分段，按行+特征推标题分组；纯单行长串则不拆（返回 null）。
  if (matches.length === 0) {
    return getEmploymentBlocksByLine(value);
  }

  const blocks: { title: string; items: string[] }[] = [];

  // 第一个标题前若有引导文字（如「面向无人机装配调试……等岗位群」），作为「就业方向」首块。
  const firstStart = matches[0].index ?? 0;
  if (firstStart > 0) {
    const leadItems = splitEmploymentItems(normalized.slice(0, firstStart));
    if (leadItems.length > 0) {
      blocks.push({ title: '就业方向', items: leadItems });
    }
  }

  matches.forEach((match, index) => {
    const start = (match.index ?? 0) + match[0].length;
    const end = matches[index + 1]?.index ?? normalized.length;
    const items = splitEmploymentItems(normalized.slice(start, end));
    if (items.length > 0) {
      blocks.push({ title: match[1].trim(), items });
    }
  });

  return blocks.filter((block) => block.items.length > 0);
}

function renderValue(label: string, value: string) {
  if (label === '就业方向') {
    const blocks = getEmploymentBlocks(value);
    if (blocks && blocks.length > 0) {
      return (
        <span className="comparison-sections__structured-value">
          {blocks.map((block) => (
            <span className="comparison-sections__structured-block" key={block.title}>
              <span className="comparison-sections__structured-heading">{block.title}</span>
              {block.items.map((item, index) => (
                <span className="comparison-sections__structured-item" key={`${block.title}-${index}`}>
                  {item}
                </span>
              ))}
            </span>
          ))}
        </span>
      );
    }
  }

  const parts = value.split(/[；;]/).map((p) => p.trim()).filter(Boolean);
  return parts.length > 1
    ? parts.map((part, i) => <span key={i} className="comparison-sections__value-line">{part}</span>)
    : value;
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
                  return (
                    <span
                      className={`comparison-sections__value${isLast ? ' comparison-sections__value--last' : ''}`}
                      key={`${schemaSec.id}-${label}-${school.id}-${slotIndex}`}
                    >
                      {renderValue(label, value)}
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
