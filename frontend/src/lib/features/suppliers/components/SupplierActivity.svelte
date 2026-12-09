<script lang="ts">
  /**
   * Compras y órdenes de compra del proveedor. Cada tarjeta aparece solo con su permiso
   * (`purchases:read`, `purchase_orders:read`) y usa la sucursal activa.
   */
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { branch } from '#lib/stores/branch.svelte.ts';
  import { formatDay } from '#lib/features/sales/quotation-labels.ts';
  import {
    formatCurrency,
    loadSupplierOrders,
    loadSupplierPurchases,
    ORDER_STATUS_LABELS,
    PURCHASE_STATUS_LABELS,
    type CurrencyTotal,
    type SupplierOrderSummary,
    type SupplierPurchaseSummary
  } from '#lib/features/suppliers/activity.ts';
  import type { Purchase } from '#lib/types/purchase.ts';
  import type { PurchaseOrder } from '#lib/types/purchase-order.ts';

  interface Props {
    supplierId: number;
  }

  let { supplierId }: Props = $props();

  type Section<T> = { loading: boolean; error: string | null; data: T | null };
  const idle = <T,>(): Section<T> => ({ loading: true, error: null, data: null });

  let canSeePurchases = $derived(permissions.hasPermission('purchases:read'));
  let canSeeOrders = $derived(permissions.hasPermission('purchase_orders:read'));

  let purchases = $state<Section<{ summary: SupplierPurchaseSummary; recent: Purchase[] }>>(idle());
  let orders = $state<Section<{ summary: SupplierOrderSummary; recent: PurchaseOrder[] }>>(idle());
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
    const id = supplierId;
    const branchId = branch.id;
    if (canSeePurchases) {
      void fill(
        current,
        () => loadSupplierPurchases(id, branchId),
        (s) => (purchases = s),
        'No se pudieron leer las compras.'
      );
    }
    if (canSeeOrders) {
      void fill(
        current,
        () => loadSupplierOrders(id, branchId),
        (s) => (orders = s),
        'No se pudieron leer las órdenes de compra.'
      );
    }
  }

  $effect(() => {
    void supplierId;
    void branch.id;
    void canSeePurchases;
    void canSeeOrders;
    load();
  });
</script>

