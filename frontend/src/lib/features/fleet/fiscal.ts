import type { FleetFiscalDocument, FleetFiscalDocumentInput, FleetSupplier } from './api';

/** El CCF tal como se captura en el formulario, con montos como texto. */
export interface FiscalDraft {
  enabled: boolean;
  document_class: '1' | '4';
  issued_on: string;
  number: string;
  control_number: string;
  seal: string;
  supplier_name: string;
  supplier_id_type: 'nit' | 'nrc' | 'dui';
  supplier_id: string;
  exempt: string;
  taxed: string;
  vat: string;
}

const VAT_RATE = 0.13;
// FOVIAL ($0.20) y COTRANS ($0.10) por galón: no sujetos al IVA en el CCF de combustible.
const FUEL_CONTRIBUTIONS_PER_GALLON = 0.3;
const LITERS_PER_GALLON = 3.785411784;

const cents = (value: number) => Math.round(value * 100);
const money = (value: number) => (value / 100).toFixed(2);

export function emptyDraft(today: string): FiscalDraft {
  return {
    enabled: false,
    document_class: '1',
    issued_on: today,
    number: '',
    control_number: '',
    seal: '',
    supplier_name: '',
    supplier_id_type: 'nrc',
    supplier_id: '',
    exempt: '0.00',
    taxed: '',
    vat: ''
  };
}

export function draftFrom(
  document: FleetFiscalDocument | null | undefined,
  today: string
): FiscalDraft {
  if (!document) return emptyDraft(today);
  return {
    enabled: true,
    document_class: document.document_class === 4 ? '4' : '1',
    issued_on: document.issued_on,
    number: document.number,
    control_number: document.control_number ?? '',
    seal: document.seal ?? '',
    supplier_name: document.supplier_name,
    supplier_id_type: document.supplier_id_type,
    supplier_id: document.supplier_id,
    exempt: Number(document.exempt).toFixed(2),
    taxed: Number(document.taxed).toFixed(2),
    vat: Number(document.vat).toFixed(2)
  };
}

/** FOVIAL y COTRANS de una carga, en dólares, según los litros. */
export function fuelContributions(liters: string | number): string {
  const value = Number(liters);
  if (!(value > 0)) return '0.00';
  return money(cents((value / LITERS_PER_GALLON) * FUEL_CONTRIBUTIONS_PER_GALLON));
}

/** Separa el total del gasto en gravado sin IVA e IVA, dejando aparte lo no sujeto. */
export function splitTotal(
  total: string | number,
  exempt: string | number
): { taxed: string; vat: string } | null {
  const base = cents(Number(total)) - cents(Number(exempt));
  if (!Number.isFinite(base) || base <= 0) return null;
  const taxed = Math.round(base / (1 + VAT_RATE));
  return { taxed: money(taxed), vat: money(base - taxed) };
}

/** Lo que falta o no cuadra, en palabras; null si el CCF puede enviarse. */
export function draftProblem(draft: FiscalDraft, total: string | number): string | null {
  if (!draft.enabled) return null;
  if (!draft.number.trim()) {
    return draft.document_class === '4'
      ? 'Indica el código de generación del DTE.'
      : 'Indica el número del CCF.';
  }
  if (draft.document_class === '4' && (!draft.control_number.trim() || !draft.seal.trim())) {
    return 'Un DTE lleva número de control y sello de recepción.';
  }
  if (!draft.supplier_name.trim() || !draft.supplier_id.trim()) {
    return 'Indica el proveedor como aparece en el CCF.';
  }
  const exempt = cents(Number(draft.exempt || 0));
  const taxed = cents(Number(draft.taxed || 0));
  const vat = cents(Number(draft.vat || 0));
  if ([exempt, taxed, vat].some((value) => !Number.isFinite(value) || value < 0) || taxed <= 0) {
    return 'Indica el gravado sin IVA y el IVA del CCF.';
  }
  const sum = exempt + taxed + vat;
  if (sum !== cents(Number(total))) {
    return `No sujeto, gravado e IVA suman ${money(sum)}; el gasto es de ${money(cents(Number(total)))}.`;
  }
  if (Math.abs(vat - Math.round(taxed * VAT_RATE)) > 1) {
    return 'El IVA debe ser el 13 % del gravado.';
  }
  return null;
}

export function draftPayload(draft: FiscalDraft): FleetFiscalDocumentInput | null {
  if (!draft.enabled) return null;
  const dte = draft.document_class === '4';
  return {
    issued_on: draft.issued_on,
    document_class: dte ? 4 : 1,
    number: draft.number.trim(),
    control_number: dte ? draft.control_number.trim() : null,
    seal: dte ? draft.seal.trim() : null,
    supplier_name: draft.supplier_name.trim(),
    supplier_id_type: draft.supplier_id_type,
    supplier_id: draft.supplier_id.trim(),
    exempt: Number(draft.exempt || 0).toFixed(2),
    taxed: Number(draft.taxed).toFixed(2),
    vat: Number(draft.vat).toFixed(2)
  };
}

/** Propone el proveedor del CCF desde el proveedor elegido en el gasto (NRC primero). */
export function supplierIdentity(
  supplier: FleetSupplier | undefined
): Pick<FiscalDraft, 'supplier_name' | 'supplier_id_type' | 'supplier_id'> | null {
  if (!supplier) return null;
  const kind = supplier.nrc ? 'nrc' : supplier.nit ? 'nit' : null;
  return {
    supplier_name: supplier.legal_name || supplier.name,
    supplier_id_type: kind ?? 'nrc',
    supplier_id: (kind === 'nrc' ? supplier.nrc : supplier.nit) ?? ''
  };
}
