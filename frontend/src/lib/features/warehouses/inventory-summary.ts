import { apiFetch } from '#lib/api/client.ts';

/**
 * Resumen de inventario real de un almacén (`GET /inventory/warehouses/{id}/inventory-summary`,
 * permiso `inventory:read`). Valor y rotación solo llegan con `inventory:valuation`.
 */

export type ValuationStatus = 'visible' | 'restricted' | 'not_configured';

export interface WarehouseTopProduct {
  inventoryItemId: string;
  productId: number | null;
  productName: string;
  sku: string | null;
  unit: string;
  quantity: number;
  nearestExpiry: string | null;
  value: number | null;
}

export interface WarehouseInventorySummary {
  skuCount: number;
  occupiedLocations: number;
  activeLocations: number;
  expiryWindowDays: number;
  expiringSoon: number;
  expired: number;
  topCategories: { name: string; skuCount: number }[];
  topProducts: WarehouseTopProduct[];
  incomingMonth: number;
  outgoingMonth: number;
  movements30d: number;
  dailyMovementsAvg: number;
  activeUsers30d: number;
  valuationStatus: ValuationStatus;
  inventoryValue: number | null;
  turnover12m: number | null;
}

type Decimal = string | number | null;

interface RawSummary {
  sku_count: number;
  occupied_locations: number;
  active_locations: number;
  expiry_window_days: number;
  expiring_soon: number;
  expired: number;
  top_categories: { name: string; sku_count: number }[];
  top_products: {
    inventory_item_id: string;
    product_id: number | null;
    product_name: string;
    sku: string | null;
    base_unit_symbol: string;
    quantity_base: Decimal;
    nearest_expiry: string | null;
    value: Decimal;
  }[];
  incoming_movements_month: number;
  outgoing_movements_month: number;
  movements_30d: number;
  daily_movements_avg: Decimal;
  active_users_30d: number;
  valuation_status: ValuationStatus;
  inventory_value: Decimal;
  turnover_12m: Decimal;
}

function nullable(value: Decimal): number | null {
  if (value === null || value === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export function mapInventorySummary(raw: RawSummary): WarehouseInventorySummary {
  return {
    skuCount: raw.sku_count,
    occupiedLocations: raw.occupied_locations,
    activeLocations: raw.active_locations,
    expiryWindowDays: raw.expiry_window_days,
    expiringSoon: raw.expiring_soon,
    expired: raw.expired,
    topCategories: raw.top_categories.map((item) => ({
      name: item.name,
      skuCount: item.sku_count
    })),
    topProducts: raw.top_products.map((item) => ({
      inventoryItemId: item.inventory_item_id,
      productId: item.product_id,
      productName: item.product_name,
      sku: item.sku,
      unit: item.base_unit_symbol,
      quantity: nullable(item.quantity_base) ?? 0,
      nearestExpiry: item.nearest_expiry,
      value: nullable(item.value)
    })),
    incomingMonth: raw.incoming_movements_month,
    outgoingMonth: raw.outgoing_movements_month,
    movements30d: raw.movements_30d,
    dailyMovementsAvg: nullable(raw.daily_movements_avg) ?? 0,
    activeUsers30d: raw.active_users_30d,
    valuationStatus: raw.valuation_status,
    inventoryValue: raw.valuation_status === 'visible' ? nullable(raw.inventory_value) : null,
    turnover12m: raw.valuation_status === 'visible' ? nullable(raw.turnover_12m) : null
  };
}

export async function getWarehouseInventorySummary(
  warehouseId: string,
  signal?: AbortSignal
): Promise<WarehouseInventorySummary> {
  const raw = await apiFetch<RawSummary>(
    `/inventory/warehouses/${encodeURIComponent(warehouseId)}/inventory-summary`,
    { signal }
  );
  return mapInventorySummary(raw);
}

/** Texto para el valor cuando no se puede mostrar. */
export function valuationNote(status: ValuationStatus): string {
  if (status === 'restricted') return 'Requiere permiso de valuación';
  if (status === 'not_configured') return 'Valuación sin configurar';
  return '';
}

/** Días hasta una fecha AAAA-MM-DD contados desde `today` (AAAA-MM-DD). */
export function daysUntil(day: string, today: string): number {
  const ms = Date.parse(`${day}T12:00:00Z`) - Date.parse(`${today}T12:00:00Z`);
  return Math.round(ms / 86_400_000);
}
