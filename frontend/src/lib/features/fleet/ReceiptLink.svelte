<script lang="ts">
  import { HttpError } from '#lib/api/client.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import { fleetApi } from './api';

  let {
    vehicleId,
    documentId,
    label = 'Ver comprobante',
    chip = false
  }: { vehicleId: string; documentId: string; label?: string; chip?: boolean } = $props();

  let error = $state<string | null>(null);

  async function view() {
    error = null;
    // Se abre antes de esperar la URL: después de un await el navegador lo bloquearía.
    const tab = window.open('', '_blank');
    try {
      const { url } = await fleetApi.documents(vehicleId).previewUrl(documentId);
      if (tab) tab.location.href = url;
      else window.location.href = url;
    } catch (err) {
      tab?.close();
      error = err instanceof HttpError ? err.message : 'No se pudo abrir el comprobante.';
    }
  }
</script>

{#if permissions.hasPermission('fleet_documents:read')}
  <button
    type="button"
    class:chip
    title={chip ? 'Abrir en una pestaña nueva' : undefined}
    onclick={view}>{label}</button
  >
  {#if error}<small role="alert">{error}</small>{/if}
{/if}

<style>
  button {
    min-height: 44px;
    color: rgb(var(--primary));
    font-size: 12px;
    font-weight: 500;
    text-decoration: underline;
    text-underline-offset: 2px;
  }
  .chip {
    max-width: 100%;
    min-height: 36px;
    padding: 0 12px;
    overflow: hidden;
    border: 1px solid rgb(var(--border));
    border-radius: 999px;
    background: rgb(var(--surface-muted));
    color: rgb(var(--foreground));
    text-decoration: none;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .chip:hover,
  .chip:focus-visible {
    border-color: rgb(var(--primary));
    color: rgb(var(--primary));
  }
  small {
    display: block;
    color: rgb(var(--danger));
    font-size: 12px;
  }
</style>
