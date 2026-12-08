"""CCF de los gastos de flota para el libro de compras y el anexo de compras del F-07.

Revision ID: 0152
Revises: 0151

Las cargas de combustible, las órdenes de taller y los otros costos de flota guardan un total
bruto para el reporte de costos. Cuando el proveedor entregó un comprobante de crédito fiscal, el
gasto da crédito de IVA y va al libro de compras: ``fleet_fiscal_documents`` guarda ese CCF con
una sola fuente (la carga, la orden o el costo), el proveedor tal como figura en el documento, lo
gravado sin IVA, el IVA y lo no sujeto (en combustible, FOVIAL y COTRANS), y la clasificación de
renta de la compra. Solo CCF (03), de imprenta (1) o DTE (4): la factura no da crédito fiscal.
"""

from alembic import op
from sqlalchemy import text

revision = "0152"
down_revision = "0151"
branch_labels = None
depends_on = None

# Catálogos de renta de compras del manual F-07 V14, los mismos de la migración 0139.
_OPERATION = "(1, 2, 3, 4, 8, 9)"
_CLASSIFICATION = "(1, 2, 8, 9)"
_SECTOR = "(1, 2, 3, 4, 8, 9)"
_COST_TYPE = "(1, 2, 3, 4, 5, 6, 7, 8, 9)"


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE fleet_fiscal_documents (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            company_id uuid NOT NULL REFERENCES companies (id) ON DELETE RESTRICT,
            fuel_log_id uuid REFERENCES fleet_fuel_logs (id) ON DELETE RESTRICT,
            maintenance_order_id uuid REFERENCES fleet_maintenance_orders (id) ON DELETE RESTRICT,
            cost_id uuid REFERENCES fleet_costs (id) ON DELETE RESTRICT,
            issued_on date NOT NULL,
            document_class smallint NOT NULL,
            document_type varchar(2) NOT NULL,
            document_number varchar(100) NOT NULL,
            control_number varchar(31),
            seal varchar(100),
            supplier_name varchar(250) NOT NULL,
            supplier_id_type varchar(3) NOT NULL,
            supplier_tax_id varchar(14) NOT NULL,
            exempt numeric(12, 2) NOT NULL DEFAULT 0,
            taxed numeric(12, 2) NOT NULL,
            vat numeric(12, 2) NOT NULL,
            renta_operation_type smallint NOT NULL,
            renta_classification smallint NOT NULL,
            renta_sector smallint NOT NULL,
            renta_cost_type smallint NOT NULL,
            recorded_by uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_fleet_fiscal_documents_fuel_log UNIQUE (fuel_log_id),
            CONSTRAINT uq_fleet_fiscal_documents_maintenance_order UNIQUE (maintenance_order_id),
            CONSTRAINT uq_fleet_fiscal_documents_cost UNIQUE (cost_id),
            CONSTRAINT ck_fleet_fiscal_documents_source
                CHECK (num_nonnulls(fuel_log_id, maintenance_order_id, cost_id) = 1),
            CONSTRAINT ck_fleet_fiscal_documents_document CHECK (
                document_class IN (1, 4)
                AND document_type = '03'
                AND length(btrim(document_number)) BETWEEN 1 AND 100
                AND length(btrim(supplier_name)) BETWEEN 1 AND 250
                AND (
                    (supplier_id_type = 'nit' AND supplier_tax_id ~ '^[0-9]{{14}}$')
                    OR (supplier_id_type = 'dui' AND supplier_tax_id ~ '^[0-9]{{9}}$')
                    OR (supplier_id_type = 'nrc' AND supplier_tax_id ~ '^[0-9]{{1,14}}$')
                )
                AND (document_class <> 4 OR (control_number IS NOT NULL AND seal IS NOT NULL))
            ),
            CONSTRAINT ck_fleet_fiscal_documents_amounts
                CHECK (exempt >= 0 AND taxed > 0 AND vat >= 0),
            CONSTRAINT ck_fleet_fiscal_documents_renta CHECK (
                renta_operation_type IN {_OPERATION}
                AND renta_classification IN {_CLASSIFICATION}
                AND renta_sector IN {_SECTOR}
                AND renta_cost_type IN {_COST_TYPE}
            )
        );
        CREATE INDEX ix_fleet_fiscal_documents_company_issued
            ON fleet_fiscal_documents (company_id, issued_on);
    """)


def downgrade() -> None:
    recorded = op.get_bind().execute(text("SELECT count(*) FROM fleet_fiscal_documents")).scalar()
    if recorded:
        raise RuntimeError(
            f"Hay {recorded} CCF de gastos de flota registrados; la migración 0152 no los borra. "
            "Respáldalos antes de revertir."
        )
    op.execute("DROP TABLE fleet_fiscal_documents")
