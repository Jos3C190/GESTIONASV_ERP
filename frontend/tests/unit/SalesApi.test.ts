import { beforeEach, expect, it, vi } from 'vitest';

const apiFetchMock = vi.hoisted(() => vi.fn());
vi.mock('#lib/api/client.ts', () => ({ apiFetch: apiFetchMock }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({ branch: { id: 'branch-1' } }));

import { salesApi } from '../../src/lib/api/sales';

beforeEach(() => {
  apiFetchMock.mockReset();
  apiFetchMock.mockResolvedValue({ items: [], meta: {} });
});

it('envía la búsqueda de pedidos y cotizaciones sin espacios sobrantes', async () => {
  await salesApi.sales({ search: ' espiga ', status: 'confirmed' });
  expect(apiFetchMock.mock.calls[0]![0]).toBe(
    '/sales?branch_id=branch-1&status=confirmed&search=espiga&page=1&size=20'
  );
  await salesApi.quotations({ search: '   ' });
  expect(apiFetchMock.mock.calls[1]![0]).toBe(
    '/sales/quotations?branch_id=branch-1&page=1&size=20'
  );
});
