/** Qué documentos del vehículo se pueden ligar como comprobante de cada gasto. */

export type ReceiptKind = 'fuel' | 'maintenance' | 'cost';

/** Categorías de documento de flota que sirven de comprobante; «Otros» vale para todos. */
export const RECEIPT_CATEGORIES: Record<ReceiptKind, readonly string[]> = {
  fuel: ['fuel_receipt', 'other'],
  maintenance: ['maintenance_invoice', 'other'],
  cost: ['fuel_receipt', 'maintenance_invoice', 'purchase_invoice', 'other']
};

/** Cómo se llama la categoría que se espera, para explicar dónde subir el archivo. */
export const RECEIPT_CATEGORY_LABEL: Record<ReceiptKind, string> = {
  fuel: 'Comprobante de combustible',
  maintenance: 'Factura de mantenimiento',
  cost: 'Factura de compra'
};

export interface ReceiptCandidate {
  id: string;
  title: string;
  category_code?: string | null;
}

/**
 * Deja solo los comprobantes del gasto. Conserva el documento ya ligado aunque sea de otra
 * categoría, para que una corrección no lo pierda sin que nadie lo note.
 */
export function receiptOptions<T extends ReceiptCandidate>(
  documents: readonly T[],
  kind: ReceiptKind,
  selected = ''
): T[] {
  const allowed = RECEIPT_CATEGORIES[kind];
  return documents.filter(
    (document) =>
      document.id === selected ||
      (document.category_code != null && allowed.includes(document.category_code))
  );
}

/** Categoría con la que se guarda un comprobante subido desde el formulario del gasto. */
export const UPLOAD_CATEGORY: Record<ReceiptKind, string> = {
  fuel: 'fuel_receipt',
  maintenance: 'maintenance_invoice',
  cost: 'purchase_invoice'
};

/** Título del documento: el nombre del archivo sin extensión, o el de la categoría. */
export function receiptTitle(fileName: string, kind: ReceiptKind): string {
  const base = fileName.replace(/\.[^.]+$/, '').trim();
  return (base || RECEIPT_CATEGORY_LABEL[kind]).slice(0, 200);
}
