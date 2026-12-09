import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiMocks = vi.hoisted(() => ({ apiFetch: vi.fn() }));

vi.mock('#lib/api/client.ts', () => ({ apiFetch: apiMocks.apiFetch }));

import { daysUntil, getWarehouseInventorySummary, valuationNote } from './inventory-summary';

function raw(overrides: Record<string, unknown> = {}) {
  return {
    sku_count: 3,
    occupied_locations: 2,
    active_locations: 5,
    expiry_window_days: 30,
    expiring_soon: 1,
    expired: 0,
    top_categories: [{ name: 'Pan dulce', sku_count: 2 }],
    top_products: [
      {
        inventory_item_id: 'i1',
        product_id: 7,
        product_name: 'Semita',
        sku: 'SEM-01',
        base_unit_symbol: 'u',
        quantity_base: '12.000000',
        nearest_expiry: '2026-12-15',
        value: '30.50'
      }
    ],
    incoming_movements_month: 4,
    outgoing_movements_month: 2,
    movements_30d: 9,
    daily_movements_avg: '0.3',
    active_users_30d: 2,
    valuation_status: 'visible',
    inventory_value: '544.000000',
    turnover_12m: '1.25',
    ...overrides
  };
}

describe('resumen de inventario del almacén', () => {
  beforeEach(() => vi.clearAllMocks());

  it('consulta el endpoint y convierte decimales', async () => {
    apiMocks.apiFetch.mockResolvedValueOnce(raw());
    const summary = await getWarehouseInventorySummary('w1');
    expect(apiMocks.apiFetch).toHaveBeenCalledWith('/inventory/warehouses/w1/inventory-summary', {
      signal: undefined
    });
    expect(summary.inventoryValue).toBe(544);
    expect(summary.turnover12m).toBe(1.25);
    expect(summary.topProducts[0]).toMatchObject({ quantity: 12, value: 30.5, unit: 'u' });
    expect(summary.topCategories).toEqual([{ name: 'Pan dulce', skuCount: 2 }]);
    expect(summary.dailyMovementsAvg).toBe(0.3);
  });

  it('sin permiso de valuación no expone montos', async () => {
    apiMocks.apiFetch.mockResolvedValueOnce(
      raw({ valuation_status: 'restricted', inventory_value: null, turnover_12m: null })
    );
    const summary = await getWarehouseInventorySummary('w1');
    expect(summary.inventoryValue).toBeNull();
    expect(summary.turnover12m).toBeNull();
    expect(valuationNote(summary.valuationStatus)).toBe('Requiere permiso de valuación');
    expect(valuationNote('not_configured')).toBe('Valuación sin configurar');
  });

  it('cuenta los días hasta el vencimiento', () => {
    expect(daysUntil('2026-12-15', '2026-12-08')).toBe(7);
    expect(daysUntil('2026-12-01', '2026-12-08')).toBe(-7);
  });
});
