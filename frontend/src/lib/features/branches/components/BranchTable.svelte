<script lang="ts">
  /**
   * BranchTable — tabla de sucursales estilo Geist con selección de filas,
   * acento visual y menú Kebab (3 puntos) reutilizable. La columna «Ventas mes» solo existe
   * cuando la página entrega `sales` (usuarios con `sales_analytics:read`).
   */

  import Avatar from '#lib/components/ui/Avatar.svelte';
  import Badge from '#lib/components/ui/Badge.svelte';
  import KebabMenu, { type KebabItem } from '#lib/components/ui/KebabMenu.svelte';
  import { goto } from '$app/navigation';
  import { STATUS_MAP, type Branch } from '#lib/features/branches/types.ts';
  import type { BranchMonthSales } from '#lib/features/branches/sales.ts';
  import { formatMoney } from '#lib/features/sales/quotation-labels.ts';

  interface Props {
    branches: Branch[];
    selectedId: string | null;
    onSelect: (id: string) => void;
    onEdit?: (branch: Branch) => void;
    onToggleStatus?: (branch: Branch) => void;
    onDelete?: (branch: Branch) => void;
    /** Ventas del mes por sucursal; `undefined` oculta la columna (sin permiso). */
    sales?: Map<string, BranchMonthSales> | null;
    salesLoading?: boolean;
  }

  let {
    branches,
    selectedId,
    onSelect,
    onEdit,
    onToggleStatus,
    onDelete,
    sales,
    salesLoading = false
  }: Props = $props();

  let showSales = $derived(sales !== undefined);

  function handleDetail(branchId: string) {
    goto(`/branches/${branchId}`);
  }

  function handleEdit(branch: Branch) {
    if (onEdit) onEdit(branch);
  }

  function branchMenuItems(branch: Branch): KebabItem[] {
    return [
      {
        id: 'detail',
        label: 'Ver detalle',
        icon: 'detail',
        onClick: () => handleDetail(branch.id)
      },
      ...(onEdit
        ? [
            {
              id: 'edit',
              label: 'Editar',
              icon: 'edit' as const,
              onClick: () => handleEdit(branch)
            }
          ]
        : []),
      ...(onToggleStatus
        ? [
            {
              id: 'status',
              label: branch.status === 'inactive' ? 'Activar' : 'Desactivar',
              icon: 'power' as const,
              variant: branch.status === 'inactive' ? ('default' as const) : ('danger' as const),
              onClick: () => onToggleStatus(branch)
            }
          ]
        : []),
      ...(onDelete
        ? [
            {
              id: 'delete',
              label: 'Eliminar',
              icon: 'delete' as const,
              variant: 'danger' as const,
              onClick: () => onDelete(branch)
            }
          ]
        : [])
    ];
  }
</script>

