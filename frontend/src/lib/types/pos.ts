/** Punto de venta: cajas, turnos, efectivo, arqueo y depósitos (V6a). Montos como texto decimal. */

export type ShiftStatus = 'open' | 'counted' | 'recount' | 'closed';
export type MovementKind = 'cash_in' | 'cash_out' | 'safe_drop';
export type DenominationForm = 'coin' | 'bill';

export interface PosPerson {
  id: string;
  name: string;
}

export interface PosRegister {
  id: string;
  branch_id: string;
  branch_name: string;
  establishment_code: string;
  point_of_sale_id: string;
  point_of_sale_code: string;
  code: string;
  name: string;
  opening_float: string;
  cash_out_approval_threshold: string;
  cash_drawer_limit: string | null;
  is_active: boolean;
  version: number;
  created_at: string;
  updated_at: string;
  unclosed_shift_id: string | null;
  unclosed_shift_cashier: string | null;
  has_shifts: boolean;
}

export interface PosRegisterInput {
  code: string;
  name: string;
  opening_float: string;
  cash_out_approval_threshold: string;
  cash_drawer_limit: string | null;
  is_active: boolean;
}

export interface PointOfSaleOption {
  id: string;
  code: string;
  name: string;
  establishment_code: string;
  branch_id: string;
  branch_name: string;
  available: boolean;
  unavailable_reason: string | null;
}

export interface DenominationLine {
  form: DenominationForm;
  denomination: string;
  quantity: number;
}

export interface DenominationCountOut extends DenominationLine {
  amount: string;
}

export interface SupervisorApproval {
  supervisor_id: string;
  pin: string;
}

export interface PosShift {
  id: string;
  number: number;
  code: string;
  branch_id: string;
  branch_name: string;
  register_id: string;
  register_code: string;
  register_name: string;
  cashier: PosPerson;
  status: ShiftStatus;
  opening_float: string;
  opened_at: string;
  counted_at: string | null;
  recount_reason: string | null;
  closed_at: string | null;
  approved_by: PosPerson | null;
  approval_notes: string | null;
  counted_cash: string | null;
  declared_card: string | null;
  declared_transfer: string | null;
  expected_cash: string | null;
  cash_difference: string | null;
  expected_card: string | null;
  expected_transfer: string | null;
  retained_float: string | null;
  cash_to_deposit: string | null;
  deposit_id: string | null;
  deposit_number: number | null;
  version: number;
  amounts_visible: boolean;
}

export interface PosMovement {
  id: string;
  kind: MovementKind;
  amount: string;
  reason: string;
  reference: string | null;
  authorized_by: PosPerson | null;
  created_by: PosPerson;
  created_at: string;
}

export interface PosCount {
  id: string;
  kind: 'opening' | 'closing';
  sequence: number;
  cash_total: string;
  card_total: string | null;
  transfer_total: string | null;
  notes: string | null;
  counted_by: PosPerson;
  counted_at: string;
  denominations: DenominationCountOut[];
}

export interface PosShiftTotals {
  opening_float: string;
  cash_in: string;
  cash_out: string;
  safe_drops: string;
  cash_sales: string;
  cash_refunds: string;
  card_sales: string;
  card_refunds: string;
  transfer_sales: string;
  transfer_refunds: string;
  expected_cash: string;
  expected_card: string;
  expected_transfer: string;
}

export interface PosShiftDetail {
  shift: PosShift;
  register_detail: PosRegister;
  movements: PosMovement[];
  counts: PosCount[];
  totals: PosShiftTotals | null;
  drawer_limit_reached: boolean;
}

export interface PosShiftPage {
  items: PosShift[];
  total: number;
  limit: number;
  offset: number;
}

export interface PosMe {
  user: PosPerson;
  shift: PosShift | null;
  has_pin: boolean;
  can_supervise: boolean;
}

export interface DepositShift {
  shift_id: string;
  shift_number: number;
  shift_code: string;
  register_code: string;
  cashier_name: string;
  closed_at: string | null;
  amount: string;
}

export interface PosDeposit {
  id: string;
  number: number;
  code: string;
  branch_id: string;
  branch_name: string;
  deposited_on: string;
  bank_name: string;
  account_reference: string;
  slip_number: string;
  expected_amount: string;
  deposited_amount: string;
  difference: string;
  notes: string | null;
  created_by_name: string;
  created_at: string;
  shifts: DepositShift[];
}

export interface PosDepositInput {
  branch_id: string;
  shift_ids: string[];
  deposited_on: string;
  bank_name: string;
  account_reference: string;
  slip_number: string;
  deposited_amount: string;
  notes: string | null;
  idempotency_key: string;
}

// --- vitrina (V6b) ---------------------------------------------------------------------------

export interface PosShowcase {
  id: string;
  branch_id: string;
  branch_name: string;
  warehouse_id: string;
  warehouse_name: string;
  location_id: string;
  location_code: string;
  created_at: string;
}

export interface ShowcaseUnit {
  handling_unit_id: string;
  code: string;
  quantity: string;
  lot_code: string | null;
  expiry_date: string | null;
  opened_at: string | null;
  expired: boolean;
}

export interface ShowcaseStock {
  inventory_item_id: string;
  product_name: string;
  sku: string;
  unit_symbol: string;
  quantity: string;
  sellable: string;
  expired: string;
  next_expiry: string | null;
  units: ShowcaseUnit[];
  /** Falso si el producto dejó de venderse: se devuelve a la bodega. */
  for_sale?: boolean;
}

export interface ShowcaseCandidate {
  handling_unit_id: string;
  code: string;
  inventory_item_id: string;
  product_name: string;
  sku: string;
  unit_symbol: string;
  quantity: string;
  lot_code: string | null;
  expiry_date: string | null;
  location_code: string;
}