{#snippet sectionState(section: Section<unknown>)}
  {#if section.loading}
    <div class="space-y-2 p-4" aria-busy="true">
      <div class="h-14 rounded-lg skeleton"></div>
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

{#snippet amounts(rows: CurrencyTotal[])}
  {#if rows.length === 0}
    <p class="font-mono text-xl font-bold text-foreground">{formatCurrency(0, 'USD')}</p>
  {:else}
    {#each rows as row (row.currency)}
      <p class="font-mono text-xl font-bold text-foreground">
        {formatCurrency(row.total, row.currency)}
      </p>
    {/each}
  {/if}
{/snippet}

{#snippet emptyState(message: string, href: string, action: string)}
  <div class="flex flex-col items-center px-4 py-6 text-center">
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
        ><path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2" /><path
          d="M9 5a2 2 0 012-2h2a2 2 0 012 2v0a2 2 0 01-2 2h-2a2 2 0 01-2-2z"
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

{#if canSeePurchases || canSeeOrders}
  <div class="grid gap-5 xl:grid-cols-2">
    {#if canSeeOrders}
      <section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
        <div class="border-b border-border p-4">
          <h3 class="text-sm font-semibold text-foreground">Órdenes de compra</h3>
        </div>
        {#if orders.data}
          {@const { summary, recent } = orders.data}
          <div class="grid gap-4 border-b border-border p-4 sm:grid-cols-2">
            <div>
              <p class="text-[10px] font-semibold uppercase tracking-wider text-foreground-subtle">
                Abiertas por recibir
              </p>
              {@render amounts(summary.openTotals)}
              <p class="mt-1 text-xs text-foreground-muted">
                {summary.openTotals.reduce((n, row) => n + row.count, 0)} órdenes abiertas
              </p>
            </div>
            <div>
              <p class="text-[10px] font-semibold uppercase tracking-wider text-foreground-subtle">
                Última orden
              </p>
              <p class="font-mono text-xl font-bold text-foreground">
                {formatDay(summary.lastOrderAt)}
              </p>
              <p class="mt-1 text-xs text-foreground-muted">{summary.orderCount} en total</p>
            </div>
          </div>
          {#if recent.length === 0}
            {@render emptyState(
              'Aún no hay órdenes de compra para este proveedor.',
              '/purchase-orders',
              'Ir a órdenes de compra'
            )}
          {:else}
            <ul class="divide-y divide-border">
              {#each recent as order (order.id)}
                <li>
                  <a
                    href="/purchase-orders/{order.id}"
                    class="flex items-center justify-between gap-3 px-4 py-3 hover:bg-surface-muted/40"
                  >
                    <div class="min-w-0">
                      <p class="truncate font-mono text-sm text-foreground">{order.code}</p>
                      <p class="text-[11px] text-foreground-muted">
                        {formatDay(order.order_date)} · {ORDER_STATUS_LABELS[order.status] ??
                          order.status}
                      </p>
                    </div>
                    <span class="flex-none font-mono text-sm tabular-nums text-foreground">
                      {formatCurrency(order.total, order.currency)}
                    </span>
                  </a>
                </li>
              {/each}
            </ul>
          {/if}
        {:else}
          {@render sectionState(orders)}
        {/if}
      </section>
    {/if}

    {#if canSeePurchases}
      <section class="overflow-hidden rounded-xl border border-border bg-surface-elevated">
        <div class="border-b border-border p-4">
          <h3 class="text-sm font-semibold text-foreground">Compras recibidas</h3>
        </div>
        {#if purchases.data}
          {@const { summary, recent } = purchases.data}
          <div class="grid gap-4 border-b border-border p-4 sm:grid-cols-2">
            <div>
              <p class="text-[10px] font-semibold uppercase tracking-wider text-foreground-subtle">
                Compras {summary.year}
              </p>
              {@render amounts(summary.yearTotals)}
              <p class="mt-1 text-xs text-foreground-muted">
                {summary.yearTotals.reduce((n, row) => n + row.count, 0)} recepciones este año
              </p>
            </div>
            <div>
              <p class="text-[10px] font-semibold uppercase tracking-wider text-foreground-subtle">
                Última compra
              </p>
              <p class="font-mono text-xl font-bold text-foreground">
                {formatDay(summary.lastPurchaseAt)}
              </p>
              <p class="mt-1 text-xs text-foreground-muted">{summary.purchaseCount} en total</p>
            </div>
          </div>
          {#if recent.length === 0}
            {@render emptyState(
              'Aún no hay compras de este proveedor.',
              '/purchases',
              'Ir a compras'
            )}
          {:else}
            <ul class="divide-y divide-border">
              {#each recent as purchase (purchase.id)}
                <li>
                  <a
                    href="/purchases/{purchase.id}"
                    class="flex items-center justify-between gap-3 px-4 py-3 hover:bg-surface-muted/40"
                  >
                    <div class="min-w-0">
                      <p class="truncate font-mono text-sm text-foreground">
                        {purchase.code}
                        {#if purchase.supplier_invoice_number}
                          <span class="font-sans text-xs text-foreground-muted">
                            · Fact. {purchase.supplier_invoice_number}
                          </span>
                        {/if}
                      </p>
                      <p class="text-[11px] text-foreground-muted">
                        {formatDay(purchase.purchase_date)} · {PURCHASE_STATUS_LABELS[
                          purchase.status
                        ] ?? purchase.status}
                      </p>
                    </div>
                    <span class="flex-none font-mono text-sm tabular-nums text-foreground">
                      {formatCurrency(purchase.total, purchase.currency)}
                    </span>
                  </a>
                </li>
              {/each}
            </ul>
          {/if}
        {:else}
          {@render sectionState(purchases)}
        {/if}
      </section>
    {/if}
  </div>
{/if}