<div class="branch-table-shell relative flex h-full flex-1 flex-col overflow-hidden">
  {#if branches.length === 0}
    <div class="flex min-h-52 flex-1 flex-col items-center justify-center gap-2 px-6 text-center">
      <div
        class="flex h-10 w-10 items-center justify-center rounded-xl bg-surface-muted text-foreground-subtle"
      >
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          aria-hidden="true"
        >
          <path d="M3 21h18M5 21V7l7-4 7 4v14M9 9h1M14 9h1M9 13h1M14 13h1M9 17h6" />
        </svg>
      </div>
      <p class="text-sm font-semibold text-foreground">No hay sucursales para mostrar</p>
      <p class="max-w-xs text-xs text-foreground-subtle">
        Ajusta la búsqueda o los filtros para consultar otros resultados.
      </p>
    </div>
  {:else}
    <div class="desktop-table custom-scrollbar h-full flex-1 overflow-y-auto overflow-x-hidden">
      <table class="w-full table-fixed border-collapse text-sm">
        <colgroup>
          <col class="col-branch" />
          <col class="col-city" />
          <col class="col-manager" />
          <col class="col-status" />
          <col class="col-employees" />
          <col class="col-warehouses" />
          {#if showSales}<col class="col-sales" />{/if}
          <col class="col-actions" />
        </colgroup>
        <thead class="sticky top-0 z-10 bg-surface-elevated shadow-xs">
          <tr class="border-b border-border bg-surface-muted/50">
            <th
              class="px-3 py-2.5 text-left text-[10px] font-bold uppercase tracking-wider text-foreground-subtle"
              >Sucursal</th
            >
            <th
              class="col-city px-3 py-2.5 text-left text-[10px] font-bold uppercase tracking-wider text-foreground-subtle"
              >Ciudad</th
            >
            <th
              class="px-3 py-2.5 text-left text-[10px] font-bold uppercase tracking-wider text-foreground-subtle"
              >Encargado</th
            >
            <th
              class="px-3 py-2.5 text-left text-[10px] font-bold uppercase tracking-wider text-foreground-subtle"
              >Estado</th
            >
            <th
              class="col-employees px-3 py-2.5 text-right text-[10px] font-bold uppercase tracking-wider text-foreground-subtle"
              >Empl.</th
            >
            <th
              class="col-warehouses px-3 py-2.5 text-right text-[10px] font-bold uppercase tracking-wider text-foreground-subtle"
              >Almacenes</th
            >
            {#if showSales}
              <th
                class="col-sales px-3 py-2.5 text-right text-[10px] font-bold uppercase tracking-wider text-foreground-subtle"
                title="Venta neta sin IVA de facturas y créditos fiscales del mes">Ventas mes</th
              >
            {/if}
            <th class="w-11 px-2 py-2.5"><span class="sr-only">Acciones</span></th>
          </tr>
        </thead>
        <tbody>
          {#each branches as branch (branch.id)}
            {@const isSelected = selectedId === branch.id}

            <tr
              class="group relative h-[62px] cursor-pointer border-b border-l-[3px] border-border/50 transition-colors duration-150 {isSelected
                ? 'border-l-primary bg-primary/10'
                : 'border-l-transparent hover:bg-surface-hover/70'}"
              onclick={() => onSelect(branch.id)}
            >
              <!-- Sucursal (Nombre + Código) -->
              <td class="min-w-0 px-3 py-2.5">
                <div class="flex min-w-0 items-center gap-2.5">
                  <div
                    class="flex h-8 w-8 flex-none items-center justify-center rounded-lg transition-colors {isSelected
                      ? 'bg-primary text-surface'
                      : 'bg-surface-muted text-foreground-subtle group-hover:text-foreground'}"
                  >
                    <svg
                      width="15"
                      height="15"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" /><circle
                        cx="12"
                        cy="10"
                        r="3"
                      />
                    </svg>
                  </div>
                  <div class="min-w-0 flex-1">
                    <p
                      class="truncate text-[13px] font-bold leading-tight text-foreground"
                      title={branch.name}
                    >
                      {branch.name}
                    </p>
                    <div class="mt-1 flex min-w-0 items-center gap-1.5">
                      {#if branch.isHeadquarters}<Badge variant="primary">Matriz</Badge>{/if}
                      <span
                        class="truncate font-mono text-[10px] font-medium leading-tight text-foreground-subtle"
                        >{branch.code}</span
                      >
                      <span class="inline-city text-foreground-subtle" aria-hidden="true">·</span>
                      <span
                        class="inline-city truncate text-[10.5px] text-foreground-muted"
                        title={branch.city}>{branch.city}</span
                      >
                    </div>
                  </div>
                </div>
              </td>

              <!-- Ciudad -->
              <td class="col-city min-w-0 px-3 py-2.5 text-[12px] text-foreground-muted">
                {#if branch.isHeadquarters}
                  <span class="block truncate" title="Matriz administrativa sin ubicación física">Sede administrativa</span>
                {:else}
                  <span class="block truncate" title={branch.city}>{branch.city}</span>
                {/if}
              </td>

              <!-- Encargado -->
              <td class="min-w-0 px-3 py-2.5">
                <div class="flex min-w-0 items-center gap-2">
                  <Avatar initials={branch.managerInitials} size={24} />
                  <span
                    class="block min-w-0 truncate text-[12px] font-medium text-foreground"
                    title={branch.manager}>{branch.manager}</span
                  >
                </div>
              </td>

              <!-- Estado Badge -->
              <td class="px-3 py-2.5">
                <Badge variant={STATUS_MAP[branch.status]?.variant || 'neutral'}>
                  {STATUS_MAP[branch.status]?.label || branch.status}
                </Badge>
              </td>

              <!-- Empleados -->
              <td
                class="col-employees px-3 py-2.5 text-right font-mono text-[12px] font-bold tabular-nums text-foreground"
              >
                {#if branch.isHeadquarters}
                  <span class="font-sans text-[11px]" title="No aplica a una matriz administrativa">No aplica</span>
                {:else}
                  {branch.employees}
                {/if}
              </td>

              <!-- Almacenes -->
              <td
                class="col-warehouses px-3 py-2.5 text-right font-mono text-[12px] font-bold tabular-nums text-foreground-muted"
              >
                {branch.warehouses}
              </td>

              <!-- Ventas del mes (solo con permiso de análisis comercial) -->
              {#if showSales}
                <td class="col-sales px-3 py-2.5 text-right">
                  {#if branch.isHeadquarters}
                    <span class="text-[11px] text-foreground-subtle" title="No aplica a una matriz administrativa">No aplica</span>
                  {:else if salesLoading}
                    <span class="ml-auto block h-3 w-16 rounded skeleton" aria-hidden="true"></span>
                  {:else if sales}
                    <span class="font-mono text-[12px] font-bold tabular-nums text-foreground">
                      {formatMoney(sales.get(branch.id)?.netSales ?? 0)}
                    </span>
                  {:else}
                    <span class="font-mono text-[12px] text-foreground-subtle" title="No se pudieron cargar las ventas">—</span>
                  {/if}
                </td>
              {/if}

              <!-- Acciones (Menú Kebab 3 puntos reutilizable) -->
              <td class="px-2 py-2.5 text-center">
                <KebabMenu
                  items={branchMenuItems(branch)}
                  ariaLabel={`Acciones de ${branch.name}`}
                />
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>

    <div class="mobile-list custom-scrollbar h-full flex-1 overflow-y-auto p-2">
      <div class="space-y-2">
        {#each branches as branch (branch.id)}
          {@const isSelected = selectedId === branch.id}
          <div
            class="relative overflow-hidden rounded-xl border transition-colors {isSelected
              ? 'border-primary/40 bg-primary/10'
              : 'border-border bg-surface hover:bg-surface-hover'}"
          >
            <button
              type="button"
              class="w-full p-3 pr-12 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
              onclick={() => onSelect(branch.id)}
              aria-pressed={isSelected}
            >
              <div class="flex min-w-0 items-start gap-2.5">
                <div
                  class="mt-0.5 flex h-8 w-8 flex-none items-center justify-center rounded-lg {isSelected
                    ? 'bg-primary text-surface'
                    : 'bg-surface-muted text-foreground-subtle'}"
                >
                  <svg
                    width="15"
                    height="15"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    aria-hidden="true"
                  >
                    <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" /><circle
                      cx="12"
                      cy="10"
                      r="3"
                    />
                  </svg>
                </div>
                <div class="min-w-0 flex-1">
                  <p class="truncate text-[13px] font-semibold text-foreground" title={branch.name}>
                    {branch.name}
                  </p>
                  <p class="mt-0.5 truncate text-[11px] text-foreground-muted" title={branch.isHeadquarters ? 'Matriz administrativa sin ubicación física' : branch.city}>
                    {#if branch.isHeadquarters}<Badge variant="primary">Matriz</Badge>{/if}
                    <span class="font-mono text-[10px] text-foreground-subtle">{branch.code}</span>
                    <span aria-hidden="true"> · </span>{branch.isHeadquarters ? 'Sede administrativa · sin ubicación física' : branch.city}
                  </p>
                </div>
              </div>

              <div
                class="mt-3 flex items-center justify-between gap-3 border-t border-border/60 pt-2.5"
              >
                <div class="flex min-w-0 items-center gap-2">
                  <Avatar initials={branch.managerInitials} size={22} />
                  <span
                    class="truncate text-[11.5px] font-medium text-foreground"
                    title={branch.manager}>{branch.manager}</span
                  >
                </div>
                <div
                  class="flex flex-none items-center gap-2.5 text-[10.5px] text-foreground-muted"
                >
                  <Badge variant={STATUS_MAP[branch.status]?.variant || 'neutral'}>
                    {STATUS_MAP[branch.status]?.label || branch.status}
                  </Badge>
                  {#if !branch.isHeadquarters}
                    <span title={`${branch.employees} empleados`}>{branch.employees} empl.</span>
                  {/if}
                  <span title={`${branch.warehouses} almacenes`}>{branch.warehouses} alm.</span>
                  {#if showSales && sales && !branch.isHeadquarters}
                    <span class="font-mono font-semibold text-foreground" title="Ventas del mes sin IVA"
                      >{formatMoney(sales.get(branch.id)?.netSales ?? 0)}</span
                    >
                  {/if}
                </div>
              </div>
            </button>
            <div class="absolute right-2.5 top-2.5">
              <KebabMenu items={branchMenuItems(branch)} ariaLabel={`Acciones de ${branch.name}`} />
            </div>
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>

<style>
  .branch-table-shell {
    container-name: branch-table;
    container-type: inline-size;
  }

  .col-branch {
    width: 25%;
  }

  .col-city {
    width: 13%;
  }

  .col-manager {
    width: 21%;
  }

  .col-status {
    width: 11%;
  }

  .col-employees {
    width: 7%;
  }

  .col-warehouses {
    width: 9%;
  }

  .col-sales {
    width: 10%;
  }

  .col-actions {
    width: 4%;
  }

  .inline-city,
  .mobile-list {
    display: none;
  }

  @container branch-table (max-width: 1050px) {
    .col-sales {
      display: none;
    }

    .col-branch {
      width: 32%;
    }

    .col-city {
      width: 14%;
    }

    .col-manager {
      width: 24%;
    }

    .col-status {
      width: 12%;
    }

    .col-employees {
      width: 8%;
    }

    .col-warehouses {
      width: 6%;
    }
  }

  @container branch-table (max-width: 880px) {
    .col-city {
      display: none;
    }

    .inline-city {
      display: inline;
    }

    .col-branch {
      width: 38%;
    }

    .col-manager {
      width: 28%;
    }

    .col-status {
      width: 14%;
    }

    .col-employees {
      width: 9%;
    }

    .col-warehouses {
      width: 7%;
    }
  }

  @container branch-table (max-width: 720px) {
    .col-warehouses {
      display: none;
    }

    .col-branch {
      width: 43%;
    }

    .col-manager {
      width: 31%;
    }

    .col-status {
      width: 13%;
    }
  }

  @container branch-table (max-width: 620px) {
    .desktop-table {
      display: none;
    }

    .mobile-list {
      display: block;
    }
  }
</style>
