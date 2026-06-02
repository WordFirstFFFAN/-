type CompareToolbarProps = {
  savedCount: number;
  onSave: () => void;
};

export function CompareToolbar({ savedCount, onSave }: CompareToolbarProps) {
  return (
    <section className="compare-toolbar" aria-label="比较操作区">
      <div className="compare-toolbar__actions">
        <button
          className="compare-toolbar__button compare-toolbar__button--primary"
          type="button"
          onClick={onSave}
        >
          保存当前对比
        </button>
      </div>
      <p className="compare-toolbar__saved-count">已保存 {savedCount} 组</p>
    </section>
  );
}
