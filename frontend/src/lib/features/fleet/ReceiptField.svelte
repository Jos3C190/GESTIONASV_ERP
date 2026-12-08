<script lang="ts">
  import { api, HttpError } from '#lib/api/client.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { documentContentType, isSupportedDocumentFile } from '../documents/document-upload';
  import { fleetApi } from './api';
  import {
    RECEIPT_CATEGORY_LABEL,
    UPLOAD_CATEGORY,
    receiptOptions,
    receiptTitle,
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
    /**
     * Con el tipo de gasto, solo se ofrecen los documentos que sirven de comprobante y se puede
     * subir uno nuevo ahí mismo, que queda ligado.
     */
    kind?: ReceiptKind;
    label?: string;
    noun?: string;
    value?: string;
  } = $props();

  let all = $state<ReceiptCandidate[]>([]);
  const documents = $derived(kind ? receiptOptions(all, kind, value) : all);
  let status = $state<'loading' | 'ready' | 'failed'>('loading');
  let uploading = $state<string | null>(null);
  let uploadError = $state<string | null>(null);
  let fileInput = $state<HTMLInputElement | null>(null);
  const canRead = $derived(permissions.hasPermission('fleet_documents:read'));
  const canUpload = $derived(!!kind && permissions.hasPermission('fleet_documents:upload'));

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

  async function sha256(file: File): Promise<string> {
    const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
    return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join(
      ''
    );
  }

  async function upload(file: File) {
    if (!kind) return;
    uploadError = null;
    if (!isSupportedDocumentFile(file)) {
      uploadError = 'Sube una foto o un PDF de hasta 50 MB.';
      return;
    }
    uploading = file.name;
    try {
      const owner = fleetApi.documents(vehicleId);
      const code = UPLOAD_CATEGORY[kind];
      const category = (await owner.categories()).find((item) => item.code === code);
      if (!category) throw new Error(`Falta la categoría ${code}`);
      const ticket = await owner.initiate({
        file_name: file.name,
        content_type: documentContentType(file),
        size_bytes: file.size,
        checksum_sha256: await sha256(file),
        category_id: category.id,
        title: receiptTitle(file.name, kind),
        confidentiality: 'internal'
      });
      await api.documents.uploadDirect(ticket, file);
      const record = await owner.complete(ticket.document_id);
      all = [record, ...all.filter((item) => item.id !== record.id)];
      status = 'ready';
      value = record.id;
    } catch (err) {
      uploadError =
        err instanceof HttpError
          ? err.message
          : 'No se pudo subir el comprobante. Puedes registrar sin adjuntarlo.';
    } finally {
      uploading = null;
    }
  }

  function picked(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) void upload(file);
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
        {#if canUpload}
          Toma una foto del comprobante o elige un PDF: queda guardado en los documentos del
          vehículo y ligado a este gasto.
        {:else if kind}
          Este vehículo no tiene comprobantes para ligar. Para adjuntarlo, súbelo primero en la
          pestaña Documentos con la categoría «{RECEIPT_CATEGORY_LABEL[kind]}».
        {:else}
          Este vehículo no tiene documentos. Para ligarlo, súbelo primero en la pestaña Documentos.
        {/if}
      </small>
    {:else}
      <label for={id}>{label}</label>
      <select {id} bind:value disabled={status === 'loading' || uploading !== null}>
        <option value="">Sin {noun}</option>
        {#each documents as document (document.id)}
          <option value={document.id}>{document.title}</option>
        {/each}
      </select>
    {/if}
    {#if canUpload && status !== 'failed'}
      <input
        bind:this={fileInput}
        class="sr-only"
        type="file"
        accept="image/*,.pdf"
        tabindex="-1"
        aria-hidden="true"
        onchange={picked}
      />
      <button
        type="button"
        class="upload"
        disabled={uploading !== null || status === 'loading'}
        onclick={() => fileInput?.click()}
      >
        {uploading
          ? 'Subiendo comprobante…'
          : value
            ? 'Subir otro comprobante'
            : 'Subir foto o PDF'}
      </button>
      {#if uploading}
        <small role="status">Subiendo «{uploading}» y revisándolo…</small>
      {/if}
      {#if uploadError}
        <small class="failed" role="alert">{uploadError}</small>
      {/if}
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
  .upload {
    justify-self: start;
    min-height: 44px;
    padding: 0 14px;
    border: 1px dashed rgb(var(--control-border));
    border-radius: 8px;
    background: rgb(var(--surface));
    color: rgb(var(--foreground));
    font-size: 14px;
    font-weight: 500;
  }
  .upload:hover:not(:disabled) {
    background: rgb(var(--surface-hover));
  }
  .upload:disabled {
    cursor: progress;
    opacity: 0.7;
  }
  @media (min-width: 768px) {
    select,
    .upload {
      min-height: 38px;
      font-size: 13px;
    }
  }
</style>
