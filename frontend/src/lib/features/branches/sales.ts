import { salesAnalyticsApi } from '#lib/api/sales-analytics.ts';
import { localDay, monthStart } from '#lib/features/sales-analytics/format.ts';
import type { SalesAnalysis } from '#lib/types/sales-analytics.ts';

/**
 * Ventas por sucursal desde el análisis comercial (`GET /sales/analytics`, permiso
 * `sales_analytics:read`). Es la misma cifra que «Análisis comercial»: venta neta sin IVA de
 * facturas y créditos fiscales emitidos. Quien no tiene el permiso no debe llamar a estas funciones.
 */

export interface BranchMonthSales {
  netSales: number;
  documents: number;
}

export interface BranchSalesDetail {
  month: number;
  documents: number;
  averageTicket: number | null;
  /** Variación porcentual contra el mismo tramo del mes anterior; `null` si no hubo ventas. */
  growth: number | null;
  yearToDate: number;
  /** Venta neta por día del mes en curso, con ceros en los días sin ventas. */
  daily: number[];
}

function amount(value: string | null | undefined): number {
  const parsed = Number(value ?? 0);
  return Number.isFinite(parsed) ? parsed : 0;
}

function addDays(day: string, days: number): string {
  const date = new Date(`${day}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** Mismo tramo del mes anterior: del día 1 al mismo día (o al último día si ese mes es más corto). */
export function previousMonthRange(today: string): { from: string; to: string } {
  const lastDayPrevious = addDays(monthStart(today), -1);
  const from = monthStart(lastDayPrevious);
  const day = Math.min(Number(today.slice(8, 10)), Number(lastDayPrevious.slice(8, 10)));
  return { from, to: `${from.slice(0, 8)}${String(day).padStart(2, '0')}` };
}

/** Serie diaria desde `from` hasta `to` (inclusive), con ceros donde no hubo ventas. */
export function dailySeries(analysis: SalesAnalysis, from: string, to: string): number[] {
  const byDay = new Map(analysis.by_day.map((bucket) => [bucket.key, amount(bucket.net_sales)]));
  const series: number[] = [];
  for (let day = from; day <= to; day = addDays(day, 1)) series.push(byDay.get(day) ?? 0);
  return series;
}

export function growthPercent(current: number, previous: number): number | null {
  if (previous <= 0) return null;
  return ((current - previous) / previous) * 100;
}

/**
 * Venta del mes de cada sucursal. Con acceso a todas las sucursales basta una llamada; si el
 * usuario está limitado, el servidor exige `branch_id`, así que se consulta cada sucursal.
 */
export async function loadMonthSalesByBranch(
  branchIds: string[],
  accessAll: boolean,
  today = localDay()
): Promise<Map<string, BranchMonthSales>> {
  const from = monthStart(today);
  const result = new Map<string, BranchMonthSales>();
  const analyses = accessAll
    ? [await salesAnalyticsApi.analysis(from, today, null)]
    : await Promise.all(branchIds.map((id) => salesAnalyticsApi.analysis(from, today, id)));
  for (const analysis of analyses) {
    for (const bucket of analysis.by_branch) {
      result.set(bucket.key, { netSales: amount(bucket.net_sales), documents: bucket.documents });
    }
  }
  for (const id of branchIds) {
    if (!result.has(id)) result.set(id, { netSales: 0, documents: 0 });
  }
  return result;
}

/** Ventas del mes, del mismo tramo del mes anterior y del año a la fecha de una sucursal. */
export async function loadBranchSales(
  branchId: string,
  today = localDay()
): Promise<BranchSalesDetail> {
  const from = monthStart(today);
  const previous = previousMonthRange(today);
  const [current, before, year] = await Promise.all([
    salesAnalyticsApi.analysis(from, today, branchId),
    salesAnalyticsApi.analysis(previous.from, previous.to, branchId),
    salesAnalyticsApi.analysis(`${today.slice(0, 4)}-01-01`, today, branchId)
  ]);
  const month = amount(current.totals.net_sales);
  return {
    month,
    documents: current.totals.documents,
    averageTicket:
      current.totals.average_ticket === null ? null : amount(current.totals.average_ticket),
    growth: growthPercent(month, amount(before.totals.net_sales)),
    yearToDate: amount(year.totals.net_sales),
    daily: dailySeries(current, from, today)
  };
}
