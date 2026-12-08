<script lang="ts">
  import { onMount } from 'svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import { HttpError } from '#lib/api/client.ts';
  import { salesReceivablesApi } from '#lib/api/sales-receivables.ts';
  import AgingBar from '#lib/features/sales-receivables/AgingBar.svelte';
  import CreditPanel from '#lib/features/sales-receivables/CreditPanel.svelte';
  import ReceiptForm from '#lib/features/sales-receivables/ReceiptForm.svelte';
  import RefundForm from '#lib/features/sales-receivables/RefundForm.svelte';
  import {
    DOCUMENT_LABELS,
    METHOD_LABELS,
    fromCents,
    sumCents,
    todayLocal
  } from '#lib/features/sales-receivables/labels.ts';
  import { formatDay, formatMoney } from '#lib/features/sales/quotation-labels.ts';
  import type { CustomerAccount, Receipt, Refund } from '#lib/types/sales-receivables.ts';

  let {
    customerId,
    canCollect,
    canControlCredit = false
  }: { customerId: string; canCollect: boolean; canControlCredit?: boolean } = $props();

  const inputClass =
    'h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary';
  const head = 'px-3 py-2 text-left text-xs font-medium uppercase text-foreground-muted';
  const cell = 'px-3 py-2 text-right tabular-nums';

  let account = $state<CustomerAccount | null>(null);
  let loading = $state(true);
  let loadError = $state<string | null>(null);
  let creating = $state(false);
  let notice = $state<string | null>(null);
  let annulling = $state<string | null>(null);
  let annulReason = $state('');
  let applying = $state<string | null>(null);
  let applyAmounts = $state<Record<string, string>>({});
  let actionError = $state<string | null>(null);
  let busy = $state(false);
  let refunding = $state<string | null>(null);
  let annullingRefund = $state<string | null>(null);
  let refundAnnulReason = $state('');

  /** Recibos que se ven antes de «Ver todos». */
  const RECEIPTS_SHOWN = 5;

  let showPaid = $state(false);
  let allReceipts = $state(false);

  const openDocuments = $derived(
    account ? account.documents.filter((item) => Number(item.balance) > 0) : []
  );
  const shownDocuments = $derived(showPaid ? (account?.documents ?? []) : openDocuments);
  const shownReceipts = $derived(
    !account ? [] : allReceipts ? account.receipts : account.receipts.slice(0, RECEIPTS_SHOWN)
  );

  /** Días de atraso de un documento vencido, contados en El Salvador. */
  function daysLate(due: string | null): number {
    if (!due) return 0;
    const today = Date.parse(`${todayLocal()}T00:00:00Z`);
    return Math.max(0, Math.round((today - Date.parse(`${due}T00:00:00Z`)) / 86_400_000));
  }

  function lateLabel(due: string | null): string {
    const days = daysLate(due);
    return `${days} día${days === 1 ? '' : 's'} de atraso`;
  }

  async function load() {
    loading = true;
    loadError = null;
    try {
      account = await salesReceivablesApi.account(customerId);
    } catch (cause) {
      loadError =
        cause instanceof HttpError ? cause.message : 'No se pudo cargar el estado de cuenta.';
    } finally {
      loading = false;
    }
  }

  onMount(load);

  async function done(receipt: Receipt) {
    creating = false;
    notice = `Se registró el recibo ${receipt.code} por ${formatMoney(receipt.total)}.`;
    await load();
  }

  async function openPdf(receipt: Receipt) {
    actionError = null;
    try {
      const url = URL.createObjectURL(await salesReceivablesApi.receiptPdf(receipt.id));
      window.open(url, '_blank', 'noopener');
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (cause) {
      actionError = cause instanceof HttpError ? cause.message : 'No se pudo abrir el recibo.';
    }
  }

  async function annul(receipt: Receipt) {
    busy = true;
    actionError = null;
    try {
      await salesReceivablesApi.annul(receipt.id, annulReason.trim());
      annulling = null;
      annulReason = '';
      notice = `Se anuló el recibo ${receipt.code}; sus saldos volvieron a los documentos.`;
      await load();
    } catch (cause) {
      actionError = cause instanceof HttpError ? cause.message : 'No se pudo anular el recibo.';
    } finally {
      busy = false;
    }
  }

  async function refunded(receipt: Receipt) {
    refunding = null;
    const last = receipt.refunds?.at(-1);
    notice = last
      ? `Se registró el reintegro ${last.code} por ${formatMoney(last.amount)}.`
      : 'Se registró el reintegro.';
    await load();
  }

  async function annulRefund(refund: Refund) {
    busy = true;
    actionError = null;
    try {
      await salesReceivablesApi.annulRefund(refund.id, refundAnnulReason.trim());
      annullingRefund = null;
      refundAnnulReason = '';
      notice = `Se anuló el reintegro ${refund.code}; el saldo a favor volvió al recibo.`;
      await load();
    } catch (cause) {
      actionError = cause instanceof HttpError ? cause.message : 'No se pudo anular el reintegro.';
    } finally {
      busy = false;
    }
  }

  async function apply(receipt: Receipt) {
    busy = true;
    actionError = null;
    try {
      await salesReceivablesApi.apply(
        receipt.id,
        Object.entries(applyAmounts)
          .filter(([, value]) => Number(value) > 0)
          .map(([document_id, value]) => ({ document_id, amount: Number(value).toFixed(2) }))
      );
      applying = null;
      applyAmounts = {};
      notice = `Se aplicó saldo a favor del recibo ${receipt.code}.`;
      await load();
    } catch (cause) {
      actionError =
        cause instanceof HttpError ? cause.message : 'No se pudo aplicar el saldo a favor.';
    } finally {
      busy = false;
    }
  }
</script>

{#if loading}
  <div class="space-y-3" aria-hidden="true">
    <div class="skeleton h-20 rounded-xl"></div>
    <div class="skeleton h-64 rounded-xl"></div>
  </div>
{:else if loadError}
  <div class="rounded-xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger" role="alert">
    {loadError}
  </div>
{:else if account}
  <div class="space-y-5">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <a
          class="-my-1.5 inline-flex min-h-8 items-center gap-1 text-xs font-semibold uppercase tracking-wider text-primary hover:underline"
          href="/sales/receivables"
          ><svg
            class="h-3.5 w-3.5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.2"
            aria-hidden="true"><path d="M15 18l-6-6 6-6" /></svg
          >Cuentas por cobrar</a
        >
        <h1 class="mt-1 text-2xl font-bold tracking-tight text-foreground">
          {account.customer.name}
        </h1>
        <p class="text-sm text-foreground-muted">
          {account.customer.code} · Crédito a {account.customer.credit_days} días
          {#if account.customer.credit_limit}
            · Límite {formatMoney(account.customer.credit_limit)}{/if}
        </p>
      </div>
      {#if canCollect && !creating}
        <Button onclick={() => (creating = true)}>Registrar cobro</Button>
      {/if}
    </header>

    {#if notice}
      <p class="text-sm text-success" role="status">{notice}</p>
    {/if}

    <dl class="grid grid-cols-3 gap-2 sm:gap-3">
      {#each [['Saldo', account.balance], ['Vencido', account.overdue], ['Saldo a favor', account.credit]] as [label, value] (label)}
        <div class="min-w-0 rounded-xl border border-border bg-surface p-3 sm:p-4">
          <dt class="text-xs text-foreground-muted sm:text-sm">{label}</dt>
          <dd
            class="mt-1 truncate text-base font-semibold sm:text-xl tabular-nums {label ===
              'Vencido' && Number(value) > 0
              ? 'text-danger'
              : 'text-foreground'}"
          >
            {formatMoney(value)}
          </dd>
        </div>
      {/each}
    </dl>

    <AgingBar aging={account.aging} />

    <CreditPanel customerId={account.customer.id} {canCollect} {canControlCredit} />

    {#if creating}
      <ReceiptForm
        customerId={account.customer.id}
        documents={account.documents}
        onDone={done}
        onCancel={() => (creating = false)}
      />
    {/if}

    <section class="space-y-3" aria-label="Documentos">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="font-semibold text-foreground">Documentos</h2>
        {#if account.documents.length}
          <div class="flex gap-1" role="group" aria-label="Mostrar documentos">
            <button
              type="button"
              aria-pressed={!showPaid}
              class={[
                'h-8 shrink-0 rounded-full border px-3 text-xs font-medium',
                !showPaid
                  ? 'border-foreground bg-foreground text-surface'
                  : 'border-border text-foreground-muted hover:text-foreground'
              ]}
              onclick={() => (showPaid = false)}
              >Con saldo <span class="ml-1 opacity-70">{openDocuments.length}</span></button
            >
            <button
              type="button"
              aria-pressed={showPaid}
              class={[
                'h-8 shrink-0 rounded-full border px-3 text-xs font-medium',
                showPaid
                  ? 'border-foreground bg-foreground text-surface'
                  : 'border-border text-foreground-muted hover:text-foreground'
              ]}
              onclick={() => (showPaid = true)}
              >Todos <span class="ml-1 opacity-70">{account.documents.length}</span></button
            >
          </div>
        {/if}
      </div>
      <div class="overflow-hidden rounded-xl border border-border bg-surface">
        {#if shownDocuments.length === 0}
          <p class="p-6 text-center text-sm text-foreground-muted">
            {account.documents.length
              ? 'Todos los documentos de este cliente están cobrados.'
              : 'Este cliente no tiene documentos por cobrar.'}
          </p>
        {:else}
          <!-- Teléfono: tarjetas. -->
          <ul class="divide-y divide-border md:hidden">
            {#each shownDocuments as item (item.id)}
              <li class="space-y-1.5 p-4 text-sm">
                <div class="flex items-start justify-between gap-3">
                  <div class="min-w-0">
                    <a
                      class="font-medium text-primary hover:underline"
                      href="/sales/fiscal-documents/{item.id}"
                      >{DOCUMENT_LABELS[item.document_type] ?? item.document_type}</a
                    >
                    <p class="truncate font-mono text-xs text-foreground-muted">
                      {item.control_number}
                    </p>
                  </div>
                  <span class="shrink-0 font-semibold tabular-nums text-foreground"
                    >{formatMoney(item.balance)}</span
                  >
                </div>
                <div class="flex flex-wrap items-center gap-1.5 text-xs text-foreground-muted">
                  {#if item.invalidated}<span class="text-warning">Invalidado</span>{/if}
                  {#if Number(item.balance) <= 0}
                    <span class="rounded-full bg-success/10 px-2 py-0.5 text-success">Cobrado</span>
                  {:else if item.overdue}
                    <span class="rounded-full bg-danger/10 px-2 py-0.5 text-danger"
                      >{lateLabel(item.due_on)}</span
                    >
                  {:else}
                    <span>Vence {formatDay(item.due_on)}</span>
                  {/if}
                  <a class="ml-auto hover:underline" href="/sales/{item.sale_id}"
                    >{item.sale_code}</a
                  >
                </div>
              </li>
            {/each}
          </ul>

          <!-- Computadora: tabla. -->
          <div class="hidden overflow-x-auto md:block">
            <table class="w-full text-sm">
              <thead class="bg-surface-muted">
                <tr>
                  <th class={head}>Documento</th>
                  <th class={head}>Pedido</th>
                  <th class={head}>Emisión</th>
                  <th class={head}>Vence</th>
                  <th class="{head} text-right">Total a pagar</th>
                  <th class="{head} text-right">Notas y retornos</th>
                  <th class="{head} text-right">Cobrado</th>
                  <th class="{head} text-right">Saldo</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-border">
                {#each shownDocuments as item (item.id)}
                  <tr>
                    <td class="px-3 py-2"
                      ><a
                        class="text-primary hover:underline"
                        href="/sales/fiscal-documents/{item.id}"
                        >{DOCUMENT_LABELS[item.document_type] ?? item.document_type}</a
                      >
                      <span class="block font-mono text-xs text-foreground-muted"
                        >{item.control_number}</span
                      >
                      {#if item.invalidated}<span class="text-xs text-warning">Invalidado</span
                        >{/if}
                    </td>
                    <td class="px-3 py-2"
                      ><a class="hover:underline" href="/sales/{item.sale_id}">{item.sale_code}</a
                      ></td
                    >
                    <td class="whitespace-nowrap px-3 py-2">{formatDay(item.issued_on)}</td>
                    <td class="whitespace-nowrap px-3 py-2">
                      {formatDay(item.due_on)}
                      {#if item.overdue && Number(item.balance) > 0}
                        <span class="block text-xs font-medium text-danger"
                          >{lateLabel(item.due_on)}</span
                        >
                      {/if}
                    </td>
                    <td class={cell}>{formatMoney(item.payable)}</td>
                    <td class={cell}>{formatMoney(item.credited)}</td>
                    <td class={cell}>{formatMoney(item.applied)}</td>
                    <td class="{cell} font-medium">{formatMoney(item.balance)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      </div>
    </section>

    <section class="space-y-3" aria-label="Recibos de cobro">
      <h2 class="font-semibold text-foreground">Recibos de cobro</h2>
      {#if actionError}
        <div
          class="rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-danger"
          role="alert"
        >
          {actionError}
        </div>
      {/if}
      {#if account.receipts.length === 0}
        <p class="text-sm text-foreground-muted">Todavía no hay recibos.</p>
      {/if}
      {#each shownReceipts as receipt (receipt.id)}
        <article class="space-y-2 rounded-xl border border-border bg-surface p-4 text-sm">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <p>
              <span class="font-medium text-foreground">{receipt.code}</span>
              <span class="text-foreground-muted">· {formatDay(receipt.received_on)}</span>
              <span class="tabular-nums text-foreground">· {formatMoney(receipt.total)}</span>
              {#if receipt.status === 'annulled'}
                <span
                  class="rounded-full bg-surface-muted px-2 py-0.5 text-xs text-foreground-muted"
                  >Anulado</span
                >
              {:else if Number(receipt.unapplied) > 0}
                <span class="rounded-full bg-primary/10 px-2 py-0.5 text-xs text-primary"
                  >Saldo a favor {formatMoney(receipt.unapplied)}</span
                >
              {/if}
            </p>
            <div class="flex gap-2">
              <Button variant="ghost" size="sm" onclick={() => openPdf(receipt)}>PDF</Button>
              {#if canCollect && receipt.status === 'issued'}
                {#if Number(receipt.unapplied) > 0 && openDocuments.length}
                  <Button variant="secondary" size="sm" onclick={() => (applying = receipt.id)}
                    >Aplicar saldo a favor</Button
                  >
                {/if}
                {#if Number(receipt.unapplied) > 0}
                  <Button variant="secondary" size="sm" onclick={() => (refunding = receipt.id)}
                    >Reintegrar</Button
                  >
                {/if}
                <Button variant="ghost" size="sm" onclick={() => (annulling = receipt.id)}
                  >Anular</Button
                >
              {/if}
            </div>
          </div>
          <p class="text-xs text-foreground-muted">
            {receipt.payments
              .map(
                (payment) =>
                  `${METHOD_LABELS[payment.method]} ${formatMoney(payment.amount)}${payment.reference ? ` (${payment.reference})` : ''}`
              )
              .join(' · ')}
          </p>
          {#if receipt.applications.length}
            <p class="text-xs text-foreground-muted">
              Aplicado a: {receipt.applications
                .map((item) => `${item.control_number} ${formatMoney(item.amount)}`)
                .join(' · ')}
            </p>
          {/if}
          {#if receipt.annul_reason}
            <p class="text-xs text-foreground-muted">Motivo de anulación: {receipt.annul_reason}</p>
          {/if}
          {#if Number(receipt.released ?? 0) > 0}
            <p class="text-xs text-foreground-muted">
              Volvió al recibo {formatMoney(receipt.released ?? '0')} por notas de crédito o retornos
              sobre lo ya cobrado.
            </p>
          {/if}
          {#if receipt.refunds?.length}
            <ul class="space-y-1 text-xs text-foreground-muted" aria-label="Reintegros">
              {#each receipt.refunds as refund (refund.id)}
                <li class="flex flex-wrap items-center gap-2">
                  <span class="font-medium text-foreground">{refund.code}</span>
                  <span
                    >{formatDay(refund.refunded_on)} · {METHOD_LABELS[refund.method]}
                    {formatMoney(refund.amount)}{refund.reference ? ` (${refund.reference})` : ''} · {refund.reason}</span
                  >
                  {#if refund.status === 'annulled'}
                    <span class="rounded-full bg-surface-muted px-2 py-0.5">Anulado</span>
                    {#if refund.annul_reason}<span>· {refund.annul_reason}</span>{/if}
                  {:else if canCollect}
                    <Button variant="ghost" size="sm" onclick={() => (annullingRefund = refund.id)}
                      >Anular reintegro</Button
                    >
                  {/if}
                </li>
                {#if annullingRefund === refund.id}
                  <li class="flex flex-wrap items-end gap-2">
                    <label class="flex-1 space-y-1"
                      >Motivo de la anulación del reintegro
                      <input class={inputClass} maxlength="300" bind:value={refundAnnulReason} />
                    </label>
                    <Button
                      variant="danger"
                      disabled={busy || refundAnnulReason.trim().length < 5}
                      onclick={() => annulRefund(refund)}>Confirmar anulación</Button
                    >
                    <Button variant="ghost" onclick={() => (annullingRefund = null)}
                      >Cancelar</Button
                    >
                  </li>
                {/if}
              {/each}
            </ul>
          {/if}
          {#if refunding === receipt.id}
            <RefundForm {receipt} onDone={refunded} onCancel={() => (refunding = null)} />
          {/if}
          {#if annulling === receipt.id}
            <div class="flex flex-wrap items-end gap-2">
              <label class="flex-1 space-y-1 text-foreground-muted"
                >Motivo de la anulación
                <input class={inputClass} maxlength="300" bind:value={annulReason} />
              </label>
              <Button
                variant="danger"
                disabled={busy || annulReason.trim().length < 5}
                onclick={() => annul(receipt)}>Anular recibo</Button
              >
              <Button variant="ghost" onclick={() => (annulling = null)}>Cancelar</Button>
            </div>
          {/if}
          {#if applying === receipt.id}
            <div class="space-y-2">
              {#each openDocuments as item (item.id)}
                <label class="flex items-center gap-3 text-foreground-muted">
                  <span class="flex-1"
                    >{item.control_number} · saldo {formatMoney(item.balance)}</span
                  >
                  <input
                    class={inputClass.replace('w-full', 'w-32 shrink-0')}
                    type="number"
                    min="0"
                    step="0.01"
                    aria-label="Saldo a favor aplicado a {item.control_number}"
                    value={applyAmounts[item.id] ?? ''}
                    oninput={(event) =>
                      (applyAmounts = { ...applyAmounts, [item.id]: event.currentTarget.value })}
                  />
                </label>
              {/each}
              <div class="flex gap-2">
                <Button
                  disabled={busy ||
                    sumCents(Object.values(applyAmounts)) <= 0 ||
                    sumCents(Object.values(applyAmounts)) > sumCents([receipt.unapplied])}
                  onclick={() => apply(receipt)}
                  >Aplicar {formatMoney(fromCents(sumCents(Object.values(applyAmounts))))}</Button
                >
                <Button variant="ghost" onclick={() => (applying = null)}>Cancelar</Button>
              </div>
            </div>
          {/if}
        </article>
      {/each}
      {#if account.receipts.length > RECEIPTS_SHOWN}
        <button
          type="button"
          class="text-sm font-medium text-primary hover:underline"
          onclick={() => (allReceipts = !allReceipts)}
          >{allReceipts
            ? 'Ver solo los más recientes'
            : `Ver los ${account.receipts.length} recibos`}</button
        >
      {/if}
    </section>
  </div>
{/if}
