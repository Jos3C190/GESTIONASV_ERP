import { describe, expect, it } from 'vitest';
import { eventsTrend } from './kpis.ts';

const series = (values: number[]) => values.map((value) => ({ value }));

describe('eventsTrend', () => {
  it('compara hoy con el promedio de los 7 días anteriores', () => {
    const result = eventsTrend(series([99, 10, 10, 10, 10, 10, 10, 10, 15]));
    expect(result.change).toBe(50);
    expect(result.sparkline).toEqual([99, 10, 10, 10, 10, 10, 10, 10, 15]);
  });

  it('limita la tendencia a los últimos 14 días', () => {
    const values = Array.from({ length: 90 }, (_, i) => i);
    expect(eventsTrend(series(values)).sparkline).toEqual(values.slice(-14));
  });

  it('no inventa variación sin base para comparar', () => {
    expect(eventsTrend(series([0, 0, 0, 0, 0, 0, 0, 4])).change).toBeNull();
    expect(eventsTrend(series([4])).change).toBeNull();
    expect(eventsTrend([])).toEqual({ sparkline: [], change: null });
  });
});
