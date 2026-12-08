import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Driver } from '#lib/features/drivers/api.ts';
import type { FleetVehicle } from './api';

const { driversApi } = vi.hoisted(() => ({
  driversApi: {
    forBranch: vi.fn(),
    vehicleAssignments: vi.fn(),
    assign: vi.fn(),
    endAssignment: vi.fn()
  }
}));
vi.mock('#lib/features/drivers/api.ts', () => ({ driversApi }));
vi.mock('#lib/stores/permissions.svelte.ts', () => ({
  permissions: { hasPermission: (code: string) => code === 'drivers:assign' }
}));
vi.mock('#lib/stores/confirmation.svelte.ts', () => ({ confirmation: { request: vi.fn() } }));

import VehicleDriverPanel from './VehicleDriverPanel.svelte';

afterEach(cleanup);

function driver(id: string, name: string, code: string, blocked = false): Driver {
  return {
    id,
    employee: {
      id: `emp-${id}`,
      code,
      name,
      initials: name.slice(0, 2).toUpperCase(),
      document_id: null,
      phone: null,
      photo_url: null,
      position: null,
      status: 'activo'
    },
    branch_id: 'branch-1',
    branch_name: 'Central',
    license: {
      license_class: 'pesada',
      number: null,
      expires_on: null,
      document_id: null
    },
    status: 'active',
    status_reason: null,
    notes: null,
    vehicle: null,
    compliance: {
      state: blocked ? 'blocked' : 'ok',
      issues: blocked
        ? [{ code: 'license', severity: 'blocking', message: 'Licencia vencida' }]
        : []
    },
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z'
  } as unknown as Driver;
}

const vehicle = {
  id: 'vehicle-1',
  branch_id: 'branch-1',
  branch_name: 'Central',
  status: 'active',
  driver: null
} as unknown as FleetVehicle;

describe('VehicleDriverPanel', () => {
  it('finds a driver by name or employee code and assigns them', async () => {
    driversApi.forBranch.mockResolvedValue({
      items: [
        driver('d1', 'Ana Martínez', 'EMP-001'),
        driver('d2', 'Luis Pérez', 'EMP-002', true),
        driver('d3', 'Carlos Ruiz', 'EMP-003')
      ]
    });
    driversApi.vehicleAssignments.mockResolvedValue([]);
    driversApi.assign.mockResolvedValue({});
    const onchanged = vi.fn();
    render(VehicleDriverPanel, { vehicle, onchanged });

    const field = await screen.findByRole('combobox', { name: 'Conductor' });
    await fireEvent.focus(field);
    await fireEvent.input(field, { target: { value: 'emp-003' } });
    expect(screen.getAllByRole('option')).toHaveLength(1);
    await fireEvent.click(screen.getByRole('option', { name: /Carlos Ruiz/ }));
    expect(field).toHaveValue('Carlos Ruiz');

    await fireEvent.click(screen.getByRole('button', { name: 'Asignar' }));
    await waitFor(() =>
      expect(driversApi.assign).toHaveBeenCalledWith('vehicle-1', 'd3', undefined, {
        expected_end_on: null,
        covers_driver_id: null
      })
    );
    expect(onchanged).toHaveBeenCalledOnce();
  });

  it('marks a driver who is not fit and explains why after choosing them', async () => {
    driversApi.forBranch.mockResolvedValue({
      items: [driver('d2', 'Luis Pérez', 'EMP-002', true)]
    });
    driversApi.vehicleAssignments.mockResolvedValue([]);
    render(VehicleDriverPanel, { vehicle, onchanged: vi.fn() });

    const field = await screen.findByRole('combobox', { name: 'Conductor' });
    await fireEvent.focus(field);
    const option = screen.getByRole('option', { name: /Luis Pérez/ });
    expect(option).toHaveTextContent('no apto');
    await fireEvent.click(option);

    expect(screen.getByText('Licencia vencida')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Asignar' })).toBeDisabled();
  });
});
