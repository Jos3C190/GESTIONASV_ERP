import { describe, expect, it } from 'vitest';
import { formatWarehouseDate, warehouseEnumLabel } from './labels';

describe('warehouseEnumLabel', () => {
  it('traduce el valor interno a su etiqueta', () => {
    expect(warehouseEnumLabel('access_control', 'sin_control')).toBe('Sin control');
    expect(warehouseEnumLabel('cooling', 'ventilacion_natural')).toBe('Ventilación natural');
  });

  it('muestra un guion cuando el dato no está registrado', () => {
    expect(warehouseEnumLabel('cooling', null)).toBe('—');
    expect(warehouseEnumLabel('access_control', '')).toBe('—');
  });
});

describe('formatWarehouseDate', () => {
  it('usa DD/MM/YYYY y la zona de El Salvador', () => {
    expect(formatWarehouseDate('2026-12-08')).toBe('08/12/2026');
    expect(formatWarehouseDate('2026-12-09T03:00:00Z')).toBe('08/12/2026');
    expect(formatWarehouseDate(null)).toBe('—');
  });
});
