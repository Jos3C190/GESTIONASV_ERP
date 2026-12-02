import { expect, test, type Page } from '@playwright/test';

/**
 * Flujo principal de Ventas con los datos de demostración: buscar pedidos, ver si están facturados y
 * cobrados, crear un borrador buscando cliente y producto, y cancelarlo para no dejar basura.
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

test('busca pedidos, crea un borrador con buscadores y lo cancela', async ({ page }) => {
  await login(page);
  await page.goto('/sales');
  const rows = page.locator('tbody tr');
  await expect(rows.first()).toBeVisible();
  await expect(page.getByRole('columnheader', { name: 'Cobro' })).toBeVisible();

  await page.getByPlaceholder('Buscar por código del pedido o cliente').fill('espiga');
  await expect(rows.first()).toContainText('Distribuidora La Espiga');

  await page.getByRole('link', { name: 'Nuevo pedido' }).click();
  await page.getByRole('combobox', { name: 'Cliente' }).fill('espiga');
  await page.getByRole('option', { name: /Distribuidora La Espiga/ }).click();
  await page.getByRole('combobox', { name: 'Producto 1' }).fill('semita');
  await page
    .getByRole('option', { name: /Semita/ })
    .first()
    .click();
  await expect(page.getByRole('heading', { name: 'Resumen' })).toBeVisible();
  await expect(page.getByText('Total', { exact: true }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Guardar borrador' }).click();

  await page.waitForURL(/\/sales\/[0-9a-f-]{36}$/);
  await expect(page.getByTestId('order-steps')).toBeVisible();
  await expect(page.getByText(/confirma el pedido para apartar/)).toBeVisible();

  await page.getByRole('button', { name: 'Cancelar pedido' }).click();
  await page.getByPlaceholder('Motivo de la cancelación').fill('Prueba de navegador');
  await page.getByRole('button', { name: 'Cancelar pedido' }).last().click();
  await expect(page.getByText(/Pedido cancelado/)).toBeVisible();
});

test('pedidos en el teléfono sin desplazamiento horizontal @movil', async ({ page }) => {
  await login(page);
  await page.goto('/sales');
  const cards = page.locator('ul li a[href^="/sales/"]');
  await expect(cards.first()).toBeVisible();
  // Un pedido confirmado muestra el avance; uno cancelado, solo el aviso.
  await page.getByRole('button', { name: 'Confirmado', exact: true }).click();
  await expect(cards.first()).toContainText('Confirmado');
  await noHorizontalScroll(page);
  await cards.first().click();
  await expect(page.getByTestId('order-steps')).toBeVisible();
  await noHorizontalScroll(page);
});
