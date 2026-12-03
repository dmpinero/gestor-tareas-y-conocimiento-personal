"""datos económicos de las cpos y horas pendientes de cpo

Revision ID: b6e4a2d8f1c3
Revises: d1f8b3a7c9e4
Create Date: 2026-12-02 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b6e4a2d8f1c3"
down_revision: str | Sequence[str] | None = "d1f8b3a7c9e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Añade a las CPOs su descripción, tarifa (€/h, DECIMAL(6,2), opcional), facturado
    (€, DECIMAL(10,2), 0 por defecto) y observaciones, y crea las horas pendientes de CPO
    (DECIMAL(6,2), una por servicio, persona y mes, con el mes como su día 1); los
    servicios y las personas con horas pendientes no se pueden borrar (RESTRICT). No
    cambia ningún dato existente: las CPOs quedan sin tarifa y con 0 facturado."""
    op.add_column("cpos", sa.Column("descripcion", sa.String(length=500), nullable=True))
    op.add_column("cpos", sa.Column("tarifa", sa.Numeric(precision=6, scale=2), nullable=True))
    op.add_column(
        "cpos",
        sa.Column(
            "facturado", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0"
        ),
    )
    op.add_column("cpos", sa.Column("observaciones", sa.String(length=2000), nullable=True))
    op.create_table(
        "consumos_pendientes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("servicio_id", sa.Integer(), nullable=False),
        sa.Column("persona_id", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Date(), nullable=False),
        sa.Column("horas", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.ForeignKeyConstraint(["servicio_id"], ["servicios.id"]),
        sa.ForeignKeyConstraint(["persona_id"], ["personas.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "servicio_id", "persona_id", "mes", name="uq_consumos_pendientes_servicio_persona_mes"
        ),
    )


def downgrade() -> None:
    """Borra las horas pendientes de CPO y los datos económicos de las CPOs (se
    pierden). Las CPOs, sus consumos, los servicios y las personas no cambian."""
    op.drop_table("consumos_pendientes")
    op.drop_column("cpos", "observaciones")
    op.drop_column("cpos", "facturado")
    op.drop_column("cpos", "tarifa")
    op.drop_column("cpos", "descripcion")
