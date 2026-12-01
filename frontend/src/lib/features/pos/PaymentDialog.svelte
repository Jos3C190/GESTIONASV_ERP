<script lang="ts">
  /**
   * Cobro de la venta: efectivo con billetes rápidos y vuelto, tarjeta (autorización y 4 últimos
   * dígitos) y transferencia (referencia). La tarjeta y la transferencia no dan vuelto.
   */
  import Button from '#lib/components/ui/Button.svelte';
  import Modal from '#lib/components/ui/Modal.svelte';
  import type { SalePaymentInput, SupervisorApproval } from '#lib/types/pos.ts';
  import SupervisorApprovalFields from './SupervisorApprovalFields.svelte';
  import { centsToAmount, formatMoney, toCents } from './format.ts';

  interface Props {
    open: boolean;
    total: string;
    branchId: string;
    requiresAuthorization: boolean;
    saving: boolean;
    error: string | null;
    onclose: () => void;
    onpay: (payments: SalePaymentInput[], approval: SupervisorApproval | null) => void;
  }

  let { open, total, branchId, requiresAuthorization, saving, error, onclose, onpay }: Props =
    $props();

  let cash = $state('');
  let card = $state({ amount: '', reference: '', last4: '' });
  let transfer = $state({ amount: '', reference: '' });
  let showCard = $state(false);
  let showTransfer = $state(false);
  let approval = $state<SupervisorApproval | null>(null);

  const totalCents = $derived(toCents(total) ?? 0);
  const cardCents = $derived(showCard ? (toCents(card.amount) ?? 0) : 0);
  const transferCents = $derived(showTransfer ? (toCents(transfer.amount) ?? 0) : 0);
  const cashCents = $derived(toCents(cash) ?? 0);
  const covered = $derived(cardCents + transferCents);
  const cashDue = $derived(Math.max(totalCents - covered, 0));
  const change = $derived(cashCents - cashDue);
  const QUICK = [1, 5, 10, 20, 50, 100];

  const problem = $derived.by(() => {
    if (covered > totalCents) return 'La tarjeta y la transferencia no pueden pasar del total.';
    if (
      showCard &&
      (cardCents <= 0 || card.reference.trim().length < 4 || !/^\d{4}$/.test(card.last4))
    )
      return 'Completa el monto, la autorización y los 4 últimos dígitos de la tarjeta.';
    if (showTransfer && (transferCents <= 0 || transfer.reference.trim().length < 4))
      return 'Completa el monto y la referencia de la transferencia.';
    if (cashDue > 0 && cashCents < cashDue)
      return `Falta cobrar ${formatMoney(centsToAmount(cashDue - cashCents))}.`;
    if (cashDue === 0 && cashCents > 0)
      return 'La tarjeta y la transferencia ya cubren el total: quita el efectivo.';
    if (requiresAuthorization && approval === null) return 'Falta la autorización del supervisor.';
    return null;
  });

  $effect(() => {
    if (open) {
      cash = '';
      card = { amount: '', reference: '', last4: '' };
      transfer = { amount: '', reference: '' };
      showCard = false;
      showTransfer = false;
      approval = null;
    }
  });

  function quick(amount: number) {
    cash = centsToAmount((toCents(cash) ?? 0) + amount * 100);
  }

  function pay() {
    if (problem) return;
    const payments: SalePaymentInput[] = [];
    if (showCard) {
      payments.push({
        method: 'card',
        amount: centsToAmount(cardCents),
        reference: card.reference.trim(),
        card_last4: card.last4
      });
    }
    if (showTransfer) {
      payments.push({
        method: 'transfer',
        amount: centsToAmount(transferCents),
        reference: transfer.reference.trim()
      });
    }
    if (cashDue > 0) payments.push({ method: 'cash', amount: centsToAmount(cashCents) });
    onpay(payments, requiresAuthorization ? approval : null);
  }
</script>

