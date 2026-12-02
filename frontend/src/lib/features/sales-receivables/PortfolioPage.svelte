<script lang="ts">
  /**
   * Cartera: cuánto deben los clientes y desde cuándo. Por defecto solo los clientes con saldo, los
   * más atrasados primero; la fila (o la tarjeta, en el teléfono) abre su estado de cuenta.
   */
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { HttpError } from '#lib/api/client.ts';
  import { salesReceivablesApi } from '#lib/api/sales-receivables.ts';
  import AgingBar from '#lib/features/sales-receivables/AgingBar.svelte';
  import { BUCKETS, sumCents, fromCents } from '#lib/features/sales-receivables/labels.ts';
  import { formatDay, formatMoney } from '#lib/features/sales/quotation-labels.ts';
  import type { AgingBucket, CustomerSummary } from '#lib/types/sales-receivables.ts';

  type View = 'balance' | 'overdue' | 'all';

  const head = 'px-4 py-3 text-xs font-medium uppercase tracking-wide text-foreground-muted';
  const cell = 'px-4 py-3 text-right tabular-nums';

  let rows = $state<CustomerSummary[]>([]);
  let loading = $state(true);
  let loadError = $state<string | null>(null);
  let search = $state('');
  let view = $state<View>('balance');

  const owes = (row: CustomerSummary) => Number(row.balance) > 0 || Number(row.credit) > 0;
  const late = (row: CustomerSummary) => Number(row.overdue) > 0;

  const counts = $derived({
    balance: rows.filter(owes).length,
    overdue: rows.filter(late).length,
    all: rows.length
  });
  const views: { value: View; label: string }[] = [
    { value: 'balance', label: 'Con saldo' },
    { value: 'overdue', label: 'Vencidos' },
    { value: 'all', label: 'Todos' }
  ];

  const visible = $derived(
    rows
      .filter((row) => (view === 'overdue' ? late(row) : view === 'balance' ? owes(row) : true))
      .filter((row) =>
        `${row.customer.name} ${row.customer.code}`.toLowerCase().includes(search.toLowerCase())
      )
      .sort(
        (a, b) =>
          Number(b.overdue) - Number(a.overdue) ||
          Number(b.balance) - Number(a.balance) ||
          a.customer.name.localeCompare(b.customer.name)
      )
  );
  const totals = $derived({
    balance: fromCents(sumCents(rows.map((row) => row.balance))),
    overdue: fromCents(sumCents(rows.map((row) => row.overdue))),
    credit: fromCents(sumCents(rows.map((row) => row.credit)))
  });
  const aging = $derived(
    Object.fromEntries(
      BUCKETS.map((bucket) => [bucket, fromCents(sumCents(rows.map((row) => row.aging[bucket])))])
    ) as Record<AgingBucket, string>
  );

  function clearFilters() {
    search = '';
    view = 'all';
  }

  onMount(async () => {
    try {
      rows = await salesReceivablesApi.portfolio();
    } catch (cause) {
      loadError = cause instanceof HttpError ? cause.message : 'No se pudo cargar la cartera.';
    } finally {
      loading = false;
    }
  });
</script>

