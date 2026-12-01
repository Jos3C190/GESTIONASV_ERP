import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';

const { posSalesApi, posApi } = vi.hoisted(() => ({
  posSalesApi: {
    lookup: vi.fn(),
    returnable: vi.fn(),
    createReturn: vi.fn(),
    shiftReturns: vi.fn()
  },
  posApi: { supervisors: vi.fn() }
}));
vi.mock('#lib/api/pos.ts', () => ({ posSalesApi, posApi }));

import type { PosReturnOut, PosSaleOut, PosShift } from '#lib/types/pos.ts';
import ReturnPanel from './ReturnPanel.svelte';
import ShiftReturns from './ShiftReturns.svelte';

const SHIFT = { id: 's1', branch_id: 'b1', status: 'open' } as PosShift;
const SALE = {
  id: 'v1',
  code: 'VC-000007',
  document_type: '01',
  document_status: 'simulated',
  customer_name: 'Consumidor final',
  total: '2.25',
  created_at: '2026-12-01T16:15:00Z'
} as PosSaleOut;
const RETURNED: PosReturnOut = {
  id: 'r1',
  number: 1,
  code: 'DC-000001',
  shift_id: 's1',
  branch_id: 'b1',
  pos_sale_id: 'v1',
  sale_code: 'VC-000007',
  sales_return_id: 'sr1',
  sales_return_code: 'DEV-000001',
  adjustment_kind: 'return_event',
  adjustment_status: 'pending',
  adjustment_control_number: null,
  amount: '0.75',
  method: 'cash',
  reference: null,
  reason: 'Producto en mal estado',
  refund_code: null,
  cashier_name: 'Ana Cajera',
  authorized_by_name: 'Marta Supervisora',
  created_at: '2026-12-01T17:00:00Z'
};

beforeEach(() => {
  vi.clearAllMocks();
  posApi.supervisors.mockResolvedValue([{ id: 'u-sup', name: 'Marta Supervisora' }]);
  posSalesApi.lookup.mockResolvedValue(SALE);
  posSalesApi.returnable.mockResolvedValue([
    {
      delivery_line_id: 'dl1',
      product_name: 'Pan francés',
      base_unit_name: 'u',
      sold_base: '3',
      returnable_base: '3'
    }
  ]);
});

async function findSale() {
  render(ReturnPanel, { shift: SHIFT });
  await fireEvent.input(screen.getByLabelText('Número de la venta'), {
    target: { value: 'VC-000007' }
  });
  await fireEvent.click(screen.getByRole('button', { name: 'Buscar' }));
  await screen.findByText('Pan francés');
}

it('devuelve con motivo y PIN del supervisor y muestra cuánto entregar', async () => {
  posSalesApi.createReturn.mockResolvedValue(RETURNED);
  await findSale();
  expect(posSalesApi.lookup).toHaveBeenCalledWith('VC-000007');

  const quantity = screen.getByLabelText('Cantidad que vuelve de Pan francés');
  await fireEvent.input(quantity, { target: { value: '4' } });
  expect(screen.getByText('Más de lo que puede volver.')).toBeTruthy();
  await fireEvent.input(quantity, { target: { value: '1' } });

  const submit = screen.getByRole('button', { name: 'Registrar devolución' });
  expect((submit as HTMLButtonElement).disabled).toBe(true);
  await fireEvent.input(screen.getByLabelText('Motivo'), {
    target: { value: 'Producto en mal estado' }
  });
  await fireEvent.input(await screen.findByLabelText(/PIN/), { target: { value: '482915' } });
  await waitFor(() => expect((submit as HTMLButtonElement).disabled).toBe(false));
  await fireEvent.click(submit);

  await waitFor(() => expect(posSalesApi.createReturn).toHaveBeenCalled());
  const [saleId, body] = posSalesApi.createReturn.mock.calls[0]!;
  expect(saleId).toBe('v1');
  expect(body).toMatchObject({
    lines: [{ delivery_line_id: 'dl1', quantity_base: '1' }],
    method: 'cash',
    reference: null,
    reason: 'Producto en mal estado',
    approval: { supervisor_id: 'u-sup', pin: '482915' }
  });
  expect((await screen.findByTestId('return-amount')).textContent).toContain('$0.75');
});

it('pide la referencia si el reintegro no es en efectivo', async () => {
  await findSale();
  await fireEvent.click(screen.getByRole('button', { name: 'Devolver todo' }));
  expect(
    (screen.getByLabelText('Cantidad que vuelve de Pan francés') as HTMLInputElement).value
  ).toBe('3');
  await fireEvent.click(screen.getByRole('button', { name: 'Transferencia' }));
  expect(screen.getByText(/Escribe el motivo/)).toBeTruthy();
  await fireEvent.input(screen.getByLabelText('Motivo'), {
    target: { value: 'Se equivocó de producto' }
  });
  expect(screen.getByText(/referencia del reintegro/)).toBeTruthy();
});

it('muestra el error de la búsqueda', async () => {
  posSalesApi.lookup.mockRejectedValue(new Error('No hay una venta de caja con ese número.'));
  render(ReturnPanel, { shift: SHIFT });
  await fireEvent.input(screen.getByLabelText('Número de la venta'), { target: { value: '99' } });
  await fireEvent.click(screen.getByRole('button', { name: 'Buscar' }));
  expect((await screen.findByRole('alert')).textContent).toContain('No hay una venta');
});

it('lista las devoluciones del turno con su reintegro', async () => {
  posSalesApi.shiftReturns.mockResolvedValue([
    RETURNED,
    { ...RETURNED, id: 'r2', code: 'DC-000002', refund_code: 'RI-000004' }
  ]);
  render(ShiftReturns, { shiftId: 's1' });
  expect(await screen.findByText('DC-000001 · de VC-000007')).toBeTruthy();
  expect(screen.getByText('Ajuste en emisión')).toBeTruthy();
  expect(screen.getByText('Reintegro RI-000004')).toBeTruthy();
});
