<script lang="ts">
  /**
   * Capacidad de almacenamiento de una sucursal: sus almacenes reales (`warehouses.view`) con
   * límites de peso y volumen y, con `inventory:capacity`, la ocupación proyectada de cada uno.
   */
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import {
    loadBranchWarehouseCapacity,
    occupancyLabel,
    type BranchWarehouseCapacity
  } from '#lib/features/branches/warehouse-capacity.ts';

  interface Props {
    branchId: string;
  }

  let { branchId }: Props = $props();

  let canSeeCapacity = $derived(permissions.hasPermission('inventory:capacity'));
  let rows = $state<BranchWarehouseCapacity[]>([]);
  let loading = $state(true);
  let error = $state<string | null>(null);
  let generation = 0;

  async function load(id: string, withCapacity: boolean) {
    const current = ++generation;
    loading = true;
    error = null;
    try {
      const data = await loadBranchWarehouseCapacity(id, withCapacity);
      if (current === generation) rows = data;
    } catch (err) {
      if (current === generation) {
        rows = [];
        error = err instanceof Error ? err.message : 'No se pudieron cargar los almacenes.';
      }
    } finally {
      if (current === generation) loading = false;
    }
  }

  $effect(() => {
    void load(branchId, canSeeCapacity);
  });

  function quantity(value: number | null, unit: string): string {
    return value == null ? '—' : `${value.toLocaleString('es-SV')} ${unit}`;
  }

  const TONE: Record<string, string> = {
    success: 'text-success',
    warning: 'text-warning',
    danger: 'text-danger',
    muted: 'text-foreground-muted'
  };
</script>

{#if loading}
  <div class="space-y-2" aria-busy="true" aria-label="Cargando almacenes">
    {#each Array(2) as _, index (index)}
      <div class="h-11 rounded-lg skeleton"></div>
    {/each}
  </div>
{:else if error}
  <div
    class="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2.5 text-xs text-danger"
    role="alert"
  >
    {error}
    <button
      type="button"
      class="ml-2 font-semibold underline"
      onclick={() => load(branchId, canSeeCapacity)}>Reintentar</button
    >
  </div>
{:else if rows.length === 0}
  <div
    class="flex flex-col items-center gap-2 rounded-lg bg-surface-muted/20 px-4 py-6 text-center"
  >
    <div
      class="flex h-9 w-9 items-center justify-center rounded-full bg-surface-muted text-foreground-subtle"
      aria-hidden="true"
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"><path d="M3 21h18M5 21V8l7-5 7 5v13M8 12h8M8 16h8" /></svg
      >
    </div>
    <p class="text-xs text-foreground-muted">Esta sucursal no tiene almacenes registrados.</p>
    {#if permissions.hasPermission('warehouses.create')}
      <a href="/warehouses/new" class="text-xs font-semibold text-primary hover:underline"
        >Crear almacén</a
      >
    {/if}
  </div>
{:else}
  <p class="mb-4 text-xs text-foreground-muted">
    Límites por almacén.{canSeeCapacity
      ? ' La ocupación es la proyectada (existencias más reservas) de la métrica que más limita.'
      : ''}
  </p>
  <div class="overflow-x-auto rounded-lg border border-border">
    <table class="w-full text-xs">
      <thead class="bg-surface-muted/50 border-b border-border">
        <tr>
          <th class="px-3 py-2 text-left font-semibold text-foreground">Almacén</th>
          <th class="px-3 py-2 text-right font-semibold text-foreground">Peso operativo</th>
          <th class="px-3 py-2 text-right font-semibold text-foreground">Peso certificado</th>
          <th class="px-3 py-2 text-right font-semibold text-foreground">Volumen operativo</th>
          <th class="px-3 py-2 text-right font-semibold text-foreground">Volumen certificado</th>
          {#if canSeeCapacity}
            <th class="px-3 py-2 text-center font-semibold text-foreground">Ocupación</th>
          {/if}
          <th class="px-3 py-2 text-center font-semibold text-foreground">Estado</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-border">
        {#each rows as row (row.id)}
          {@const occupancy = occupancyLabel(row.capacity)}
          <tr class="hover:bg-surface-muted/30">
            <td class="px-3 py-2">
              <a
                href={`/warehouses/${row.id}`}
                class="font-medium text-foreground hover:text-primary hover:underline">{row.name}</a
              >
              <p class="font-mono text-[10px] text-foreground-subtle">
                {row.code}{row.location ? ` · ${row.location}` : ''}
              </p>
            </td>
            <td class="px-3 py-2 text-right font-mono tabular-nums text-foreground"
              >{quantity(row.operationalMaxWeightKg, 'kg')}</td
            >
            <td class="px-3 py-2 text-right font-mono tabular-nums text-foreground"
              >{quantity(row.certifiedMaxWeightKg, 'kg')}</td
            >
            <td class="px-3 py-2 text-right font-mono tabular-nums text-foreground"
              >{quantity(row.operationalUsableVolumeM3, 'm³')}</td
            >
            <td class="px-3 py-2 text-right font-mono tabular-nums text-foreground"
              >{quantity(row.certifiedUsableVolumeM3, 'm³')}</td
            >
            {#if canSeeCapacity}
              <td class="px-3 py-2 text-center font-medium {TONE[occupancy.tone]}"
                >{occupancy.text}</td
              >
            {/if}
            <td class="px-3 py-2 text-center">
              {#if row.status === 'active'}
                <span
                  class="inline-flex items-center gap-1 rounded-md bg-success/10 px-1.5 py-0.5 text-[10px] font-medium text-success"
                  ><span class="h-1.5 w-1.5 rounded-full bg-success"></span> Activo</span
                >
              {:else if row.status === 'inactive'}
                <span
                  class="inline-flex items-center gap-1 rounded-md bg-surface-muted px-1.5 py-0.5 text-[10px] font-medium text-foreground-muted"
                  ><span class="h-1.5 w-1.5 rounded-full bg-foreground-subtle"></span> Inactivo</span
                >
              {:else}
                <span
                  class="inline-flex items-center gap-1 rounded-md bg-warning/10 px-1.5 py-0.5 text-[10px] font-medium text-warning"
                  ><span class="h-1.5 w-1.5 rounded-full bg-warning"></span> Mantenimiento</span
                >
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{/if}
