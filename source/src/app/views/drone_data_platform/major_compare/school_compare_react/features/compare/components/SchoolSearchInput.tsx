import { useRef, useState } from 'react';
import type { School } from '../../../types/school';

type SchoolSearchInputProps = {
  schools: School[];
  takenIds: (string | null)[];
  currentSchool: School | null;
  onSelect: (schoolId: string) => void;
};

export function SchoolSearchInput({ schools, takenIds, currentSchool, onSelect }: SchoolSearchInputProps) {
  const [query, setQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const available = schools.filter((s) => !takenIds.includes(s.id));

  const results = query.trim()
    ? available.filter((s) => s.name.toLowerCase().includes(query.toLowerCase()))
    : available;

  const open = () => {
    setQuery('');
    setIsOpen(true);
    setTimeout(() => inputRef.current?.focus(), 0);
  };

  const close = () => {
    setIsOpen(false);
    setQuery('');
  };

  const handleSelect = (schoolId: string) => {
    onSelect(schoolId);
    close();
  };

  const handleBlur = (e: React.FocusEvent) => {
    if (!containerRef.current?.contains(e.relatedTarget as Node)) {
      close();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') close();
  };

  if (!isOpen) {
    return (
      <h2
        className={[
          'comparison-sections__school-name',
          'comparison-sections__school-name--searchable',
          !currentSchool && 'comparison-sections__school-name--empty',
        ].filter(Boolean).join(' ')}
        onClick={open}
        title="点击搜索换校"
      >
        {currentSchool ? currentSchool.name : '暂无院校'}
        <span className="school-search__trigger-icon" aria-hidden="true">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
            <circle cx="11" cy="11" r="7" />
            <line x1="16.5" y1="16.5" x2="22" y2="22" />
          </svg>
        </span>
      </h2>
    );
  }

  return (
    <div ref={containerRef} className="school-search" onBlur={handleBlur}>
      <input
        ref={inputRef}
        className="school-search__input"
        type="text"
        placeholder={currentSchool ? currentSchool.name : '输入院校名称…'}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={handleKeyDown}
        autoFocus
      />
      <ul className="school-search__dropdown" role="listbox">
        {results.map((school) => (
          <li key={school.id}>
            <button
              type="button"
              role="option"
              aria-selected={false}
              className="school-search__option"
              onMouseDown={(e) => { e.preventDefault(); handleSelect(school.id); }}
            >
              {highlightMatch(school.name, query)}
            </button>
          </li>
        ))}
        {results.length === 0 && (
          <li className="school-search__empty">未找到匹配院校</li>
        )}
      </ul>
    </div>
  );
}

function highlightMatch(name: string, query: string) {
  if (!query.trim()) return name;
  const idx = name.toLowerCase().indexOf(query.toLowerCase());
  if (idx === -1) return name;
  return (
    <>
      {name.slice(0, idx)}
      <mark className="school-search__highlight">{name.slice(idx, idx + query.length)}</mark>
      {name.slice(idx + query.length)}
    </>
  );
}
