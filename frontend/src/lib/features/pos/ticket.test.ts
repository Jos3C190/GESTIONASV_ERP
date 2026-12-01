import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';

const { posSalesApi, printTicket } = vi.hoisted(() => ({
  posSalesApi: {
    sale: vi.fn(),
    ticket: vi.fn(),
    reprint: vi.fn(),
    email: vi.fn(),
    shiftSales: vi.fn()
  },
  printTicket: vi.fn()
}));
vi.mock('#lib/api/pos.ts', () => ({ posSalesApi, posApi: {} }));
vi.mock('./ticket-print.ts', () => ({ printTicket }));

import type { PosSaleOut, PosTicket } from '#lib/types/pos.ts';
import SaleDone from './SaleDone.svelte';
import SaleTicket from './SaleTicket.svelte';
import ShiftSales from './ShiftSales.svelte';

const TICKET: PosTicket = {
  sale_id: 'v1',
  sale_code: 'VC-000007',
  order_code: 'PED-000031',
  branch_name: 'Sucursal Centro',
  register_code: 'CAJA-01',
  register_name: 'Caja principal',
  shift_code: 'TUR-000003',
  cashier_name: 'Ana Cajera',
  created_at: '2026-12-01T16:15:00Z',
  reprint: false,
  document_type: '01',
  document_name: 'Factura',
  status: 'issued',
  control_number: 'DTE-01-M001P001-000000000000007',
  generation_code: 'ABCD-1234',
  seal: '2026SELLO',
  issued_date: '2026-12-01',
  issued_time: '10:15:00',
  environment: '00',
  qr_url: null,
  contingency: false,
  issuer_name: 'Panadería Lorena S.A. de C.V.',
  issuer_trade_name: 'Lorena',
  issuer_nit: '06140101011010',
  issuer_nrc: '1234567',
  issuer_activity: 'Panadería',
  issuer_address: 'Calle 1, San Salvador',
  issuer_phone: '22222222',
  issuer_email: null,
  receiver_name: 'Consumidor final',
  receiver_document: null,
  receiver_nrc: null,
  lines: [
    {
      description: 'Pan francés',
      quantity: '5',
      unit_price: '0.15',
      discount: '0.00',
      total: '0.75'
    }
  ],
  totals: {
    not_subject: '0',
    exempt: '0',
    taxed: '0.75',
    discount: '0',
    subtotal: '0.75',
    vat: '0.09',
    vat_withheld: '0',
    vat_perceived: '0',
    total: '0.75',
    total_in_words: 'CERO 75/100 USD'
  },
  payments: [{ method: 'cash', amount: '1.00', reference: null, card_last4: null }],
  cash_received: '1.00',
  change_given: '0.25'
};

const SALE = {
  id: 'v1',
  code: 'VC-000007',
  document_type: '01',
  document_status: 'pending',
  customer_name: 'Consumidor final',
  total: '0.75',
  change_given: '0.25',
  control_number: null,
  settled: false,
  created_at: '2026-12-01T16:15:00Z'
} as PosSaleOut;

beforeEach(() => {
  vi.clearAllMocks();
});

it('arma el tiquete con el documento, la caja, el cajero, el total y el vuelto', () => {
  render(SaleTicket, { ticket: TICKET });
  expect(screen.getByText('Factura')).toBeTruthy();
  expect(screen.getByText('Lorena')).toBeTruthy();
  expect(screen.getByText('DTE-01-M001P001-000000000000007')).toBeTruthy();
  expect(screen.getByText('2026SELLO')).toBeTruthy();
  expect(screen.getByText('Ana Cajera')).toBeTruthy();
  expect(screen.getByText('IVA incluido')).toBeTruthy();
  expect(screen.getByTestId('ticket-total').textContent).toContain('$0.75');
  expect(screen.getByTestId('ticket-change').textContent).toContain('$0.25');
  expect(screen.queryByText('REIMPRESIÓN')).toBeNull();
  expect(screen.queryByRole('img')).toBeNull();
});

it('marca la reimpresión, el crédito fiscal y la contingencia', () => {
  render(SaleTicket, {
    ticket: {
      ...TICKET,
      reprint: true,
      document_type: '03',
      document_name: 'Comprobante de crédito fiscal',
      status: 'contingency',
      seal: null,
      contingency: true,
      receiver_name: 'Cafetería El Trigal',
      receiver_nrc: '7654321'
    },
    qr: 'data:image/png;base64,AAAA'
  });
  expect(screen.getByText('REIMPRESIÓN')).toBeTruthy();
  expect(screen.getByText('IVA 13 %')).toBeTruthy();
  expect(screen.getByText(/pendiente del sello de Hacienda/)).toBeTruthy();
  expect(screen.getByText('7654321')).toBeTruthy();
  expect(screen.getByRole('img', { name: /QR de consulta/ })).toBeTruthy();
});

it('imprime cuando el documento queda emitido y envía el correo', async () => {
  posSalesApi.sale.mockResolvedValue({ ...SALE, document_status: 'simulated', settled: true });
  posSalesApi.ticket.mockResolvedValue(TICKET);
  posSalesApi.email.mockResolvedValue({ recipients: ['cliente@correo.com'], status: 'pending' });
  render(SaleDone, { sale: SALE, onnext: vi.fn() });

  const print = screen.getByRole('button', { name: 'Imprimir tiquete' });
  expect((print as HTMLButtonElement).disabled).toBe(true);
  await waitFor(() => expect((print as HTMLButtonElement).disabled).toBe(false), {
    timeout: 4000
  });
  await fireEvent.click(print);
  await waitFor(() => expect(printTicket).toHaveBeenCalledWith(TICKET));

  await fireEvent.click(screen.getByRole('button', { name: 'Enviar por correo' }));
  await fireEvent.input(screen.getByLabelText('Correo del cliente'), {
    target: { value: 'cliente@correo.com' }
  });
  await fireEvent.click(screen.getByRole('button', { name: 'Enviar' }));
  await waitFor(() => expect(posSalesApi.email).toHaveBeenCalledWith('v1', ['cliente@correo.com']));
  expect(await screen.findByText('El documento se enviará a cliente@correo.com.')).toBeTruthy();
});

it('reimprime desde las ventas del turno solo con permiso', async () => {
  const issued = { ...SALE, document_status: 'issued', settled: true };
  posSalesApi.shiftSales.mockResolvedValue([issued]);
  posSalesApi.reprint.mockResolvedValue({ ...TICKET, reprint: true });
  const { unmount } = render(ShiftSales, { shiftId: 's1' });
  await screen.findByText(/VC-000007/);
  expect(screen.queryByRole('button', { name: /Reimprimir/ })).toBeNull();
  unmount();

  render(ShiftSales, { shiftId: 's1', canReprint: true });
  await fireEvent.click(
    await screen.findByRole('button', { name: 'Reimprimir el tiquete de VC-000007' })
  );
  await waitFor(() => expect(posSalesApi.reprint).toHaveBeenCalledWith('v1'));
  expect(printTicket).toHaveBeenCalledWith({ ...TICKET, reprint: true });
});
