<script lang="ts">
  /**
   * Devolver en caja: se busca la venta por su número, se marca lo que vuelve, el medio del reintegro
   * y el supervisor autoriza con su PIN. El sistema emite el ajuste fiscal y el reintegro resta en el
   * arqueo del turno.
   */
  import Badge from '#lib/components/ui/Badge.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import { posSalesApi } from '#lib/api/pos.ts';
  import type {
    PaymentMethodName,
    PosReturnableLine,
    PosReturnOut,
    PosSaleOut,
    PosShift,
    SupervisorApproval
  } from '#lib/types/pos.ts';
  import SupervisorApprovalFields from './SupervisorApprovalFields.svelte';
  import { formatDateTime, formatMoney, saleDocumentStatus } from './format.ts';

  interface Props {
    shift: PosShift;
  }

  let { shift }: Props = $props();

  const METHODS: { value: PaymentMethodName; label: string }[] = [
    { value: 'cash', label: 'Efectivo' },
    { value: 'card', label: 'Tarjeta' },
    { value: 'transfer', label: 'Transferencia' }
  ];
  const QUANTITY = /^\d{1,9}(\.\d{1,3})?$/;

  let code = $state('');
  let searching = $state(false);
  let sale = $state<PosSaleOut | null>(null);
  let lines = $state<PosReturnableLine[]>([]);
  let quantities = $state<Record<string, string>>({});
  let method = $state<PaymentMethodName>('cash');
  let reference = $state('');
  let reason = $state('');
  let approval = $state<SupervisorApproval | null>(null);
  let saving = $state(false);
  let error = $state<string | null>(null);
  let done = $state<PosReturnOut | null>(null);
  let key = $state(crypto.randomUUID());

  function quantityError(line: PosReturnableLine): string | null {
    const raw = (quantities[line.delivery_line_id] ?? '').trim();
    if (!raw) return null;
    if (!QUANTITY.test(raw)) return 'Cantidad no válida.';
    if (Number(raw) > Number(line.returnable_base)) return 'Más de lo que puede volver.';
    return null;
  }

  const chosen = $derived(
    lines
      .map((line) => ({
        delivery_line_id: line.delivery_line_id,
        quantity_base: (quantities[line.delivery_line_id] ?? '').trim()
      }))
      .filter((line) => line.quantity_base && Number(line.quantity_base) > 0)
  );
  const linesValid = $derived(lines.every((line) => quantityError(line) === null));
  const problem = $derived.by(() => {
    if (chosen.length === 0) return 'Escribe cuánto vuelve de al menos un producto.';
    if (!linesValid) return 'Revisa las cantidades.';
    if (reason.trim().length < 5) return 'Escribe el motivo (mínimo 5 caracteres).';
    if (method !== 'cash' && reference.trim().length < 4)
      return 'Escribe la referencia del reintegro (mínimo 4 caracteres).';
    if (approval === null) return 'Falta la autorización del supervisor.';
    return null;
  });

  async function search(event: SubmitEvent) {
    event.preventDefault();
    searching = true;
    error = null;
    sale = null;
    lines = [];
    quantities = {};
    try {
      const found = await posSalesApi.lookup(code.trim());
      lines = await posSalesApi.returnable(found.id);
      sale = found;
    } catch (err) {
      error = err instanceof Error ? err.message : 'No se pudo buscar la venta.';
    } finally {
      searching = false;
    }
  }

  function returnAll() {
    quantities = Object.fromEntries(
      lines.map((line) => [line.delivery_line_id, String(Number(line.returnable_base))])
    );
  }

  async function submit() {
    if (!sale || problem || !approval) return;
    saving = true;
    error = null;
    try {
      done = await posSalesApi.createReturn(sale.id, {
        lines: chosen,
        method,
        reference: method === 'cash' ? null : reference.trim(),
        reason: reason.trim(),
        approval,
        idempotency_key: key
      });
    } catch (err) {
      error = err instanceof Error ? err.message : 'No se pudo registrar la devolución.';
    } finally {
      saving = false;
    }
  }

  function reset() {
    done = null;
    sale = null;
    lines = [];
    quantities = {};
    code = '';
    reason = '';
    reference = '';
    method = 'cash';
    approval = null;
    error = null;
    key = crypto.randomUUID();
  }
</script>