export interface ShowcaseCountLine {
  inventory_item_id: string;
  product_name: string;
  unit_symbol: string;
  system_quantity: string;
  counted_quantity: string;
  waste_quantity: string;
  reason: string | null;
}

export interface ShowcaseCount {
  id: string;
  number: number;
  code: string;
  counted_by_name: string;
  counted_at: string;
  notes: string | null;
  waste_cost: string;
  movement_id: string | null;
  lines: ShowcaseCountLine[];
}

// --- venta de mostrador (V6c) ----------------------------------------------------------------

export interface CatalogUnit {
  unit_id: number;
  unit_name: string;
  factor: string;
  is_base: boolean;
  list_price: string | null;
}

export interface CatalogItem {
  inventory_item_id: string;
  product_id: number;
  variant_id: string | null;
  sku: string;
  name: string;
  sellable: string;
  base_unit: string;
  next_expiry: string | null;
  units: CatalogUnit[];
  /** Foto de portada del producto, si tiene. */
  image_url?: string | null;
  /** Subcategoría (o categoría) para agrupar la cuadrícula. */
  category?: string | null;
}

export interface CounterCatalog {
  prices_include_vat: boolean;
  items: CatalogItem[];
}

export interface CartLineInput {
  product_id: number;
  variant_id: string | null;
  unit_id: number;
  quantity: string;
  discount_percent?: string | null;
}

export interface SalePreviewLine {
  product_name: string;
  unit_name: string;
  quantity: string;
  unit_price: string;
  discount_percent: string;
  line_total: string;
}

export interface SalePreview {
  document_type: '01' | '03';
  prices_include_vat: boolean;
  lines: SalePreviewLine[];
  subtotal: string;
  total_discount: string;
  vat: string;
  vat_withheld: string;
  vat_perceived: string;
  total: string;
  requires_authorization: boolean;
  authorization_reasons: string[];
}

export type PaymentMethodName = 'cash' | 'card' | 'transfer';

export interface SalePaymentInput {
  method: PaymentMethodName;
  amount: string;
  reference?: string | null;
  card_last4?: string | null;
}

export interface PosSaleOut {
  id: string;
  number: number;
  code: string;
  shift_id: string;
  register_id: string;
  branch_id: string;
  sale_id: string;
  order_code: string;
  customer_id: string;
  customer_name: string;
  document_id: string;
  document_type: '01' | '03';
  document_status: string;
  control_number: string | null;
  generation_code: string | null;
  total: string;
  cash_received: string;
  change_given: string;
  settled: boolean;
  cashier_name: string;
  authorized_by_name: string | null;
  created_at: string;
  payments: {
    method: PaymentMethodName;
    amount: string;
    reference: string | null;
    card_last4: string | null;
  }[];
}

export interface Taxpayer {
  id: string;
  code: string;
  name: string;
  document_number: string | null;
  nrc: string | null;
}

export interface TaxpayerInput {
  name: string;
  commercial_name: string | null;
  person_type: '1' | '2';
  taxpayer_category: 'large' | 'medium' | 'other';
  nit: string;
  nrc: string;
  activity_code: string;
  department_id: string;
  municipality_id: string;
  district_id: string;
  address_line: string;
  email: string | null;
  phone: string | null;
}

/** Tiquete de 80 mm (V6d): lo fiscal sale del DTE emitido; lo de caja, de la venta. */
export interface PosTicket {
  sale_id: string;
  sale_code: string;
  order_code: string;
  branch_name: string;
  register_code: string;
  register_name: string;
  shift_code: string;
  cashier_name: string;
  created_at: string;
  reprint: boolean;
  document_type: string;
  document_name: string;
  status: string;
  control_number: string;
  generation_code: string;
  seal: string | null;
  issued_date: string;
  issued_time: string;
  environment: string;
  qr_url: string | null;
  contingency: boolean;
  issuer_name: string;
  issuer_trade_name: string | null;
  issuer_nit: string;
  issuer_nrc: string;
  issuer_activity: string;
  issuer_address: string;
  issuer_phone: string | null;
  issuer_email: string | null;
  receiver_name: string;
  receiver_document: string | null;
  receiver_nrc: string | null;
  lines: {
    description: string;
    quantity: string;
    unit_price: string;
    discount: string;
    total: string;
  }[];
  totals: {
    not_subject: string;
    exempt: string;
    taxed: string;
    discount: string;
    subtotal: string;
    vat: string;
    vat_withheld: string;
    vat_perceived: string;
    total: string;
    total_in_words: string;
  };
  payments: PosSaleOut['payments'];
  cash_received: string;
  change_given: string;
}

/** Lo que aún puede volver de una línea entregada de la venta (V6e). */
export interface PosReturnableLine {
  delivery_line_id: string;
  product_name: string;
  base_unit_name: string;
  sold_base: string;
  returnable_base: string;
}

export interface PosReturnInput {
  lines: { delivery_line_id: string; quantity_base: string }[];
  method: PaymentMethodName;
  reference: string | null;
  reason: string;
  approval: SupervisorApproval;
  idempotency_key: string;
}

/** Devolución en caja: ajuste fiscal y reintegro que resta en el arqueo del turno. */
export interface PosReturnOut {
  id: string;
  number: number;
  code: string;
  shift_id: string;
  branch_id: string;
  pos_sale_id: string;
  sale_code: string;
  sales_return_id: string;
  sales_return_code: string;
  adjustment_kind: 'credit_note' | 'return_event';
  adjustment_status: string;
  adjustment_control_number: string | null;
  amount: string;
  method: PaymentMethodName;
  reference: string | null;
  reason: string;
  refund_code: string | null;
  cashier_name: string;
  authorized_by_name: string;
  created_at: string;
}
