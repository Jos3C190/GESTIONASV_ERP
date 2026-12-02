<script lang="ts">
  /**
   * Devoluciones de la sucursal: de quién son, qué devolvieron y en qué va cada una. Las que esperan
   * revisión salen arriba y resaltadas; la tarjeta entera abre el pedido donde se gestionan.
   */
  import { HttpError } from '#lib/api/client.ts';
  import { salesApi } from '#lib/api/sales.ts';
  import { branch } from '#lib/stores/branch.svelte.ts';
  import { formatUnitLabel } from '#lib/features/sales/unit-label.ts';
  import { formatQuantity } from '#lib/features/sales/quotation-labels.ts';
  import type { SalesReturn, SalesReturnStatus } from '#lib/types/sales.ts';

  type Filter = '' | 'pending' | SalesReturnStatus;

  let items = $state<SalesReturn[]>([]);
  let loading = $state(true);
  let error = $state<string | null>(null);
  let search = $state('');
  let filter = $state<Filter>('');
  let generation = 0;

  const statusNames: Record<SalesReturnStatus, string> = {
    draft: 'Borrador',
    received: 'Recibida · pendiente de revisión',
    under_review: 'En revisión parcial',
    accepted: 'Aceptada',
    rejected: 'Rechazada',
    mixed: 'Mixta',
    cancelled: 'Cancelada'
  };

  const statusStyles: Record<SalesReturnStatus, string> = {
    draft: 'border-border bg-surface-muted text-foreground-muted',
    received: 'border-warning/30 bg-warning/10 text-warning',
    under_review: 'border-primary/30 bg-primary/10 text-primary',
    accepted: 'border-success/30 bg-success/10 text-success',
    rejected: 'border-danger/30 bg-danger/10 text-danger',
    mixed: 'border-primary/30 bg-primary/10 text-primary',
    cancelled: 'border-border bg-surface-muted text-foreground-muted'
  };

  /** Etiquetas cortas de los filtros. */
  const filterNames: Record<SalesReturnStatus, string> = {
    draft: 'Borrador',
    received: 'Recibida',
    under_review: 'En revisión',
    accepted: 'Aceptada',
    rejected: 'Rechazada',
    mixed: 'Mixta',
    cancelled: 'Cancelada'
  };

  const isPending = (item: SalesReturn) =>
    item.status === 'received' || item.status === 'under_review';

  function matches(item: SalesReturn, value: Filter): boolean {
    if (value === '') return true;
    if (value === 'pending') return isPending(item);
    return item.status === value;
  }

  const filters = $derived.by(() => {
    const options: { value: Filter; label: string; count: number }[] = [
      { value: '', label: 'Todas', count: items.length },
      { value: 'pending', label: 'Por revisar', count: items.filter(isPending).length }
    ];
    for (const status of Object.keys(filterNames) as SalesReturnStatus[]) {
      if (status === 'received' || status === 'under_review') continue;
      const count = items.filter((item) => item.status === status).length;
      if (count > 0) options.push({ value: status, label: filterNames[status], count });
    }
    return options;
  });

  const filteredItems = $derived.by(() => {
    const term = search.trim().toLocaleLowerCase('es-SV');
    return items
      .filter((item) => {
        if (!matches(item, filter)) return false;
        if (!term) return true;
        return [
          item.code,
          item.sale_code ?? '',
          item.customer_name ?? '',
          ...item.lines.flatMap((line) => [line.product_name, line.product_sku, line.delivery_code])
        ].some((value) => value.toLocaleLowerCase('es-SV').includes(term));
      })
      .sort((a, b) => Number(isPending(b)) - Number(isPending(a)));
  });
  const hasActiveFilters = $derived(search.trim().length > 0 || filter !== '');

  async function load() {
    const current = ++generation;
    loading = true;
    error = null;
    items = [];
    try {
      const result = await salesApi.returns();
      if (generation === current) items = result;
    } catch (cause) {
      if (generation === current) {
        error =
          cause instanceof HttpError ? cause.message : 'No se pudieron cargar las devoluciones.';
      }
    } finally {
      if (generation === current) loading = false;
    }
  }

  $effect(() => {
    const selectedBranch = branch.id;
    void selectedBranch;
    void load();
  });

  function clearFilters() {
    search = '';
    filter = '';
  }

  const dateFormat = new Intl.DateTimeFormat('es-SV', {
    timeZone: 'America/El_Salvador',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit'
  });
</script>

<svelte:head><title>Devoluciones | GestionaSV</title></svelte:head>

