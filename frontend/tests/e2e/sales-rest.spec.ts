import { expect, test, type Page } from '@playwright/test';

/**
 * Resto de Ventas con los datos de demostración: cartera y estado de cuenta, devoluciones con su
 * cliente, topes de descuento por rol y períodos rápidos del análisis.
 *
 * Variables: E2E_SALES_USER y E2E_SALES_PASSWORD (un usuario con ventas en Grupo Lorena).
 */
const user = process.env.E2E_SALES_USER ?? '';
const password = process.env.E2E_SALES_PASSWORD ?? '';

test.skip(!user || !password, 'Defina E2E_SALES_USER y E2E_SALES_PASSWORD.');

async function login(page: Page) {
  await page.goto('/login');
  await expect(page.getByRole('button', { name: /Iniciar sesión/ })).toBeEnabled();
  await page.getByPlaceholder('usuario o correo@ejemplo.com').fill(user);
  await page.locator('input[type="password"]').fill(password);
  await page.getByRole('button', { name: /Iniciar sesión/ }).click();
  await page.waitForURL((url) => !url.pathname.startsWith('/login'));
  if (page.url().includes('/companies')) {
    await page.getByText('Grupo Lorena', { exact: true }).first().click();
  }
  await page.waitForURL((url) => !url.pathname.startsWith('/companies'));
}

async function noHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth
  );
  expect(overflow).toBeLessThanOrEqual(1);
}

test('cartera filtrada, estado de cuenta y regreso', async ({ page }) => {
  await login(page);
  await page.goto('/sales/receivables');
  await expect(page.getByRole('heading', { name: 'Antigüedad de los saldos' })).toBeVisible();
  await expect(page.getByRole('button', { name: /Con saldo/ })).toHaveAttribute(
    'aria-pressed',
    'true'
  );
  const rows = page.locator('tbody tr');
  await expect(rows.first()).toBeVisible();
  await rows.first().click();

  await page.waitForURL(/\/sales\/receivables\/[0-9a-f-]{36}$/);
  await expect(page.getByRole('heading', { name: 'Documentos' })).toBeVisible();
  await page
    .getByRole('link', { name: /Cuentas por cobrar/ })
    .first()
    .click();
  await page.waitForURL(/\/sales\/receivables$/);
});

test('devoluciones con cliente, topes por rol y análisis por período', async ({ page }) => {
  await login(page);
  await page.goto('/sales/returns');
  const cards = page.getByRole('link', { name: /DEV-.*en el pedido/ });
  await expect(cards.first()).toBeVisible();
  await expect(cards.first()).toContainText('pedido');

  await page.goto('/sales/discount-policies');
  await expect(page.getByText('CAJERO')).toBeVisible();
  await expect(page.getByText(/Hasta 3 % por línea/).first()).toBeVisible();

  await page.goto('/sales/analytics');
  await page.getByRole('button', { name: 'Últimos 30 días', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Últimos 30 días', exact: true })).toHaveAttribute(
    'aria-pressed',
    'true'
  );
  await expect(page.getByText('Venta sin IVA', { exact: true }).first()).toBeVisible();
});

test('cartera, devoluciones y libros sin desplazamiento horizontal @movil', async ({ page }) => {
  await login(page);
  for (const path of ['/sales/receivables', '/sales/returns', '/sales/fiscal-books']) {
    await page.goto(path);
    await expect(page.locator('h1').first()).toBeVisible();
    await noHorizontalScroll(page);
  }
});
