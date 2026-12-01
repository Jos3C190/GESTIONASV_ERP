"""Devolución en caja.

Revision ID: 0149
Revises: 0148

Bloque V6e.

- ``pos_returns``: la devolución hecha en caja. Une el turno de quien devuelve con la venta de caja original,
  la devolución de Ventas (B08, recibida y aceptada en la vitrina en cuarentena), su ajuste fiscal (nota de
  crédito o evento de retorno) y el reintegro al cliente, que resta en el arqueo del turno por su medio. Lo
  único que cambia después de crearla es el reintegro formal contra el recibo (una sola vez), cuando el
  ajuste fiscal queda válido. Siempre la autoriza otra persona (supervisor con PIN).
"""

from alembic import op
from sqlalchemy import text

revision = "0149"
down_revision = "0148"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE pos_returns (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            company_id uuid NOT NULL REFERENCES companies (id) ON DELETE RESTRICT,
            branch_id uuid NOT NULL,
            shift_id uuid NOT NULL,
            register_id uuid NOT NULL,
            pos_sale_id uuid NOT NULL,
            sales_return_id uuid NOT NULL,
            fiscal_note_id uuid,
            fiscal_return_id uuid,
            refund_id uuid REFERENCES sales_refunds (id) ON DELETE RESTRICT,
            number integer NOT NULL CHECK (number >= 1),
            amount numeric(18, 2) NOT NULL CHECK (amount > 0),
            method varchar(8) NOT NULL CHECK (method IN ('cash', 'card', 'transfer')),
            reference varchar(60),
            reason varchar(300) NOT NULL CHECK (char_length(btrim(reason)) >= 5),
            authorized_by_id uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_by_id uuid NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT now(),
            idempotency_key varchar(120) NOT NULL CHECK (char_length(idempotency_key) >= 8),
            fingerprint varchar(64) NOT NULL,
            CONSTRAINT uq_pos_returns_company_id UNIQUE (company_id, id),
            CONSTRAINT uq_pos_returns_number UNIQUE (company_id, number),
            CONSTRAINT uq_pos_returns_sales_return UNIQUE (company_id, sales_return_id),
            CONSTRAINT uq_pos_returns_idempotency UNIQUE (company_id, idempotency_key),
            CONSTRAINT fk_pos_returns_shift FOREIGN KEY (company_id, shift_id, branch_id)
                REFERENCES pos_shifts (company_id, id, branch_id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_returns_register FOREIGN KEY (company_id, register_id, branch_id)
                REFERENCES pos_registers (company_id, id, branch_id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_returns_sale FOREIGN KEY (company_id, pos_sale_id)
                REFERENCES pos_sales (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_returns_sales_return FOREIGN KEY (company_id, sales_return_id)
                REFERENCES sales_returns (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_returns_note FOREIGN KEY (company_id, fiscal_note_id)
                REFERENCES sales_fiscal_documents (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT fk_pos_returns_fiscal_return FOREIGN KEY (company_id, fiscal_return_id)
                REFERENCES sales_fiscal_returns (company_id, id) ON DELETE RESTRICT,
            CONSTRAINT ck_pos_returns_adjustment CHECK (
                (fiscal_note_id IS NULL) <> (fiscal_return_id IS NULL)
            ),
            CONSTRAINT ck_pos_returns_reference CHECK (
                (method = 'cash' AND reference IS NULL)
                OR (method <> 'cash' AND char_length(btrim(coalesce(reference, ''))) >= 4)
            ),
            CONSTRAINT ck_pos_returns_authorizer CHECK (authorized_by_id <> created_by_id)
        );
        CREATE INDEX ix_pos_returns_shift ON pos_returns (company_id, shift_id, created_at);
        CREATE INDEX ix_pos_returns_sale ON pos_returns (company_id, pos_sale_id);

        CREATE FUNCTION guard_pos_return_refund() RETURNS trigger AS $$
        BEGIN
          IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'POS returns are never deleted' USING ERRCODE = '23514';
          END IF;
          IF OLD.refund_id IS NOT NULL OR NEW.refund_id IS NULL
             OR (to_jsonb(NEW) - 'refund_id') <> (to_jsonb(OLD) - 'refund_id') THEN
            RAISE EXCEPTION 'A POS return only gains its refund, once' USING ERRCODE = '23514';
          END IF;
          RETURN NEW;
        END; $$ LANGUAGE plpgsql;
        CREATE TRIGGER trg_pos_returns_refund BEFORE UPDATE OR DELETE ON pos_returns
          FOR EACH ROW EXECUTE FUNCTION guard_pos_return_refund();
    """)


def downgrade() -> None:
    returns = op.get_bind().execute(text("SELECT count(*) FROM pos_returns")).scalar() or 0
    if returns:
        raise RuntimeError(
            f"Hay {returns} devoluciones de caja; la migración 0149 no las borra. Respáldalas antes "
            "de revertir."
        )
    op.execute("""
        DROP TABLE pos_returns;
        DROP FUNCTION guard_pos_return_refund();
    """)
