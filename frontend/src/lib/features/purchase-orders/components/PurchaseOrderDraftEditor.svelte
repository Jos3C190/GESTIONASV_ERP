<script lang="ts">
  import { goto } from '$app/navigation';
  import Button from '#lib/components/ui/Button.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import { HttpError } from '#lib/api/client.ts';
  import { catalogApi } from '#lib/api/catalog.ts';
  import { purchaseOrdersApi } from '#lib/api/purchase-orders.ts';
  import { getWarehouses } from '#lib/services/warehouses.ts';
  import { branch } from '#lib/stores/branch.svelte.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import type { Warehouse } from '#lib/features/warehouses/types.ts';
  import type { PurchaseOrder, PurchaseOrderExpenseType } from '#lib/types/purchase-order.ts';

  interface DraftLine {
    key: string;
    quotationDetailId: string;
    productId: number;
    unitId: number;
    quantity: string;
    unitPrice: string;
    included: boolean;
    awardId: string | null;
  }

  interface DraftExpense {
    key: string;
    expenseTypeId: string;
    amount: string;
    description: string;
  }

  let { orderId }: { orderId: string } = $props();

  let order = $state<PurchaseOrder | null>(null);
  let branchId = $state('');
  let warehouseId = $state('');
  let expectedDate = $state('');
  let notes = $state('');
  let lines = $state<DraftLine[]>([]);
  let expenseTypes = $state<PurchaseOrderExpenseType[]>([]);
  let expenses = $state<DraftExpense[]>([]);
  let loadingExpenseTypes = $state(false);
  let expenseTypesError = $state<string | null>(null);
  let expenseSequence = 0;
  let warehouses = $state<Warehouse[]>([]);
  let productLabels = $state<Map<number, string>>(new Map());
  let unitLabels = $state<Map<number, string>>(new Map());
  let loading = $state(true);
  let loadingWarehouses = $state(false);
  let saving = $state(false);
  let editable = $state(true);
  let error = $state<string | null>(null);
  let warehouseError = $state<string | null>(null);
  let validation = $state<Record<string, string>>({});
  let loadGeneration = 0;
  let warehouseGeneration = 0;

  let canManage = $derived(permissions.hasPermission('purchase_orders:manage'));
  let selectedCount = $derived(lines.filter((line) => line.included).length);
  let hasAwardedLines = $derived(lines.some((line) => line.awardId !== null));

  function errorMessage(cause: unknown, fallback: string): string {
    if (cause instanceof HttpError) return cause.message;
    if (cause instanceof Error && cause.message.trim()) return cause.message;
    return fallback;
  }

  function productLabel(productId: number): string {
    return productLabels.get(productId) ?? `Producto #${productId}`;
  }

  function unitLabel(unitId: number): string {
    return unitLabels.get(unitId) ?? `Unidad #${unitId}`;
  }

  function formatMoney(value: string, currency: string): string {
    const amount = Number(value);
    if (!Number.isFinite(amount)) return value;
    return new Intl.NumberFormat('es-SV', {
      style: 'currency',
      currency
    }).format(amount);
  }

  function fromOrder(item: PurchaseOrder) {
    branchId = item.branch_id ?? '';
    warehouseId = item.warehouse_id;
    expectedDate = item.expected_date ? item.expected_date.slice(0, 10) : '';
    notes = item.notes ?? '';
    lines = item.details.map((detail) => ({
      key: detail.id,
      quotationDetailId: detail.purchase_quotation_detail_id,
      productId: detail.product_id,
      unitId: detail.unit_id,
      quantity: detail.quantity,
      unitPrice: detail.unit_price,
      included: true,
      awardId: detail.purchase_consolidation_award_id ?? null
    }));
    expenses = item.expenses.map((expense) => ({
      key: expense.id,
      expenseTypeId: expense.expense_type_id,
      amount: expense.amount,
      description: expense.description ?? ''
    }));
  }

  function addExpense() {
    const firstType = expenseTypes[0];
    if (!firstType || expenses.length >= 50) return;

    expenses = [
      ...expenses,
      {
        key: `new-expense-${++expenseSequence}`,
        expenseTypeId: firstType.id,
        amount: '',
        description: ''
      }
    ];
    validation = {};
  }

  function updateExpense(index: number, patch: Partial<Omit<DraftExpense, 'key'>>) {
    expenses = expenses.map((expense, currentIndex) =>
      currentIndex === index ? { ...expense, ...patch } : expense
    );
    validation = {};
  }

  function removeExpense(index: number) {
    expenses = expenses.filter((_, currentIndex) => currentIndex !== index);
    validation = {};
  }

  async function loadExpenseTypes() {
    loadingExpenseTypes = true;
    expenseTypesError = null;

    try {
      expenseTypes = await purchaseOrdersApi.listExpenseTypes();
    } catch (cause: unknown) {
      expenseTypes = [];
      expenseTypesError = errorMessage(cause, 'No se pudieron cargar los tipos de gasto.');
    } finally {
      loadingExpenseTypes = false;
    }
  }

  async function loadWarehouses(selectedBranchId: string, preserveWarehouseId = true) {
    const generation = ++warehouseGeneration;
    loadingWarehouses = true;
    warehouseError = null;

    try {
      const response = await getWarehouses({
        ...(selectedBranchId ? { branchId: selectedBranchId } : {}),
        page: 1,
        size: 100,
        status: 'active'
      });

      if (generation !== warehouseGeneration) return;

      warehouses = selectedBranchId
        ? response.items.filter((warehouse) => warehouse.branchId === selectedBranchId)
        : response.items.filter(
            (warehouse) => warehouse.isCentral && warehouse.branchId === null
          );
      if (!preserveWarehouseId || !warehouses.some((warehouse) => warehouse.id === warehouseId)) {
        warehouseId = warehouses[0]?.id ?? '';
      }
    } catch (cause: unknown) {
      if (generation !== warehouseGeneration) return;
      warehouses = [];
      warehouseId = '';
      warehouseError = errorMessage(cause, 'No se pudieron cargar los almacenes de la sucursal.');
    } finally {
      if (generation === warehouseGeneration) loadingWarehouses = false;
    }
  }

  async function loadData(currentOrderId: string, currentBranchId: string | null) {
    const generation = ++loadGeneration;
    loading = true;
    editable = true;
    error = null;
    validation = {};

    try {
      const item = await purchaseOrdersApi.get(currentOrderId, currentBranchId);
      if (generation !== loadGeneration) return;

      order = item;
      fromOrder(item);

      if (item.status !== 'draft') {
        editable = false;
        error = 'Solo las órdenes en borrador pueden editarse.';
        return;
      }

      const productIds = [...new Set(item.details.map((detail) => detail.product_id))];
      const [units, products] = await Promise.all([
        catalogApi.listUnits(false).catch(() => []),
        Promise.all(
          productIds.map((productId) => catalogApi.getProduct(productId).catch(() => null))
        )
      ]);

      if (generation !== loadGeneration) return;

      const nextUnitLabels = new Map<number, string>();
      for (const unit of units) {
        nextUnitLabels.set(unit.id_unit, unit.code ? `${unit.code} — ${unit.name}` : unit.name);
      }
      unitLabels = nextUnitLabels;

      const nextProductLabels = new Map<number, string>();
      for (const product of products) {
        if (product) {
          nextProductLabels.set(product.id_product, `${product.sku} — ${product.name}`);
        }
      }
      productLabels = nextProductLabels;

      await Promise.all([loadWarehouses(item.branch_id ?? ''), loadExpenseTypes()]);
    } catch (cause: unknown) {
      if (generation !== loadGeneration) return;
      order = null;
      lines = [];
      editable = false;
      error = errorMessage(cause, 'No se pudo cargar la orden de compra.');
    } finally {
      if (generation === loadGeneration) loading = false;
    }
  }

  async function handleBranchChange(event: Event) {
    branchId = (event.currentTarget as HTMLSelectElement).value;
    warehouseId = '';
    validation = {};
    await loadWarehouses(branchId, false);
  }

  function handleWarehouseChange(event: Event) {
    warehouseId = (event.currentTarget as HTMLSelectElement).value;
    branchId = warehouses.find((warehouse) => warehouse.id === warehouseId)?.branchId ?? '';
    validation = {};
  }

  function updateLine(index: number, patch: Partial<Pick<DraftLine, 'quantity' | 'included'>>) {
    lines = lines.map((line, currentIndex) =>
      currentIndex === index ? { ...line, ...patch } : line
    );
    validation = {};
  }

  function validate(): boolean {
    const next: Record<string, string> = {};

    if (!branchId && !warehouses.some((warehouse) => warehouse.id === warehouseId && warehouse.isCentral)) {
      next.branch = 'Selecciona una sucursal o una bodega madre activa.';
    }
    if (!warehouseId) next.warehouse = 'Selecciona un almacén.';

    const selectedLines = lines.filter((line) => line.included);
    if (selectedLines.length === 0) next.lines = 'Selecciona al menos una línea de la orden.';

    lines.forEach((line, index) => {
      if (!line.included) return;
      const quantity = Number(line.quantity);
      if (!Number.isFinite(quantity) || quantity <= 0) {
        next[`quantity-${index}`] = 'La cantidad debe ser mayor que cero.';
      }
    });

    expenses.forEach((expense, index) => {
      if (!expense.expenseTypeId) {
        next[`expenseType-${index}`] = 'Selecciona un tipo de gasto.';
      }

      const amount = Number(expense.amount);
      if (!Number.isFinite(amount) || amount <= 0) {
        next[`expenseAmount-${index}`] = 'El monto debe ser mayor que cero.';
      }
    });

    validation = next;
    return Object.keys(next).length === 0;
  }

  async function submit() {
    if (!canManage || !editable || saving || !order || !validate()) return;

    saving = true;
    error = null;

    try {
      const updated = await purchaseOrdersApi.update(order.id, {
        branch_id: branchId || null,
        warehouse_id: warehouseId,
        expected_date: expectedDate ? `${expectedDate}T12:00:00-06:00` : null,
        lines: lines
          .filter((line) => line.included)
          .map((line) => ({
            purchase_quotation_detail_id: line.quotationDetailId,
            quantity: Number(line.quantity),
            purchase_consolidation_award_id: line.awardId
          })),
        expenses: expenses.map((expense) => ({
          expense_type_id: expense.expenseTypeId,
          amount: Number(expense.amount),
          description: expense.description.trim() || null
        })),
        notes: notes.trim() || null
      });

      await goto(`/purchase-orders/${updated.id}`);
    } catch (cause: unknown) {
      error = errorMessage(cause, 'No se pudo actualizar la orden de compra.');
    } finally {
      saving = false;
    }
  }

  function retry() {
    void loadData(orderId, branch.id);
  }

  $effect(() => {
    const currentOrderId = orderId;
    const currentBranchId = branch.id;
    if (canManage && currentOrderId) {
      void loadData(currentOrderId, currentBranchId);
    } else {
      loading = false;
    }
  });
