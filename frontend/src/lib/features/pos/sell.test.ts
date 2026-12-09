import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';

const { posSalesApi, posApi } = vi.hoisted(() => ({
  posSalesApi: {
    catalog: vi.fn(),
    preview: vi.fn(),
    sell: vi.fn(),
    sale: vi.fn(),
    taxpayers: vi.fn(),
    createTaxpayer: vi.fn(),
    activities: vi.fn()
  },
  posApi: { supervisors: vi.fn() }
}));
vi.mock('#lib/api/pos.ts', () => ({ posSalesApi, posApi }));

import type { CatalogItem, PosSaleOut, PosShift, SalePreview } from '#lib/types/pos.ts';
import PaymentDialog from './PaymentDialog.svelte';
import SellPanel from './SellPanel.svelte';

const SHIFT = { id: 's1', branch_id: 'b1', status: 'open' } as PosShift;

const BREAD: CatalogItem = {
  inventory_item_id: 'i1',
  product_id: 7,
  variant_id: null,
  sku: 'PAN-001',
  name: 'Pan francés',
  sellable: '40',
  base_unit: 'u',
  next_expiry: null,
  units: [{ unit_id: 3, unit_name: 'Unidad', factor: '1', is_base: true, list_price: '0.15' }]
};

function preview(total: string, extra: Partial<SalePreview> = {}): SalePreview {
  return {
    document_type: '01',
    prices_include_vat: true,
    lines: [
      {
        product_name: 'Pan francés',
        unit_name: 'Unidad',
        quantity: '2',
        unit_price: '0.15',
        discount_percent: '0',
        line_total: total
      }
    ],
    subtotal: total,
    total_discount: '0.00',
    vat: '0.03',
    vat_withheld: '0.00',
    vat_perceived: '0.00',
    total,
    requires_authorization: false,
    authorization_reasons: [],
    ...extra
  };
}

const SOLD: PosSaleOut = {
  id: 'p1',
  number: 1,
  code: 'VC-000001',
  shift_id: 's1',
  register_id: 'r1',
  branch_id: 'b1',
  sale_id: 'o1',
  order_code: 'PED-1',
  customer_id: 'c1',
  customer_name: 'Consumidor final',
  document_id: 'd1',
  document_type: '01',
  document_status: 'pending',
  control_number: null,
  generation_code: null,
  total: '0.30',
  cash_received: '1.00',
  change_given: '0.70',
  settled: false,
  cashier_name: 'Ana',
  authorized_by_name: null,
  created_at: '2026-11-27T14:00:00Z',
  payments: [{ method: 'cash', amount: '0.30', reference: null, card_last4: null }]
};

beforeEach(() => {
  for (const fn of Object.values(posSalesApi)) fn.mockReset();
  posSalesApi.catalog.mockResolvedValue({ prices_include_vat: true, items: [BREAD] });
  posSalesApi.sale.mockResolvedValue({ ...SOLD, document_status: 'simulated', settled: true });
});

it('arma el carrito, calcula en el servidor, cobra en efectivo y muestra el vuelto', async () => {
  posSalesApi.preview.mockResolvedValue(preview('0.30'));
  posSalesApi.sell.mockResolvedValue(SOLD);
  render(SellPanel, { shift: SHIFT });

  const product = await screen.findByRole('button', { name: /Pan francés/ });
  await fireEvent.click(product);
  await fireEvent.click(product);
  await waitFor(() => expect(posSalesApi.preview).toHaveBeenCalled());
  const [lines, customer] = posSalesApi.preview.mock.calls.at(-1)!;
  expect(lines).toEqual([{ product_id: 7, variant_id: null, unit_id: 3, quantity: '2' }]);
  expect(customer).toBeNull();
  await fireEvent.click(await screen.findByRole('button', { name: 'Cobrar $0.30' }));

  const dialog = await screen.findByRole('dialog', { name: 'Cobrar' });
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Sumar $1' }));
  expect(within(dialog).getByTestId('pay-change')).toHaveTextContent('$0.70');
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Confirmar venta' }));
  await waitFor(() => expect(posSalesApi.sell).toHaveBeenCalledTimes(1));
  expect(posSalesApi.sell.mock.calls[0]![0]).toMatchObject({
    customer_id: null,
    payments: [{ method: 'cash', amount: '1.00' }],
    approval: null
  });
  expect(await screen.findByText('Venta registrada')).toBeInTheDocument();
  expect(screen.getByTestId('done-change')).toHaveTextContent('$0.70');
});

