import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ getWarehouses: vi.fn(), getCapacitySummary: vi.fn() }));

vi.mock('#lib/services/warehouses.ts', () => ({ getWarehouses: mocks.getWarehouses }));
vi.mock('#lib/features/inventory/services.ts', () => ({
  inventoryApi: { getCapacitySummary: mocks.getCapacitySummary }
}));

import type { CapacitySummary } from '#lib/features/inventory/types.ts';
import { loadBranchWarehouseCapacity, occupancyLabel } from './warehouse-capacity';

const warehouse = {
  id: 'w1',
  name: 'Bodega de tienda San Miguel',
  code: 'BOD-SM-01',
  location: 'Área posterior',
  status: 'active',
  operationalMaxWeightKg: 12800,
  certifiedMaxWeightKg: 16000,
  operationalUsableVolumeM3: 94,
  certifiedUsableVolumeM3: 115
};

function summary(partial: Partial<CapacitySummary>): CapacitySummary {
  return {
    scopeType: 'warehouse',
    warehouseId: 'w1',
    locationId: null,
    measurementStatus: 'complete',
    status: 'available',
    limitingMetric: 'weight',
    weight: {} as CapacitySummary['weight'],
    volume: {} as CapacitySummary['volume'],
    effectiveUtilizationPct: 40,
    unmeasuredHandlingUnits: 0,
    unmeasuredReservations: 0,
    scopePath: [],
    limitingScope: null,
    ...partial
  };
}

describe('capacidad de almacenes de una sucursal', () => {
  beforeEach(() => vi.clearAllMocks());

  it('lista los almacenes reales de la sucursal sin pedir capacidad sin permiso', async () => {
    mocks.getWarehouses.mockResolvedValueOnce({ items: [warehouse] });
    const rows = await loadBranchWarehouseCapacity('b1', false);
    expect(mocks.getWarehouses).toHaveBeenCalledWith({ branchId: 'b1', size: 100, sort: 'name' });
    expect(mocks.getCapacitySummary).not.toHaveBeenCalled();
    expect(rows).toEqual([expect.objectContaining({ id: 'w1', name: warehouse.name })]);
    expect(rows[0]?.capacity).toBeUndefined();
  });

  it('con permiso agrega la ocupación y tolera el fallo de un almacén', async () => {
    mocks.getWarehouses.mockResolvedValueOnce({
      items: [warehouse, { ...warehouse, id: 'w2', code: 'BOD-2' }]
    });
    mocks.getCapacitySummary
      .mockResolvedValueOnce(summary({ effectiveUtilizationPct: 72.5 }))
      .mockRejectedValueOnce(new Error('403'));
    const rows = await loadBranchWarehouseCapacity('b1', true);
    expect(rows[0]?.capacity?.effectiveUtilizationPct).toBe(72.5);
    expect(rows[1]?.capacity).toBeNull();
  });

  it('no inventa ocupación cuando falta medición', () => {
    expect(occupancyLabel(undefined)).toEqual({ text: '—', tone: 'muted' });
    expect(
      occupancyLabel(summary({ status: 'not_configured', effectiveUtilizationPct: null }))
    ).toEqual({
      text: 'Sin límites',
      tone: 'muted'
    });
    expect(
      occupancyLabel(summary({ measurementStatus: 'incomplete', effectiveUtilizationPct: null }))
    ).toEqual({ text: 'Medición incompleta', tone: 'warning' });
    expect(occupancyLabel(summary({ effectiveUtilizationPct: 40 })).tone).toBe('success');
    expect(occupancyLabel(summary({ effectiveUtilizationPct: 75 })).tone).toBe('warning');
    expect(
      occupancyLabel(summary({ effectiveUtilizationPct: 95, measurementStatus: 'incomplete' }))
    ).toEqual({ text: '95 % (parcial)', tone: 'danger' });
  });
});