</script>

<section class="space-y-5">
  <div>
    <a
      href={orderId ? `/purchase-orders/${orderId}` : '/purchase-orders'}
      class="-my-1.5 inline-flex min-h-8 items-center text-sm font-medium text-primary hover:underline"
    >
      ← Volver a orden de compra
    </a>
  </div>

  {#if !canManage}
    <div
      class="rounded-xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger"
      role="alert"
    >
      No tienes permiso para gestionar órdenes de compra.
    </div>
  {:else if loading}
    <div class="space-y-4" aria-label="Cargando formulario de orden de compra">
      <div class="skeleton h-28 rounded-xl"></div>
      <div class="skeleton h-48 rounded-xl"></div>
      <div class="skeleton h-64 rounded-xl"></div>
    </div>
  {:else if !editable}
    <div
      class="rounded-xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger"
      role="alert"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{error ?? 'Esta orden no puede editarse.'}</span>
        {#if orderId}
          <Button size="sm" variant="secondary" onclick={retry}>Reintentar</Button>
        {/if}
      </div>
    </div>
  {:else if order}
    <header>
      <p class="text-sm font-medium text-primary">Orden de compra</p>
      <h1 class="text-2xl font-semibold tracking-tight text-foreground">Editar {order.code}</h1>
      <p class="mt-1 text-sm text-foreground-muted">
        Actualiza únicamente la información permitida mientras la orden siga en borrador.
      </p>
    </header>

    {#if error}
      <div
        class="rounded-xl border border-danger/30 bg-danger/10 px-4 py-3 text-sm text-danger"
        role="alert"
      >
        {error}
      </div>
    {/if}

    <form
      class="space-y-5"
      onsubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <Card class="p-5">
        <h2 class="mb-4 text-sm font-semibold text-foreground">Destino de la orden</h2>
        <div class="grid gap-4 md:grid-cols-2">
          <div>
            <label
              for="purchase-order-edit-branch"
              class="mb-1 block text-sm font-medium text-foreground"
            >
              Sucursal <span class="text-danger">*</span>
            </label>
            <select
              id="purchase-order-edit-branch"
              aria-label="Sucursal"
              value={branchId}
              onchange={(event) => void handleBranchChange(event)}
              class="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none"
            >
              <option value="">Empresa · bodega madre</option>
              {#each branch.branches.filter((item) => item.is_active) as item (item.id)}
                <option value={item.id}>{item.code ? `${item.code} — ` : ''}{item.name}</option>
              {/each}
            </select>
            {#if validation.branch}
              <p class="mt-1 text-xs text-danger">{validation.branch}</p>
            {/if}
          </div>

          <div>
            <label
              for="purchase-order-edit-warehouse"
              class="mb-1 block text-sm font-medium text-foreground"
            >
              Almacén <span class="text-danger">*</span>
            </label>
            <select
              id="purchase-order-edit-warehouse"
              aria-label="Almacén"
              value={warehouseId}
              onchange={handleWarehouseChange}
              disabled={loadingWarehouses || warehouses.length === 0}
              class="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
            >
              <option value="">Selecciona un almacén</option>
              {#each warehouses as warehouse (warehouse.id)}
                <option value={warehouse.id}>{warehouse.code} — {warehouse.name}</option>
              {/each}
            </select>
            {#if warehouseError}
              <p class="mt-1 text-xs text-danger">{warehouseError}</p>
            {:else if validation.warehouse}
              <p class="mt-1 text-xs text-danger">{validation.warehouse}</p>
            {/if}
          </div>

          <div>
            <label
              for="purchase-order-edit-expected-date"
              class="mb-1 block text-sm font-medium text-foreground"
            >
              Fecha esperada
            </label>
            <input
              id="purchase-order-edit-expected-date"
              aria-label="Fecha esperada"
              type="date"
              bind:value={expectedDate}
              class="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none"
            />
          </div>

          <div>
            <label
              for="purchase-order-edit-notes"
              class="mb-1 block text-sm font-medium text-foreground"
            >
              Notas
            </label>
            <textarea
              id="purchase-order-edit-notes"
              aria-label="Notas"
              bind:value={notes}
              maxlength="4000"
              rows="3"
              class="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground focus:border-primary focus:outline-none"
              placeholder="Observaciones opcionales"
            ></textarea>
          </div>
        </div>
      </Card>

      <Card class="overflow-hidden p-0">
        <div class="border-b border-border px-4 py-3">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="text-sm font-semibold text-foreground">Líneas de la orden</h2>
              <p class="mt-1 text-xs text-foreground-muted">
                Cada producto mantiene el precio y la cotización con los que se creó esta orden.
              </p>
              {#if hasAwardedLines}
                <p
                  class="mt-2 max-w-3xl rounded-md border border-warning/30 bg-warning/5 px-3 py-2 text-xs text-foreground-muted"
                >
                  Esta orden viene de adjudicaciones. Sus líneas y cantidades están protegidas; para
                  cambiar una adjudicación, cancela esta orden primero.
                </p>
              {/if}
            </div>
            <span class="text-sm text-foreground-muted">{selectedCount} seleccionadas</span>
          </div>
        </div>

        {#if lines.length === 0}
          <div class="m-4 rounded-lg border border-border bg-surface-muted p-4" role="status">
            <p class="font-medium text-foreground">Este borrador no tiene líneas de compra.</p>
            <p class="mt-1 text-sm text-foreground-muted">
              Revisa la orden. Si el borrador quedó incompleto, cancélalo desde su detalle y crea
              otra orden desde una cotización válida.
            </p>
            <a
              href={'/purchase-orders/' + order.id}
              class="mt-3 inline-flex min-h-10 items-center rounded-lg border border-border bg-surface px-3 py-2 text-sm font-medium text-foreground hover:bg-surface-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              Abrir detalle para revisar la orden
            </a>
          </div>
        {:else}
          <div class="space-y-3 p-4">
            {#each lines as line, index (line.key)}
              <article
                class="grid gap-4 rounded-lg border border-border bg-surface p-4 sm:grid-cols-[minmax(0,1fr)_minmax(15rem,20rem)] sm:items-center"
              >
                <div class="min-w-0">
                  <label class="flex min-h-10 items-center gap-3 font-medium text-foreground">
                    <input
                      type="checkbox"
                      aria-label={'Incluir ' + productLabel(line.productId)}
                      checked={line.included}
                      disabled={line.awardId !== null}
                      onchange={(event) =>
                        updateLine(index, {
                          included: (event.currentTarget as HTMLInputElement).checked
                        })}
                      class="h-4 w-4 shrink-0 rounded border-border"
                    />
                    <span>{productLabel(line.productId)}</span>
                  </label>
                  <p class="mt-1 pl-7 text-sm text-foreground-muted">{unitLabel(line.unitId)}</p>
                </div>
                <div class="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-3">
                  <div>
                    <label
                      for={'purchase-order-line-quantity-' + line.key}
                      class="mb-1 block text-xs font-medium text-foreground-muted"
                    >
                      Cantidad
                    </label>
                    <input
                      id={'purchase-order-line-quantity-' + line.key}
                      aria-label={'Cantidad de ' + productLabel(line.productId)}
                      aria-invalid={Boolean(validation['quantity-' + index])}
                      aria-describedby={validation['quantity-' + index]
                        ? 'purchase-order-line-quantity-error-' + line.key
                        : undefined}
                      type="number"
                      min="0.000001"
                      step="0.000001"
                      value={line.quantity}
                      disabled={!line.included || line.awardId !== null}
                      oninput={(event) =>
                        updateLine(index, {
                          quantity: (event.currentTarget as HTMLInputElement).value
                        })}
                      class="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
                    />
                    {#if validation['quantity-' + index]}
                      <p
                        id={'purchase-order-line-quantity-error-' + line.key}
                        class="mt-1 text-xs text-danger"
                        role="alert"
                      >
                        {validation['quantity-' + index]}
                      </p>
                    {/if}
                  </div>
                  <div class="pb-2 text-right">
                    <p class="text-xs text-foreground-muted">Precio unitario</p>
                    <p class="mt-1 whitespace-nowrap text-sm font-medium text-foreground">
                      {formatMoney(line.unitPrice, order.currency)}
                    </p>
                  </div>
                </div>
              </article>
            {/each}
          </div>
        {/if}

        {#if validation.lines}
          <p class="border-t border-border px-4 py-3 text-sm text-danger">{validation.lines}</p>
        {/if}
      </Card>

      <Card class="p-5">
        <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-sm font-semibold text-foreground">Gastos adicionales</h2>
            <p class="mt-1 text-xs text-foreground-muted">
              Edita los gastos asociados al borrador de la orden.
            </p>
          </div>
          <Button
            type="button"
            size="sm"
            variant="secondary"
            disabled={loadingExpenseTypes || expenseTypes.length === 0 || expenses.length >= 50}
            onclick={addExpense}
          >
            Agregar gasto
          </Button>
        </div>

        {#if expenseTypesError}
          <p class="text-sm text-danger" role="alert">{expenseTypesError}</p>
        {:else if loadingExpenseTypes}
          <p class="text-sm text-foreground-muted">Cargando tipos de gasto…</p>
        {:else if expenseTypes.length === 0}
          <p class="text-sm text-foreground-muted">No hay tipos de gasto activos disponibles.</p>
        {/if}

        {#if expenses.length > 0}
          <div class="space-y-4">
            {#each expenses as expense, index (expense.key)}
              <div
                class="grid gap-3 rounded-lg border border-border p-4 md:grid-cols-[1fr_180px_1fr_auto]"
              >
                <div>
                  <label
                    for={`purchase-order-edit-expense-type-${index}`}
                    class="mb-1 block text-xs font-medium text-foreground"
                  >
                    Tipo de gasto
                  </label>
                  <select
                    id={`purchase-order-edit-expense-type-${index}`}
                    aria-label={`Tipo de gasto ${index + 1}`}
                    value={expense.expenseTypeId}
                    onchange={(event) =>
                      updateExpense(index, {
                        expenseTypeId: (event.currentTarget as HTMLSelectElement).value
                      })}
                    class="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none"
                  >
                    {#each expenseTypes as expenseType (expenseType.id)}
                      <option value={expenseType.id}>{expenseType.name}</option>
                    {/each}
                  </select>
                  {#if validation[`expenseType-${index}`]}
                    <p class="mt-1 text-xs text-danger">{validation[`expenseType-${index}`]}</p>
                  {/if}
                </div>

                <div>
                  <label
                    for={`purchase-order-edit-expense-amount-${index}`}
                    class="mb-1 block text-xs font-medium text-foreground"
                  >
                    Monto
                  </label>
                  <input
                    id={`purchase-order-edit-expense-amount-${index}`}
                    aria-label={`Monto gasto ${index + 1}`}
                    type="number"
                    min="0.000001"
                    step="0.000001"
                    value={expense.amount}
                    oninput={(event) =>
                      updateExpense(index, {
                        amount: (event.currentTarget as HTMLInputElement).value
                      })}
                    class="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none"
                  />
                  {#if validation[`expenseAmount-${index}`]}
                    <p class="mt-1 text-xs text-danger">{validation[`expenseAmount-${index}`]}</p>
                  {/if}
                </div>

                <div>
                  <label
                    for={`purchase-order-edit-expense-description-${index}`}
                    class="mb-1 block text-xs font-medium text-foreground"
                  >
                    Descripción
                  </label>
                  <input
                    id={`purchase-order-edit-expense-description-${index}`}
                    aria-label={`Descripción gasto ${index + 1}`}
                    maxlength="1000"
                    value={expense.description}
                    oninput={(event) =>
                      updateExpense(index, {
                        description: (event.currentTarget as HTMLInputElement).value
                      })}
                    class="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-primary focus:outline-none"
                    placeholder="Opcional"
                  />
                </div>

                <div class="flex items-end">
                  <Button
                    type="button"
                    size="sm"
                    variant="danger"
                    onclick={() => removeExpense(index)}
                  >
                    Eliminar gasto {index + 1}
                  </Button>
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </Card>

      <div class="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <a
          href={`/purchase-orders/${order.id}`}
          class="inline-flex h-10 items-center justify-center rounded-lg border border-border bg-surface px-4 text-sm font-medium text-foreground hover:bg-surface-muted"
        >
          Cancelar
        </a>
        <Button type="submit" disabled={saving || loadingWarehouses || lines.length === 0}>
          {saving ? 'Guardando…' : 'Guardar cambios'}
        </Button>
      </div>
    </form>
  {/if}
</section>
