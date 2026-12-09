export interface BranchImage {
  url: string;
  caption: string;
  public_id?: string;
}
export interface ScheduleDay {
  day: string;
  open: string | null;
  close: string | null;
}
export interface Branch {
  id: string;
  isHeadquarters: boolean;
  companyId?: string;
  departmentId?: string;
  municipalityId?: string;
  districtId?: string;
  code: string;
  name: string;
  address: string;
  city: string;
  phone: string;
  email: string;
  manager: string;
  managerEmployeeId?: string | null;
  managerInitials: string;
  lat: number | null;
  lng: number | null;
  /** Radio de la geocerca automática de llegada/salida en Seguimiento. */
  geofenceRadiusM?: number;
  status: 'active' | 'inactive' | 'maintenance';
  employees: number;
  warehouses: number;
  openedAt: string;
  area: number;
  areaBuilt: number;
  areaUnbuilt: number;
  floors: number;
  parking: number;
  capacity: number;
  propertyType: 'propio' | 'alquilado' | 'arrendado' | 'cedido' | null;
  areaAvailable: number;
  buildingAge: number;
  offices: number;
  meetingRooms: number;
  bathrooms: number;
  accesses: number;
  emergencyExits: number;
  accessibility: string[];
  constructionType: 'concreto' | 'metalico' | 'mixto' | 'prefabricado' | null;
  constructionYear: number;
  condition: 'excelente' | 'bueno' | 'regular' | 'malo' | null;
  appraisedValue: number;
  monthlyMaintenance: number;
  lastRenovation: string;
  electricalCapacityKVA: number;
  internetProvider: string;
  internetType: 'fibra' | 'adsl' | 'satelital' | '4g' | null;
  waterSource: 'red_publica' | 'pozo' | 'cisterna' | 'mixta' | null;
  acSystem: 'central' | 'individual' | 'mini_split' | 'mixto' | 'sin_ac' | null;
  lighting: 'led' | 'fluorescente' | 'mixta' | null;
  cctvCameras: number;
  accessControl: 'biometrico' | 'tarjetas' | 'teclado' | 'sin_control' | null;
  fireSystem: string[];
  hasAlarm: boolean;
  exteriorMaterial: 'cristal' | 'alucobond' | 'concreto' | 'mixta' | null;
  floorMaterial: 'porcelanato' | 'ceramico' | 'epoxico' | 'concreto_pulido' | 'cemento' | null;
  roofCapacityKgM2: number;
  hasBackupGenerator: boolean;
  hasUPS: boolean;
  cleaningProvider: string;
  cadastralCode: string;
  permitExpiry: string;
  leaseExpiry: string | null;
  landlord: string | null;
  schedule: string;
  scheduleDetail: ScheduleDay[];
  zone: string;
  services: string[];
  facilities: string[];
  lastInspection: string;
  website: string;
  description: string;
  images: BranchImage[];
}
export const STATUS_MAP: Record<
  string,
  { label: string; variant: 'success' | 'neutral' | 'warning' }
> = {
  active: { label: 'Activa', variant: 'success' },
  inactive: { label: 'Inactiva', variant: 'neutral' },
  maintenance: { label: 'Mantenimiento', variant: 'warning' }
};
