export type SchoolField = {
  label: string;
  value: string;
};

export type SchoolSection = {
  id: string;
  title: string;
  items: SchoolField[];
};

export type SchoolMaterial = {
  id: string;
  title: string;
  description: string;
  type: 'word' | 'image' | 'link';
  href: string;
};

export type School = {
  id: string;
  name: string;
  sections: SchoolSection[];
  materials: SchoolMaterial[];
};

export type ComparisonSchoolId = string | null;

export type ComparisonLayout = {
  schoolIds: [ComparisonSchoolId, ComparisonSchoolId, ComparisonSchoolId];
  majorId?: number;
  majorTitle?: string;
  schoolNames?: [string | null, string | null, string | null];
};

export type ComparisonPair = {
  leftSchoolId: ComparisonSchoolId;
  rightSchoolId: ComparisonSchoolId;
};
