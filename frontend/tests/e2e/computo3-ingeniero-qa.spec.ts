import * as fs from 'node:fs';
import * as path from 'node:path';
import { expect, test, type Page } from '@playwright/test';

const SYSTEM_CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
if (fs.existsSync(SYSTEM_CHROME) && !process.env.CI) {
  test.use({ launchOptions: { executablePath: SYSTEM_CHROME } });
}

/**
 * Suite Oficial de Verificación Cómputo III — 5 Flujos del Ingeniero (UNIVO)
 *
 * Nunca apunta a localhost salvo que se indique explícitamente en E2E_BASE_URL.
 * Por defecto prueba directo contra el servidor AWS EC2: https://18-222-233-238.sslip.io
 *
 * Modos de ejecución:
 * 1) @readonly (segura contra producción en cualquier momento):
 *    npx playwright test tests/e2e/computo3-ingeniero-qa.spec.ts --grep "@readonly" --reporter=list
 * 2) @e2e completo de inicio a fin (requiere datos base cargados en el servidor):
 *    RUN_MUTATING_E2E=1 npx playwright test tests/e2e/computo3-ingeniero-qa.spec.ts --reporter=list
 */

const BASE_URL = (process.env.E2E_BASE_URL ?? 'https://18-222-233-238.sslip.io').replace(/\/$/, '');
const API_URL = (
  process.env.E2E_API_URL ??
  (BASE_URL.includes(':3002') ? BASE_URL.replace(':3002', ':8000') : BASE_URL)
).replace(/\/$/, '');
const LOGIN_USER = process.env.E2E_USER ?? 'superadmin';
const LOGIN_PASS = process.env.E2E_PASS ?? 'Admin2026Seguro!';
const RUN_MUTATING = process.env.RUN_MUTATING_E2E === '1';
const EVIDENCE_DIR =
  process.env.PLAYWRIGHT_EVIDENCE_DIR ??
  path.resolve(process.cwd(), '../../reuniones-docs-erp/flows');
const EVIDENCE_DTE_MODE = process.env.PLAYWRIGHT_EVIDENCE_DTE_MODE ?? 'no indicado';
const FLOW_EVIDENCE = new Map<string, { title: string; description: string }>();

const COMPANY_ID = '0a7303f6-64a5-428c-a829-c2b09966fefd';

async function captureFlowEvidence(
  page: Page,
  imageName: string,
  title: string,
  description: string
): Promise<void> {
  await fs.promises.mkdir(EVIDENCE_DIR, { recursive: true });
  await page.screenshot({ path: path.join(EVIDENCE_DIR, imageName), fullPage: true });
  FLOW_EVIDENCE.set(imageName, { title, description });

  const captures = [...FLOW_EVIDENCE.entries()]
    .map(
      ([file, flow]) =>
        `### ${flow.title}\n\n${flow.description}\n\n![${flow.title}](${file})`
    )
    .join('\n\n');
  const readme = [
    '# Evidencia Playwright — Flujos del ingeniero',
    '',
    `- Ejecución: ${new Date().toLocaleString('es-SV', { timeZone: 'America/El_Salvador' })} (El Salvador)`,
    `- Servidor: ${BASE_URL}`,
    `- Modo DTE informado: ${EVIDENCE_DTE_MODE}`,
    '- Capturas tomadas por Playwright al terminar cada flujo.',
    '- Acceso SSH: [guía del servidor](../ACCESO_SERVIDOR.md).',
    '',
    captures,
    ''
  ].join('\n');
  await fs.promises.writeFile(path.join(EVIDENCE_DIR, 'README.md'), readme, 'utf8');
}

interface DemoContext {
  branchId: string;
  branchName: string;
  warehouseId: string;
  productId: number;
  productSku: string;
  productName: string;
  variantId: string | null;
  unitId: number;
  stockQty: number;
  avgCost: number;
  duiCustomerId: string;
  duiCustomerLabel: string;
  ccfCustomerId: string;
  ccfCustomerLabel: string;
}

interface ValuationOverview {
  items: Array<{
    inventory_item_id: string;
    sku: string | null;
    product_name: string;
    base_unit: string;
  }>;
  balances: Array<{
    inventory_item_id: string;
    quantity_base: string | number;
    average_unit_cost: string | number;
  }>;
  physical_stock: Array<{
    inventory_item_id: string;
    warehouse_id: string;
    location_id: string;
    stock_status: string;
    quantity_base: string | number;
  }>;
}

interface WarehouseOption {
  id: string;
  branch_id: string;
  name: string;
  operational_status: string;
}

interface ValuationStockRow {
  sku: string;
  warehouse_id: string;
  branch_id: string;
  quantity_on_hand: number;
  average_cost: number;
}

