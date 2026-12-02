import { apiFetch } from '#lib/api/client.ts';
import type {
  CartLineInput,
  CounterCatalog,
  DenominationLine,
  DepositShift,
  MovementKind,
  PointOfSaleOption,
  PosDeposit,
  PosDepositInput,
  PosMe,
  PosMovement,
  PosPerson,
  PosRegister,
  PosRegisterInput,
  PosSaleOut,
  PosShift,
  PosShiftDetail,
  PosShiftPage,
  PosReturnableLine,
  PosReturnInput,
  PosReturnOut,
  PosShowcase,
  PosTicket,
  ShowcaseCandidate,
  ShowcaseCount,
  SalePaymentInput,
  SalePreview,
  ShowcaseStock,
  ShiftStatus,
  SupervisorApproval,
  Taxpayer,
  TaxpayerInput
} from '#lib/types/pos.ts';

function query(params: Record<string, string | string[] | number | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (Array.isArray(value)) value.forEach((item) => search.append(key, item));
    else if (value !== null && value !== undefined && value !== '') search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : '';
}

function post<T>(path: string, body: unknown, method = 'POST'): Promise<T> {
  return apiFetch<T>(path, { method, body: JSON.stringify(body) });
}

export interface ShiftQuery {
  branchId?: string | null;
  statuses?: ShiftStatus[];
  from?: string | null;
  to?: string | null;
  limit?: number;
  offset?: number;
}

/** Punto de venta (`pos:*`): cajas, turnos, efectivo, cierre ciego y depósitos. */
export const posApi = {
  me() {
    return apiFetch<PosMe>('/pos/me');
  },
  setPin(password: string, pin: string) {
    return post<void>('/pos/me/pin', { password, pin }, 'PUT');
  },
  supervisors(branchId: string) {
    return apiFetch<PosPerson[]>(`/pos/branches/${branchId}/supervisors`);
  },
  pointOfSaleOptions() {
    return apiFetch<PointOfSaleOption[]>('/pos/point-of-sale-options');
  },
  registers(branchId: string | null) {
    return apiFetch<PosRegister[]>(`/pos/registers${query({ branch_id: branchId })}`);
  },
  createRegister(pointOfSaleId: string, input: PosRegisterInput) {
    return post<PosRegister>('/pos/registers', { point_of_sale_id: pointOfSaleId, ...input });
  },
  updateRegister(id: string, version: number, input: PosRegisterInput) {
    return post<PosRegister>(
      `/pos/registers/${id}`,
      { ...input, expected_version: version },
      'PUT'
    );
  },
  openShift(
    registerId: string,
    denominations: DenominationLine[],
    notes: string | null,
    idempotencyKey: string
  ) {
    return post<PosShift>('/pos/shifts', {
      register_id: registerId,
      denominations,
      notes,
      idempotency_key: idempotencyKey
    });
  },
  shifts(params: ShiftQuery = {}) {
    return apiFetch<PosShiftPage>(
      `/pos/shifts${query({
        branch_id: params.branchId,
        status: params.statuses,
        from: params.from,
        to: params.to,
        limit: params.limit,
        offset: params.offset
      })}`
    );
  },
  shift(id: string) {
    return apiFetch<PosShiftDetail>(`/pos/shifts/${id}`);
  },
  addMovement(
    shiftId: string,
    input: {
      kind: MovementKind;
      amount: string;
      reason: string;
      reference: string | null;
      approval: SupervisorApproval | null;
      idempotency_key: string;
    }
  ) {
    return post<PosMovement>(`/pos/shifts/${shiftId}/movements`, input);
  },
  count(
    shiftId: string,
    input: {
      expected_version: number;
      denominations: DenominationLine[];
      declared_card: string;
      declared_transfer: string;
      notes: string | null;
    }
  ) {
    return post<PosShift>(`/pos/shifts/${shiftId}/count`, input);
  },
  recount(shiftId: string, version: number, reason: string) {
    return post<PosShift>(`/pos/shifts/${shiftId}/recount`, {
      expected_version: version,
      reason
    });
  },
  approve(shiftId: string, version: number, retainedFloat: string, notes: string | null) {
    return post<PosShift>(`/pos/shifts/${shiftId}/approve`, {
      expected_version: version,
      retained_float: retainedFloat,
      notes
    });
  },
  depositCandidates(branchId: string) {
    return apiFetch<DepositShift[]>(`/pos/deposits/candidates${query({ branch_id: branchId })}`);
  },
  deposits(branchId: string | null) {
    return apiFetch<PosDeposit[]>(`/pos/deposits${query({ branch_id: branchId })}`);
  },
  createDeposit(input: PosDepositInput) {
    return post<PosDeposit>('/pos/deposits', input);
  }
};

