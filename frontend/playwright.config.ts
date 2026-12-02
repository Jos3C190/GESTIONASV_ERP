import { defineConfig, devices } from '@playwright/test';

/**
 * Pruebas de navegador contra el entorno local ya levantado (`make up`). No forman parte del CI:
 * usan los datos de demostración y las credenciales de las variables de entorno (ver tests/e2e).
 */
export default defineConfig({
  testDir: './tests/e2e',
  timeout: 120_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    locale: 'es-SV',
    timezoneId: 'America/El_Salvador'
  },
  projects: [
    {
      name: 'escritorio',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1366, height: 900 } },
      grepInvert: /@movil/
    },
    { name: 'movil', use: { ...devices['Pixel 7'] }, grep: /@movil/ }
  ]
});
