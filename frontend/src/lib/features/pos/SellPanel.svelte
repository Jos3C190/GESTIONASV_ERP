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
  import ProductThumb from './ProductThumb.svelte';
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
  /** Categoría elegida en los filtros; vacío es «Todo». */
  let category = $state('');
  let categoryStrip = $state<HTMLDivElement | null>(null);
  let canScrollLeft = $state(false);
  let canScrollRight = $state(false);

  function updateCategoryArrows() {
    const strip = categoryStrip;
    if (!strip) return;
    canScrollLeft = strip.scrollLeft > 1;
    canScrollRight = strip.scrollLeft + strip.clientWidth < strip.scrollWidth - 1;
  }

  function scrollCategories(direction: -1 | 1) {
    categoryStrip?.scrollBy({
      left: direction * categoryStrip.clientWidth * 0.8,
      behavior: 'smooth'
    });
  }

  /** Con ratón, la rueda vertical desplaza la fila de categorías a los lados. */
  function onCategoryWheel(event: WheelEvent) {
    const strip = categoryStrip;
    if (!strip || Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
    if (strip.scrollWidth <= strip.clientWidth) return;
    event.preventDefault();
    strip.scrollLeft += event.deltaY;
    updateCategoryArrows();
  }

  $effect(() => {
    const strip = categoryStrip;
    if (!strip) return;
    updateCategoryArrows();
    const observer = new ResizeObserver(updateCategoryArrows);
    observer.observe(strip);
    return () => observer.disconnect();
  });
  /** En el teléfono el carrito se abre como hoja desde abajo. */
  let cartOpen = $state(false);
  /** Líneas con el campo de descuento a la vista. */
  let discountOpen = $state<Record<string, boolean>>({});

  const categories = $derived.by(() => {
    const counts = new Map<string, number>();
    for (const item of catalog?.items ?? []) {
      const name = item.category ?? 'Otros';
      counts.set(name, (counts.get(name) ?? 0) + 1);
    }
    return [...counts.entries()].sort(([a], [b]) => a.localeCompare(b, 'es'));
  });

  const visible = $derived.by(() => {
    const items = (catalog?.items ?? []).filter(
      (item) => !category || (item.category ?? 'Otros') === category
    );
    const term = search.trim().toLocaleLowerCase('es');
    if (!term) return items;
    return items.filter(
      (item) =>
        item.name.toLocaleLowerCase('es').includes(term) ||
        item.sku.toLocaleLowerCase('es').includes(term)
    );
  });

  /** Piezas de cada producto que ya van en el carrito (para la marca en la tarjeta). */
  const inCart = $derived.by(() => {
    const counts = new Map<string, number>();
    for (const line of cart)
      counts.set(
        line.item.inventory_item_id,
        (counts.get(line.item.inventory_item_id) ?? 0) + Number(line.quantity || 0)
      );
    return counts;
  });
  const pieces = $derived(cart.reduce((sum, line) => sum + Number(line.quantity || 0), 0));

  /** Aviso cuando se intenta pasar de lo que hay en la vitrina. */
  let stockNotice = $state<string | null>(null);

  function factorOf(item: CatalogItem, unitId: number): number {
    return Number(item.units.find((unit) => unit.unit_id === unitId)?.factor ?? 1) || 1;
  }

  /** Cantidad en unidad base que ya ocupan en el carrito las líneas de ese producto (menos `skip`). */
  function usedBase(item: CatalogItem, skip?: CartItem): number {
    return cart
      .filter((line) => line !== skip && line.item.inventory_item_id === item.inventory_item_id)
      .reduce(
        (sum, line) => sum + Number(line.quantity || 0) * factorOf(line.item, line.unitId),
        0
      );
  }

  /** Lo máximo que puede llevar una línea en su unidad, sin pasar de lo que hay en la vitrina. */
  function maxFor(item: CatalogItem, unitId: number, skip?: CartItem): number {
    const room = Math.max(0, Number(item.sellable) - usedBase(item, skip));
    const max = room / factorOf(item, unitId);
    return item.base_unit === 'u' ? Math.floor(max + 1e-9) : Math.floor(max * 1000 + 1e-6) / 1000;
  }

  function soldOut(item: CatalogItem): boolean {
    const unit = item.units[0];
    return unit === undefined || maxFor(item, unit.unit_id) < 1;
  }

  function limitNotice(item: CatalogItem) {
    stockNotice = `Solo hay ${available(item)} de ${item.name}.`;
  }

  function available(item: CatalogItem): string {
    const value = Number(item.sellable);
    const amount = value.toLocaleString('es-SV', { maximumFractionDigits: 3 });
    if (item.base_unit === 'u') return `${amount} ${value === 1 ? 'disponible' : 'disponibles'}`;
    return `${amount} ${item.base_unit} disponibles`;
  }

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
    if (maxFor(item, unit) < 1) {
      limitNotice(item);
      return;
    }
    stockNotice = null;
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
    // El lector de códigos sigue escribiendo en el buscador, pero la página no vuelve arriba.
    searchInput?.focus({ preventScroll: true });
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

  function setQuantity(line: CartItem, value: string): string {
    // Mientras se escribe se acepta lo que haya (vacío, «0.» para kg); solo se topa lo que pasa del máximo.
    const max = maxFor(line.item, line.unitId, line);
    let next = value;
    if (value.trim() !== '' && Number(value) > max) {
      next = String(max);
      limitNotice(line.item);
    } else {
      stockNotice = null;
    }
    cart = cart.map((item) => (item === line ? { ...item, quantity: next } : item));
    return next;
  }

  /** Al terminar de escribir (o con «−»), una línea en 0 sale del carrito. */
  function settleQuantity(line: CartItem) {
    const current = cart.find((item) => item.key === line.key);
    if (current && !(Number(current.quantity) > 0)) remove(current);
  }

  function decrement(line: CartItem) {
    const next = Number(line.quantity) - 1;
    if (next <= 0) {
      remove(line);
      return;
    }
    setQuantity(line, String(next));
  }

  function setDiscount(line: CartItem, value: string) {
    cart = cart.map((item) => (item === line ? { ...item, discount: value } : item));
  }

  function remove(line: CartItem) {
    cart = cart.filter((item) => item !== line);
    if (cart.length === 0) cartOpen = false;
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
    discountOpen = {};
    cartOpen = false;
    taxpayer = null;
    preview = null;
    key = idempotencyKey('venta');
    void loadCatalog();
    window.setTimeout(() => searchInput?.focus(), 0);
  }
</script>

{#snippet totals()}
  <div class="space-y-1 text-sm">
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
      {#if Number(preview.total_discount) > 0}<div class="flex justify-between text-success">
          <span>Descuento</span><span class="tabular-nums"
            >−{formatMoney(preview.total_discount)}</span
          >
        </div>{/if}
      {#if preview.document_type === '03'}<div class="flex justify-between text-foreground-muted">
          <span>IVA 13 %</span><span class="tabular-nums">{formatMoney(preview.vat)}</span>
        </div>{/if}
      {#if Number(preview.vat_withheld) > 0}<div class="flex justify-between text-foreground-muted">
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
      class="mt-2 h-14 w-full text-base"
      disabled={!preview || previewing || !discountsValid || cartLines.length === 0}
      onclick={() => {
        saleError = null;
        paying = true;
      }}
    >
      {preview ? `Cobrar ${formatMoney(preview.total)}` : 'Cobrar'}
    </Button>
  </div>
{/snippet}

{#if done}
  <SaleDone sale={done} onnext={next} />
{:else}
  <div
    class="grid grid-cols-[minmax(0,1fr)] gap-4 pb-24 lg:grid-cols-[minmax(0,1fr)_400px] lg:pb-0"
  >
    <section class="min-w-0 space-y-3" aria-label="Productos">
      <div class="relative">
        <svg
          class="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-foreground-subtle"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg
        >
        <input
          bind:this={searchInput}
          class="h-12 w-full rounded-xl border border-border bg-surface pl-12 pr-4 text-base text-foreground placeholder:text-foreground-subtle focus:border-primary focus:outline-none"
          placeholder="Buscar por nombre o escanear el código de barras"
          aria-label="Buscar producto o escanear"
          autocomplete="off"
          bind:value={search}
          onkeydown={onSearchKey}
        />
      </div>

      {#if categories.length > 1}
        <div class="flex items-center gap-2">
          <div
            bind:this={categoryStrip}
            class="-mx-1 flex min-w-0 flex-1 gap-2 overflow-x-auto scroll-smooth px-1 pb-1 [scrollbar-width:none]"
            role="group"
            aria-label="Categorías"
            onscroll={updateCategoryArrows}
            onwheel={onCategoryWheel}
          >
            {#each [['', catalog?.items.length ?? 0] as [string, number], ...categories] as [name, count] (name)}
              <button
                type="button"
                aria-pressed={category === name}
                class={[
                  'flex h-10 shrink-0 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-colors',
                  category === name
                    ? 'border-foreground bg-foreground text-surface'
                    : 'border-border bg-surface text-foreground hover:bg-surface-hover'
                ]}
                onclick={(event) => {
                  category = name;
                  event.currentTarget.scrollIntoView({ block: 'nearest', inline: 'nearest' });
                }}
              >
                {name || 'Todo'}
                <span class={category === name ? 'opacity-70' : 'text-foreground-subtle'}
                  >{count}</span
                >
              </button>
            {/each}
          </div>

          {#if canScrollLeft}
            <button
              type="button"
              class="order-first shrink-0 pb-1 text-foreground"
              aria-label="Ver categorías anteriores"
              onclick={() => scrollCategories(-1)}
            >
              <span
                class="flex h-10 w-10 items-center justify-center rounded-full border border-border bg-surface hover:bg-surface-hover"
              >
                <svg
                  viewBox="0 0 20 20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  class="h-4 w-4"
                  aria-hidden="true"
                  ><path
                    d="M12.5 15 7.5 10l5-5"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  /></svg
                >
              </span>
            </button>
          {/if}
          {#if canScrollRight}
            <button
              type="button"
              class="shrink-0 pb-1 text-foreground"
              aria-label="Ver más categorías"
              onclick={() => scrollCategories(1)}
            >
              <span
                class="flex h-10 w-10 items-center justify-center rounded-full border border-border bg-surface hover:bg-surface-hover"
              >
                <svg
                  viewBox="0 0 20 20"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  class="h-4 w-4"
                  aria-hidden="true"
                  ><path d="m7.5 15 5-5-5-5" stroke-linecap="round" stroke-linejoin="round" /></svg
                >
              </span>
            </button>
          {/if}
        </div>
      {/if}

      {#if loading}
        <div class="grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fill,minmax(10.5rem,1fr))]">
          {#each [1, 2, 3, 4, 5, 6] as item (item)}<div
              class="aspect-[4/5] rounded-2xl skeleton"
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
          class="flex flex-col items-center rounded-2xl border border-border bg-surface p-10 text-center"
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
              stroke-width="1.8"
              ><path d="M3 9h18l-2 11H5L3 9Z" /><path d="M8 9V6a4 4 0 0 1 8 0v3" /></svg
            >
          </span>
          <p class="mt-3 font-semibold text-foreground">La vitrina está vacía</p>
          <p class="mt-1 max-w-sm text-sm text-foreground-muted">
            Pide al supervisor que pase productos a vitrina para poder venderlos.
          </p>
        </div>
      {:else if visible.length === 0}
        <p
          class="rounded-xl border border-border bg-surface p-6 text-center text-sm text-foreground-muted"
        >
          Nada coincide con «{search}». Pulsa Enter para buscar el código de barras.
        </p>
      {:else}
        {#if stockNotice}
          <p
            class="mb-3 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm text-warning"
            role="status"
          >
            {stockNotice}
          </p>
        {/if}
        <div class="grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fill,minmax(10.5rem,1fr))]">
          {#each visible as item (item.inventory_item_id)}
            {@const unit = item.units[0]}
            {@const count = inCart.get(item.inventory_item_id) ?? 0}
            {@const full = soldOut(item)}
            <button
              type="button"
              disabled={full}
              class={[
                'group relative flex flex-col overflow-hidden rounded-2xl border bg-surface text-left transition-[border-color,box-shadow] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:cursor-not-allowed disabled:opacity-60',
                count > 0
                  ? 'border-primary ring-1 ring-primary'
                  : 'border-border hover:border-foreground-subtle hover:shadow-sm'
              ]}
              aria-label={full ? `${item.name}: ya está todo en la venta` : `Agregar ${item.name}`}
              onclick={() => add(item)}
            >
              <ProductThumb
                name={item.name}
                src={item.image_url}
                category={item.category}
                class="aspect-[4/3] w-full text-3xl"
              />
              {#if count > 0}
                <span
                  class="absolute right-2 top-2 min-w-7 rounded-full bg-primary px-2 py-0.5 text-center text-sm font-bold tabular-nums text-primary-foreground shadow"
                  data-testid="in-cart">{quantity(String(count))}</span
                >
              {/if}
              <span class="flex flex-1 flex-col gap-1 p-3">
                <span class="line-clamp-2 text-sm font-semibold leading-snug text-foreground"
                  >{item.name}</span
                >
                <span class="mt-auto flex items-end justify-between gap-2">
                  <span class="text-lg font-bold tabular-nums text-foreground">
                    {unit?.list_price
                      ? formatMoney(unit.list_price)
                      : 'Sin precio'}{#if unit?.list_price && catalog && !catalog.prices_include_vat}<span
                        class="text-xs font-normal text-foreground-muted"
                      >
                        + IVA</span
                      >{/if}
                  </span>
                </span>
                <span
                  class={[
                    'text-xs tabular-nums',
                    full && count > 0 ? 'font-medium text-warning' : 'text-foreground-muted'
                  ]}>{full && count > 0 ? 'Todo en la venta' : available(item)}</span
                >
              </span>
            </button>
          {/each}
        </div>
      {/if}
    </section>

    {#if cartOpen}
      <button
        type="button"
        class="fixed inset-0 z-30 bg-black/50 backdrop-blur-sm lg:hidden"
        aria-label="Cerrar la venta"
        onclick={() => (cartOpen = false)}
      ></button>
    {/if}
    <aside
      class={[
        'min-w-0 flex-col border-border bg-surface',
        'lg:sticky lg:top-4 lg:flex lg:max-h-[calc(100dvh-2rem)] lg:self-start lg:rounded-2xl lg:border',
        cartOpen
          ? 'fixed inset-x-0 bottom-0 z-40 flex max-h-[88dvh] rounded-t-2xl border-t shadow-2xl'
          : 'hidden'
      ]}
      aria-label="Venta en curso"
    >
      <div class="flex justify-center pt-2 lg:hidden" aria-hidden="true">
        <span class="h-1.5 w-10 rounded-full bg-border"></span>
      </div>
      <div class="flex items-center justify-between gap-2 border-b border-border p-4">
        <div class="min-w-0">
          <p class="text-xs font-medium uppercase tracking-wide text-foreground-muted">
            {taxpayer ? 'Crédito fiscal' : 'Factura'}
          </p>
          <p class="truncate text-sm font-semibold text-foreground">
            {taxpayer ? taxpayer.name : 'Consumidor final'}
          </p>
        </div>
        <div class="flex shrink-0 items-center gap-1">
          {#if taxpayer}
            <Button variant="ghost" size="sm" onclick={() => (taxpayer = null)}>Quitar</Button>
          {:else}
            <Button variant="secondary" size="sm" onclick={() => (picking = true)}
              >Crédito fiscal</Button
            >
          {/if}
          <button
            type="button"
            class="flex h-9 w-9 items-center justify-center rounded-lg text-foreground-muted hover:bg-surface-hover lg:hidden"
            aria-label="Seguir agregando productos"
            onclick={() => (cartOpen = false)}
          >
            <svg
              class="h-5 w-5"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
              aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg
            >
          </button>
        </div>
      </div>
      <ul class="min-h-0 flex-1 divide-y divide-border overflow-y-auto">
        {#each cart as line (line.key)}
          {@const priced =
            preview?.lines[cart.filter((item) => Number(item.quantity) > 0).indexOf(line)]}
          {@const showDiscount = discountOpen[line.key] || line.discount.trim() !== ''}
          <li class="flex gap-3 p-3">
            <ProductThumb
              name={line.item.name}
              src={line.item.image_url}
              category={line.item.category}
              class="h-12 w-12 shrink-0 rounded-lg text-lg"
            />
            <div class="min-w-0 flex-1">
              <div class="flex items-start justify-between gap-2">
                <span class="text-sm font-medium leading-snug text-foreground"
                  >{line.item.name}</span
                >
                <span class="shrink-0 text-sm font-semibold tabular-nums text-foreground"
                  >{priced ? formatMoney(priced.line_total) : '—'}</span
                >
              </div>
              <p class="text-xs tabular-nums text-foreground-muted">
                {priced
                  ? `${formatMoney(priced.unit_price)} c/u`
                  : ' '}{#if priced && Number(priced.discount_percent) > 0}
                  · <span class="text-success">−{Number(priced.discount_percent)} %</span>{/if}
              </p>
              <div class="mt-2 flex min-w-0 flex-wrap items-center gap-2">
                <div class="flex items-center rounded-lg border border-border">
                  <button
                    type="button"
                    class="h-9 w-9 text-lg text-foreground hover:bg-surface-hover disabled:cursor-not-allowed disabled:opacity-30"
                    aria-label={`Una menos de ${line.item.name}`}
                    onclick={() => decrement(line)}>−</button
                  >
                  <input
                    class="h-9 w-12 border-x border-border bg-surface text-center text-sm tabular-nums"
                    inputmode="decimal"
                    aria-label={`Cantidad de ${line.item.name}`}
                    value={line.quantity}
                    oninput={(event) => {
                      // Si se topó, el campo muestra el máximo aunque el estado no cambie.
                      const field = event.currentTarget as HTMLInputElement;
                      field.value = setQuantity(line, field.value);
                    }}
                    onchange={() => settleQuantity(line)}
                  />
                  <button
                    type="button"
                    class="h-9 w-9 text-lg text-foreground hover:bg-surface-hover disabled:cursor-not-allowed disabled:opacity-30"
                    aria-label={`Una más de ${line.item.name}`}
                    disabled={Number(line.quantity) + 1 > maxFor(line.item, line.unitId, line)}
                    onclick={() => setQuantity(line, String(Number(line.quantity) + 1))}>+</button
                  >
                </div>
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
                    {#each line.item.units as unit (unit.unit_id)}<option
                        value={String(unit.unit_id)}>{unit.unit_name}</option
                      >{/each}
                  </select>
                {/if}
                <span class="ml-auto flex items-center gap-1">
                  {#if !showDiscount}
                    <button
                      type="button"
                      class="h-9 rounded-lg px-2 text-xs font-medium text-foreground-muted hover:bg-surface-hover hover:text-foreground"
                      onclick={() => (discountOpen = { ...discountOpen, [line.key]: true })}
                      >Descuento</button
                    >
                  {/if}
                  <button
                    type="button"
                    class="flex h-9 w-9 items-center justify-center rounded-lg text-foreground-muted hover:bg-danger/10 hover:text-danger"
                    aria-label={`Quitar ${line.item.name}`}
                    onclick={() => remove(line)}
                  >
                    <svg
                      class="h-4 w-4"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      aria-hidden="true"
                      ><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" /></svg
                    >
                  </button>
                </span>
              </div>
              {#if showDiscount}
                <label class="mt-2 flex items-center gap-2 text-xs text-foreground-muted">
                  Descuento
                  <input
                    class={[
                      'h-8 w-20 rounded-lg border bg-surface px-2 text-right text-sm tabular-nums text-foreground',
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
              {/if}
            </div>
          </li>
        {:else}
          <li class="flex flex-col items-center gap-2 p-8 text-center">
            <span
              class="flex h-12 w-12 items-center justify-center rounded-full bg-surface-muted text-foreground-subtle"
              aria-hidden="true"
            >
              <svg
                class="h-6 w-6"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                ><circle cx="9" cy="20" r="1.5" /><circle cx="18" cy="20" r="1.5" /><path
                  d="M2 3h3l2.5 12h12L22 7H6.2"
                /></svg
              >
            </span>
            <p class="text-sm font-medium text-foreground">Aún no hay productos</p>
            <p class="text-sm text-foreground-muted">Toca un producto o escanéalo para empezar.</p>
          </li>
        {/each}
      </ul>
      <div class="border-t border-border p-4">{@render totals()}</div>
    </aside>
  </div>

  {#if !cartOpen}
    <div
      class="fixed inset-x-0 bottom-0 z-20 border-t border-border bg-surface/95 p-3 backdrop-blur lg:hidden"
    >
      <button
        type="button"
        class="flex h-14 w-full items-center justify-between gap-3 rounded-xl bg-primary px-4 text-primary-foreground disabled:opacity-50"
        disabled={cart.length === 0}
        onclick={() => (cartOpen = true)}
      >
        <span class="text-sm font-medium"
          >{cart.length === 0
            ? 'Agrega productos'
            : `${quantity(String(pieces))} ${pieces === 1 ? 'artículo' : 'artículos'}`}</span
        >
        <span class="flex items-center gap-2 text-base font-bold tabular-nums"
          >{preview ? formatMoney(preview.total) : '$0.00'}
          <span class="text-sm font-semibold">Ver venta</span></span
        >
      </button>
    </div>
  {/if}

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
