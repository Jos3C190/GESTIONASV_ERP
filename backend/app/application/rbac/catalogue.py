"""Permission catalogue — single source of truth for seed and validation.

Format: `recurso:accion`. Adding a new permission = adding a row here +
re-running `seed`. The catalogue is intentionally explicit (not introspected
from decorators) so it survives refactors and can be audited.

Grouped by module for the UI matrix.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PermissionSpec:
    code: str
    description: str
    module: str


PERMISSION_CATALOGUE: Sequence[PermissionSpec] = (
    # --- users ---
    PermissionSpec("users:read", "Ver usuarios", "users"),
    PermissionSpec("users:create", "Crear usuarios", "users"),
    PermissionSpec("users:update", "Editar usuarios", "users"),
    PermissionSpec("users:deactivate", "Desactivar usuarios", "users"),
    PermissionSpec("users:delete", "Eliminar usuarios lógicamente", "users"),
    PermissionSpec("users:restore", "Restaurar usuarios eliminados", "users"),
    PermissionSpec("users:force_password_reset", "Forzar reseteo de contraseña", "users"),
    PermissionSpec("users:unlock", "Desbloquear cuentas", "users"),
    # --- ai ---
    PermissionSpec("ai_assistant:use", "Consultar al asistente de IA", "ai"),
    # --- employees ---
    PermissionSpec("employees:read", "Ver empleados", "employees"),
    PermissionSpec("employees:create", "Crear empleados", "employees"),
    PermissionSpec("employees:update", "Editar empleados", "employees"),
    PermissionSpec("employees:delete", "Eliminar empleados", "employees"),
    PermissionSpec("employees:restore", "Restaurar empleados eliminados", "employees"),
    PermissionSpec("media.upload", "Cargar imágenes", "media"),
    PermissionSpec("media.delete", "Eliminar imágenes", "media"),
    PermissionSpec("documents:read", "Consultar documentos", "documents"),
    PermissionSpec("documents:upload", "Cargar documentos", "documents"),
    PermissionSpec("documents:update", "Editar metadatos documentales", "documents"),
    PermissionSpec("documents:download", "Descargar documentos", "documents"),
    PermissionSpec("documents:delete", "Enviar documentos a la papelera", "documents"),
    PermissionSpec("documents:restore", "Restaurar documentos", "documents"),
    PermissionSpec("documents:process", "Procesar documentos y reintentar OCR", "documents"),
    PermissionSpec(
        "documents:manage_folders", "Gestionar carpetas del espacio general", "documents"
    ),
    PermissionSpec(
        "documents:categories", "Gestionar categorías documentales generales", "documents"
    ),
    PermissionSpec(
        "employee_documents:read", "Consultar expedientes documentales de empleados", "documents"
    ),
    PermissionSpec(
        "employee_documents:upload", "Cargar documentos al expediente de empleados", "documents"
    ),
    PermissionSpec(
        "employee_documents:update", "Editar metadatos del expediente de empleados", "documents"
    ),
    PermissionSpec(
        "employee_documents:download",
        "Descargar documentos del expediente de empleados",
        "documents",
    ),
    PermissionSpec(
        "employee_documents:delete", "Enviar documentos del expediente a la papelera", "documents"
    ),
    PermissionSpec(
        "employee_documents:restore", "Restaurar documentos del expediente", "documents"
    ),
    PermissionSpec("employee_documents:process", "Procesar documentos del expediente", "documents"),
    PermissionSpec(
        "employee_documents:restricted",
        "Consultar documentos restringidos del expediente",
        "documents",
    ),
    PermissionSpec(
        "employee_documents:manage_categories",
        "Gestionar categorías del expediente de empleados",
        "documents",
    ),
    PermissionSpec("departments:manage", "Gestionar departamentos", "employees"),
    PermissionSpec("departments:delete", "Eliminar departamentos lógicamente", "employees"),
    PermissionSpec("departments:restore", "Restaurar departamentos eliminados", "employees"),
    # --- commercial masters ---
    PermissionSpec("reference_data:read", "Consultar catálogos de referencia", "catalog"),
    PermissionSpec("products:read", "Ver productos y sus categorías", "products"),
    PermissionSpec("products:manage", "Gestionar productos y sus categorías", "products"),
    PermissionSpec("products:images", "Gestionar la galería de imágenes de productos", "products"),
    PermissionSpec("products:variants", "Gestionar familias, atributos y variantes", "products"),
    PermissionSpec("products:master_data", "Gestionar la ficha maestra del producto", "products"),
    PermissionSpec("products:identifiers", "Gestionar identificadores del producto", "products"),
    PermissionSpec("products:suppliers", "Gestionar proveedores del producto", "products"),
    PermissionSpec("products:lifecycle", "Cambiar el ciclo de vida del producto", "products"),
    PermissionSpec("products:fiscal", "Gestionar la clasificación fiscal del producto", "products"),
    PermissionSpec("products:delete", "Eliminar productos lógicamente", "products"),
    PermissionSpec("products:restore", "Restaurar productos eliminados", "products"),
    PermissionSpec("product_categories:delete", "Eliminar categorías de productos", "products"),
    PermissionSpec("product_categories:restore", "Restaurar categorías de productos", "products"),
    PermissionSpec("units:read", "Consultar unidades de medida", "units"),
    PermissionSpec("units:create", "Crear unidades personalizadas", "units"),
    PermissionSpec("units:update", "Editar unidades personalizadas", "units"),
    PermissionSpec("units:activate", "Activar unidades para una empresa", "units"),
    PermissionSpec("units:deactivate", "Desactivar unidades para una empresa", "units"),
    PermissionSpec("units:delete", "Eliminar unidades personalizadas", "units"),
    PermissionSpec("units:restore", "Restaurar unidades personalizadas", "units"),
    PermissionSpec("units:manage_global", "Administrar el catálogo global de unidades", "units"),
    PermissionSpec("suppliers:read", "Ver proveedores", "suppliers"),
    PermissionSpec("suppliers:manage", "Gestionar proveedores y contactos", "suppliers"),
    PermissionSpec(
        "suppliers:images", "Gestionar imágenes de proveedores y contactos", "suppliers"
    ),
    PermissionSpec("suppliers:tax_identifiers", "Gestionar identificadores fiscales", "suppliers"),
    PermissionSpec("suppliers:addresses", "Gestionar direcciones de proveedores", "suppliers"),
    PermissionSpec(
        "suppliers:bank_accounts", "Gestionar cuentas bancarias enmascaradas", "suppliers"
    ),
    PermissionSpec("suppliers:delete", "Eliminar proveedores y contactos", "suppliers"),
    PermissionSpec("suppliers:restore", "Restaurar proveedores y contactos", "suppliers"),
    # --- purchase requests ---
    PermissionSpec("purchase_requests:read", "Ver solicitudes de compra", "purchase_requests"),
    PermissionSpec(
        "purchase_requests:create",
        "Crear, editar y enviar solicitudes propias",
        "purchase_requests",
    ),
    PermissionSpec(
        "purchase_requests:manage",
        "Crear, editar, enviar y cancelar solicitudes",
        "purchase_requests",
    ),
    PermissionSpec(
        "purchase_requests:approve", "Aprobar o rechazar solicitudes", "purchase_requests"
    ),
    # --- purchases / receiving ---
    PermissionSpec("purchases:read", "Ver compras y recepciones", "purchases"),
    PermissionSpec(
        "purchases:manage",
        "Crear, editar y cancelar borradores de recepción",
        "purchases",
    ),
    PermissionSpec("purchases:receive", "Confirmar recepciones de órdenes de compra", "purchases"),
    PermissionSpec("purchases:verify", "Verificar y cerrar recepciones de compra", "purchases"),
    # --- retaceo ---
    PermissionSpec("retaceos:read", "Ver retaceos y costos landed", "retaceos"),
    PermissionSpec("retaceos:manage", "Crear, editar y cancelar retaceos", "retaceos"),
    PermissionSpec(
        "retaceos:calculate",
        "Calcular distribución de costos de retaceo",
        "retaceos",
    ),
    PermissionSpec("retaceos:verify", "Verificar y cerrar retaceos", "retaceos"),
    # --- purchase orders ---
    PermissionSpec("purchase_orders:read", "Ver órdenes de compra", "purchase_orders"),
    PermissionSpec(
        "purchase_orders:manage",
        "Crear, editar, enviar a aprobación y cancelar órdenes de compra",
        "purchase_orders",
    ),
    PermissionSpec(
        "purchase_orders:approve",
        "Aprobar órdenes de compra",
        "purchase_orders",
    ),
    PermissionSpec("purchase_orders:send", "Enviar órdenes de compra aprobadas", "purchase_orders"),
    PermissionSpec(
        "expense_types:manage",
        "Administrar tipos de gasto de compras",
        "purchase_orders",
    ),
    # --- purchase quotations ---
    PermissionSpec(
        "purchase_quotations:read",
        "Ver solicitudes de cotización, ofertas y comparativas",
        "purchase_quotations",
    ),
    PermissionSpec(
        "purchase_quotations:manage",
        "Crear, enviar, registrar y evaluar cotizaciones",
        "purchase_quotations",
    ),
    PermissionSpec(
        "purchase_quotations:select", "Adjudicar ofertas de compra", "purchase_quotations"
    ),
    # --- sales ---
    PermissionSpec("sales_customers:read", "Consultar clientes de venta", "customers"),
    PermissionSpec("sales_customers:manage", "Crear, editar y desactivar clientes", "customers"),
    PermissionSpec("sales_quotations:read", "Consultar cotizaciones de venta", "sales"),
    PermissionSpec("sales_quotations:manage", "Crear y editar borradores de cotización", "sales"),
    PermissionSpec("sales_quotations:confirm", "Confirmar y cancelar cotizaciones", "sales"),
    PermissionSpec("sales_quotations:convert", "Convertir cotizaciones en ventas", "sales"),
    PermissionSpec("sales:read", "Consultar ventas", "sales"),
    PermissionSpec("sales:manage", "Editar borradores de venta", "sales"),
    PermissionSpec("sales:confirm", "Confirmar ventas", "sales"),
    PermissionSpec("sales:cancel", "Cancelar ventas con motivo", "sales"),
    PermissionSpec("sales_invoices:read", "Consultar los documentos fiscales emitidos", "sales"),
    PermissionSpec(
        "sales_invoices:issue", "Facturar pedidos y reintentar documentos fiscales", "sales"
    ),
    PermissionSpec(
        "sales_invoices:contingency", "Activar y cerrar contingencias de facturación", "sales"
    ),
    PermissionSpec(
        "sales_invoices:invalidate", "Invalidar y corregir documentos fiscales emitidos", "sales"
    ),
    PermissionSpec(
        "sales_invoices:notes",
        "Emitir notas de crédito y de débito sobre un crédito fiscal",
        "sales",
    ),
    PermissionSpec(
        "sales_invoices:returns", "Registrar y anular eventos de retorno sobre facturas", "sales"
    ),
    PermissionSpec(
        "sales_receivables:read",
        "Ver la cartera, los estados de cuenta y los recibos de cobro",
        "sales",
    ),
    PermissionSpec(
        "sales_receivables:collect",
        "Registrar y anular recibos de cobro y comprobantes de retención",
        "sales",
    ),
    PermissionSpec(
        "sales_credit:authorize",
        "Autorizar pedidos a crédito fuera de cupo o con mora y bloquear clientes",
        "sales",
    ),
    PermissionSpec(
        "sales_analytics:read",
        "Ver las cifras de venta, el análisis comercial y las metas",
        "sales",
    ),
    PermissionSpec(
        "sales_goals:manage", "Definir las metas mensuales de venta por sucursal", "sales"
    ),
    # --- punto de venta (V6a, migración 0146) ---
    PermissionSpec("pos:sell", "Vender en el punto de venta con su turno abierto", "pos"),
    PermissionSpec("pos:shift_open", "Abrir su turno de caja", "pos"),
    PermissionSpec("pos:shift_close", "Contar y entregar su turno de caja", "pos"),
    PermissionSpec(
        "pos:cash_movements",
        "Registrar entradas, salidas y retiros de efectivo de su turno",
        "pos",
    ),
    PermissionSpec("pos:reprint", "Reimprimir los tiquetes de su turno", "pos"),
    PermissionSpec(
        "pos:supervise",
        "Autorizar en caja, aprobar cierres y ver los turnos de la sucursal",
        "pos",
    ),
    PermissionSpec("pos:registers_manage", "Configurar las cajas del punto de venta", "pos"),
    PermissionSpec("pos:showcase", "Pasar productos a vitrina y contar la vitrina", "pos"),
    PermissionSpec("pos:reports", "Ver los informes de caja (X, Z y por cajero)", "pos"),
    PermissionSpec("pos:deposits", "Registrar los depósitos bancarios de los turnos", "pos"),
    PermissionSpec(
        "fiscal_books:read", "Ver y descargar los libros de IVA y los anexos del F-07", "fiscal"
    ),
    PermissionSpec(
        "fiscal_books:manage",
        "Registrar los datos fiscales de las compras y la renta de compras por defecto",
        "fiscal",
    ),
    PermissionSpec(
        "fiscal_periods:manage", "Cerrar y reabrir períodos fiscales (meses declarados)", "fiscal"
    ),
    PermissionSpec("sales_deliveries:read", "Consultar entregas de venta", "sales"),
    PermissionSpec("sales_deliveries:manage", "Preparar entregas de venta", "sales"),
    PermissionSpec(
        "sales_deliveries:confirm", "Confirmar entregas y descontar inventario", "sales"
    ),
    PermissionSpec("sales_deliveries:cancel", "Cancelar borradores de entrega", "sales"),
    PermissionSpec("sales_returns:read", "Consultar devoluciones de venta", "sales"),
    PermissionSpec("sales_returns:manage", "Registrar devoluciones de venta", "sales"),
    PermissionSpec("sales_returns:receive", "Registrar recepción de devoluciones", "sales"),
    PermissionSpec("sales_returns:resolve", "Aceptar o rechazar mercancía devuelta", "sales"),
    PermissionSpec("sales_returns:cancel", "Cancelar borradores de devolución", "sales"),
    # --- fiscal issuer (DTE) ---
    PermissionSpec(
        "fiscal_settings:read", "Consultar la configuración fiscal del emisor", "fiscal"
    ),
    PermissionSpec(
        "fiscal_settings:manage", "Configurar el emisor, establecimientos y documentos", "fiscal"
    ),
    # --- personal data protection ---
    PermissionSpec(
        "privacy:read", "Consultar avisos, solicitudes de titulares y vulneraciones", "privacy"
    ),
    PermissionSpec(
        "privacy:manage", "Gestionar el aviso de privacidad, solicitudes y vulneraciones", "privacy"
    ),
    PermissionSpec("privacy:erase", "Anonimizar clientes por cancelación u olvido", "privacy"),
    # --- sales price lists ---
    PermissionSpec("price_lists:read", "Consultar listas de precios de venta", "sales"),
    PermissionSpec("price_lists:manage", "Gestionar listas de precios y sus precios", "sales"),
    PermissionSpec("sales_costs:read", "Ver el costo y el margen de los precios de venta", "sales"),
    PermissionSpec("sales_discounts:manage", "Configurar los topes de descuento por rol", "sales"),
    PermissionSpec("sales_promotions:manage", "Crear y terminar promociones por sucursal", "sales"),
    PermissionSpec(
        "sales_discounts:authorize",
        "Autorizar descuentos fuera de tope y ventas bajo costo",
        "sales",
    ),
    PermissionSpec(
        "sales_prices:override", "Cambiar el precio de lista en una cotización", "sales"
    ),
    # --- fleet ---
    PermissionSpec("fleet:read", "Consultar la flota", "fleet"),
    PermissionSpec("fleet:create", "Registrar vehículos", "fleet"),
    PermissionSpec("fleet:update", "Editar vehículos y su estado", "fleet"),
    PermissionSpec("fleet:delete", "Enviar vehículos a la papelera", "fleet"),
    PermissionSpec("fleet:restore", "Restaurar vehículos", "fleet"),
    PermissionSpec(
        "fleet:manage_all", "Gestionar la flota de todas las sucursales desde casa matriz", "fleet"
    ),
    PermissionSpec("fleet:maintenance", "Gestionar mantenimiento y odómetro", "fleet"),
    PermissionSpec("fleet:fuel", "Registrar cargas de combustible", "fleet"),
    PermissionSpec("fleet:gps", "Vincular dispositivos GPS a vehículos", "fleet"),
    PermissionSpec("fleet:manage_types", "Administrar los tipos de vehículo", "fleet"),
    PermissionSpec(
        "fleet:correct_records", "Corregir lecturas de uso y cargas de combustible", "fleet"
    ),
    PermissionSpec("fleet:costs", "Registrar y anular costos de vehículos", "fleet"),
    PermissionSpec(
        "fleet:incidents", "Registrar y dar seguimiento a incidentes de vehículos", "fleet"
    ),
    PermissionSpec("fleet:inspections", "Realizar inspecciones y resolver sus fallas", "fleet"),
    PermissionSpec("fleet:settings", "Configurar las reglas de la flota", "fleet"),
    PermissionSpec("fleet:loans", "Prestar vehículos entre sucursales", "fleet"),
    PermissionSpec("fleet:reservations", "Reservar vehículos", "fleet"),
    PermissionSpec(
        "fleet:compliance_override",
        "Autorizar despachos con documentos o licencias no vigentes",
        "fleet",
    ),
    PermissionSpec("fleet_documents:read", "Consultar documentos de vehículos", "fleet"),
    PermissionSpec("fleet_documents:upload", "Cargar documentos de vehículos", "fleet"),
    PermissionSpec("fleet_documents:update", "Editar documentos de vehículos", "fleet"),
    PermissionSpec("fleet_documents:download", "Descargar documentos de vehículos", "fleet"),
    # --- drivers ---
    PermissionSpec("drivers:read", "Consultar conductores", "drivers"),
    PermissionSpec("drivers:create", "Registrar conductores", "drivers"),
    PermissionSpec("drivers:update", "Editar y suspender conductores", "drivers"),
    PermissionSpec("drivers:delete", "Enviar conductores a la papelera", "drivers"),
    PermissionSpec("drivers:restore", "Restaurar conductores", "drivers"),
    PermissionSpec("drivers:assign", "Asignar conductores a vehículos", "drivers"),
    PermissionSpec("drivers:documents", "Gestionar licencias de conducir", "drivers"),
    PermissionSpec(
        "drivers:license_override",
        "Confirmar licencias que no coinciden con el empleado",
        "drivers",
    ),
    # --- tracking ---
    PermissionSpec("tracking:read", "Consultar el seguimiento GPS", "tracking"),
    PermissionSpec(
        "tracking:geofences", "Crear y eliminar geocercas del seguimiento GPS", "tracking"
    ),
    PermissionSpec(
        "tracking:simulate",
        "Usar las herramientas de simulación del seguimiento GPS",
        "tracking",
    ),
    # --- roles ---
    PermissionSpec("roles:read", "Ver roles", "roles"),
    PermissionSpec("roles:create", "Crear roles", "roles"),
    PermissionSpec("roles:update", "Editar roles", "roles"),
    PermissionSpec("roles:delete", "Eliminar roles", "roles"),
    PermissionSpec("roles:restore", "Restaurar roles eliminados", "roles"),
    PermissionSpec("roles:assign", "Asignar roles a usuarios", "roles"),
    PermissionSpec("roles:revoke", "Revocar roles de usuarios", "roles"),
    PermissionSpec("permissions:read", "Ver catálogo de permisos", "roles"),
    PermissionSpec("permissions:manage", "Modificar matriz permiso-rol", "roles"),
    PermissionSpec("permissions:delete", "Eliminar permisos personalizados", "roles"),
    PermissionSpec("permissions:restore", "Restaurar permisos personalizados", "roles"),
    PermissionSpec("lifecycle:read", "Consultar la papelera administrativa", "administration"),
    # --- audit ---
    PermissionSpec("audit_log:read", "Ver bitácora", "audit"),
    PermissionSpec("logs.view", "Consultar la bitácora", "audit"),
    PermissionSpec("logs.detail", "Consultar detalle de auditoría", "audit"),
    PermissionSpec("logs.export", "Exportar registros de auditoría", "audit"),
    # --- auth ---
    PermissionSpec("auth:refresh", "Renovar token (sistema)", "auth"),
    *tuple(
        PermissionSpec(f"{resource}.{action}", f"{action} {resource}", resource)
        for resource in ("companies", "branches", "warehouse_categories", "warehouses", "locations")
        for action in ("view", "create", "update", "activate", "deactivate", "delete", "restore")
    ),
    PermissionSpec("locations.scheme", "Versionar esquemas de códigos de ubicación", "locations"),
    PermissionSpec("locations.bulk", "Generar y publicar ubicaciones por lotes", "locations"),
    PermissionSpec("locations.import", "Importar ubicaciones desde CSV o XLSX", "locations"),
    PermissionSpec("locations.export", "Exportar ubicaciones", "locations"),
    PermissionSpec("locations.recode", "Renumerar ubicaciones conservando alias", "locations"),
    PermissionSpec("locations.labels", "Generar etiquetas de ubicación", "locations"),
    PermissionSpec("locations.commission", "Comisionar y retirar ubicaciones", "locations"),
    # --- inventory and physical capacity ---
    PermissionSpec("inventory:read", "Consultar inventario y capacidad", "inventory"),
    PermissionSpec(
        "inventory:warehouse_receipts",
        "Operar el panel de bodega y verificar recepciones físicas",
        "inventory",
    ),
    PermissionSpec(
        "inventory:manage_packaging",
        "Gestionar unidades base y presentaciones",
        "inventory",
    ),
    PermissionSpec("inventory:receive", "Registrar recepciones de inventario", "inventory"),
    PermissionSpec(
        "inventory:valuation", "Consultar y aprobar valoración de inventario", "inventory"
    ),
    PermissionSpec("inventory:move", "Registrar movimientos y traslados", "inventory"),
    PermissionSpec("inventory:adjust", "Crear y administrar ajustes de inventario", "inventory"),
    PermissionSpec(
        "inventory:adjust_approve", "Aprobar y aplicar ajustes de inventario", "inventory"
    ),
    PermissionSpec(
        "inventory:transfer_approve", "Aprobar o rechazar traslados entre sucursales", "inventory"
    ),
    PermissionSpec(
        "inventory:transfer_settings",
        "Configurar las rutas y aprobaciones de traslados",
        "inventory",
    ),
    PermissionSpec("inventory:capacity", "Consultar proyecciones de capacidad", "inventory"),
    PermissionSpec("inventory:reserve", "Reservar y confirmar capacidad", "inventory"),
    PermissionSpec(
        "capacity:override_operational",
        "Autorizar exceso del límite operativo",
        "inventory",
    ),
)


# Convenience set for fast lookup
ALL_PERMISSION_CODES: frozenset[str] = frozenset(p.code for p in PERMISSION_CATALOGUE)


def permissions_by_module() -> dict[str, tuple[PermissionSpec, ...]]:
    out: dict[str, list[PermissionSpec]] = {}
    for p in PERMISSION_CATALOGUE:
        out.setdefault(p.module, []).append(p)
    return {k: tuple(v) for k, v in out.items()}


# Plantillas del punto de venta (migración 0146): deben coincidir con la migración.
POS_CASHIER_PERMISSIONS: tuple[str, ...] = (
    "pos:sell",
    "pos:shift_open",
    "pos:shift_close",
    "pos:cash_movements",
    "pos:reprint",
)
POS_SUPERVISOR_PERMISSIONS: tuple[str, ...] = (
    *POS_CASHIER_PERMISSIONS,
    "pos:supervise",
    "pos:showcase",
    "pos:reports",
    "pos:deposits",
)

# Base roles and the permission codes they get by default (seed).
BASE_ROLES: tuple[tuple[str, str, bool, tuple[str, ...]], ...] = (
    (
        "SUPER_ADMIN",
        "Superadministrador con todos los permisos",
        True,
        tuple(ALL_PERMISSION_CODES),
    ),
    (
        "ADMINISTRADOR",
        "Administrador de usuarios y empleados",
        False,
        (
            "users:read",
            "users:create",
            "users:update",
            "users:deactivate",
            "users:delete",
            "users:restore",
            "users:force_password_reset",
            "users:unlock",
            "employees:read",
            "employees:create",
            "employees:update",
            "employees:delete",
            "employees:restore",
            "media.upload",
            "media.delete",
            "departments:manage",
            "departments:delete",
            "departments:restore",
            "reference_data:read",
            "products:read",
            "products:manage",
            "products:images",
            "products:variants",
            "products:master_data",
            "products:identifiers",
            "products:suppliers",
            "products:lifecycle",
            "products:delete",
            "products:restore",
            "product_categories:delete",
            "product_categories:restore",
            "units:read",
            "units:create",
            "units:update",
            "units:activate",
            "units:deactivate",
            "units:delete",
            "units:restore",
            "suppliers:read",
            "suppliers:manage",
            "suppliers:images",
            "suppliers:tax_identifiers",
            "suppliers:addresses",
            "suppliers:bank_accounts",
            "suppliers:delete",
            "suppliers:restore",
            "roles:read",
            "roles:restore",
            "permissions:read",
            "lifecycle:read",
            "audit_log:read",
            "logs.view",
            "logs.detail",
            "logs.export",
        ),
    ),
    (
        "RECURSOS_HUMANOS",
        "Recursos Humanos",
        False,
        (
            "employees:read",
            "employees:create",
            "employees:update",
            "employees:delete",
            "employee_documents:read",
            "employee_documents:upload",
            "employee_documents:update",
            "employee_documents:download",
            "employee_documents:delete",
            "employee_documents:restore",
            "employee_documents:process",
            "employee_documents:restricted",
            "employee_documents:manage_categories",
            "media.upload",
            "media.delete",
            "departments:manage",
            "departments:delete",
            "users:read",
        ),
    ),
    (
        "EMPLEADO",
        "Empleado — autogestión de perfil",
        False,
        (),
    ),
    (
        "CAJERO",
        "Cajero: vende y cobra en el punto de venta con su propio turno",
        True,
        POS_CASHIER_PERMISSIONS,
    ),
    (
        "SUPERVISOR_TIENDA",
        "Supervisor de tienda: autoriza en caja, aprueba cierres, vitrina y depósitos",
        True,
        POS_SUPERVISOR_PERMISSIONS,
    ),
)
