import { render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const { salesApi, salesInvoicesApi, salesReceivablesApi } = vi.hoisted(() => ({
  salesApi: { sales: vi.fn() },
  salesInvoicesApi: { list: vi.fn() },
  salesReceivablesApi: { account: vi.fn(), credit: vi.fn() }
}));

vi.mock('#lib/api/sales.ts', () => ({ salesApi }));
vi.mock('#lib/api/sales-invoices.ts', () => ({ salesInvoicesApi }));
vi.mock('#lib/api/sales-receivables.ts', () => ({ salesReceivablesApi }));

import CustomerActivity from './CustomerActivity.svelte';
import { permissions } from '#lib/stores/permissions.svelte.ts';

const ALL = ['sales_receivables:read', 'sales:read', 'sales_invoices:read'];

beforeEach(() => {
  salesReceivablesApi.account.mockResolvedValue({
    balance: '120.50',
    overdue: '20.00',
    credit: '0.00'
  });
  salesReceivablesApi.credit.mockResolvedValue({ credit_limit: '500.00', available: '379.50' });
  salesApi.sales.mockResolvedValue({
    items: [
      {
        id: 'order-1',
        code: 'PED-0001',
        status: 'confirmed',
        total: '45.20',
        created_at: '2026-12-08T15:00:00Z'
      }
    ],
    meta: { page: 1, size: 5, total: 7, pages: 2 }
  });
  salesInvoicesApi.list.mockResolvedValue({
    items: [
      {
        id: 'doc-1',
        document_type: '03',
        sale_code: 'PED-0001',
        control_number: 'DTE-03-0001',
        issued_at: '2026-12-08T16:00:00Z',
        total: '45.20',
        status: 'accepted'
      }
    ],
    page: 1,
    size: 5,
    total: 1,
    pages: 1
  });
});

afterEach(() => {
  vi.clearAllMocks();
  permissions.set([], false);
});

describe('CustomerActivity', () => {
  it('muestra saldo, pedidos y documentos del cliente con sus enlaces', async () => {
    permissions.set(ALL, false);
    render(CustomerActivity, { customerId: 'customer-1' });

    expect(await screen.findByText('$120.50')).toBeTruthy();
    expect(screen.getByText('$379.50')).toBeTruthy();
    expect(screen.getByText('de $500.00')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Ver estado de cuenta' }).getAttribute('href')).toBe(
      '/sales/receivables/customer-1'
    );
    const order = await screen.findByText('PED-0001', { selector: 'p' });
    expect(order.closest('a')?.getAttribute('href')).toBe('/sales/order-1');
    expect(screen.getByText('7 en total')).toBeTruthy();
    expect(await screen.findByText(/DTE-03-0001/)).toBeTruthy();

    expect(salesApi.sales).toHaveBeenCalledWith({ customer_id: 'customer-1', size: 5, page: 1 });
    expect(salesInvoicesApi.list).toHaveBeenCalledWith({
      customer_id: 'customer-1',
      size: 5,
      page: 1
    });
  });

  it('no muestra ni consulta lo que el usuario no puede ver', async () => {
    permissions.set(['sales:read'], false);
    render(CustomerActivity, { customerId: 'customer-1' });

    expect(await screen.findByText('Últimos pedidos')).toBeTruthy();
    expect(screen.queryByText('Saldo y crédito')).toBeNull();
    expect(screen.queryByText('Últimos documentos fiscales')).toBeNull();
    expect(salesReceivablesApi.account).not.toHaveBeenCalled();
    expect(salesInvoicesApi.list).not.toHaveBeenCalled();
  });

  it('sin permisos de ventas no muestra nada', () => {
    const { container } = render(CustomerActivity, { customerId: 'customer-1' });
    expect(container.textContent?.trim()).toBe('');
    expect(salesApi.sales).not.toHaveBeenCalled();
  });

  it('presenta el estado vacío y el error legible', async () => {
    permissions.set(['sales:read', 'sales_invoices:read'], false);
    salesApi.sales.mockResolvedValue({
      items: [],
      meta: { page: 1, size: 5, total: 0, pages: 1 }
    });
    salesInvoicesApi.list.mockRejectedValue(new Error('Sin conexión'));
    render(CustomerActivity, { customerId: 'customer-1' });

    expect(await screen.findByText('Este cliente aún no tiene pedidos.')).toBeTruthy();
    expect((await screen.findByRole('alert')).textContent).toContain('Sin conexión');
  });
});
