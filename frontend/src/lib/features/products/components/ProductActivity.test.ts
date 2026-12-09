import { render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch, priceListsApi } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  priceListsApi: { list: vi.fn(), prices: vi.fn() }
}));

vi.mock('#lib/api/client.ts', () => ({ apiFetch }));
vi.mock('#lib/api/price-lists.ts', () => ({ priceListsApi }));

import ProductActivity from './ProductActivity.svelte';
import { permissions } from '#lib/stores/permissions.svelte.ts';

const list = (overrides: Record<string, unknown>) => ({
  id: 'list-1',
  code: 'GEN',
  name: 'General',
  description: null,
  prices_include_vat: true,
  is_default: false,
  is_active: true,
  price_count: 1,
  customer_count: 0,
  updated_at: '2026-12-01T00:00:00Z',
  target_margin_percent: null,
  ...overrides
});

beforeEach(() => {
  apiFetch.mockResolvedValue([
    {
      warehouse_id: 'wh-1',
      warehouse_name: 'Bodega Central',
      is_central: true,
      branch_name: 'Casa matriz',
      base_unit_symbol: 'u',
      quantity_base: '80.000000',
      available_base: '75.000000',
      nearest_expiry: '2026-12-20'
    }
  ]);
  priceListsApi.list.mockResolvedValue([
    list({ id: 'list-2', name: 'Mayoreo' }),
    list({ id: 'list-1', name: 'General', is_default: true }),
    list({ id: 'list-3', name: 'Vieja', is_active: false })
  ]);
  priceListsApi.prices.mockImplementation((id: string) =>
    Promise.resolve(
      id === 'list-1'
        ? [
            {
              unit: {
                product_id: 7,
                variant_id: null,
                sku: 'PAN-01',
                name: 'Pan francés',
                unit_id: 1,
                unit_name: 'Unidad',
                factor: '1',
                is_base: true
              },
              current: { price: '0.15' },
              next: { price: '0.18', valid_from: '2027-01-01' },
              branch_overrides: 0
            }
          ]
        : []
    )
  );
});

afterEach(() => {
  vi.clearAllMocks();
  permissions.set([], false);
});

describe('ProductActivity', () => {
  it('muestra existencias por almacén y precios de las listas activas', async () => {
    permissions.set(['inventory:read', 'price_lists:read'], false);
    render(ProductActivity, { productId: 7 });

    const warehouse = await screen.findByText(/Bodega Central/);
    expect(warehouse.closest('a')?.getAttribute('href')).toBe('/warehouses/wh-1?tab=inventario');
    expect(screen.getByText('75 disponibles')).toBeTruthy();
    expect(apiFetch).toHaveBeenCalledWith('/inventory/products/7/stock');

    expect(await screen.findByText('$0.15')).toBeTruthy();
    expect(screen.getByText(/Desde 01\/01\/2027/)).toBeTruthy();
    expect(screen.getByText('Predeterminada')).toBeTruthy();
    expect(screen.queryByText('Mayoreo')).toBeNull();
    expect(priceListsApi.prices).toHaveBeenCalledTimes(2);
    expect(priceListsApi.prices).toHaveBeenCalledWith('list-1', { product_id: 7 });
  });

  it('sin permisos no muestra ni consulta nada', () => {
    const { container } = render(ProductActivity, { productId: 7 });
    expect(container.textContent?.trim()).toBe('');
    expect(apiFetch).not.toHaveBeenCalled();
    expect(priceListsApi.list).not.toHaveBeenCalled();
  });

  it('presenta el vacío de existencias y el error de precios', async () => {
    permissions.set(['inventory:read', 'price_lists:read'], false);
    apiFetch.mockResolvedValue([]);
    priceListsApi.list.mockRejectedValue(new Error('Sin conexión'));
    render(ProductActivity, { productId: 7 });

    expect(await screen.findByText(/no tiene existencias/)).toBeTruthy();
    expect((await screen.findByRole('alert')).textContent).toContain('Sin conexión');
  });
});
