import { api } from '#lib/api/client.ts';
import { documentContentType } from '../documents/document-upload';
import { fleetApi } from './api';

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
  return fileTitle(fileName, RECEIPT_CATEGORY_LABEL[kind]);
}

/** Hasta cuántos adjuntos lleva un incidente (el backend pone el mismo límite). */
export const INCIDENT_MAX_DOCUMENTS = 10;

/** Documentos del vehículo que tiene sentido ligar a un incidente: la póliza sirve para el reclamo. */
export const INCIDENT_CATEGORIES: readonly string[] = [
  'accident_report',
  'other',
  'insurance_policy'
];

export function incidentOptions<T extends ReceiptCandidate>(
  documents: readonly T[],
  chosen: readonly string[]
): T[] {
  return documents.filter(
    (document) =>
      !chosen.includes(document.id) &&
      document.category_code != null &&
      INCIDENT_CATEGORIES.includes(document.category_code)
  );
}

/** Un accidente se guarda como «Reporte de accidente»; robos, multas y daños, como «Otros». */
export function incidentUploadCategory(kind: string): string {
  return kind === 'accident' ? 'accident_report' : 'other';
}

async function sha256(file: File): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

/**
 * Sube un archivo a los documentos del vehículo con la categoría indicada y espera a que pase
 * el antivirus. Devuelve el documento listo para ligarlo a un gasto o a un incidente.
 */
export async function uploadVehicleDocument(
  vehicleId: string,
  file: File,
  categoryCode: string,
  title: string
): Promise<ReceiptCandidate> {
  const owner = fleetApi.documents(vehicleId);
  const category = (await owner.categories()).find((item) => item.code === categoryCode);
  if (!category) throw new Error(`Falta la categoría ${categoryCode}`);
  const ticket = await owner.initiate({
    file_name: file.name,
    content_type: documentContentType(file),
    size_bytes: file.size,
    checksum_sha256: await sha256(file),
    category_id: category.id,
    title,
    confidentiality: 'internal'
  });
  await api.documents.uploadDirect(ticket, file);
  return owner.complete(ticket.document_id);
}

/** Título de un adjunto subido: el nombre del archivo sin extensión. */
export function fileTitle(fileName: string, fallback: string): string {
  return (fileName.replace(/\.[^.]+$/, '').trim() || fallback).slice(0, 200);
}