function todayElSalvador(): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/El_Salvador',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).format(new Date());
}

async function loginAndSelectCompany(page: Page) {
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' });
  await page.locator('#login').fill(LOGIN_USER);
  await page.locator('#password').fill(LOGIN_PASS);
  await page.getByRole('button', { name: /Iniciar sesión/i }).click();

  await page.waitForURL(/\/(companies|dashboard|splash)/, { timeout: 20_000 });
  if (!page.url().includes('/companies')) {
    await page.goto(`${BASE_URL}/companies`, { waitUntil: 'networkidle' });
  }

  const companyBtn = page
    .locator('article button')
    .filter({ hasText: /Grupo Lorena/i })
    .first();
  if (await companyBtn.isVisible({ timeout: 5_000 }).catch(() => false)) {
    await companyBtn.click();
    await page.waitForURL(/\/dashboard/, { timeout: 15_000 }).catch(() => {});
  }
}

async function selectOperationalBranchAll(page: Page) {
  const scopeSelect = page.getByLabel('Sucursal operativa');
  if (await scopeSelect.isVisible({ timeout: 3_000 }).catch(() => false)) {
    const hasAll = await scopeSelect.locator('option', { hasText: 'Todas las sucursales' }).count();
    if (hasAll > 0) {
      await scopeSelect.selectOption({ label: 'Todas las sucursales' });
    }
  }
}

async function apiGet<T>(page: Page, path: string): Promise<T> {
  const token = await page.evaluate(
    () => sessionStorage.getItem('erp_access_token') ?? localStorage.getItem('erp_access_token')
  );
  if (!token) {
    throw new Error(
      'No se encontró erp_access_token en sessionStorage ni localStorage tras el login.'
    );
  }
  const res = await page.request.get(`${API_URL}${path}`, {
    headers: {
      Authorization: `Bearer ${token}`,
      'X-Company-ID': COMPANY_ID
    }
  });
  if (!res.ok()) {
    throw new Error(`GET ${path} devolvió ${res.status()}: ${await res.text()}`);
  }
  return (await res.json()) as T;
}

function availableValuationRows(
  valuation: ValuationOverview,
  warehouses: WarehouseOption[]
): ValuationStockRow[] {
  const items = new Map(valuation.items.map((item) => [item.inventory_item_id, item]));
  const balances = new Map(
    valuation.balances.map((balance) => [balance.inventory_item_id, balance])
  );
  const warehousesById = new Map(warehouses.map((warehouse) => [warehouse.id, warehouse]));
  const quantities = new Map<
    string,
    { inventoryItemId: string; warehouseId: string; quantity: number }
  >();

  for (const row of valuation.physical_stock) {
    if (row.stock_status !== 'available') continue;
    const warehouse = warehousesById.get(row.warehouse_id);
    if (!warehouse || warehouse.operational_status !== 'active') continue;

    const key = `${row.inventory_item_id}:${row.warehouse_id}`;
    const current = quantities.get(key);
    quantities.set(key, {
      inventoryItemId: row.inventory_item_id,
      warehouseId: row.warehouse_id,
      quantity: (current?.quantity ?? 0) + Number(row.quantity_base)
    });
  }

  return [...quantities.values()].flatMap((row) => {
    const item = items.get(row.inventoryItemId);
    const balance = balances.get(row.inventoryItemId);
    const warehouse = warehousesById.get(row.warehouseId);
    if (!item?.sku || !balance || !warehouse) return [];
    return [
      {
        sku: item.sku,
        warehouse_id: row.warehouseId,
        branch_id: warehouse.branch_id,
        quantity_on_hand: row.quantity,
        average_cost: Number(balance.average_unit_cost)
      }
    ];
  });
}

async function getProductStockInValuation(
  page: Page,
  productSku: string,
  branchId?: string
): Promise<{ qty: number; cost: number }> {
  const [valuation, warehousesRes] = await Promise.all([
    apiGet<ValuationOverview>(page, '/api/v1/inventory/valuation'),
    apiGet<WarehouseOption[] | { items: WarehouseOption[] }>(
      page,
      `/api/v1/warehouses?company_id=${COMPANY_ID}&limit=100`
    )
  ]);
  const warehouses = Array.isArray(warehousesRes) ? warehousesRes : warehousesRes.items;
  const matches = availableValuationRows(valuation, warehouses).filter(
    (row) => row.sku === productSku && (!branchId || row.branch_id === branchId)
  );

  const firstMatch = matches[0];
  if (!firstMatch) return { qty: 0, cost: 0 };
  const totalQty = matches.reduce((acc, row) => acc + row.quantity_on_hand, 0);
  const avgCost = firstMatch.average_cost;
  return { qty: totalQty, cost: avgCost };
}

