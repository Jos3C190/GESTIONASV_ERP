/**
 * Centralised API client with:
 * - Authorization header injection from the session store.
 * - Transparent refresh-token rotation on 401 (calls /auth/refresh, retries).
 * - Uniform error typing (HttpError with code + message + status).
 *
 * The refresh token is sent as an httpOnly cookie automatically by the browser
 * for same-origin requests. For cross-origin (dev), the backend's CORS allows
 * credentials and the cookie is set on the /api/v1/auth path.
 */
import { browser } from '$app/env';
import { PUBLIC_API_URL } from '$app/env/public';
import { session } from '#lib/stores/session.svelte.ts';
import { company } from '#lib/stores/company.svelte.ts';
import { branch, type OperationalContext } from '#lib/stores/branch.svelte.ts';
import { buildUserListQuery, type UserStatusFilter } from '#lib/features/users/list-query.ts';

export const API_BASE_URL = PUBLIC_API_URL;

/**
 * Resuelve la base URL del API en tiempo de ejecucion.
 * Bajo HTTPS en navegador siempre usa el mismo origen para evitar llamadas a IPs viejas o Mixed Content.
 */
export function getApiBaseUrl(
  loc: Pick<Location, 'protocol' | 'origin'> | undefined = typeof window !== 'undefined'
    ? window.location
    : undefined
): string {
  if (browser && loc?.protocol === 'https:') {
    return loc.origin;
  }
  return API_BASE_URL;
}

const API_PREFIX = '/api/v1';
const REFRESH_ENDPOINT = `${API_PREFIX}/auth/refresh`;

export class HttpError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.code = code;
    this.status = status;
    this.name = 'HttpError';
  }
}

async function parseError(res: Response): Promise<HttpError> {
  let code = 'http_error';
  let message = friendlyStatusMessage(res.status);
  try {
    const body = (await res.json()) as {
      code?: string;
      message?: string;
      detail?: string | unknown[] | { code?: string; message?: string };
    };
    if (body?.code) code = body.code;
    if (typeof body?.message === 'string' && body.message.trim()) message = body.message;
    else if (typeof body?.detail === 'string' && body.detail.trim()) message = body.detail;
    else if (body?.detail && !Array.isArray(body.detail) && typeof body.detail === 'object') {
      if (typeof body.detail.code === 'string' && body.detail.code.trim()) code = body.detail.code;
      if (typeof body.detail.message === 'string' && body.detail.message.trim()) {
        message = body.detail.message;
      }
    } else if (Array.isArray(body?.detail))
      message = 'Revise los datos ingresados e intente nuevamente.';
  } catch {
    // keep defaults
  }
  return new HttpError(code, message, res.status);
}

function friendlyStatusMessage(status: number): string {
  if (status === 400) return 'La solicitud contiene información inválida.';
  if (status === 401) return 'Su sesión expiró. Inicie sesión nuevamente.';
  if (status === 403) return 'No tiene permisos para realizar esta acción.';
  if (status === 404) return 'No se encontró la información solicitada.';
  if (status === 409) return 'La operación no puede realizarse por el estado actual del registro.';
  if (status === 422) return 'Revise los datos ingresados e intente nuevamente.';
  if (status >= 500) return 'Ocurrió un problema en el servidor. Intente nuevamente más tarde.';
  return 'No se pudo completar la operación. Intente nuevamente.';
}

let refreshing: Promise<boolean> | null = null;

function redirectToLoginAfterAuthFailure(): void {
  if (!browser || window.location.pathname === '/login') return;
  window.location.replace('/login');
}

