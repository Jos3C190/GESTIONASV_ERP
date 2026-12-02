<script lang="ts">
  /**
   * Cotizaciones: buscar por código o cliente y filtrar por estado. La fila entera abre la cotización;
   * en el teléfono se ven como tarjetas.
   */
  import { untrack } from 'svelte';
  import { goto } from '$app/navigation';
  import { HttpError } from '#lib/api/client.ts';
  import { salesApi } from '#lib/api/sales.ts';
  import { branch } from '#lib/stores/branch.svelte.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import {
    STATUS_FILTERS,
    formatDay,
    formatMoney,
    statusBadge,
    statusLabel
  } from '#lib/features/sales/quotation-labels.ts';
  import type { SalesQuotation } from '#lib/types/sales.ts';

  let items = $state<SalesQuotation[]>([]);
  let loading = $state(true);
  let error = $state<string | null>(null);
  let status = $state('');
  let search = $state('');
  let term = $state('');
  let page = $state(1);
  let pages = $state(1);
  let total = $state(0);
  let generation = 0;

  const filtered = $derived(Boolean(status || term));

  async function load() {
    const current = ++generation;
    loading = true;
    error = null;
    try {
      const response = await salesApi.quotations({
        branch_id: branch.id,
        status: status || undefined,
        search: term || undefined,
        page,
        size: 20
      });
      if (generation !== current) return;
      items = response.items;
      pages = response.meta.pages;
      total = response.meta.total;
    } catch (cause) {
      if (generation === current)
        error =
          cause instanceof HttpError ? cause.message : 'No se pudieron cargar las cotizaciones.';
    } finally {
      if (generation === current) loading = false;
    }
  }

  // La búsqueda espera a que se deje de escribir.
  $effect(() => {
    const value = search.trim();
    const timer = window.setTimeout(() => (term = value), 300);
    return () => window.clearTimeout(timer);
  });

  $effect(() => {
    void branch.id;
    void status;
    void term;
    // Sin seguir `page`: paginar llama a load() directo y no debe volver a la página 1.
    untrack(() => {
      page = 1;
      void load();
    });
  });

  function clearFilters() {
    status = '';
    search = '';
    term = '';
  }
</script>

