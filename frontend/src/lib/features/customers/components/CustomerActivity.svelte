<script lang="ts">
  /**
   * Actividad comercial del cliente en su ficha: saldo, últimos pedidos y últimos documentos
   * fiscales. Cada tarjeta aparece solo con su permiso y carga por su cuenta.
   */
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { branch } from '#lib/stores/branch.svelte.ts';
  import {
    ORDER_STATUS_BADGES,
    ORDER_STATUS_LABELS,
    formatDay,
    formatMoney
  } from '#lib/features/sales/quotation-labels.ts';
  import {
    FISCAL_DOCUMENT_LABELS,
    FISCAL_STATUS_LABELS
  } from '#lib/features/sales/fiscal-labels.ts';
  import {
    loadCustomerBalance,
    loadRecentDocuments,
    loadRecentOrders,
    type CustomerBalance
  } from '#lib/features/customers/activity.ts';
  import type { Sale } from '#lib/types/sales.ts';
  import type { FiscalDocument } from '#lib/types/sales-invoices.ts';

  interface Props {
    customerId: string;
  }

  let { customerId }: Props = $props();

  type Section<T> = { loading: boolean; error: string | null; data: T | null };
  const idle = <T,>(): Section<T> => ({ loading: true, error: null, data: null });

  let canSeeBalance = $derived(permissions.hasPermission('sales_receivables:read'));
  let canSeeOrders = $derived(permissions.hasPermission('sales:read'));
  let canSeeDocuments = $derived(permissions.hasPermission('sales_invoices:read'));

  let balance = $state<Section<CustomerBalance>>(idle());
  let orders = $state<Section<{ items: Sale[]; total: number }>>(idle());
  let documents = $state<Section<{ items: FiscalDocument[]; total: number }>>(idle());
  let generation = 0;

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
    const id = customerId;
    if (canSeeBalance) {
      void fill(
        current,
        () => loadCustomerBalance(id),
        (s) => (balance = s),
        'No se pudo leer el saldo.'
      );
    }
    if (canSeeOrders) {
      void fill(
        current,
        () => loadRecentOrders(id),
        (s) => (orders = s),
        'No se pudieron leer los pedidos.'
      );
    }
    if (canSeeDocuments) {
      void fill(
        current,
        () => loadRecentDocuments(id),
        (s) => (documents = s),
        'No se pudieron leer los documentos.'
      );
    }
  }

  $effect(() => {
    void customerId;
    void branch.id;
    void canSeeBalance;
    void canSeeOrders;
    void canSeeDocuments;
    load();
  });
</script>

