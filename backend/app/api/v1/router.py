"""API v1 router aggregation.

Phase 0: health. Phase 1: auth. Phase 1b: users. Phase 2: RBAC.
Phase 3: employees + departments. Phase 4: audit log (read-only).
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routers import (
    ai_assistant,
    audit_logs,
    auth,
    branch_product_demand,
    catalog,
    customers,
    dashboard,
    departments,
    document_categories,
    document_general,
    document_general_import,
    documents,
    driver_license_captures,
    drivers,
    employee_documents,
    employees,
    expense_types,
    fiscal,
    fiscal_books,
    fleet,
    fleet_circulation_captures,
    fleet_corrections,
    fleet_costs,
    fleet_gps,
    fleet_incidents,
    fleet_inspections,
    fleet_operations,
    fleet_schedule,
    fleet_vehicle_types,
    health,
    inventory,
    inventory_adjustments,
    inventory_capacity_network,
    inventory_kardex,
    inventory_kardex_reports,
    inventory_labels,
    inventory_lots,
    inventory_preparation,
    inventory_product_stock,
    inventory_putaway_groups,
    inventory_trace,
    inventory_transfers,
    inventory_valuation,
    inventory_workspace,
    lifecycle,
    locations,
    media,
    operational_context,
    organization,
    pos,
    pos_returns,
    pos_sales,
    pos_showcase,
    price_lists,
    privacy,
    product_fiscal,
    product_master,
    purchase_consolidations,
    purchase_orders,
    purchase_quotations,
    purchase_requests,
    purchases,
    retaceos,
    roles,
    sales,
    sales_analytics,
    sales_contingencies,
    sales_discounts,
    sales_fiscal_returns,
    sales_invalidations,
    sales_invoices,
    sales_notes,
    sales_orders,
    sales_promotions,
    sales_quotations,
    sales_receivables,
    sales_tax,
    supplier_activity,
    supplier_master,
    suppliers,
    tracking,
    tracking_simulator,
    transfer_remissions,
    users,
    warehouse_receiving,
    workforce,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router, prefix="/api/v1")
api_router.include_router(users.router, prefix="/api/v1")
api_router.include_router(roles.router, prefix="/api/v1")
api_router.include_router(roles.me_router, prefix="/api/v1")
api_router.include_router(departments.router, prefix="/api/v1")
api_router.include_router(document_general.router, prefix="/api/v1")
api_router.include_router(document_general_import.router, prefix="/api/v1")
api_router.include_router(documents.router, prefix="/api/v1")
api_router.include_router(document_categories.router, prefix="/api/v1")
api_router.include_router(employee_documents.router, prefix="/api/v1")
api_router.include_router(employees.router, prefix="/api/v1")
api_router.include_router(workforce.router, prefix="/api/v1")
api_router.include_router(audit_logs.router, prefix="/api/v1")
api_router.include_router(organization.router, prefix="/api/v1")
api_router.include_router(branch_product_demand.router, prefix="/api/v1")
api_router.include_router(locations.router, prefix="/api/v1")
api_router.include_router(inventory_capacity_network.router, prefix="/api/v1")
api_router.include_router(inventory.router, prefix="/api/v1")
api_router.include_router(inventory_workspace.router, prefix="/api/v1")
api_router.include_router(inventory_product_stock.router, prefix="/api/v1")
api_router.include_router(warehouse_receiving.router, prefix="/api/v1")
api_router.include_router(inventory_adjustments.router, prefix="/api/v1")
api_router.include_router(inventory_kardex.router, prefix="/api/v1")
api_router.include_router(inventory_kardex_reports.router, prefix="/api/v1")
api_router.include_router(inventory_labels.router, prefix="/api/v1")
api_router.include_router(inventory_preparation.router, prefix="/api/v1")
api_router.include_router(inventory_lots.router, prefix="/api/v1")
api_router.include_router(inventory_putaway_groups.router, prefix="/api/v1")
api_router.include_router(inventory_trace.router, prefix="/api/v1")
api_router.include_router(inventory_trace.public_router, prefix="/api/v1")
api_router.include_router(transfer_remissions.router, prefix="/api/v1")
api_router.include_router(inventory_transfers.router, prefix="/api/v1")
api_router.include_router(inventory_valuation.router, prefix="/api/v1")
api_router.include_router(operational_context.router, prefix="/api/v1")
api_router.include_router(dashboard.router, prefix="/api/v1")
api_router.include_router(tracking_simulator.router, prefix="/api/v1")
api_router.include_router(tracking.router, prefix="/api/v1")
api_router.include_router(fleet_circulation_captures.router, prefix="/api/v1")
api_router.include_router(fleet_corrections.router, prefix="/api/v1")
api_router.include_router(fleet_costs.router, prefix="/api/v1")
api_router.include_router(fleet_incidents.router, prefix="/api/v1")
api_router.include_router(fleet_inspections.router, prefix="/api/v1")
api_router.include_router(fleet_schedule.router, prefix="/api/v1")
api_router.include_router(fleet_gps.router, prefix="/api/v1")
api_router.include_router(fleet_vehicle_types.router, prefix="/api/v1")
api_router.include_router(fleet_operations.router, prefix="/api/v1")
api_router.include_router(fleet.router, prefix="/api/v1")
api_router.include_router(fleet.documents_router, prefix="/api/v1")
# Antes de drivers.router: /drivers/{driver_id} también atraparía /drivers/license-captures.
api_router.include_router(driver_license_captures.router, prefix="/api/v1")
api_router.include_router(drivers.router, prefix="/api/v1")
api_router.include_router(drivers.documents_router, prefix="/api/v1")
api_router.include_router(media.router, prefix="/api/v1")
api_router.include_router(catalog.router, prefix="/api/v1")
api_router.include_router(product_master.router, prefix="/api/v1")
api_router.include_router(expense_types.router, prefix="/api/v1")
api_router.include_router(fiscal.router, prefix="/api/v1")
api_router.include_router(customers.router, prefix="/api/v1")
api_router.include_router(product_fiscal.router, prefix="/api/v1")
api_router.include_router(privacy.router, prefix="/api/v1")
# Antes de los routers de compras: sus rutas `/{id}` no deben capturar `/suppliers/...`.
api_router.include_router(supplier_activity.router, prefix="/api/v1")
api_router.include_router(purchase_orders.router, prefix="/api/v1")
api_router.include_router(purchases.order_router, prefix="/api/v1")
api_router.include_router(purchases.router, prefix="/api/v1")
api_router.include_router(retaceos.router, prefix="/api/v1")
api_router.include_router(purchase_quotations.router, prefix="/api/v1")
api_router.include_router(purchase_requests.router, prefix="/api/v1")
api_router.include_router(purchase_consolidations.router, prefix="/api/v1")
api_router.include_router(supplier_master.router, prefix="/api/v1")
api_router.include_router(sales_tax.router, prefix="/api/v1")
api_router.include_router(price_lists.router, prefix="/api/v1")
api_router.include_router(sales_discounts.router, prefix="/api/v1")
api_router.include_router(sales_quotations.router, prefix="/api/v1")
api_router.include_router(sales_contingencies.router, prefix="/api/v1")
api_router.include_router(sales_invalidations.router, prefix="/api/v1")
api_router.include_router(sales_notes.router, prefix="/api/v1")
api_router.include_router(sales_promotions.router, prefix="/api/v1")
api_router.include_router(sales_invoices.router, prefix="/api/v1")
api_router.include_router(sales_fiscal_returns.router, prefix="/api/v1")
api_router.include_router(fiscal_books.router, prefix="/api/v1")
api_router.include_router(sales_receivables.router, prefix="/api/v1")
api_router.include_router(pos_showcase.router, prefix="/api/v1")
api_router.include_router(pos_returns.router, prefix="/api/v1")
api_router.include_router(pos_sales.router, prefix="/api/v1")
api_router.include_router(pos.router, prefix="/api/v1")
api_router.include_router(sales_analytics.router, prefix="/api/v1")
api_router.include_router(sales_orders.router, prefix="/api/v1")
api_router.include_router(sales.router, prefix="/api/v1")
api_router.include_router(suppliers.router, prefix="/api/v1")
api_router.include_router(lifecycle.router, prefix="/api/v1")
api_router.include_router(ai_assistant.router, prefix="/api/v1")
