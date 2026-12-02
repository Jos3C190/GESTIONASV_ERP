import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { listReturns } = vi.hoisted(() => ({ listReturns: vi.fn() }));

vi.mock('#lib/api/sales.ts', () => ({ salesApi: { returns: listReturns } }));
vi.mock('#lib/api/client.ts', () => ({ HttpError: class HttpError extends Error {} }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({
  branch: { id: null, label: 'Todas las sucursales' }
}));

import SalesReturnsList from './+page.svelte';
import type { SalesReturn } from '#lib/types/sales.ts';

function document(status: SalesReturn['status'], code = 'DEV-00001'): SalesReturn {
  return {
    id: 'return-1',
    company_id: 'company-1',
    branch_id: 'branch-1',
    sale_id: 'sale-123',
    code,
    status,
    sale_code: 'PED-000045',
    customer_name: 'Clínica San Rafael',
    notes: null,
    created_by_id: 'user-1',
    received_by_id: null,
    received_at: null,
    cancelled_at: null,
    cancellation_reason: null,
    created_at: '2026-10-19T12:00:00Z',
    updated_at: '2026-10-19T12:00:00Z',
    evidence: [],
    lines: [
      {
        id: 'line-1',
        delivery_id: 'delivery-1',
        delivery_code: 'ENT-001',
        delivery_allocation_id: 'allocation-1',
        source_handling_unit_id: 'hu-1',
        inventory_item_id: 'item-1',
        product_sku: 'SKU-CAFE-01',
        product_name: 'Café de prueba',
        unit_name: 'Caja',
        base_unit_name: 'kg',
        lot_code: 'LOT-001',
        quantity_received_base: '2.000000',
        quantity_accepted_base: '0.000000',
        quantity_rejected_base: '0.000000',
        quantity_pending_base: '2.000000',
        quantity_returnable_base: '0.000000',
        reason: 'Prueba',
        declared_condition: 'resalable',
        events: []
      }
    ]
  };
}

describe('SalesReturnsList', () => {
  beforeEach(() => {
    listReturns.mockReset().mockResolvedValue([document('received')]);
  });

  it('muestra cliente, pedido, estado, artículo y acceso a la venta de origen', async () => {
    const row = document('received');
    row.lines[0]!.base_unit_name = 'Unidad (u) (u)';
    listReturns.mockResolvedValueOnce([row]);
    render(SalesReturnsList);

    expect(await screen.findByText('DEV-00001')).toBeInTheDocument();
    expect(screen.getByText('Clínica San Rafael')).toBeInTheDocument();
    expect(screen.getByText('PED-000045')).toBeInTheDocument();
    expect(screen.getByText(/Café de prueba · SKU-CAFE-01 · 2 Unidad \(u\)/)).toBeInTheDocument();
    expect(screen.queryByText(/Unidad \(u\) \(u\)/)).not.toBeInTheDocument();
    const receivedBadge = screen.getByText('Recibida · pendiente de revisión');
    expect(receivedBadge).toHaveClass('border-warning/30', 'bg-warning/10', 'text-warning');
    expect(screen.getByRole('status')).toHaveAttribute('aria-live', 'polite');
    expect(screen.getByRole('link', { name: 'DEV-00001: revisar en el pedido' })).toHaveAttribute(
      'href',
      '/sales/sale-123#sales-returns-heading'
    );
    expect(listReturns).toHaveBeenCalledOnce();
  });

  it('diferencia visualmente los estados y anuncia los resultados filtrados', async () => {
    listReturns.mockResolvedValueOnce([
      document('accepted'),
      { ...document('rejected'), id: 'return-2', code: 'DEV-00002' }
    ]);
    render(SalesReturnsList);

    expect(await screen.findByText('DEV-00002')).toBeInTheDocument();
    const accepted = screen.getByText('Aceptada', { selector: 'span.rounded-full' });
    const rejected = screen.getByText('Rechazada', { selector: 'span.rounded-full' });
    expect(accepted).toHaveClass('border-success/30', 'bg-success/10', 'text-success');
    expect(rejected).toHaveClass('border-danger/30', 'bg-danger/10', 'text-danger');

    await fireEvent.click(screen.getByRole('button', { name: /Rechazada/ }));
    expect(screen.queryByText('DEV-00001')).not.toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: /Todas/ }));

    await fireEvent.input(screen.getByLabelText('Buscar devolución, producto o entrega'), {
      target: { value: 'NO-EXISTE' }
    });
    expect(screen.getByRole('status')).toHaveTextContent('Filtros aplicados · 0 de 2 resultados');
    expect(await screen.findByText('No hay resultados para estos filtros')).toBeInTheDocument();
  });

  it('pone primero las que esperan revisión y las filtra con «Por revisar»', async () => {
    listReturns.mockResolvedValueOnce([
      document('accepted'),
      { ...document('received'), id: 'return-2', code: 'DEV-00002' }
    ]);
    render(SalesReturnsList);

    const links = await screen.findAllByRole('link', { name: /DEV-0000/ });
    expect(links[0]).toHaveAccessibleName('DEV-00002: revisar en el pedido');
    await fireEvent.click(screen.getByRole('button', { name: /Por revisar/ }));
    expect(screen.getAllByRole('link', { name: /DEV-0000/ })).toHaveLength(1);
  });

  it('distingue una lista vacía de una falla al consultar', async () => {
    listReturns.mockResolvedValueOnce([]);
    const first = render(SalesReturnsList);
    expect(await screen.findByText('Todavía no hay devoluciones')).toBeInTheDocument();
    first.unmount();

    listReturns.mockRejectedValueOnce(new Error('offline'));
    render(SalesReturnsList);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se pudieron cargar las devoluciones.'
    );
    expect(screen.queryByText('Todavía no hay devoluciones')).not.toBeInTheDocument();
    await waitFor(() => expect(listReturns).toHaveBeenCalledTimes(2));
  });
});
