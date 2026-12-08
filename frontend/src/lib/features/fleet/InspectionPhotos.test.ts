import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import InspectionPhotos from './InspectionPhotos.svelte';

afterEach(cleanup);

describe('InspectionPhotos', () => {
  it('muestra cada foto como miniatura que se abre en una pestaña nueva', () => {
    render(InspectionPhotos, {
      urls: ['https://cdn.test/a.jpg', 'https://cdn.test/b.jpg'],
      item: 'Espejos'
    });
    expect(screen.getAllByRole('link')).toHaveLength(2);
    const second = screen.getByRole('link', { name: /Abrir foto 2 de Espejos/ });
    expect(second.getAttribute('href')).toBe('https://cdn.test/b.jpg');
    expect(second.getAttribute('target')).toBe('_blank');
    expect(second.getAttribute('rel')).toContain('noopener');
    expect(second.textContent?.trim()).toBe('Foto 2');
    expect(screen.getByRole('list', { name: 'Fotos de Espejos' })).toBeTruthy();
  });

  it('no dibuja nada sin fotos', () => {
    const { container } = render(InspectionPhotos, { urls: [], item: 'Frenos' });
    expect(container.querySelector('ul')).toBeNull();
  });
});
