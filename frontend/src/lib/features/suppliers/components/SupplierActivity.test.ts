import { render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch, purchasesApi, purchaseOrdersApi } = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  purchasesApi: { list: vi.fn() },
  purchaseOrdersApi: { list: vi.fn() }
}));

vi.mock('#lib/api/client.ts', () => ({ apiFetch }));
vi.mock('#lib/api/purchases.ts', () => ({ purchasesApi }));
vi.mock('#lib/api/purchase-orders.ts', () => ({ purchaseOrdersApi }));

import SupplierActivity from './SupplierActivity.svelte';
import { formatCurrency } from '#lib/features/suppliers/activity.ts';
import { permissions } from '#lib/stores/permissions.svelte.ts';

const page = <T>(items: T[]) => ({
  items,
  meta: { page: 1, size: 5, total: items.length, pages: 1 }
});

beforeEach(() => {
  apiFetch.mockImplementation((path: string) =>
    Promise.resolve(
      path.startsWith('/purchases/')
        ? {
            year: 2026,
            year_totals: [{ currency: 'USD', count: 3, total: '1250.50' }],
            purchase_count: 7,
            last_purchase_at: '2026-12-05T15:00:00Z'
          }
        : {
            open_totals: [{ currency: 'USD', count: 2, total: '480.00' }],
            order_count: 9,
            last_order_at: '2026-12-06T15:00:00Z'
          }
    )
  );
  purchasesApi.list.mockResolvedValue(
    page([
      {
        id: 'p-1',
        code: 'COM-0007',
        supplier_invoice_number: 'F-123',
        purchase_date: '2026-12-05T15:00:00Z',
        status: 'received',
        currency: 'USD',
        total: '95.00'
      }
    ])
  );
  purchaseOrdersApi.list.mockResolvedValue(
    page([
      {
        id: 'o-1',
        code: 'OC-0009',
        order_date: '2026-12-06T15:00:00Z',
        status: 'sent',
        currency: 'USD',
        total: '240.00'
      }
    ])
  );
});

afterEach(() => {
  vi.clearAllMocks();
  permissions.set([], false);
});

describe('SupplierActivity', () => {
  it('muestra el resumen y los documentos recientes de compras y órdenes', async () => {
    permissions.set(['purchases:read', 'purchase_orders:read'], false);
    render(SupplierActivity, { supplierId: 4 });

    expect(await screen.findByText('$1,250.50')).toBeTruthy();
    expect(screen.getByText('3 recepciones este año')).toBeTruthy();
    expect(screen.getByText('COM-0007').closest('a')?.getAttribute('href')).toBe('/purchases/p-1');
    expect(await screen.findByText('$480.00')).toBeTruthy();
    expect(screen.getByText('2 órdenes abiertas')).toBeTruthy();
    expect(screen.getByText(/Enviada/)).toBeTruthy();
    expect(purchasesApi.list).toHaveBeenCalledWith(
      expect.objectContaining({ supplier_id: 4, size: 5 })
    );
    expect(apiFetch).toHaveBeenCalledWith('/purchases/suppliers/4/summary');
  });

  it('sin permisos no muestra ni consulta nada', () => {
    const { container } = render(SupplierActivity, { supplierId: 4 });
    expect(container.textContent?.trim()).toBe('');
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it('solo con compras, sin historial, muestra el vacío y no pide órdenes', async () => {
    permissions.set(['purchases:read'], false);
    purchasesApi.list.mockResolvedValue(page([]));
    render(SupplierActivity, { supplierId: 4 });

    expect(await screen.findByText('Aún no hay compras de este proveedor.')).toBeTruthy();
    expect(screen.queryByText('Órdenes de compra')).toBeNull();
    expect(purchaseOrdersApi.list).not.toHaveBeenCalled();
  });

  it('presenta el error con opción de reintentar', async () => {
    permissions.set(['purchase_orders:read'], false);
    purchaseOrdersApi.list.mockRejectedValue(new Error('Sin conexión'));
    render(SupplierActivity, { supplierId: 4 });

    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('Sin conexión');
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeTruthy();
  });
});

describe('formatCurrency', () => {
  it('usa el símbolo para USD y el código para otras monedas', () => {
    expect(formatCurrency('1250', 'USD')).toBe('$1,250.00');
    expect(formatCurrency(10, 'EUR')).toContain('EUR');
  });
});
