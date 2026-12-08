import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiMocks = vi.hoisted(() => ({ apiFetch: vi.fn() }));

vi.mock('#lib/api/client.ts', () => ({ apiFetch: apiMocks.apiFetch }));

import type { AnalysisBucket, SalesAnalysis } from '#lib/types/sales-analytics.ts';
import {
  dailySeries,
  growthPercent,
  loadBranchSales,
  loadMonthSalesByBranch,
  previousMonthRange
} from './sales';

function bucket(key: string, netSales: string, documents = 1): AnalysisBucket {
  return {
    key,
    label: key,
    net_sales: netSales,
    documents,
    quantity: '0',
    cost: null,
    margin: null,
    margin_percent: null,
    goal: null,
    goal_percent: null
  };
}

function analysis(partial: Partial<SalesAnalysis> & { net?: string; documents?: number } = {}) {
  const { net = '0', documents = 0, ...rest } = partial;
  return {
    start: '2026-12-01',
    end: '2026-12-08',
    costs_visible: false,
    totals: {
      net_sales: net,
      documents,
      average_ticket: documents ? String(Number(net) / documents) : null,
      returns: '0',
      returns_percent: null,
      cost: null,
      margin: null,
      margin_percent: null
    },
    by_day: [],
    by_hour: [],
    by_branch: [],
    by_category: [],
    top_customers: [],
    top_products: [],
    bottom_products: [],
    ...rest
  } satisfies SalesAnalysis;
}

describe('ventas por sucursal', () => {
  beforeEach(() => vi.clearAllMocks());

  it('con acceso a todas las sucursales hace una sola llamada y lee by_branch', async () => {
    apiMocks.apiFetch.mockResolvedValueOnce(analysis({ by_branch: [bucket('b1', '1250.50', 4)] }));
    const sales = await loadMonthSalesByBranch(['b1', 'b2'], true, '2026-12-08');
    expect(apiMocks.apiFetch).toHaveBeenCalledTimes(1);
    expect(apiMocks.apiFetch).toHaveBeenCalledWith(
      '/sales/analytics?from=2026-12-01&to=2026-12-08'
    );
    expect(sales.get('b1')).toEqual({ netSales: 1250.5, documents: 4 });
    expect(sales.get('b2')).toEqual({ netSales: 0, documents: 0 });
  });

  it('con acceso limitado consulta cada sucursal con branch_id', async () => {
    apiMocks.apiFetch
      .mockResolvedValueOnce(analysis({ by_branch: [bucket('b1', '10')] }))
      .mockResolvedValueOnce(analysis({ by_branch: [bucket('b2', '20')] }));
    const sales = await loadMonthSalesByBranch(['b1', 'b2'], false, '2026-12-08');
    expect(apiMocks.apiFetch).toHaveBeenCalledWith(
      '/sales/analytics?from=2026-12-01&to=2026-12-08&branch_id=b1'
    );
    expect(apiMocks.apiFetch).toHaveBeenCalledWith(
      '/sales/analytics?from=2026-12-01&to=2026-12-08&branch_id=b2'
    );
    expect(sales.get('b2')?.netSales).toBe(20);
  });

  it('el mes anterior se corta en el mismo día o en su último día', () => {
    expect(previousMonthRange('2026-12-08')).toEqual({ from: '2026-11-01', to: '2026-11-08' });
    expect(previousMonthRange('2026-03-31')).toEqual({ from: '2026-02-01', to: '2026-02-28' });
    expect(previousMonthRange('2026-01-15')).toEqual({ from: '2025-12-01', to: '2025-12-15' });
  });

  it('rellena con ceros los días sin ventas', () => {
    const data = analysis({ by_day: [bucket('2026-12-02', '5'), bucket('2026-12-04', '7')] });
    expect(dailySeries(data, '2026-12-01', '2026-12-04')).toEqual([0, 5, 0, 7]);
  });

  it('sin ventas el mes anterior no inventa crecimiento', () => {
    expect(growthPercent(100, 0)).toBeNull();
    expect(growthPercent(150, 100)).toBe(50);
  });

  it('detalle: mes, mes anterior y año a la fecha de la sucursal', async () => {
    apiMocks.apiFetch
      .mockResolvedValueOnce(
        analysis({ net: '300', documents: 3, by_day: [bucket('2026-12-03', '300')] })
      )
      .mockResolvedValueOnce(analysis({ net: '200', documents: 2 }))
      .mockResolvedValueOnce(analysis({ net: '5000', documents: 40 }));
    const detail = await loadBranchSales('b1', '2026-12-03');
    expect(apiMocks.apiFetch).toHaveBeenNthCalledWith(
      2,
      '/sales/analytics?from=2026-11-01&to=2026-11-03&branch_id=b1'
    );
    expect(apiMocks.apiFetch).toHaveBeenNthCalledWith(
      3,
      '/sales/analytics?from=2026-01-01&to=2026-12-03&branch_id=b1'
    );
    expect(detail).toEqual({
      month: 300,
      documents: 3,
      averageTicket: 100,
      growth: 50,
      yearToDate: 5000,
      daily: [0, 0, 300]
    });
  });
});
