import { render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../actual-expenses', () => ({
  actualExpensesApi: {
    list: vi.fn().mockResolvedValue([]),
    availability: vi.fn().mockResolvedValue({ can_record: false, reason: null }),
    create: vi.fn()
  }
}));
vi.mock('#lib/api/purchase-orders.ts', () => ({
  purchaseOrdersApi: { listExpenseTypes: vi.fn().mockResolvedValue([]) }
}));

import { permissions } from '#lib/stores/permissions.svelte.ts';
import type { PurchaseOrder } from '#lib/types/purchase-order.ts';
import PurchaseOrderActualExpenses from './PurchaseOrderActualExpenses.svelte';

describe('PurchaseOrderActualExpenses', () => {
  it('explica para qué sirve la bitácora sin tener que abrirla', () => {
    permissions.set(['purchase_orders:read'], false);
    render(PurchaseOrderActualExpenses, {
      order: { id: 'order-1', status: 'sent', currency: 'USD' } as PurchaseOrder
    });
    expect(
      screen.getByRole('heading', { name: /Bitácora de gastos adicionales reales/ })
    ).toBeInTheDocument();
    expect(
      screen.getByText(/mientras la compra está en camino, antes de que llegue la mercadería/)
    ).toBeVisible();
    expect(screen.getByText(/depender de la memoria cuando se haga el retaceo/)).toBeVisible();
  });
});