async function discoverDemoContext(page: Page): Promise<DemoContext> {
  const [branches, warehousesRes, catalog, valuation, customersRes, establishments, docTypes] =
    await Promise.all([
      apiGet<Array<{ id: string; name: string; warehouses?: number }>>(
        page,
        `/api/v1/branches?company_id=${COMPANY_ID}`
      ),
      apiGet<
        | Array<{ id: string; branch_id: string; name: string; operational_status: string }>
        | {
            items: Array<{
              id: string;
              branch_id: string;
              name: string;
              operational_status: string;
            }>;
          }
      >(page, `/api/v1/warehouses?company_id=${COMPANY_ID}&limit=100`),
      apiGet<
        Array<{
          product_id: number;
          variant_id: string | null;
          sku: string;
          name: string;
          units: Array<{ unit_id: number; name: string }>;
        }>
      >(page, '/api/v1/sales/catalog'),
      apiGet<{
        items: ValuationOverview['items'];
        balances: ValuationOverview['balances'];
        physical_stock: ValuationOverview['physical_stock'];
      }>(page, '/api/v1/inventory/valuation'),
      apiGet<{
        items: Array<{
          id: string;
          code: string;
          name: string;
          customer_type?: string | null;
          document_type?: string | null;
          document_number?: string | null;
          nrc?: string | null;
          activity_code?: string | null;
          tax_credit_missing?: boolean;
          receivable_documents?: string[];
        }>;
      }>(page, '/api/v1/customers?size=100'),
      apiGet<
        Array<{
          id: string;
          is_active: boolean;
          points_of_sale?: Array<{ id: string; is_active: boolean }>;
        }>
      >(page, '/api/v1/fiscal/establishments'),
      apiGet<Array<{ document_type: string; is_enabled: boolean }>>(
        page,
        '/api/v1/fiscal/document-types'
      )
    ]);

  const warehouses = Array.isArray(warehousesRes) ? warehousesRes : (warehousesRes.items ?? []);
  const valuationRows = availableValuationRows(valuation, warehouses);
  const customers = customersRes.items ?? [];

  // Valuation also includes showcase stock. Orders can reserve only closed, regular storage
  // handling units, so choose a SKU from the same availability rules used by sales orders.
  const pickableStock = (
    await Promise.all(
      warehouses
        .filter((warehouse) => warehouse.operational_status === 'active')
        .map(async (warehouse) => {
          const [locationsRes, units] = await Promise.all([
            apiGet<{
              items: Array<{
                id: string;
                location_type: string;
                storage_eligible: boolean;
                lifecycle_status: string;
                is_active: boolean;
              }>;
            }>(page, `/api/v1/warehouses/${warehouse.id}/locations?size=200&is_active=true`),
            apiGet<
              Array<{
                inventory_item_id: string;
                location_id: string;
                product_sku: string | null;
                quantity_base: number | string;
                expiry_date: string | null;
                stock_status: string;
                closed_at: string | null;
              }>
            >(page, `/api/v1/inventory/warehouses/${warehouse.id}/handling-units?stock_status=available`)
          ]);
          const eligibleLocations = new Set(
            locationsRes.items
              .filter(
                (location) =>
                  location.is_active &&
                  location.lifecycle_status === 'active' &&
                  location.storage_eligible &&
                  location.location_type !== 'virtual' &&
                  location.location_type !== 'showcase'
              )
              .map((location) => location.id)
          );
          return units
            .filter(
              (unit) =>
                unit.stock_status === 'available' &&
                unit.closed_at === null &&
                eligibleLocations.has(unit.location_id) &&
                (!unit.expiry_date || unit.expiry_date >= todayElSalvador()) &&
                Boolean(unit.product_sku)
            )
            .map((unit) => ({
              sku: unit.product_sku!,
              warehouse_id: warehouse.id,
              branch_id: warehouse.branch_id,
              location_id: unit.location_id,
              quantity_on_hand: Number(unit.quantity_base),
              average_cost:
                valuationRows.find(
                  (row) => row.sku === unit.product_sku && row.branch_id === warehouse.branch_id
                )?.average_cost ?? 0
            }));
        })
    )
  ).flat();

  const missing: string[] = [];

  // Producto vendible con stock apartable en bodega regular y costo > 0 en Kardex.
  const valuedMatch = pickableStock.find((v) => {
    return (
      v.quantity_on_hand >= 3 &&
      v.average_cost > 0 &&
      catalog.some((item) => item.sku === v.sku && item.units.length > 0)
    );
  });

  const catItem = valuedMatch ? catalog.find((item) => item.sku === valuedMatch.sku) : catalog[0];
  const sellableUnit = catItem?.units[0];

  if (catalog.length === 0) {
    missing.push(
      'Catálogo vendible vacío (/sales/catalog = 0): configura inventario + unidad vendible + precio en /sales/price-lists.'
    );
  } else if (!valuedMatch) {
    missing.push(
      'Sin existencias ni costo en Kardex (/inventory/valuation = 0 o < 3 unidades): registra Compra/Retaceo o Saldo Inicial en bodega activa.'
    );
  } else if (!sellableUnit) {
    missing.push(
      `El producto vendible ${valuedMatch.sku} no tiene una unidad de venta configurada.`
    );
  }

  const duiCustomer = customers.find(
    (c) =>
      c.customer_type === 'final_consumer' &&
      c.document_type === '13' &&
      Boolean(c.document_number?.trim()) &&
      c.receivable_documents?.includes('01')
  );
  const ccfCustomer = customers.find(
    (c) =>
      c.customer_type === 'taxpayer' &&
      c.document_type === '36' &&
      Boolean(c.document_number?.trim()) &&
      Boolean(c.nrc?.trim()) &&
      Boolean(c.activity_code?.trim()) &&
      c.tax_credit_missing !== true &&
      c.receivable_documents?.includes('03')
  );

  if (!duiCustomer) {
    missing.push('Falta al menos 1 cliente Consumidor Final con DUI (DTE 01) en /customers/new.');
  }
  if (!ccfCustomer) {
    missing.push(
      'Falta al menos 1 cliente Empresa Contribuyente con NIT + NRC + giro (DTE 03) en /customers/new.'
    );
  }
  if (duiCustomer && ccfCustomer && duiCustomer.id === ccfCustomer.id) {
    missing.push('El cliente Consumidor Final DUI y la Empresa CCF deben ser registros distintos.');
  }

  const activePos = establishments.some(
    (e) => e.is_active && (e.points_of_sale ?? []).some((p) => p.is_active)
  );
  const enabled01 = docTypes.some((d) => d.document_type === '01' && d.is_enabled);
  const enabled03 = docTypes.some((d) => d.document_type === '03' && d.is_enabled);

  if (!activePos) {
    missing.push(
      'Falta Establecimiento + Punto de venta activo en /sales/fiscal-settings (pestaña Establecimientos).'
    );
  }
  if (!enabled01 || !enabled03) {
    missing.push(
      'Falta habilitar Factura (01) y Crédito Fiscal (03) en /sales/fiscal-settings (pestaña Documentos).'
    );
  }

  if (
    missing.length > 0 ||
    !valuedMatch ||
    !catItem ||
    !sellableUnit ||
    !duiCustomer ||
    !ccfCustomer ||
    duiCustomer.id === ccfCustomer.id
  ) {
    throw new Error(
      `Prerrequisitos incompletos en el servidor (${BASE_URL}) para pruebas E2E de inicio a fin:\n- ${missing.join('\n- ')}`
    );
  }

  const wh =
    warehouses.find((warehouse) => warehouse.id === valuedMatch.warehouse_id);
  const branchObj =
    branches.find((branch) => branch.id === (wh?.branch_id ?? valuedMatch.branch_id)) ??
    branches[0];

  if (!wh || !branchObj) {
    throw new Error('No se encontró una sucursal con bodega activa asociada al stock.');
  }

  return {
    branchId: branchObj.id,
    branchName: branchObj.name,
    warehouseId: wh.id,
    productId: catItem.product_id,
    productSku: catItem.sku,
    productName: catItem.name,
    variantId: catItem.variant_id,
    unitId: sellableUnit.unit_id,
    stockQty: valuedMatch.quantity_on_hand,
    avgCost: valuedMatch.average_cost,
    duiCustomerId: duiCustomer.id,
    duiCustomerLabel: `${duiCustomer.code} · ${duiCustomer.name}`,
    ccfCustomerId: ccfCustomer.id,
    ccfCustomerLabel: `${ccfCustomer.code} · ${ccfCustomer.name}`
  };
}

