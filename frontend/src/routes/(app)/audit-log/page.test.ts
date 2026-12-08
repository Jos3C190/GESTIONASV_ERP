import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { listAudit, getAudit, listUsers, access } = vi.hoisted(() => ({
  listAudit: vi.fn(),
  getAudit: vi.fn(),
  listUsers: vi.fn(),
  access: { detail: false, users: false }
}));

vi.mock('#lib/api/client.ts', () => ({
  api: { audit: { list: listAudit, get: getAudit }, users: { list: listUsers } },
  HttpError: class HttpError extends Error {}
}));
vi.mock('#lib/stores/permissions.svelte.ts', () => ({
  permissions: {
    hasPermission: (code: string) =>
      (code === 'logs.detail' && access.detail) || (code === 'users:read' && access.users)
  }
}));
vi.mock('#lib/stores/company.svelte.ts', () => ({ company: { id: 'company-1' } }));
vi.mock('#lib/stores/branch.svelte.ts', () => ({ branch: { id: null } }));

import AuditLogPage from './+page.svelte';

const emptyPage = { items: [], meta: { page: 1, size: 20, total: 0, pages: 0 } };

function entry(overrides: Record<string, unknown> = {}) {
  return {
    id: 'log-1',
    user_id: 'user-1',
    user_username: 'cajera.ana',
    user_employee_name: 'Ana Martínez',
    company_id: 'company-1',
    branch_id: null,
    action: 'UPDATE',
    resource_type: 'products',
    resource_id: null,
    before_state: null,
    after_state: null,
    ip_address: null,
    user_agent: null,
    status: 'success',
    metadata: null,
    created_at: '2026-12-08T15:00:00Z',
    ...overrides
  };
}

describe('AuditLogPage', () => {
  beforeEach(() => {
    listAudit.mockReset();
    getAudit.mockReset();
    access.detail = false;
    access.users = false;
    listAudit.mockResolvedValue(emptyPage);
    listUsers.mockReset();
    listUsers.mockResolvedValue({ items: [], meta: { page: 1, size: 100, total: 0, pages: 1 } });
  });

  it('finds a user to filter by typing part of the name or email', async () => {
    access.users = true;
    listUsers.mockResolvedValue({
      items: [
        { id: 'user-1', username: 'cajera.ana', email: 'ana@lorena.test' },
        { id: 'user-2', username: 'admin', email: 'admin@lorena.test' }
      ],
      meta: { page: 1, size: 100, total: 2, pages: 1 }
    });
    render(AuditLogPage);
    const filter = await screen.findByRole('combobox', { name: 'Usuario' });
    await fireEvent.focus(filter);
    await fireEvent.input(filter, { target: { value: 'ana@' } });
    const list = screen.getByRole('listbox', { name: 'Usuario' });
    expect(within(list).getAllByRole('option')).toHaveLength(1);
    await fireEvent.click(within(list).getByRole('option', { name: /cajera\.ana/ }));

    await waitFor(() =>
      expect(listAudit).toHaveBeenLastCalledWith(expect.objectContaining({ user_id: 'user-1' }))
    );
  });

  it('shows who did each action: employee name with username, or the username alone', async () => {
    listAudit.mockResolvedValue({
      items: [
        entry(),
        entry({ id: 'log-2', user_username: 'admin', user_employee_name: null }),
        entry({ id: 'log-3', user_id: null, user_username: null, user_employee_name: null })
      ],
      meta: { page: 1, size: 20, total: 3, pages: 1 }
    });
    render(AuditLogPage);

    expect(await screen.findByRole('columnheader', { name: 'Usuario' })).toBeInTheDocument();
    const actors = screen.getAllByTestId('audit-actor').map((cell) => cell.textContent?.trim());
    expect(actors[0]).toContain('Ana Martínez');
    expect(actors[0]).toContain('@cajera.ana');
    expect(actors[1]).toBe('admin');
    expect(actors[2]).toBe('Sistema');
  });

  it('shows the user and employee in the event detail', async () => {
    access.detail = true;
    listAudit.mockResolvedValue({
      items: [entry()],
      meta: { page: 1, size: 20, total: 1, pages: 1 }
    });
    getAudit.mockResolvedValue(entry());
    render(AuditLogPage);

    const cell = await screen.findByText('Ana Martínez');
    await fireEvent.click(cell);

    const dialog = await screen.findByRole('dialog');
    expect(dialog).toHaveTextContent('Ana Martínez');
    expect(dialog).toHaveTextContent('@cajera.ana');
    expect(dialog).toHaveTextContent('user-1');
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
