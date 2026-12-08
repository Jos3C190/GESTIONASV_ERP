import type { SmartOption } from '#lib/components/ui/SmartSelect.svelte';
import type { Driver } from './api.ts';

/**
 * Conductores como opciones de un select con búsqueda: el nombre como etiqueta y el
 * código de empleado (más el detalle que pida la pantalla) como descripción, para que
 * se pueda buscar por cualquiera de los dos.
 */
export function driverOptions(
  drivers: Driver[],
  detail: (driver: Driver) => string[] = () => []
): SmartOption[] {
  return drivers.map((driver) => ({
    value: driver.id,
    label: driver.employee.name,
    description: [driver.employee.code, ...detail(driver)].filter(Boolean).join(' · ')
  }));
}
