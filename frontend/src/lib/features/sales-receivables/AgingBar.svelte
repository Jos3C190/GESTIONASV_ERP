<script lang="ts">
  /**
   * Antigüedad de saldos: una barra con la proporción de cada tramo y, debajo, el monto de cada uno.
   * Verde lo que aún no vence; de amarillo a rojo lo vencido según los días.
   */
  import { BUCKETS, BUCKET_LABELS, sumCents } from '#lib/features/sales-receivables/labels.ts';
  import { formatMoney } from '#lib/features/sales/quotation-labels.ts';
  import type { AgingBucket } from '#lib/types/sales-receivables.ts';

  let { aging }: { aging: Record<AgingBucket, string> } = $props();

  const TONES: Record<AgingBucket, string> = {
    current: 'bg-success',
    '1_30': 'bg-warning',
    '31_60': 'bg-warning/70',
    '61_90': 'bg-danger/70',
    over_90: 'bg-danger'
  };

  const total = $derived(sumCents(BUCKETS.map((bucket) => aging[bucket])));
</script>

<section class="space-y-3 rounded-xl border border-border bg-surface p-4" aria-label="Antigüedad">
  <h2 class="text-sm font-medium text-foreground">Antigüedad de los saldos</h2>
  {#if total > 0}
    <div class="flex h-2.5 overflow-hidden rounded-full bg-surface-muted" aria-hidden="true">
      {#each BUCKETS as bucket (bucket)}
        {@const cents = sumCents([aging[bucket]])}
        {#if cents > 0}
          <span class={TONES[bucket]} style:width="{(cents / total) * 100}%"></span>
        {/if}
      {/each}
    </div>
  {/if}
  <dl class="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-5">
    {#each BUCKETS as bucket (bucket)}
      {@const zero = sumCents([aging[bucket]]) === 0}
      <div>
        <dt class="flex items-center gap-1.5 text-xs text-foreground-muted">
          <span class="h-2 w-2 shrink-0 rounded-full {TONES[bucket]}" aria-hidden="true"></span>
          {BUCKET_LABELS[bucket]}
        </dt>
        <dd class="tabular-nums {zero ? 'text-foreground-subtle' : 'font-medium text-foreground'}">
          {formatMoney(aging[bucket])}
        </dd>
      </div>
    {/each}
  </dl>
</section>
