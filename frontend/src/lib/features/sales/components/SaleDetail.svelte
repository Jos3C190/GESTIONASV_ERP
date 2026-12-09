<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { HttpError } from '#lib/api/client.ts';
  import { salesApi } from '#lib/api/sales.ts';
  import { salesInvoicesApi } from '#lib/api/sales-invoices.ts';
  import { RESPONSIBLE_DOCUMENT_LABELS, isSealed } from '#lib/features/sales/fiscal-labels.ts';
  import { formatUnitLabel } from '#lib/features/sales/unit-label.ts';
  import {
    DELIVERY_MODE_LABELS,
    DELIVERY_PROGRESS_LABELS,
    DOCUMENT_LABELS,
    ORDER_STATUS_BADGES,
    ORDER_STATUS_LABELS,
    formatDay,
    formatMoney,
    formatPercent,
    formatQuantity,
    formatUnitPrice,
    paymentLabel
  } from '#lib/features/sales/quotation-labels.ts';
  import { combinedDiscountPercent } from '#lib/features/sales/combined-discount.ts';
  import { branch } from '#lib/stores/branch.svelte.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import type { AutoDelivery, Sale } from '#lib/types/sales.ts';
  import type { FiscalDocument } from '#lib/types/sales-invoices.ts';
  import SalesDeliveryPanel from './SalesDeliveryPanel.svelte';
  import SalesInvoicePanel from './SalesInvoicePanel.svelte';
  import SalesReturnsPanel from './SalesReturnsPanel.svelte';

  type Action = 'confirm' | 'authorize' | 'authorize-credit' | 'return' | 'cancel';
  const VALID_DOCUMENT = ['issued', 'simulated', 'contingency'];

  let { id }: { id: string } = $props();
  let sale = $state<Sale | null>(null);
  let loading = $state(true);
  let busy = $state(false);
  let error = $state<string | null>(null);
  let text = $state('');
  let pending = $state<Exclude<Action, 'confirm'> | null>(null);
  let invoicedDocument = $state<FiscalDocument | null>(null);
  const invoiced = $derived(invoicedDocument !== null);
  let requesterName = $state('');
  let requesterType = $state('13');
  let requesterNumber = $state('');
  let notice = $state<string | null>(null);
  let generation = 0;
  onDestroy(() => generation++);

  const can = (code: string) => permissions.hasPermission(code);
  const branchName = $derived(
    sale ? (branch.branches.find((item) => item.id === sale?.branch_id)?.name ?? '') : ''
  );
  // Motivos de crédito (V5b): los autoriza quien controla el crédito y piden una nota.
  const CREDIT_CODES = ['credit_limit_exceeded', 'customer_overdue', 'customer_blocked'];
  const creditPending = $derived(
    Boolean(sale?.authorization_reasons.some((reason) => CREDIT_CODES.includes(reason.code)))
  );
  const discountPending = $derived(
    Boolean(sale?.authorization_reasons.some((reason) => !CREDIT_CODES.includes(reason.code)))
  );
  const canAuthorize = $derived(
    (!creditPending || can('sales_credit:authorize')) &&
      (!discountPending || can('sales_discounts:authorize')) &&
      (can('sales_credit:authorize') || can('sales_discounts:authorize'))
  );
  const prompts: Record<
    Exclude<Action, 'confirm'>,
    { label: string; required: boolean; button: string }
  > = $derived({
    authorize: creditPending
      ? {
          label: 'Por qué se autoriza el crédito',
          required: true,
          button: 'Autorizar crédito y confirmar'
        }
      : {
          label: 'Nota de la autorización (opcional)',
          required: false,
          button: 'Autorizar y confirmar'
        },
    'authorize-credit': {
      label: 'Por qué se autoriza el crédito',
      required: true,
      button: 'Autorizar crédito'
    },
    return: { label: 'Qué debe corregirse', required: true, button: 'Devolver a borrador' },
    cancel: { label: 'Motivo de la cancelación', required: true, button: 'Cancelar pedido' }
  });

  async function load() {
    const current = ++generation;
    loading = true;
    error = null;
    try {
      const response = await salesApi.sale(id);
      if (generation === current) sale = response;
    } catch (cause) {
      if (generation === current) {
        error = cause instanceof HttpError ? cause.message : 'No se pudo cargar el pedido.';
      }
    } finally {
      if (generation === current) loading = false;
    }
  }
  onMount(() => void load());

  function autoDeliveryNotice(auto: AutoDelivery | null | undefined): string | null {
    if (!auto) return null;
    const parts: string[] = [];
    if (auto.delivery_code) {
      parts.push(`Se entregó con ${auto.delivery_code}: la salida ya está en el kardex.`);
    }
    if (auto.message) parts.push(auto.message);
    else if (auto.pending_products.length) {
      parts.push(
        `Queda apartado para «Preparar entrega» porque no se cubrió todo lo vendido con las existencias disponibles: ${auto.pending_products.join(', ')}.`
      );
    }
    return parts.join(' ') || null;
  }

  async function run(action: Action) {
    if (!sale || busy) return;
    const prompt = action === 'confirm' ? null : prompts[action];
    const credit = action === 'authorize' || action === 'authorize-credit';
    const minimum = credit ? 5 : 3;
    if (prompt?.required && text.trim().length < minimum) {
      error = `${prompt.label}: escribe al menos ${minimum} caracteres.`;
      return;
    }
    busy = true;
    error = null;
    try {
      if (action === 'cancel' && invoicedDocument) {
        // Pedido facturado (V4b): se anula el documento y el pedido se cancela al aceptarse.
        await salesInvoicesApi.invalidate(invoicedDocument.id, {
          reason: text.trim(),
          requester: {
            name: requesterName,
            document_type: requesterType,
            document_number: requesterNumber
          },
          cancel_order: true
        });
        notice =
          'Se pidió la anulación del documento a Hacienda. El pedido se cancela cuando la acepte.';
        text = '';
        pending = null;
        return;
      }
      sale = await salesApi.orderAction(sale.id, action, {
        expected_version: sale.version,
        ...(credit ? { note: text.trim() || null } : {}),
        ...(prompt?.required && !credit ? { reason: text.trim() } : {})
      });
      notice = autoDeliveryNotice(sale.auto_delivery);
      text = '';
      pending = null;
    } catch (cause) {
      error =
        cause instanceof HttpError ? cause.message : 'No se pudo completar la acción. Recarga.';
    } finally {
      busy = false;
    }
  }

  // Avance del pedido: confirmar → entregar → facturar → cobrar.
  const billing = $derived(sale?.billing ?? null);
  const billed = $derived(
    Boolean(
      (invoicedDocument && isSealed(invoicedDocument)) ||
      (billing && VALID_DOCUMENT.includes(billing.document_status))
    )
  );
  const balance = $derived(
    billing?.balance === null || billing?.balance === undefined ? null : Number(billing.balance)
  );
  const paid = $derived(billed && balance !== null && balance <= 0.005);
  type StepState = 'done' | 'current' | 'todo';
  const steps = $derived.by((): { label: string; hint: string; state: StepState }[] => {
    if (!sale) return [];
    const confirmed = sale.status === 'confirmed';
    const delivered = sale.delivery_progress === 'complete';
    const state = (done: boolean, reachable: boolean): StepState =>
      done ? 'done' : reachable ? 'current' : 'todo';
    return [
      {
        label: 'Confirmado',
        hint: confirmed ? 'Existencias apartadas' : ORDER_STATUS_LABELS[sale.status],
        state: state(confirmed, true)
      },
      {
        label: 'Entregado',
        hint: DELIVERY_PROGRESS_LABELS[sale.delivery_progress],
        state: state(delivered, confirmed)
      },
      {
        label: 'Facturado',
        hint: billed ? 'Documento emitido' : 'Sin documento',
        state: state(billed, confirmed)
      },
      {
        label: 'Cobrado',
        hint: paid
          ? 'Sin saldo'
          : balance !== null && balance > 0
            ? `Debe ${formatMoney(String(balance))}`
            : paymentLabel(sale),
        state: state(paid, billed)
      }
    ];
  });
  /** Qué toca hacer ahora, en una frase. */
  const nextStep = $derived.by((): string | null => {
    if (!sale || sale.status === 'cancelled') return null;
    if (sale.status === 'draft') {
      return 'Revisa los productos y confirma el pedido para apartar las existencias.';
    }
    if (sale.status === 'pending_authorization') {
      return 'Espera a que lo autorice quien controla descuentos o crédito.';
    }
    if (!billed) return 'Emite el documento fiscal en «Factura», más abajo.';
    if (sale.delivery_progress !== 'complete') {
      return 'Entrega lo pendiente desde «Entregas del pedido», más abajo.';
    }
    if (!paid && balance !== null) {
      return `Falta cobrar ${formatMoney(String(balance))}: regístralo en Cuentas por cobrar.`;
    }
    return 'Pedido completo: entregado, facturado y cobrado.';
  });
