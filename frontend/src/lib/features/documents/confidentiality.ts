/**
 * Visibilidad de un documento del expediente de empleados.
 *
 * Refleja las reglas del backend (`employee_documents:restricted`): un documento
 * restringido del expediente solo lo ven quienes tienen ese permiso y el
 * superadministrador; para los demás no aparece en listas, búsquedas ni descargas.
 * Fuera del expediente de empleados las dos opciones se tratan igual.
 */
export type Confidentiality = 'internal' | 'restricted';

export const CONFIDENTIALITY_OPTIONS: { value: Confidentiality; label: string }[] = [
  { value: 'restricted', label: 'Restringido' },
  { value: 'internal', label: 'Interno' }
];

const EMPLOYEE_HELP: Record<Confidentiality, string> = {
  internal:
    'Interno: lo ve cualquier usuario que pueda consultar los expedientes de empleados.',
  restricted:
    'Restringido: solo lo ven quienes tienen el permiso «Consultar documentos restringidos del expediente» (por defecto, Recursos Humanos). Para los demás, el documento no aparece.'
};

/** Explicación de la opción elegida en el expediente de empleados. */
export function employeeConfidentialityHelp(value: string): string {
  return EMPLOYEE_HELP[value as Confidentiality] ?? '';
}
