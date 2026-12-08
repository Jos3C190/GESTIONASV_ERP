<script lang="ts">
  import { onMount } from 'svelte';
  import Badge from '#lib/components/ui/Badge.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import SmartSelect from '#lib/components/ui/SmartSelect.svelte';
  import { HttpError } from '#lib/api/client.ts';
  import { productFiscalApi } from '#lib/api/product-fiscal.ts';
  import type { CatalogEntry, UnitFiscal } from '#lib/types/product-fiscal.ts';

  let { canManage }: { canManage: boolean } = $props();

  let units = $state<UnitFiscal[]>([]);
  let catalog = $state<CatalogEntry[]>([]);
  // El catálogo de unidades de Hacienda (CAT-014) es largo: se busca por código o nombre.
  const catalogOptions = $derived(
    catalog.map((entry) => ({ value: entry.code, label: `${entry.code} · ${entry.name}` }))
  );
  let revision = $state(0);
  let loading = $state(true);
  let loadError = $state<string | null>(null);
  let rowError = $state<{ id: number; message: string } | null>(null);
  let savingId = $state<number | null>(null);

  async function load() {
    loading = true;
    loadError = null;
    try {
      const [items, options] = await Promise.all([
        productFiscalApi.listUnits(),
        productFiscalApi.options()
      ]);
      units = items;
      catalog = options.units;
    } catch (cause) {
      loadError =
        cause instanceof HttpError ? cause.message : 'No se pudieron cargar las unidades.';
    } finally {
      loading = false;
    }
  }

  onMount(() => void load());

  async function change(unit: UnitFiscal, code: string) {
    savingId = unit.unit_id;
    rowError = null;
    const value = code === '' ? null : code;
    try {
      const saved = await productFiscalApi.updateUnit(unit.unit_id, value);
      units = units.map((u) => (u.unit_id === saved.unit_id ? saved : u));
    } catch (cause) {
      // Vuelve a mostrar la unidad guardada.
      revision += 1;
      rowError = {
        id: unit.unit_id,
        message: cause instanceof HttpError ? cause.message : 'No se pudo guardar el cambio.'
      };
    } finally {
      savingId = null;
    }
  }

  function suggestionLabel(unit: UnitFiscal): string {
    const name = catalog.find((c) => c.code === unit.suggested_code)?.name ?? '';
    return `Sugerido: ${unit.suggested_code} · ${name}`;
  }
</script>

<section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
  <div class="border-b border-border p-4">
    <h2 class="font-semibold text-foreground">Unidades de medida ante Hacienda</h2>
    <p class="mt-1 text-sm text-foreground-muted">
      Cada línea de un documento lleva la unidad de medida del catálogo de Hacienda. Si no eliges
      una, se usa la sugerida. Las presentaciones sin equivalente (caja, paquete) van como «Otra».
    </p>
  </div>

  {#if loading}
    <div class="space-y-3 p-4" aria-busy="true">
      <p class="sr-only" role="status">Cargando unidades…</p>
      {#each [1, 2, 3] as row (row)}
        <div class="skeleton h-12 rounded-lg motion-reduce:animate-none" aria-hidden="true"></div>
      {/each}
    </div>
  {:else if loadError}
    <div
      class="m-4 flex flex-col gap-3 rounded-xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger sm:flex-row sm:items-center sm:justify-between"
      role="alert"
    >
      <span>{loadError}</span>
      <Button variant="secondary" size="sm" onclick={() => void load()}>Reintentar</Button>
    </div>
  {:else if units.length === 0}
    <p class="p-4 text-sm text-foreground-muted">La empresa no tiene unidades habilitadas.</p>
  {:else}
    <ul class="divide-y divide-border">
      {#each units as unit (unit.unit_id)}
        <li class="grid gap-2 p-4 sm:grid-cols-[1fr_minmax(14rem,auto)] sm:items-center">
          <div class="min-w-0">
            <p class="flex flex-wrap items-center gap-2 text-sm font-medium text-foreground">
              {unit.name}
              <span class="font-mono text-xs text-foreground-muted">{unit.symbol}</span>
              {#if !unit.is_enabled}<Badge variant="neutral">Deshabilitada</Badge>{/if}
            </p>
            <p class="text-xs text-foreground-muted">
              {unit.hacienda_unit_code ? 'Elegida por la empresa' : suggestionLabel(unit)}
            </p>
            {#if rowError?.id === unit.unit_id}
              <p class="mt-1 text-sm text-danger" role="alert">{rowError.message}</p>
            {/if}
          </div>
          <label class="sr-only" for="unit-code-{unit.unit_id}"
            >Unidad de Hacienda de {unit.name}</label
          >
          <div class="min-w-0 sm:w-72">
            {#key `${unit.unit_id}:${unit.hacienda_unit_code ?? ''}:${revision}`}
              <SmartSelect
                id="unit-code-{unit.unit_id}"
                ariaLabel="Unidad de Hacienda de {unit.name}"
                placeholder="Usar la sugerida ({unit.suggested_code})"
                value={unit.hacienda_unit_code ?? ''}
                options={catalogOptions}
                disabled={!canManage || savingId === unit.unit_id}
                onselect={(value) => void change(unit, value)}
              />
            {/key}
          </div>
        </li>
      {/each}
    </ul>
  {/if}
</section>