{#if loading}
  <div class="space-y-3" aria-busy="true">
    <div class="grid gap-3 sm:grid-cols-3">
      {#each [1, 2, 3] as item (item)}<div class="skeleton h-20 rounded-xl"></div>{/each}
    </div>
    <div class="skeleton h-24 rounded-xl"></div>
    <div class="skeleton h-64 rounded-xl"></div>
  </div>
{:else if loadError}
  <div class="rounded-xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger" role="alert">
    {loadError}
  </div>
{:else if counts.balance === 0}
  <div
    class="flex flex-col items-center gap-3 rounded-xl border border-border bg-surface p-10 text-center"
  >
    <span
      class="flex h-12 w-12 items-center justify-center rounded-full bg-surface-muted text-foreground-subtle"
      aria-hidden="true"
    >
      <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
        ><path d="M5 12l4 4L19 6" /></svg
      >
    </span>
    <p class="font-medium text-foreground">No hay cuentas por cobrar.</p>
    <p class="text-sm text-foreground-muted">Todos los documentos emitidos están cobrados.</p>
    <a
      class="mt-1 rounded-lg border border-border px-4 py-2 text-sm text-foreground hover:bg-surface-hover"
      href="/sales/fiscal-documents">Ver documentos fiscales</a
    >
  </div>
{:else}
  <div class="space-y-4">
    <dl class="grid gap-3 sm:grid-cols-3">
      <div class="rounded-xl border border-border bg-surface p-4">
        <dt class="text-sm text-foreground-muted">Por cobrar</dt>
        <dd class="mt-1 text-xl font-semibold tabular-nums text-foreground">
          {formatMoney(totals.balance)}
        </dd>
        <dd class="text-xs text-foreground-muted">
          {counts.balance} cliente{counts.balance === 1 ? '' : 's'} con saldo
        </dd>
      </div>
      <div class="rounded-xl border border-border bg-surface p-4">
        <dt class="text-sm text-foreground-muted">Vencido</dt>
        <dd
          class="mt-1 text-xl font-semibold tabular-nums {Number(totals.overdue) > 0
            ? 'text-danger'
            : 'text-foreground'}"
        >
          {formatMoney(totals.overdue)}
        </dd>
        <dd class="text-xs text-foreground-muted">
          {counts.overdue === 0
            ? 'Nadie está atrasado'
            : `${counts.overdue} cliente${counts.overdue === 1 ? '' : 's'} atrasado${counts.overdue === 1 ? '' : 's'}`}
        </dd>
      </div>
      <div class="rounded-xl border border-border bg-surface p-4">
        <dt class="text-sm text-foreground-muted">Saldos a favor</dt>
        <dd class="mt-1 text-xl font-semibold tabular-nums text-foreground">
          {formatMoney(totals.credit)}
        </dd>
        <dd class="text-xs text-foreground-muted">Cobrado y sin aplicar a un documento</dd>
      </div>
    </dl>

    <AgingBar {aging} />

    <section
      class="space-y-3 rounded-xl border border-border bg-surface p-3 sm:p-4"
      aria-label="Filtros"
    >
      <label class="relative block">
        <span class="sr-only">Buscar cliente</span>
        <svg
          class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-foreground-subtle"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg
        >
        <input
          class="h-10 w-full rounded-lg border border-border bg-surface pl-9 pr-3 text-sm text-foreground placeholder:text-foreground-subtle focus:border-primary focus:outline-none"
          placeholder="Buscar cliente por nombre o código"
          bind:value={search}
        />
      </label>
      <div class="-mx-1 flex gap-1 overflow-x-auto px-1" role="group" aria-label="Mostrar">
        {#each views as option (option.value)}
          <button
            type="button"
            aria-pressed={view === option.value}
            class={[
              'h-8 shrink-0 rounded-full border px-3 text-xs font-medium',
              view === option.value
                ? 'border-foreground bg-foreground text-surface'
                : 'border-border text-foreground-muted hover:text-foreground'
            ]}
            onclick={() => (view = option.value)}
            >{option.label}
            <span class="ml-1 opacity-70">{counts[option.value]}</span></button
          >
        {/each}
      </div>
    </section>

    <section class="overflow-hidden rounded-xl border border-border bg-surface">
      {#if visible.length === 0}
        <div class="flex flex-col items-center gap-2 p-10 text-center">
          <p class="font-medium text-foreground">Ningún cliente coincide.</p>
          <p class="text-sm text-foreground-muted">Prueba con otro nombre o muestra todos.</p>
          <button
            type="button"
            class="mt-2 rounded-lg border border-border px-4 py-2 text-sm text-foreground"
            onclick={clearFilters}>Quitar filtros</button
          >
        </div>
      {:else}
        <!-- Teléfono: tarjetas. -->
        <ul class="divide-y divide-border md:hidden">
          {#each visible as row (row.customer.id)}
            <li>
              <a
                href="/sales/receivables/{row.customer.id}"
                class="block space-y-1.5 p-4 hover:bg-surface-hover"
              >
                <div class="flex items-start justify-between gap-3">
                  <div class="min-w-0">
                    <p class="truncate font-medium text-foreground">{row.customer.name}</p>
                    <p class="font-mono text-xs text-foreground-muted">{row.customer.code}</p>
                  </div>
                  <span class="shrink-0 font-semibold tabular-nums text-foreground"
                    >{formatMoney(row.balance)}</span
                  >
                </div>
                <div class="flex flex-wrap items-center gap-1.5 text-xs">
                  {#if late(row)}
                    <span class="rounded-full bg-danger/10 px-2 py-0.5 text-danger"
                      >Vencido {formatMoney(row.overdue)}</span
                    >
                  {:else if Number(row.balance) > 0}
                    <span class="rounded-full bg-success/10 px-2 py-0.5 text-success">Al día</span>
                  {/if}
                  {#if Number(row.credit) > 0}
                    <span class="rounded-full bg-primary/10 px-2 py-0.5 text-primary"
                      >A favor {formatMoney(row.credit)}</span
                    >
                  {/if}
                  {#if row.oldest_due}
                    <span class="ml-auto text-foreground-muted"
                      >Vence desde {formatDay(row.oldest_due)}</span
                    >
                  {/if}
                </div>
              </a>
            </li>
          {/each}
        </ul>

        <!-- Computadora: tabla con la fila entera clicable. -->
        <div class="hidden overflow-x-auto md:block">
          <table class="w-full text-sm">
            <thead class="bg-surface-muted">
              <tr>
                <th class="{head} text-left">Cliente</th>
                <th class="{head} text-right">Saldo</th>
                <th class="{head} text-right">Vencido</th>
                <th class="{head} text-right">Más de 90 días</th>
                <th class="{head} text-right">Saldo a favor</th>
                <th class="{head} text-left" title="Vencimiento del documento pendiente más antiguo"
                  >Vence desde</th
                >
              </tr>
            </thead>
            <tbody class="divide-y divide-border">
              {#each visible as row (row.customer.id)}
                <tr
                  class="cursor-pointer hover:bg-surface-hover"
                  onclick={() => void goto(`/sales/receivables/${row.customer.id}`)}
                >
                  <td class="px-4 py-3"
                    ><a
                      class="font-medium text-primary hover:underline"
                      href="/sales/receivables/{row.customer.id}"
                      onclick={(event) => event.stopPropagation()}>{row.customer.name}</a
                    >
                    <span class="block font-mono text-xs text-foreground-muted"
                      >{row.customer.code}</span
                    ></td
                  >
                  <td class="{cell} font-medium text-foreground">{formatMoney(row.balance)}</td>
                  <td
                    class="{cell} {late(row)
                      ? 'font-medium text-danger'
                      : 'text-foreground-subtle'}">{formatMoney(row.overdue)}</td
                  >
                  <td
                    class="{cell} {Number(row.aging.over_90) > 0
                      ? 'text-danger'
                      : 'text-foreground-subtle'}">{formatMoney(row.aging.over_90)}</td
                  >
                  <td
                    class="{cell} {Number(row.credit) > 0
                      ? 'text-primary'
                      : 'text-foreground-subtle'}">{formatMoney(row.credit)}</td
                  >
                  <td class="whitespace-nowrap px-4 py-3 text-foreground-muted"
                    >{formatDay(row.oldest_due)}</td
                  >
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </section>
  </div>
{/if}
