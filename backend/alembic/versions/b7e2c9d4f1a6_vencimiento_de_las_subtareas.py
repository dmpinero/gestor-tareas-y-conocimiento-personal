"""fecha de vencimiento de las subtareas

Revision ID: b7e2c9d4f1a6
Revises: a3d8f5c2e7b9
Create Date: 2026-11-30 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e2c9d4f1a6"
down_revision: str | Sequence[str] | None = "a3d8f5c2e7b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """``subtareas`` gana ``fecha_vencimiento``: DATETIME sin zona horaria y NULL
    (hora local, como la de la tarea). Las filas existentes quedan sin fecha."""
    op.add_column(
        "subtareas",
        sa.Column("fecha_vencimiento", sa.DateTime(timezone=False), nullable=True),
    )


def downgrade() -> None:
    """Quita la columna; se pierden las fechas de vencimiento de las subtareas."""
    op.drop_column("subtareas", "fecha_vencimiento")
