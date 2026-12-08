import { describe, expect, it } from 'vitest';
import { INSPECTION_MAX_PHOTOS, photoSlots, setPhoto } from './inspection-photos';

describe('inspection photos', () => {
  it('ofrece una casilla vacía mientras quepa otra foto', () => {
    expect(photoSlots([])).toEqual(['']);
    expect(photoSlots(['a'])).toEqual(['a', '']);
    const full = Array.from({ length: INSPECTION_MAX_PHOTOS }, (_, index) => `f${index}`);
    expect(photoSlots(full)).toEqual(full);
  });

  it('agrega en la casilla vacía y reemplaza en una tomada', () => {
    expect(setPhoto(['a'], 1, 'b')).toEqual(['a', 'b']);
    expect(setPhoto(['a', 'b'], 0, 'c')).toEqual(['c', 'b']);
  });

  it('al quitar una foto las siguientes suben un lugar', () => {
    expect(setPhoto(['a', 'b', 'c'], 1, '')).toEqual(['a', 'c']);
    expect(setPhoto(['a'], 1, '')).toEqual(['a']);
  });
});
