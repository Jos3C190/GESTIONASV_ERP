<script lang="ts">
  /**
   * La venta quedó registrada: muestra el vuelto en grande y sigue el documento hasta que queda
   * sellado (o en contingencia) y cobrado.
   */
  import Badge from '#lib/components/ui/Badge.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import { posSalesApi } from '#lib/api/pos.ts';
  import type { PosSaleOut } from '#lib/types/pos.ts';
  import { formatMoney, saleDocumentStatus } from './format.ts';
  import { printTicket } from './ticket-print.ts';

  interface Props {
    sale: PosSaleOut;
    onnext: () => void;
  }

  let { sale, onnext }: Props = $props();
  let current = $state<PosSaleOut | null>(null);
  const shown = $derived(current ?? sale);
  const POLL_MS = 1500;
  const MAX_POLLS = 20;

  $effect(() => {
    const id = sale.id;
    current = null;
    let polls = 0;
    let stopped = false;
    async function poll() {
      if (stopped) return;
      polls += 1;
      try {
        const latest = await posSalesApi.sale(id);
        if (stopped) return;
        current = latest;
        if (latest.document_status !== 'pending' && latest.settled) return;
        if (['rejected', 'failed'].includes(latest.document_status)) return;
      } catch {
        // Se reintenta en la siguiente vuelta.
      }
      if (polls < MAX_POLLS) timer = window.setTimeout(poll, POLL_MS);
    }
    let timer = window.setTimeout(poll, POLL_MS);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  });

  const status = $derived(saleDocumentStatus(shown.document_status));
  const PRINTABLE = ['issued', 'simulated', 'contingency', 'invalidated'];
  const printable = $derived(PRINTABLE.includes(shown.document_status));
  let printing = $state(false);
  let mailing = $state(false);
  let showMail = $state(false);
  let recipient = $state('');
  let actionError = $state<string | null>(null);
  let actionNotice = $state<string | null>(null);

  async function print() {
    printing = true;
    actionError = null;
    try {
      await printTicket(await posSalesApi.ticket(shown.id));
    } catch (err) {
      actionError = err instanceof Error ? err.message : 'No se pudo imprimir el tiquete.';
    } finally {
      printing = false;
    }
  }

  async function sendMail(event: SubmitEvent) {
    event.preventDefault();
    mailing = true;
    actionError = null;
    actionNotice = null;
    try {
      const address = recipient.trim();
      const sent = await posSalesApi.email(shown.id, address ? [address] : null);
      actionNotice = `El documento se enviará a ${sent.recipients.join(', ')}.`;
      showMail = false;
      recipient = '';
    } catch (err) {
      actionError = err instanceof Error ? err.message : 'No se pudo enviar el correo.';
    } finally {
      mailing = false;
    }
  }
</script>

<section
  class="mx-auto max-w-xl rounded-2xl border border-border bg-surface p-6 text-center"
  aria-live="polite"
>
  <p class="text-sm font-semibold uppercase tracking-wider text-success">Venta registrada</p>
  <p class="mt-1 text-sm text-foreground-muted">
    {shown.code} · {shown.document_type === '03' ? 'Crédito fiscal' : 'Factura'} · {shown.customer_name}
  </p>
  <div class="mt-6 grid gap-3 sm:grid-cols-2">
    <div class="rounded-xl bg-surface-muted p-4">
      <p class="text-xs text-foreground-muted">Total</p>
      <p class="text-2xl font-bold tabular-nums text-foreground">{formatMoney(shown.total)}</p>
    </div>
    <div class="rounded-xl border border-success/30 bg-success/10 p-4">
      <p class="text-xs text-foreground-muted">Vuelto a entregar</p>
      <p class="text-3xl font-bold tabular-nums text-foreground" data-testid="done-change">
        {formatMoney(shown.change_given)}
      </p>
    </div>
  </div>
  <div class="mt-5 flex flex-col items-center gap-1">
    <Badge variant={status.variant}>{status.label}</Badge>
    {#if shown.control_number}<p class="font-mono text-xs text-foreground-muted">
        {shown.control_number}
      </p>{/if}
    {#if shown.settled}<p class="text-xs text-foreground-muted">Cobro registrado</p>{/if}
  </div>
  {#if actionError}
    <div
      class="mt-4 rounded-lg border border-danger/30 bg-danger/10 p-3 text-left text-sm text-danger"
      role="alert"
    >
      {actionError}
    </div>
  {/if}
  {#if actionNotice}
    <p class="mt-4 text-sm text-success" role="status">{actionNotice}</p>
  {/if}
  <div class="mt-6 flex flex-wrap justify-center gap-2">
    <Button
      variant="secondary"
      disabled={!printable || printing}
      describedby={printable ? undefined : 'ticket-wait'}
      onclick={print}>{printing ? 'Preparando…' : 'Imprimir tiquete'}</Button
    >
    <Button variant="secondary" disabled={!printable} onclick={() => (showMail = !showMail)}
      >Enviar por correo</Button
    >
    <Button size="lg" onclick={onnext}>Nueva venta</Button>
  </div>
  {#if !printable && !['rejected', 'failed'].includes(shown.document_status)}
    <p id="ticket-wait" class="mt-2 text-xs text-foreground-muted">
      El tiquete se imprime cuando el documento queda emitido.
    </p>
  {/if}
  {#if showMail}
    <form class="mt-4 flex flex-col gap-2 text-left sm:flex-row" onsubmit={sendMail}>
      <label class="min-w-0 flex-1 text-sm text-foreground-muted"
        >Correo del cliente<input
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground"
          type="email"
          maxlength="200"
          placeholder={shown.document_type === '03'
            ? 'Vacío: el de su ficha'
            : 'cliente@correo.com'}
          bind:value={recipient}
        /></label
      >
      <Button
        type="submit"
        class="sm:self-end"
        disabled={mailing || (shown.document_type !== '03' && !recipient.trim())}
        >{mailing ? 'Enviando…' : 'Enviar'}</Button
      >
    </form>
  {/if}
</section>