async function fillSalesEditor(
  page: Page,
  ctx: DemoContext,
  opts: {
    customerLabel: string;
    documentType?: '' | '01' | '03';
    isOrder?: boolean;
    quantity?: string;
  }
) {
  const customerPicker = page.getByRole('combobox', { name: 'Cliente' });
  await customerPicker.focus();
  const customerName = opts.customerLabel.split(' · ').slice(1).join(' · ');
  await page.getByRole('option').filter({ hasText: customerName }).click();
  await page
    .locator('label')
    .filter({ hasText: /^Sucursal/ })
    .locator('select')
    .selectOption(ctx.branchId);

  if (opts.documentType !== undefined) {
    await page
      .locator('label')
      .filter({ hasText: /^Documento a emitir/ })
      .locator('select')
      .selectOption(opts.documentType);
  }

  if (opts.isOrder) {
    await page
      .locator('label')
      .filter({ hasText: /^Fecha comprometida/ })
      .locator('input')
      .fill(todayElSalvador());
    await page
      .locator('label')
      .filter({ hasText: /^Entrega/ })
      .locator('select')
      .selectOption('pickup');
  }

  const productPicker = page.getByRole('combobox', { name: 'Producto 1' });
  await productPicker.focus();
  await page.getByRole('option').filter({ hasText: ctx.productSku }).click();
  await page
    .locator('label')
    .filter({ hasText: /^Unidad/ })
    .locator('select')
    .selectOption(String(ctx.unitId));
  await page
    .locator('label')
    .filter({ hasText: /^Cantidad/ })
    .locator('input')
    .fill(opts.quantity ?? '1');
}

