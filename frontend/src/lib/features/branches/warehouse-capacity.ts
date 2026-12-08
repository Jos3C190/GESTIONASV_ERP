import { getWarehouses } from '#lib/services/warehouses.ts';
import { inventoryApi } from '#lib/features/inventory/services.ts';
import type { CapacitySummary } from '#lib/features/inventory/types.ts';
import type { Warehouse } from '#lib/features/warehouses/types.ts';

/** Fila de la tarjeta «Capacidad de almacenamiento» del detalle de sucursal. */
export interface BranchWarehouseCapacity {
  id: string;
  name: string;
  code: string;
  location: string;
  status: Warehouse['status'];
  operationalMaxWeightKg: number | null;
  certifiedMaxWeightKg: number | null;
  operationalUsableVolumeM3: number | null;
  certifiedUsableVolumeM3: number | null;
  /** `undefined`: sin permiso `inventory:capacity`; `null`: no se pudo consultar. */
  capacity?: CapacitySummary | null;
}

export type OccupancyTone = 'success' | 'warning' | 'danger' | 'muted';

/** Texto y tono de la ocupación de un almacén, sin inventar ceros cuando falta medición. */
export function occupancyLabel(capacity: CapacitySummary | null | undefined): {
  text: string;
  tone: OccupancyTone;
} {
  if (capacity === null || capacity === undefined) return { text: '—', tone: 'muted' };
  if (capacity.status === 'not_configured') return { text: 'Sin límites', tone: 'muted' };
  const pct = capacity.effectiveUtilizationPct;
  if (pct === null) return { text: 'Medición incompleta', tone: 'warning' };
  const text = `${pct.toLocaleString('es-SV', { maximumFractionDigits: 1 })} %${
    capacity.measurementStatus === 'incomplete' ? ' (parcial)' : ''
  }`;
  if (pct >= 90) return { text, tone: 'danger' };
  if (pct >= 70) return { text, tone: 'warning' };
  return { text, tone: 'success' };
}

/**
 * Almacenes de la sucursal con sus límites y, si el usuario puede ver capacidad, su ocupación
 * proyectada. Un fallo de capacidad en un almacén no oculta los demás.
 */
export async function loadBranchWarehouseCapacity(
  branchId: string,
  canSeeCapacity: boolean
): Promise<BranchWarehouseCapacity[]> {
  const { items } = await getWarehouses({ branchId, size: 100, sort: 'name' });
  const rows: BranchWarehouseCapacity[] = items.map((warehouse) => ({
    id: warehouse.id,
    name: warehouse.name,
    code: warehouse.code,
    location: warehouse.location,
    status: warehouse.status,
    operationalMaxWeightKg: warehouse.operationalMaxWeightKg,
    certifiedMaxWeightKg: warehouse.certifiedMaxWeightKg,
    operationalUsableVolumeM3: warehouse.operationalUsableVolumeM3,
    certifiedUsableVolumeM3: warehouse.certifiedUsableVolumeM3
  }));
  if (!canSeeCapacity) return rows;
  const summaries = await Promise.allSettled(
    rows.map((row) => inventoryApi.getCapacitySummary(row.id))
  );
  return rows.map((row, index) => {
    const result = summaries[index];
    return { ...row, capacity: result?.status === 'fulfilled' ? result.value : null };
  });
}
