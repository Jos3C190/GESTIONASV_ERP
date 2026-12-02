import { defineConfig, devices } from '@playwright/test';

/**
 * Suite E2E de navegador (GestionaSV ERP).
 * Por defecto apunta al servidor AWS (`http://3.138.246.163:3002`), y acepta `E2E_BASE_URL`
 * (ej. `https://3-138-246-163.sslip.io`).
 */
export default defineConfig({
  testDir: './tests/e2e',
  timeout: 120_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]],
  use: {
    baseURL:
      process.env.E2E_BASE_URL ??
      (process.env.PUBLIC_API_URL ? 'http://localhost:5173' : 'http://3.138.246.163:3002'),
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
