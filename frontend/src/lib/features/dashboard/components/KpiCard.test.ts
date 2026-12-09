import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import KpiCard from './KpiCard.svelte';

const icon = 'M5 12h14';

describe('KpiCard', () => {
  it('sin variación ni tendencia solo muestra el valor y la ayuda', () => {
    const { container } = render(KpiCard, {
      label: 'Empleados',
      value: 1250,
      hint: 'Registrados en este contexto',
      icon
    });
    expect(screen.getByText('1,250')).toBeTruthy();
    expect(screen.getByText('Registrados en este contexto')).toBeTruthy();
    expect(screen.queryByText(/sin cambios|%/)).toBeNull();
    expect(container.querySelectorAll('svg')).toHaveLength(1);
  });

  it('dibuja la variación real con su referencia y la tendencia', () => {
    const { container } = render(KpiCard, {
      label: 'Eventos hoy',
      value: 15,
      change: -12.5,
      changeLabel: 'vs. promedio de 7 días',
      sparkline: [3, 8, 15],
      icon
    });
    expect(screen.getByText(/12.5%/)).toBeTruthy();
    expect(screen.getByText('vs. promedio de 7 días')).toBeTruthy();
    expect(container.querySelector('linearGradient')).not.toBeNull();
  });
});
