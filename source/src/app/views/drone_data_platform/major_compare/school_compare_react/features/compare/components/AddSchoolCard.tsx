import { useEffect, useRef, useState } from 'react';
import type { School } from '../../../types/school';
import { SchoolPickerPanel } from './SchoolPickerPanel';

type AddSchoolCardProps = {
  schools: School[];
  takenIds: (string | null)[];
  onSelect: (schoolId: string) => void;
};

export function AddSchoolCard({ schools, takenIds, onSelect }: AddSchoolCardProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
        setQuery('');
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isOpen]);

  const handleSelect = (schoolId: string) => {
    onSelect(schoolId);
    setIsOpen(false);
    setQuery('');
  };

  const available = schools.filter((s) => !takenIds.includes(s.id));

  if (available.length === 0) {
    return (
      <button
        type="button"
        className="comparison-sections__add-btn comparison-sections__add-btn--disabled"
        disabled
      >
        <span className="comparison-sections__add-btn-text">请先选择专业</span>
      </button>
    );
  }

  if (!isOpen) {
    return (
      <button
        type="button"
        className="comparison-sections__add-btn"
        onClick={() => setIsOpen(true)}
      >
        <span className="comparison-sections__add-btn-text">
          {available.length === 0 ? '请先选择专业' : '暂无院校'}
        </span>
        {available.length > 0 && <span className="comparison-sections__add-btn-plus" aria-hidden="true">+</span>}
      </button>
    );
  }

  const results = query.trim()
    ? available.filter((s) => s.name.toLowerCase().includes(query.toLowerCase()))
    : [];

  return (
    <div ref={containerRef} className="add-school-card">
      <div className="add-school-card__search-section">
        <input
          className="add-school-card__input"
          type="text"
          placeholder="搜索院校名称…"
          value={query}
          autoFocus
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Escape') { setIsOpen(false); setQuery(''); } }}
        />
        {query.trim() && (
          <ul className="add-school-card__results" role="listbox">
            {results.length > 0 ? (
              results.map((school) => (
                <li key={school.id}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={false}
                    className="add-school-card__result-btn"
                    onMouseDown={(e) => { e.preventDefault(); handleSelect(school.id); }}
                  >
                    {school.name}
                  </button>
                </li>
              ))
            ) : (
              <li className="add-school-card__no-results">未找到匹配院校</li>
            )}
          </ul>
        )}
      </div>
      <div className="add-school-card__divider"><span>或按地区浏览</span></div>
      <div className="add-school-card__picker-section">
        <SchoolPickerPanel
          schools={schools}
          takenIds={takenIds}
          onSelect={handleSelect}
          inline
        />
      </div>
    </div>
  );
}
