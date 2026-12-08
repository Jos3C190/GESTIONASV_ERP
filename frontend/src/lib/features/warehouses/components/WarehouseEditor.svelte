<script lang="ts">
  import { beforeNavigate, goto } from '$app/navigation';
  import { onMount, tick } from 'svelte';
  import { api, HttpError, type EmployeeOut } from '#lib/api/client.ts';
  import { getWarehouse } from '#lib/services/warehouses.ts';
  import { company } from '#lib/stores/company.svelte.ts';
  import { permissions } from '#lib/stores/permissions.svelte.ts';
  import Button from '#lib/components/ui/Button.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import ChipInput from '#lib/components/ui/ChipInput.svelte';
  import EditorSectionNav from '#lib/components/editor/EditorSectionNav.svelte';
  import FormField from '#lib/components/ui/FormField.svelte';
  import SmartSelect from '#lib/components/ui/SmartSelect.svelte';
  import BranchLocationPicker from '#lib/features/branches/components/BranchLocationPicker.svelte';
  import WarehouseImagesEditor from './WarehouseImagesEditor.svelte';
  import { listCapacityGroups } from '../capacity-groups.service';
  import type { WarehouseCapacityGroup } from '../capacity-groups.types';
  import type { Warehouse, WarehouseImage } from '../types';

  interface Props {
    mode: 'create' | 'edit';
    warehouseId?: string;
  }
  let { mode, warehouseId }: Props = $props();

  const sections = [
    ['general', 'Información general'],
    ['organization', 'Organización'],
    ['operation', 'Responsable y operación'],
    ['capacity', 'Dimensiones y capacidad'],
    ['security', 'Seguridad'],
    ['environment', 'Condiciones ambientales'],
    ['maintenance', 'Mantenimiento'],
    ['compliance', 'Cumplimiento'],
    ['gallery', 'Galería'],
    ['locations', 'Ubicaciones físicas'],
    ['review', 'Revisión']
  ] as const;
  const SHIFT_OPTIONS = [
    ['mañana', 'Mañana'],
    ['tarde', 'Tarde'],
    ['noche', 'Noche']
  ] as const;
  const CAPACITY_PROFILE_OPTIONS = [
    {
      value: 'general_mixed',
      label: 'Mixto general',
      description: 'Cajas, sacos, paquetes y producto suelto.'
    },
    { value: 'rack', label: 'Rack', description: 'Ubicaciones estructuradas en estantería.' },
    {
      value: 'bulk_floor',
      label: 'Piso / granel',
      description: 'Carga apoyada directamente sobre piso.'
    },
    {
      value: 'cold',
      label: 'Cámara fría',
      description: 'Espacio con condiciones térmicas controladas.'
    },
    {
      value: 'oversize_manual',
      label: 'Sobredimensionado manual',
      description: 'Requiere validación dimensional manual.'
    },
    {
      value: 'transit',
      label: 'Tránsito',
      description: 'Recepción, consolidación o despacho temporal.'
    }
  ];
  const CAPACITY_ENFORCEMENT_OPTIONS = [
    { value: 'disabled', label: 'Deshabilitado', description: 'No evalúa los límites físicos.' },
    {
      value: 'observe',
      label: 'Solo observar',
      description: 'Reporta datos sin bloquear movimientos.'
    },
    { value: 'enforce', label: 'Bloquear excesos', description: 'Exige peso y volumen completos.' }
  ];
  const enumOptions = (items: [string, string][]) =>
    items.map(([value, label]) => ({ value, label }));
  const empty = () => ({
    branch_id: '',
    warehouse_category_id: '',
    code: '',
    name: '',
    description: '',
    is_central: false,
    warehouse_type: 'general',
    operational_status: 'active',
    physical_location: '',
    location_mode: 'branch' as 'branch' | 'own',
    latitude: '',
    longitude: '',
    geofence_radius_m: '150',
    manager_employee_id: '',
    area: '',
    height: '',
    length: '',
    width: '',
    shelves_total: '',
    certified_max_weight_kg: '',
    operational_max_weight_kg: '',
    certified_usable_volume_m3: '',
    operational_usable_volume_m3: '',
    capacity_profile: 'general_mixed',
    capacity_enforcement_mode: 'observe',
    storage_eligible: true,
    usable_length_m: '',
    usable_width_m: '',
    usable_height_m: '',
    shifts: [] as string[],
    cameras: '',
    access_control: 'sin_control',
    has_alarm: false,
    fire_system: [] as string[],
    last_security_audit: '',
    temperature_range: '',
    humidity_range: '',
    cooling: 'sin_climatizacion',
    has_ventilation: false,
    last_maintenance: '',
    next_maintenance: '',
    maintenance_notes: '',
    sanitary_permit: '',
    sanitary_permit_expiry: '',
    last_inspection: '',
    certifications: [] as string[],
    images: [] as WarehouseImage[]
  });
  let f = $state(empty());
  let loading = $state(true);
  let saving = $state(false);
  let loadingManagers = $state(false);
  let error = $state<string | null>(null);
  let errors = $state<Record<string, string>>({});
  let initialSnapshot = $state('');
  let pendingTarget = $state<string | null>(null);
  let branches = $state<
    {
      id: string;
      name: string;
      code?: string;
      status?: string;
      is_headquarters?: boolean;
      address?: string;
      latitude?: number | null;
      longitude?: number | null;
    }[]
  >([]);
  let selectedBranch = $derived(branches.find((item) => item.id === f.branch_id) ?? null);
  let categories = $state<
    { id: string; name: string; description: string | null; is_active: boolean }[]
  >([]);
  let managers = $state<EmployeeOut[]>([]);
  let locations = $state<Record<string, unknown>[]>([]);
  let capacityGroups = $state<WarehouseCapacityGroup[]>([]);
  let originalImages = $state<WarehouseImage[]>([]);
  let editorHeader: HTMLElement;
  let activeSection = $state('general');
  let canManage = $derived(
    permissions.hasPermission(mode === 'create' ? 'warehouses.create' : 'warehouses.update')
  );
  let canViewLocations = $derived(permissions.hasPermission('locations.view'));
  let dirty = $derived(!loading && initialSnapshot !== JSON.stringify(f));
  let capacityConfigured = $derived(
    Boolean(
      f.certified_max_weight_kg &&
      f.operational_max_weight_kg &&
      f.certified_usable_volume_m3 &&
      f.operational_usable_volume_m3
    )
  );
  let branchOptions = $derived(
    branches
      .filter((item) => !f.is_central || item.is_headquarters === true)
      .map((item) => ({
        value: item.id,
        label: item.is_headquarters ? `${item.name} · Matriz` : item.name,
        description: item.code
      }))
  );
  let categoryOptions = $derived(
    categories
      .filter((item) => item.is_active || item.id === f.warehouse_category_id)
      .map((item) => ({
        value: item.id,
        label: item.name,
        description: item.description ?? undefined
      }))
  );
  let managerOptions = $derived(
    managers.map((item) => ({
      value: item.id,
      label: `${item.first_name} ${item.last_name}`,
      description: [item.employee_code, item.position].filter(Boolean).join(' · ')
    }))
  );

  function num(value: string) {
    return value === '' ? null : Number(value);
  }
  function dateValue(value: string | null | undefined) {
    return value?.slice(0, 10) ?? '';
  }
  function scrollToSection(id: string, behavior: ScrollBehavior = 'smooth') {
    const target = document.getElementById(id);
    const scrollContainer = target?.closest<HTMLElement>('[data-app-scroll-container]');
    if (!target || !scrollContainer) return;
    const containerRect = scrollContainer.getBoundingClientRect();
    const targetRect = target.getBoundingClientRect();
    const requestedTop =
      scrollContainer.scrollTop +
      targetRect.top -
      containerRect.top -
      (editorHeader?.offsetHeight ?? 0) -
      16;
    const maximumTop = Math.max(scrollContainer.scrollHeight - scrollContainer.clientHeight, 0);
    activeSection = id;
    scrollContainer.scrollTo({ top: Math.min(Math.max(requestedTop, 0), maximumTop), behavior });
    history.replaceState(
      history.state,
      '',
      `${window.location.pathname}${window.location.search}#${id}`
    );
  }
  function fromWarehouse(warehouse: Warehouse) {
    f = {
      ...empty(),
      branch_id: warehouse.branchId ?? '',
      warehouse_category_id: warehouse.categoryId ?? '',
      code: warehouse.code,
      name: warehouse.name,
      description: warehouse.description,
      is_central: warehouse.isCentral,
      warehouse_type: warehouse.type,
      operational_status: warehouse.status,
      physical_location: warehouse.location,
      location_mode: warehouse.locationMode,
      latitude: warehouse.latitude === null ? '' : String(warehouse.latitude),
      longitude: warehouse.longitude === null ? '' : String(warehouse.longitude),
      geofence_radius_m: String(warehouse.geofenceRadiusM ?? 150),
      manager_employee_id: warehouse.managerEmployeeId ?? '',
      area: String(warehouse.area || ''),
      height: String(warehouse.height || ''),
      length: String(warehouse.length || ''),
      width: String(warehouse.width || ''),
      shelves_total: String(warehouse.shelvesTotal || ''),
      certified_max_weight_kg: String(warehouse.certifiedMaxWeightKg ?? ''),
      operational_max_weight_kg: String(warehouse.operationalMaxWeightKg ?? ''),
      certified_usable_volume_m3: String(warehouse.certifiedUsableVolumeM3 ?? ''),
      operational_usable_volume_m3: String(warehouse.operationalUsableVolumeM3 ?? ''),
      capacity_profile: warehouse.capacityProfile,
      capacity_enforcement_mode: warehouse.capacityEnforcementMode,
      storage_eligible: warehouse.storageEligible,
      usable_length_m: String(warehouse.usableLengthM ?? ''),
      usable_width_m: String(warehouse.usableWidthM ?? ''),
      usable_height_m: String(warehouse.usableHeightM ?? ''),
      shifts: [...warehouse.shifts],
      cameras: String(warehouse.cameras || ''),
      access_control: warehouse.accessControl || 'sin_control',
      has_alarm: warehouse.hasAlarm,
      fire_system: [...warehouse.fireSystem],
      last_security_audit: dateValue(warehouse.lastSecurityAudit),
      temperature_range: warehouse.temperatureRange,
      humidity_range: warehouse.humidityRange,
      cooling: warehouse.cooling || 'sin_climatizacion',
      has_ventilation: warehouse.hasVentilation,
      last_maintenance: dateValue(warehouse.lastMaintenance),
      next_maintenance: dateValue(warehouse.nextMaintenance),
      maintenance_notes: warehouse.maintenanceNotes,
      sanitary_permit: warehouse.sanitaryPermit ?? '',
      sanitary_permit_expiry: dateValue(warehouse.sanitaryPermitExpiry),
      last_inspection: dateValue(warehouse.lastInspection),
      certifications: [...warehouse.certifications],
      images: warehouse.images.map((image) => ({ ...image }))
    };
    originalImages = warehouse.images.map((image) => ({ ...image }));
  }
  async function loadManagers(branchId: string, preserve = false) {
    loadingManagers = true;
    try {
      managers = branchId
        ? (await api.employees.list({ size: 100, status: 'activo', branch_id: branchId })).items
        : [];
      if (
        !preserve &&
        f.manager_employee_id &&
        !managers.some((item) => item.id === f.manager_employee_id)
      )
        f.manager_employee_id = '';
    } finally {
      loadingManagers = false;
    }
  }
  async function setCentral(isCentral: boolean) {
    f.is_central = isCentral;
    if (isCentral) {
      f.branch_id = branches.find((item) => item.is_headquarters)?.id ?? '';
      f.manager_employee_id = '';
      await loadManagers('', true);
    } else if (branches.find((item) => item.id === f.branch_id)?.is_headquarters) {
      f.branch_id = branches.find((item) => !item.is_headquarters)?.id ?? '';
      await loadManagers(f.branch_id, true);
    }
  }
  async function load() {
    loading = true;
    error = null;
    try {
      if (!company.id) throw new Error('Seleccione una empresa.');
      [branches, categories] = await Promise.all([
        api.branches.list(),
        api.warehouseCategories.catalogue()
      ]);
      if (mode === 'edit') {
        if (!warehouseId) throw new Error('Almacén no válido.');
        const warehouse = await getWarehouse(warehouseId);
        fromWarehouse(warehouse);
        await Promise.all([
          loadManagers(f.branch_id, true),
          listCapacityGroups(warehouseId).then((data) => (capacityGroups = data)),
          canViewLocations
            ? api.locations.list(warehouseId).then((data) => (locations = data))
            : Promise.resolve()
        ]);
      } else {
        f.branch_id = branches.find((item) => !item.is_headquarters)?.id ?? '';
        f.warehouse_category_id = categories.find((item) => item.is_active)?.id ?? '';
        await loadManagers(f.branch_id, true);
      }
      initialSnapshot = JSON.stringify(f);
    } catch (err) {
      error =
        err instanceof HttpError
          ? err.message
          : err instanceof Error
            ? err.message
            : 'No se pudo cargar el editor.';
    } finally {
      loading = false;
    }
  }
  function validate() {
    const next: Record<string, string> = {};
    if (f.code.trim().length < 2) next.code = 'Ingrese un código válido.';
    if (f.name.trim().length < 2) next.name = 'Ingrese el nombre.';
    if (!f.branch_id)
      next.branch_id = f.is_central
        ? 'Cree o active la sucursal matriz antes de asignar la bodega central.'
        : 'Seleccione una sucursal.';
    if (!f.warehouse_category_id) next.warehouse_category_id = 'Seleccione una categoría.';
    if (f.location_mode === 'own') {
      if (!f.physical_location.trim()) next.physical_location = 'Indique la dirección del almacén.';
      if (f.latitude === '' || f.longitude === '')
        next.latitude = 'Marque la ubicación del almacén en el mapa.';
      const radius = Number(f.geofence_radius_m);
      if (!Number.isInteger(radius) || radius < 30 || radius > 2000)
        next.geofence_radius_m = 'El radio debe estar entre 30 y 2000 m.';
    }
    const positiveFields = [
      ['certified_max_weight_kg', 'El límite certificado de peso'],
      ['operational_max_weight_kg', 'El límite operativo de peso'],
      ['certified_usable_volume_m3', 'El volumen útil certificado'],
      ['operational_usable_volume_m3', 'El volumen útil operativo'],
      ['usable_length_m', 'El largo útil'],
      ['usable_width_m', 'El ancho útil'],
      ['usable_height_m', 'La altura útil']
    ] as const;
    for (const [field, label] of positiveFields) {
      if (f[field] !== '' && (!Number.isFinite(Number(f[field])) || Number(f[field]) <= 0))
        next[field] = `${label} debe ser mayor que cero.`;
    }
    if (f.operational_max_weight_kg && !f.certified_max_weight_kg)
      next.certified_max_weight_kg = 'Configure el límite certificado antes del operativo.';
    if (
      f.operational_max_weight_kg &&
      f.certified_max_weight_kg &&
      Number(f.operational_max_weight_kg) > Number(f.certified_max_weight_kg)
    )
      next.operational_max_weight_kg = 'El límite operativo no puede superar el certificado.';
    if (f.operational_usable_volume_m3 && !f.certified_usable_volume_m3)
      next.certified_usable_volume_m3 = 'Configure el volumen certificado antes del operativo.';
    if (
      f.operational_usable_volume_m3 &&
      f.certified_usable_volume_m3 &&
      Number(f.operational_usable_volume_m3) > Number(f.certified_usable_volume_m3)
    )
      next.operational_usable_volume_m3 = 'El límite operativo no puede superar el certificado.';

    if (mode === 'edit') {
      const directGroups = capacityGroups.filter((group) => !group.parentId && group.isActive);
      const directLocations = locations.filter(
        (location) =>
          location.capacity_group_id == null &&
          location.is_active !== false &&
          location.storage_eligible !== false
      );
      const childComparisons = [
        [
          'certified_max_weight_kg',
          'certifiedMaxWeightKg',
          'certified_max_weight_kg',
          'peso certificado'
        ],
        [
          'operational_max_weight_kg',
          'operationalMaxWeightKg',
          'operational_max_weight_kg',
          'peso operativo'
        ],
        [
          'certified_usable_volume_m3',
          'certifiedUsableVolumeM3',
          'certified_usable_volume_m3',
          'volumen certificado'
        ],
        [
          'operational_usable_volume_m3',
          'operationalUsableVolumeM3',
          'operational_usable_volume_m3',
          'volumen operativo'
        ]
      ] as const;
      for (const [formField, groupField, locationField, label] of childComparisons) {
        if (!f[formField]) continue;
        const proposed = Number(f[formField]);
        const groupAbove = directGroups.find(
          (group) => group[groupField] != null && Number(group[groupField]) > proposed
        );
        const locationAbove = directLocations.find(
          (location) =>
            location[locationField] != null && Number(location[locationField]) > proposed
        );
        if (groupAbove) {
          next[formField] = `No puede quedar debajo del ${label} de ${groupAbove.code}.`;
        } else if (locationAbove) {
          next[formField] = `No puede quedar debajo del ${label} de una ubicación independiente.`;
        }
      }
    }
    if (!f.storage_eligible && f.capacity_enforcement_mode !== 'disabled')
      next.capacity_enforcement_mode =
        'Las áreas no elegibles deben mantener deshabilitado el control de límites.';
    if (f.capacity_enforcement_mode === 'enforce') {
      if (!f.certified_max_weight_kg)
        next.certified_max_weight_kg = 'Requerido para bloquear excesos.';
      if (!f.operational_max_weight_kg)
        next.operational_max_weight_kg = 'Requerido para bloquear excesos.';
      if (!f.certified_usable_volume_m3)
        next.certified_usable_volume_m3 = 'Requerido para bloquear excesos.';
      if (!f.operational_usable_volume_m3)
        next.operational_usable_volume_m3 = 'Requerido para bloquear excesos.';
    }
    if (f.last_maintenance && f.next_maintenance && f.next_maintenance < f.last_maintenance)
      next.next_maintenance = 'No puede ser anterior al último mantenimiento.';
    if (f.sanitary_permit_expiry && !f.sanitary_permit.trim())
      next.sanitary_permit = 'Indique el permiso sanitario.';
    errors = next;
    if (Object.keys(next).length) {
      if (next.code || next.name) scrollToSection('general');
      else if (
        next.branch_id ||
        next.warehouse_category_id ||
        next.physical_location ||
        next.latitude ||
        next.geofence_radius_m
      )
        scrollToSection('organization');
      else if (
        next.certified_max_weight_kg ||
        next.operational_max_weight_kg ||
        next.certified_usable_volume_m3 ||
        next.operational_usable_volume_m3 ||
        next.capacity_enforcement_mode ||
        next.usable_length_m ||
        next.usable_width_m ||
        next.usable_height_m
      )
        scrollToSection('capacity');
      else if (next.next_maintenance) scrollToSection('maintenance');
      else scrollToSection('compliance');
      return false;
    }
    return true;
  }
  function payload() {
    return {
      company_id: company.id,
      branch_id: f.branch_id || null,
      warehouse_category_id: f.warehouse_category_id,
      code: f.code.trim(),
      name: f.name.trim(),
      description: f.description.trim() || null,
      is_central: f.is_central,
      warehouse_type: f.warehouse_type,
      operational_status: f.operational_status,
      physical_location: f.physical_location.trim() || null,
      location_mode: f.location_mode,
      latitude: f.location_mode === 'own' ? num(f.latitude) : null,
      longitude: f.location_mode === 'own' ? num(f.longitude) : null,
      geofence_radius_m: f.location_mode === 'own' ? num(f.geofence_radius_m) : null,
      manager_employee_id: f.manager_employee_id || null,
      area: num(f.area),
      height: num(f.height),
      length: num(f.length),
      width: num(f.width),
      shelves_total: num(f.shelves_total),
      certified_max_weight_kg: num(f.certified_max_weight_kg),
      operational_max_weight_kg: num(f.operational_max_weight_kg),
      certified_usable_volume_m3: num(f.certified_usable_volume_m3),
      operational_usable_volume_m3: num(f.operational_usable_volume_m3),
      capacity_profile: f.capacity_profile,
      capacity_enforcement_mode: f.capacity_enforcement_mode,
      storage_eligible: f.storage_eligible,
      usable_length_m: num(f.usable_length_m),
      usable_width_m: num(f.usable_width_m),
      usable_height_m: num(f.usable_height_m),
      shifts: f.shifts,
      cameras: num(f.cameras),
      access_control: f.access_control || null,
      has_alarm: f.has_alarm,
      fire_system: f.fire_system,
      last_security_audit: f.last_security_audit || null,
      temperature_range: f.temperature_range.trim() || null,
      humidity_range: f.humidity_range.trim() || null,
      cooling: f.cooling || null,
      has_ventilation: f.has_ventilation,
      last_maintenance: f.last_maintenance || null,
      next_maintenance: f.next_maintenance || null,
      maintenance_notes: f.maintenance_notes.trim() || null,
      sanitary_permit: f.sanitary_permit.trim() || null,
      sanitary_permit_expiry: f.sanitary_permit_expiry || null,
      last_inspection: f.last_inspection || null,
      certifications: f.certifications,
      images: f.images.filter((image) => image.url)
    };
  }
  async function save() {
    if (!canManage) {
      error = 'No tiene permisos para guardar almacenes.';
      return;
    }
    if (!validate()) return;
    saving = true;
    error = null;
    try {
      let saved;
      if (mode === 'edit' && warehouseId) {
        saved = await api.warehouses.update(warehouseId, payload());
        const retained = new Set(f.images.map((image) => image.public_id).filter(Boolean));
        await Promise.allSettled(
          originalImages
            .filter((image) => image.public_id && !retained.has(image.public_id))
            .map((image) => api.media.deleteImage(company.id!, image.public_id!))
        );
      } else saved = await api.warehouses.create(payload());
      initialSnapshot = JSON.stringify(f);
      await goto(`/warehouses/${saved.id}`);
    } catch (err) {
      error = err instanceof HttpError ? err.message : 'No se pudo guardar el almacén.';
    } finally {
      saving = false;
    }
  }
  function requestLeave(target: string) {
    if (dirty) pendingTarget = target;
    else void goto(target);
  }
  beforeNavigate((navigation) => {
    if (navigation.shallow && navigation.type === 'goto') return;
    const from = navigation.from?.url;
    const to = navigation.to?.url;
    if (
      from &&
      to &&
      from.pathname === to.pathname &&
      from.search === to.search &&
      from.hash !== to.hash
    )
      return;
    if (dirty && !saving && navigation.to?.url.pathname !== pendingTarget) {
      navigation.cancel();
      pendingTarget = navigation.to?.url.pathname ?? '/warehouses';
    }
  });
  onMount(() => {
    void load().then(async () => {
      await tick();
      const id = window.location.hash.slice(1);
      if (sections.some(([key]) => key === id)) scrollToSection(id, 'auto');
    });
  });