async function emitAndVerifyPdf(page: Page) {
  const posSelect = page
    .locator('label')
    .filter({ hasText: /^Punto de venta/ })
    .locator('select');
  if (await posSelect.isVisible({ timeout: 2_000 }).catch(() => false)) {
    const firstValidValue = await posSelect
      .locator('option')
      .evaluateAll((opts) => opts.map((o) => (o as HTMLOptionElement).value).find((v) => v !== ''));
    if (firstValidValue) await posSelect.selectOption(firstValidValue);
  }

  const facturarBtn = page.getByRole('button', { name: /^Facturar$/i });
  await expect(facturarBtn).toBeEnabled({ timeout: 10_000 });
  await facturarBtn.click();

  const verPdfBtn = page.getByRole('button', { name: /^Ver PDF$/i });
  await expect(verPdfBtn).toBeVisible({ timeout: 30_000 });

  const pdfUrlPromise = page.waitForResponse(
    (res) =>
      /\/sales\/fiscal-documents\/[^/]+\/pdf(?:\?|$)/.test(res.url()) &&
      res.request().method() === 'GET'
  );
  const popupPromise = page.waitForEvent('popup', { timeout: 10_000 }).catch(() => null);
  await verPdfBtn.click();
  const pdfUrlRes = await pdfUrlPromise;
  expect(pdfUrlRes.ok()).toBeTruthy();

  const { url } = (await pdfUrlRes.json()) as { url: string };
  expect(url).toBeTruthy();
  const popup = await popupPromise;
  if (popup) await popup.close().catch(() => {});

  const pdfRes = await page.request.get(url);
  expect(pdfRes.status()).toBe(200);
  const contentType = pdfRes.headers()['content-type'] ?? '';
  expect(contentType.toLowerCase()).toContain('pdf');
  const bytes = await pdfRes.body();
  expect(bytes.subarray(0, 4).toString('ascii')).toBe('%PDF');
}

