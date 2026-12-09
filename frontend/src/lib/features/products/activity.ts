import { apiFetch } from '#lib/api/client.ts';
import { priceListsApi } from '#lib/api/price-lists.ts';
import type { ListedPrice, PriceList } from '#lib/types/price-list.ts';

/**
 * Datos de otros módulos para la ficha del producto: existencias por almacén (`inventory:read`)
 * y precios vigentes en cada lista activa (`price_lists:read`).
 */

export interface ProductWarehouseStock {
  warehouseId: string;
  warehouseName: string;
  isCentral: boolean;
  branchName: string | null;
  unit: string;
  quantity: number;
  available: number;
  nearestExpiry: string | null;
}

interface RawStock {
  warehouse_id: string;
  warehouse_name: string;
  is_central: boolean;
  branch_name: string | null;
  base_unit_symbol: string;
  quantity_base: string | number;
  available_base: string | number;
  nearest_expiry: string | null;
}

const number = (value: string | number | null | undefined): number => {
  const parsed = Number(value ?? 0);
  return Number.isFinite(parsed) ? parsed : 0;
};

export async function loadProductStock(productId: number): Promise<ProductWarehouseStock[]> {
  const rows = await apiFetch<RawStock[]>(`/inventory/products/${productId}/stock`);
  return rows.map((row) => ({
    warehouseId: row.warehouse_id,
    warehouseName: row.warehouse_name,
    isCentral: row.is_central,
    branchName: row.branch_name,
    unit: row.base_unit_symbol,
    quantity: number(row.quantity_base),
    available: number(row.available_base),
    nearestExpiry: row.nearest_expiry
  }));
}

export interface ProductListPrices {
  list: PriceList;
  prices: ListedPrice[];
}

/** Listas activas (la predeterminada primero) con los precios generales del producto. */
export async function loadProductPrices(productId: number): Promise<ProductListPrices[]> {
  const lists = (await priceListsApi.list())
    .filter((list) => list.is_active)
    .sort((a, b) => Number(b.is_default) - Number(a.is_default) || a.name.localeCompare(b.name));
  const prices = await Promise.all(
    lists.map((list) => priceListsApi.prices(list.id, { product_id: productId }))
  );
  return lists.map((list, index) => ({ list, prices: prices[index] ?? [] }));
}
