<script lang="ts">
  /** Cliente para crédito fiscal: buscar por NIT, NRC o nombre, o registrarlo rápido en caja. */
  import Button from '#lib/components/ui/Button.svelte';
  import Modal from '#lib/components/ui/Modal.svelte';
  import { posSalesApi } from '#lib/api/pos.ts';
  import GeographyFields from '#lib/features/customers/components/GeographyFields.svelte';
  import type { GeographyInput } from '#lib/types/customer.ts';
  import type { Taxpayer } from '#lib/types/pos.ts';

  interface Props {
    open: boolean;
    onclose: () => void;
    onselect: (taxpayer: Taxpayer) => void;
  }

  let { open, onclose, onselect }: Props = $props();
  let search = $state('');
  let results = $state<Taxpayer[]>([]);
  let searching = $state(false);
  /** Último término buscado; distingue «sin resultados» de «todavía no buscas». */
  let searched = $state<string | null>(null);
  let mode = $state<'search' | 'create'>('search');
  let error = $state<string | null>(null);
  let saving = $state(false);
  let geography = $state<GeographyInput | null>(null);
  let activitySearch = $state('');
  let activities = $state<{ code: string; name: string }[]>([]);
  let form = $state({
    name: '',
    person_type: '2' as '1' | '2',
    taxpayer_category: 'other' as 'large' | 'medium' | 'other',
    nit: '',
    nrc: '',
    activity_code: '',
    address_line: '',
    email: '',
    phone: ''
  });

  const valid = $derived(
    form.name.trim().length >= 2 &&
      form.nit.replace(/\D/g, '').length >= 9 &&
      form.nrc.trim().length >= 2 &&
      form.activity_code !== '' &&
      geography !== null &&
      form.address_line.trim().length >= 5
  );

  $effect(() => {
    if (open) {
      mode = 'search';
      search = '';
      results = [];
      searched = null;
      error = null;
    }
  });

  async function find() {
    const term = search.trim();
    if (term.length < 2) return;
    searching = true;
    error = null;
    try {
      results = await posSalesApi.taxpayers(term);
      searched = term;
    } catch (err) {
      error = err instanceof Error ? err.message : 'No se pudo buscar.';
    } finally {
      searching = false;
    }
  }

  async function findActivities() {
    if (activitySearch.trim().length < 2) return;
    try {
      activities = await posSalesApi.activities(activitySearch.trim());
    } catch {
      activities = [];
    }
  }

  async function create() {
    if (!valid || !geography) return;
    saving = true;
    error = null;
    try {
      const created = await posSalesApi.createTaxpayer({
        name: form.name.trim(),
        commercial_name: null,
        person_type: form.person_type,
        taxpayer_category: form.taxpayer_category,
        nit: form.nit.trim(),
        nrc: form.nrc.trim(),
        activity_code: form.activity_code,
        department_id: geography.department_id,
        municipality_id: geography.municipality_id,
        district_id: geography.district_id,
        address_line: form.address_line.trim(),
        email: form.email.trim() || null,
        phone: form.phone.trim() || null
      });
      onselect(created);
    } catch (err) {
      error = err instanceof Error ? err.message : 'No se pudo registrar el contribuyente.';
    } finally {
      saving = false;
    }
  }
</script>

<Modal
  {open}
  title={mode === 'search' ? 'Crédito fiscal: elegir cliente' : 'Registrar contribuyente'}
  {onclose}
  size="lg"
  mobileFullScreen