test.describe('Cómputo III — Auditoría @readonly (Segura contra Producción)', () => {
  test('1. Kardex es 100% inmutable (sin botones Editar/Eliminar) y Retaceos carga @readonly', async ({
    page
  }) => {
    await loginAndSelectCompany(page);
    await selectOperationalBranchAll(page);

    await page.goto(`${BASE_URL}/retaceos`, { waitUntil: 'networkidle' });
    await expect(page.locator('body')).not.toContainText(
      /Internal Server Error|Application error|Página no encontrada/i
    );

    await page.goto(`${BASE_URL}/inventory/kardex`, { waitUntil: 'networkidle' });
    await expect(page.getByRole('tab', { name: 'Movimientos físicos' })).toBeVisible();
    await expect(page.getByRole('tab', { name: 'Valoración' })).toBeVisible();
    await expect(page.getByRole('tab', { name: 'Conciliación' })).toBeVisible();

    const editButtons = page.locator('table button', { hasText: /^(Editar|Eliminar|Borrar)$/i });
    await expect(editButtons).toHaveCount(0);
  });

  test('2. Bloqueo bajo costo: eliminado el permiso can_sell_below_cost en topes de descuento @readonly', async ({
    page
  }) => {
    await loginAndSelectCompany(page);

    await page.goto(`${BASE_URL}/sales/discount-policies`, { waitUntil: 'networkidle' });
    await expect(page).toHaveTitle(/Topes de descuento/i);
    await expect(page.locator('body')).not.toContainText(/Puede vender bajo costo/i);
  });

  test('3. Módulo de Promociones por Sucursal operativo (/sales/promotions) @readonly', async ({
    page
  }) => {
    await loginAndSelectCompany(page);

    await page.goto(`${BASE_URL}/sales/promotions`, { waitUntil: 'networkidle' });
    await expect(page.getByRole('button', { name: /Nueva promoción/i })).toBeVisible();
  });

  test('4. Descuento automático de existencias al confirmar pedido está ACTIVO @readonly', async ({
    page
  }) => {
    await loginAndSelectCompany(page);

    await page.goto(`${BASE_URL}/sales/fiscal-settings`, { waitUntil: 'networkidle' });
    await page.getByRole('tab', { name: 'Cotizaciones y pedidos' }).click();

    const checkbox = page.getByLabel('Descontar existencias al confirmar el pedido');
    await expect(checkbox).toBeVisible();
    await expect(checkbox).toBeChecked();
  });

  test('5. Módulos comerciales renderizan y auditan prerrequisitos reales del servidor @readonly', async ({
    page
  }) => {
    await loginAndSelectCompany(page);

    for (const route of [
      '/sales/quotations',
      '/sales',
      '/sales/fiscal-documents',
      '/sales/price-lists',
      '/customers',
      '/pos',
      '/sales/new'
    ]) {
      await page.goto(`${BASE_URL}${route}`, { waitUntil: 'networkidle' });
      await expect(page.locator('body')).not.toContainText(
        /Internal Server Error|Application error/i
      );
    }

    const [catalog, valuation, customers, priceLists, establishments, docTypes, warehousesRes] =
      await Promise.all([
        apiGet<unknown[]>(page, '/api/v1/sales/catalog'),
        apiGet<ValuationOverview>(page, '/api/v1/inventory/valuation'),
        apiGet<{ total?: number; items: unknown[] }>(page, '/api/v1/customers?size=20'),
        apiGet<unknown[]>(page, '/api/v1/price-lists'),
        apiGet<unknown[]>(page, '/api/v1/fiscal/establishments'),
        apiGet<Array<{ document_type: string; is_enabled: boolean }>>(
          page,
          '/api/v1/fiscal/document-types'
        ),
        apiGet<WarehouseOption[] | { items: WarehouseOption[] }>(
          page,
          `/api/v1/warehouses?company_id=${COMPANY_ID}&limit=100`
        )
      ]);

    const enabledDocs = docTypes.filter((d) => d.is_enabled).map((d) => d.document_type);
    const warehouses = Array.isArray(warehousesRes) ? warehousesRes : warehousesRes.items;
    const valuationRows = availableValuationRows(valuation, warehouses);
    const valuedRows = valuationRows.filter(
      (row) => row.quantity_on_hand > 0 && row.average_cost > 0
    );
    console.log(
      `[Auditoría BD Viva ${BASE_URL}] Catálogo vendible: ${catalog.length} | Stock físico disponible: ${valuation.physical_stock.filter((row) => row.stock_status === 'available').length} | SKU con costo: ${valuedRows.length} | Listas precios: ${priceLists.length} | Clientes: ${customers.total ?? customers.items.length} | Establecimientos: ${establishments.length} | DTE habilitados: ${enabledDocs.join(',') || 'ninguno'}`
    );
  });
});

