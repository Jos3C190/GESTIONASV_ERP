/** Fotos de una falla de la inspección: hasta cinco, en el orden en que se tomaron. */

export const INSPECTION_MAX_PHOTOS = 5;

/** Las casillas que se muestran: las fotos tomadas y, si cabe otra, una vacía para la siguiente. */
export function photoSlots(photos: readonly string[]): string[] {
  return photos.length < INSPECTION_MAX_PHOTOS ? [...photos, ''] : [...photos];
}

/**
 * Lo que queda al subir, reemplazar o quitar la foto de una casilla. Quitar no deja un hueco:
 * las siguientes suben un lugar.
 */
export function setPhoto(photos: readonly string[], index: number, url: string): string[] {
  const next = [...photos];
  if (!url) {
    if (index < next.length) next.splice(index, 1);
    return next;
  }
  if (index >= next.length) next.push(url);
  else next[index] = url;
  return next.slice(0, INSPECTION_MAX_PHOTOS);
}
