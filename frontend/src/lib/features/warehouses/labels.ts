/**
 * Etiquetas en español de los catálogos de seguridad y ambiente de un almacén. Las usan el editor
 * (opciones) y el detalle (lectura), para que nunca se muestre el valor interno («sin_control»).
 */
export const WAREHOUSE_ENUM_OPTIONS = {
  access_control: [
    ['biometrico', 'Biométrico'],
    ['tarjetas', 'Tarjetas'],
    ['teclado', 'Teclado'],
    ['doble_llave', 'Doble llave'],
    ['sin_control', 'Sin control']
  ],
  cooling: [
    ['industrial_ac', 'Aire acondicionado industrial'],
    ['refrigeracion', 'Refrigeración'],
    ['ventilacion_natural', 'Ventilación natural'],
    ['mixto', 'Sistema mixto'],
    ['sin_climatizacion', 'Sin climatización']
  ]
} satisfies Record<string, [string, string][]>;

export type WarehouseEnumField = keyof typeof WAREHOUSE_ENUM_OPTIONS;

export function warehouseEnumLabel(
  field: WarehouseEnumField,
  value: string | null | undefined
): string {
  if (!value) return '—';
  const match = WAREHOUSE_ENUM_OPTIONS[field].find(([key]) => key === value);
  if (match) return match[1];
  const text = value.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** Fecha `YYYY-MM-DD` (o ISO con hora) a `DD/MM/YYYY`; con hora, en la zona de El Salvador. */
export function formatWarehouseDate(value: string | null | undefined): string {
  if (!value) return '—';
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const [year, month, day] = value.split('-');
    return `${day}/${month}/${year}`;
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return new Intl.DateTimeFormat('es-SV', {
    timeZone: 'America/El_Salvador',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric'
  }).format(parsed);
}