</script>

<svelte:head
  ><title>{mode === 'create' ? 'Nuevo almacén' : 'Editar almacén'} — GestionaSV</title></svelte:head
>
<div class="min-h-full">
  <header
    bind:this={editorHeader}
    class="sticky top-0 z-30 -mx-page-x -mt-page-y mb-6 flex flex-wrap items-center gap-3 border-b border-border bg-surface/95 px-page-x pb-3 pt-page-y backdrop-blur"
  >
    <button
      type="button"
      class="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-foreground-muted hover:bg-surface-hover hover:text-foreground"
      aria-label="Volver"
      onclick={() =>
        requestLeave(mode === 'edit' && warehouseId ? `/warehouses/${warehouseId}` : '/warehouses')}
    >
      <svg
        width="18"
        height="18"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
        ><line x1="19" y1="12" x2="5" y2="12" /><polyline points="12 19 5 12 12 5" /></svg
      >
    </button>
    <div class="min-w-0 flex-1 basis-48">
      <h1 class="text-xl font-bold text-foreground">
        {mode === 'create' ? 'Nuevo almacén' : 'Editar almacén'}
      </h1>
      <p class="hidden text-sm text-foreground-muted sm:block">
        {mode === 'create'
          ? 'Información completa del nuevo almacén.'
          : 'Actualiza la información completa del almacén.'}
      </p>
    </div>
    <div class="flex shrink-0 items-center gap-2">
      {#if dirty}<span
          class="hidden rounded-full bg-warning/10 px-2.5 py-1 text-xs font-medium text-warning sm:inline"
          >Cambios sin guardar</span
        >{/if}
      <Button
        variant="secondary"
        size="sm"
        onclick={() =>
          requestLeave(
            mode === 'edit' && warehouseId ? `/warehouses/${warehouseId}` : '/warehouses'
          )}><span aria-hidden="true">×</span> Cancelar</Button
      >
      <Button size="sm" onclick={save} disabled={saving || loading || !canManage}
        ><span aria-hidden="true">{saving ? '◌' : '▣'}</span>
        {saving ? 'Guardando…' : mode === 'create' ? 'Guardar almacén' : 'Guardar cambios'}</Button
      >
    </div>
  </header>
  {#if pendingTarget}<div
      class="mb-5 flex flex-wrap items-center gap-3 rounded-xl border border-warning/30 bg-warning/10 p-4 text-sm"
    >
      <span class="flex-1">Hay cambios sin guardar. ¿Desea descartarlos?</span><Button
        size="sm"
        variant="secondary"
        onclick={() => (pendingTarget = null)}>Continuar editando</Button
      ><Button
        size="sm"
        onclick={() => {
          const target = pendingTarget!;
          initialSnapshot = JSON.stringify(f);
          pendingTarget = null;
          void goto(target);
        }}>Descartar cambios</Button
      >
    </div>{/if}
  {#if error}<div
      class="mb-5 rounded-xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger"
      role="alert"
    >
      {error}
    </div>{/if}
  {#if loading}<div class="grid gap-4 lg:grid-cols-[220px_1fr]">
      <div class="h-72 rounded-xl skeleton"></div>
      <div class="h-[560px] rounded-xl skeleton"></div>
    </div>{:else}
    <div class="grid gap-6 lg:grid-cols-[220px_minmax(0,1fr)]">
      <EditorSectionNav {sections} {activeSection} onselect={scrollToSection} />
      <main class="min-w-0 space-y-6">
        <Card id="general" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Información general</h2>
          <p class="mb-5 text-sm text-foreground-muted">
            Identidad, clasificación y estado operativo.
          </p>
          <div class="grid gap-4 sm:grid-cols-2">
            <FormField
              id="warehouse-code"
              label="Código"
              bind:value={f.code}
              error={errors.code}
              required
            /><FormField
              id="warehouse-name"
              label="Nombre"
              bind:value={f.name}
              error={errors.name}
              required
            />
            <SmartSelect
              id="warehouse-type"
              label="Tipo"
              bind:value={f.warehouse_type}
              options={enumOptions([
                ['general', 'General'],
                ['cold_storage', 'Refrigerado'],
                ['hazmat', 'Materiales peligrosos'],
                ['transit', 'Tránsito / cross-dock'],
                ['bonded', 'Aduanal'],
                ['automated', 'Automatizado']
              ])}
            />
            <label class="flex items-start gap-3 rounded-lg border border-border p-3 sm:col-span-2">
              <input
                type="checkbox"
                checked={f.is_central}
                onchange={(event) =>
                  void setCentral((event.currentTarget as HTMLInputElement).checked)}
                class="mt-1 accent-primary"
              />
              <span>
                <span class="block text-sm font-medium text-foreground">Bodega central</span>
                <span class="mt-1 block text-xs text-foreground-muted"
                  >Se asigna a la sucursal matriz, que recibe compras y coordina la distribución.
                  Solo puede haber una bodega central activa por empresa.</span
                >
              </span>
            </label>
            <SmartSelect
              id="warehouse-status"
              label="Estado operativo"
              bind:value={f.operational_status}
              options={enumOptions([
                ['active', 'Activo'],
                ['maintenance', 'Mantenimiento'],
                ['inactive', 'Inactivo']
              ])}
            />
            <div class="sm:col-span-2">
              <label for="warehouse-description" class="mb-1 block text-sm font-medium"
                >Descripción</label
              ><textarea
                id="warehouse-description"
                bind:value={f.description}
                rows="4"
                maxlength="4000"
                class="field"
              ></textarea>
            </div>
          </div></Card
        >

        <Card id="organization" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Organización</h2>
          <p class="mb-5 text-sm text-foreground-muted">
            {f.is_central
              ? 'Asigna la bodega central a la matriz administrativa de la empresa.'
              : 'Sucursal propietaria, categoría y referencia física.'}
          </p>
          <div class="grid gap-4 sm:grid-cols-2">
            <SmartSelect
              id="warehouse-branch"
              label={f.is_central ? 'Sucursal matriz' : 'Sucursal responsable'}
              bind:value={f.branch_id}
              options={branchOptions}
              placeholder={f.is_central
                ? 'Selecciona la matriz administrativa…'
                : 'Buscar sucursal…'}
              error={errors.branch_id}
              required
              onselect={(value) => void loadManagers(value)}
            />
            <SmartSelect
              id="warehouse-category"
              label="Categoría"
              bind:value={f.warehouse_category_id}
              options={categoryOptions}
              error={errors.warehouse_category_id}
              required
            />
            <fieldset class="sm:col-span-2 space-y-3">
              <legend class="mb-1 text-sm font-medium">¿Dónde está el almacén?</legend>
              <div class="grid gap-2 sm:grid-cols-2">
                <label class="location-choice" class:selected={f.location_mode === 'branch'}>
                  <input type="radio" value="branch" bind:group={f.location_mode} />
                  <span>
                    <strong>En la sucursal</strong>
                    <small
                      >{selectedBranch?.address
                        ? selectedBranch.address
                        : 'Usa la ubicación de la sucursal en el mapa.'}</small
                    >
                  </span>
                </label>
                <label class="location-choice" class:selected={f.location_mode === 'own'}>
                  <input type="radio" value="own" bind:group={f.location_mode} />
                  <span>
                    <strong>En otra dirección</strong>
                    <small>Otro edificio con su propio punto en el mapa.</small>
                  </span>
                </label>
              </div>
              {#if f.location_mode === 'branch' && selectedBranch && (selectedBranch.latitude == null || selectedBranch.longitude == null)}
                <p
                  class="rounded-lg border border-warning/30 bg-warning/10 p-3 text-xs text-warning"
                >
                  La sucursal aún no tiene ubicación en el mapa; el almacén no aparecerá en
                  Seguimiento hasta que se complete en Sucursales.
                </p>
              {/if}
            </fieldset>
            <div class="sm:col-span-2">
              <FormField
                id="warehouse-location"
                label={f.location_mode === 'own'
                  ? 'Dirección del almacén'
                  : 'Ubicación física / referencia'}
                bind:value={f.physical_location}
                error={errors.physical_location}
                required={f.location_mode === 'own'}
                placeholder={f.location_mode === 'own'
                  ? 'Ej. Carretera Panamericana km 12, bodega 4'
                  : 'Ej. Edificio B, nivel 1'}
              />
            </div>
            {#if f.location_mode === 'own'}
              <FormField
                id="warehouse-lat"
                label="Latitud"
                type="number"
                min="-90"
                max="90"
                step="0.000001"
                bind:value={f.latitude}
                error={errors.latitude}
                required
              /><FormField
                id="warehouse-lng"
                label="Longitud"
                type="number"
                min="-180"
                max="180"
                step="0.000001"
                bind:value={f.longitude}
                required
              />
              <div class="sm:col-span-2">
                <BranchLocationPicker
                  latitude={f.latitude}
                  longitude={f.longitude}
                  onpositionchange={(position) => {
                    f.latitude = position.latitude.toFixed(6);
                    f.longitude = position.longitude.toFixed(6);
                  }}
                />
              </div>
              <FormField
                id="warehouse-radius"
                label="Radio de llegada (m)"
                type="number"
                min="30"
                max="2000"
                step="10"
                bind:value={f.geofence_radius_m}
                error={errors.geofence_radius_m}
              />
              <p class="self-end pb-2 text-xs text-foreground-muted">
                Seguimiento registra la llegada y salida de las unidades dentro de este radio.
              </p>
            {/if}
            {#if mode === 'edit' && locations.length > 0}<p
                class="sm:col-span-2 rounded-lg border border-warning/30 bg-warning/10 p-3 text-xs text-warning"
              >
                Este almacén tiene ubicaciones activas. Para cambiarlo de sucursal primero debe
                desactivarlas.
              </p>{/if}
          </div></Card
        >

        <Card id="operation" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Responsable y operación</h2>
          <p class="mb-5 text-sm text-foreground-muted">
            El responsable debe ser un empleado activo asignado a la sucursal.
          </p>
          <div class="grid gap-4 sm:grid-cols-2">
            <SmartSelect
              id="warehouse-manager"
              label="Responsable"
              bind:value={f.manager_employee_id}
              options={managerOptions}
              placeholder={loadingManagers ? 'Cargando empleados…' : 'Buscar empleado…'}
              disabled={loadingManagers || !f.branch_id}
            />
            <div>
              <span class="mb-2 block text-sm font-medium">Turnos habilitados</span>
              <div
                class="flex min-h-[42px] flex-wrap items-center gap-4 rounded-lg border border-border bg-surface px-3"
              >
                {#each SHIFT_OPTIONS as shift}<label class="flex items-center gap-2 text-sm"
                    ><input
                      type="checkbox"
                      checked={f.shifts.includes(shift[0])}
                      onchange={(event) => {
                        const checked = event.currentTarget.checked;
                        f.shifts = checked
                          ? [...f.shifts, shift[0]]
                          : f.shifts.filter((item) => item !== shift[0]);
                      }}
                    />{shift[1]}</label
                  >{/each}
              </div>
            </div>
          </div></Card
        >

        <Card id="capacity" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Dimensiones y capacidad</h2>
          <p class="mb-5 text-sm text-foreground-muted">Parámetros físicos y capacidad nominal.</p>
          {#if f.operational_status === 'active' && f.storage_eligible && !capacityConfigured}
            <div
              class="mb-5 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm text-warning"
            >
              La configuración física está incompleta. Registre los límites certificados y
              operativos de peso y volumen antes de activar el bloqueo.
            </div>
          {/if}
          <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <FormField
              id="warehouse-area"
              label="Área (m²)"
              type="number"
              min="0"
              step="0.01"
              bind:value={f.area}
            /><FormField
              id="warehouse-height"
              label="Altura (m)"
              type="number"
              min="0"
              step="0.01"
              bind:value={f.height}
            /><FormField
              id="warehouse-length"
              label="Largo (m)"
              type="number"
              min="0"
              step="0.01"
              bind:value={f.length}
            /><FormField
              id="warehouse-width"
              label="Ancho (m)"
              type="number"
              min="0"
              step="0.01"
              bind:value={f.width}
            /><FormField
              id="warehouse-shelves"
              label="Estanterías"
              type="number"
              min="0"
              bind:value={f.shelves_total}
            /><SmartSelect
              id="warehouse-capacity-profile"
              label="Perfil físico"
              bind:value={f.capacity_profile}
              options={CAPACITY_PROFILE_OPTIONS}
            /><SmartSelect
              id="warehouse-capacity-enforcement"
              label="Control de límites"
              bind:value={f.capacity_enforcement_mode}
              options={CAPACITY_ENFORCEMENT_OPTIONS}
              error={errors.capacity_enforcement_mode}
            /><FormField
              id="warehouse-certified-weight"
              label="Peso certificado (kg)"
              type="number"
              min="0.001"
              step="0.001"
              bind:value={f.certified_max_weight_kg}
              error={errors.certified_max_weight_kg}
            /><FormField
              id="warehouse-operational-weight"
              label="Peso operativo (kg)"
              type="number"
              min="0.001"
              step="0.001"
              bind:value={f.operational_max_weight_kg}
              error={errors.operational_max_weight_kg}
            /><FormField
              id="warehouse-certified-volume"
              label="Volumen útil certificado (m³)"
              type="number"
              min="0.001"
              step="0.001"
              bind:value={f.certified_usable_volume_m3}
              error={errors.certified_usable_volume_m3}
            /><FormField
              id="warehouse-operational-volume"
              label="Volumen útil operativo (m³)"
              type="number"
              min="0.001"
              step="0.001"
              bind:value={f.operational_usable_volume_m3}
              error={errors.operational_usable_volume_m3}
            /><FormField
              id="warehouse-usable-length"
              label="Largo útil (m)"
              type="number"
              min="0.001"
              step="0.001"
              bind:value={f.usable_length_m}
              error={errors.usable_length_m}
            /><FormField
              id="warehouse-usable-width"
              label="Ancho útil (m)"
              type="number"
              min="0.001"
              step="0.001"
              bind:value={f.usable_width_m}
              error={errors.usable_width_m}
            /><FormField
              id="warehouse-usable-height"
              label="Altura útil (m)"
              type="number"
              min="0.001"
              step="0.001"
              bind:value={f.usable_height_m}
              error={errors.usable_height_m}
            />
            <label
              class="sm:col-span-2 xl:col-span-3 flex items-start gap-3 rounded-lg border border-border bg-surface-muted/30 p-3 text-sm"
            >
              <input
                type="checkbox"
                bind:checked={f.storage_eligible}
                class="mt-0.5 h-4 w-4 rounded border-border text-primary focus:ring-primary"
              />
              <span>
                <span class="block font-medium text-foreground"
                  >Elegible para almacenamiento normal</span
                >
                <span class="mt-0.5 block text-xs text-foreground-muted">
                  Desactívelo para áreas virtuales o exclusivamente temporales.
                </span>
              </span>
            </label>
          </div></Card
        >

        <Card id="security" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Seguridad</h2>
          <p class="mb-5 text-sm text-foreground-muted">
            Controles, vigilancia y protección contra incendios.
          </p>
          <div class="grid gap-4 sm:grid-cols-2">
            <FormField
              id="warehouse-cameras"
              label="Cámaras CCTV"
              type="number"
              min="0"
              bind:value={f.cameras}
            /><SmartSelect
              id="warehouse-access"
              label="Control de acceso"
              bind:value={f.access_control}
              options={enumOptions([
                ['biometrico', 'Biométrico'],
                ['tarjetas', 'Tarjetas'],
                ['teclado', 'Teclado'],
                ['doble_llave', 'Doble llave'],
                ['sin_control', 'Sin control']
              ])}
            />
            <FormField
              id="warehouse-security-audit"
              label="Última auditoría de seguridad"
              type="date"
              bind:value={f.last_security_audit}
            />
            <div class="flex items-end pb-2">
              <label class="flex items-center gap-2 text-sm"
                ><input type="checkbox" bind:checked={f.has_alarm} /> Sistema de alarma activo</label
              >
            </div>
            <div class="sm:col-span-2">
              <ChipInput
                id="warehouse-fire-system"
                label="Sistemas contra incendios"
                bind:values={f.fire_system}
                suggestions={[
                  'Extintores',
                  'Rociadores',
                  'Detectores de humo',
                  'Gabinetes contra incendio'
                ]}
              />
            </div>
          </div></Card
        >

        <Card id="environment" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Condiciones ambientales</h2>
          <p class="mb-5 text-sm text-foreground-muted">Rangos de conservación y climatización.</p>
          <div class="grid gap-4 sm:grid-cols-2">
            <FormField
              id="warehouse-temperature"
              label="Rango de temperatura"
              bind:value={f.temperature_range}
              placeholder="Ej. 18–24 °C"
            /><FormField
              id="warehouse-humidity"
              label="Rango de humedad"
              bind:value={f.humidity_range}
              placeholder="Ej. 40–60 %"
            />
            <SmartSelect
              id="warehouse-cooling"
              label="Climatización"
              bind:value={f.cooling}
              options={enumOptions([
                ['industrial_ac', 'Aire acondicionado industrial'],
                ['refrigeracion', 'Refrigeración'],
                ['ventilacion_natural', 'Ventilación natural'],
                ['mixto', 'Sistema mixto'],
                ['sin_climatizacion', 'Sin climatización']
              ])}
            />
            <div class="flex items-end pb-2">
              <label class="flex items-center gap-2 text-sm"
                ><input type="checkbox" bind:checked={f.has_ventilation} /> Cuenta con ventilación</label
              >
            </div>
          </div></Card
        >

        <Card id="maintenance" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Mantenimiento</h2>
          <p class="mb-5 text-sm text-foreground-muted">Historial y planificación preventiva.</p>
          <div class="grid gap-4 sm:grid-cols-2">
            <FormField
              id="warehouse-last-maintenance"
              label="Último mantenimiento"
              type="date"
              bind:value={f.last_maintenance}
            /><FormField
              id="warehouse-next-maintenance"
              label="Próximo mantenimiento"
              type="date"
              bind:value={f.next_maintenance}
              error={errors.next_maintenance}
            />
            <div class="sm:col-span-2">
              <label for="warehouse-maintenance-notes" class="mb-1 block text-sm font-medium"
                >Notas de mantenimiento</label
              ><textarea
                id="warehouse-maintenance-notes"
                bind:value={f.maintenance_notes}
                rows="4"
                maxlength="4000"
                class="field"
              ></textarea>
            </div>
          </div></Card
        >

        <Card id="compliance" class="scroll-mt-24 p-6"
          ><h2 class="mb-1 text-base font-semibold">Cumplimiento</h2>
          <p class="mb-5 text-sm text-foreground-muted">
            Permisos, inspecciones y certificaciones.
          </p>
          <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <FormField
              id="warehouse-sanitary-permit"
              label="Permiso sanitario"
              bind:value={f.sanitary_permit}
              error={errors.sanitary_permit}
            /><FormField
              id="warehouse-permit-expiry"
              label="Vencimiento del permiso"
              type="date"
              bind:value={f.sanitary_permit_expiry}
            /><FormField
              id="warehouse-inspection"
              label="Última inspección"
              type="date"
              bind:value={f.last_inspection}
            />
            <div class="sm:col-span-2 xl:col-span-3">
              <ChipInput
                id="warehouse-certifications"
                label="Certificaciones"
                bind:values={f.certifications}
                suggestions={['ISO 9001', 'ISO 14001', 'BPM', 'HACCP']}
              />
            </div>
          </div></Card
        >

        <Card id="gallery" class="scroll-mt-24 p-6"
          ><WarehouseImagesEditor bind:images={f.images} companyId={company.id ?? ''} /></Card
        >

        <Card id="locations" class="scroll-mt-24 p-6"
          ><div class="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 class="mb-1 text-base font-semibold">Ubicaciones físicas</h2>
              <p class="text-sm text-foreground-muted">
                Pasillos, racks, niveles y posiciones del almacén.
              </p>
            </div>
            {#if mode === 'edit' && warehouseId && canViewLocations}<Button
                variant="secondary"
                size="sm"
                onclick={() => requestLeave(`/warehouses/${warehouseId}/locations`)}
                >Administrar ubicaciones</Button
              >{/if}
          </div>
          <div class="mt-5 rounded-xl border border-border bg-surface-muted/30 p-4 text-sm">
            <p class="font-medium">
              {mode === 'create'
                ? 'Disponible después de guardar'
                : `${locations.length} ubicación(es) registrada(s)`}
            </p>
            <p class="mt-1 text-xs text-foreground-muted">
              {mode === 'create'
                ? 'Primero cree el almacén y luego configure su estructura interna.'
                : canViewLocations
                  ? 'La estructura se administra en su submódulo dedicado.'
                  : 'No tiene permisos para consultar las ubicaciones.'}
            </p>
          </div></Card
        >

        <Card id="review" class="scroll-mt-24 p-6"
          ><h2 class="mb-4 text-base font-semibold">Revisión</h2>
          <dl class="grid gap-4 text-sm sm:grid-cols-2">
            <div>
              <dt class="text-foreground-muted">Almacén</dt>
              <dd class="font-semibold">{f.code || 'Sin código'} · {f.name || 'Sin nombre'}</dd>
            </div>
            <div>
              <dt class="text-foreground-muted">Sucursal</dt>
              <dd class="font-semibold">
                {#if f.is_central}
                  {@const associatedBranch = branches.find((item) => item.id === f.branch_id)}
                  {#if associatedBranch?.is_headquarters}
                    {associatedBranch.name} · Matriz
                  {:else if associatedBranch}
                    Error: la sucursal asociada no está marcada como matriz
                  {:else}
                    Error: matriz administrativa no encontrada
                  {/if}
                {:else}
                  {branches.find((item) => item.id === f.branch_id)?.name ??
                    'Sucursal no encontrada'}
                {/if}
              </dd>
            </div>
            <div>
              <dt class="text-foreground-muted">Responsable</dt>
              <dd class="font-semibold">
                {managerOptions.find((item) => item.value === f.manager_employee_id)?.label ??
                  'Sin responsable'}
              </dd>
            </div>
            <div>
              <dt class="text-foreground-muted">Galería</dt>
              <dd class="font-semibold">
                {f.images.filter((image) => image.url).length} imagen(es)
              </dd>
            </div>
          </dl></Card
        >
      </main>
    </div>
  {/if}
</div>

<style>
  .field {
    width: 100%;
    border-radius: 0.5rem;
    border: 1px solid rgb(var(--border));
    background: rgb(var(--surface));
    padding: 0.625rem 0.75rem;
    font-size: 0.875rem;
    color: rgb(var(--foreground));
    outline: none;
  }
  .field:focus {
    border-color: rgb(var(--primary));
    box-shadow: 0 0 0 1px rgb(var(--primary));
  }
  .location-choice {
    display: flex;
    gap: 10px;
    padding: 12px;
    border: 1px solid rgb(var(--border));
    border-radius: 12px;
    cursor: pointer;
  }
  .location-choice.selected {
    border-color: rgb(var(--primary) / 0.5);
    background: rgb(var(--primary) / 0.05);
  }
  .location-choice input {
    margin-top: 3px;
    accent-color: rgb(var(--primary));
  }
  .location-choice span {
    display: grid;
    gap: 2px;
  }
  .location-choice strong {
    font-size: 13px;
    font-weight: 500;
  }
  .location-choice small {
    font-size: 12px;
    color: rgb(var(--foreground-muted));
  }
</style>