<svelte:head><title>Cotizaciones de venta | GestionaSV</title></svelte:head>
<div class="space-y-4">
  <header class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
    <div>
      <p class="text-xs font-semibold uppercase tracking-widest text-primary">Ventas</p>
      <h1 class="page-title-echo mt-1 text-2xl font-bold text-foreground">Cotizaciones de venta</h1>
      <p class="mt-1 max-w-2xl text-sm text-foreground-muted">
        Una propuesta de precios para el cliente. Cuando la acepta, se convierte en pedido. Cotizar
        no aparta ni descuenta inventario.
      </p>
    </div>
    <div class="flex gap-2">
      <a
        class="flex h-10 items-center rounded-lg border border-border px-4 text-sm text-foreground hover:bg-surface-hover"
        href="/sales">Pedidos</a
      >
      {#if permissions.hasPermission('sales_quotations:manage')}
        <a
          class="flex h-10 items-center rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground"
          href="/sales/quotations/new">Nueva cotización</a
        >
      {/if}
    </div>
  </header>

  <section
    class="space-y-3 rounded-xl border border-border bg-surface p-3 sm:p-4"
    aria-label="Filtros"
  >
    <label class="relative block">
      <span class="sr-only">Buscar cotizaciones</span>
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
        placeholder="Buscar por código de la cotización o cliente"
        bind:value={search}
      />
    </label>
    <div class="flex flex-wrap items-center gap-2">
      <div class="-mx-1 flex gap-1 overflow-x-auto px-1" role="group" aria-label="Estado">
        {#each STATUS_FILTERS as option (option.value)}
          <button
            type="button"
            aria-pressed={status === option.value}
            class={[
              'h-8 shrink-0 rounded-full border px-3 text-xs font-medium',
              status === option.value
                ? 'border-foreground bg-foreground text-surface'
                : 'border-border text-foreground-muted hover:text-foreground'
            ]}
            onclick={() => (status = option.value)}>{option.label}</button
          >
        {/each}
      </div>
      <span class="ml-auto text-xs text-foreground-muted" data-testid="quotations-total"
        >{total} cotizaci{total === 1 ? 'ón' : 'ones'} · {branch.label}</span
      >
      {#if filtered}
        <button
          type="button"
          class="text-xs font-medium text-primary hover:underline"
          onclick={clearFilters}>Quitar filtros</button
        >
      {/if}
    </div>
  </section>

  {#if error}<div
      class="rounded-lg border border-danger/30 bg-danger/10 px-4 py-3 text-sm text-danger"
      role="alert"
    >
      {error}<button class="ml-3 underline" onclick={() => void load()}>Reintentar</button>
    </div>{/if}

  <section class="overflow-hidden rounded-xl border border-border bg-surface">
    {#if loading}
      <div class="space-y-2 p-4" aria-busy="true">
        {#each [1, 2, 3] as row (row)}<div class="skeleton h-12 w-full rounded-md"></div>{/each}
      </div>
    {:else if items.length === 0}
      <div class="flex flex-col items-center gap-2 p-10 text-center">
        <span
          class="flex h-12 w-12 items-center justify-center rounded-full bg-surface-muted text-foreground-subtle"
          aria-hidden="true"
        >
          <svg
            class="h-6 w-6"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"><path d="M6 3h9l4 4v14H6z" /><path d="M9 12h6M9 16h4" /></svg
          >
        </span>
        <p class="font-medium text-foreground">
          {filtered
            ? 'Ninguna cotización coincide con los filtros.'
            : 'Todavía no hay cotizaciones.'}
        </p>
        <p class="text-sm text-foreground-muted">
          {filtered
            ? 'Prueba con otro nombre o quita los filtros.'
            : 'Crea una con un cliente y los productos de la lista de precios.'}
        </p>
        {#if filtered}
          <button
            type="button"
            class="mt-2 rounded-lg border border-border px-4 py-2 text-sm text-foreground"
            onclick={clearFilters}>Quitar filtros</button
          >
        {:else if permissions.hasPermission('sales_quotations:manage')}
          <a
            class="mt-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground"
            href="/sales/quotations/new">Nueva cotización</a
          >
        {/if}
      </div>
    {:else}
      <!-- Teléfono: tarjetas. -->
      <ul class="divide-y divide-border md:hidden">
        {#each items as quote (quote.id)}
          <li>
            <a
              href={`/sales/quotations/${quote.id}`}
              class="block space-y-2 p-4 hover:bg-surface-hover"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0">
                  <p class="truncate font-medium text-foreground">{quote.customer_name}</p>
                  <p class="font-mono text-xs text-foreground-muted">{quote.code}</p>
                </div>
                <span class="shrink-0 font-semibold tabular-nums text-foreground"
                  >{formatMoney(quote.total)}</span
                >
              </div>
              <div class="flex flex-wrap items-center gap-1.5 text-xs">
                <span class={`rounded-full px-2 py-0.5 ${statusBadge(quote)}`}
                  >{statusLabel(quote)}</span
                >
                {#if quote.sale_code}<span class="text-primary">Pedido {quote.sale_code}</span>{/if}
                <span class="ml-auto text-foreground-muted"
                  >Vence {formatDay(quote.valid_until)}</span
                >
              </div>
            </a>
          </li>
        {/each}
      </ul>

      <!-- Computadora: tabla con la fila entera clicable. -->
      <div class="hidden overflow-x-auto md:block">
        <table class="w-full text-left text-sm">
          <thead class="bg-surface-muted text-xs uppercase tracking-wide text-foreground-muted">
            <tr>
              <th class="px-4 py-3 font-medium">Cotización</th>
              <th class="px-4 py-3 font-medium">Cliente</th>
              <th class="px-4 py-3 font-medium">Fecha / vigencia</th>
              <th class="px-4 py-3 font-medium">Estado</th>
              <th class="px-4 py-3 text-right font-medium">Total</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            {#each items as quote (quote.id)}
              <tr
                class="cursor-pointer hover:bg-surface-hover"
                onclick={() => void goto(`/sales/quotations/${quote.id}`)}
              >
                <td class="px-4 py-3">
                  <a
                    href={`/sales/quotations/${quote.id}`}
                    class="font-mono text-xs text-primary hover:underline"
                    onclick={(event) => event.stopPropagation()}>{quote.code}</a
                  >
                </td>
                <td class="px-4 py-3">
                  <p class="font-medium text-foreground">{quote.customer_name}</p>
                  <p class="font-mono text-xs text-foreground-muted">{quote.customer_code}</p>
                </td>
                <td class="px-4 py-3 text-foreground-muted">
                  {formatDay(quote.quotation_date)}
                  <p class="text-xs">Vence {formatDay(quote.valid_until)}</p>
                </td>
                <td class="px-4 py-3">
                  <span class={`rounded-full px-2 py-0.5 text-xs ${statusBadge(quote)}`}
                    >{statusLabel(quote)}</span
                  >
                  {#if quote.sale_code}<p class="mt-1 text-xs text-primary">
                      Pedido {quote.sale_code}
                    </p>{/if}
                </td>
                <td class="px-4 py-3 text-right font-semibold tabular-nums text-foreground"
                  >{formatMoney(quote.total)}</td
                >
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </section>

  {#if pages > 1}
    <footer class="flex items-center justify-between text-sm text-foreground-muted">
      <span>Página {page} de {pages}</span>
      <div class="flex gap-2">
        <button
          class="h-9 rounded-lg border border-border px-3 disabled:opacity-40"
          disabled={page <= 1}
          onclick={() => {
            page--;
            void load();
          }}>Anterior</button
        >
        <button
          class="h-9 rounded-lg border border-border px-3 disabled:opacity-40"
          disabled={page >= pages}
          onclick={() => {
            page++;
            void load();
          }}>Siguiente</button
        >
      </div>
    </footer>
  {/if}
</div>