>
  {#if mode === 'search'}
    <form
      class="flex gap-2"
      onsubmit={(event) => {
        event.preventDefault();
        void find();
      }}
    >
      <input
        class="h-10 flex-1 rounded-lg border border-border bg-surface px-3 text-sm"
        placeholder="NIT, NRC o nombre"
        bind:value={search}
      />
      <Button type="submit" variant="secondary" disabled={searching || search.trim().length < 2}
        >Buscar</Button
      >
    </form>
    {#if results.length}
      <ul class="mt-3 divide-y divide-border rounded-lg border border-border">
        {#each results as item (item.id)}
          <li>
            <button
              type="button"
              class="w-full px-3 py-2 text-left text-sm hover:bg-surface-hover"
              onclick={() => onselect(item)}
            >
              <span class="font-medium text-foreground">{item.name}</span>
              <span class="block text-xs text-foreground-muted"
                >NIT {item.document_number ?? '—'} · NRC {item.nrc ?? '—'}</span
              >
            </button>
          </li>
        {/each}
      </ul>
    {:else if searched !== null && searched === search.trim() && !searching}
      <p class="mt-3 text-sm text-foreground-muted">
        No hay contribuyentes activos que coincidan con «{searched}». Puedes registrarlo abajo.
      </p>
    {:else}
      <p class="mt-3 text-sm text-foreground-muted">
        Escribe al menos dos letras o números del NIT, NRC o nombre.
      </p>
    {/if}
    <div class="mt-4 border-t border-border pt-3">
      <Button variant="ghost" size="sm" onclick={() => (mode = 'create')}
        >Registrar un contribuyente nuevo</Button
      >
    </div>
  {:else}
    <form
      id="taxpayer-form"
      class="grid gap-3 sm:grid-cols-2"
      onsubmit={(event) => {
        event.preventDefault();
        void create();
      }}
    >
      <label class="block text-sm font-medium text-foreground sm:col-span-2"
        >Nombre o razón social<input
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
          maxlength="200"
          bind:value={form.name}
        /></label
      >
      <label class="block text-sm font-medium text-foreground"
        >Tipo de persona
        <select
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
          value={form.person_type}
          onchange={(event) =>
            (form.person_type = (event.currentTarget as HTMLSelectElement).value as '1' | '2')}
        >
          <option value="1">Natural</option><option value="2">Jurídica</option>
        </select>
      </label>
      <label class="block text-sm font-medium text-foreground"
        >Categoría
        <select
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
          value={form.taxpayer_category}
          onchange={(event) =>
            (form.taxpayer_category = (event.currentTarget as HTMLSelectElement).value as
              'large' | 'medium' | 'other')}
        >
          <option value="other">Otro contribuyente</option><option value="medium">Mediano</option
          ><option value="large">Grande</option>
        </select>
      </label>
      <label class="block text-sm font-medium text-foreground"
        >NIT<input
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 font-mono text-sm"
          maxlength="20"
          placeholder="0614-010101-101-1"
          bind:value={form.nit}
        /></label
      >
      <label class="block text-sm font-medium text-foreground"
        >NRC<input
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 font-mono text-sm"
          maxlength="20"
          placeholder="123456-7"
          bind:value={form.nrc}
        /></label
      >
      <div class="sm:col-span-2">
        <label class="block text-sm font-medium text-foreground" for="taxpayer-activity"
          >Actividad económica</label
        >
        <div class="mt-1 flex gap-2">
          <input
            id="taxpayer-activity"
            class="h-10 flex-1 rounded-lg border border-border bg-surface px-3 text-sm"
            placeholder="Buscar en el catálogo de Hacienda"
            bind:value={activitySearch}
            onkeydown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault();
                void findActivities();
              }
            }}
          />
          <Button variant="secondary" onclick={findActivities}>Buscar</Button>
        </div>
        {#if activities.length}
          <select
            class="mt-2 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
            aria-label="Elegir actividad"
            value={form.activity_code}
            onchange={(event) =>
              (form.activity_code = (event.currentTarget as HTMLSelectElement).value)}
          >
            <option value="">Elige la actividad</option>
            {#each activities as activity (activity.code)}<option value={activity.code}
                >{activity.code} · {activity.name}</option
              >{/each}
          </select>
        {/if}
      </div>
      <div class="sm:col-span-2">
        <GeographyFields
          idPrefix="taxpayer"
          value={geography}
          required
          onchange={(value) => (geography = value)}
        />
      </div>
      <label class="block text-sm font-medium text-foreground sm:col-span-2"
        >Dirección<input
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
          maxlength="200"
          bind:value={form.address_line}
        /></label
      >
      <label class="block text-sm font-medium text-foreground"
        >Correo <span class="font-normal text-foreground-subtle">(opcional)</span><input
          type="email"
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
          bind:value={form.email}
        /></label
      >
      <label class="block text-sm font-medium text-foreground"
        >Teléfono <span class="font-normal text-foreground-subtle">(opcional)</span><input
          class="mt-1 h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
          bind:value={form.phone}
        /></label
      >
    </form>
  {/if}
  {#if error}<p
      class="mt-3 rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-danger"
      role="alert"
    >
      {error}
    </p>{/if}
  {#snippet footer()}
    {#if mode === 'create'}
      <Button variant="secondary" onclick={() => (mode = 'search')}>Volver</Button>
      <Button type="submit" form="taxpayer-form" disabled={!valid || saving}
        >{saving ? 'Registrando…' : 'Registrar y usar'}</Button
      >
    {:else}
      <Button variant="secondary" onclick={onclose}>Cerrar</Button>
    {/if}
  {/snippet}
</Modal>