/** Vitrina de la sucursal (V6b): existencias, pasar a vitrina y conteo de cierre con merma. */
export const posShowcaseApi = {
  list(branchId: string | null) {
    return apiFetch<PosShowcase[]>(`/pos/showcases${query({ branch_id: branchId })}`);
  },
  warehouseOptions(branchId: string) {
    return apiFetch<{ id: string; name: string }[]>(
      `/pos/showcases/warehouse-options${query({ branch_id: branchId })}`
    );
  },
  create(branchId: string, warehouseId: string) {
    return post<PosShowcase>('/pos/showcases', { branch_id: branchId, warehouse_id: warehouseId });
  },
  stock(branchId: string) {
    return apiFetch<ShowcaseStock[]>(`/pos/showcases/${branchId}/stock`);
  },
  candidates(branchId: string, search: string) {
    return apiFetch<ShowcaseCandidate[]>(
      `/pos/showcases/${branchId}/candidates${query({ search })}`
    );
  },
  open(branchId: string, handlingUnitIds: string[], idempotencyKey: string) {
    return post<{ movement_id: string; stock: ShowcaseStock[] }>(
      `/pos/showcases/${branchId}/open`,
      { handling_unit_ids: handlingUnitIds, idempotency_key: idempotencyKey }
    );
  },
  returnToWarehouse(
    branchId: string,
    handlingUnitIds: string[],
    reason: string,
    idempotencyKey: string
  ) {
    return post<{ movement_id: string; location_id: string; stock: ShowcaseStock[] }>(
      `/pos/showcases/${branchId}/return`,
      { handling_unit_ids: handlingUnitIds, reason, idempotency_key: idempotencyKey }
    );
  },
  counts(branchId: string) {
    return apiFetch<ShowcaseCount[]>(`/pos/showcases/${branchId}/counts`);
  },
  count(
    branchId: string,
    lines: { inventory_item_id: string; counted_quantity: string; reason: string | null }[],
    notes: string | null,
    idempotencyKey: string
  ) {
    return post<ShowcaseCount>(`/pos/showcases/${branchId}/counts`, {
      lines,
      notes,
      idempotency_key: idempotencyKey
    });
  }
};

/** Venta de mostrador (V6c, `pos:sell` con el turno abierto). */
export const posSalesApi = {
  catalog(search: string) {
    return apiFetch<CounterCatalog>(`/pos/catalog${query({ search })}`);
  },
  preview(lines: CartLineInput[], customerId: string | null) {
    return post<SalePreview>('/pos/sales/preview', { lines, customer_id: customerId });
  },
  sell(input: {
    lines: CartLineInput[];
    customer_id: string | null;
    payments: SalePaymentInput[];
    approval: SupervisorApproval | null;
    notes: string | null;
    idempotency_key: string;
  }) {
    return post<PosSaleOut>('/pos/sales', input);
  },
  sale(id: string) {
    return apiFetch<PosSaleOut>(`/pos/sales/${id}`);
  },
  shiftSales(shiftId: string) {
    return apiFetch<PosSaleOut[]>(`/pos/shifts/${shiftId}/sales`);
  },
  lookup(code: string) {
    return apiFetch<PosSaleOut>(`/pos/sales/lookup${query({ code })}`);
  },
  returnable(saleId: string) {
    return apiFetch<PosReturnableLine[]>(`/pos/sales/${saleId}/returnable`);
  },
  createReturn(saleId: string, input: PosReturnInput) {
    return post<PosReturnOut>(`/pos/sales/${saleId}/returns`, input);
  },
  shiftReturns(shiftId: string) {
    return apiFetch<PosReturnOut[]>(`/pos/shifts/${shiftId}/returns`);
  },
  ticket(saleId: string) {
    return apiFetch<PosTicket>(`/pos/sales/${saleId}/ticket`);
  },
  reprint(saleId: string) {
    return post<PosTicket>(`/pos/sales/${saleId}/reprint`, {});
  },
  email(saleId: string, recipients: string[] | null) {
    return post<{ recipients: string[]; status: string }>(`/pos/sales/${saleId}/email`, {
      recipients
    });
  },
  taxpayers(search: string) {
    return apiFetch<Taxpayer[]>(`/pos/customers${query({ search })}`);
  },
  createTaxpayer(input: TaxpayerInput) {
    return post<Taxpayer>('/pos/customers', input);
  },
  activities(search: string) {
    return apiFetch<{ code: string; name: string }[]>(`/pos/activities${query({ search })}`);
  }
};