</script>

<svelte:head
  ><title>{sale ? `Pedido ${sale.code}` : 'Pedido de venta'} | GestionaSV</title></svelte:head
>

<div class="space-y-4 sm:space-y-5">
  <a
    class="-my-1.5 inline-flex min-h-8 items-center text-sm text-primary hover:underline"
    href="/sales">← Pedidos de venta</a
  >
  {#if error}
    <div
      class="rounded-lg border border-danger/30 bg-danger/10 px-4 py-3 text-sm text-danger"
      role="alert"
    >
      {error}
      <button class="ml-3 underline" onclick={() => void load()}>Recargar</button>
    </div>
  {/if}

  {#if loading}
    <section class="space-y-3 rounded-xl border border-border bg-surface p-5" aria-busy="true">
      <div class="skeleton h-8 w-1/3 rounded-md"></div>
      <div class="skeleton h-16 w-full rounded-md"></div>
      <div class="skeleton h-40 w-full rounded-md"></div>
    </section>
  {:else if sale}
    <header class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div class="min-w-0">
        <p class="text-xs font-semibold uppercase tracking-widest text-primary">
          Pedido {sale.code} · {DOCUMENT_LABELS[sale.document_type]}
        </p>
        <h1 class="mt-1 text-2xl font-bold text-foreground">{sale.customer_name}</h1>
        <p class="mt-1 text-sm text-foreground-muted">
          {sale.customer_code}{branchName ? ` · ${branchName}` : ''}
          {#if sale.exchange_return_id}
            · Cambio de la devolución
            <span class="font-mono text-foreground">{sale.exchange_return_code}</span>
          {/if}
          {#if sale.quotation_id}
            · Viene de la cotización
            <a
              class="font-mono text-primary hover:underline"
              href={`/sales/quotations/${sale.quotation_id}`}>{sale.quotation_code}</a
            >
          {/if}
        </p>
      </div>
      <span class={`w-fit rounded-full px-3 py-1 text-sm ${ORDER_STATUS_BADGES[sale.status]}`}
        >{ORDER_STATUS_LABELS[sale.status]}</span
      >
    </header>

    {#if sale.status === 'cancelled'}
      <section
        class="rounded-lg border border-danger/30 bg-danger/10 px-4 py-3 text-sm text-danger"
        role="status"
      >
        Pedido cancelado{sale.cancelled_at
          ? ` el ${formatDay(sale.cancelled_at)}`
          : ''}{sale.cancellation_reason ? `: ${sale.cancellation_reason}` : '.'}
      </section>
    {:else}
      <!-- Avance: dónde está el pedido y qué toca ahora. -->
      <section
        class="rounded-xl border border-border bg-surface p-4"
        aria-label="Avance del pedido"
      >
        <ol class="grid grid-cols-4 gap-1 sm:gap-2" data-testid="order-steps">
          {#each steps as step, index (step.label)}
            <li class="min-w-0" aria-current={step.state === 'current' ? 'step' : undefined}>
              <div
                class={[
                  'h-1.5 rounded-full',
                  step.state === 'done'
                    ? 'bg-success'
                    : step.state === 'current'
                      ? 'bg-primary'
                      : 'bg-surface-muted'
                ]}
              ></div>
              <p
                class={[
                  'mt-2 flex items-center gap-1 text-xs font-semibold sm:text-sm',
                  step.state === 'todo' ? 'text-foreground-subtle' : 'text-foreground'
                ]}
              >
                {#if step.state === 'done'}
                  <svg
                    class="hidden h-3.5 w-3.5 shrink-0 text-success sm:block"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="3"
                    aria-hidden="true"><path d="m5 12 5 5 9-10" /></svg
                  >
                {:else}
                  <span class="hidden text-foreground-subtle sm:inline">{index + 1}.</span>
                {/if}
                <span class="truncate">{step.label}</span>
              </p>
              <p class="mt-0.5 hidden truncate text-xs text-foreground-muted sm:block">
                {step.hint}
              </p>
            </li>
          {/each}
        </ol>
        {#if nextStep}
          <p
            class="mt-3 flex flex-wrap items-center gap-x-2 border-t border-border pt-3 text-sm text-foreground"
          >
            <span class="font-medium">{paid ? 'Listo.' : 'Siguiente paso:'}</span>
            <span class="text-foreground-muted">{nextStep}</span>
            {#if billed && !paid && balance !== null && can('sales_receivables:read')}
              <a
                class="font-medium text-primary hover:underline"
                href={`/sales/receivables/${sale.customer_id}`}>Ir a cobrar</a
              >
            {/if}
          </p>
        {/if}
      </section>
    {/if}

    {#if sale.status === 'pending_authorization'}
      <section
        class="rounded-lg border border-warning/30 bg-warning/10 px-4 py-3 text-sm text-warning"
      >
        <p class="font-semibold">Espera autorización</p>
        <ul class="mt-1 list-disc pl-5">
          {#each sale.authorization_reasons as reason (reason.code)}<li>{reason.message}</li>{/each}
        </ul>
      </section>
    {:else if sale.status === 'draft' && sale.authorization_note && !sale.authorized_at}
      <section
        class="rounded-lg border border-warning/30 bg-warning/10 px-4 py-3 text-sm text-warning"
      >
        Devuelto por quien autoriza: {sale.authorization_note}
      </section>
    {/if}

    <!-- Acciones del pedido, arriba para no buscarlas. -->
    {#if sale.status !== 'cancelled'}
      <section class="space-y-3" aria-label="Acciones del pedido">
        <div class="flex flex-wrap gap-2">
          {#if sale.status === 'draft'}
            {#if can('sales:confirm')}
              <button
                class="rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground disabled:opacity-50"
                disabled={busy}
                onclick={() => void run('confirm')}
              >
                {busy ? 'Procesando…' : 'Confirmar y apartar'}
              </button>
            {/if}
            {#if can('sales:manage')}
              <a
                class="rounded-md border border-border px-4 py-2 text-sm text-foreground hover:bg-surface-hover"
                href={`/sales/${sale.id}/edit`}>Editar borrador</a
              >
            {/if}
          {/if}
          {#if sale.status === 'pending_authorization' && canAuthorize}
            <button
              class="rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground"
              onclick={() => (pending = 'authorize')}>Autorizar</button
            >
            <button
              class="rounded-md border border-border px-4 py-2 text-sm text-foreground"
              onclick={() => (pending = 'return')}>Devolver a borrador</button
            >
          {/if}
          {#if sale.status === 'confirmed' && sale.payment_terms === 'credit' && !invoiced && !creditPending && can('sales_credit:authorize')}
            <button
              class="rounded-md border border-border px-4 py-2 text-sm text-foreground"
              title="Si al facturar el cliente pasó su cupo, entró en mora o está bloqueado"
              onclick={() => (pending = 'authorize-credit')}>Autorizar crédito para facturar</button
            >
          {/if}
          {#if sale.delivery_progress === 'pending' && can('sales:cancel') && (!invoiced || (invoicedDocument && isSealed(invoicedDocument) && !invoicedDocument.superseded_by_id && can('sales_invoices:invalidate')))}
            <button
              class="rounded-md border border-danger/30 px-4 py-2 text-sm text-danger"
              onclick={() => (pending = 'cancel')}>Cancelar pedido</button
            >
          {/if}
        </div>
        {#if pending === 'cancel' && invoicedDocument}
          <div class="space-y-3 rounded-xl border border-border bg-surface p-4">
            <p class="text-sm text-foreground">
              El pedido está facturado: se anulará su documento ante Hacienda (se rescinde la
              operación) y el pedido se cancelará cuando Hacienda lo acepte.
            </p>
            <div class="grid gap-3 sm:grid-cols-3">
              <label class="space-y-1 text-sm text-foreground-muted sm:col-span-3"
                >Nombre del solicitante
                <input
                  class="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground"
                  maxlength="100"
                  bind:value={requesterName}
                />
              </label>
              <label class="space-y-1 text-sm text-foreground-muted"
                >Documento
                <select
                  class="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground"
                  value={requesterType}
                  onchange={(event) => (requesterType = event.currentTarget.value)}
                >
                  {#each Object.entries(RESPONSIBLE_DOCUMENT_LABELS) as [value, label] (value)}
                    <option {value}>{label}</option>
                  {/each}
                </select>
              </label>
              <label class="space-y-1 text-sm text-foreground-muted sm:col-span-2"
                >Número de documento del solicitante
                <input
                  class="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground"
                  maxlength="25"
                  bind:value={requesterNumber}
                />
              </label>
            </div>
          </div>
        {/if}
        {#if notice}
          <p
            class="rounded-lg border border-success/30 bg-success/10 px-4 py-3 text-sm text-success"
            aria-live="polite"
          >
            {notice}
          </p>
        {/if}
        {#if pending}
          {@const prompt = prompts[pending]}
          <form
            class="flex flex-col gap-2 rounded-xl border border-border bg-surface p-3 sm:flex-row"
            onsubmit={(event) => {
              event.preventDefault();
              if (pending) void run(pending);
            }}
          >
            <label class="sr-only" for="order-action-text">{prompt.label}</label>
            <input
              id="order-action-text"
              class="h-10 min-w-0 flex-1 rounded-md border border-border bg-surface px-3 text-sm text-foreground"
              bind:value={text}
              placeholder={prompt.label}
              maxlength="1000"
            />
            <button
              class="rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground disabled:opacity-50"
              disabled={busy || (prompt.required && text.trim().length < 3)}>{prompt.button}</button
            >
            <button
              type="button"
              class="rounded-md border border-border px-4 py-2 text-sm text-foreground"
              onclick={() => {
                pending = null;
                text = '';
              }}>Volver</button
            >
          </form>
        {/if}
      </section>
    {/if}

    <section class="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div class="rounded-xl border border-border bg-surface p-4">
        <p class="text-xs uppercase tracking-wide text-foreground-muted">Entrega comprometida</p>
        <p class="mt-2 font-semibold text-foreground">{formatDay(sale.promised_date)}</p>
        <p class="text-xs text-foreground-muted">
          {DELIVERY_MODE_LABELS[sale.delivery_mode]}{sale.delivery_address_text
            ? ` · ${sale.delivery_address_text}`
            : ''}
        </p>
      </div>
      <div class="rounded-xl border border-border bg-surface p-4">
        <p class="text-xs uppercase tracking-wide text-foreground-muted">Entregado</p>
        <p class="mt-2 font-semibold text-foreground">
          {DELIVERY_PROGRESS_LABELS[sale.delivery_progress]}
        </p>
        <p class="text-xs text-foreground-muted">
          {sale.delivery_progress === 'complete'
            ? 'Todo salió de la bodega.'
            : sale.status === 'confirmed'
              ? 'Lo pendiente queda apartado en la sucursal.'
              : 'Se aparta al confirmar el pedido.'}
        </p>
      </div>
      <div class="rounded-xl border border-border bg-surface p-4">
        <p class="text-xs uppercase tracking-wide text-foreground-muted">Cobro</p>
        <p class="mt-2 font-semibold text-foreground">
          {#if paid}Pagado{:else if balance !== null}Debe {formatMoney(
              String(balance)
            )}{:else}{paymentLabel(sale)}{/if}
        </p>
        <p class="text-xs text-foreground-muted">
          {billed ? paymentLabel(sale) : 'Se cobra sobre el documento emitido.'}
        </p>
      </div>
      <div class="rounded-xl border border-border bg-surface p-4">
        <p class="text-xs uppercase tracking-wide text-foreground-muted">Total</p>
        <p class="mt-2 font-mono text-xl font-bold text-foreground">{formatMoney(sale.total)}</p>
        <p class="text-xs text-foreground-muted">
          {sale.lines.length} producto{sale.lines.length === 1 ? '' : 's'}
        </p>
      </div>
    </section>

    <section class="overflow-hidden rounded-xl border border-border bg-surface">
      <div class="border-b border-border p-4">
        <h2 class="font-semibold text-foreground">Productos</h2>
      </div>

      <!-- Teléfono: una tarjeta por producto. -->
      <ul class="divide-y divide-border md:hidden">
        {#each sale.lines as line (line.id)}
          <li class="space-y-1 p-4">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0">
                <p class="font-medium text-foreground">{line.product_name}</p>
                <p class="text-sm text-foreground-muted">
                  {formatQuantity(line.quantity)}
                  {formatUnitLabel(line.unit_name)} × {formatUnitPrice(line.document_unit_price)}
                  {#if Number(line.discount_percent) > 0}
                    · −{formatPercent(line.discount_percent)}{/if}
                  {#if combinedDiscountPercent(line.list_price, line.unit_price, line.discount_percent, sale.global_discount_percent) !== null}
                    · real −{formatPercent(
                      combinedDiscountPercent(
                        line.list_price,
                        line.unit_price,
                        line.discount_percent,
                        sale.global_discount_percent
                      )
                    )}{/if}
                </p>
              </div>
              <span class="shrink-0 font-mono font-semibold text-foreground"
                >{formatMoney(line.line_total)}</span
              >
            </div>
            {#if sale.status === 'confirmed'}
              <p class="text-xs text-foreground-muted">
                Entregado {formatQuantity(line.quantity_delivered_base)} · pendiente {formatQuantity(
                  line.quantity_pending_base
                )}
                {formatUnitLabel(line.base_unit_name)}
              </p>
            {/if}
            {#if line.available_base !== null && Number(line.available_base) < Number(line.quantity_base)}
              <p class="text-xs text-warning">
                Disponible en la sucursal: {formatQuantity(line.available_base)}
                {formatUnitLabel(line.base_unit_name)}
              </p>
            {/if}
            {#each line.authorization_reasons as reason (reason.code)}
              <p class="text-xs text-warning">{reason.message}</p>
            {/each}
          </li>
        {/each}
      </ul>

      <!-- Computadora: tabla. -->
      <div class="hidden overflow-x-auto md:block">
        <table class="w-full text-left text-sm">
          <thead class="bg-surface-muted text-xs uppercase text-foreground-muted">
            <tr>
              <th class="px-4 py-3 font-medium">Producto</th>
              <th class="px-4 py-3 font-medium">Cantidad</th>
              <th class="px-4 py-3 text-right font-medium">Precio</th>
              <th class="px-4 py-3 text-right font-medium">Descuento</th>
              {#if sale.costs_visible}<th class="px-4 py-3 text-right font-medium"
                  >Costo / margen</th
                >{/if}
              <th class="px-4 py-3 text-right font-medium">Total</th>
              {#if sale.status === 'confirmed'}<th class="px-4 py-3 text-right font-medium"
                  >Entregado / pendiente</th
                >{/if}
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            {#each sale.lines as line (line.id)}
              <tr>
                <td class="px-4 py-3">
                  <p class="font-medium text-foreground">{line.product_name}</p>
                  <p class="font-mono text-xs text-foreground-muted">{line.product_sku}</p>
                  {#if line.available_base !== null && Number(line.available_base) < Number(line.quantity_base)}
                    <p class="text-xs text-warning">
                      Disponible en la sucursal: {formatQuantity(line.available_base)}
                      {formatUnitLabel(line.base_unit_name)}
                    </p>
                  {/if}
                  {#each line.authorization_reasons as reason (reason.code)}
                    <p class="text-xs text-warning">{reason.message}</p>
                  {/each}
                </td>
                <td class="whitespace-nowrap px-4 py-3 text-foreground"
                  >{formatQuantity(line.quantity)} {formatUnitLabel(line.unit_name)}</td
                >
                <td class="px-4 py-3 text-right font-mono text-foreground">
                  {formatUnitPrice(line.document_unit_price)}
                  {#if line.price_overridden}<p class="text-xs text-warning">Manual</p>{/if}
                </td>
                <td class="px-4 py-3 text-right font-mono text-foreground">
                  {Number(line.discount_percent) > 0 ? formatPercent(line.discount_percent) : '—'}

                  {#if combinedDiscountPercent(line.list_price, line.unit_price, line.discount_percent, sale.global_discount_percent) !== null}
                    <p
                      class="text-xs text-foreground-muted"
                      title="Descuento de la línea y global aplicados en cascada, no sumados"
                    >
                      Real {formatPercent(
                        combinedDiscountPercent(
                          line.list_price,
                          line.unit_price,
                          line.discount_percent,
                          sale.global_discount_percent
                        )
                      )}
                    </p>
                  {/if}
                </td>
                {#if sale.costs_visible}
                  <td class="px-4 py-3 text-right font-mono text-foreground-muted">
                    {formatUnitPrice(line.cost)} · {formatPercent(line.margin_percent)}
                  </td>
                {/if}
                <td class="px-4 py-3 text-right font-mono font-semibold text-foreground"
                  >{formatMoney(line.line_total)}</td
                >
                {#if sale.status === 'confirmed'}
                  <td class="whitespace-nowrap px-4 py-3 text-right text-foreground-muted">
                    {formatQuantity(line.quantity_delivered_base)} / {formatQuantity(
                      line.quantity_pending_base
                    )}
                    {formatUnitLabel(line.base_unit_name)}
                  </td>
                {/if}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      <dl
        class="grid grid-cols-[1fr_auto] gap-x-6 gap-y-1 border-t border-border p-4 text-sm sm:ml-auto sm:max-w-sm"
      >
        <dt class="text-foreground-muted">Ventas gravadas</dt>
        <dd class="text-right font-mono text-foreground">{formatMoney(sale.total_taxed)}</dd>
        {#if Number(sale.total_exempt) > 0}
          <dt class="text-foreground-muted">Ventas exentas</dt>
          <dd class="text-right font-mono text-foreground">{formatMoney(sale.total_exempt)}</dd>
        {/if}
        {#if Number(sale.total_discount) > 0}
          <dt class="text-foreground-muted">Descuentos</dt>
          <dd class="text-right font-mono text-foreground">{formatMoney(sale.total_discount)}</dd>
        {/if}
        <dt class="text-foreground-muted">
          {sale.document_type === '03' ? 'IVA 13 %' : 'IVA incluido'}
        </dt>
        <dd class="text-right font-mono text-foreground">{formatMoney(sale.vat)}</dd>
        {#if Number(sale.vat_perceived) > 0}
          <dt class="text-foreground-muted">IVA percibido</dt>
          <dd class="text-right font-mono text-foreground">{formatMoney(sale.vat_perceived)}</dd>
        {/if}
        {#if Number(sale.vat_withheld) > 0}
          <dt class="text-foreground-muted">IVA retenido</dt>
          <dd class="text-right font-mono text-foreground">−{formatMoney(sale.vat_withheld)}</dd>
        {/if}
        <dt class="border-t border-border pt-1 font-semibold text-foreground">Total</dt>
        <dd
          class="border-t border-border pt-1 text-right font-mono text-lg font-bold text-foreground"
        >
          {formatMoney(sale.total)}
        </dd>
      </dl>
    </section>

    {#if sale.notes}
      <section class="rounded-xl border border-border bg-surface p-4">
        <h2 class="font-semibold text-foreground">Notas</h2>
        <p class="mt-2 whitespace-pre-wrap text-sm text-foreground-muted">{sale.notes}</p>
      </section>
    {/if}

    {#if sale.status === 'confirmed'}
      {#if can('sales_invoices:read')}
        <SalesInvoicePanel {sale} onInvoiced={(value) => (invoicedDocument = value)} />
      {/if}
      <SalesDeliveryPanel {sale} onChanged={load} />
      <SalesReturnsPanel {sale} onChanged={load} />
    {/if}

    <details class="group rounded-xl border border-border bg-surface">
      <summary
        class="flex cursor-pointer list-none items-center justify-between p-4 text-sm font-semibold text-foreground"
      >
        Detalles e historial
        <span class="text-foreground-muted transition group-open:rotate-180" aria-hidden="true"
          >▾</span
        >
      </summary>
      <div class="space-y-3 border-t border-border p-4 text-sm text-foreground-muted">
        <dl class="grid gap-x-4 gap-y-1 sm:grid-cols-[auto_1fr]">
          <dt>Lista de precios</dt>
          <dd class="text-foreground">{sale.price_list_name ?? 'Sin lista'}</dd>
          <dt>Precios</dt>
          <dd class="text-foreground">{sale.prices_include_vat ? 'Con' : 'Sin'} IVA</dd>
          <dt>Total en letras</dt>
          <dd class="text-foreground">{sale.total_in_words}</dd>
        </dl>
        <ul class="space-y-1 border-t border-border pt-3">
          <li>Creado por {sale.created_by_name ?? '—'}</li>
          {#if sale.authorized_at}
            <li>
              Autorizado por {sale.authorized_by_name} el {formatDay(
                sale.authorized_at
              )}{sale.authorization_note ? ` · ${sale.authorization_note}` : ''}
            </li>
          {/if}
          {#if sale.confirmed_at}
            <li>Confirmado por {sale.confirmed_by_name} el {formatDay(sale.confirmed_at)}</li>
          {/if}
          {#if sale.cancelled_at}
            <li>
              Cancelado por {sale.cancelled_by_name} el {formatDay(sale.cancelled_at)} · {sale.cancellation_reason}
            </li>
          {/if}
        </ul>
        <p class="border-t border-border pt-3 text-xs">
          Confirmar aparta las existencias de la sucursal; cancelar las libera. Un pedido con
          entregas ya no se cancela: se gestiona con devoluciones. Cancelar uno facturado anula su
          documento ante Hacienda.
        </p>
      </div>
    </details>
  {/if}
</div>
