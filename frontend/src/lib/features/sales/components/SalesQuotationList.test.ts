import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';
import { permissions } from '#lib/stores/permissions.svelte.ts';
import type { SalesQuotation } from '#lib/types/sales.ts';
import SalesQuotationList from './SalesQuotationList.svelte';

const { salesApi, gotoMock } = vi.hoisted(() => ({
  salesApi: { quotations: vi.fn() },
  gotoMock: vi.fn()
}));
vi.mock('#lib/api/sales.ts', () => ({ salesApi }));
vi.mock('$app/navigation', () => ({ goto: gotoMock }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({
  branch: { id: 'branch-1', label: 'Centro' }
}));

// Solo los campos que muestra la lista.
const QUOTE = {
  id: 'quote-1',
  code: 'COT-000123',
  customer_name: 'Clínica San Rafael',
  customer_code: 'CLI-001',
  quotation_date: '2026-11-20',
  valid_until: '2026-12-05',
  status: 'accepted',
  expired: false,
  sale_code: 'PED-000045',
  total: '22.60'
} as unknown as SalesQuotation;

function page(items: SalesQuotation[]) {
  return { items, meta: { page: 1, size: 20, total: items.length, pages: 1 } };
}

beforeEach(() => {
  salesApi.quotations.mockReset();
  gotoMock.mockReset();
  permissions.set(['sales_quotations:read', 'sales_quotations:manage'], false);
});

it('muestra cada cotización con su estado y el pedido que generó; la fila la abre', async () => {
  salesApi.quotations.mockResolvedValue(page([QUOTE]));
  render(SalesQuotationList);

  expect((await screen.findAllByText('Clínica San Rafael')).length).toBeGreaterThan(0);
  expect(screen.getAllByText(/Pedido PED-000045/).length).toBeGreaterThan(0);
  expect(screen.getByTestId('quotations-total')).toHaveTextContent('1 cotización');
  await fireEvent.click(screen.getAllByText('COT-000123').at(-1)!.closest('tr')!);
  expect(gotoMock).toHaveBeenCalledWith('/sales/quotations/quote-1');
});

it('busca por código o cliente al dejar de escribir y filtra por estado', async () => {
  salesApi.quotations.mockResolvedValue(page([]));
  render(SalesQuotationList);
  expect(await screen.findByText('Todavía no hay cotizaciones.')).toBeInTheDocument();

  await fireEvent.input(
    screen.getByPlaceholderText('Buscar por código de la cotización o cliente'),
    { target: { value: 'rafael' } }
  );
  await waitFor(() =>
    expect(salesApi.quotations).toHaveBeenLastCalledWith(
      expect.objectContaining({ search: 'rafael', branch_id: 'branch-1' })
    )
  );
  await fireEvent.click(screen.getByRole('button', { name: 'Vencida' }));
  await waitFor(() =>
    expect(salesApi.quotations).toHaveBeenLastCalledWith(
      expect.objectContaining({ search: 'rafael', status: 'expired' })
    )
  );
  expect(
    await screen.findByText('Ninguna cotización coincide con los filtros.')
  ).toBeInTheDocument();
});
