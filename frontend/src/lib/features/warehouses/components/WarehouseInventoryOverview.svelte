<script lang="ts">
  /**
   * Pestaña Inventario del almacén: indicadores, categorías y productos con más existencia,
   * leídos del resumen real (`inventory:read`). Valor y rotación solo con `inventory:valuation`.
   */
  import Card from '#lib/components/ui/Card.svelte';
  import { formatMoney } from '#lib/features/sales/quotation-labels.ts';
  import { formatDay } from '#lib/features/price-lists/labels.ts';
  import { localDay } from '#lib/features/sales-analytics/format.ts';
  import {
    daysUntil,
    valuationNote,
    type WarehouseInventorySummary
  } from '#lib/features/warehouses/inventory-summary.ts';

  interface Props {
    summary: WarehouseInventorySummary | null;
    loading: boolean;
    error: string | null;
    onRetry?: () => void;
    today?: string;
  }

  let { summary, loading, error, onRetry, today = localDay() }: Props = $props();

  let showValue = $derived(summary?.valuationStatus === 'visible');

  const QUANTITY = new Intl.NumberFormat('es-SV', { maximumFractionDigits: 3 });

  function expiryTone(day: string | null): string {
    if (!day || !summary) return 'text-foreground-muted';
    const days = daysUntil(day, today);
    if (days < 0) return 'text-danger font-semibold';
    if (days <= summary.expiryWindowDays) return 'text-warning font-semibold';
    return 'text-foreground-muted';
  }
</script>

