import { afterEach, describe, expect, it, vi } from 'vitest';

const { apiFetch, getCapacitySummary } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  getCapacitySummary: vi.fn()
}));

vi.mock('#lib/api/client.ts', () => ({ apiFetch }));
vi.mock('#lib/features/inventory/services.ts', () => ({ inventoryApi: { getCapacitySummary } }));

import {
  loadNetworkCapacity,
  loadWarehousesOccupancy,
  networkOccupancyText
} from './network-capacity.ts';

afterEach(() => vi.clearAllMocks());

describe('loadNetworkCapacity', () => {
  it('pide el resumen de la sucursal y convierte los decimales', async () => {
    apiFetch.mockResolvedValue({
      warehouses: 3,
      measured: 2,
      attention: 1,
      utilization_pct: '72.50',
      busiest: { warehouse_id: 'w-2', name: 'Tienda', utilization_pct: '95.00' }
    });
    const network = await loadNetworkCapacity('b-1');
    expect(apiFetch).toHaveBeenCalledWith('/inventory/capacity/network-summary?branch_id=b-1');
    expect(network.utilizationPct).toBe(72.5);
    expect(network.busiest).toEqual({ warehouseId: 'w-2', name: 'Tienda', utilizationPct: 95 });
  });

  it('sin sucursal consulta la red completa', async () => {
    apiFetch.mockResolvedValue({
      warehouses: 0,
      measured: 0,
      attention: 0,
      utilization_pct: null,
      busiest: null
    });
    expect((await loadNetworkCapacity(null)).utilizationPct).toBeNull();
    expect(apiFetch).toHaveBeenCalledWith('/inventory/capacity/network-summary');
  });
});

describe('loadWarehousesOccupancy', () => {
  it('un almacén que falla queda en null sin ocultar los demás', async () => {
    getCapacitySummary.mockImplementation((id: string) =>
      id === 'w-2' ? Promise.reject(new Error('403')) : Promise.resolve({ warehouseId: id })
    );
    expect(await loadWarehousesOccupancy(['w-1', 'w-2'])).toEqual({
      'w-1': { warehouseId: 'w-1' },
      'w-2': null
    });
  });
});

describe('networkOccupancyText', () => {
  const base = { warehouses: 3, measured: 2, attention: 0, busiest: null };

  it('muestra el porcentaje, la cobertura de medición y el almacén más lleno', () => {
    expect(
      networkOccupancyText({
        ...base,
        utilizationPct: 72.5,
        busiest: { warehouseId: 'w', name: 'Tienda', utilizationPct: 95 }
      })
    ).toEqual({
      value: '72.5 %',
      hint: '2 de 3 con medición completa · Más lleno: Tienda (95 %)'
    });
  });

  it('no inventa un porcentaje sin mediciones', () => {
    expect(networkOccupancyText({ ...base, measured: 0, utilizationPct: null })).toEqual({
      value: '—',
      hint: '0 de 3 con medición completa'
    });
    expect(networkOccupancyText({ ...base, warehouses: 0, utilizationPct: null }).value).toBe('—');
  });
});
