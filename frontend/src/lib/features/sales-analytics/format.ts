import { formatMoney } from '#lib/features/sales/quotation-labels.ts';

export { formatMoney };

/** Fecha local AAAA-MM-DD (America/El_Salvador). */
export function localDay(date = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/El_Salvador',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).format(date);
}

export function monthStart(day: string): string {
  return `${day.slice(0, 7)}-01`;
}

export function formatPercent(value: string | null): string {
  if (value === null) return '—';
  return `${Number(value).toLocaleString('es-SV', { maximumFractionDigits: 2 })} %`;
}

export type RangePreset = 'month' | 'last_month' | 'last_30' | 'year';

export const RANGE_PRESETS: { value: RangePreset; label: string }[] = [
  { value: 'month', label: 'Este mes' },
  { value: 'last_month', label: 'Mes anterior' },
  { value: 'last_30', label: 'Últimos 30 días' },
  { value: 'year', label: 'Este año' }
];

function shiftDays(day: string, days: number): string {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** Rango AAAA-MM-DD de un período rápido, contado desde `today`. */
export function presetRange(preset: RangePreset, today: string): { from: string; to: string } {
  if (preset === 'month') return { from: monthStart(today), to: today };
  if (preset === 'year') return { from: `${today.slice(0, 4)}-01-01`, to: today };
  if (preset === 'last_30') return { from: shiftDays(today, -29), to: today };
  const lastDay = shiftDays(monthStart(today), -1);
  return { from: monthStart(lastDay), to: lastDay };
}
