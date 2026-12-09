/**
 * Etiquetas en español de los catálogos de infraestructura de una sucursal. Las usan el editor
 * (opciones) y el detalle (lectura), para que nunca se muestre el valor interno («sin_control»).
 */
export const BRANCH_ENUM_OPTIONS = {
  construction_type: [
    ['concreto', 'Concreto'],
    ['metalico', 'Metálico'],
    ['mixto', 'Mixto'],
    ['prefabricado', 'Prefabricado']
  ],
  building_condition: [
    ['excelente', 'Excelente'],
    ['bueno', 'Bueno'],
    ['regular', 'Regular'],
    ['malo', 'Malo']
  ],
  internet_type: [
    ['fibra', 'Fibra'],
    ['adsl', 'ADSL'],
    ['satelital', 'Satelital'],
    ['4g', '4G/5G']
  ],
  water_source: [
    ['red_publica', 'Red pública'],
    ['pozo', 'Pozo'],
    ['cisterna', 'Cisterna'],
    ['mixta', 'Mixta']
  ],
  ac_system: [
    ['central', 'Central'],
    ['individual', 'Individual'],
    ['mini_split', 'Mini split'],
    ['mixto', 'Mixto'],
    ['sin_ac', 'Sin A/C']
  ],
  lighting: [
    ['led', 'LED'],
    ['fluorescente', 'Fluorescente'],
    ['mixta', 'Mixta']
  ],
  access_control: [
    ['biometrico', 'Biométrico'],
    ['tarjetas', 'Tarjetas'],
    ['teclado', 'Teclado'],
    ['sin_control', 'Sin control']
  ],
  property_type: [
    ['propio', 'Propio'],
    ['alquilado', 'Alquilado'],
    ['arrendado', 'Arrendado'],
    ['cedido', 'Cedido']
  ],
  exterior_material: [
    ['cristal', 'Cristal'],
    ['alucobond', 'Alucobond'],
    ['concreto', 'Concreto'],
    ['mixta', 'Mixta']
  ],
  floor_material: [
    ['porcelanato', 'Porcelanato'],
    ['ceramico', 'Cerámico'],
    ['epoxico', 'Epóxico'],
    ['concreto_pulido', 'Concreto pulido'],
    ['cemento', 'Cemento']
  ]
} satisfies Record<string, [string, string][]>;

export type BranchEnumField = keyof typeof BRANCH_ENUM_OPTIONS;

/** Campos de catálogo que se guardan como `null` cuando no se eligió valor. */
export const BRANCH_ENUM_FIELDS = Object.keys(BRANCH_ENUM_OPTIONS) as BranchEnumField[];

/** Etiqueta legible; «—» si no hay dato. Un valor desconocido se muestra legible, sin guiones bajos. */
export function branchEnumLabel(field: BranchEnumField, value: string | null | undefined): string {
  if (!value) return '—';
  const match = (BRANCH_ENUM_OPTIONS[field] as [string, string][]).find(([key]) => key === value);
  if (match) return match[1];
  const text = value.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}
