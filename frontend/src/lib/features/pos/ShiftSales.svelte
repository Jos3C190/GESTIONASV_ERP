<script lang="ts">
  /**
   * Ventas del turno, una por una (número, documento, cliente, total y estado). No muestra la
   * suma: el cierre sigue siendo ciego.
   */
  import Badge from '#lib/components/ui/Badge.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import { posSalesApi } from '#lib/api/pos.ts';
  import type { PosSaleOut } from '#lib/types/pos.ts';
  import { formatDateTime, formatMoney, saleDocumentStatus } from './format.ts';

  interface Props {
    shiftId: string;
  }

  let { shiftId }: Props = $props();
  let sales = $state<PosSaleOut[]>([]);
  let loading = $state(true);
  let error = $state<string | null>(null);

  async function load(id: string) {
    loading = true;
    error = null;
    try {
      sales = await posSalesApi.shiftSales(id);
    } catch (err) {
      error = err instanceof Error ? err.message : 'No se pudieron cargar las ventas del turno.';
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    void load(shiftId);
  });
</script>

<section aria-labelledby="shift-sales-title">
  <h3 id="shift-sales-title" class="text-sm font-semibold text-foreground">Ventas del turno</h3>
  {#if loading}
    <div class="mt-2 space-y-2">
      {#each [1, 2] as item (item)}<div class="h-12 rounded-lg skeleton"></div>{/each}
    </div>
  {:else if error}
    <div
      class="mt-2 rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-danger"
      role="alert"
    >
      <p>{error}</p>
      <Button class="mt-2" variant="secondary" size="sm" onclick={() => load(shiftId)}
        >Reintentar</Button
      >
    </div>
  {:else if sales.length === 0}
    <p class="mt-2 text-sm text-foreground-muted">Todavía no hay ventas en este turno.</p>
  {:else}
    <ul class="mt-2 divide-y divide-border">
      {#each sales as sale (sale.id)}
        {@const status = saleDocumentStatus(sale.document_status)}
        <li class="flex items-start justify-between gap-3 py-2 text-sm">
          <div class="min-w-0">
            <p class="font-medium text-foreground">
              {sale.code} · {sale.document_type === '03' ? 'Crédito fiscal' : 'Factura'}
            </p>
            <p class="truncate text-foreground-muted">{sale.customer_name}</p>
            <p class="text-xs text-foreground-subtle">{formatDateTime(sale.created_at)}</p>
          </div>
          <div class="flex flex-none flex-col items-end gap-1">
            <span class="font-semibold tabular-nums text-foreground">{formatMoney(sale.total)}</span
            >
            <Badge variant={status.variant}>{status.label}</Badge>
          </div>
        </li>
      {/each}
    </ul>
  {/if}
</section>
