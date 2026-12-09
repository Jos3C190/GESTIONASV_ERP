import { salesApi } from '#lib/api/sales.ts';
import { salesInvoicesApi } from '#lib/api/sales-invoices.ts';
import { salesReceivablesApi } from '#lib/api/sales-receivables.ts';
import type { Sale } from '#lib/types/sales.ts';
import type { FiscalDocument } from '#lib/types/sales-invoices.ts';

/**
 * Actividad comercial de un cliente para su ficha: saldo y crédito (`sales_receivables:read`),
 * últimos pedidos (`sales:read`) y últimos documentos fiscales (`sales_invoices:read`). Cada bloque
 * se carga por separado y solo si el usuario tiene su permiso.
 */

export const RECENT_SIZE = 5;

export interface CustomerBalance {
  balance: number;
  overdue: number;
  /** Saldo a favor: cobrado y no aplicado. */
  credit: number;
  creditLimit: number | null;
  available: number | null;
}

const amount = (value: string | null | undefined): number => {
  const parsed = Number(value ?? 0);
  return Number.isFinite(parsed) ? parsed : 0;
};

const nullableAmount = (value: string | null | undefined): number | null =>
  value === null || value === undefined || value === '' ? null : amount(value);

export async function loadCustomerBalance(customerId: string): Promise<CustomerBalance> {
  const [account, credit] = await Promise.all([
    salesReceivablesApi.account(customerId),
    salesReceivablesApi.credit(customerId)
  ]);
  return {
    balance: amount(account.balance),
    overdue: amount(account.overdue),
    credit: amount(account.credit),
    creditLimit: nullableAmount(credit.credit_limit),
    available: nullableAmount(credit.available)
  };
}

export async function loadRecentOrders(
  customerId: string
): Promise<{ items: Sale[]; total: number }> {
  const page = await salesApi.sales({ customer_id: customerId, size: RECENT_SIZE, page: 1 });
  return { items: page.items, total: page.meta.total };
}

export async function loadRecentDocuments(
  customerId: string
): Promise<{ items: FiscalDocument[]; total: number }> {
  const page = await salesInvoicesApi.list({ customer_id: customerId, size: RECENT_SIZE, page: 1 });
  return { items: page.items, total: page.total };
}
