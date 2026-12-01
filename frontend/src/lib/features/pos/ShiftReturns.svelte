<script lang="ts">
  /** Devoluciones hechas en el turno, una por una (sin suma: el cierre sigue siendo ciego). */
  import Badge from '#lib/components/ui/Badge.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import { posSalesApi } from '#lib/api/pos.ts';
  import type { PosReturnOut } from '#lib/types/pos.ts';
  import { formatDateTime, formatMoney } from './format.ts';

  interface Props {
    shiftId: string;
  }

  let { shiftId }: Props = $props();
  let items = $state<PosReturnOut[]>([]);
  let loading = $state(true);
  let error = $state<string | null>(null);

  const METHOD: Record<string, string> = {
    cash: 'efectivo',
    card: 'tarjeta',
    transfer: 'transferencia'
  };

  async function load(id: string) {
    loading = true;
    error = null;
    try {
      items = await posSalesApi.shiftReturns(id);
    } catch (err) {
      error = err instanceof Error ? err.message : 'No se pudieron cargar las devoluciones.';
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    void load(shiftId);
  });
</script>

<section aria-labelledby="shift-returns-title">
  <h3 id="shift-returns-title" class="text-sm font-semibold text-foreground">
    Devoluciones del turno
  </h3>
  {#if loading}
    <div class="mt-2 h-12 rounded-lg skeleton"></div>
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
  {:else if items.length === 0}
    <p class="mt-2 text-sm text-foreground-muted">Ninguna devolución en este turno.</p>
  {:else}
    <ul class="mt-2 divide-y divide-border">
      {#each items as item (item.id)}
        <li class="flex items-start justify-between gap-3 py-2 text-sm">
          <div class="min-w-0">
            <p class="font-medium text-foreground">{item.code} · de {item.sale_code}</p>
            <p class="truncate text-foreground-muted">
              {item.reason} · autorizó {item.authorized_by_name}
            </p>
            <p class="text-xs text-foreground-subtle">{formatDateTime(item.created_at)}</p>
          </div>
          <div class="flex flex-none flex-col items-end gap-1">
            <span class="font-semibold tabular-nums text-danger"
              >−{formatMoney(item.amount)} · {METHOD[item.method]}</span
            >
            <Badge variant={item.refund_code ? 'success' : 'warning'}
              >{item.refund_code ? `Reintegro ${item.refund_code}` : 'Ajuste en emisión'}</Badge
            >
          </div>
        </li>
      {/each}
    </ul>
  {/if}
</section>
