import { render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));

import type { BranchOut } from '#lib/api/client.ts';
import { mapBranchOutToBranch } from '#lib/services/branches.ts';
import BranchTable from './BranchTable.svelte';

function branch(id: string, name: string, isHeadquarters = false) {
  return mapBranchOutToBranch({
    id,
    name,
    code: id.toUpperCase(),
    address: 'Dirección',
    city: 'San Miguel',
    phone: '2222-2222',
    manager: 'Encargado',
    manager_employee_id: null,
    manager_initials: 'EN',
    latitude: null,
    longitude: null,
    operational_status: 'active',
    employees: 3,
    warehouses: 1,
    opened_at: '2026-01-01',
    is_headquarters: isHeadquarters
  } as unknown as BranchOut);
}

const branches = [branch('hq', 'Casa matriz', true), branch('sm', 'Roosevelt')];

describe('BranchTable ventas del mes', () => {
  it('sin permiso no existe la columna de ventas', () => {
    render(BranchTable, { branches, selectedId: null, onSelect: () => {} });
    expect(screen.queryByText('Ventas mes')).not.toBeInTheDocument();
  });

  it('con permiso muestra el monto real también en la matriz, que puede vender', () => {
    render(BranchTable, {
      branches,
      selectedId: null,
      onSelect: () => {},
      sales: new Map([
        ['sm', { netSales: 1250.5, documents: 4 }],
        ['hq', { netSales: 980, documents: 3 }]
      ])
    });
    expect(screen.getByText('Ventas mes')).toBeInTheDocument();
    expect(screen.getAllByText('$1,250.50').length).toBeGreaterThan(0);
    expect(screen.getAllByText('$980.00').length).toBeGreaterThan(0);
    expect(screen.queryByText('No aplica')).not.toBeInTheDocument();
  });
});