<div class="space-y-4">
  <header class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
    <div>
      <p class="text-xs font-semibold uppercase tracking-widest text-primary">Ventas</p>
      <h1 class="page-title-echo mt-1 text-2xl font-bold text-foreground">Devoluciones</h1>
      <p class="mt-1 max-w-3xl text-sm text-foreground-muted">
        Productos que los clientes regresan después de una entrega. Se registran, reciben y revisan
        desde el pedido de origen; aquí ves en qué va cada una.
      </p>
    </div>
    <a
      class="flex h-10 w-fit items-center rounded-lg border border-border px-4 text-sm text-foreground hover:bg-surface-hover"
      href="/sales">Ver pedidos</a
    >
  </header>

  <section
    class="space-y-3 rounded-xl border border-border bg-surface p-3 sm:p-4"
    aria-label="Filtros de devoluciones"
  >
    <label class="relative block">
      <span class="sr-only">Buscar devolución, producto o entrega</span>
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
        bind:value={search}
        placeholder="Buscar por cliente, pedido, código, producto o entrega"
      />
    </label>
    <div class="flex flex-wrap items-center gap-2">
      <div class="-mx-1 flex gap-1 overflow-x-auto px-1" role="group" aria-label="Estado">
        {#each filters as option (option.value)}
          <button
            type="button"
            aria-pressed={filter === option.value}
            class={[
              'h-8 shrink-0 rounded-full border px-3 text-xs font-medium',
              filter === option.value
                ? 'border-foreground bg-foreground text-surface'
                : 'border-border text-foreground-muted hover:text-foreground'
            ]}
            onclick={() => (filter = option.value)}
            >{option.label} <span class="ml-1 opacity-70">{option.count}</span></button
          >
        {/each}
      </div>
      <p
        class="ml-auto text-xs text-foreground-muted"
        role="status"
        aria-live="polite"
        aria-atomic="true"
      >
        {#if hasActiveFilters}
          Filtros aplicados · {filteredItems.length} de {items.length} resultados
        {:else}
          {items.length} devoluci{items.length === 1 ? 'ón' : 'ones'} · {branch.label}
        {/if}
      </p>
      {#if hasActiveFilters}
        <button
          type="button"
          class="text-xs font-medium text-primary hover:underline"
          onclick={clearFilters}>Quitar filtros</button
        >
      {/if}
    </div>
  </section>

  {#if loading}
    <div class="space-y-3" aria-busy="true">
      {#each [1, 2, 3] as row (row)}<div class="skeleton h-28 w-full rounded-xl"></div>{/each}
    </div>
  {:else if error}
    <div
      class="flex flex-col gap-3 rounded-lg border border-danger/30 bg-danger/10 px-4 py-3 text-sm text-danger sm:flex-row sm:items-center sm:justify-between"
      role="alert"
    >
      <span>{error}</span>
      <button
        class="w-fit rounded-md border border-danger/30 px-3 py-2 font-medium"
        onclick={() => void load()}>Reintentar</button
      >
    </div>
  {:else if filteredItems.length === 0}
    <section
      class="flex flex-col items-center gap-2 rounded-xl border border-border bg-surface p-10 text-center"
    >
      <span
        class="flex h-12 w-12 items-center justify-center rounded-full bg-surface-muted text-foreground-subtle"
        aria-hidden="true"
      >
        <svg
          class="h-6 w-6"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"><path d="M9 14 4 9l5-5" /><path d="M4 9h11a5 5 0 0 1 0 10h-3" /></svg
        >
      </span>
      <h2 class="font-medium text-foreground">
        {items.length === 0
          ? 'Todavía no hay devoluciones'
          : 'No hay resultados para estos filtros'}
      </h2>
      <p class="max-w-xl text-sm text-foreground-muted">
        {items.length === 0
          ? 'Se registran desde un pedido con entrega confirmada. Después podrás darles seguimiento aquí.'
          : 'Prueba con otro cliente, código o estado.'}
      </p>
      {#if items.length === 0}
        <a
          class="mt-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground"
          href="/sales">Ir a pedidos</a
        >
      {:else}
        <button
          type="button"
          class="mt-2 rounded-lg border border-border px-4 py-2 text-sm text-foreground"
          onclick={clearFilters}>Quitar filtros</button
        >
      {/if}
    </section>
  {:else}
    <ul class="space-y-3" aria-label="Devoluciones registradas">
      {#each filteredItems as item (item.id)}
        <li>
          <a
            href={`/sales/${item.sale_id}#sales-returns-heading`}
            aria-label={`${item.code}: ${isPending(item) ? 'revisar' : 'ver'} en el pedido`}
            class={[
              'block space-y-3 rounded-xl border bg-surface p-4 hover:bg-surface-hover',
              isPending(item) ? 'border-warning/40' : 'border-border'
            ]}
          >
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div class="min-w-0">
                <p class="truncate font-medium text-foreground">
                  {item.customer_name ?? 'Cliente del pedido'}
                </p>
                <p class="text-xs text-foreground-muted">
                  <span class="font-mono text-primary">{item.code}</span>
                  {#if item.sale_code}· pedido <span class="font-mono">{item.sale_code}</span>{/if}
                  · {dateFormat.format(new Date(item.created_at))}
                </p>
              </div>
              <span
                class={`w-fit shrink-0 rounded-full border px-2.5 py-1 text-xs font-semibold ${statusStyles[item.status]}`}
                >{statusNames[item.status]}</span
              >
            </div>
            <ul class="flex flex-wrap gap-1.5" aria-label="Productos devueltos">
              {#each item.lines as line (line.id)}
                <li
                  class="rounded-md border border-border bg-surface-muted px-2 py-1 text-xs text-foreground"
                >
                  {line.product_name} · {line.product_sku} · {formatQuantity(
                    line.quantity_received_base
                  )}
                  {formatUnitLabel(line.base_unit_name)}
                </li>
              {/each}
            </ul>
            <p class="flex items-center justify-between gap-2 text-xs text-foreground-muted">
              <span
                >Entrega {item.lines
                  .map((line) => line.delivery_code)
                  .filter((value, index, all) => all.indexOf(value) === index)
                  .join(', ')}</span
              >
              <span class="shrink-0 font-medium text-primary"
                >{isPending(item) ? 'Revisar en el pedido' : 'Ver en el pedido'} →</span
              >
            </p>
          </a>
        </li>
      {/each}
    </ul>
  {/if}
</div>
