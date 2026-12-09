import { apiFetch } from '#lib/api/client.ts';
import { inventoryApi } from '#lib/features/inventory/services.ts';
import type { CapacitySummary } from '#lib/features/inventory/types.ts';

/**
 * Ocupación proyectada de los almacenes que el usuario ve (`inventory:capacity`). Solo los
 * almacenes con medición completa cuentan para el porcentaje de la red.
 */
export interface NetworkCapacity {
  warehouses: number;
  measured: number;
  attention: number;
  utilizationPct: number | null;
  busiest: { warehouseId: string; name: string; utilizationPct: number } | null;
}

interface RawNetworkCapacity {
  warehouses: number;
  measured: number;
  attention: number;
  utilization_pct: string | number | null;
  busiest: { warehouse_id: string; name: string; utilization_pct: string | number } | null;
}

const toNumber = (value: string | number | null): number | null =>
  value === null || value === '' ? null : Number(value);

export async function loadNetworkCapacity(branchId: string | null): Promise<NetworkCapacity> {
  const query = branchId ? `?branch_id=${encodeURIComponent(branchId)}` : '';
  const raw = await apiFetch<RawNetworkCapacity>(`/inventory/capacity/network-summary${query}`);
  return {
    warehouses: raw.warehouses,
    measured: raw.measured,
    attention: raw.attention,
    utilizationPct: toNumber(raw.utilization_pct),
    busiest: raw.busiest
      ? {
          warehouseId: raw.busiest.warehouse_id,
          name: raw.busiest.name,
          utilizationPct: Number(raw.busiest.utilization_pct)
        }
      : null
  };
}

/** Ocupación de cada almacén de la página; un fallo en uno deja `null` sin ocultar los demás. */
export async function loadWarehousesOccupancy(
  ids: string[]
): Promise<Record<string, CapacitySummary | null>> {
  const results = await Promise.allSettled(ids.map((id) => inventoryApi.getCapacitySummary(id)));
  return Object.fromEntries(
    ids.map((id, index) => {
      const result = results[index];
      return [id, result?.status === 'fulfilled' ? result.value : null];
    })
  );
}

const PCT = (value: number) => `${value.toLocaleString('es-SV', { maximumFractionDigits: 1 })} %`;

/** Textos del KPI «Ocupación real». */
export function networkOccupancyText(network: NetworkCapacity): { value: string; hint: string } {
  if (network.warehouses === 0) {
    return { value: '—', hint: 'Sin almacenes de almacenamiento' };
  }
  const measured = `${network.measured} de ${network.warehouses} con medición completa`;
  if (network.utilizationPct === null) return { value: '—', hint: measured };
  const busiest =
    network.busiest && network.measured > 1
      ? ` · Más lleno: ${network.busiest.name} (${PCT(network.busiest.utilizationPct)})`
      : '';
  return { value: PCT(network.utilizationPct), hint: `${measured}${busiest}` };
}
