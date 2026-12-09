"""diagramas de gantt

Revision ID: f5d1b8e3a7c2
Revises: b6e4a2d8f1c3
Create Date: 2026-12-04 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f5d1b8e3a7c2"
down_revision: str | Sequence[str] | None = "b6e4a2d8f1c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Sin distinguir mayúsculas pero sí tildes (ver modelos.INTERCALACION_NOMBRES_CATALOGO).
_INTERCALACION = "utf8mb4_0900_as_ci"
_TIPOS_TAREA = "'tarea', 'resumen', 'hito'"
_TIPOS_ENLACE = "'fin_inicio', 'inicio_inicio', 'fin_fin', 'inicio_fin'"


def upgrade() -> None:
    """Crea los diagramas de Gantt propios (nombre de hasta 200 caracteres único sin
    distinguir mayúsculas, descripción, fecha y hora de la última modificación y los
    colores "#rrggbb" de sus tareas, subtareas, tareas resumen e hitos), sus
    tareas (con su diagrama, su padre, su orden, texto, fechas de inicio y fin, progreso
    y tipo) y los enlaces entre ellas (únicos por origen, destino y tipo). Borrar un
    diagrama o una tarea borra lo que depende de ellos (ON DELETE CASCADE). No cambia
    ningún dato existente."""
    op.create_table(
        "gantt_diagramas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nombre", sa.String(length=200, collation=_INTERCALACION), nullable=False),
        sa.Column("descripcion", sa.String(length=1000), nullable=True),
        sa.Column("actualizado", sa.DateTime(timezone=False), nullable=False),
        sa.Column("color_tarea", sa.String(length=7), nullable=False, server_default="#3b82f6"),
        sa.Column(
            "color_subtarea", sa.String(length=7), nullable=False, server_default="#0ea5e9"
        ),
        sa.Column("color_resumen", sa.String(length=7), nullable=False, server_default="#059669"),
        sa.Column("color_hito", sa.String(length=7), nullable=False, server_default="#9333ea"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nombre"),
    )
    op.create_table(
        "gantt_tareas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("diagrama_id", sa.Integer(), nullable=False),
        sa.Column("padre_id", sa.Integer(), nullable=True),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("texto", sa.String(length=200), nullable=False),
        sa.Column("inicio", sa.Date(), nullable=False),
        sa.Column("fin", sa.Date(), nullable=False),
        sa.Column("progreso", sa.SmallInteger(), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.CheckConstraint(f"tipo IN ({_TIPOS_TAREA})", name="ck_gantt_tareas_tipo_valido"),
        sa.ForeignKeyConstraint(["diagrama_id"], ["gantt_diagramas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["padre_id"], ["gantt_tareas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "gantt_enlaces",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("diagrama_id", sa.Integer(), nullable=False),
        sa.Column("origen_id", sa.Integer(), nullable=False),
        sa.Column("destino_id", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.CheckConstraint(f"tipo IN ({_TIPOS_ENLACE})", name="ck_gantt_enlaces_tipo_valido"),
        sa.ForeignKeyConstraint(["diagrama_id"], ["gantt_diagramas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["origen_id"], ["gantt_tareas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["destino_id"], ["gantt_tareas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "origen_id", "destino_id", "tipo", name="uq_gantt_enlaces_origen_destino_tipo"
        ),
    )


def downgrade() -> None:
    """Borra los diagramas de Gantt con sus tareas y enlaces (se pierden). El resto de
    los datos no cambia."""
    op.drop_table("gantt_enlaces")
    op.drop_table("gantt_tareas")
    op.drop_table("gantt_diagramas")
