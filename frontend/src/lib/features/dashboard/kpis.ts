/**
 * Tendencia de «Eventos hoy» con la serie diaria real de la bitácora (el último punto es hoy).
 * La variación compara hoy con el promedio de los 7 días anteriores; si ese promedio es 0 no
 * hay base para comparar y se devuelve `null`.
 */
export function eventsTrend(series: { value: number }[]): {
  sparkline: number[];
  change: number | null;
} {
  const values = series.map((point) => point.value);
  const sparkline = values.slice(-14);
  const today = values.at(-1);
  const previous = values.slice(-8, -1);
  if (today === undefined || previous.length === 0) return { sparkline, change: null };
  const average = previous.reduce((sum, value) => sum + value, 0) / previous.length;
  if (average === 0) return { sparkline, change: null };
  return { sparkline, change: Math.round(((today - average) / average) * 1000) / 10 };
}