{#snippet sectionState(section: Section<unknown>, rows: number)}
  {#if section.loading}
    <div class="space-y-2 p-4" aria-busy="true">
      {#each Array.from({ length: rows }, (_, i) => i) as row (row)}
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
        ><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline
          points="14 2 14 8 20 8"
        /></svg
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

{#if canSeeBalance || canSeeOrders || canSeeDocuments}
  <div class="space-y-4">
    {#if canSeeBalance}
      <section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
        <div class="flex items-center justify-between gap-3 border-b border-border p-4">
          <h2 class="font-semibold text-foreground">Saldo y crédito</h2>
          <a
            href="/sales/receivables/{customerId}"
            class="text-xs font-medium text-primary hover:underline">Ver estado de cuenta</a
          >
        </div>
        {#if balance.data}
          {@const data = balance.data}
          <dl class="grid grid-cols-2 gap-4 p-4 sm:grid-cols-4">
            <div>
              <dt class="text-xs text-foreground-muted">Saldo pendiente</dt>
              <dd class="mt-1 font-mono text-lg font-semibold tabular-nums text-foreground">
                {formatMoney(data.balance)}
              </dd>
            </div>
            <div>
              <dt class="text-xs text-foreground-muted">Vencido</dt>
              <dd
                class="mt-1 font-mono text-lg font-semibold tabular-nums {data.overdue > 0
                  ? 'text-danger'
                  : 'text-foreground'}"
              >
                {formatMoney(data.overdue)}
              </dd>
            </div>
            <div>
              <dt class="text-xs text-foreground-muted">Crédito disponible</dt>
              <dd class="mt-1 font-mono text-lg font-semibold tabular-nums text-foreground">
                {data.available != null ? formatMoney(data.available) : 'Sin límite'}
              </dd>
              {#if data.creditLimit != null}
                <p class="text-[11px] text-foreground-muted">
                  de {formatMoney(data.creditLimit)}
                </p>
              {/if}
            </div>
            <div>
              <dt class="text-xs text-foreground-muted">Saldo a favor</dt>
              <dd class="mt-1 font-mono text-lg font-semibold tabular-nums text-foreground">
                {formatMoney(data.credit)}
              </dd>
            </div>
          </dl>
        {:else}
          {@render sectionState(balance, 1)}
        {/if}
      </section>
    {/if}

    {#if canSeeOrders}
      <section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
        <div class="flex items-center justify-between gap-3 border-b border-border p-4">
          <h2 class="font-semibold text-foreground">Últimos pedidos</h2>
          {#if orders.data && orders.data.total > orders.data.items.length}
            <span class="text-xs text-foreground-muted">{orders.data.total} en total</span>
          {/if}
        </div>
        {#if orders.data}
          {#if orders.data.items.length === 0}
            {@render emptyState('Este cliente aún no tiene pedidos.', '/sales/new', 'Nuevo pedido')}
          {:else}
            <ul class="divide-y divide-border">
              {#each orders.data.items as order (order.id)}
                <li>
                  <a
                    href="/sales/{order.id}"
                    class="flex items-center justify-between gap-3 px-4 py-3 hover:bg-surface-muted/40"
                  >
                    <div class="min-w-0">
                      <p class="font-mono text-sm text-foreground">{order.code}</p>
                      <p class="text-xs text-foreground-muted">{formatDay(order.created_at)}</p>
                    </div>
                    <div class="flex flex-none items-center gap-3">
                      <span
                        class="rounded-md px-1.5 py-0.5 text-[11px] font-medium {ORDER_STATUS_BADGES[
                          order.status
                        ]}">{ORDER_STATUS_LABELS[order.status]}</span
                      >
                      <span class="font-mono text-sm tabular-nums text-foreground"
                        >{formatMoney(order.total)}</span
                      >
                    </div>
                  </a>
                </li>
              {/each}
            </ul>
          {/if}
        {:else}
          {@render sectionState(orders, 3)}
        {/if}
      </section>
    {/if}

    {#if canSeeDocuments}
      <section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
        <div class="flex items-center justify-between gap-3 border-b border-border p-4">
          <h2 class="font-semibold text-foreground">Últimos documentos fiscales</h2>
          {#if documents.data && documents.data.total > documents.data.items.length}
            <span class="text-xs text-foreground-muted">{documents.data.total} en total</span>
          {/if}
        </div>
        {#if documents.data}
          {#if documents.data.items.length === 0}
            {@render emptyState(
              'Este cliente aún no tiene documentos emitidos.',
              '/sales/fiscal-documents',
              'Ver documentos fiscales'
            )}
          {:else}
            <ul class="divide-y divide-border">
              {#each documents.data.items as document (document.id)}
                <li>
                  <a
                    href="/sales/fiscal-documents/{document.id}"
                    class="flex items-center justify-between gap-3 px-4 py-3 hover:bg-surface-muted/40"
                  >
                    <div class="min-w-0">
                      <p class="text-sm text-foreground">
                        {FISCAL_DOCUMENT_LABELS[document.document_type]}
                        {#if document.sale_code}
                          <span class="font-mono text-foreground-muted">· {document.sale_code}</span
                          >
                        {/if}
                      </p>
                      <p class="truncate font-mono text-[11px] text-foreground-muted">
                        {document.control_number ?? 'Sin número de control'} · {formatDay(
                          document.issued_at
                        )}
                      </p>
                    </div>
                    <div class="flex flex-none flex-col items-end">
                      <span class="font-mono text-sm tabular-nums text-foreground"
                        >{formatMoney(document.total)}</span
                      >
                      <span class="text-[11px] text-foreground-muted"
                        >{FISCAL_STATUS_LABELS[document.status]}</span
                      >
                    </div>
                  </a>
                </li>
              {/each}
            </ul>
          {/if}
        {:else}
          {@render sectionState(documents, 3)}
        {/if}
      </section>
    {/if}
  </div>
{/if}
