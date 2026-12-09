<script lang="ts">
  /**
   * Existencias por almacén y precios vigentes del producto. Cada tarjeta aparece solo con su
   * permiso (`inventory:read`, `price_lists:read`) y carga por su cuenta.
   */
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { formatDay, formatUnitPrice } from '#lib/features/sales/quotation-labels.ts';
  import {
    loadProductPrices,
    loadProductStock,
    type ProductListPrices,
    type ProductWarehouseStock
  } from '#lib/features/products/activity.ts';

  interface Props {
    productId: number;
  }

  let { productId }: Props = $props();

  type Section<T> = { loading: boolean; error: string | null; data: T | null };

  let canSeeStock = $derived(permissions.hasPermission('inventory:read'));
  let canSeePrices = $derived(permissions.hasPermission('price_lists:read'));

  let stock = $state<Section<ProductWarehouseStock[]>>({ loading: true, error: null, data: null });
  let prices = $state<Section<ProductListPrices[]>>({ loading: true, error: null, data: null });
  let generation = 0;

  const QUANTITY = new Intl.NumberFormat('es-SV', { maximumFractionDigits: 3 });

  async function fill<T>(
    current: number,
    loader: () => Promise<T>,
    assign: (section: Section<T>) => void,
    fallback: string
  ) {
    assign({ loading: true, error: null, data: null });
    try {
      const data = await loader();
      if (current === generation) assign({ loading: false, error: null, data });
    } catch (err) {
      if (current === generation) {
        assign({
          loading: false,
          error: err instanceof Error ? err.message : fallback,
          data: null
        });
      }
    }
  }

  function load() {
    const current = ++generation;
    const id = productId;
    if (canSeeStock) {
      void fill(
        current,
        () => loadProductStock(id),
        (s) => (stock = s),
        'No se pudieron leer las existencias.'
      );
    }
    if (canSeePrices) {
      void fill(
        current,
        () => loadProductPrices(id),
        (s) => (prices = s),
        'No se pudieron leer los precios.'
      );
    }
  }

  $effect(() => {
    void productId;
    void canSeeStock;
    void canSeePrices;
    load();
  });

  let stockTotals = $derived.by(() => {
    const totals = new Map<string, { quantity: number; available: number }>();
    for (const row of stock.data ?? []) {
      const total = totals.get(row.unit) ?? { quantity: 0, available: 0 };
      total.quantity += row.quantity;
      total.available += row.available;
      totals.set(row.unit, total);
    }
    return [...totals.entries()];
  });

  let pricedLists = $derived((prices.data ?? []).filter((entry) => entry.prices.length > 0));
</script>

