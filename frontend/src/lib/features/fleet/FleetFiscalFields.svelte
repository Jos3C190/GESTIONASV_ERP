<script lang="ts">
  import { untrack } from 'svelte';
  import { fleetApi, type FleetSupplier } from './api';
  import { formatMoney } from './catalog';
  import {
    draftProblem,
    fuelContributions,
    splitTotal,
    supplierIdentity,
    type FiscalDraft
  } from './fiscal';

  // CCF del proveedor: con él, el gasto da crédito de IVA y entra al libro de compras.
  let {
    id,
    total,
    liters = null,
    supplierId = '',
    value = $bindable()
  }: {
    id: string;
    total: string | number;
    liters?: string | number | null;
    supplierId?: string;
    value: FiscalDraft;
  } = $props();

  let suppliers: FleetSupplier[] | null = null;
  const problem = $derived(draftProblem(value, total));
  const dte = $derived(value.document_class === '4');

  // Gravado e IVA salen del total menos lo no sujeto; se pueden ajustar a mano después.
  $effect(() => {
    if (!value.enabled) return;
    const split = splitTotal(total, value.exempt);
    untrack(() => {
      if (split) {
        value.taxed = split.taxed;
        value.vat = split.vat;
      }
    });
  });

  async function enable(checked: boolean) {
    value.enabled = checked;
    if (!checked) return;
    if (liters !== null && Number(value.exempt) === 0) value.exempt = fuelContributions(liters);
    if (!value.supplier_name && supplierId) {
      try {
        suppliers ??= await fleetApi.suppliers();
      } catch {
        suppliers = [];
      }
      const identity = supplierIdentity(suppliers.find((item) => String(item.id) === supplierId));
      if (identity && !value.supplier_name) Object.assign(value, identity);
    }
  }
</script>

<fieldset class="ccf">
  <label class="check">
    <input
      type="checkbox"
      checked={value.enabled}
      onchange={(event) => enable(event.currentTarget.checked)}
    />
    <span>El proveedor entregó crédito fiscal (CCF)</span>
  </label>
  <p class="hint">
    Solo el CCF da crédito de IVA y entra al libro de compras. Con factura de consumidor final,
    déjalo sin marcar: el gasto queda solo en los costos de la flota.
  </p>

  {#if value.enabled}
    <div class="grid">
      <label>
        <span>Documento</span>
        <select id={`${id}-class`} bind:value={value.document_class}>
          <option value="1">CCF de imprenta</option>
          <option value="4">CCF electrónico (DTE)</option>
        </select>
      </label>
      <label>
        <span>Fecha del CCF</span>
        <input id={`${id}-date`} type="date" bind:value={value.issued_on} />
      </label>
      <label class="wide">
        <span>{dte ? 'Código de generación' : 'Número del CCF'}</span>
        <input
          id={`${id}-number`}
          bind:value={value.number}
          maxlength="100"
          placeholder={dte ? 'XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX' : 'Ej. 4521'}
        />
      </label>
      {#if dte}
        <label>
          <span>Número de control</span>
          <input
            id={`${id}-control`}
            bind:value={value.control_number}
            maxlength="31"
            placeholder="DTE-03-…"
          />
        </label>
        <label>
          <span>Sello de recepción</span>
          <input id={`${id}-seal`} bind:value={value.seal} maxlength="100" />
        </label>
      {/if}
      <label class="wide">
        <span>Proveedor (como aparece en el CCF)</span>
        <input id={`${id}-supplier`} bind:value={value.supplier_name} maxlength="250" />
      </label>
      <label>
        <span>Identificación</span>
        <select id={`${id}-id-type`} bind:value={value.supplier_id_type}>
          <option value="nrc">NRC</option>
          <option value="nit">NIT</option>
          <option value="dui">DUI</option>
        </select>
      </label>
      <label>
        <span>Número</span>
        <input
          id={`${id}-id`}
          bind:value={value.supplier_id}
          maxlength="20"
          inputmode="numeric"
          placeholder="Sin guiones"
        />
      </label>
      <label>
        <span>{liters !== null ? 'No sujeto (FOVIAL y COTRANS)' : 'No sujeto o exento'}</span>
        <input id={`${id}-exempt`} type="number" min="0" step="0.01" bind:value={value.exempt} />
      </label>
      <label>
        <span>Gravado sin IVA</span>
        <input id={`${id}-taxed`} type="number" min="0" step="0.01" bind:value={value.taxed} />
      </label>
      <label>
        <span>IVA 13 %</span>
        <input id={`${id}-vat`} type="number" min="0" step="0.01" bind:value={value.vat} />
      </label>
    </div>
    {#if problem}
      <p class="warn" role="status">{problem}</p>
    {:else}
      <p class="hint">Crédito fiscal de este gasto: {formatMoney(value.vat)}.</p>
    {/if}
  {/if}
</fieldset>

<style>
  .ccf {
    display: grid;
    gap: 8px;
    margin: 0;
    padding: 12px;
    border: 1px solid rgb(var(--border));
    border-radius: 10px;
    min-width: 0;
  }
  .check {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 32px;
    font-size: 13px;
    font-weight: 500;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 12px;
  }
  .wide {
    grid-column: 1 / -1;
  }
  label:not(.check) {
    display: grid;
    gap: 6px;
    font-size: 12px;
    font-weight: 500;
    min-width: 0;
  }
  input:not([type='checkbox']),
  select {
    width: 100%;
    min-height: 44px;
    padding: 0 10px;
    border: 1px solid rgb(var(--border));
    border-radius: 8px;
    background: rgb(var(--surface));
    color: rgb(var(--foreground));
    font-size: 16px;
  }
  input[type='checkbox'] {
    width: 18px;
    height: 18px;
  }
  @media (min-width: 768px) {
    input:not([type='checkbox']),
    select {
      min-height: 38px;
      font-size: 13px;
    }
  }
  .hint {
    margin: 0;
    font-size: 12px;
    color: rgb(var(--foreground-muted));
  }
  .warn {
    margin: 0;
    font-size: 12px;
    color: rgb(var(--warning));
  }
  @media (max-width: 520px) {
    .grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
