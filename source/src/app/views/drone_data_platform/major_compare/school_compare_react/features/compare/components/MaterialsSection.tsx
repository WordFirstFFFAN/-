import type { School } from '../../../types/school';

type MaterialsSectionProps = {
  schoolsBySlot: [School | null, School | null, School | null];
  hasThirdSchool: boolean;
};

function SchoolMaterials({ school, isLast }: { school: School; isLast: boolean }) {
  return (
    <div className={`materials-section__school${isLast ? ' materials-section__school--last' : ''}`}>
      {school.materials.length === 0 ? (
        <p className="materials-section__empty">暂无相关链接</p>
      ) : (
        <ul className="materials-section__list">
          {school.materials.map((material) => (
            <li className="materials-section__item" key={material.id}>
              <a className="materials-section__link" href={material.href}>
                {material.title}
              </a>
              <p className="materials-section__description">{material.description}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function MaterialsSection({ schoolsBySlot, hasThirdSchool }: MaterialsSectionProps) {
  return (
    <section className="materials-section" aria-label="相关链接">
      <div className="materials-section__grid">
        <div className="materials-section__cat-spacer" aria-hidden="true">相关链接</div>
        <div className="materials-section__lbl-spacer" aria-hidden="true" />
        {schoolsBySlot.map((school, index) =>
          school ? (
            <SchoolMaterials key={school.id} school={school} isLast={index === 2} />
          ) : (
            <div
              className={`materials-section__placeholder${index === 2 ? ' materials-section__school--last' : ''}`}
              key={`materials-placeholder-${index}`}
            >
              <span>选择院校后查看资料</span>
            </div>
          ),
        )}
      </div>
    </section>
  );
}
