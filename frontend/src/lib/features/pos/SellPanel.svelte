<script lang="ts">
  /**
   * Venta de mostrador: buscar o escanear, armar el carrito, elegir consumidor final o crédito fiscal,
   * cobrar y ver el documento. Los totales vienen siempre del servidor (el mismo cálculo de Ventas).
   */
  import Button from '#lib/components/ui/Button.svelte';
  import { HttpError } from '#lib/api/client.ts';
  import { posSalesApi } from '#lib/api/pos.ts';
  import type {
    CatalogItem,
    CounterCatalog,
    PosSaleOut,
    PosShift,
    SalePaymentInput,
    SalePreview,
    SupervisorApproval,
    Taxpayer
  } from '#lib/types/pos.ts';
  import PaymentDialog from './PaymentDialog.svelte';
  import SaleDone from './SaleDone.svelte';
  import TaxpayerPicker from './TaxpayerPicker.svelte';
  import { formatMoney, idempotencyKey } from './format.ts';

  interface Props {
    shift: PosShift;
  }

  let { shift }: Props = $props();

  interface CartItem {
    key: string;
    item: CatalogItem;
    unitId: number;
    quantity: string;
    /** Descuento en %, vacío si no hay; sobre el tope del cajero lo autoriza un supervisor. */
    discount: string;
  }

  /** Un descuento válido va de 0 a 100 con hasta dos decimales; vacío es sin descuento. */
  function discountValid(value: string): boolean {
    const text = value.trim();
    if (!text) return true;
    if (!/^\d{1,3}(\.\d{1,2})?$/.test(text)) return false;
    return Number(text) <= 100;
  }

  let catalog = $state<CounterCatalog | null>(null);
  let loading = $state(true);
  let error = $state<string | null>(null);
  let search = $state('');
  let cart = $state<CartItem[]>([]);
  let taxpayer = $state<Taxpayer | null>(null);
  let preview = $state<SalePreview | null>(null);
  let previewError = $state<string | null>(null);
  let previewing = $state(false);
  let paying = $state(false);
  let picking = $state(false);
  let saving = $state(false);
  let saleError = $state<string | null>(null);
  let done = $state<PosSaleOut | null>(null);
  let key = $state(idempotencyKey('venta'));
  let searchInput = $state<HTMLInputElement | null>(null);
  let previewTicket = 0;

  const visible = $derived.by(() => {
    const items = catalog?.items ?? [];
    const term = search.trim().toLocaleLowerCase('es');
    if (!term) return items;
    return items.filter(
      (item) =>
        item.name.toLocaleLowerCase('es').includes(term) ||
        item.sku.toLocaleLowerCase('es').includes(term)
    );
  });

  function quantity(value: string): string {
    const number = Number(value);
    return number.toLocaleString('es-SV', { maximumFractionDigits: 3 });
  }

  async function loadCatalog(term = '') {
    try {
      const result = await posSalesApi.catalog(term);
      if (!term) catalog = result;
      return result;
    } catch (err) {
      error = err instanceof Error ? err.message : 'No se pudo cargar la vitrina.';
      return null;
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    void shift.id;
    void loadCatalog();
  });

  function add(item: CatalogItem, unitId?: number) {
    const unit = unitId ?? item.units[0]?.unit_id;
    if (unit === undefined) return;
    const existing = cart.find(
      (line) => line.item.inventory_item_id === item.inventory_item_id && line.unitId === unit
    );
    if (existing) {
      cart = cart.map((line) =>
        line === existing ? { ...line, quantity: String(Number(line.quantity) + 1) } : line
      );
    } else {
      cart = [
        ...cart,
        { key: crypto.randomUUID(), item, unitId: unit, quantity: '1', discount: '' }
      ];
    }
    search = '';
    searchInput?.focus();
  }

  async function onSearchKey(event: KeyboardEvent) {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    if (visible.length === 1) {
      add(visible[0]!);
      return;
    }
    const term = search.trim();
    if (!term) return;
    // Un código de barras no está en el nombre: se busca en el servidor.
    const found = await loadCatalog(term);
    if (found && found.items.length === 1) add(found.items[0]!);
  }

  function setQuantity(line: CartItem, value: string) {
    cart = cart.map((item) => (item === line ? { ...item, quantity: value } : item));
  }

  function setDiscount(line: CartItem, value: string) {
    cart = cart.map((item) => (item === line ? { ...item, discount: value } : item));
  }

  function remove(line: CartItem) {
    cart = cart.filter((item) => item !== line);
  }

  const discountsValid = $derived(cart.every((line) => discountValid(line.discount)));

  const cartLines = $derived(
    cart
      .filter((line) => Number(line.quantity) > 0)
      .map((line) => {
        const discount = line.discount.trim();
        return {
          product_id: line.item.product_id,
          variant_id: line.item.variant_id,
          unit_id: line.unitId,
          quantity: line.quantity,
          ...(discount ? { discount_percent: discount } : {})
        };
      })
  );

  $effect(() => {
    const lines = cartLines;
    const customer = taxpayer?.id ?? null;
    if (!discountsValid) {
      preview = null;
      previewError = 'El descuento va de 0 a 100 %, con hasta dos decimales.';
      return;
    }
    if (!lines.length) {
      preview = null;
      previewError = null;
      return;
    }
    const ticket = ++previewTicket;
    previewing = true;
    const timer = window.setTimeout(async () => {
      try {
        const result = await posSalesApi.preview(lines, customer);
        if (ticket === previewTicket) {
          preview = result;
          previewError = null;
        }
      } catch (err) {
        if (ticket === previewTicket) {
          preview = null;
          previewError = err instanceof Error ? err.message : 'No se pudo calcular la venta.';
        }
      } finally {
        if (ticket === previewTicket) previewing = false;
      }
    }, 250);
    return () => window.clearTimeout(timer);
  });

  async function sell(payments: SalePaymentInput[], approval: SupervisorApproval | null) {
    saving = true;
    saleError = null;
    try {
      done = await posSalesApi.sell({
        lines: cartLines,
        customer_id: taxpayer?.id ?? null,
        payments,
        approval,
        notes: null,
        idempotency_key: key
      });
      paying = false;
    } catch (err) {
      saleError = err instanceof Error ? err.message : 'No se pudo registrar la venta.';
      // Sin respuesta, la misma llave evita cobrar dos veces al reintentar.
      if (!(err instanceof HttpError && err.status === 0)) key = idempotencyKey('venta');
    } finally {
      saving = false;
    }
  }

  function next() {
    done = null;
    cart = [];
    taxpayer = null;
    preview = null;
    key = idempotencyKey('venta');
    void loadCatalog();
    window.setTimeout(() => searchInput?.focus(), 0);
  }