<Modal {open} title="Cobrar" {onclose} size="lg" mobileFullScreen>
  <div class="space-y-4">
    <div class="flex items-baseline justify-between rounded-xl bg-surface-muted p-4">
      <span class="text-sm font-medium text-foreground-muted">Total a pagar</span>
      <span class="text-3xl font-bold tabular-nums text-foreground" data-testid="pay-total"
        >{formatMoney(total)}</span
      >
    </div>

    <section class="space-y-2" aria-label="Efectivo">
      <label class="block text-sm font-medium text-foreground">
        Efectivo recibido
        <span class="relative mt-1 block">
          <span class="absolute left-3 top-1/2 -translate-y-1/2 text-foreground-subtle">$</span>
          <input
            class="h-12 w-full rounded-lg border border-border bg-surface pl-7 pr-3 text-xl font-semibold tabular-nums"
            inputmode="decimal"
            placeholder="0.00"
            bind:value={cash}
          />
        </span>
      </label>
      <div class="flex flex-wrap gap-2">
        <button
          type="button"
          class="h-10 rounded-lg border border-primary/40 bg-primary/10 px-3 text-sm font-semibold text-primary"
          onclick={() => (cash = centsToAmount(cashDue))}>Exacto</button
        >
        {#each QUICK as bill (bill)}
          <button
            type="button"
            class="h-10 min-w-12 rounded-lg border border-border bg-surface px-3 text-sm font-semibold tabular-nums hover:bg-surface-hover"
            onclick={() => quick(bill)}
            aria-label={`Sumar $${bill}`}>+${bill}</button
          >
        {/each}
        <button
          type="button"
          class="h-10 rounded-lg px-3 text-sm text-foreground-muted hover:text-foreground"
          onclick={() => (cash = '')}>Borrar</button
        >
      </div>
    </section>

    <div class="flex flex-wrap gap-2">
      <Button
        variant={showCard ? 'primary' : 'secondary'}
        size="sm"
        onclick={() => (showCard = !showCard)}>Tarjeta</Button
      >
      <Button
        variant={showTransfer ? 'primary' : 'secondary'}
        size="sm"
        onclick={() => (showTransfer = !showTransfer)}>Transferencia o QR</Button
      >
    </div>

    {#if showCard}
      <section
        class="grid gap-3 rounded-xl border border-border p-3 sm:grid-cols-3"
        aria-label="Tarjeta"
      >
        <label class="block text-xs font-medium text-foreground-muted"
          >Monto<input
            class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm tabular-nums"
            inputmode="decimal"
            bind:value={card.amount}
          /></label
        >
        <label class="block text-xs font-medium text-foreground-muted"
          >N.º de autorización<input
            class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
            maxlength="60"
            bind:value={card.reference}
          /></label
        >
        <label class="block text-xs font-medium text-foreground-muted"
          >4 últimos dígitos<input
            class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-center text-sm tracking-widest"
            inputmode="numeric"
            maxlength="4"
            bind:value={card.last4}
          /></label
        >
      </section>
    {/if}
    {#if showTransfer}
      <section
        class="grid gap-3 rounded-xl border border-border p-3 sm:grid-cols-2"
        aria-label="Transferencia"
      >
        <label class="block text-xs font-medium text-foreground-muted"
          >Monto<input
            class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm tabular-nums"
            inputmode="decimal"
            bind:value={transfer.amount}
          /></label
        >
        <label class="block text-xs font-medium text-foreground-muted"
          >Referencia<input
            class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
            maxlength="60"
            bind:value={transfer.reference}
          /></label
        >
      </section>
    {/if}

    {#if requiresAuthorization}
      <SupervisorApprovalFields
        {branchId}
        reason="El descuento pasa tu tope de descuento."
        onchange={(value) => (approval = value)}
      />
    {/if}

    <div
      class={[
        'flex items-baseline justify-between rounded-xl border p-4',
        change >= 0 ? 'border-success/30 bg-success/10' : 'border-border bg-surface-muted'
      ]}
      aria-live="polite"
    >
      <span class="text-sm font-medium text-foreground">Vuelto</span>
      <span class="text-3xl font-bold tabular-nums text-foreground" data-testid="pay-change">
        {change > 0 ? formatMoney(centsToAmount(change)) : '$0.00'}
      </span>
    </div>
    {#if problem}<p class="text-sm text-foreground-muted">{problem}</p>{/if}
    {#if error}
      <p
        class="rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-danger"
        role="alert"
      >
        {error}
      </p>
    {/if}
  </div>
  {#snippet footer()}
    <Button variant="secondary" onclick={onclose}>Volver</Button>
    <Button size="lg" disabled={problem !== null || saving} onclick={pay}
      >{saving ? 'Registrando…' : 'Confirmar venta'}</Button
    >
  {/snippet}
</Modal>
