import { describe, expect, it } from 'vitest';
import { receiptOptions, receiptTitle } from './receipts';

const documents = [
  { id: 'policy', title: 'Póliza de seguro', category_code: 'insurance_policy' },
  { id: 'card', title: 'Tarjeta de circulación', category_code: 'circulation_card' },
  { id: 'ticket', title: 'Ticket gasolinera', category_code: 'fuel_receipt' },
  { id: 'brakes', title: 'Factura frenos', category_code: 'maintenance_invoice' },
  { id: 'photo', title: 'Foto del recibo', category_code: 'other' },
  { id: 'unknown', title: 'Sin categoría', category_code: null }
];

const ids = (items: { id: string }[]) => items.map((item) => item.id);

describe('receiptOptions', () => {
  it('ofrece en combustible solo sus comprobantes y los de «Otros»', () => {
    expect(ids(receiptOptions(documents, 'fuel'))).toEqual(['ticket', 'photo']);
  });

  it('ofrece en el taller solo sus facturas y los de «Otros»', () => {
    expect(ids(receiptOptions(documents, 'maintenance'))).toEqual(['brakes', 'photo']);
  });

  it('nunca ofrece los documentos legales del vehículo en un costo', () => {
    expect(ids(receiptOptions(documents, 'cost'))).toEqual(['ticket', 'brakes', 'photo']);
  });

  it('conserva el documento ya ligado aunque sea de otra categoría', () => {
    expect(ids(receiptOptions(documents, 'fuel', 'policy'))).toEqual(['policy', 'ticket', 'photo']);
  });

  it('queda vacío si el vehículo no tiene comprobantes', () => {
    expect(receiptOptions(documents.slice(0, 2), 'fuel')).toEqual([]);
  });
});

describe('receiptTitle', () => {
  it('usa el nombre del archivo sin la extensión', () => {
    expect(receiptTitle('ticket-gasolinera.jpg', 'fuel')).toBe('ticket-gasolinera');
  });

  it('usa el nombre de la categoría si el archivo no tiene nombre', () => {
    expect(receiptTitle('.png', 'maintenance')).toBe('Factura de mantenimiento');
  });
});
