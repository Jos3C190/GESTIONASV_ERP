import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import WarehouseInventoryOverview from './WarehouseInventoryOverview.svelte';
import type { WarehouseInventorySummary } from '../inventory-summary';

const summary = (
  overrides: Partial<WarehouseInventorySummary> = {}
): WarehouseInventorySummary => ({
  skuCount: 2,
  occupiedLocations: 1,
  activeLocations: 4,
  expiryWindowDays: 30,
  expiringSoon: 1,
  expired: 0,
  topCategories: [{ name: 'Panadería', skuCount: 2 }],
  topProducts: [
    {
      inventoryItemId: 'item-1',
      productId: 7,
      productName: 'Pan francés',
      sku: 'PAN-01',
      unit: 'u',
      quantity: 80,
      nearestExpiry: '2026-12-18',
      value: 544
    }
  ],
  incomingMonth: 1,
  outgoingMonth: 0,
  movements30d: 1,
  dailyMovementsAvg: 0,
  activeUsers30d: 1,
  valuationStatus: 'visible',
  inventoryValue: 544,
  turnover12m: 1.5,
  ...overrides
});

describe('WarehouseInventoryOverview', () => {
  it('muestra indicadores, categorías y productos con valor y enlace', () => {
    render(WarehouseInventoryOverview, {
      summary: summary(),
      loading: false,
      error: null,
      today: '2026-12-08'
    });
    expect(screen.getByText('Panadería')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Pan francés' }).getAttribute('href')).toBe(
      '/products/7'
    );
    expect(screen.getByText('$544.00')).toBeTruthy();
    expect(screen.getAllByText('18/12/2026').length).toBeGreaterThan(0);
    expect(screen.getByText('1.5 veces')).toBeTruthy();
  });

  it('oculta valor y rotación sin permiso de valuación', () => {
    render(WarehouseInventoryOverview, {
      summary: summary({ valuationStatus: 'restricted', inventoryValue: null, turnover12m: null }),
      loading: false,
      error: null,
      today: '2026-12-08'
    });
    expect(screen.queryByText('Valor')).toBeNull();
    expect(screen.getByText('Requiere permiso de valuación')).toBeTruthy();
  });

  it('presenta el estado vacío cuando no hay existencias', () => {
    render(WarehouseInventoryOverview, {
      summary: summary({ skuCount: 0, topCategories: [], topProducts: [], expiringSoon: 0 }),
      loading: false,
      error: null
    });
    expect(screen.getByText('Este almacén no tiene existencias')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Ir a Inventario' })).toBeTruthy();
  });

  it('muestra el error legible', () => {
    render(WarehouseInventoryOverview, { summary: null, loading: false, error: 'Sin conexión' });
    expect(screen.getByRole('alert').textContent).toContain('Sin conexión');
  });
});
