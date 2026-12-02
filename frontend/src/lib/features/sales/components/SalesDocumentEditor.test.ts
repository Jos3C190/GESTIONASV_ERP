import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';
import { permissions } from '#lib/stores/permissions.svelte.ts';
import SalesDocumentEditor from './SalesDocumentEditor.svelte';
import {
  formatDay,
  formatMoney,
  formatQuantity,
  statusLabel
} from '#lib/features/sales/quotation-labels.ts';

const { salesApi, customersApi } = vi.hoisted(() => ({
  salesApi: {
    catalog: vi.fn(),
    quotationSettings: vi.fn(),
    previewQuotation: vi.fn(),
    previewOrder: vi.fn(),
    createQuotation: vi.fn(),
    quotation: vi.fn()
  },
  customersApi: { list: vi.fn() }
}));
vi.mock('#lib/api/sales.ts', () => ({ salesApi }));
vi.mock('#lib/api/customers.ts', () => ({ customersApi }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({
  branch: {
    id: 'branch-1',
    branches: [{ id: 'branch-1', name: 'Centro', code: 'C', is_active: true }]
  }
}));

const CUSTOMER = {
  id: 'customer-1',
  code: 'CLI-001',
  name: 'Clínica San Rafael',
  receivable_documents: ['01'],
  price_list_name: 'Mostrador'
};
const ITEM = {
  product_id: 7,
  variant_id: null,
  inventory_item_id: 'item-7',
  sku: 'PRD-007',
  name: 'Harina fortificada',
  base_unit_id: 1,
  base_unit_name: 'Unidad',
  units: [
    {
      unit_id: 1,
      name: 'Unidad',
      factor: '1',
      packaging_definition_id: null,
      packaging_version: null
    }
  ]
};

beforeEach(() => {
  permissions.set(['sales_quotations:manage'], false);
  customersApi.list.mockReset().mockResolvedValue({ items: [CUSTOMER] });
  salesApi.catalog.mockReset().mockResolvedValue([ITEM]);
  salesApi.quotationSettings.mockReset().mockResolvedValue({ quotation_validity_days: 15 });
  salesApi.previewQuotation.mockReset().mockResolvedValue({
    document_type: '01',
    costs_visible: false,
    requires_authorization: true,
    authorization_reasons: [
      { code: 'discount_above_limit', message: 'El descuento supera el tope de tu rol.' }
    ],
    total_taxed: '22.60',
    total_exempt: '0.00',
    total_not_subject: '0.00',
    total_discount: '0.00',
    vat: '2.60',
    vat_perceived: '0.00',
    vat_withheld: '0.00',
    total: '22.60',
    total_in_words: 'VEINTIDÓS 60/100 DÓLARES',
    lines: [
      {
        list_price: '10.00000000',
        unit_price: '10.00000000',
        price_overridden: false,
        discount_percent: '0.00',
        suggested_discount_percent: '0.00',
        suggested_discount_source: 'none',
        margin_percent: null,
        line_total: '22.60000000',
        authorization_reasons: []
      }
    ]
  });
});

/** Elige en un buscador: lo abre y toca la opción. */
async function pick(name: string, option: RegExp) {
  await fireEvent.focus(await screen.findByRole('combobox', { name }));
  await fireEvent.click(screen.getByRole('option', { name: option }));
}

async function fillDraft() {
  render(SalesDocumentEditor, {});
  await pick('Cliente', /Clínica San Rafael/);
  await pick('Producto 1', /Harina fortificada/);
}

it('calcula en el servidor y muestra el total y el aviso de autorización', async () => {
  await fillDraft();
  await waitFor(() => expect(salesApi.previewQuotation).toHaveBeenCalled(), { timeout: 2000 });
  const body = salesApi.previewQuotation.mock.calls.at(-1)![0];
  expect(body).toMatchObject({
    branch_id: 'branch-1',
    customer_id: 'customer-1',
    document_type: null,
    lines: [
      { product_id: 7, unit_id: 1, quantity: '1', discount_percent: null, manual_price: null }
    ]
  });
  expect(await screen.findAllByText('$22.60')).toHaveLength(3);
  expect(screen.getByText(/Por autorizar/)).toBeInTheDocument();
  expect(screen.getByText('Vacío: 15 días desde hoy.')).toBeInTheDocument();
});

it('el precio manual solo aparece con permiso para cambiar precios', async () => {
  await fillDraft();
  expect(screen.queryByText('Precio manual')).not.toBeInTheDocument();
  permissions.set(['sales_quotations:manage', 'sales_prices:override'], false);
  render(SalesDocumentEditor, {});
  expect(await screen.findByText('Precio manual')).toBeInTheDocument();
});

it('formatea montos, fechas, cantidades y estados en es-SV', () => {
  expect(formatMoney('1250')).toBe('$1,250.00');
  expect(formatDay('2026-11-16')).toBe('16/11/2026');
  expect(formatQuantity('2.000000')).toBe('2');
  expect(statusLabel({ status: 'issued', expired: true })).toBe('Vencida');
  expect(statusLabel({ status: 'pending_authorization', expired: false })).toBe('Por autorizar');
});

it('el pedido pide fecha y lugar de entrega y calcula con la vista previa del pedido', async () => {
  salesApi.previewOrder = vi.fn().mockResolvedValue({
    document_type: '01',
    costs_visible: false,
    requires_authorization: false,
    authorization_reasons: [],
    total_taxed: '11.30',
    total_exempt: '0.00',
    total_not_subject: '0.00',
    total_discount: '0.00',
    vat: '1.30',
    vat_perceived: '0.00',
    vat_withheld: '0.00',
    total: '11.30',
    total_in_words: 'ONCE 30/100 DÓLARES',
    lines: [
      {
        list_price: '10.00000000',
        unit_price: '10.00000000',
        price_overridden: false,
        discount_percent: '0.00',
        suggested_discount_percent: '0.00',
        suggested_discount_source: 'none',
        margin_percent: null,
        line_total: '11.30000000',
        quantity_base: '1.000000',
        base_unit_name: 'Unidad',
        available_base: '0.000000',
        authorization_reasons: []
      }
    ]
  });
  render(SalesDocumentEditor, { kind: 'order' });
  expect(await screen.findByText('Fecha comprometida')).toBeInTheDocument();
  expect(screen.queryByText('Válida hasta')).not.toBeInTheDocument();
  await pick('Cliente', /Clínica San Rafael/);
  await pick('Producto 1', /Harina fortificada/);
  await waitFor(() => expect(salesApi.previewOrder).toHaveBeenCalled(), { timeout: 2000 });
  expect(salesApi.previewOrder.mock.calls.at(-1)![0]).toMatchObject({
    delivery_mode: 'pickup',
    delivery_address_id: null
  });
  expect(await screen.findByText(/Disponible en la sucursal: 0/)).toBeInTheDocument();
});

it('el pedido de cambio fija el cliente, avisa del cambio y envía la devolución', async () => {
  salesApi.previewOrder = vi.fn().mockResolvedValue(previewWith({}));
  render(SalesDocumentEditor, {
    kind: 'order',
    exchange: {
      returnId: 'return-1',
      code: 'DEV-20261125-ABCD',
      customerId: 'customer-1',
      branchId: 'branch-1'
    }
  });
  expect(await screen.findByText('Cambio de producto')).toBeInTheDocument();
  expect(screen.getByText('DEV-20261125-ABCD')).toBeInTheDocument();
  const customer = screen.getByRole('combobox', { name: 'Cliente' });
  expect(customer).toBeDisabled();
  expect(customer).toHaveValue('Clínica San Rafael');
  await pick('Producto 1', /Harina fortificada/);
  await waitFor(() => expect(salesApi.previewOrder).toHaveBeenCalled(), { timeout: 2000 });
  expect(salesApi.previewOrder.mock.calls.at(-1)![0]).toMatchObject({
    customer_id: 'customer-1',
    exchange_return_id: 'return-1'
  });
});

function previewWith(line: Record<string, unknown>) {
  return {
    document_type: '01',
    costs_visible: false,
    requires_authorization: false,
    authorization_reasons: [],
    total_taxed: '9.04',
    total_exempt: '0.00',
    total_not_subject: '0.00',
    total_discount: '1.00',
    vat: '1.04',
    vat_perceived: '0.00',
    vat_withheld: '0.00',
    total: '9.04',
    total_in_words: 'NUEVE 04/100 DÓLARES',
    lines: [
      {
        list_price: '10.00000000',
        unit_price: '10.00000000',
        price_overridden: false,
        discount_percent: '20.00',
        suggested_discount_percent: '20.00',
        suggested_discount_source: 'promotion',
        margin_percent: null,
        line_total: '9.04000000',
        authorization_reasons: [],
        ...line
      }
    ]
  };
}

it('con promoción bloquea el descuento de la línea y el global', async () => {
  salesApi.previewQuotation.mockResolvedValue(previewWith({}));
  await fillDraft();
  expect(
    await screen.findByText('Hay productos en promoción: el documento no admite descuento global.')
  ).toBeInTheDocument();
  expect(screen.getByLabelText('Descuento (%)')).toBeDisabled();
  expect(screen.getByLabelText(/Descuento global/)).toBeDisabled();
});

it('una línea bajo el costo del kardex muestra el aviso y no deja guardar', async () => {
  salesApi.previewQuotation.mockResolvedValue(
    previewWith({
      suggested_discount_source: 'none',
      authorization_reasons: [
        { code: 'below_cost', message: 'Queda por debajo del costo: no se puede vender así.' }
      ]
    })
  );
  await fillDraft();
  expect(await screen.findByText(/Hay líneas por debajo del costo del kardex/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Guardar borrador' })).toBeDisabled();
});
