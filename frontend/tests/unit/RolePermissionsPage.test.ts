import { render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { HttpError } from '../../src/lib/api/client';
import RolePermissionsPage from '../../src/routes/(app)/roles/[id]/permissions/+page.svelte';

type Guard = (navigation: {
  type: string;
  shallow?: boolean;
  to: { url: URL } | null;
  cancel: () => void;
}) => void;

const mocks = vi.hoisted(() => ({
  guards: [] as Guard[],
  getRole: vi.fn(),
  listPermissions: vi.fn()
}));
vi.mock('$app/navigation', () => ({
  goto: vi.fn(),
  beforeNavigate: (guard: Guard) => mocks.guards.push(guard)
}));
vi.mock('$app/state', () => ({
  page: { params: { id: '2d7d5e4e-4929-471d-88a0-98ae5eb8f1cd' } }
}));
vi.mock('#lib/stores/permissions.svelte.ts', () => ({
  permissions: { hasPermission: () => true }
}));
vi.mock('#lib/api/client.ts', async (importOriginal) => {
  const original = await importOriginal<typeof import('../../src/lib/api/client')>();
  return {
    ...original,
    api: { roles: { get: mocks.getRole, listPermissions: mocks.listPermissions } }
  };
});

function leave() {
  const cancel = vi.fn();
  for (const guard of mocks.guards) {
    guard({ type: 'link', to: { url: new URL('http://localhost/dashboard') }, cancel });
  }
  return cancel;
}

beforeEach(() => {
  mocks.guards = [];
  mocks.getRole.mockReset();
  mocks.listPermissions
    .mockReset()
    .mockResolvedValue([
      { id: 'p1', code: 'users:read', module: 'users', description: 'Ver usuarios' }
    ]);
});

describe('Matriz de permisos', () => {
  it('deja salir cuando el rol no se pudo cargar', async () => {
    mocks.getRole.mockRejectedValue(new HttpError('not_found', 'Rol no encontrado.', 404));
    render(RolePermissionsPage);

    expect(await screen.findByText('Rol no encontrado.')).toBeInTheDocument();
    expect(screen.queryByText('Cambios sin guardar')).not.toBeInTheDocument();
    expect(leave()).not.toHaveBeenCalled();
  });

  it('deja salir sin preguntar si el rol cargó y no hubo cambios', async () => {
    mocks.getRole.mockResolvedValue({
      id: '2d7d5e4e-4929-471d-88a0-98ae5eb8f1cd',
      name: 'CAJERO',
      description: null,
      is_system: false,
      permissions: [{ id: 'p1', code: 'users:read', module: 'users', description: null }]
    });
    render(RolePermissionsPage);

    expect(await screen.findByText('CAJERO')).toBeInTheDocument();
    expect(screen.queryByText('Cambios sin guardar')).not.toBeInTheDocument();
    expect(leave()).not.toHaveBeenCalled();
  });
});
