import { describe, expect, it } from 'vitest';
import {
  draftPayload,
  draftProblem,
  emptyDraft,
  fuelContributions,
  splitTotal,
  supplierIdentity,
  type FiscalDraft
} from './fiscal';

function draft(changes: Partial<FiscalDraft> = {}): FiscalDraft {
  return {
    ...emptyDraft('2026-12-08'),
    enabled: true,
    number: '4521',
    supplier_name: 'Gasolinera Los Próceres, S.A. de C.V.',
    supplier_id: '1234',
    exempt: '3.00',
    taxed: '33.63',
    vat: '4.37',
    ...changes
  };
}

describe('CCF de un gasto de flota', () => {
  it('FOVIAL y COTRANS son $0.30 por galón', () => {
    expect(fuelContributions('37.854')).toBe('3.00');
    expect(fuelContributions('')).toBe('0.00');
  });

  it('separa el total en gravado sin IVA e IVA, aparte de lo no sujeto', () => {
    expect(splitTotal('41.00', '3.00')).toEqual({ taxed: '33.63', vat: '4.37' });
    expect(splitTotal('113', '0')).toEqual({ taxed: '100.00', vat: '13.00' });
    expect(splitTotal('3', '3')).toBeNull();
  });

  it('sin marcar no exige nada ni envía documento', () => {
    expect(draftProblem(emptyDraft('2026-12-08'), '41')).toBeNull();
    expect(draftPayload(emptyDraft('2026-12-08'))).toBeNull();
  });

  it('dice qué falta o no cuadra', () => {
    expect(draftProblem(draft(), '41.00')).toBeNull();
    expect(draftProblem(draft({ number: ' ' }), '41')).toBe('Indica el número del CCF.');
    expect(draftProblem(draft({ document_class: '4' }), '41')).toBe(
      'Un DTE lleva número de control y sello de recepción.'
    );
    expect(draftProblem(draft({ supplier_id: '' }), '41')).toBe(
      'Indica el proveedor como aparece en el CCF.'
    );
    expect(draftProblem(draft(), '42.00')).toBe(
      'No sujeto, gravado e IVA suman 41.00; el gasto es de 42.00.'
    );
    expect(draftProblem(draft({ vat: '4.40', exempt: '2.97' }), '41')).toBe(
      'El IVA debe ser el 13 % del gravado.'
    );
  });

  it('envía el DTE con control y sello, y el de imprenta sin ellos', () => {
    expect(draftPayload(draft({ control_number: 'x', seal: 'y' }))).toMatchObject({
      document_class: 1,
      control_number: null,
      seal: null,
      exempt: '3.00'
    });
    expect(
      draftPayload(draft({ document_class: '4', control_number: ' DTE-03 ', seal: 'S' }))
    ).toMatchObject({ document_class: 4, control_number: 'DTE-03', seal: 'S' });
  });

  it('propone el proveedor con su NRC, o su NIT si no tiene', () => {
    expect(
      supplierIdentity({ id: 1, code: 'P1', name: 'Puma', legal_name: 'Puma, S.A.', nrc: '1234' })
    ).toEqual({ supplier_name: 'Puma, S.A.', supplier_id_type: 'nrc', supplier_id: '1234' });
    expect(supplierIdentity({ id: 2, code: 'P2', name: 'Taller', nit: '06140101001010' })).toEqual({
      supplier_name: 'Taller',
      supplier_id_type: 'nit',
      supplier_id: '06140101001010'
    });
    expect(supplierIdentity(undefined)).toBeNull();
  });
});
