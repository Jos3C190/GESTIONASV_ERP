import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { listAudit } = vi.hoisted(() => ({ listAudit: vi.fn() }));

vi.mock('#lib/api/client.ts', () => ({
  api: { audit: { list: listAudit }, users: { list: vi.fn() } },
  HttpError: class HttpError extends Error {}
}));
vi.mock('#lib/stores/permissions.svelte.ts', () => ({
  permissions: { hasPermission: () => false }
}));
vi.mock('#lib/stores/company.svelte.ts', () => ({ company: { id: 'company-1' } }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({ branch: { id: null } }));

import AuditLogPage from './+page.svelte';

const emptyPage = { items: [], meta: { page: 1, size: 20, total: 0, pages: 0 } };

describe('AuditLogPage', () => {
  beforeEach(() => {
    listAudit.mockReset();
    listAudit.mockResolvedValue(emptyPage);
  });

  it('labels every filter for assistive technology', async () => {
    render(AuditLogPage);
    expect(screen.getByLabelText('Filtrar por acción')).toBeInTheDocument();
    expect(screen.getByLabelText('Filtrar por resultado')).toBeInTheDocument();
    expect(screen.getByLabelText('Filtrar por recurso')).toBeInTheDocument();
    expect(screen.getByLabelText('Fecha inicial')).toBeInTheDocument();
    expect(screen.getByLabelText('Fecha final')).toBeInTheDocument();
  });

  it('explains an empty log without filters and offers no reset', async () => {
    render(AuditLogPage);
    expect(await screen.findByText('Todavía no hay eventos en la bitácora.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Limpiar filtros' })).not.toBeInTheDocument();
  });

  it('clears the filters from the empty state', async () => {
    render(AuditLogPage);
    await screen.findByText('Todavía no hay eventos en la bitácora.');
    const start = screen.getByLabelText('Fecha inicial') as HTMLInputElement;
    await fireEvent.input(start, { target: { value: '2026-12-01' } });

    expect(
      await screen.findByText('No hay eventos que coincidan con los filtros.')
    ).toBeInTheDocument();
    await fireEvent.click(screen.getByRole('button', { name: 'Limpiar filtros' }));

    expect(start.value).toBe('');
    expect(await screen.findByText('Todavía no hay eventos en la bitácora.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Limpiar filtros' })).not.toBeInTheDocument();
  });
});