test.describe.serial('Cómputo III — Suite E2E Completa de los 5 Flujos del Ingeniero @e2e', () => {
  test.skip(
    !RUN_MUTATING,
    'Suite @e2e transaccional omitida: define RUN_MUTATING_E2E=1 tras cargar stock, listas de precios, clientes y DTE en el servidor.'
  );

  let ctx: DemoContext;

  test('0. Pre-flight: validar datos cargados en el servidor para correr de inicio a fin @e2e', async ({
    page
  }) => {
    await loginAndSelectCompany(page);
    ctx = await discoverDemoContext(page);
    console.log(
      `[Contexto Demo] Sucursal: ${ctx.branchName} | Producto: ${ctx.productSku} (Stock=${ctx.stockQty}, Costo=$${ctx.avgCost}) | Cliente DUI: ${ctx.duiCustomerLabel} | Cliente CCF: ${ctx.ccfCustomerLabel}`
    );
  });

  test('1. Flujo 1: Retaceo + Kardex Valoración y Movimientos físicos 100% inmutables @e2e', async ({
    page
  }) => {
    await loginAndSelectCompany(page);
    await selectOperationalBranchAll(page);

    await page.goto(`${BASE_URL}/retaceos`, { waitUntil: 'networkidle' });
    await expect(page.locator('body')).not.toContainText(/Internal Server Error/i);

    await page.goto(`${BASE_URL}/inventory/kardex`, { waitUntil: 'networkidle' });
    await page.getByRole('tab', { name: 'Conciliación' }).click();
    const valuedProduct = page.getByRole('row').filter({ hasText: ctx.productSku });
    await expect(valuedProduct).toBeVisible();
    await valuedProduct.getByRole('button', { name: /Ver Kardex/ }).click();
    await expect(page.locator('h3')).toContainText(ctx.productName);
    await expect(page.getByText('Consultando movimientos de costo…')).toBeHidden({ timeout: 15_000 });
    await expect(page.getByText('Saldo a la fecha final')).toBeVisible();
    await captureFlowEvidence(
      page,
      '01-retaceo-kardex.png',
      'Flujo 1 — Retaceo y Kardex',
      'Captura el Kardex del producto con costo promedio y saldo visibles. La pestaña Movimientos físicos se revisa aparte para confirmar que no ofrece acciones de edición o borrado.'
    );

    await page.getByRole('tab', { name: 'Movimientos físicos' }).click();
    await expect(
      page.locator('table button', { hasText: /^(Editar|Eliminar|Borrar)$/i })
    ).toHaveCount(0);
  });

  test('2. Flujo 2: Lista de precios global y bloqueo total de venta bajo costo @e2e', async ({
    page
  }) => {
    await loginAndSelectCompany(page);

    await page.goto(`${BASE_URL}/sales/price-lists`, { waitUntil: 'networkidle' });
    await expect(page.getByRole('heading', { name: 'Listas de precios' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Mostrador' })).toBeVisible();

    await page.goto(`${BASE_URL}/sales/new`, { waitUntil: 'networkidle' });
    await fillSalesEditor(page, ctx, { customerLabel: ctx.duiCustomerLabel, isOrder: true });

    const manualPriceInput = page
      .locator('label')
      .filter({ hasText: /^Precio manual/ })
      .locator('input');
    if (await manualPriceInput.isVisible().catch(() => false)) {
      await manualPriceInput.fill('0.01');
    } else {
      await page
        .locator('label')
        .filter({ hasText: /^Descuento \(%\)/ })
        .locator('input')
        .fill('99');
    }

    await expect(page.getByText(/Hay líneas por debajo del costo del kardex/i)).toBeVisible({
      timeout: 10_000
    });
    await expect(page.getByRole('button', { name: /Guardar borrador/i })).toBeDisabled();
    await captureFlowEvidence(
      page,
      '02-lista-precios-bajo-costo.png',
      'Flujo 2 — Lista de precios y bloqueo bajo costo',
      'Muestra la lista global Mostrador y la prevención de un borrador con precio por debajo del costo del Kardex.'
    );
  });

  test('3. Flujo 3: Promoción por sucursal bloquea Descuento manual y Descuento global @e2e', async ({
    page
  }) => {
    await loginAndSelectCompany(page);
    await page.goto(`${BASE_URL}/sales/promotions`, { waitUntil: 'networkidle' });

    const existingPromoRow = page
      .locator('tbody tr')
      .filter({ hasText: ctx.productSku })
      .filter({ hasText: ctx.branchName })
      .first();

    let createdByTest = false;
    try {
      if (!(await existingPromoRow.isVisible().catch(() => false))) {
        await page.getByRole('button', { name: /Nueva promoción/i }).click();
        await page
          .locator('form label')
          .filter({ hasText: /^Sucursal/ })
          .locator('select')
          .selectOption(ctx.branchId);
        await page
          .locator('form label')
          .filter({ hasText: /^Producto/ })
          .locator('select')
          .selectOption(String(ctx.productId));
        await page
          .locator('form label')
          .filter({ hasText: /Descuento de la promoción/i })
          .locator('input')
          .fill('10');
        await page.getByRole('button', { name: /Crear promoción/i }).click();
        await expect(page.getByText(/Se creó la promoción/i)).toBeVisible({ timeout: 10_000 });
        createdByTest = true;
      }

      await page.goto(`${BASE_URL}/sales/new`, { waitUntil: 'networkidle' });
      await fillSalesEditor(page, ctx, { customerLabel: ctx.duiCustomerLabel, isOrder: true });

      const lineDiscountInput = page
        .locator('label')
        .filter({ hasText: /^Descuento \(%\)/ })
        .locator('input');
      const globalDiscountInput = page
        .locator('label')
        .filter({ hasText: /^Descuento global \(%\)/ })
        .locator('input');

      await expect(lineDiscountInput).toBeDisabled({ timeout: 10_000 });
      await expect(lineDiscountInput).toHaveAttribute('title', /promoción en esta sucursal/i);
      await expect(globalDiscountInput).toBeDisabled();
      await expect(
        page.getByText(/Hay productos en promoción: el documento no admite descuento global/i)
      ).toBeVisible();
      await captureFlowEvidence(
        page,
        '03-promocion-descuentos.png',
        'Flujo 3 — Promoción y descuentos',
        'Comprueba que una promoción por sucursal bloquea el descuento manual de línea y el descuento global.'
      );
    } finally {
      if (createdByTest) {
        await page.goto(`${BASE_URL}/sales/promotions`, { waitUntil: 'networkidle' });
        const row = page
          .locator('tbody tr')
          .filter({ hasText: ctx.productSku })
          .filter({ hasText: ctx.branchName })
          .first();
        const terminarBtn = row.getByRole('button', { name: /^Terminar$/i });
        if (await terminarBtn.isVisible().catch(() => false)) {
          await terminarBtn.click();
          await expect(page.getByText(/Se terminó la promoción/i)).toBeVisible({ timeout: 10_000 });
        }
      }
    }
  });

  test('4. Flujo 4: Cotización NO descuenta Kardex -> Convertir a Pedido y Confirmar SÍ descuenta @e2e', async ({
    page
  }) => {
    await loginAndSelectCompany(page);
    const before = await getProductStockInValuation(page, ctx.productSku, ctx.branchId);

    // 4.1 Crear y emitir cotización
    await page.goto(`${BASE_URL}/sales/quotations/new`, { waitUntil: 'networkidle' });
    await fillSalesEditor(page, ctx, {
      customerLabel: ctx.duiCustomerLabel,
      documentType: '01',
      isOrder: false,
      // Autoentrega opera con unidades logísticas completas. La caja de demo contiene 24 piezas.
      quantity: String(ctx.stockQty)
    });
    await page.getByRole('button', { name: /Guardar borrador/i }).click();
    await page.waitForURL(/\/sales\/quotations\/[0-9a-f-]+$/, { timeout: 15_000 });

    await page.getByRole('button', { name: /Emitir cotización/i }).click();
    await expect(page.getByText(/Emitida por/i)).toBeVisible({ timeout: 10_000 });

    // Verificar que cotizar NO rebaja existencias
    const afterQuote = await getProductStockInValuation(page, ctx.productSku, ctx.branchId);
    expect(afterQuote.qty).toBe(before.qty);

    // 4.2 Aceptar, convertir a pedido y confirmar para rebajar Kardex
    await page.getByRole('button', { name: /El cliente aceptó/i }).click();
    await page.getByRole('button', { name: /^Crear pedido$/i }).click();
    await page
      .locator('form label')
      .filter({ hasText: /^Fecha comprometida/ })
      .locator('input')
      .fill(todayElSalvador());
    await page.getByRole('button', { name: /Crear pedido en borrador/i }).click();
    await page.waitForURL(/\/sales\/[0-9a-f-]+$/, { timeout: 15_000 });

    await page.getByRole('button', { name: /Confirmar y apartar/i }).click();
    await page.locator('details').filter({ hasText: 'Detalles e historial' }).locator('summary').click();
    await expect(page.getByText(/Confirmado por/i)).toBeVisible({ timeout: 15_000 });

    const afterOrder = await getProductStockInValuation(page, ctx.productSku, ctx.branchId);
    expect(afterOrder.qty).toBeLessThan(before.qty);

    // 5.1 Facturar este mismo pedido como Consumidor Final (DTE 01) + PDF válido
    await expect(page.getByText(/IVA incluido/i)).toBeVisible();
    await emitAndVerifyPdf(page);
    await captureFlowEvidence(
      page,
      '04-cotizacion-pedido-dte01-pdf.png',
      'Flujo 4 — Cotización, pedido y DTE 01',
      'Registra la cotización sin rebaja de existencias, su conversión y confirmación de pedido, emisión simulada DTE 01 y acceso al PDF.'
    );
  });

  test('5. Flujo 5: Crédito Fiscal DTE 03 (Empresa NIT/NRC con IVA 13% desglosado) + PDF simulado @e2e', async ({
    page
  }) => {
    await loginAndSelectCompany(page);
    await page.goto(`${BASE_URL}/sales/new`, { waitUntil: 'networkidle' });
    await fillSalesEditor(page, ctx, {
      customerLabel: ctx.ccfCustomerLabel,
      documentType: '03',
      isOrder: true,
      // El pedido CCF también se entrega por la caja logística completa de la demo.
      quantity: String(ctx.stockQty)
    });
    await page.getByRole('button', { name: /Guardar borrador/i }).click();
    await page.waitForURL(/\/sales\/[0-9a-f-]+$/, { timeout: 15_000 });

    await page.getByRole('button', { name: /Confirmar y apartar/i }).click();
    await page.locator('details').filter({ hasText: 'Detalles e historial' }).locator('summary').click();
    await expect(page.getByText(/Confirmado por/i)).toBeVisible({ timeout: 15_000 });

    await expect(page.getByText('IVA 13 %')).toBeVisible();
    await emitAndVerifyPdf(page);
    await captureFlowEvidence(
      page,
      '05-credito-fiscal-dte03-pdf.png',
      'Flujo 5 — Crédito fiscal DTE 03 simulado',
      'Muestra el pedido de empresa contribuyente con IVA desglosado, emisión simulada de DTE 03 y respuesta PDF válida. En modo simulado no se genera QR ni se valida ante Hacienda.'
    );
  });
});