it('el descuento por línea va al servidor, se valida y avisa si necesita supervisor', async () => {
  posSalesApi.preview.mockResolvedValue(preview('0.15'));
  render(SellPanel, { shift: SHIFT });
  await fireEvent.click(await screen.findByRole('button', { name: /Pan francés/ }));
  // El descuento se abre a pedido para no recargar la línea.
  expect(screen.queryByLabelText('Descuento de Pan francés en porcentaje')).toBeNull();
  await fireEvent.click(screen.getByRole('button', { name: 'Descuento' }));
  const discount = await screen.findByLabelText('Descuento de Pan francés en porcentaje');

  await fireEvent.input(discount, { target: { value: '150' } });
  expect(await screen.findByText(/va de 0 a 100 %/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Cobrar' })).toBeDisabled();

  posSalesApi.preview.mockResolvedValue(
    preview('0.12', { requires_authorization: true, total_discount: '0.03' })
  );
  await fireEvent.input(discount, { target: { value: '20' } });
  await waitFor(() =>
    expect(posSalesApi.preview.mock.calls.at(-1)![0]).toEqual([
      { product_id: 7, variant_id: null, unit_id: 3, quantity: '1', discount_percent: '20' }
    ])
  );
  expect(await screen.findByTestId('needs-supervisor')).toBeInTheDocument();
  // El subtotal del servidor ya es neto: la caja muestra el bruto antes del descuento.
  expect(screen.getByTestId('sale-gross')).toHaveTextContent('$0.15');
  expect(screen.getByRole('button', { name: 'Cobrar $0.12' })).toBeEnabled();
});

it('el escáner agrega el producto con Enter', async () => {
  posSalesApi.preview.mockResolvedValue(preview('0.15'));
  render(SellPanel, { shift: SHIFT });
  const search = await screen.findByLabelText('Buscar producto o escanear');
  await fireEvent.input(search, { target: { value: '7401234567890' } });
  await fireEvent.keyDown(search, { key: 'Enter' });
  await waitFor(() => expect(posSalesApi.catalog).toHaveBeenCalledWith('7401234567890'));
  expect(await screen.findByLabelText('Cantidad de Pan francés')).toHaveValue('1');
});

it('la tarjeta pide autorización y últimos dígitos y no da vuelto', async () => {
  const onpay = vi.fn();
  render(PaymentDialog, {
    open: true,
    total: '10.00',
    branchId: 'b1',
    requiresAuthorization: false,
    saving: false,
    error: null,
    onclose: vi.fn(),
    onpay
  });
  await fireEvent.click(screen.getByRole('button', { name: 'Tarjeta' }));
  const card = screen.getByRole('region', { name: 'Tarjeta' });
  const [amount, reference, last4] = within(card).getAllByRole('textbox');
  await fireEvent.input(amount!, { target: { value: '12.00' } });
  expect(screen.getByText(/no pueden pasar del total/)).toBeInTheDocument();
  await fireEvent.input(amount!, { target: { value: '10.00' } });
  const confirm = screen.getByRole('button', { name: 'Confirmar venta' });
  expect(confirm).toBeDisabled();
  await fireEvent.input(reference!, { target: { value: 'AUT-1234' } });
  await fireEvent.input(last4!, { target: { value: '4242' } });
  expect(confirm).toBeEnabled();
  await fireEvent.click(confirm);
  expect(onpay).toHaveBeenCalledWith(
    [{ method: 'card', amount: '10.00', reference: 'AUT-1234', card_last4: '4242' }],
    null
  );
});

it('el buscador de contribuyentes pide dos caracteres y distingue «sin resultados»', async () => {
  const { default: TaxpayerPicker } = await import('./TaxpayerPicker.svelte');
  const onselect = vi.fn();
  render(TaxpayerPicker, { open: true, onclose: vi.fn(), onselect });
  const button = screen.getByRole('button', { name: 'Buscar' });
  const input = screen.getByPlaceholderText('NIT, NRC o nombre');
  expect(button).toBeDisabled();
  await fireEvent.input(input, { target: { value: 'X' } });
  expect(button).toBeDisabled();

  posSalesApi.taxpayers.mockResolvedValue([]);
  await fireEvent.input(input, { target: { value: 'Zeta' } });
  await fireEvent.click(button);
  expect(
    await screen.findByText(/No hay contribuyentes activos que coincidan con «Zeta»/)
  ).toBeInTheDocument();

  const acme = {
    id: 't1',
    code: 'CLI-1',
    name: 'Acme, S.A. de C.V.',
    document_number: '06140101001010',
    nrc: '1234-5'
  };
  posSalesApi.taxpayers.mockResolvedValue([acme]);
  await fireEvent.input(input, { target: { value: 'Acme' } });
  await fireEvent.click(button);
  await fireEvent.click(await screen.findByRole('button', { name: /Acme, S\.A\. de C\.V\./ }));
  expect(onselect).toHaveBeenCalledWith(acme);
});

it('un descuento sobre el tope exige al supervisor y su PIN antes de cobrar', async () => {
  posApi.supervisors.mockResolvedValue([{ id: 'u-sup', name: 'Marta Ruiz' }]);
  const onpay = vi.fn();
  render(PaymentDialog, {
    open: true,
    total: '4.05',
    branchId: 'b1',
    requiresAuthorization: true,
    saving: false,
    error: null,
    onclose: vi.fn(),
    onpay
  });
  await fireEvent.click(screen.getByRole('button', { name: 'Exacto' }));
  const confirm = screen.getByRole('button', { name: 'Confirmar venta' });
  expect(await screen.findByText(/pasa tu tope de descuento/)).toBeInTheDocument();
  expect(confirm).toBeDisabled();
  await waitFor(() => expect(posApi.supervisors).toHaveBeenCalledWith('b1'));
  await fireEvent.input(await screen.findByLabelText('PIN del supervisor'), {
    target: { value: '482915' }
  });
  expect(confirm).toBeEnabled();
  await fireEvent.click(confirm);
  expect(onpay).toHaveBeenCalledWith([{ method: 'cash', amount: '4.05' }], {
    supervisor_id: 'u-sup',
    pin: '482915'
  });
});

it('muestra la foto, filtra por categoría y marca lo que ya va en el carrito', async () => {
  const CAKE: CatalogItem = {
    ...BREAD,
    inventory_item_id: 'i2',
    product_id: 8,
    sku: 'PAS-001',
    name: 'Pastel de chocolate',
    image_url: 'https://images.example.com/pastel.jpg',
    category: 'Pasteles'
  };
  posSalesApi.catalog.mockResolvedValue({
    prices_include_vat: true,
    items: [{ ...BREAD, category: 'Pan' }, CAKE]
  });
  posSalesApi.preview.mockResolvedValue(preview('0.15'));
  const { container } = render(SellPanel, { shift: SHIFT });

  const cake = await screen.findByRole('button', { name: 'Agregar Pastel de chocolate' });
  expect(cake.querySelector('img')?.getAttribute('src')).toBe(CAKE.image_url);
  // Sin foto, la tarjeta muestra la inicial.
  expect(screen.getByRole('button', { name: 'Agregar Pan francés' }).textContent).toContain('P');

  await fireEvent.click(screen.getByRole('button', { name: /^Pasteles/ }));
  expect(screen.queryByRole('button', { name: 'Agregar Pan francés' })).toBeNull();
  await fireEvent.click(screen.getByRole('button', { name: /^Todo/ }));

  await fireEvent.click(screen.getByRole('button', { name: 'Agregar Pan francés' }));
  await fireEvent.click(screen.getByRole('button', { name: 'Agregar Pan francés' }));
  expect(screen.getByTestId('in-cart').textContent).toBe('2');
  // En el teléfono, la barra fija resume la venta y abre el carrito.
  const bar = await screen.findByRole('button', { name: /2 artículos/ });
  await fireEvent.click(bar);
  expect(container.querySelector('aside')?.className).toContain('fixed');
});

it('no deja pasar de lo que hay en la vitrina y quita la línea al llegar a 0', async () => {
  posSalesApi.catalog.mockResolvedValue({
    prices_include_vat: true,
    items: [{ ...BREAD, name: 'Pastel de chocolate', sellable: '2' }]
  });
  posSalesApi.preview.mockResolvedValue(preview('36.00'));
  render(SellPanel, { shift: SHIFT });

  const card = await screen.findByRole('button', { name: 'Agregar Pastel de chocolate' });
  await fireEvent.click(card);
  await fireEvent.click(card);
  // Con las 2 en la venta, la tarjeta y el «+» se apagan.
  const full = screen.getByRole('button', {
    name: 'Pastel de chocolate: ya está todo en la venta'
  });
  expect(full).toBeDisabled();
  expect(
    screen.getAllByRole('button', { name: 'Una más de Pastel de chocolate' })[0]
  ).toBeDisabled();

  // Escribir más que lo disponible se topa y avisa.
  const input = screen.getAllByLabelText('Cantidad de Pastel de chocolate')[0]!;
  await fireEvent.input(input, { target: { value: '5' } });
  expect(input).toHaveValue('2');
  expect(screen.getByRole('status')).toHaveTextContent(
    'Solo hay 2 disponibles de Pastel de chocolate.'
  );

  // «−» hasta 0 saca la línea del carrito.
  const minus = () =>
    screen.getAllByRole('button', { name: 'Una menos de Pastel de chocolate' })[0]!;
  await fireEvent.click(minus());
  await fireEvent.click(minus());
  expect(screen.queryByLabelText('Cantidad de Pastel de chocolate')).toBeNull();
  expect(screen.getByRole('button', { name: 'Agregar Pastel de chocolate' })).toBeEnabled();
});

it('escribir 0 en la cantidad quita la línea al terminar', async () => {
  posSalesApi.preview.mockResolvedValue(preview('0.15'));
  render(SellPanel, { shift: SHIFT });
  await fireEvent.click(await screen.findByRole('button', { name: 'Agregar Pan francés' }));
  const input = screen.getAllByLabelText('Cantidad de Pan francés')[0]!;
  await fireEvent.input(input, { target: { value: '0' } });
  await fireEvent.change(input);
  expect(screen.queryByLabelText('Cantidad de Pan francés')).toBeNull();
});

it('con muchas categorías muestra flechas y la rueda desplaza la fila a los lados', async () => {
  posSalesApi.catalog.mockResolvedValue({
    prices_include_vat: true,
    items: ['Pan', 'Pasteles', 'Galletas', 'Bebidas'].map((category, index) => ({
      ...BREAD,
      inventory_item_id: `item-${index}`,
      name: `Producto ${index}`,
      category
    }))
  });
  posSalesApi.preview.mockResolvedValue(preview('0.15'));
  render(SellPanel, { shift: SHIFT });

  const strip = await screen.findByRole('group', { name: 'Categorías' });
  Object.defineProperty(strip, 'clientWidth', { configurable: true, value: 300 });
  Object.defineProperty(strip, 'scrollWidth', { configurable: true, value: 900 });
  strip.scrollBy = vi.fn();
  await fireEvent.scroll(strip);

  expect(screen.queryByRole('button', { name: 'Ver categorías anteriores' })).toBeNull();
  await fireEvent.click(screen.getByRole('button', { name: 'Ver más categorías' }));
  expect(strip.scrollBy).toHaveBeenCalledWith({ left: 240, behavior: 'smooth' });

  await fireEvent.wheel(strip, { deltaY: 120 });
  expect(strip.scrollLeft).toBe(120);
  expect(await screen.findByRole('button', { name: 'Ver categorías anteriores' })).toBeTruthy();
});

it('al agregar un producto vuelve al buscador sin subir la página', async () => {
  posSalesApi.preview.mockResolvedValue(preview('0.15'));
  render(SellPanel, { shift: SHIFT });
  const focus = vi.spyOn(HTMLInputElement.prototype, 'focus');

  await fireEvent.click(await screen.findByRole('button', { name: 'Agregar Pan francés' }));

  expect(focus).toHaveBeenCalledWith({ preventScroll: true });
  focus.mockRestore();
});