async function tryRefresh(): Promise<boolean> {
  if (!browser) return false;
  if (refreshing) return refreshing;
  refreshing = (async () => {
    try {
      const res = await fetch(`${getApiBaseUrl()}${REFRESH_ENDPOINT}`, {
        method: 'POST',
        credentials: 'include',
        headers: { Accept: 'application/json' }
      });
      if (!res.ok) return false;
      const body = (await res.json()) as { access_token: string };
      session.setToken(body.access_token);
      return true;
    } catch {
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

export interface ApiFetchOptions extends RequestInit {
  /** Decode authenticated exports without losing company scope or refresh support. */
  responseType?: 'json' | 'blob';
  /** Skip auth header (e.g. for login). */
  noAuth?: boolean;
  /** Skip the 401-refresh-retry flow (e.g. for the refresh endpoint itself). */
  noRefresh?: boolean;
  /** Do not send cookies when calling a genuinely public endpoint. */
  noCredentials?: boolean;
}

export async function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  if (!browser && !path.startsWith('http')) {
    throw new Error('apiFetch must receive an absolute URL when called on the server.');
  }
  const url = path.startsWith('http') ? path : `${getApiBaseUrl()}${API_PREFIX}${path}`;
  const {
    noAuth,
    noRefresh,
    noCredentials,
    responseType = 'json',
    headers: initHeaders,
    ...rest
  } = options;
  const isMultipart = typeof FormData !== 'undefined' && rest.body instanceof FormData;

  const headers: Record<string, string> = {
    Accept: 'application/json',
    ...(rest.body && !isMultipart ? { 'Content-Type': 'application/json' } : {}),
    ...((initHeaders ?? {}) as Record<string, string>)
  };
  if (!noAuth && browser && session.token) {
    headers['Authorization'] = `Bearer ${session.token}`;
    if (company.id) headers['X-Company-ID'] = company.id;
    if (branch.id) headers['X-Branch-ID'] = branch.id;
  }

  let res: Response;
  try {
    res = await fetch(url, {
      ...rest,
      headers,
      credentials: noCredentials ? 'omit' : (rest.credentials ?? 'include')
    });
  } catch {
    // If initial fetch fails due to network/cold start on Render, wait 2.5s and retry once
    await new Promise((resolve) => setTimeout(resolve, 2500));
    try {
      res = await fetch(url, {
        ...rest,
        headers,
        credentials: noCredentials ? 'omit' : (rest.credentials ?? 'include')
      });
    } catch {
      throw new HttpError(
        'network_error',
        'No se pudo conectar con el servidor. Si el servicio estaba inactivo en Render, intente nuevamente en unos segundos.',
        0
      );
    }
  }

  // 401 -> try refresh -> retry once
  if (res.status === 401 && browser && !noRefresh && !noAuth) {
    const ok = await tryRefresh();
    if (ok && session.token) {
      headers['Authorization'] = `Bearer ${session.token}`;
      const retryRes = await fetch(url, { ...rest, headers, credentials: 'include' });
      if (!retryRes.ok) {
        if (retryRes.status === 401) {
          session.clear();
          redirectToLoginAfterAuthFailure();
        }
        throw await parseError(retryRes);
      }
      if (retryRes.status === 204) return undefined as T;
      return (await (responseType === 'blob' ? retryRes.blob() : retryRes.json())) as T;
    }
    session.clear();
    redirectToLoginAfterAuthFailure();
  }

  if (!res.ok) {
    throw await parseError(res);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await (responseType === 'blob' ? res.blob() : res.json())) as T;
}

export async function apiDownload(path: string): Promise<Blob> {
  return apiFetch<Blob>(path, { responseType: 'blob', headers: { Accept: '*/*' } });
}

export interface HealthReport {
  status: string;
  version: string;
  environment: string;
  timestamp: string;
  components: { name: string; status: string; detail?: string }[];
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  refresh_token: string;
}

export interface UserOut {
  id: string;
  username: string;
  email: string;
  is_active: boolean;
  is_superuser: boolean;
  mfa_enabled: boolean;
  last_login_at: string | null;
  failed_login_attempts: number;
  locked_until: string | null;
  created_at: string;
  updated_at: string;
}

export interface PageMeta {
  page: number;
  size: number;
  total: number;
  pages: number;
}

export interface Page<T> {
  items: T[];
  meta: PageMeta;
}

export interface DeletedRecordOut {
  resource: string;
  record_id: string;
  label: string;
  company_id: string | null;
  deleted_at: string | null;
  deleted_by: string | null;
  deletion_reason: string | null;
}

export interface PermissionOut {
  id: string;
  code: string;
  description: string | null;
  module: string | null;
  is_protected: boolean;
}

export interface RoleOut {
  id: string;
  name: string;
  description: string | null;
  is_system: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface RoleWithPermissions extends RoleOut {
  permissions: PermissionOut[];
}

export interface EffectivePermissions {
  permissions: string[];
  is_superuser: boolean;
}

export interface DepartmentOut {
  id: string;
  company_id: string;
  name: string;
  description: string | null;
  parent_department_id: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface EmployeeOut {
  id: string;
  company_id: string;
  employee_code: string;
  first_name: string;
  last_name: string;
  user_id: string | null;
  document_id: string | null;
  birth_date: string | null;
  phone: string | null;
  address: string | null;
  department_id: string | null;
  position: string | null;
  hire_date: string | null;
  termination_date: string | null;
  status: string;
  photo_url: string | null;
  created_at: string;
  updated_at: string | null;
}

export type DocumentTechnicalStatus =
  'pending_upload' | 'pending_scan' | 'scanning' | 'active' | 'quarantined' | 'rejected';
export type DocumentRecordStatus =
  | 'processing'
  | 'active'
  | 'current'
  | 'expiring'
  | 'expired'
  | 'replaced'
  | 'quarantined'
  | 'rejected'
  | 'deleted';
export type DocumentOcrStatus = 'pending' | 'processing' | 'ready' | 'failed' | 'skipped';
export type DocumentFolderParent = 'root' | 'general' | 'employees' | 'employee';
export type DocumentFolderKind = 'module' | 'employee' | 'category';

export interface DocumentBreadcrumbOut {
  label: string;
  href: string;
}

export interface DocumentFolderOut {
  id: string;
  kind: DocumentFolderKind;
  name: string;
  module: 'general' | 'employees';
  parent_id: string | null;
  employee_id: string | null;
  category_id: string | null;
  employee_code: string | null;
  employee_status: string | null;
  document_count: number;
  active_count: number;
  expiring_count: number;
  expired_count: number;
  latest_document_at: string | null;
  can_upload: boolean;
}

export interface DocumentFoldersPage {
  items: DocumentFolderOut[];
  meta: PageMeta;
  breadcrumbs: DocumentBreadcrumbOut[];
}

export interface DocumentCategoryOut {
  id: string;
  company_id: string;
  module: 'general' | 'employees' | 'fleet';
  requires_expiry?: boolean;
  compliance_required?: boolean;
  code: string;
  name: string;
  group_name: string;
  description: string | null;
  sort_order: number;
  is_active: boolean;
  document_count: number;
}

export interface DocumentRecordOut {
  id: string;
  company_id: string;
  module: 'general' | 'employees';
  owner_type: string | null;
  owner_id: string | null;
  owner_label: string | null;
  owner_deleted: boolean;
  category_id: string;
  category_code?: string | null;
  category_name: string | null;
  category_group: string | null;
  title: string;
  description: string | null;
  reference_code: string | null;
  issuer: string | null;
  issued_on: string | null;
  expires_on: string | null;
  confidentiality: 'internal' | 'restricted';
  tags: string[];
  version_group_id: string;
  version_number: number;
  is_current: boolean;
  replaces_document_id: string | null;
  business_status: DocumentRecordStatus;
  original_filename: string;
  extension: string;
  content_type: string;
  size_bytes: number;
  checksum_sha256: string;
  technical_status: DocumentTechnicalStatus;
  failure_code: string | null;
  upload_expires_at: string | null;
  scanned_at: string | null;
  uploaded_by: string | null;
  created_by: string | null;
  updated_by: string | null;
  created_at: string | null;
  updated_at: string | null;
  ocr_status: DocumentOcrStatus | null;
  ocr_available: boolean;
  ocr_failure_code: string | null;
  ocr_completed_at: string | null;
}

export interface DocumentUploadTicket {
  document_id: string;
  upload_url: string;
  method: 'PUT';
  required_headers: Record<string, string>;
  expires_at: string;
}

export interface DocumentMetadataInput {
  category_id?: string;
  title?: string;
  description?: string;
  reference_code?: string;
  issuer?: string;
  issued_on?: string;
  expires_on?: string;
  confidentiality?: 'internal' | 'restricted';
  tags?: string[];
}

export interface DocumentUploadInput extends DocumentMetadataInput {
  file_name: string;
  content_type: string;
  size_bytes: number;
  checksum_sha256: string;
}

export interface GeneralEntryOut {
  id: string;
  company_id?: string;
  kind: 'folder' | 'file';
  name: string;
  parent_id: string | null;
  document_id: string | null;
  updated_at: string | null;
  deleted_at?: string | null;
  title?: string | null;
  original_filename?: string | null;
  extension?: string | null;
  content_type?: string | null;
  size_bytes?: number | null;
  technical_status?: string | null;
  category_id?: string | null;
  category_name?: string | null;
  business_status?: string | null;
  version_number?: number | null;
  is_current?: boolean | null;
}

export type GeneralFolderOut = GeneralEntryOut;
export type GeneralFileOut = GeneralEntryOut;

export interface GeneralExplorerPage {
  items: GeneralEntryOut[];
  breadcrumbs: DocumentBreadcrumbOut[];
  meta: PageMeta;
}

export interface GeneralFolderTreeOut {
  items: GeneralEntryOut[];
}

export interface GeneralImportManifestItemInput {
  kind: 'folder' | 'file';
  relative_path: string;
  size_bytes?: number;
  content_type?: string;
}

export type GeneralImportItemStatus =
  | 'ready'
  | 'authorized'
  | 'completed'
  | 'skipped'
  | 'failed_retryable'
  | 'failed_permanent'
  | 'cancelled';

export interface GeneralImportItemOut {
  id: string;
  kind: 'folder' | 'file';
  source_path: string;
  source_name: string;
  resolved_path: string;
  resolved_name: string;
  parent_folder_id: string | null;
  entry_id: string | null;
  document_id: string | null;
  size_bytes: number | null;
  content_type: string | null;
  extension: string | null;
  status: GeneralImportItemStatus;
  failure_code: string | null;
  failure_message: string | null;
  attempts: number;
}

export interface GeneralImportOut {
  id: string;
  parent_id: string | null;
  root_entry_id: string | null;
  status: 'preparing' | 'ready' | 'running' | 'completed' | 'partial' | 'cancelled' | 'expired';
  total_files: number;
  total_folders: number;
  total_entries: number;
  total_bytes: number;
  completed_files: number;
  skipped_files: number;
  failed_files: number;
  created_at: string | null;
  updated_at: string | null;
  completed_at: string | null;
  expires_at: string | null;
  items: GeneralImportItemOut[];
  meta?: PageMeta | null;
}

export interface GeneralImportTicketOut {
  item: GeneralImportItemOut;
  ticket: DocumentUploadTicket;
}
export interface GeneralDeletionBatchOut {
  id: string;
  company_id: string;
  root_folder_id: string;
  label: string;
  entry_count: number;
  created_at: string;
  actor_id: string | null;
}

export interface GeneralDeletionBatchPage {
  items: GeneralDeletionBatchOut[];
  meta: PageMeta;
}
export interface EmployeeBranchAssignmentOut {
  id: string;
  employee_id: string;
  branch_id: string;
  is_primary: boolean;
  assigned_from: string;
  assigned_until: string | null;
  position: string | null;
  shift: string | null;
  is_active: boolean;
}

export interface DepartmentBranchAssignmentOut {
  id: string;
  department_id: string;
  branch_id: string;
  manager_employee_id: string | null;
  opened_at: string;
  closed_at: string | null;
  is_active: boolean;
}

export interface AuditLogOut {
  id: string;
  user_id: string | null;
  /** Nombre de usuario de quien hizo la acción. */
  user_username?: string | null;
  /** Nombre completo del empleado vinculado al usuario en la empresa del evento. */
  user_employee_name?: string | null;
  company_id: string | null;
  branch_id: string | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  ip_address: string | null;
  user_agent: string | null;
  status: string;
  metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogPage {
  items: AuditLogOut[];
  meta: PageMeta;
}

export interface CompanyOut {
  id: string;
  name: string;
  commercial_name: string;
  nit: string;
  nrc: string;
  commercial_line_1: string | null;
  commercial_line_2: string | null;
  commercial_line_3: string | null;
  address: string;
  department_id: string;
  municipality_id: string;
  district_id: string;
  phone: string | null;
  email: string | null;
  web_site: string | null;
  logo: string | null;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type MediaPurpose =
  | 'company_logo'
  | 'employee_avatar'
  | 'branch_image'
  | 'warehouse_image'
  | 'vehicle_image'
  | 'product_image'
  | 'supplier_logo'
  | 'supplier_contact_avatar';

export interface UploadedImage {
  assetId: string;
  url: string;
  publicId: string;
  width: number;
  height: number;
  bytes: number;
  format: string;
}

export interface BranchOut {
  id: string;
  company_id: string;
  is_headquarters: boolean;
  department_id: string;
  municipality_id: string;
  district_id: string;
  code: string;
  name: string;
  address: string;
  city: string;
  phone: string;
  manager: string;
  manager_employee_id: string | null;
  manager_initials: string;
  latitude: number | null;
  longitude: number | null;
  geofence_radius_m?: number;
  operational_status: 'active' | 'inactive' | 'maintenance';
  employees: number;
  warehouses: number;
  sales_this_month: number;
  trend: number[];
  opened_at: string;
  email?: string | null;
  description?: string | null;
  schedule?: { day: string; open: string | null; close: string | null }[];
  zone?: string | null;
  services?: string[];
  facilities?: string[];
  images?: { url: string; caption: string; public_id?: string }[];
  area?: number | null;
  area_built?: number | null;
  area_unbuilt?: number | null;
  floors?: number | null;
  parking?: number | null;
  people_capacity?: number | null;
  property_type?: string | null;
  offices?: number | null;
  meeting_rooms?: number | null;
  bathrooms?: number | null;
  accesses?: number | null;
  emergency_exits?: number | null;
  accessibility?: string[];
  construction_type?: string | null;
  construction_year?: number | null;
  building_condition?: string | null;
  cadastral_code?: string | null;
  permit_expiry?: string | null;
  lease_expiry?: string | null;
  landlord?: string | null;
  website?: string | null;
  cctv_cameras?: number | null;
  access_control?: string | null;
  has_alarm?: boolean;
  fire_system?: string[];
  has_backup_generator?: boolean;
  has_ups?: boolean;
  appraised_value?: number | null;
  monthly_maintenance?: number | null;
  last_renovation?: string | null;
  electrical_capacity_kva?: number | null;
  internet_provider?: string | null;
  internet_type?: string | null;
  water_source?: string | null;
  ac_system?: string | null;
  lighting?: string | null;
  exterior_material?: string | null;
  floor_material?: string | null;
  roof_capacity_kg_m2?: number | null;
  cleaning_provider?: string | null;
  last_inspection?: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface WarehouseOut {
  id: string;
  company_id: string;
  warehouse_category_id: string;
  code: string;
  name: string;
  description?: string | null;
  is_central: boolean;
  type: 'general' | 'cold_storage' | 'hazmat' | 'transit' | 'bonded' | 'automated';
  status: 'active' | 'maintenance' | 'inactive';
  location: string;
  /** branch: dentro de su sucursal; own: en otra dirección con coordenadas propias. */
  location_mode?: 'branch' | 'own';
  latitude?: number | null;
  longitude?: number | null;
  geofence_radius_m?: number | null;
  branch_id: string | null;
  branch_name: string;
  branch_address: string;
  area: number;
  height: number;
  length: number;
  width: number;
  shelves_total: number;
  shelves_occupied: number | null;
  certified_max_weight_kg: number | null;
  operational_max_weight_kg: number | null;
  certified_usable_volume_m3: number | null;
  operational_usable_volume_m3: number | null;
  capacity_profile:
    'general_mixed' | 'rack' | 'bulk_floor' | 'cold' | 'oversize_manual' | 'transit';
  capacity_enforcement_mode: 'disabled' | 'observe' | 'enforce';
  capacity_status:
    | 'not_configured'
    | 'incomplete'
    | 'available'
    | 'warning'
    | 'critical'
    | 'full'
    | 'over_operational'
    | 'over_certified';
  storage_eligible: boolean;
  usable_length_m: number | null;
  usable_width_m: number | null;
  usable_height_m: number | null;
  products: number | null;
  manager: string;
  manager_employee_id: string | null;
  manager_initials: string;
  operators: number;
  shifts: ('mañana' | 'tarde' | 'noche')[];
  total_skus: number;
  top_categories: string[];
  low_stock_items: number;
  expiring_items: number;
  inventory_value: number;
  inventory_turnover: number;
  last_movement: string;
  inbound_this_month: number;
  outbound_this_month: number;
  daily_movements_avg: number;
  trend: number[] | null;
  recent_movements: {
    id: string;
    date: string;
    type: 'inbound' | 'outbound' | 'transfer' | 'adjustment';
    product_sku: string;
    product_name: string;
    quantity: number;
    operator: string;
    reference: string;
  }[];
  top_products: {
    sku: string;
    name: string;
    category: string;
    quantity: number;
    unit: string;
    min_stock: number;
    max_stock: number;
    expiry_date: string | null;
  }[];
  cameras: number;
  access_control: 'biometrico' | 'tarjetas' | 'teclado' | 'doble_llave' | 'sin_control';
  has_alarm: boolean;
  fire_system: string[];
  last_security_audit: string;
  temperature_range: string;
  humidity_range: string;
  cooling:
    'industrial_ac' | 'refrigeracion' | 'ventilacion_natural' | 'mixto' | 'sin_climatizacion';
  has_ventilation: boolean;
  last_maintenance: string;
  next_maintenance: string;
  maintenance_notes: string;
  sanitary_permit: string | null;
  sanitary_permit_expiry: string | null;
  last_inspection: string;
  certifications: string[];
  images?: { url: string; caption: string; public_id?: string }[];
  created_at: string;
  updated_at: string | null;
}

export interface WarehouseListSummary {
  total_certified_max_weight_kg: number;
  total_operational_max_weight_kg: number;
  total_certified_usable_volume_m3: number;
  total_operational_usable_volume_m3: number;
  storage_eligible: number;
  capacity_configured: number;
  capacity_incomplete: number;
  total_products: number;
  active: number;
  maintenance: number;
  inactive: number;
  status_counts: Record<string, number>;
  branches: { id: string; name: string }[];
}

export interface WarehousePage {
  items: WarehouseOut[];
  meta: PageMeta;
  summary: WarehouseListSummary;
}

export interface WarehouseCategoryOut {
  id: string;
  company_id: string;
  name: string;
  description: string | null;
  is_active: boolean;
}

export interface TrackedPositionOut {
  latitude: number;
  longitude: number;
  speed_kmh: number;
  course: number;
  fix_time: string | null;
  address: string | null;
  ignition: boolean | null;
  battery_level: number | null;
}

export interface TrackedVehicleOut {
  id: string;
  code: string;
  plate: string;
  kind: string;
  brand: string;
  model: string;
  branch_id: string;
  branch_name: string;
  operational_status: string;
  driver_name: string | null;
  transfer_code: string | null;
  transfer_destination: string | null;
}

export interface TrackedDeviceOut {
  id: number;
  unique_id: string;
  name: string;
  status: 'online' | 'offline' | 'unknown';
  last_update: string | null;
  position: TrackedPositionOut | null;
  /** Vehículo de Flota vinculado al dispositivo. */
  vehicle: TrackedVehicleOut | null;
  /** GPS virtual de una sesión del simulador que reemplaza al real. */
  simulated?: boolean;
}

export type GeofenceShape =
  | { type: 'circle'; center: [number, number]; radius_m: number }
  | { type: 'polygon'; coordinates: [number, number][] };

export interface GeofenceOut {
  id: number;
  name: string;
  description: string | null;
  shape: GeofenceShape;
  speed_limit_kmh: number | null;
  /** null = aplica a toda la empresa. */
  branch_id?: string | null;
  branch_name?: string | null;
  can_manage?: boolean;
  /** Geocerca automática de una sucursal o almacén (solo lectura). */
  system?: boolean;
}

export interface SiteOut {
  kind: 'branch' | 'warehouse';
  id: string;
  name: string;
  code: string | null;
  address: string | null;
  latitude: number;
  longitude: number;
  radius_m: number;
  status: string;
  branch_id: string;
  branch_name: string;
  warehouses: {
    id: string;
    name: string;
    code: string | null;
    is_central: boolean;
    status: string;
  }[];
}

export interface SitesOut {
  sites: SiteOut[];
  missing: { kind: 'branch' | 'warehouse'; id: string; name: string }[];
  sync: {
    configured: boolean;
    synced_at: string | null;
    last_attempt_at: string | null;
    error: string | null;
  };
}

export interface GeofenceCreate {
  branch_id?: string | null;
  name: string;
  description?: string | null;
  shape: GeofenceShape;
  speed_limit_kmh?: number | null;
}

export interface TrackingEventOut {
  id: number;
  type: string;
  event_time: string | null;
  device_id: number;
  device_name: string;
  device_unique_id: string;
  geofence_id?: number | null;
  geofence_name: string | null;
  geofence_system?: boolean;
  simulated?: boolean;
  alarm: string | null;
  speed_kmh: number | null;
  latitude: number | null;
  longitude: number | null;
}

export interface TransferPlaceOut {
  warehouse_name: string;
  branch_name: string;
  latitude: number | null;
  longitude: number | null;
}

export interface TrackedTransferOut {
  id: string;
  code: string;
  status: string;
  dispatched_at: string | null;
  vehicle_code: string | null;
  vehicle_name: string | null;
  vehicle_plate?: string | null;
  driver_name?: string | null;
  origin: TransferPlaceOut;
  destination: TransferPlaceOut;
  /** El viaje se está leyendo desde una sesión del simulador. */
  simulated?: boolean;
}

export type TrackingAlertKind =
  'arrived' | 'delayed' | 'long_stop' | 'gps_lost' | 'off_route' | 'gps_silent';

export interface TrackingAlertOut {
  id: string;
  /** Exactamente uno: el traslado de la alerta o el vehículo que dejó de reportar. */
  transfer_id: string | null;
  vehicle_id?: string | null;
  transfer_code: string | null;
  vehicle_code: string | null;
  kind: TrackingAlertKind;
  severity: 'info' | 'warning' | 'critical';
  message: string;
  details: Record<string, unknown>;
  opened_at: string;
  last_seen_at: string;
  resolved_at: string | null;
  acknowledged_at: string | null;
  simulated?: boolean;
}

export interface TrackingAlertsOut {
  items: TrackingAlertOut[];
  unacknowledged: number;
  monitor_active: boolean;
}

export interface TransferTrackOut extends TrackedTransferOut {
  gps_configured: boolean;
  /** El recorrido viene de la copia guardada por el ERP al recibir el traslado. */
  track_stored?: boolean;
  alerts?: TrackingAlertOut[];
  device_found: boolean;
  route: {
    coordinates: [number, number][];
    distance_m: number;
    duration_s: number;
    source: 'osrm' | 'straight';
  } | null;
  trail: [number, number][];
  trail_matched: boolean;
  remaining_route: [number, number][];
  rerouted: boolean;
  position: {
    latitude: number;
    longitude: number;
    speed_kmh: number;
    course: number;
    fix_time: string | null;
  } | null;
  progress: number;
  remaining_m: number | null;
  eta: string | null;
  arrived: boolean;
  off_route: boolean;
  off_route_m: number;
}

export type SimulationMode = 'route' | 'joystick';
export type SimulationState = 'running' | 'paused' | 'arrived' | 'ended';
export type SimulationAction =
  | 'pause'
  | 'resume'
  | 'stop'
  | 'signal_loss'
  | 'signal_restore'
  | 'detour'
  | 'speed'
  | 'restart'
  | 'return'
  | 'outbound'
  | 'take_control';

export interface SimulatorVehicleOut {
  id: string;
  code: string;
  plate: string;
  kind: string;
  branch_id: string;
  branch_name: string;
  has_gps: boolean;
  transfer_id: string | null;
  transfer_code: string | null;
  start: [number, number] | null;
}

export interface SimulationOut {
  id: string;
  vehicle_id: string;
  vehicle_code: string;
  vehicle_plate: string;
  branch_id: string;
  transfer_id: string | null;
  transfer_code: string | null;
  traccar_device_id: number;
  mode: SimulationMode;
  state: SimulationState;
  route: [number, number][];
  /** Paradas planeadas; la primera es el punto inicial. */
  stops: [number, number][];
  /** `return` mientras vuelve al punto inicial. */
  leg: 'outbound' | 'return';
  route_length_m: number;
  progress_m: number;
  speed_kmh: number;
  current_speed_kmh: number;
  longitude: number;
  latitude: number;
  course: number;
  /** Cuándo midió el servidor `progress_m`: el mapa reproduce el avance entre mediciones. */
  advanced_at?: string | null;
  stop_until: string | null;
  signal_lost_until: string | null;
  last_report_at: string | null;
  started_at: string;
  started_by_name: string | null;
  can_control: boolean;
}

export interface SimulatorOut {
  enabled: boolean;
  /** Reloj del servidor, para alinear `advanced_at` con el del navegador. */
  server_time?: string | null;
  ready: boolean;
  can_simulate: boolean;
  vehicles: SimulatorVehicleOut[];
  sessions: SimulationOut[];
}

export interface SimulationCreate {
  vehicle_id: string;
  mode: SimulationMode;
  transfer_id?: string | null;
  waypoints?: [number, number][];
  start?: [number, number] | null;
  speed_kmh: number;
}

export interface SimulationDriveOut {
  longitude: number;
  latitude: number;
  snapped: boolean;
  reported: boolean;
}

export interface TrackingSnapshotOut {
  configured: boolean;
  devices: TrackedDeviceOut[];
  vehicles_total: number;
  vehicles_with_gps: number;
}

export interface DashboardSummary {
  active_users: number;
  employees: number;
  warehouses: number;
  events_today: number;
  branches: number;
  onboarding_progress: number;
  department_distribution: { label: string; value: number }[];
  activity_series: { date: string; value: number }[];
  team: { id: string; name: string; initials: string; department: string }[];
  recent_users: {
    id: string;
    name: string;
    initials: string;
    department: string;
    status: 'active' | 'inactive' | 'locked';
    created_at: string;
  }[];
}

export const api = {
  documents: {
    initiate: (data: DocumentUploadInput) =>
      apiFetch<DocumentUploadTicket>('/documents/library/uploads', {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    initiateGeneral: (folderId: string | null, data: DocumentUploadInput) =>
      apiFetch<DocumentUploadTicket>('/documents/library/uploads', {
        method: 'POST',
        body: JSON.stringify({ ...data, folder_id: folderId })
      }),
    initiateEmployee: (employeeId: string, data: DocumentUploadInput) =>
      apiFetch<DocumentUploadTicket>(`/employees/${employeeId}/documents/uploads`, {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    uploadDirect: async (
      ticket: DocumentUploadTicket,
      file: File,
      onProgress?: (progress: number) => void
    ): Promise<void> => {
      // XHR is used only for progress reporting; the signed URL remains the
      // sole destination and no application token is sent to object storage.
      await new Promise<void>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open(ticket.method, ticket.upload_url);
        for (const [key, value] of Object.entries(ticket.required_headers))
          xhr.setRequestHeader(key, value);
        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100));
        };
        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) resolve();
          else
            reject(
              new HttpError(
                'document_upload_failed',
                'No se pudo cargar el archivo al almacenamiento.',
                xhr.status
              )
            );
        };
        xhr.onerror = () =>
          reject(
            new HttpError(
              'document_upload_failed',
              'No se pudo cargar el archivo al almacenamiento.',
              0
            )
          );
        xhr.send(file);
      });
    },
    complete: (id: string, employeeId?: string) =>
      apiFetch<DocumentRecordOut>(
        employeeId
          ? `/employees/${employeeId}/documents/${id}/complete`
          : `/documents/library/${id}/complete`,
        { method: 'POST' }
      ),
    list: (
      params: {
        page?: number;
        size?: number;
        module?: 'general' | 'employees';
        category_id?: string;
        search?: string;
        status?: string;
        confidentiality?: 'internal' | 'restricted';
        expires_within_days?: number;
        include_versions?: boolean;
        signal?: AbortSignal;
      } = {}
    ) => {
      const sp = new URLSearchParams({
        page: String(params.page ?? 1),
        size: String(params.size ?? 24)
      });
      if (params.module) sp.set('module', params.module);
      if (params.category_id) sp.set('category_id', params.category_id);
      if (params.search) sp.set('search', params.search);
      if (params.status) sp.set('status', params.status);
      if (params.confidentiality) sp.set('confidentiality', params.confidentiality);
      if (params.expires_within_days !== undefined)
        sp.set('expires_within_days', String(params.expires_within_days));
      if (params.include_versions) sp.set('include_versions', 'true');
      return apiFetch<Page<DocumentRecordOut>>(`/documents/library?${sp}`, {
        signal: params.signal
      });
    },
    general: {
      list: (
        params: {
          folder_id?: string | null;
          search?: string;
          category_id?: string;
          status?: string;
          sort?: 'name' | 'updated' | 'size';
          page?: number;
          size?: number;
          signal?: AbortSignal;
        } = {}
      ) => {
        const sp = new URLSearchParams({
          page: String(params.page ?? 1),
          size: String(params.size ?? 50)
        });
        if (params.folder_id) sp.set('folder_id', params.folder_id);
        if (params.search) sp.set('search', params.search);
        if (params.category_id) sp.set('category_id', params.category_id);
        if (params.status) sp.set('status', params.status);
        if (params.sort) sp.set('sort', params.sort === 'updated' ? 'updated_at' : params.sort);
        return apiFetch<GeneralExplorerPage>('/documents/general?' + sp.toString(), {
          signal: params.signal
        });
      },
      createFolder: (data: { name: string; parent_id?: string | null }) =>
        apiFetch<GeneralFolderOut>('/documents/general/folders', {
          method: 'POST',
          body: JSON.stringify(data)
        }),
      renameFolder: (id: string, name: string) =>
        apiFetch<GeneralFolderOut>('/documents/general/folders/' + id, {
          method: 'PATCH',
          body: JSON.stringify({ name })
        }),
      moveFolder: (id: string, parentId: string | null) =>
        apiFetch<GeneralFolderOut>('/documents/general/folders/' + id + '/move', {
          method: 'POST',
          body: JSON.stringify({ parent_id: parentId })
        }),
      deleteFolder: (id: string) =>
        apiFetch<{ batch_id: string }>('/documents/general/folders/' + id, { method: 'DELETE' }),
      restoreFolder: (id: string) =>
        apiFetch<GeneralFolderOut>('/documents/general/folders/' + id + '/restore', {
          method: 'POST'
        }),
      renameFile: (id: string, name: string) =>
        apiFetch<GeneralFileOut>('/documents/general/files/' + id + '/name', {
          method: 'PATCH',
          body: JSON.stringify({ name })
        }),
      moveFile: (id: string, folderId: string | null) =>
        apiFetch<GeneralFileOut>('/documents/general/files/' + id + '/move', {
          method: 'POST',
          body: JSON.stringify({ parent_id: folderId })
        }),
      moveBatch: (
        items: Array<{ entry_id: string; kind: 'folder' | 'file' }>,
        parentId: string | null
      ) =>
        apiFetch<GeneralEntryOut[]>('/documents/general/move', {
          method: 'POST',
          body: JSON.stringify({ items, parent_id: parentId })
        }),
      prepareImport: (data: {
        parent_id: string | null;
        metadata: DocumentMetadataInput;
        items: GeneralImportManifestItemInput[];
      }) =>
        apiFetch<GeneralImportOut>('/documents/general/imports', {
          method: 'POST',
          body: JSON.stringify(data)
        }),
      getImport: (
        id: string,
        params: { page?: number; size?: number; signal?: AbortSignal } = {}
      ) => {
        const sp = new URLSearchParams({
          page: String(params.page ?? 1),
          size: String(params.size ?? 200)
        });
        return apiFetch<GeneralImportOut>('/documents/general/imports/' + id + '?' + sp, {
          signal: params.signal
        });
      },
      authorizeImportItem: (importId: string, itemId: string, checksum_sha256: string) =>
        apiFetch<GeneralImportTicketOut>(
          '/documents/general/imports/' + importId + '/items/' + itemId + '/ticket',
          {
            method: 'POST',
            body: JSON.stringify({ checksum_sha256 })
          }
        ),
      completeImportItem: (importId: string, itemId: string) =>
        apiFetch<GeneralImportItemOut>(
          '/documents/general/imports/' + importId + '/items/' + itemId + '/complete',
          {
            method: 'POST'
          }
        ),
      cancelImport: (id: string) =>
        apiFetch<GeneralImportOut>('/documents/general/imports/' + id + '/cancel', {
          method: 'POST'
        }),
      tree: (signal?: AbortSignal) =>
        apiFetch<GeneralFolderTreeOut>('/documents/general/folders/tree', { signal }),
      trash: {
        list: (
          params: { search?: string; page?: number; size?: number; signal?: AbortSignal } = {}
        ) => {
          const sp = new URLSearchParams({
            page: String(params.page ?? 1),
            size: String(params.size ?? 20)
          });
          if (params.search) sp.set('search', params.search);
          return apiFetch<GeneralDeletionBatchPage>('/documents/general/trash?' + sp.toString(), {
            signal: params.signal
          });
        },
        restore: (batchId: string) =>
          apiFetch<GeneralFolderOut>('/documents/general/trash/' + batchId + '/restore', {
            method: 'POST'
          })
      }
    },
    folders: (
      params: {
        parent?: DocumentFolderParent;
        employee_id?: string;
        search?: string;
        page?: number;
        size?: number;
        signal?: AbortSignal;
      } = {}
    ) => {
      const sp = new URLSearchParams({
        parent: params.parent ?? 'root',
        page: String(params.page ?? 1),
        size: String(params.size ?? 24)
      });
      if (params.employee_id) sp.set('employee_id', params.employee_id);
      if (params.search) sp.set('search', params.search);
      return apiFetch<DocumentFoldersPage>(`/documents/library/folders?${sp}`, {
        signal: params.signal
      });
    },
    employeeList: (
      employeeId: string,
      params: {
        page?: number;
        size?: number;
        category_id?: string;
        search?: string;
        status?: string;
        confidentiality?: 'internal' | 'restricted';
        expires_within_days?: number;
        include_versions?: boolean;
        signal?: AbortSignal;
      } = {}
    ) => {
      const sp = new URLSearchParams({
        page: String(params.page ?? 1),
        size: String(params.size ?? 24)
      });
      if (params.category_id) sp.set('category_id', params.category_id);
      if (params.search) sp.set('search', params.search);
      if (params.status) sp.set('status', params.status);
      if (params.confidentiality) sp.set('confidentiality', params.confidentiality);
      if (params.expires_within_days !== undefined)
        sp.set('expires_within_days', String(params.expires_within_days));
      if (params.include_versions) sp.set('include_versions', 'true');
      return apiFetch<Page<DocumentRecordOut>>(`/employees/${employeeId}/documents?${sp}`, {
        signal: params.signal
      });
    },
    categories: (module?: 'general' | 'employees', signal?: AbortSignal) =>
      apiFetch<DocumentCategoryOut[]>(
        `/documents/library/categories${module ? `?module=${module}` : ''}`,
        { signal }
      ),
    manageCategories: {
      list: (
        params: {
          module?: 'general' | 'employees';
          includeInactive?: boolean;
          group?: string;
          signal?: AbortSignal;
        } = {}
      ) => {
        const query = new URLSearchParams();
        if (params.module) query.set('module', params.module);
        if (params.includeInactive) query.set('include_inactive', 'true');
        if (params.group) query.set('group', params.group);
        return apiFetch<DocumentCategoryOut[]>(
          `/document-categories${query.toString() ? `?${query}` : ''}`,
          { signal: params.signal }
        );
      },
      create: (data: {
        module: 'general' | 'employees';
        code: string;
        name: string;
        group_name?: string;
        description?: string;
        sort_order?: number;
      }) =>
        apiFetch<DocumentCategoryOut>('/document-categories', {
          method: 'POST',
          body: JSON.stringify(data)
        }),
      update: (
        id: string,
        data: {
          name?: string;
          group_name?: string;
          description?: string;
          sort_order?: number;
          is_active?: boolean;
        }
      ) =>
        apiFetch<DocumentCategoryOut>(`/document-categories/${id}`, {
          method: 'PATCH',
          body: JSON.stringify(data)
        }),
      activate: (id: string) =>
        apiFetch<DocumentCategoryOut>(`/document-categories/${id}/activate`, { method: 'POST' }),
      deactivate: (id: string) =>
        apiFetch<DocumentCategoryOut>(`/document-categories/${id}/deactivate`, { method: 'POST' })
    },
    createCategory: (data: {
      module: 'general' | 'employees';
      code: string;
      name: string;
      group_name?: string;
      description?: string;
      sort_order?: number;
    }) =>
      apiFetch<DocumentCategoryOut>('/documents/library/categories', {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    updateCategory: (
      id: string,
      data: {
        name?: string;
        group_name?: string;
        description?: string;
        sort_order?: number;
        is_active?: boolean;
      }
    ) =>
      apiFetch<DocumentCategoryOut>(`/documents/library/categories/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(data)
      }),
    get: (id: string) => apiFetch<DocumentRecordOut>(`/documents/library/${id}`),
    getEmployee: (employeeId: string, id: string) =>
      apiFetch<DocumentRecordOut>(`/employees/${employeeId}/documents/${id}`),
    update: (id: string, data: DocumentMetadataInput) =>
      apiFetch<DocumentRecordOut>(`/documents/${id}/metadata`, {
        method: 'PATCH',
        body: JSON.stringify(data)
      }),
    updateEmployee: (employeeId: string, id: string, data: DocumentMetadataInput) =>
      apiFetch<DocumentRecordOut>(`/employees/${employeeId}/documents/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(data)
      }),
    versions: (id: string, employeeId?: string) =>
      apiFetch<DocumentRecordOut[]>(
        employeeId
          ? `/employees/${employeeId}/documents/${id}/versions`
          : `/documents/library/${id}/versions`
      ),
    downloadUrl: (id: string, variant: 'original' | 'ocr' = 'original', employeeId?: string) =>
      apiFetch<{ url: string; expires_at: string }>(
        employeeId
          ? `/employees/${employeeId}/documents/${id}/download-url?variant=${variant}`
          : `/documents/library/${id}/download-url?variant=${variant}`,
        { method: 'POST' }
      ),
    previewUrl: (id: string, employeeId?: string, variant: 'original' | 'ocr' = 'original') =>
      apiFetch<{ url: string; expires_at: string }>(
        employeeId
          ? `/employees/${employeeId}/documents/${id}/preview-url?variant=${variant}`
          : `/documents/library/${id}/preview-url?variant=${variant}`,
        { method: 'POST' }
      ),
    retryOcr: (id: string, employeeId?: string) =>
      apiFetch<DocumentRecordOut>(
        employeeId
          ? `/employees/${employeeId}/documents/${id}/ocr/retry`
          : `/documents/${id}/ocr/retry`,
        { method: 'POST' }
      ),
    replace: (id: string, data: DocumentUploadInput, employeeId?: string) =>
      apiFetch<DocumentUploadTicket>(
        employeeId
          ? `/employees/${employeeId}/documents/${id}/replace`
          : `/documents/library/${id}/replace`,
        { method: 'POST', body: JSON.stringify(data) }
      )
  },
  media: {
    uploadImage: async (
      file: File,
      purpose: MediaPurpose,
      companyId?: string | null
    ): Promise<UploadedImage> => {
      const signed = await apiFetch<{
        api_key: string;
        timestamp: number;
        signature: string;
        folder: string;
        public_id: string;
        upload_url: string;
        max_bytes: number;
        allowed_formats: string[];
      }>('/media/upload-signature', {
        method: 'POST',
        body: JSON.stringify({ company_id: companyId || null, purpose })
      });
      if (file.size > signed.max_bytes)
        throw new HttpError(
          'media_too_large',
          `La imagen supera el límite de ${Math.round(signed.max_bytes / 1048576)} MB.`,
          422
        );
      const extension = file.name.split('.').pop()?.toLowerCase() ?? '';
      if (!signed.allowed_formats.includes(extension))
        throw new HttpError('media_format_invalid', 'Use una imagen JPG, PNG o WebP.', 422);
      const form = new FormData();
      form.set('file', file);
      form.set('api_key', signed.api_key);
      form.set('timestamp', String(signed.timestamp));
      form.set('signature', signed.signature);
      form.set('folder', signed.folder);
      form.set('public_id', signed.public_id);
      const response = await fetch(signed.upload_url, { method: 'POST', body: form });
      if (!response.ok)
        throw new HttpError(
          'cloudinary_upload_failed',
          'Cloudinary no pudo cargar la imagen.',
          response.status
        );
      const result = (await response.json()) as {
        secure_url: string;
        public_id: string;
        width: number;
        height: number;
        bytes: number;
        format: string;
      };
      const confirmed = await apiFetch<{ id: string; url: string; public_id: string }>(
        '/media/confirm',
        {
          method: 'POST',
          body: JSON.stringify({
            company_id: companyId || null,
            purpose,
            public_id: result.public_id,
            secure_url: result.secure_url,
            format: result.format,
            bytes: result.bytes,
            width: result.width,
            height: result.height
          })
        }
      );
      return {
        assetId: confirmed.id,
        url: result.secure_url,
        publicId: result.public_id,
        width: result.width,
        height: result.height,
        bytes: result.bytes,
        format: result.format
      };
    },
    deleteImage: (companyId: string, publicId: string) =>
      apiFetch<{ message: string; code: string }>('/media/delete', {
        method: 'POST',
        body: JSON.stringify({ company_id: companyId, public_id: publicId })
      }),
    deleteImageByUrl: (companyId: string, secureUrl: string) =>
      apiFetch<{ message: string; code: string }>('/media/delete', {
        method: 'POST',
        body: JSON.stringify({ company_id: companyId, secure_url: secureUrl })
      })
  },
  auth: {
    login: (login: string, password: string) =>
      apiFetch<TokenResponse>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ login, password }),
        noAuth: true
      }),
    refresh: () =>
      apiFetch<TokenResponse>('/auth/refresh', {
        method: 'POST',
        noAuth: true,
        noRefresh: true
      }),
    logout: () =>
      apiFetch<{ message: string; code: string }>('/auth/logout', {
        method: 'POST'
      }),
    me: () => apiFetch<UserOut>('/auth/me'),
    myPermissions: () => apiFetch<EffectivePermissions>('/auth/me/permissions')
  },
  roles: {
    list: (
      params: {
        page?: number;
        size?: number;
        search?: string;
        isSystem?: boolean;
        module?: string;
        signal?: AbortSignal;
      } = {}
    ) => {
      const query = new URLSearchParams({
        page: String(params.page ?? 1),
        size: String(params.size ?? 12)
      });
      if (params.search) query.set('search', params.search);
      if (params.isSystem !== undefined) query.set('is_system', String(params.isSystem));
      if (params.module) query.set('module', params.module);
      return apiFetch<Page<RoleWithPermissions>>(`/roles?${query}`, { signal: params.signal });
    },
    catalogue: (signal?: AbortSignal) =>
      apiFetch<RoleWithPermissions[]>('/roles/catalogue', { signal }),
    listPermissions: () => apiFetch<PermissionOut[]>('/roles/permissions'),
    get: (id: string) => apiFetch<RoleWithPermissions>(`/roles/${id}`),
    create: (data: { name: string; description?: string }) =>
      apiFetch<RoleOut>('/roles', { method: 'POST', body: JSON.stringify(data) }),
    duplicate: (id: string, data: { name: string; description?: string }) =>
      apiFetch<RoleWithPermissions>(`/roles/${id}/duplicate`, {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    update: (id: string, data: { name?: string; description?: string }) =>
      apiFetch<RoleOut>(`/roles/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
    delete: (id: string) =>
      apiFetch<{ message: string; code: string }>(`/roles/${id}`, { method: 'DELETE' }),
    setPermissions: (id: string, permissionCodes: string[]) =>
      apiFetch<RoleWithPermissions>(`/roles/${id}/permissions`, {
        method: 'PUT',
        body: JSON.stringify({ permission_codes: permissionCodes })
      }),
    assign: (userId: string, roleId: string) =>
      apiFetch<{ message: string; code: string }>('/roles/assign', {
        method: 'POST',
        body: JSON.stringify({ user_id: userId, role_id: roleId })
      }),
    revoke: (userId: string, roleId: string) =>
      apiFetch<{ message: string; code: string }>('/roles/revoke', {
        method: 'POST',
        body: JSON.stringify({ user_id: userId, role_id: roleId })
      }),
    userRoles: (userId: string) => apiFetch<RoleOut[]>(`/roles/users/${userId}/roles`),
    createPermission: (data: { code: string; description?: string; module?: string }) =>
      apiFetch<PermissionOut>('/roles/permissions', {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    updatePermission: (
      id: string,
      data: { code?: string; description?: string; module?: string }
    ) =>
      apiFetch<PermissionOut>(`/roles/permissions/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(data)
      }),
    deletePermission: (id: string) =>
      apiFetch<{ message: string; code: string }>(`/roles/permissions/${id}`, {
        method: 'DELETE'
      })
  },
  users: {
    list: (
      params: {
        page?: number;
        size?: number;
        search?: string;
        status?: UserStatusFilter;
        signal?: AbortSignal;
      } = {}
    ) => {
      const qs = buildUserListQuery(params, { companyId: company.id, branchId: branch.id });
      return apiFetch<Page<UserOut>>(`/users${qs ? `?${qs}` : ''}`, { signal: params.signal });
    },
    rolesBatch: (userIds: string[], signal?: AbortSignal) => {
      const sp = new URLSearchParams();
      userIds.forEach((id) => sp.append('user_ids', id));
      if (company.id) sp.set('company_id', company.id);
      if (branch.id) sp.set('branch_id', branch.id);
      return apiFetch<Record<string, RoleOut[]>>(`/users/batch/roles?${sp.toString()}`, {
        signal
      });
    },
    get: (id: string) => apiFetch<UserOut>(`/users/${id}`),
    create: (data: {
      username: string;
      email: string;
      password: string;
      is_superuser?: boolean;
      employee_id?: string;
      role_ids?: string[];
    }) =>
      apiFetch<UserOut>('/users', {
        method: 'POST',
        body: JSON.stringify({ ...data, company_id: company.id })
      }),
    update: (id: string, data: { is_active?: boolean; is_superuser?: boolean }) =>
      apiFetch<UserOut>(`/users/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
    forcePasswordReset: (id: string, newPassword: string) =>
      apiFetch<{ message: string; code: string }>(`/users/${id}/force-password-reset`, {
        method: 'POST',
        body: JSON.stringify({ new_password: newPassword })
      }),
    unlock: (id: string) =>
      apiFetch<{ message: string; code: string }>(`/users/${id}/unlock`, { method: 'POST' }),
    deactivate: (id: string) =>
      apiFetch<{ message: string; code: string }>(`/users/${id}`, { method: 'DELETE' }),
    branchAccess: (userId: string) =>
      apiFetch<OperationalContext>(`/users/${userId}/companies/${company.id}/branch-access`),
    setBranchAccess: (
      userId: string,
      data: { access_all_branches: boolean; branch_ids: string[]; default_branch_id: string | null }
    ) =>
      apiFetch<OperationalContext>(`/users/${userId}/companies/${company.id}/branch-access`, {
        method: 'PUT',
        body: JSON.stringify(data)
      })
  },
  health: {
    live: () =>
      apiFetch<HealthReport>(`${getApiBaseUrl()}/health/live`, {
        noAuth: true,
        noRefresh: true
      })
  },
  departments: {
    list: (
      params: {
        page?: number;
        size?: number;
        search?: string;
        level?: 'root' | 'child';
        signal?: AbortSignal;
      } = {}
    ) => {
      const query = new URLSearchParams({
        company_id: company.id ?? '',
        page: String(params.page ?? 1),
        size: String(params.size ?? 12)
      });
      if (params.search) query.set('search', params.search);
      if (params.level) query.set('level', params.level);
      return apiFetch<Page<DepartmentOut>>(`/departments?${query}`, { signal: params.signal });
    },
    catalogue: (signal?: AbortSignal) =>
      apiFetch<DepartmentOut[]>(`/departments/catalogue?company_id=${company.id ?? ''}`, {
        signal
      }),
    get: (id: string) => apiFetch<DepartmentOut>(`/departments/${id}`),
    create: (data: { name: string; description?: string; parent_department_id?: string }) =>
      apiFetch<DepartmentOut>('/departments', {
        method: 'POST',
        body: JSON.stringify({ ...data, company_id: company.id })
      }),
    update: (
      id: string,
      data: { name?: string; description?: string; parent_department_id?: string }
    ) =>
      apiFetch<DepartmentOut>(`/departments/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(data)
      }),
    delete: (id: string) =>
      apiFetch<{ message: string; code: string }>(`/departments/${id}`, { method: 'DELETE' })
  },
  employees: {
    list: (
      params: {
        page?: number;
        size?: number;
        search?: string;
        department_id?: string;
        status?: string;
        branch_id?: string;
        signal?: AbortSignal;
      } = {}
    ) => {
      const sp = new URLSearchParams();
      if (params.page) sp.set('page', String(params.page));
      if (params.size) sp.set('size', String(params.size));
      if (params.search) sp.set('search', params.search);
      if (params.department_id) sp.set('department_id', params.department_id);
      if (params.status) sp.set('status', params.status);
      if (company.id) sp.set('company_id', company.id);
      if (params.branch_id ?? branch.id) sp.set('branch_id', params.branch_id ?? branch.id ?? '');
      const qs = sp.toString();
      return apiFetch<Page<EmployeeOut>>(`/employees${qs ? `?${qs}` : ''}`, {
        signal: params.signal
      });
    },
    stats: () =>
      apiFetch<{
        total: number;
        active: number;
        inactive: number;
        on_leave: number;
        terminated: number;
        linked_to_user: number;
      }>(
        `/employees/stats?company_id=${company.id ?? ''}${branch.id ? `&branch_id=${branch.id}` : ''}`
      ),
    get: (id: string) =>
      apiFetch<EmployeeOut>(`/employees/${id}${branch.id ? `?branch_id=${branch.id}` : ''}`),
    create: (data: Record<string, unknown>) =>
      apiFetch<EmployeeOut>('/employees', {
        method: 'POST',
        body: JSON.stringify({ ...data, company_id: company.id })
      }),
    update: (id: string, data: Record<string, unknown>) =>
      apiFetch<EmployeeOut>(`/employees/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
    delete: (id: string) =>
      apiFetch<{ message: string; code: string }>(`/employees/${id}`, { method: 'DELETE' })
  },
  workforce: {
    employeeAssignments: (employeeId: string) =>
      apiFetch<EmployeeBranchAssignmentOut[]>(`/employees/${employeeId}/branch-assignments`),
    assignEmployee: (data: {
      employee_id: string;
      branch_id: string;
      is_primary?: boolean;
      assigned_from?: string;
      position?: string;
      shift?: string;
    }) =>
      apiFetch<EmployeeBranchAssignmentOut>('/employee-branch-assignments', {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    endEmployeeAssignment: (id: string) =>
      apiFetch<EmployeeBranchAssignmentOut>(`/employee-branch-assignments/${id}/end`, {
        method: 'POST'
      }),
    departmentAssignments: (departmentId: string) =>
      apiFetch<DepartmentBranchAssignmentOut[]>(`/departments/${departmentId}/branch-assignments`),
    enableDepartment: (data: {
      department_id: string;
      branch_id: string;
      manager_employee_id?: string;
    }) =>
      apiFetch<DepartmentBranchAssignmentOut>('/department-branch-assignments', {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    endDepartmentAssignment: (id: string) =>
      apiFetch<DepartmentBranchAssignmentOut>(`/department-branch-assignments/${id}/end`, {
        method: 'POST'
      })
  },
  audit: {
    list: (
      params: {
        page?: number;
        size?: number;
        user_id?: string;
        action?: string;
        resource_type?: string;
        status?: string;
        start_date?: string;
        end_date?: string;
        signal?: AbortSignal;
      } = {}
    ) => {
      const sp = new URLSearchParams();
      if (params.page) sp.set('page', String(params.page));
      if (params.size) sp.set('size', String(params.size));
      if (params.user_id) sp.set('user_id', params.user_id);
      if (params.action) sp.set('action', params.action);
      if (params.resource_type) sp.set('resource_type', params.resource_type);
      if (params.status) sp.set('status', params.status);
      if (params.start_date) sp.set('start_date', params.start_date);
      if (params.end_date) sp.set('end_date', params.end_date);
      if (company.id) sp.set('company_id', company.id);
      if (branch.id) sp.set('branch_id', branch.id);
      const qs = sp.toString();
      return apiFetch<AuditLogPage>(`/audit-logs${qs ? `?${qs}` : ''}`, {
        signal: params.signal
      });
    },
    get: (id: string) => apiFetch<AuditLogOut>(`/audit-logs/${id}`),
    exportCsv: (
      params: {
        user_id?: string;
        action?: string;
        resource_type?: string;
        start_date?: string;
        end_date?: string;
      } = {}
    ) => {
      const sp = new URLSearchParams();
      for (const [key, value] of Object.entries(params)) {
        if (value) sp.set(key, value);
      }
      if (company.id) sp.set('company_id', company.id);
      if (branch.id) sp.set('branch_id', branch.id);
      const qs = sp.toString();
      return apiDownload(`/audit-logs/export${qs ? `?${qs}` : ''}`);
    }
  },
  geography: {
    departments: () => apiFetch<{ id: string; name: string }[]>('/geographic-departments'),
    municipalities: (departmentId?: string) =>
      apiFetch<{ id: string; department_id: string; name: string }[]>(
        `/municipalities${departmentId ? `?department_id=${departmentId}` : ''}`
      ),
    districts: (municipalityId?: string) =>
      apiFetch<{ id: string; municipality_id: string; name: string }[]>(
        `/districts${municipalityId ? `?municipality_id=${municipalityId}` : ''}`
      )
  },
  companies: {
    accessible: () => apiFetch<CompanyOut[]>('/companies/accessible'),
    list: () => apiFetch<CompanyOut[]>('/companies'),
    get: (id: string) => apiFetch<CompanyOut>(`/companies/${id}`),
    create: (data: Record<string, unknown>) =>
      apiFetch<CompanyOut>('/companies', { method: 'POST', body: JSON.stringify(data) }),
    update: (id: string, data: Record<string, unknown>) =>
      apiFetch<CompanyOut>(`/companies/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
    activate: (id: string) => apiFetch<CompanyOut>(`/companies/${id}/activate`, { method: 'POST' }),
    deactivate: (id: string) =>
      apiFetch<CompanyOut>(`/companies/${id}/deactivate`, { method: 'POST' })
  },
  operationalContext: {
    get: (companyId: string) => apiFetch<OperationalContext>(`/operational-contexts/${companyId}`),
    select: (companyId: string, branchId: string | null) =>
      apiFetch<OperationalContext>(`/operational-contexts/${companyId}/preference`, {
        method: 'PATCH',
        body: JSON.stringify({ branch_id: branchId })
      })
  },
  dashboard: {
    summary: (signal?: AbortSignal) => {
      const sp = new URLSearchParams();
      if (company.id) sp.set('company_id', company.id);
      if (branch.id) sp.set('branch_id', branch.id);
      return apiFetch<DashboardSummary>(`/dashboard/summary?${sp.toString()}`, { signal });
    }
  },
  tracking: {
    // La empresa viaja en X-Company-ID; el alcance por sucursal lo decide el servidor.
    positions: (signal?: AbortSignal) =>
      apiFetch<TrackingSnapshotOut>(
        `/tracking/positions${branch.id ? `?branch_id=${branch.id}` : ''}`,
        { signal }
      ),
    geofences: (signal?: AbortSignal) => apiFetch<GeofenceOut[]>('/tracking/geofences', { signal }),
    sites: (signal?: AbortSignal) => apiFetch<SitesOut>('/tracking/sites', { signal }),
    alerts: (state: 'open' | 'recent' = 'open', signal?: AbortSignal) =>
      apiFetch<TrackingAlertsOut>(`/tracking/alerts?state=${state}`, { signal }),
    acknowledgeAlert: (id: string) =>
      apiFetch<TrackingAlertOut>(`/tracking/alerts/${id}/acknowledge`, { method: 'POST' }),
    syncSites: () => apiFetch<SitesOut>('/tracking/sites/sync', { method: 'POST' }),
    createGeofence: (data: GeofenceCreate) =>
      apiFetch<GeofenceOut>('/tracking/geofences', {
        method: 'POST',
        body: JSON.stringify(data)
      }),
    deleteGeofence: (id: number) =>
      apiFetch<void>(`/tracking/geofences/${id}`, { method: 'DELETE' }),
    transfers: (signal?: AbortSignal) =>
      apiFetch<TrackedTransferOut[]>('/tracking/transfers', { signal }),
    transferTrack: (id: string, signal?: AbortSignal) =>
      apiFetch<TransferTrackOut>(`/tracking/transfers/${id}`, { signal }),
    route: (from: [number, number], to: [number, number], signal?: AbortSignal) =>
      apiFetch<NonNullable<TransferTrackOut['route']>>(
        `/tracking/route?${new URLSearchParams({
          from_lng: String(from[0]),
          from_lat: String(from[1]),
          to_lng: String(to[0]),
          to_lat: String(to[1])
        }).toString()}`,
        { signal }
      ),
    events: (hours = 24, signal?: AbortSignal) =>
      apiFetch<TrackingEventOut[]>(
        `/tracking/events?hours=${hours}${branch.id ? `&branch_id=${branch.id}` : ''}`,
        { signal }
      ),
    // Herramientas de simulación (solo si el servidor las habilita; nunca en producción).
    simulator: {
      state: (signal?: AbortSignal) => apiFetch<SimulatorOut>('/tracking/simulator', { signal }),
      start: (data: SimulationCreate) =>
        apiFetch<SimulationOut>('/tracking/simulator/sessions', {
          method: 'POST',
          body: JSON.stringify(data)
        }),
      control: (
        id: string,
        action: SimulationAction,
        extra: { minutes?: number; speed_kmh?: number } = {}
      ) =>
        apiFetch<SimulationOut>(`/tracking/simulator/sessions/${id}/control`, {
          method: 'POST',
          body: JSON.stringify({ action, ...extra })
        }),
      drive: (
        id: string,
        data: {
          latitude: number;
          longitude: number;
          course: number;
          speed_kmh: number;
          snap: boolean;
        }
      ) =>
        apiFetch<SimulationDriveOut>(`/tracking/simulator/sessions/${id}/drive`, {
          method: 'POST',
          body: JSON.stringify(data)
        }),
      end: (id: string) =>
        apiFetch<void>(`/tracking/simulator/sessions/${id}`, { method: 'DELETE' })
    }
  },
  branches: {
    list: (signal?: AbortSignal) =>
      apiFetch<BranchOut[]>(`/branches?company_id=${company.id ?? ''}`, { signal }),
    get: (id: string) => apiFetch<BranchOut>(`/branches/${id}`),
    create: (data: Record<string, unknown>) =>
      apiFetch<BranchOut>('/branches', { method: 'POST', body: JSON.stringify(data) }),
    update: (id: string, data: Record<string, unknown>) =>
      apiFetch<BranchOut>(`/branches/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
    activate: (id: string) => apiFetch<BranchOut>(`/branches/${id}/activate`, { method: 'POST' }),
    deactivate: (id: string) =>
      apiFetch<BranchOut>(`/branches/${id}/deactivate`, { method: 'POST' })
  },
  warehouseCategories: {
    list: (
      params: { page?: number; size?: number; search?: string; signal?: AbortSignal } = {}
    ) => {
      const query = new URLSearchParams({
        company_id: company.id ?? '',
        page: String(params.page ?? 1),
        size: String(params.size ?? 12)
      });
      if (params.search) query.set('search', params.search);
      return apiFetch<Page<WarehouseCategoryOut>>(`/warehouse-categories?${query}`, {
        signal: params.signal
      });
    },
    catalogue: (signal?: AbortSignal) =>
      apiFetch<WarehouseCategoryOut[]>(
        `/warehouse-categories/catalogue?company_id=${company.id ?? ''}`,
        { signal }
      ),
    create: (data: Record<string, unknown>) =>
      apiFetch('/warehouse-categories', {
        method: 'POST',
        body: JSON.stringify({ ...data, company_id: company.id })
      }),
    update: (id: string, data: Record<string, unknown>) =>
      apiFetch(`/warehouse-categories/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ ...data, company_id: company.id })
      }),
    activate: (id: string) => apiFetch(`/warehouse-categories/${id}/activate`, { method: 'POST' }),
    deactivate: (id: string) =>
      apiFetch(`/warehouse-categories/${id}/deactivate`, { method: 'POST' })
  },
  warehouses: {
    list: (
      params: {
        branch_id?: string;
        page?: number;
        size?: number;
        search?: string;
        status?: string;
        sort?: 'name' | 'movement';
        signal?: AbortSignal;
      } = {}
    ) => {
      const sp = new URLSearchParams();
      if (params.branch_id ?? branch.id) sp.set('branch_id', params.branch_id ?? branch.id ?? '');
      if (company.id) sp.set('company_id', company.id);
      sp.set('page', String(params.page ?? 1));
      sp.set('size', String(params.size ?? 9));
      if (params.search) sp.set('search', params.search);
      if (params.status) sp.set('status', params.status);
      if (params.sort) sp.set('sort', params.sort);
      const qs = sp.toString();
      return apiFetch<WarehousePage>(`/warehouses${qs ? `?${qs}` : ''}`, {
        signal: params.signal
      });
    },
    catalogue: (
      params: {
        branch_id?: string;
        include_company_central?: boolean;
        signal?: AbortSignal;
      } = {}
    ) => {
      const sp = new URLSearchParams();
      if (params.branch_id ?? branch.id) sp.set('branch_id', params.branch_id ?? branch.id ?? '');
      if (params.include_company_central) sp.set('include_company_central', 'true');
      if (company.id) sp.set('company_id', company.id);
      return apiFetch<WarehouseOut[]>(`/warehouses/catalogue?${sp}`, { signal: params.signal });
    },
    get: (id: string) => apiFetch<WarehouseOut>(`/warehouses/${id}`),
    create: (data: Record<string, unknown>) =>
      apiFetch<WarehouseOut>('/warehouses', { method: 'POST', body: JSON.stringify(data) }),
    update: (id: string, data: Record<string, unknown>) =>
      apiFetch<WarehouseOut>(`/warehouses/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
    activate: (id: string) =>
      apiFetch<WarehouseOut>(`/warehouses/${id}/activate`, { method: 'POST' }),
    deactivate: (id: string) =>
      apiFetch<WarehouseOut>(`/warehouses/${id}/deactivate`, { method: 'POST' })
  },
  locations: {
    list: (warehouseId: string) =>
      apiFetch<Record<string, unknown>[]>(`/locations?warehouse_id=${warehouseId}`),
    create: (data: Record<string, unknown>) =>
      apiFetch('/locations', { method: 'POST', body: JSON.stringify(data) }),
    update: (id: string, data: Record<string, unknown>) =>
      apiFetch(`/locations/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
    activate: (id: string) => apiFetch(`/locations/${id}/activate`, { method: 'POST' }),
    deactivate: (id: string) => apiFetch(`/locations/${id}/deactivate`, { method: 'POST' })
  },
  lifecycle: {
    list: (
      params: {
        page?: number;
        size?: number;
        resource?: string;
        search?: string;
        signal?: AbortSignal;
      } = {}
    ) => {
      const query = new URLSearchParams({
        page: String(params.page ?? 1),
        size: String(params.size ?? 20)
      });
      if (params.resource) query.set('resource', params.resource);
      if (params.search) query.set('search', params.search);
      return apiFetch<Page<DeletedRecordOut>>(`/lifecycle/trash?${query}`, {
        signal: params.signal
      });
    },
    delete: (resource: string, recordId: string, reason: string) =>
      apiFetch<DeletedRecordOut>(`/lifecycle/${resource}/${recordId}`, {
        method: 'DELETE',
        body: JSON.stringify({ reason })
      }),
    restore: (resource: string, recordId: string) =>
      apiFetch<DeletedRecordOut>(`/lifecycle/${resource}/${recordId}/restore`, {
        method: 'POST'
      })
  }
};
