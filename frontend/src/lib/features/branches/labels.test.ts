import { describe, expect, it } from 'vitest';
import type { BranchOut } from '#lib/api/client.ts';
import { mapBranchOutToBranch } from '#lib/services/branches.ts';
import { BRANCH_ENUM_FIELDS, branchEnumLabel } from './labels';

describe('etiquetas de infraestructura de sucursal', () => {
  it('muestra la etiqueta en español y nunca el valor interno', () => {
    expect(branchEnumLabel('access_control', 'sin_control')).toBe('Sin control');
    expect(branchEnumLabel('water_source', 'red_publica')).toBe('Red pública');
    expect(branchEnumLabel('ac_system', 'mini_split')).toBe('Mini split');
    expect(branchEnumLabel('lighting', 'led')).toBe('LED');
  });

  it('sin dato muestra «—» y un valor desconocido queda legible', () => {
    expect(branchEnumLabel('construction_type', null)).toBe('—');
    expect(branchEnumLabel('construction_type', '')).toBe('—');
    expect(branchEnumLabel('floor_material', 'madera_tratada')).toBe('Madera tratada');
  });

  it('el mapeador no inventa valores cuando el campo está vacío', () => {
    const branch = mapBranchOutToBranch({
      id: 'b1',
      name: 'Sucursal',
      code: 'SUC',
      operational_status: 'active'
    } as unknown as BranchOut);
    expect(branch.constructionType).toBeNull();
    expect(branch.condition).toBeNull();
    expect(branch.internetType).toBeNull();
    expect(branch.waterSource).toBeNull();
    expect(branch.acSystem).toBeNull();
    expect(branch.lighting).toBeNull();
    expect(branch.accessControl).toBeNull();
    expect(branch.exteriorMaterial).toBeNull();
    expect(branch.floorMaterial).toBeNull();
    expect(branch.propertyType).toBeNull();
    expect(BRANCH_ENUM_FIELDS).toHaveLength(10);
  });
});
