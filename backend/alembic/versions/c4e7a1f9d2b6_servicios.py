"""servicios

Revision ID: c4e7a1f9d2b6
Revises: b7e2c9d4f1a6
Create Date: 2026-12-01 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4e7a1f9d2b6"
down_revision: str | Sequence[str] | None = "b7e2c9d4f1a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Sin distinguir mayúsculas pero sí tildes (ver modelos.INTERCALACION_NOMBRES_CATALOGO).
_INTERCALACION = "utf8mb4_0900_as_ci"


def upgrade() -> None:
    """Crea la tabla de servicios (cliente y nombre de hasta 200 caracteres; el par es
    único sin distinguir mayúsculas). Ninguna otra tabla cambia."""
    op.create_table(
        "servicios",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("cliente", sa.String(length=200, collation=_INTERCALACION), nullable=False),
        sa.Column("nombre", sa.String(length=200, collation=_INTERCALACION), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cliente", "nombre", name="uq_servicios_cliente_nombre"),
    )


def downgrade() -> None:
    """Borra la tabla de servicios (se pierden los servicios). El resto de los datos no
    cambia."""
    op.drop_table("servicios")