</script>

{#if done}
  <SaleDone sale={done} onnext={next} />
{:else}
  <div class="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
    <section class="space-y-3" aria-label="Productos">
      <input
        bind:this={searchInput}
        class="h-12 w-full rounded-xl border border-border bg-surface px-4 text-base text-foreground placeholder:text-foreground-subtle focus:border-primary focus:outline-none"
        placeholder="Buscar o escanear el código de barras"
        aria-label="Buscar producto o escanear"
        autocomplete="off"
        bind:value={search}
        onkeydown={onSearchKey}
      />
      {#if loading}
        <div class="grid grid-cols-[repeat(auto-fill,minmax(9.5rem,1fr))] gap-2">
          {#each [1, 2, 3, 4, 5, 6] as item (item)}<div
              class="h-24 rounded-xl skeleton"
            ></div>{/each}
        </div>
      {:else if error}
        <div
          class="rounded-xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger"
          role="alert"
        >
          <p>{error}</p>
          <div class="mt-3">
            <Button variant="secondary" size="sm" onclick={() => loadCatalog()}>Reintentar</Button>
          </div>
        </div>
      {:else if (catalog?.items.length ?? 0) === 0}
        <div
          class="flex flex-col items-center rounded-xl border border-border bg-surface p-10 text-center"
        >
          <p class="font-semibold text-foreground">La vitrina está vacía</p>
          <p class="mt-1 max-w-sm text-sm text-foreground-muted">
            Pide al supervisor que pase productos a vitrina para poder venderlos.
          </p>
        </div>
      {:else if visible.length === 0}
        <p
          class="rounded-xl border border-border bg-surface p-6 text-center text-sm text-foreground-muted"
        >
          Nada coincide con «{search}». Pulsa Enter para buscar el código.
        </p>
      {:else}
        <div class="grid grid-cols-[repeat(auto-fill,minmax(9.5rem,1fr))] gap-2">
          {#each visible as item (item.inventory_item_id)}
            {@const unit = item.units[0]}
            <button
              type="button"
              class="flex min-h-24 flex-col rounded-xl border border-border bg-surface p-3 text-left transition-colors hover:border-primary hover:bg-primary/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              onclick={() => add(item)}
            >
              <span class="line-clamp-2 text-sm font-semibold text-foreground">{item.name}</span>
              <span class="mt-auto flex items-end justify-between gap-2 pt-2">
                <span class="text-base font-bold tabular-nums text-foreground">
                  {unit?.list_price
                    ? formatMoney(unit.list_price)
                    : 'Sin precio'}{#if unit?.list_price && catalog && !catalog.prices_include_vat}<span
                      class="text-xs font-normal text-foreground-muted"
                    >
                      + IVA</span
                    >{/if}
                </span>
                <span class="text-xs tabular-nums text-foreground-muted"
                  >{quantity(item.sellable)} {item.base_unit}</span
                >
              </span>
            </button>
          {/each}
        </div>
      {/if}
    </section>

    <aside
      class="flex min-w-0 flex-col rounded-xl border border-border bg-surface"
      aria-label="Venta en curso"
    >
      <div class="flex items-center justify-between gap-2 border-b border-border p-3">
        <div class="min-w-0">
          <p class="text-xs text-foreground-muted">{taxpayer ? 'Crédito fiscal' : 'Factura'}</p>
          <p class="truncate text-sm font-semibold text-foreground">
            {taxpayer ? taxpayer.name : 'Consumidor final'}
          </p>
        </div>
        {#if taxpayer}
          <Button variant="ghost" size="sm" onclick={() => (taxpayer = null)}>Quitar</Button>
        {:else}
          <Button variant="secondary" size="sm" onclick={() => (picking = true)}
            >Crédito fiscal</Button
          >
        {/if}
      </div>
      <ul class="max-h-[45vh] flex-1 divide-y divide-border overflow-y-auto">
        {#each cart as line (line.key)}
          {@const priced =
            preview?.lines[cart.filter((item) => Number(item.quantity) > 0).indexOf(line)]}
          <li class="p-3">
            <div class="flex items-start justify-between gap-2">
              <span class="text-sm font-medium text-foreground">{line.item.name}</span>
              <button
                type="button"
                class="text-xs text-foreground-muted hover:text-danger"
                aria-label={`Quitar ${line.item.name}`}
                onclick={() => remove(line)}>Quitar</button
              >
            </div>
            <div class="mt-2 flex min-w-0 items-center gap-2">
              <button
                type="button"
                class="h-9 w-9 shrink-0 rounded-lg border border-border text-lg"
                aria-label={`Una menos de ${line.item.name}`}
                onclick={() => setQuantity(line, String(Math.max(0, Number(line.quantity) - 1)))}
                >−</button
              >
              <input
                class="h-9 w-14 shrink-0 rounded-lg border border-border bg-surface text-center text-sm tabular-nums"
                inputmode="decimal"
                aria-label={`Cantidad de ${line.item.name}`}
                value={line.quantity}
                oninput={(event) =>
                  setQuantity(line, (event.currentTarget as HTMLInputElement).value)}
              />
              <button
                type="button"
                class="h-9 w-9 shrink-0 rounded-lg border border-border text-lg"
                aria-label={`Una más de ${line.item.name}`}
                onclick={() => setQuantity(line, String(Number(line.quantity) + 1))}>+</button
              >
              {#if line.item.units.length > 1}
                <select
                  class="h-9 min-w-0 flex-1 truncate rounded-lg border border-border bg-surface px-2 text-sm"
                  aria-label={`Unidad de ${line.item.name}`}
                  value={String(line.unitId)}
                  onchange={(event) =>
                    (cart = cart.map((item) =>
                      item === line
                        ? {
                            ...item,
                            unitId: Number((event.currentTarget as HTMLSelectElement).value)
                          }
                        : item
                    ))}
                >
                  {#each line.item.units as unit (unit.unit_id)}<option value={String(unit.unit_id)}
                      >{unit.unit_name}</option
                    >{/each}
                </select>
              {/if}
              <span class="ml-auto shrink-0 text-sm font-semibold tabular-nums"
                >{priced ? formatMoney(priced.line_total) : '—'}</span
              >
            </div>
            <div class="mt-2 flex items-center justify-between gap-2 text-xs text-foreground-muted">
              <span class="tabular-nums"
                >{priced ? `${formatMoney(priced.unit_price)} c/u` : ''}</span
              >
              <label class="flex items-center gap-1.5">
                Desc.
                <input
                  class={[
                    'h-8 w-16 rounded-lg border bg-surface px-2 text-right text-sm tabular-nums text-foreground',
                    discountValid(line.discount) ? 'border-border' : 'border-danger'
                  ]}
                  inputmode="decimal"
                  placeholder={priced ? String(Number(priced.discount_percent)) : '0'}
                  title="Vacío: el descuento del cliente o de la lista; escribe otro para cambiarlo."
                  aria-label={`Descuento de ${line.item.name} en porcentaje`}
                  aria-invalid={!discountValid(line.discount)}
                  value={line.discount}
                  oninput={(event) =>
                    setDiscount(line, (event.currentTarget as HTMLInputElement).value)}
                />
                %
              </label>
            </div>
          </li>
        {:else}
          <li class="p-6 text-center text-sm text-foreground-muted">
            Toca un producto o escanéalo para empezar.
          </li>
        {/each}
      </ul>
      <div class="space-y-1 border-t border-border p-3 text-sm">
        {#if preview}
          <div class="flex justify-between text-foreground-muted">
            <!-- El subtotal del servidor ya trae restado el descuento: se muestra el bruto. -->
            <span>Subtotal</span><span class="tabular-nums" data-testid="sale-gross"
              >{formatMoney(
                (
                  (Math.round(Number(preview.subtotal) * 100) +
                    Math.round(Number(preview.total_discount) * 100)) /
                  100
                ).toFixed(2)
              )}</span
            >
          </div>
          {#if Number(preview.total_discount) > 0}<div
              class="flex justify-between text-foreground-muted"
            >
              <span>Descuento</span><span class="tabular-nums"
                >−{formatMoney(preview.total_discount)}</span
              >
            </div>{/if}
          {#if preview.document_type === '03'}<div
              class="flex justify-between text-foreground-muted"
            >
              <span>IVA</span><span class="tabular-nums">{formatMoney(preview.vat)}</span>
            </div>{/if}
          {#if Number(preview.vat_withheld) > 0}<div
              class="flex justify-between text-foreground-muted"
            >
              <span>IVA retenido</span><span class="tabular-nums"
                >−{formatMoney(preview.vat_withheld)}</span
              >
            </div>{/if}
          {#if Number(preview.vat_perceived) > 0}<div
              class="flex justify-between text-foreground-muted"
            >
              <span>IVA percibido</span><span class="tabular-nums"
                >{formatMoney(preview.vat_perceived)}</span
              >
            </div>{/if}
        {/if}
        <div class="flex items-baseline justify-between pt-1">
          <span class="font-semibold text-foreground">Total</span>
          <span class="text-2xl font-bold tabular-nums text-foreground" data-testid="sale-total"
            >{preview ? formatMoney(preview.total) : '$0.00'}</span
          >
        </div>
        {#if previewError}<p class="text-sm text-danger" role="alert">{previewError}</p>{/if}
        {#if preview?.requires_authorization}
          <p
            class="rounded-lg border border-warning/30 bg-warning/10 p-2 text-xs text-foreground"
            data-testid="needs-supervisor"
          >
            El descuento pasa de tu tope: al cobrar, un supervisor lo autoriza con su PIN.
          </p>
        {/if}
        <Button
          size="lg"
          class="mt-2 w-full"
          disabled={!preview || previewing || !discountsValid || cartLines.length === 0}
          onclick={() => {
            saleError = null;
            paying = true;
          }}
        >
          {preview ? `Cobrar ${formatMoney(preview.total)}` : 'Cobrar'}
        </Button>
      </div>
    </aside>
  </div>

  {#if preview}
    <PaymentDialog
      open={paying}
      total={preview.total}
      branchId={shift.branch_id}
      requiresAuthorization={preview.requires_authorization}
      {saving}
      error={saleError}
      onclose={() => (paying = false)}
      onpay={sell}
    />
  {/if}
  <TaxpayerPicker
    open={picking}
    onclose={() => (picking = false)}
    onselect={(value) => {
      taxpayer = value;
      picking = false;
    }}
  />
{/if}
