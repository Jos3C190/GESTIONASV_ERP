"""Venta de mostrador: canal del pedido, venta de caja y sus pagos.

Revision ID: 0148
Revises: 0147

Bloque V6c.

- ``sales.channel``: ``standard`` (pedido de Ventas) o ``pos`` (venta de caja).
- ``pos_sales``: la venta de caja. Une el turno y la caja con el pedido, su documento fiscal y, cuando el
  documento queda válido, el recibo que la cobra. Lo único que cambia después de crearla es el recibo
  (una sola vez).
- ``pos_sale_payments``: cómo se pagó. Efectivo sin referencia; tarjeta con autorización y los 4 últimos
  dígitos; transferencia con referencia. Solo se agregan.
"""

from alembic import op
from sqlalchemy import text

revision = "0148"
down_revision = "0147"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE sales ADD COLUMN channel varchar(8) NOT NULL DEFAULT 'standard'
            CONSTRAINT ck_sales_channel CHECK (channel IN ('standard', 'pos'));

        CREATE TABLE pos_sales (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            company_id uuid NOT NULL REFERENCES companies (id) ON DELETE RESTRICT,
            branch_id uuid NOT NULL,
            shift_id uuid NOT NULL,
            register_id uuid NOT NULL,
            sale_id uuid NOT NULL,
            fiscal_document_id uuid NOT NULL,
            receipt_id uuid,
            number integer NOT NULL CHECK (number >= 1),
            document_type varchar(2) NOT NULL CHECK (document_type IN ('01', '03')),
            total numeric(18, 2) NOT NULL CHECK (total > 0),
            cash_received numeric(12, 2) NOT NULL DEFAULT 0 CHECK (cash_received >= 0),
            change_given numeric(12, 2) NOT NULL DEFAULT 0
                CHECK (change_given >= 0 AND change_given <= cash_received),
            authorized_by_id uuid REFERENCES users (id) ON DELETE RESTRICT,
            created_by_id uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            idempotency_key varchar(120) NOT NULL CHECK (char_length(idempotency_key) >= 8),
            fingerprint varchar(64) NOT NULL,
            CONSTRAINT uq_pos_sales_company_id UNIQUE (company_id, id),
            CONSTRAINT uq_pos_sales_number UNIQUE (company_id, number),
            CONSTRAINT uq_pos_sales_sale UNIQUE (company_id, sale_id),
            CONSTRAINT uq_pos_sales_document UNIQUE (company_id, fiscal_document_id),
            CONSTRAINT uq_pos_sales_idempotency UNIQUE (company_id, idempotency_key),
            CONSTRAINT fk_pos_sales_shift FOREIGN KEY (company_id, shift_id, branch_id)
                REFERENCES pos_shifts (company_id, id, branch_id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_sales_register FOREIGN KEY (company_id, register_id, branch_id)
                REFERENCES pos_registers (company_id, id, branch_id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_sales_sale FOREIGN KEY (company_id, sale_id)
                REFERENCES sales (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_sales_document FOREIGN KEY (company_id, fiscal_document_id)
                REFERENCES sales_fiscal_documents (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_sales_receipt FOREIGN KEY (company_id, receipt_id)
                REFERENCES sales_receipts (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT ck_pos_sales_authorizer CHECK (
                authorized_by_id IS NULL OR authorized_by_id <> created_by_id
            )
        );
        CREATE INDEX ix_pos_sales_shift ON pos_sales (company_id, shift_id, created_at);
        CREATE INDEX ix_pos_sales_unsettled ON pos_sales (company_id, created_at)
            WHERE receipt_id IS NULL;

        CREATE TABLE pos_sale_payments (
            company_id uuid NOT NULL,
            pos_sale_id uuid NOT NULL,
            line_number smallint NOT NULL CHECK (line_number BETWEEN 1 AND 10),
            method varchar(8) NOT NULL CHECK (method IN ('cash', 'card', 'transfer')),
            amount numeric(18, 2) NOT NULL CHECK (amount > 0),
            reference varchar(60),
            card_last4 varchar(4),
            PRIMARY KEY (company_id, pos_sale_id, line_number),
            CONSTRAINT fk_pos_sale_payments_sale FOREIGN KEY (company_id, pos_sale_id)
                REFERENCES pos_sales (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT ck_pos_sale_payments_details CHECK (
                (method = 'cash' AND reference IS NULL AND card_last4 IS NULL)
                OR (method = 'card' AND char_length(btrim(coalesce(reference, ''))) >= 4
                    AND card_last4 ~ '^[0-9]{4}$')
                OR (method = 'transfer' AND char_length(btrim(coalesce(reference, ''))) >= 4
                    AND card_last4 IS NULL)
            )
        );
        CREATE INDEX ix_pos_sale_payments_method ON pos_sale_payments (company_id, method);

        CREATE FUNCTION guard_pos_sale_settlement() RETURNS trigger AS $$
        BEGIN
          IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'POS sales are never deleted' USING ERRCODE = '23514';
          END IF;
          IF OLD.receipt_id IS NOT NULL OR NEW.receipt_id IS NULL
             OR (to_jsonb(NEW) - 'receipt_id') <> (to_jsonb(OLD) - 'receipt_id') THEN
            RAISE EXCEPTION 'A POS sale only gains its receipt, once' USING ERRCODE = '23514';
          END IF;
          RETURN NEW;
        END; $$ LANGUAGE plpgsql;
        CREATE TRIGGER trg_pos_sales_settlement BEFORE UPDATE OR DELETE ON pos_sales
          FOR EACH ROW EXECUTE FUNCTION guard_pos_sale_settlement();
        CREATE TRIGGER trg_pos_sale_payments_append_only BEFORE UPDATE OR DELETE ON pos_sale_payments
          FOR EACH ROW EXECUTE FUNCTION guard_pos_append_only();
    """)


def downgrade() -> None:
    bind = op.get_bind()
    sales = bind.execute(text("SELECT count(*) FROM pos_sales")).scalar() or 0
    pos_orders = (
        bind.execute(text("SELECT count(*) FROM sales WHERE channel = 'pos'")).scalar() or 0
    )
    if sales or pos_orders:
        raise RuntimeError(
            f"Hay {sales} ventas de caja y {pos_orders} pedidos del punto de venta; la migración 0148 "
            "no los borra. Respáldalos antes de revertir."
        )
    op.execute("""
        DROP TABLE pos_sale_payments;
        DROP TABLE pos_sales;
        DROP FUNCTION guard_pos_sale_settlement();
        ALTER TABLE sales DROP COLUMN channel;
    """)
