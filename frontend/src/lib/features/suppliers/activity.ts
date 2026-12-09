import { apiFetch } from '#lib/api/client.ts';
import { purchaseOrdersApi } from '#lib/api/purchase-orders.ts';
import { purchasesApi } from '#lib/api/purchases.ts';
import type { Purchase, PurchaseStatus } from '#lib/types/purchase.ts';
import type { PurchaseOrder, PurchaseOrderStatus } from '#lib/types/purchase-order.ts';

/**
 * Actividad de compras de un proveedor para su ficha: compras recibidas (`purchases:read`) y
 * órdenes de compra (`purchase_orders:read`), en la sucursal activa o en las que el usuario ve.
 */

export interface CurrencyTotal {
  currency: string;
  count: number;
  total: number;
}

export interface SupplierPurchaseSummary {
  year: number;
  yearTotals: CurrencyTotal[];
  purchaseCount: number;
  lastPurchaseAt: string | null;
}

export interface SupplierOrderSummary {
  openTotals: CurrencyTotal[];
  orderCount: number;
  lastOrderAt: string | null;
}

interface RawTotal {
  currency: string;
  count: number;
  total: string | number;
}

export const PURCHASE_STATUS_LABELS: Record<PurchaseStatus, string> = {
  draft: 'Borrador',
  received: 'Recibida',
  verified: 'Verificada',
  cancelled: 'Cancelada',
  closed: 'Cerrada'
};

export const ORDER_STATUS_LABELS: Record<PurchaseOrderStatus, string> = {
  draft: 'Borrador',
  pending_approval: 'Pendiente de aprobación',
  approved: 'Aprobada',
  sent: 'Enviada',
  partially_received: 'Parcialmente recibida',
  received: 'Recibida',
  cancelled: 'Cancelada',
  closed: 'Cerrada'
};

const totals = (rows: RawTotal[]): CurrencyTotal[] =>
  rows.map((row) => ({ currency: row.currency, count: row.count, total: Number(row.total) || 0 }));

function scoped(path: string, branchId: string | null): string {
  return branchId ? `${path}?branch_id=${encodeURIComponent(branchId)}` : path;
}

export async function loadSupplierPurchases(
  supplierId: number,
  branchId: string | null
): Promise<{ summary: SupplierPurchaseSummary; recent: Purchase[] }> {
  const [raw, page] = await Promise.all([
    apiFetch<{
      year: number;
      year_totals: RawTotal[];
      purchase_count: number;
      last_purchase_at: string | null;
    }>(scoped(`/purchases/suppliers/${supplierId}/summary`, branchId)),
    purchasesApi.list({ supplier_id: supplierId, branch_id: branchId ?? undefined, size: 5 })
  ]);
  return {
    summary: {
      year: raw.year,
      yearTotals: totals(raw.year_totals),
      purchaseCount: raw.purchase_count,
      lastPurchaseAt: raw.last_purchase_at
    },
    recent: page.items
  };
}

export async function loadSupplierOrders(
  supplierId: number,
  branchId: string | null
): Promise<{ summary: SupplierOrderSummary; recent: PurchaseOrder[] }> {
  const [raw, page] = await Promise.all([
    apiFetch<{ open_totals: RawTotal[]; order_count: number; last_order_at: string | null }>(
      scoped(`/purchase-orders/suppliers/${supplierId}/summary`, branchId)
    ),
    purchaseOrdersApi.list({ supplier_id: supplierId, branch_id: branchId, size: 5 })
  ]);
  return {
    summary: {
      openTotals: totals(raw.open_totals),
      orderCount: raw.order_count,
      lastOrderAt: raw.last_order_at
    },
    recent: page.items
  };
}

/** Monto en la moneda del documento: $1,250.00 para USD, código ISO para las demás. */
export function formatCurrency(value: string | number, currency: string): string {
  const amount = Number(value) || 0;
  try {
    return new Intl.NumberFormat('es-SV', {
      style: 'currency',
      currency,
      currencyDisplay: currency === 'USD' ? 'symbol' : 'code',
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    }).format(amount);
  } catch {
    return `${currency} ${amount.toFixed(2)}`;
  }
}
