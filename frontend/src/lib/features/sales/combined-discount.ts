/**
 * Descuento real de una línea cuando además hay descuento global.
 *
 * Los descuentos se aplican en cascada (primero el de la línea y luego el global sobre lo que
 * queda), así que no se suman: 10 % de línea y 5 % global dan 14.5 % real, no 15 %. Si la línea
 * tiene precio manual, el resultado se mide contra el precio de lista. Devuelve `null` cuando no
 * hay descuento global, porque entonces el real es el mismo de la línea.
 */
export function combinedDiscountPercent(
  listPrice: string | null,
  unitPrice: string,
  lineDiscountPercent: string,
  globalDiscountPercent: string | null | undefined
): string | null {
  const global = Number(globalDiscountPercent ?? 0);
  if (!(global > 0)) return null;
  const unit = Number(unitPrice);
  const net = unit * (1 - Number(lineDiscountPercent) / 100) * (1 - global / 100);
  const list = Number(listPrice ?? 0);
  const base = list > 0 ? list : unit;
  if (!(base > 0)) return null;
  const percent = Math.max(0, ((base - net) / base) * 100);
  return percent.toFixed(2);
}
