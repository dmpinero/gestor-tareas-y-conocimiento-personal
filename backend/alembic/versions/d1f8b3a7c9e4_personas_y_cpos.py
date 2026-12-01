"""personas de los servicios y cpos

Revision ID: d1f8b3a7c9e4
Revises: c4e7a1f9d2b6
Create Date: 2026-12-01 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d1f8b3a7c9e4"
down_revision: str | Sequence[str] | None = "c4e7a1f9d2b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Sin distinguir mayúsculas pero sí tildes (ver modelos.INTERCALACION_NOMBRES_CATALOGO).
_INTERCALACION = "utf8mb4_0900_as_ci"


def upgrade() -> None:
    """Crea las personas de cada servicio, las CPOs (código único sin distinguir
    mayúsculas, horas DECIMAL(7,2) y su servicio), sus personas y sus consumos mensuales
    (DECIMAL(6,2), uno por CPO, persona y mes, con el mes como su día 1). Borrar un
    servicio borra sus personas asociadas y borrar una CPO, sus personas y consumos; las
    personas en uso y los servicios con CPOs no se pueden borrar (RESTRICT). No cambia
    ningún dato existente."""
    op.create_table(
        "servicio_personas",
        sa.Column("servicio_id", sa.Integer(), nullable=False),
        sa.Column("persona_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["servicio_id"], ["servicios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["persona_id"], ["personas.id"]),
        sa.PrimaryKeyConstraint("servicio_id", "persona_id"),
    )
    op.create_table(
        "cpos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("codigo", sa.String(length=50, collation=_INTERCALACION), nullable=False),
        sa.Column("horas", sa.Numeric(precision=7, scale=2), nullable=False),
        sa.Column("servicio_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["servicio_id"], ["servicios.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("codigo"),
    )
    op.create_table(
        "cpo_personas",
        sa.Column("cpo_id", sa.Integer(), nullable=False),
        sa.Column("persona_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["cpo_id"], ["cpos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["persona_id"], ["personas.id"]),
        sa.PrimaryKeyConstraint("cpo_id", "persona_id"),
    )
    op.create_table(
        "consumos_cpo",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("cpo_id", sa.Integer(), nullable=False),
        sa.Column("persona_id", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Date(), nullable=False),
        sa.Column("horas", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.ForeignKeyConstraint(["cpo_id"], ["cpos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["persona_id"], ["personas.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cpo_id", "persona_id", "mes", name="uq_consumos_cpo_cpo_persona_mes"),
    )


def downgrade() -> None:
    """Borra los consumos, las personas de las CPOs, las CPOs y las personas de los
    servicios (se pierden). Las personas y los servicios no cambian."""
    op.drop_table("consumos_cpo")
    op.drop_table("cpo_personas")
    op.drop_table("cpos")
    op.drop_table("servicio_personas")