{#if loading}
  <div class="space-y-5" aria-busy="true" aria-label="Cargando inventario del almacén">
    <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
      {#each [0, 1, 2, 3] as item (item)}
        <div class="h-[68px] rounded-lg skeleton"></div>
      {/each}
    </div>
    <div class="h-48 rounded-xl skeleton"></div>
  </div>
{:else if error}
  <div
    class="flex flex-col gap-2 rounded-lg border border-danger/30 bg-danger/10 p-4 text-sm text-danger sm:flex-row sm:items-center sm:justify-between"
    role="alert"
  >
    <span>{error}</span>
    {#if onRetry}
      <button
        type="button"
        class="self-start rounded-md border border-danger/30 px-3 py-1 text-xs font-medium hover:bg-danger/10 sm:self-auto"
        onclick={onRetry}>Reintentar</button
      >
    {/if}
  </div>
{:else if summary}
  <div class="space-y-5">
    <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
      <div class="rounded-lg border border-border bg-surface-muted/40 p-3 text-center">
        <p class="text-[9px] font-bold uppercase tracking-wider text-foreground-subtle">
          SKUs con existencia
        </p>
        <p class="mt-1 font-mono text-xl font-bold tabular-nums text-foreground">
          {summary.skuCount.toLocaleString('es-SV')}
        </p>
      </div>
      <div
        class="rounded-lg border border-border p-3 text-center {summary.expiringSoon > 0
          ? 'bg-warning/10'
          : 'bg-surface-muted/40'}"
      >
        <p class="text-[9px] font-bold uppercase tracking-wider text-foreground-subtle">
          Por vencer ({summary.expiryWindowDays} días)
        </p>
        <p
          class="mt-1 font-mono text-xl font-bold tabular-nums {summary.expiringSoon > 0
            ? 'text-warning'
            : 'text-foreground'}"
        >
          {summary.expiringSoon.toLocaleString('es-SV')}
        </p>
      </div>
      <div
        class="rounded-lg border border-border p-3 text-center {summary.expired > 0
          ? 'bg-danger/10'
          : 'bg-surface-muted/40'}"
      >
        <p class="text-[9px] font-bold uppercase tracking-wider text-foreground-subtle">Vencidos</p>
        <p
          class="mt-1 font-mono text-xl font-bold tabular-nums {summary.expired > 0
            ? 'text-danger'
            : 'text-foreground'}"
        >
          {summary.expired.toLocaleString('es-SV')}
        </p>
      </div>
      <div class="rounded-lg border border-border bg-success/10 p-3 text-center">
        <p class="text-[9px] font-bold uppercase tracking-wider text-foreground-subtle">
          Rotación 12 meses
        </p>
        {#if showValue}
          <p class="mt-1 font-mono text-xl font-bold tabular-nums text-success">
            {summary.turnover12m != null
              ? `${summary.turnover12m.toLocaleString('es-SV', { maximumFractionDigits: 2 })} veces`
              : '—'}
          </p>
        {:else}
          <p class="mt-2 text-[11px] text-foreground-muted">
            {valuationNote(summary.valuationStatus)}
          </p>
        {/if}
      </div>
    </div>

    {#if summary.skuCount === 0}
      <Card class="p-8">
        <div class="flex flex-col items-center text-center">
          <span
            class="flex h-12 w-12 items-center justify-center rounded-full bg-surface-muted text-foreground-subtle"
          >
            <svg
              width="20"
              height="20"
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
          <p class="mt-3 text-sm font-semibold text-foreground">
            Este almacén no tiene existencias
          </p>
          <p class="mt-1 max-w-sm text-xs text-foreground-muted">
            Las existencias aparecen al recibir compras, registrar la apertura o recibir traslados.
          </p>
          <a
            href="/inventory"
            class="mt-4 inline-flex items-center rounded-md border border-border px-3 py-1.5 text-xs font-medium text-foreground hover:bg-surface-muted"
            >Ir a Inventario</a
          >
        </div>
      </Card>
    {:else}
      {#if summary.topCategories.length > 0}
        <Card class="p-6">
          <h3 class="mb-3 text-sm font-semibold text-foreground">Categorías principales</h3>
          <div class="flex flex-wrap gap-1.5">
            {#each summary.topCategories as category, i (category.name)}
              <span
                class="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface-muted/40 px-2.5 py-1 text-[12px] font-medium text-foreground"
              >
                <span
                  class="flex h-4 w-4 flex-none items-center justify-center rounded-full bg-primary/15 text-[10px] font-bold text-primary"
                  >{i + 1}</span
                >
                {category.name}
                <span class="text-foreground-muted"
                  >· {category.skuCount} SKU{category.skuCount === 1 ? '' : 's'}</span
                >
              </span>
            {/each}
          </div>
        </Card>
      {/if}

      <Card class="p-6">
        <h3 class="mb-4 text-sm font-semibold text-foreground">
          {showValue ? 'Productos con mayor valor' : 'Productos con más existencia'}
        </h3>
        <div class="overflow-x-auto rounded-lg border border-border">
          <table class="w-full min-w-0 text-xs">
            <thead class="border-b border-border bg-surface-muted/50">
              <tr>
                <th class="px-3 py-2 text-left font-semibold text-foreground">Producto</th>
                <th class="hidden px-3 py-2 text-left font-semibold text-foreground sm:table-cell"
                  >SKU</th
                >
                <th class="px-3 py-2 text-right font-semibold text-foreground">Existencia</th>
                {#if showValue}
                  <th class="px-3 py-2 text-right font-semibold text-foreground">Valor</th>
                {/if}
                <th class="hidden px-3 py-2 text-right font-semibold text-foreground sm:table-cell">
                  Vence
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-border">
              {#each summary.topProducts as product (product.inventoryItemId)}
                <tr class="hover:bg-surface-muted/30">
                  <td class="px-3 py-2 text-foreground">
                    {#if product.productId != null}
                      <a href="/products/{product.productId}" class="hover:underline"
                        >{product.productName}</a
                      >
                    {:else}
                      {product.productName}
                    {/if}
                    <span class="mt-0.5 block text-[11px] text-foreground-muted sm:hidden">
                      <span class="font-mono">{product.sku ?? '—'}</span>
                      {#if product.nearestExpiry}
                        · vence
                        <span class={expiryTone(product.nearestExpiry)}
                          >{formatDay(product.nearestExpiry)}</span
                        >
                      {/if}
                    </span>
                  </td>
                  <td class="hidden px-3 py-2 font-mono text-foreground-muted sm:table-cell">
                    {product.sku ?? '—'}
                  </td>
                  <td
                    class="whitespace-nowrap px-3 py-2 text-right font-mono tabular-nums text-foreground"
                  >
                    {QUANTITY.format(product.quantity)}
                    <span class="text-foreground-muted">{product.unit}</span>
                  </td>
                  {#if showValue}
                    <td class="px-3 py-2 text-right font-mono tabular-nums text-foreground">
                      {formatMoney(product.value)}
                    </td>
                  {/if}
                  <td
                    class="hidden px-3 py-2 text-right font-mono sm:table-cell {expiryTone(
                      product.nearestExpiry
                    )}"
                  >
                    {formatDay(product.nearestExpiry)}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </Card>
    {/if}
  </div>
{/if}
