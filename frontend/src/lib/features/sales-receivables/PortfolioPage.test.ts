import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { beforeEach, expect, it, vi } from 'vitest';
import type { CustomerSummary } from '#lib/types/sales-receivables.ts';

const { salesReceivablesApi, gotoMock } = vi.hoisted(() => ({
  salesReceivablesApi: { portfolio: vi.fn() },
  gotoMock: vi.fn()
}));
vi.mock('#lib/api/sales-receivables.ts', () => ({ salesReceivablesApi }));
vi.mock('$app/navigation', () => ({ goto: gotoMock }));

import PortfolioPage from './PortfolioPage.svelte';

const ZERO = { current: '0', '1_30': '0', '31_60': '0', '61_90': '0', over_90: '0' };

function row(
  id: string,
  name: string,
  balance: string,
  overdue = '0',
  aging: Partial<typeof ZERO> = {}
): CustomerSummary {
  return {
    customer: { id, name, code: `CLI-${id}` },
    balance,
    overdue,
    credit: '0',
    aging: { ...ZERO, ...aging },
    oldest_due: balance === '0' ? null : '2026-11-20'
  } as CustomerSummary;
}

beforeEach(() => {
  salesReceivablesApi.portfolio.mockReset();
  gotoMock.mockReset();
});

function names(): string[] {
  const table = screen.getByRole('table');
  return within(table)
    .getAllByRole('row')
    .slice(1)
    .map((tr) => tr.querySelector('a')!.textContent!.trim());
}

it('muestra solo los clientes con saldo, los atrasados primero; la fila abre la cuenta', async () => {
  salesReceivablesApi.portfolio.mockResolvedValue([
    row('1', 'Al día', '300.00', '0', { current: '300.00' }),
    row('2', 'Sin deuda', '0'),
    row('3', 'Atrasado', '100.00', '100.00', { '1_30': '100.00' })
  ]);
  render(PortfolioPage);

  expect(await screen.findByText('Antigüedad de los saldos')).toBeInTheDocument();
  expect(names()).toEqual(['Atrasado', 'Al día']);
  expect(screen.getByText('1 cliente atrasado')).toBeInTheDocument();

  await fireEvent.click(screen.getByRole('button', { name: /Vencidos/ }));
  expect(names()).toEqual(['Atrasado']);
  await fireEvent.click(screen.getByRole('button', { name: /Todos/ }));
  expect(names()).toEqual(['Atrasado', 'Al día', 'Sin deuda']);

  await fireEvent.click(within(screen.getByRole('table')).getAllByRole('row')[2]!);
  expect(gotoMock).toHaveBeenCalledWith('/sales/receivables/1');
});

it('avisa cuando la búsqueda no encuentra a nadie y deja quitar el filtro', async () => {
  salesReceivablesApi.portfolio.mockResolvedValue([row('1', 'Cafetería', '10.00')]);
  render(PortfolioPage);

  await fireEvent.input(await screen.findByPlaceholderText('Buscar cliente por nombre o código'), {
    target: { value: 'zzz' }
  });
  expect(screen.getByText('Ningún cliente coincide.')).toBeInTheDocument();
  await fireEvent.click(screen.getByRole('button', { name: 'Quitar filtros' }));
  expect(names()).toEqual(['Cafetería']);
});

it('sin saldos pendientes muestra el estado vacío', async () => {
  salesReceivablesApi.portfolio.mockResolvedValue([row('1', 'Sin deuda', '0')]);
  render(PortfolioPage);
  expect(await screen.findByText('No hay cuentas por cobrar.')).toBeInTheDocument();
});
