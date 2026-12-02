import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';

const { salesReceivablesApi } = vi.hoisted(() => ({
  salesReceivablesApi: {
    account: vi.fn(),
    annul: vi.fn(),
    apply: vi.fn(),
    register: vi.fn(),
    credit: vi.fn(),
    refund: vi.fn(),
    annulRefund: vi.fn()
  }
}));
vi.mock('#lib/api/sales-receivables.ts', () => ({ salesReceivablesApi }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({
  branch: { id: 'branch-1', branches: [{ id: 'branch-1', name: 'Matriz' }] }
}));

import type { CustomerAccount, Receipt } from '#lib/types/sales-receivables.ts';
import CustomerAccountView from './CustomerAccount.svelte';

const RECEIPT: Receipt = {
  id: 'r-1',
  code: 'RC-000001',
  number: 1,
  branch_id: 'branch-1',
  customer_id: 'cust-1',
  received_on: '2026-11-20',
  total: '150.00',
  unapplied: '37.00',
  notes: null,
  status: 'issued',
  payments: [{ method: 'transfer', amount: '150.00', reference: 'TRF-9' }],
  applications: [
    {
      document_id: 'doc-1',
      control_number: 'DTE-03-M001P001-000000000000001',
      amount: '113.00',
      applied_on: '2026-11-20',
      document_invalidated: false
    }
  ],
  annul_reason: null,
  annulled_at: null,
  created_at: '2026-11-20T16:00:00Z'
};

function account(overrides: Partial<CustomerAccount> = {}): CustomerAccount {
  return {
    customer: {
      id: 'cust-1',
      code: 'CLI-1',
      name: 'Cafetería El Trigal',
      credit_days: 30,
      credit_limit: '1000.00'
    },
    balance: '50.00',
    overdue: '50.00',
    credit: '37.00',
    aging: { current: '0', '1_30': '50.00', '31_60': '0', '61_90': '0', over_90: '0' },
    documents: [
      {
        id: 'doc-2',
        document_type: '06',
        control_number: 'DTE-06-M001P001-000000000000001',
        issued_on: '2026-10-01',
        due_on: '2026-10-31',
        payable: '50.00',
        credited: '0.00',
        applied: '0.00',
        balance: '50.00',
        bucket: '1_30',
        overdue: true,
        invalidated: false,
        sale_id: 'sale-1',
        sale_code: 'PED-1',
        customer_id: 'cust-1',
        withholding: '0.00',
        certificate: null
      }
    ],
    receipts: [RECEIPT],
    ...overrides
  };
}

beforeEach(() => {
  for (const fn of Object.values(salesReceivablesApi)) fn.mockReset();
  // El panel de crédito carga aparte; aquí basta con que no falle.
  salesReceivablesApi.credit.mockReturnValue(new Promise(() => {}));
});

it('muestra saldos, antigüedad y recibos, y anula con motivo', async () => {
  salesReceivablesApi.account.mockResolvedValue(account());
  salesReceivablesApi.annul.mockResolvedValue({ ...RECEIPT, status: 'annulled' });
  render(CustomerAccountView, { customerId: 'cust-1', canCollect: true });

  expect(await screen.findByText('Cafetería El Trigal')).toBeInTheDocument();
  expect(screen.getByText('Saldo a favor $37.00')).toBeInTheDocument();
  expect(screen.getByText(/Transferencia \$150.00 \(TRF-9\)/)).toBeInTheDocument();
  await fireEvent.click(screen.getByRole('button', { name: 'Anular' }));
  const confirm = screen.getByRole('button', { name: 'Anular recibo' });
  expect(confirm).toBeDisabled();
  await fireEvent.input(screen.getByLabelText('Motivo de la anulación'), {
    target: { value: 'Transferencia rechazada' }
  });
  await fireEvent.click(confirm);
  expect(salesReceivablesApi.annul).toHaveBeenCalledWith('r-1', 'Transferencia rechazada');
  expect(await screen.findByText(/Se anuló el recibo RC-000001/)).toBeInTheDocument();
});

it('aplica el saldo a favor a un documento abierto', async () => {
  salesReceivablesApi.account.mockResolvedValue(account());
  salesReceivablesApi.apply.mockResolvedValue({ ...RECEIPT, unapplied: '0.00' });
  render(CustomerAccountView, { customerId: 'cust-1', canCollect: true });

  await fireEvent.click(await screen.findByRole('button', { name: 'Aplicar saldo a favor' }));
  await fireEvent.input(
    screen.getByLabelText('Saldo a favor aplicado a DTE-06-M001P001-000000000000001'),
    { target: { value: '37' } }
  );
  await fireEvent.click(screen.getByRole('button', { name: 'Aplicar $37.00' }));
  expect(salesReceivablesApi.apply).toHaveBeenCalledWith('r-1', [
    { document_id: 'doc-2', amount: '37.00' }
  ]);
});

it('sin permiso de cobro solo consulta, y avisa si falla la carga', async () => {
  salesReceivablesApi.account.mockResolvedValue(account());
  render(CustomerAccountView, { customerId: 'cust-1', canCollect: false });
  await screen.findByText('Cafetería El Trigal');
  expect(screen.queryByRole('button', { name: 'Registrar cobro' })).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Anular' })).not.toBeInTheDocument();

  salesReceivablesApi.account.mockRejectedValue(new Error('down'));
  render(CustomerAccountView, { customerId: 'cust-2', canCollect: true });
  expect(await screen.findByText('No se pudo cargar el estado de cuenta.')).toBeInTheDocument();
});

it('reintegra el saldo a favor con referencia y motivo', async () => {
  salesReceivablesApi.account.mockResolvedValue(account());
  salesReceivablesApi.refund.mockResolvedValue({
    ...RECEIPT,
    unapplied: '0.00',
    refunds: [
      {
        id: 'ri-1',
        code: 'RI-000001',
        refunded_on: '2026-11-25',
        amount: '37.00',
        method: 'transfer',
        reference: 'TRF-R1',
        reason: 'Devolución de mercadería',
        status: 'issued',
        annul_reason: null,
        annulled_at: null
      }
    ]
  });
  render(CustomerAccountView, { customerId: 'cust-1', canCollect: true });

  await fireEvent.click(await screen.findByRole('button', { name: 'Reintegrar' }));
  const form = screen.getByRole('form', { name: 'Reintegro del recibo RC-000001' });
  expect(screen.getByLabelText('Monto del reintegro')).toHaveValue(37);
  await fireEvent.change(screen.getByLabelText('Forma de reintegro'), {
    target: { value: 'transfer' }
  });
  await fireEvent.input(screen.getByLabelText('Motivo del reintegro'), {
    target: { value: 'Devolución de mercadería' }
  });
  expect(screen.getByText('Indica la referencia del reintegro.')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Reintegrar $37.00' })).toBeDisabled();
  await fireEvent.input(screen.getByLabelText('Número de transferencia'), {
    target: { value: 'TRF-R1' }
  });
  await fireEvent.submit(form);

  const [receiptId, payload] = salesReceivablesApi.refund.mock.calls[0] ?? [];
  expect(receiptId).toBe('r-1');
  expect(payload).toMatchObject({
    amount: '37.00',
    method: 'transfer',
    reference: 'TRF-R1',
    reason: 'Devolución de mercadería'
  });
  expect(payload.idempotency_key).toMatch(/^ri-/);
  expect(
    await screen.findByText('Se registró el reintegro RI-000001 por $37.00.')
  ).toBeInTheDocument();
});

it('muestra el saldo liberado y anula un reintegro con motivo', async () => {
  salesReceivablesApi.account.mockResolvedValue(
    account({
      receipts: [
        {
          ...RECEIPT,
          unapplied: '0.00',
          released: '37.00',
          refunds: [
            {
              id: 'ri-1',
              code: 'RI-000001',
              refunded_on: '2026-11-25',
              amount: '37.00',
              method: 'cash',
              reference: null,
              reason: 'Devolución de mercadería',
              status: 'issued',
              annul_reason: null,
              annulled_at: null
            }
          ]
        }
      ]
    })
  );
  salesReceivablesApi.annulRefund.mockResolvedValue(RECEIPT);
  render(CustomerAccountView, { customerId: 'cust-1', canCollect: true });

  expect(await screen.findByText(/Volvió al recibo \$37.00/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Reintegrar' })).not.toBeInTheDocument();
  await fireEvent.click(screen.getByRole('button', { name: 'Anular reintegro' }));
  const confirm = screen.getByRole('button', { name: 'Confirmar anulación' });
  expect(confirm).toBeDisabled();
  await fireEvent.input(screen.getByLabelText('Motivo de la anulación del reintegro'), {
    target: { value: 'El cliente no retiró el efectivo' }
  });
  await fireEvent.click(confirm);
  expect(salesReceivablesApi.annulRefund).toHaveBeenCalledWith(
    'ri-1',
    'El cliente no retiró el efectivo'
  );
  expect(await screen.findByText(/Se anuló el reintegro RI-000001/)).toBeInTheDocument();
});

it('oculta los documentos cobrados hasta pedir «Todos» y marca el atraso', async () => {
  const base = account();
  const paid = {
    ...base.documents[0]!,
    id: 'doc-3',
    control_number: 'DTE-PAGADO',
    balance: '0.00',
    overdue: false
  };
  salesReceivablesApi.account.mockResolvedValue({ ...base, documents: [...base.documents, paid] });
  render(CustomerAccountView, { customerId: 'cust-1', canCollect: false });

  expect((await screen.findAllByText('DTE-06-M001P001-000000000000001')).length).toBeGreaterThan(0);
  expect(screen.queryByText('DTE-PAGADO')).not.toBeInTheDocument();
  expect(screen.getAllByText(/días de atraso/).length).toBeGreaterThan(0);
  expect(screen.getByRole('link', { name: /Cuentas por cobrar/ })).toHaveAttribute(
    'href',
    '/sales/receivables'
  );

  await fireEvent.click(screen.getByRole('button', { name: /Todos/ }));
  expect(screen.getAllByText('DTE-PAGADO').length).toBeGreaterThan(0);
});
