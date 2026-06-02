import type { ComparisonLayout, School } from '../../../types/school';

type HistorySidebarProps = {
  schools: School[];
  recentComparisons: ComparisonLayout[];
  savedComparisons: ComparisonLayout[];
  onSave: () => void;
  onRestoreComparison: (layout: ComparisonLayout) => void;
  onDeleteSavedComparison: (layout: ComparisonLayout) => void;
  onDeleteRecentComparison: (layout: ComparisonLayout) => void;
};

function getSchoolName(schools: School[], schoolId: string) {
  return schools.find((school) => school.id === schoolId)?.name ?? schoolId;
}

function getSchoolNames(schools: School[], layout: ComparisonLayout): string[] {
  return layout.schoolIds
    .map((id, index) => {
      if (!id) return null;
      return layout.schoolNames?.[index] || getSchoolName(schools, id);
    })
    .filter((name): name is string => Boolean(name));
}

type ComparisonGroupProps = {
  title: string;
  emptyText: string;
  layouts: ComparisonLayout[];
  schools: School[];
  onRestoreComparison: (layout: ComparisonLayout) => void;
  onDeleteComparison: (layout: ComparisonLayout) => void;
};

function ComparisonGroup({
  title,
  emptyText,
  layouts,
  schools,
  onRestoreComparison,
  onDeleteComparison,
}: ComparisonGroupProps) {
  return (
    <section className="history-sidebar__group">
      <h2>{title}</h2>
      {layouts.length === 0 ? (
        <p className="history-sidebar__empty">{emptyText}</p>
      ) : (
        <ul className="history-sidebar__list">
          {layouts.map((layout) => {
            const names = getSchoolNames(schools, layout);
            return (
              <li
                className="history-sidebar__item"
                key={layout.schoolIds.map((id) => id ?? '__empty__').join('::')}
              >
                <button
                  className="history-sidebar__button"
                  type="button"
                  onClick={() => onRestoreComparison(layout)}
                >
                  {names.map((name, i) => (
                    <span key={i} className="history-sidebar__school-line">
                      {name}
                    </span>
                  ))}
                </button>
                <button
                  className="history-sidebar__delete-btn"
                  type="button"
                  aria-label="删除该对比"
                  onClick={() => onDeleteComparison(layout)}
                >
                  ×
                </button>
                <button
                  className="history-sidebar__compare-mark"
                  type="button"
                  aria-label="跳转对比"
                  onClick={() => onRestoreComparison(layout)}
                >
                  对比
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

export function HistorySidebar({
  schools,
  recentComparisons,
  savedComparisons,
  onSave,
  onRestoreComparison,
  onDeleteSavedComparison,
  onDeleteRecentComparison,
}: HistorySidebarProps) {
  return (
    <aside className="history-sidebar" aria-label="比较记录">
      <div className="history-sidebar__save">
        <button
          className="history-sidebar__save-btn"
          type="button"
          onClick={onSave}
        >
          保存当前对比
        </button>
      </div>
      <ComparisonGroup
        title="已保存"
        emptyText="还没有保存的组合"
        layouts={savedComparisons}
        schools={schools}
        onRestoreComparison={onRestoreComparison}
        onDeleteComparison={onDeleteSavedComparison}
      />
      <ComparisonGroup
        title="最近比较"
        emptyText="切换学校后会出现在这里"
        layouts={recentComparisons}
        schools={schools}
        onRestoreComparison={onRestoreComparison}
        onDeleteComparison={onDeleteRecentComparison}
      />
    </aside>
  );
}