{#if done}
  <section
    class="mx-auto max-w-xl rounded-2xl border border-border bg-surface p-6 text-center"
    aria-live="polite"
  >
    <p class="text-sm font-semibold uppercase tracking-wider text-success">Devolución registrada</p>
    <p class="mt-1 text-sm text-foreground-muted">
      {done.code} · de {done.sale_code} · autorizó {done.authorized_by_name}
    </p>
    <div class="mt-6 rounded-xl border border-success/30 bg-success/10 p-4">
      <p class="text-xs text-foreground-muted">
        {done.method === 'cash'
          ? 'Entrega al cliente en efectivo'
          : `Reintegro por ${done.method === 'card' ? 'tarjeta' : 'transferencia'}`}
      </p>
      <p class="text-3xl font-bold tabular-nums text-foreground" data-testid="return-amount">
        {formatMoney(done.amount)}
      </p>
    </div>
    <p class="mt-4 text-sm text-foreground-muted">
      Se emite {done.adjustment_kind === 'credit_note'
        ? 'la nota de crédito'
        : 'el evento de retorno'} ante Hacienda. Lo devuelto queda en revisión en la bodega, no vuelve
      a la vitrina.
    </p>
    <div class="mt-6"><Button size="lg" onclick={reset}>Nueva devolución</Button></div>
  </section>
{:else}
  <div class="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_360px]">
    <section
      class="min-w-0 rounded-xl border border-border bg-surface p-5"
      aria-labelledby="ret-title"
    >
      <h2 id="ret-title" class="text-base font-semibold text-foreground">Devolver una venta</h2>
      <form class="mt-3 flex gap-2" onsubmit={search}>
        <input
          class="h-10 min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 text-sm text-foreground"
          placeholder="Número de la venta (VC-000123)"
          aria-label="Número de la venta"
          maxlength="20"
          bind:value={code}
        />
        <Button type="submit" variant="secondary" disabled={searching || !code.trim()}
          >{searching ? 'Buscando…' : 'Buscar'}</Button
        >
      </form>

      {#if error}
        <div
          class="mt-3 rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-danger"
          role="alert"
        >
          {error}
        </div>
      {/if}

      {#if searching}
        <div class="mt-4 h-32 rounded-lg skeleton"></div>
      {:else if sale}
        {@const status = saleDocumentStatus(sale.document_status)}
        <div
          class="mt-4 flex flex-wrap items-start justify-between gap-2 border-b border-border pb-3"
        >
          <div class="min-w-0">
            <p class="font-medium text-foreground">
              {sale.code} · {sale.document_type === '03' ? 'Crédito fiscal' : 'Factura'}
            </p>
            <p class="truncate text-sm text-foreground-muted">{sale.customer_name}</p>
            <p class="text-xs text-foreground-subtle">{formatDateTime(sale.created_at)}</p>
          </div>
          <div class="flex flex-col items-end gap-1">
            <span class="font-semibold tabular-nums text-foreground">{formatMoney(sale.total)}</span
            >
            <Badge variant={status.variant}>{status.label}</Badge>
          </div>
        </div>
        {#if lines.every((line) => Number(line.returnable_base) <= 0)}
          <p class="mt-4 text-sm text-foreground-muted">Todo lo de esta venta ya se devolvió.</p>
        {:else}
          <div class="mt-3 flex items-center justify-between">
            <h3 class="text-sm font-semibold text-foreground">¿Qué vuelve?</h3>
            <button
              type="button"
              class="text-sm font-medium text-primary hover:underline"
              onclick={returnAll}>Devolver todo</button
            >
          </div>
          <ul class="mt-2 divide-y divide-border">
            {#each lines as line (line.delivery_line_id)}
              {@const lineError = quantityError(line)}
              <li class="flex items-center justify-between gap-3 py-2 text-sm">
                <div class="min-w-0">
                  <p class="truncate font-medium text-foreground">{line.product_name}</p>
                  <p class="text-xs text-foreground-muted">
                    Puede volver {Number(line.returnable_base)} de {Number(line.sold_base)}
                    {line.base_unit_name}
                  </p>
                  {#if lineError}<p class="text-xs text-danger">{lineError}</p>{/if}
                </div>
                <input
                  class="h-9 w-20 flex-none rounded-lg border border-border bg-surface px-2 text-right text-sm tabular-nums text-foreground"
                  inputmode="decimal"
                  placeholder="0"
                  aria-label={`Cantidad que vuelve de ${line.product_name}`}
                  disabled={Number(line.returnable_base) <= 0}
                  value={quantities[line.delivery_line_id] ?? ''}
                  oninput={(event) =>
                    (quantities = {
                      ...quantities,
                      [line.delivery_line_id]: (event.currentTarget as HTMLInputElement).value
                    })}
                />
              </li>
            {/each}
          </ul>
        {/if}
      {:else}
        <p class="mt-4 text-sm text-foreground-muted">
          Busca la venta por el número de su tiquete. Puede ser de cualquier turno de la sucursal.
        </p>
      {/if}
    </section>

    {#if sale && lines.some((line) => Number(line.returnable_base) > 0)}
      <aside class="min-w-0 space-y-4 rounded-xl border border-border bg-surface p-5">
        <label class="block text-sm text-foreground-muted"
          >Motivo<textarea
            class="mt-1 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground"
            rows="2"
            maxlength="300"
            bind:value={reason}
          ></textarea></label
        >
        <fieldset>
          <legend class="text-sm text-foreground-muted">Reintegro</legend>
          <div class="mt-1 flex gap-1 rounded-lg border border-border bg-surface-muted p-1">
            {#each METHODS as option (option.value)}
              <button
                type="button"
                aria-pressed={method === option.value}
                class={`flex-1 rounded-md px-2 py-1.5 text-sm font-medium ${method === option.value ? 'bg-surface text-foreground shadow-sm' : 'text-foreground-muted'}`}
                onclick={() => (method = option.value)}>{option.label}</button
              >
            {/each}
          </div>
        </fieldset>
        {#if method !== 'cash'}
          <label class="block text-sm text-foreground-muted"
            >{method === 'card'
              ? 'Referencia de la reversión'
              : 'Referencia de la transferencia'}<input
              class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground"
              maxlength="60"
              bind:value={reference}
            /></label
          >
        {/if}
        <SupervisorApprovalFields
          branchId={shift.branch_id}
          reason="Toda devolución la autoriza un supervisor."
          onchange={(value) => (approval = value)}
        />
        <p class="text-xs text-foreground-muted">
          El monto lo calcula el sistema con los precios de la venta. Lo devuelto queda en revisión
          en la bodega.
        </p>
        {#if problem}<p class="text-xs text-foreground-muted" id="return-problem">{problem}</p>{/if}
        <Button
          size="lg"
          class="w-full"
          disabled={saving || problem !== null}
          describedby={problem ? 'return-problem' : undefined}
          onclick={submit}>{saving ? 'Registrando…' : 'Registrar devolución'}</Button
        >
      </aside>
    {/if}
  </div>
{/if}
