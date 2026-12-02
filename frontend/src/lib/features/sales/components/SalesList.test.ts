import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';
import { permissions } from '#lib/stores/permissions.svelte.ts';
import { order } from '#lib/features/sales/test-fixtures.ts';
import SalesList from './SalesList.svelte';

const { salesApi, gotoMock } = vi.hoisted(() => ({
  salesApi: { sales: vi.fn() },
  gotoMock: vi.fn()
}));
vi.mock('#lib/api/sales.ts', () => ({ salesApi }));
vi.mock('$app/navigation', () => ({ goto: gotoMock }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({
  branch: { id: 'branch-1', label: 'Centro' }
}));

function page(items: ReturnType<typeof order>[]) {
  return { items, meta: { page: 1, size: 20, total: items.length, pages: 1 } };
}

beforeEach(() => {
  salesApi.sales.mockReset();
  gotoMock.mockReset();
  permissions.set(['sales:read', 'sales:manage'], false);
});

it('muestra si cada pedido está facturado y cobrado', async () => {
  salesApi.sales.mockResolvedValue(
    page([
      order({
        id: 'a',
        code: 'PED-A',
        billing: {
          document_type: '01',
          document_status: 'simulated',
          control_number: 'DTE-01-1',
          balance: '25.50'
        }
      }),
      order({
        id: 'b',
        code: 'PED-B',
        billing: {
          document_type: '03',
          document_status: 'issued',
          control_number: 'DTE-03-1',
          balance: '0.00'
        }
      }),
      order({ id: 'c', code: 'PED-C', status: 'confirmed', billing: null })
    ])
  );
  render(SalesList);

  expect((await screen.findAllByText('Emitida (simulada)')).length).toBeGreaterThan(0);
  expect(screen.getAllByText('Debe $25.50').length).toBeGreaterThan(0);
  expect(screen.getAllByText('Pagado').length).toBeGreaterThan(0);
  expect(screen.getAllByText('Sin facturar').length).toBeGreaterThan(0);
  expect(screen.getByTestId('orders-total')).toHaveTextContent('3 pedidos');
});

it('busca por código o cliente al dejar de escribir y ofrece quitar filtros', async () => {
  salesApi.sales.mockResolvedValue(page([]));
  render(SalesList);
  expect(await screen.findByText('Todavía no hay pedidos.')).toBeInTheDocument();

  await fireEvent.input(screen.getByPlaceholderText('Buscar por código del pedido o cliente'), {
    target: { value: 'panadería' }
  });
  await waitFor(() =>
    expect(salesApi.sales).toHaveBeenLastCalledWith(
      expect.objectContaining({ search: 'panadería', branch_id: 'branch-1', page: 1 })
    )
  );
  expect(await screen.findByText('Ningún pedido coincide con los filtros.')).toBeInTheDocument();

  salesApi.sales.mockClear();
  await fireEvent.click(screen.getAllByRole('button', { name: 'Quitar filtros' })[0]!);
  await waitFor(() =>
    expect(salesApi.sales).toHaveBeenLastCalledWith(expect.objectContaining({ search: undefined }))
  );
});

it('la fila abre el pedido', async () => {
  salesApi.sales.mockResolvedValue(page([order({ id: 'x1', code: 'PED-X1' })]));
  render(SalesList);
  const cell = (await screen.findAllByText('PED-X1')).at(-1)!;
  await fireEvent.click(cell.closest('tr')!);
  expect(gotoMock).toHaveBeenCalledWith('/sales/x1');
});

it('muestra el error con reintento', async () => {
  salesApi.sales.mockRejectedValue(new Error('caída'));
  render(SalesList);
  expect(await screen.findByRole('alert')).toHaveTextContent('No se pudieron cargar los pedidos.');
});
