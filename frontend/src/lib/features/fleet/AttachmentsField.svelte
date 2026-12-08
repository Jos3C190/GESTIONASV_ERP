<script lang="ts">
  import { HttpError } from '#lib/api/client.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { isSupportedDocumentFile } from '../documents/document-upload';
  import { fleetApi } from './api';
  import {
    INCIDENT_MAX_DOCUMENTS,
    fileTitle,
    incidentOptions,
    incidentUploadCategory,
    uploadVehicleDocument,
    type ReceiptCandidate
  } from './receipts';

  let {
    id,
    vehicleId,
    kind,
    label = 'Fotos o documentos (opcional)',
    known = [],
    value = $bindable([])
  }: {
    id: string;
    vehicleId: string;
    /** Tipo de incidente: decide la categoría con la que se guardan los archivos nuevos. */
    kind: string;
    label?: string;
    /** Adjuntos que ya se conocen (título incluido) aunque la lista del vehículo no cargue. */
    known?: { id: string; title: string }[];
    value?: string[];
  } = $props();

  let all = $state<ReceiptCandidate[]>([]);
  let status = $state<'loading' | 'ready' | 'failed'>('loading');
  let progress = $state<{ done: number; total: number; name: string } | null>(null);
  let errors = $state<string[]>([]);
  let fileInput = $state<HTMLInputElement | null>(null);
  const canRead = $derived(permissions.hasPermission('fleet_documents:read'));
  const canUpload = $derived(permissions.hasPermission('fleet_documents:upload'));
  const titles = $derived(
    new Map([...known, ...all].map((document) => [document.id, document.title] as const))
  );
  const remaining = $derived(INCIDENT_MAX_DOCUMENTS - value.length);
  const available = $derived(incidentOptions(all, value));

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

  async function upload(files: File[]) {
    errors = [];
    const accepted = files.slice(0, Math.max(remaining, 0));
    if (files.length > accepted.length) {
      errors.push(`Un incidente lleva hasta ${INCIDENT_MAX_DOCUMENTS} archivos.`);
    }
    const category = incidentUploadCategory(kind);
    for (const [index, file] of accepted.entries()) {
      if (!isSupportedDocumentFile(file)) {
        errors.push(`«${file.name}»: sube una foto o un PDF de hasta 50 MB.`);
        continue;
      }
      progress = { done: index, total: accepted.length, name: file.name };
      try {
        const record = await uploadVehicleDocument(
          vehicleId,
          file,
          category,
          fileTitle(file.name, 'Foto del incidente')
        );
        all = [record, ...all.filter((item) => item.id !== record.id)];
        value = [...value, record.id];
      } catch (err) {
        errors.push(
          `«${file.name}»: ${err instanceof HttpError ? err.message : 'no se pudo subir.'}`
        );
      }
    }
    progress = null;
    errors = [...errors];
  }

  function picked(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const files = Array.from(input.files ?? []);
    input.value = '';
    if (files.length) void upload(files);
  }

  function chooseExisting(event: Event) {
    const select = event.currentTarget as HTMLSelectElement;
    const chosen = select.value;
    select.value = '';
    if (chosen && !value.includes(chosen) && remaining > 0) value = [...value, chosen];
  }

  function remove(documentId: string) {
    value = value.filter((item) => item !== documentId);
  }
</script>

{#if canRead || canUpload}
  <div class="field" role="group" aria-labelledby={`${id}-label`}>
    <span id={`${id}-label`}>{label}</span>
    {#if value.length}
      <ul class="chosen">
        {#each value as documentId, index (documentId)}
          <li>
            <span class="name">{titles.get(documentId) ?? `Adjunto ${index + 1}`}</span>
            <button
              type="button"
              class="remove"
              disabled={progress !== null}
              aria-label={`Quitar ${titles.get(documentId) ?? `adjunto ${index + 1}`}`}
              onclick={() => remove(documentId)}>Quitar</button
            >
          </li>
        {/each}
      </ul>
    {:else}
      <small>
        Agrega fotos del daño, el parte policial o el reclamo al seguro. Quedan guardados en los
        documentos del vehículo.
      </small>
    {/if}

    {#if canUpload && remaining > 0}
      <input
        bind:this={fileInput}
        id={`${id}-files`}
        class="sr-only"
        type="file"
        accept="image/*,.pdf"
        multiple
        tabindex="-1"
        aria-hidden="true"
        onchange={picked}
      />
      <button
        type="button"
        class="upload"
        disabled={progress !== null}
        onclick={() => fileInput?.click()}
      >
        {progress ? 'Subiendo…' : value.length ? 'Agregar más archivos' : 'Agregar fotos o PDF'}
      </button>
    {/if}
    {#if progress}
      <small role="status">
        Subiendo {progress.done + 1} de {progress.total}: «{progress.name}»…
      </small>
    {/if}

    {#if canRead && status === 'ready' && available.length && remaining > 0}
      <label class="existing" for={`${id}-existing`}>
        <small>O elige uno que ya está en los documentos del vehículo</small>
        <select id={`${id}-existing`} disabled={progress !== null} onchange={chooseExisting}>
          <option value="">Elegir documento…</option>
          {#each available as document (document.id)}
            <option value={document.id}>{document.title}</option>
          {/each}
        </select>
      </label>
    {/if}
    {#if status === 'failed'}
      <small class="failed" role="alert">No se pudieron cargar los documentos del vehículo.</small>
    {/if}
    {#each errors as problem (problem)}
      <small class="failed" role="alert">{problem}</small>
    {/each}
  </div>
{/if}

<style>
  .field {
    display: grid;
    align-content: start;
    gap: 8px;
    font-size: 14px;
    font-weight: 500;
  }
  .chosen {
    display: grid;
    gap: 6px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .chosen li {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    min-height: 44px;
    padding: 0 4px 0 12px;
    border: 1px solid rgb(var(--border));
    border-radius: 8px;
    background: rgb(var(--surface-muted));
    font-weight: 400;
  }
  .name {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .remove {
    flex: none;
    min-height: 40px;
    padding: 0 10px;
    color: rgb(var(--foreground-muted));
    font-size: 13px;
    text-decoration: underline;
    text-underline-offset: 2px;
  }
  .remove:hover:not(:disabled) {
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
  .existing {
    display: grid;
    gap: 4px;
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
    select,
    .upload {
      min-height: 38px;
      font-size: 13px;
    }
    .chosen li {
      min-height: 38px;
    }
  }
</style>
