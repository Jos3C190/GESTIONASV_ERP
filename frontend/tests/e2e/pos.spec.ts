import { expect, test, type Page } from '@playwright/test';

/**
 * Un día de caja de la cajera de demostración de Roosevelt (`SEED_DEMO_POS`): abre su turno si no lo
 * tiene, vende pan en efectivo, imprime el tiquete y devuelve la venta con el PIN del supervisor.
 *
 * Variables: E2E_POS_CASHIER_PASSWORD, E2E_POS_SUPERVISOR_PIN y, si se cambiaron,
 * E2E_POS_CASHIER_USER (caja.roosevelt) y E2E_POS_SUPERVISOR_NAME (Roberto Alvarado).
 */
const cashier = process.env.E2E_POS_CASHIER_USER ?? 'caja.roosevelt';
const password = process.env.E2E_POS_CASHIER_PASSWORD ?? '';
const pin = process.env.E2E_POS_SUPERVISOR_PIN ?? '';
const supervisorName = process.env.E2E_POS_SUPERVISOR_NAME ?? 'Roberto Alvarado';

test.skip(!password || !pin, 'Defina E2E_POS_CASHIER_PASSWORD y E2E_POS_SUPERVISOR_PIN.');

async function login(page: Page) {
  await page.goto('/login');
  await page.waitForLoadState('networkidle');
  await page.getByPlaceholder('usuario o correo@ejemplo.com').fill(cashier);
  await page.locator('input[type="password"]').fill(password);
  await page.getByRole('button', { name: /Iniciar sesión/ }).click();
  await page.waitForURL(/\/(companies|pos)/);
  if (page.url().includes('/companies')) {
    await page.getByText('Grupo Lorena', { exact: true }).first().click();
  }
  await page.waitForURL(/\/pos/);
}

/** El tiquete se imprime en un marco aparte: se guarda su HTML en lugar de abrir el diálogo. */
async function captureTickets(page: Page) {
  await page.addInitScript(() => {
    const store: string[] = [];
    Object.assign(window, { __tickets: store });
    const append = Node.prototype.appendChild;
    Node.prototype.appendChild = function <T extends Node>(this: Node, child: T): T {
      if (child instanceof HTMLIFrameElement && child.srcdoc) {
        store.push(child.srcdoc);
        return child;
      }
      return append.call(this, child) as T;
    };
  });
}

async function ensureShift(page: Page) {
  const open = page.getByRole('heading', { name: 'Abrir turno' });
  const sell = page.getByRole('tab', { name: 'Vender' });
  await expect(open.or(sell)).toBeVisible();
  if (await sell.isVisible()) return;
  await page.getByText('CAJA-01', { exact: true }).click();
  await page.getByRole('button', { name: 'Agregar un billete de $20', exact: true }).click();
  await page.getByRole('button', { name: 'Agregar un billete de $20', exact: true }).click();
  await page.getByRole('button', { name: 'Agregar un billete de $10', exact: true }).click();
  await page.getByRole('button', { name: /Abrir turno en CAJA-01/ }).click();
  await expect(sell).toBeVisible();
}

test('vende pan, imprime el tiquete y lo devuelve con el PIN del supervisor', async ({ page }) => {
  await captureTickets(page);
  await login(page);
  await ensureShift(page);

  // Vender: una pieza de pan francés en efectivo con el billete exacto.
  await page.getByRole('tab', { name: 'Vender' }).click();
  await page.getByText('Pan francés', { exact: true }).first().click();
  await page.getByRole('button', { name: /^Cobrar/ }).click();
  await page.getByRole('button', { name: 'Exacto' }).click();
  await page.getByRole('button', { name: 'Confirmar venta' }).click();
  await expect(page.getByText('Venta registrada')).toBeVisible();
  const header = await page
    .getByText(/VC-\d{6} · Factura/)
    .first()
    .innerText();
  const saleCode = header.match(/VC-\d{6}/)![0];

  // Tiquete: espera a que el documento quede emitido.
  const print = page.getByRole('button', { name: 'Imprimir tiquete' });
  await expect(print).toBeEnabled({ timeout: 40_000 });
  await print.click();
  await expect
    .poll(() =>
      page.evaluate(() => (window as unknown as { __tickets: string[] }).__tickets.length)
    )
    .toBeGreaterThan(0);
  const ticket = await page.evaluate(
    () => (window as unknown as { __tickets: string[] }).__tickets[0]
  );
  expect(ticket).toContain('Pan francés');
  expect(ticket).toContain(saleCode);
  expect(ticket).toContain('@page{size:80mm auto');

  // Devolver la venta con el supervisor.
  await page.getByRole('tab', { name: 'Devolver' }).click();
  await page.getByLabel('Número de la venta').fill(saleCode);
  await page.getByRole('button', { name: 'Buscar' }).click();
  await page.getByRole('button', { name: 'Devolver todo' }).click();
  await page.getByLabel('Motivo').fill('Prueba de navegador: el cliente cambió de idea');
  await page.getByRole('combobox').selectOption({ label: supervisorName });
  await page.getByLabel('PIN del supervisor').fill(pin);
  await page.getByRole('button', { name: 'Registrar devolución' }).click();
  await expect(page.getByText('Devolución registrada')).toBeVisible();
  const returned = await page.getByText(/DC-\d{6} · de VC-/).innerText();
  const returnCode = returned.match(/DC-\d{6}/)![0];

  // Mi turno muestra la venta y la devolución.
  await page.getByRole('tab', { name: 'Mi turno' }).click();
  await expect(page.getByText(`${saleCode} · Factura`)).toBeVisible();
  await expect(page.getByText(`${returnCode} · de ${saleCode}`)).toBeVisible();
});

test('@movil la caja cabe en el teléfono sin desplazamiento horizontal', async ({ page }) => {
  await login(page);
  await ensureShift(page);
  for (const tab of ['Vender', 'Devolver', 'Mi turno']) {
    await page.getByRole('tab', { name: tab }).click();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth
    );
    expect(overflow, `pestaña ${tab}`).toBeLessThanOrEqual(0);
  }
});
