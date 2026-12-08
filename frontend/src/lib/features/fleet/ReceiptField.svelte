<script lang="ts">
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { fleetApi } from './api';
  import {
    RECEIPT_CATEGORY_LABEL,
    receiptOptions,
    type ReceiptCandidate,
    type ReceiptKind
  } from './receipts';

  let {
    id,
    vehicleId,
    kind,
    label = kind ? 'Comprobante adjunto (opcional)' : 'Factura',
    noun = kind ? 'comprobante' : 'factura',
    value = $bindable('')
  }: {
    id: string;
    vehicleId: string;
    /** Con el tipo de gasto, solo se ofrecen los documentos que sirven de comprobante. */
    kind?: ReceiptKind;
    label?: string;
    noun?: string;
    value?: string;
  } = $props();

  let all = $state<ReceiptCandidate[]>([]);
  const documents = $derived(kind ? receiptOptions(all, kind, value) : all);
  let status = $state<'loading' | 'ready' | 'failed'>('loading');
  const canRead = $derived(permissions.hasPermission('fleet_documents:read'));

  $effect(() => {
    if (canRead) void load(vehicleId);
  });

  async function load(owner: string) {
    status = 'loading';
    try {
      all = (await fleetApi.documents(owner).list({ size: 100 })).items;
      status = 'ready';
    } catch {
      all = [];
      status = 'failed';
    }
  }
</script>

{#if canRead}
  <div class="field">
    {#if status === 'failed'}
      <span>{label}</span>
      <small class="failed" role="alert">
        No se pudieron cargar los documentos. Puedes registrar sin adjuntarlo.
      </small>
    {:else if status === 'ready' && documents.length === 0}
      <span>{label}</span>
      <small>
        {#if kind}
          Este vehículo no tiene comprobantes para ligar. Para adjuntarlo, súbelo primero en la
          pestaña Documentos con la categoría «{RECEIPT_CATEGORY_LABEL[kind]}».
        {:else}
          Este vehículo no tiene documentos. Para ligarlo, súbelo primero en la pestaña Documentos.
        {/if}
      </small>
    {:else}
      <label for={id}>{label}</label>
      <select {id} bind:value disabled={status === 'loading'}>
        <option value="">Sin {noun}</option>
        {#each documents as document (document.id)}
          <option value={document.id}>{document.title}</option>
        {/each}
      </select>
    {/if}
  </div>
{/if}

<style>
  .field {
    display: grid;
    align-content: start;
    gap: 6px;
    font-size: 14px;
    font-weight: 500;
  }
  select {
    width: 100%;
    min-height: 44px;
    padding: 0 12px;
    border: 1px solid rgb(var(--control-border));
    border-radius: 8px;
    background: rgb(var(--surface));
    color: rgb(var(--foreground));
    font-size: 16px;
    font-weight: 400;
  }
  small {
    color: rgb(var(--foreground-muted));
    font-size: 12px;
    font-weight: 400;
  }
  .failed {
    color: rgb(var(--danger));
  }
  @media (min-width: 768px) {
    select {
      min-height: 38px;
      font-size: 13px;
    }
  }
</style>