{#snippet sectionState(section: Section<unknown>)}
  {#if section.loading}
    <div class="space-y-2 p-4" aria-busy="true">
      {#each [0, 1, 2] as row (row)}
        <div class="h-9 rounded-lg skeleton"></div>
      {/each}
    </div>
  {:else if section.error}
    <div
      class="m-4 flex flex-col gap-2 rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-danger sm:flex-row sm:items-center sm:justify-between"
      role="alert"
    >
      <span>{section.error}</span>
      <button
        type="button"
        class="self-start rounded-md border border-danger/30 px-3 py-1 text-xs font-medium hover:bg-danger/10 sm:self-auto"
        onclick={load}>Reintentar</button
      >
    </div>
  {/if}
{/snippet}

{#snippet emptyState(message: string, href: string, action: string)}
  <div class="flex flex-col items-center px-4 py-8 text-center">
    <span
      class="flex h-10 w-10 items-center justify-center rounded-full bg-surface-muted text-foreground-subtle"
    >
      <svg
        width="18"
        height="18"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
        ><path d="M20 7l-8-4-8 4m16 0v10l-8 4m8-14L12 11M4 7v10l8 4m0-14L4 7m8 4v10" /></svg
      >
    </span>
    <p class="mt-2 text-sm text-foreground-muted">{message}</p>
    <a
      {href}
      class="mt-3 inline-flex items-center rounded-md border border-border px-3 py-1.5 text-xs font-medium text-foreground hover:bg-surface-muted"
      >{action}</a
    >
  </div>
{/snippet}

{#if canSeeStock || canSeePrices}
  <div class="grid gap-5 lg:grid-cols-2">
    {#if canSeeStock}
      <section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
        <div class="flex flex-wrap items-baseline justify-between gap-2 border-b border-border p-4">
          <h3 class="text-sm font-semibold text-foreground">Existencias por almacén</h3>
          {#each stockTotals as [unit, total] (unit)}
            <span class="font-mono text-xs text-foreground-muted">
              Total {QUANTITY.format(total.quantity)}
              {unit} · {QUANTITY.format(total.available)} disponibles
            </span>
          {/each}
        </div>
        {#if stock.data}
          {#if stock.data.length === 0}
            {@render emptyState(
              'Este producto no tiene existencias en los almacenes que puedes consultar.',
              '/warehouses',
              'Ver almacenes'
            )}
          {:else}
            <ul class="divide-y divide-border">
              {#each stock.data as row (`${row.warehouseId}-${row.unit}`)}
                <li>
                  <a
                    href="/warehouses/{row.warehouseId}?tab=inventario"
                    class="flex items-center justify-between gap-3 px-4 py-3 hover:bg-surface-muted/40"
                  >
                    <div class="min-w-0">
                      <p class="truncate text-sm text-foreground">
                        {row.warehouseName}
                        {#if row.isCentral}
                          <span
                            class="ml-1 rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary"
                            >Bodega madre</span
                          >
                        {/if}
                      </p>
                      <p class="truncate text-[11px] text-foreground-muted">
                        {row.branchName ?? '—'}
                        {#if row.nearestExpiry}
                          · vence {formatDay(row.nearestExpiry)}
                        {/if}
                      </p>
                    </div>
                    <div class="flex-none text-right">
                      <p class="font-mono text-sm tabular-nums text-foreground">
                        {QUANTITY.format(row.quantity)}
                        <span class="text-foreground-muted">{row.unit}</span>
                      </p>
                      {#if row.available !== row.quantity}
                        <p class="font-mono text-[11px] text-foreground-muted">
                          {QUANTITY.format(row.available)} disponibles
                        </p>
                      {/if}
                    </div>
                  </a>
                </li>
              {/each}
            </ul>
          {/if}
        {:else}
          {@render sectionState(stock)}
        {/if}
      </section>
    {/if}

    {#if canSeePrices}
      <section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
        <div class="border-b border-border p-4">
          <h3 class="text-sm font-semibold text-foreground">Precios vigentes</h3>
          <p class="mt-0.5 text-xs text-foreground-muted">Precio general de cada lista activa.</p>
        </div>
        {#if prices.data}
          {#if pricedLists.length === 0}
            {@render emptyState(
              'Este producto no tiene precios en las listas activas.',
              '/sales/price-lists',
              'Ir a listas de precios'
            )}
          {:else}
            <ul class="divide-y divide-border">
              {#each pricedLists as entry (entry.list.id)}
                <li class="px-4 py-3">
                  <a
                    href="/sales/price-lists/{entry.list.id}"
                    class="flex items-center gap-2 text-sm font-medium text-foreground hover:underline"
                  >
                    {entry.list.name}
                    {#if entry.list.is_default}
                      <span
                        class="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-semibold text-primary"
                        >Predeterminada</span
                      >
                    {/if}
                    <span class="text-[11px] font-normal text-foreground-muted">
                      {entry.list.prices_include_vat ? 'con IVA' : 'sin IVA'}
                    </span>
                  </a>
                  <ul class="mt-2 space-y-1.5">
                    {#each entry.prices as price (`${price.unit.variant_id ?? ''}-${price.unit.unit_id}`)}
                      <li class="flex items-start justify-between gap-3 text-xs">
                        <span class="min-w-0 text-foreground-muted">
                          {price.unit.name !== entry.prices[0]?.unit.name || price.unit.variant_id
                            ? `${price.unit.name} · `
                            : ''}{price.unit.unit_name}
                          {#if price.next}
                            <span class="block text-[11px]">
                              Desde {formatDay(price.next.valid_from)}: {formatUnitPrice(
                                price.next.price
                              )}
                            </span>
                          {/if}
                        </span>
                        <span class="flex-none text-right">
                          <span class="font-mono text-sm tabular-nums text-foreground">
                            {price.current ? formatUnitPrice(price.current.price) : 'Sin precio'}
                          </span>
                          {#if price.margin_percent != null}
                            <span class="block text-[11px] text-foreground-muted">
                              Margen {Number(price.margin_percent).toLocaleString('es-SV', {
                                maximumFractionDigits: 1
                              })} %
                            </span>
                          {/if}
                        </span>
                      </li>
                    {/each}
                  </ul>
                </li>
              {/each}
            </ul>
          {/if}
        {:else}
          {@render sectionState(prices)}
        {/if}
      </section>
    {/if}
  </div>
{/if}
