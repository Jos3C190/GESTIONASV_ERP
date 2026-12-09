import { describe, expect, it } from 'vitest';
import { combinedDiscountPercent } from './combined-discount.ts';

describe('combinedDiscountPercent', () => {
  it('aplica los descuentos en cascada, no los suma', () => {
    expect(combinedDiscountPercent('100', '100', '10', '5')).toBe('14.50');
  });

  it('una línea sin descuento queda con el global', () => {
    expect(combinedDiscountPercent('50', '50', '0', '5')).toBe('5.00');
  });

  it('sin descuento global no hay real distinto', () => {
    expect(combinedDiscountPercent('100', '100', '10', '0')).toBeNull();
    expect(combinedDiscountPercent('100', '100', '10', null)).toBeNull();
  });

  it('con precio manual mide contra el precio de lista', () => {
    expect(combinedDiscountPercent('100', '90', '0', '10')).toBe('19.00');
  });

  it('sin precio de lista usa el precio unitario', () => {
    expect(combinedDiscountPercent(null, '20', '10', '10')).toBe('19.00');
  });
});
