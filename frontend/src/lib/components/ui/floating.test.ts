import { afterEach, describe, expect, it, vi } from 'vitest';
import { placeFloating } from './floating';

function rect(top: number, left: number, width: number, height: number): DOMRect {
  return {
    top,
    left,
    width,
    height,
    bottom: top + height,
    right: left + width,
    x: left,
    y: top,
    toJSON: () => ({})
  } as DOMRect;
}

function setup(anchorTop: number, panelHeight: number, origin = { top: 0, left: 0 }) {
  const anchor = document.createElement('div');
  const panel = document.createElement('div');
  anchor.getBoundingClientRect = () => rect(anchorTop, 40, 300, 36);
  panel.getBoundingClientRect = () => rect(origin.top, origin.left, 300, panelHeight);
  Object.defineProperty(panel, 'offsetHeight', {
    get: () => Math.min(panelHeight, parseFloat(panel.style.maxHeight) || panelHeight)
  });
  return { anchor, panel };
}

afterEach(() => vi.unstubAllGlobals());

describe('placeFloating', () => {
  it('abre la lista debajo del campo con posición fija y el mismo ancho', () => {
    vi.stubGlobal('innerHeight', 800);
    const { anchor, panel } = setup(100, 200);
    placeFloating(panel, anchor);

    expect(panel.style.position).toBe('fixed');
    expect(panel.style.width).toBe('300px');
    expect(panel.style.left).toBe('40px');
    expect(panel.style.top).toBe('140px');
    expect(panel.dataset.placement).toBe('bottom');
  });

  it('la abre hacia arriba cuando no cabe debajo', () => {
    vi.stubGlobal('innerHeight', 800);
    const { anchor, panel } = setup(700, 200);
    placeFloating(panel, anchor);

    expect(panel.dataset.placement).toBe('top');
    expect(panel.style.top).toBe('496px');
  });

  it('compensa el desplazamiento de un contenedor con transform', () => {
    vi.stubGlobal('innerHeight', 800);
    const { anchor, panel } = setup(100, 200, { top: 30, left: 10 });
    placeFloating(panel, anchor);

    expect(panel.style.left).toBe('30px');
    expect(panel.style.top).toBe('110px');
  });
});
