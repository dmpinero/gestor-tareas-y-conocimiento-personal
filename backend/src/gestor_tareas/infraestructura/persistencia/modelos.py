"""Modelos ORM de SQLAlchemy.

Cada modelo hereda de ``Base`` (ver ``sesion.py``) para registrarse en
``Base.metadata``, que es lo que Alembic compara con la base de datos al
generar migraciones con ``--autogenerate``.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    false,
    func,
    select,
)
from sqlalchemy.dialects.mysql import MEDIUMBLOB, MEDIUMTEXT
from sqlalchemy.orm import (
    Mapped,
    WriteOnlyMapped,
    column_property,
    mapped_column,
    relationship,
)

from gestor_tareas.dominio.gantt.entidades import COLORES_POR_DEFECTO, TIPOS_ENLACE, TIPOS_TAREA
from gestor_tareas.dominio.siguientes.entidades import Lista
from gestor_tareas.dominio.tarea.entidades import TipoTarea
from gestor_tareas.infraestructura.persistencia.sesion import Base

# Intercalación de los nombres de los catálogos: sin distinguir mayúsculas pero sí
# tildes ("Urgente" = "URGENTE", "Cafe" ≠ "Café"). La de MySQL por defecto
# (utf8mb4_0900_ai_ci) tampoco distingue tildes, y el spec solo pide lo primero.
# El índice único y las búsquedas por nombre usan esta intercalación.
INTERCALACION_NOMBRES_CATALOGO = "utf8mb4_0900_as_ci"

# Tipo de la columna `texto` de los comentarios (de tareas, subtareas y pasos).
_TEXTO_COMENTARIO = Text().with_variant(MEDIUMTEXT(), "mysql")


class ImagenModelo(Base):
    """Imagen subida para los comentarios. No tiene claves ajenas: los comentarios
    la usan por su URL dentro de su HTML, y varios pueden usar la misma."""

    __tablename__ = "imagenes"

    # UUID4 en hexadecimal: la URL de la imagen no se puede adivinar.
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    tamano: Mapped[int] = mapped_column(Integer, nullable=False)
    # MEDIUMBLOB admite hasta 16 MB; la API limita cada imagen a 5 MB. Así las
    # copias de seguridad de la base de datos incluyen las imágenes.
    contenido: Mapped[bytes] = mapped_column(
        LargeBinary().with_variant(MEDIUMBLOB(), "mysql"), nullable=False
    )
    # DATETIME sin zona horaria con el instante en UTC.
    creada: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)


class EtiquetaModelo(Base):
    __tablename__ = "etiquetas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(
        String(50, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )


class PersonaModelo(Base):
    __tablename__ = "personas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(
        String(100, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )


class SubestadoModelo(Base):
    """Subestado del catálogo. Una tarea tiene como mucho uno; borrarlo deja sus
    tareas sin subestado (ON DELETE SET NULL de ``tareas.subestado_id``)."""

    __tablename__ = "subestados"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(
        String(50, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )


class CodigoServicioModelo(Base):
    """Código de servicio del catálogo del alta de oportunidades AXAS MS3 (p. ej.
    «AXAS0024»). Ninguna tabla lo referencia."""

    __tablename__ = "codigos_servicio"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(
        String(20, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )


class ServicioModelo(Base):
    """Servicio creado por el usuario. El par (cliente, nombre) es único sin distinguir
    mayúsculas. Borrarlo borra sus asociaciones con personas (ON DELETE CASCADE de
    ``servicio_personas``); si tiene CPOs, lo impide la clave ajena de ``cpos``."""

    __tablename__ = "servicios"
    __table_args__ = (UniqueConstraint("cliente", "nombre", name="uq_servicios_cliente_nombre"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente: Mapped[str] = mapped_column(
        String(200, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False
    )
    nombre: Mapped[str] = mapped_column(
        String(200, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False
    )


# Personas asociadas a cada servicio (las que pueden estar en sus CPOs). Borrar el
# servicio borra las asociaciones; borrar una persona asociada lo impide la clave ajena.
servicio_personas = Table(
    "servicio_personas",
    Base.metadata,
    Column("servicio_id", ForeignKey("servicios.id", ondelete="CASCADE"), primary_key=True),
    Column("persona_id", ForeignKey("personas.id"), primary_key=True),
)

# Personas de cada CPO. Borrar la CPO borra sus personas; borrar una persona de alguna
# CPO lo impide la clave ajena.
cpo_personas = Table(
    "cpo_personas",
    Base.metadata,
    Column("cpo_id", ForeignKey("cpos.id", ondelete="CASCADE"), primary_key=True),
    Column("persona_id", ForeignKey("personas.id"), primary_key=True),
)


class ConsumoCpoModelo(Base):
    """Horas que una persona consume de una CPO en un mes (``mes`` es el día 1). Hay como
    mucho uno por CPO, persona y mes. Borrar la CPO borra sus consumos; borrar la
    persona lo impide la clave ajena."""

    __tablename__ = "consumos_cpo"
    __table_args__ = (
        UniqueConstraint("cpo_id", "persona_id", "mes", name="uq_consumos_cpo_cpo_persona_mes"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cpo_id: Mapped[int] = mapped_column(ForeignKey("cpos.id", ondelete="CASCADE"), nullable=False)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id"), nullable=False)
    mes: Mapped[date] = mapped_column(Date, nullable=False)
    horas: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    persona: Mapped[PersonaModelo] = relationship(lazy="selectin")


class ConsumoPendienteModelo(Base):
    """Horas pendientes de CPO de una persona de un servicio en un mes (``mes`` es el
    día 1). Hay como mucho uno por servicio, persona y mes. Borrar el servicio o la
    persona lo impide la clave ajena."""

    __tablename__ = "consumos_pendientes"
    __table_args__ = (
        UniqueConstraint(
            "servicio_id", "persona_id", "mes", name="uq_consumos_pendientes_servicio_persona_mes"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    servicio_id: Mapped[int] = mapped_column(ForeignKey("servicios.id"), nullable=False)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id"), nullable=False)
    mes: Mapped[date] = mapped_column(Date, nullable=False)
    horas: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    persona: Mapped[PersonaModelo] = relationship(lazy="selectin")
    servicio: Mapped[ServicioModelo] = relationship(lazy="selectin")


class CpoModelo(Base):
    """CPO (bolsa de horas) de un servicio, con sus personas, sus consumos y sus datos
    económicos (descripción, tarifa en €/h, facturado en € y observaciones). El código
    es único sin distinguir mayúsculas; borrar el servicio de una CPO lo impide la
    clave ajena."""

    __tablename__ = "cpos"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(
        String(50, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )
    horas: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    servicio_id: Mapped[int] = mapped_column(ForeignKey("servicios.id"), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tarifa: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    facturado: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal(0), server_default="0"
    )
    observaciones: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    servicio: Mapped[ServicioModelo] = relationship(lazy="selectin")
    personas: Mapped[list[PersonaModelo]] = relationship(
        secondary=cpo_personas, lazy="selectin", passive_deletes=True
    )
    consumos: Mapped[list[ConsumoCpoModelo]] = relationship(
        lazy="selectin", passive_deletes=True, foreign_keys=[ConsumoCpoModelo.cpo_id]
    )


# Relaciones N:M. Borrar una tarea borra sus enlaces; borrar una etiqueta o una
# persona en uso lo impide la clave ajena (RESTRICT por defecto).
tarea_etiquetas = Table(
    "tarea_etiquetas",
    Base.metadata,
    Column("tarea_id", ForeignKey("tareas.id", ondelete="CASCADE"), primary_key=True),
    Column("etiqueta_id", ForeignKey("etiquetas.id"), primary_key=True),
)

tarea_personas = Table(
    "tarea_personas",
    Base.metadata,
    Column("tarea_id", ForeignKey("tareas.id", ondelete="CASCADE"), primary_key=True),
    Column("persona_id", ForeignKey("personas.id"), primary_key=True),
)


# Valores admitidos en `tareas.tipo`. Al añadir un tipo en `TipoTarea`, la
# migración que lo añada debe rehacer el CHECK con la nueva lista.
_TIPOS_TAREA = ", ".join(f"'{tipo.value}'" for tipo in TipoTarea)


class OportunidadModelo(Base):
    """Datos de una tarea de tipo oportunidad: como mucho una fila por tarea."""

    __tablename__ = "oportunidades"

    tarea_id: Mapped[int] = mapped_column(
        ForeignKey("tareas.id", ondelete="CASCADE"), primary_key=True
    )
    codigo: Mapped[str] = mapped_column(String(10), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # TEXT admite 65 535 bytes: 5000 caracteres de hasta 4 bytes caben de sobra. El
    # límite de 5000 caracteres lo valida la API.
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)


class ComentarioSubtareaModelo(Base):
    """Comentario del histórico de una subtarea; borrar la subtarea (o su tarea)
    borra sus comentarios.

    ``editado`` es el instante de su última edición, o NULL si nunca se editó.
    """

    __tablename__ = "comentarios_subtarea"

    id: Mapped[int] = mapped_column(primary_key=True)
    subtarea_id: Mapped[int] = mapped_column(
        ForeignKey("subtareas.id", ondelete="CASCADE"), nullable=False
    )
    # HTML saneado: MEDIUMTEXT admite 16 MB y la API limita el HTML a 50000
    # caracteres (de hasta 4 bytes), así que cabe de sobra.
    texto: Mapped[str] = mapped_column(_TEXTO_COMENTARIO, nullable=False)
    # DATETIME sin zona horaria con el instante en UTC (la columna no guarda la zona).
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    editado: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)


class SubtareaModelo(Base):
    """Subtarea de una tarea. Borrar la tarea borra sus subtareas; borrar una persona
    asignada a alguna lo impide la clave ajena (RESTRICT por defecto).

    ``paso_id`` es el paso del workflow del que nace, o NULL si se añadió a mano:
    borrar el paso (o su workflow) conserva la subtarea y la deja sin paso.

    ``fecha_vencimiento`` es la hora local de vencimiento, sin zona horaria, como la
    de la tarea, o NULL si no tiene.
    """

    __tablename__ = "subtareas"
    __table_args__ = (
        CheckConstraint(
            "prioridad IS NULL OR prioridad BETWEEN 1 AND 5", name="ck_subtareas_prioridad_rango"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tarea_id: Mapped[int] = mapped_column(
        ForeignKey("tareas.id", ondelete="CASCADE"), nullable=False
    )
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    persona_id: Mapped[int | None] = mapped_column(ForeignKey("personas.id"), nullable=True)
    prioridad: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resuelta: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    fecha_vencimiento: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    asignado: Mapped[PersonaModelo | None] = relationship(lazy="selectin")
    paso_id: Mapped[int | None] = mapped_column(
        ForeignKey("pasos_workflow.id", name="fk_subtareas_paso", ondelete="SET NULL"),
        nullable=True,
    )
    # Solo para leer el workflow y el número del paso, que deciden el orden de la
    # subtarea en su tarea; "selectin" los carga para todo un listado en una consulta.
    paso: Mapped["PasoWorkflowModelo | None"] = relationship(
        lazy="selectin", viewonly=True, foreign_keys=[paso_id]
    )
    # Solo para dar de alta los comentarios con los que nace la subtarea en la misma
    # transacción ("write_only": nunca se cargan). Al borrar la subtarea los borra el
    # ON DELETE CASCADE.
    comentarios: WriteOnlyMapped[ComentarioSubtareaModelo] = relationship(passive_deletes=True)
    # Número de comentarios, calculado en la misma consulta que carga la subtarea
    # (subconsulta correlacionada): no es una columna de la tabla. Los comentarios
    # no se cargan con la subtarea.
    numero_comentarios: Mapped[int] = column_property(
        select(func.count(ComentarioSubtareaModelo.id))
        .where(ComentarioSubtareaModelo.subtarea_id == id)
        .correlate_except(ComentarioSubtareaModelo)
        .scalar_subquery()
    )


class ComentarioModelo(Base):
    """Comentario del histórico de una tarea; borrar la tarea borra sus comentarios.

    ``editado`` es el instante de su última edición, o NULL si nunca se editó.

    No hay relación desde ``TareaModelo``: los comentarios no se cargan con la tarea.
    """

    __tablename__ = "comentarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    tarea_id: Mapped[int] = mapped_column(
        ForeignKey("tareas.id", ondelete="CASCADE"), nullable=False
    )
    # HTML saneado: MEDIUMTEXT admite 16 MB y la API limita el HTML a 50000
    # caracteres (de hasta 4 bytes), así que cabe de sobra.
    texto: Mapped[str] = mapped_column(_TEXTO_COMENTARIO, nullable=False)
    # DATETIME sin zona horaria con el instante en UTC (la columna no guarda la zona).
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    editado: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)


class GrupoEstadosModelo(Base):
    """Grupo de estados que se asigna a las tareas. Su nombre es único sin distinguir
    mayúsculas (misma intercalación que los catálogos)."""

    __tablename__ = "grupos_estados"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(
        String(50, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )


class EstadoGrupoModelo(Base):
    """Estado de un grupo; borrar el grupo borra sus estados.

    La posición (1..n sin huecos) y el nombre son únicos dentro del grupo; por la
    unicidad de la posición el repositorio renumera en dos fases. La restricción
    única de (grupo_id, id) es la que permite a las tareas apuntar a la pareja
    grupo-estado con una clave ajena compuesta.
    """

    __tablename__ = "estados_grupo"
    __table_args__ = (
        UniqueConstraint("grupo_id", "posicion", name="uq_estados_grupo_posicion"),
        UniqueConstraint("grupo_id", "nombre", name="uq_estados_grupo_nombre"),
        UniqueConstraint("grupo_id", "id", name="uq_estados_grupo_grupo_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    grupo_id: Mapped[int] = mapped_column(
        ForeignKey("grupos_estados.id", ondelete="CASCADE"), nullable=False
    )
    nombre: Mapped[str] = mapped_column(
        String(50, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False
    )
    posicion: Mapped[int] = mapped_column(Integer, nullable=False)


class WorkflowModelo(Base):
    """Workflow con nombre cuyos pasos se añaden como subtareas a las tareas. Su
    nombre es único sin distinguir mayúsculas (misma intercalación que los
    catálogos)."""

    __tablename__ = "workflows"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(
        String(50, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )


class ComentarioPasoModelo(Base):
    """Comentario del histórico de un paso de un workflow; borrar el paso (o su
    workflow) borra sus comentarios.

    ``editado`` es el instante de su última edición, o NULL si nunca se editó.
    """

    __tablename__ = "comentarios_paso_workflow"

    id: Mapped[int] = mapped_column(primary_key=True)
    paso_id: Mapped[int] = mapped_column(
        ForeignKey(
            "pasos_workflow.id", name="fk_comentarios_paso_workflow_paso", ondelete="CASCADE"
        ),
        nullable=False,
    )
    # HTML saneado: MEDIUMTEXT admite 16 MB y la API limita el HTML a 50000
    # caracteres (de hasta 4 bytes), así que cabe de sobra.
    texto: Mapped[str] = mapped_column(_TEXTO_COMENTARIO, nullable=False)
    # DATETIME sin zona horaria con el instante en UTC (la columna no guarda la zona).
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    editado: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)


class PasoWorkflowModelo(Base):
    """Paso de un workflow; borrar el workflow borra sus pasos.

    El número (posición del paso, 1..n sin huecos) es único dentro del workflow; por
    esa unicidad el repositorio renumera en dos fases. La restricción única empieza
    por ``workflow_id``, así que también sirve de índice de la clave ajena.
    """

    __tablename__ = "pasos_workflow"
    __table_args__ = (UniqueConstraint("workflow_id", "numero", name="uq_pasos_workflow_numero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(50), nullable=False)
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    workflow_id: Mapped[int] = mapped_column(
        ForeignKey("workflows.id", name="fk_pasos_workflow_workflow", ondelete="CASCADE"),
        nullable=False,
    )
    # Número de comentarios, calculado en la misma consulta que carga el paso
    # (subconsulta correlacionada, sin bloqueo): no es una columna de la tabla.
    numero_comentarios: Mapped[int] = column_property(
        select(func.count(ComentarioPasoModelo.id))
        .where(ComentarioPasoModelo.paso_id == id)
        .correlate_except(ComentarioPasoModelo)
        .scalar_subquery()
    )


class TareaVinculadaModelo(Base):
    """Vínculo simple (sin tipos) entre dos tareas distintas.

    Cada vínculo se guarda en los dos sentidos, (A, B) y (B, A), así que las
    vinculadas de una tarea son las filas con su ``tarea_id``. Borrar cualquiera de
    las dos tareas borra las dos filas (ON DELETE CASCADE).
    """

    __tablename__ = "tareas_vinculadas"

    tarea_id: Mapped[int] = mapped_column(
        ForeignKey("tareas.id", name="fk_tareas_vinculadas_tarea", ondelete="CASCADE"),
        primary_key=True,
    )
    vinculada_id: Mapped[int] = mapped_column(
        ForeignKey("tareas.id", name="fk_tareas_vinculadas_vinculada", ondelete="CASCADE"),
        primary_key=True,
    )


class TareaModelo(Base):
    """Tarea.

    El grupo de estados y el estado son los dos NULL o el estado es del grupo: lo
    garantizan el CHECK y la clave ajena compuesta (grupo_estados_id, estado_id) a
    (grupo_id, id) de ``estados_grupo``, que MySQL no comprueba si alguna de las dos
    es NULL. Las claves ajenas no tienen acción: borrar un grupo o un estado con
    tareas lo impide la base de datos, y el repositorio mueve o desasigna antes sus
    tareas en la misma transacción.

    El workflow es opcional y tampoco tiene acción: al borrar un workflow, el
    repositorio deja antes sus tareas sin workflow en la misma transacción.
    """

    __tablename__ = "tareas"
    __table_args__ = (
        CheckConstraint(
            "prioridad IS NULL OR prioridad BETWEEN 1 AND 5", name="ck_tareas_prioridad_rango"
        ),
        CheckConstraint(f"tipo IS NULL OR tipo IN ({_TIPOS_TAREA})", name="ck_tareas_tipo_valido"),
        CheckConstraint(
            "(grupo_estados_id IS NULL) = (estado_id IS NULL)",
            name="ck_tareas_grupo_y_estado",
        ),
        ForeignKeyConstraint(
            ["grupo_estados_id", "estado_id"],
            ["estados_grupo.grupo_id", "estados_grupo.id"],
            name="fk_tareas_estado_del_grupo",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    prioridad: Mapped[int | None] = mapped_column(Integer, nullable=True)
    descripcion: Mapped[str] = mapped_column(String(500), nullable=False)
    # DATETIME sin zona horaria: hora local tal como la escribe la persona usuaria.
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    fecha_vencimiento: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    # "selectin" carga los enlaces de todas las tareas de un listado en una sola
    # consulta por relación, sin N+1.
    etiquetas: Mapped[list[EtiquetaModelo]] = relationship(
        secondary=tarea_etiquetas, lazy="selectin"
    )
    asignados: Mapped[list[PersonaModelo]] = relationship(secondary=tarea_personas, lazy="selectin")
    # Valor de `TipoTarea`, o NULL si la tarea no tiene tipo.
    tipo: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Quitar la oportunidad (asignar None) borra su fila ("delete-orphan"); al borrar
    # la tarea la borra el ON DELETE CASCADE de la base de datos.
    oportunidad: Mapped[OportunidadModelo | None] = relationship(
        lazy="selectin", cascade="all, delete-orphan", passive_deletes=True
    )
    # El valor por defecto de la base de datos deja pendientes las filas que no lo
    # indican, como las que ya existían al añadir la columna.
    completada: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # Subtareas por orden de alta (el repositorio las ordena después por los pasos de
    # su workflow). Al borrar la tarea las borra el ON DELETE CASCADE, y con ellas sus
    # comentarios.
    subtareas: Mapped[list[SubtareaModelo]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by=SubtareaModelo.id,
    )
    # Se guardan los ids; las relaciones solo sirven para leer los nombres.
    grupo_estados_id: Mapped[int | None] = mapped_column(
        ForeignKey("grupos_estados.id", name="fk_tareas_grupo_estados"), nullable=True
    )
    estado_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grupo_estados: Mapped[GrupoEstadosModelo | None] = relationship(
        lazy="selectin", viewonly=True, foreign_keys=[grupo_estados_id]
    )
    estado: Mapped[EstadoGrupoModelo | None] = relationship(
        lazy="selectin",
        viewonly=True,
        primaryjoin=lambda: TareaModelo.estado_id == EstadoGrupoModelo.id,
        foreign_keys=[estado_id],
    )
    # Se guarda el id; la relación solo sirve para leer el nombre.
    workflow_id: Mapped[int | None] = mapped_column(
        ForeignKey("workflows.id", name="fk_tareas_workflow"), nullable=True
    )
    workflow: Mapped[WorkflowModelo | None] = relationship(
        lazy="selectin", viewonly=True, foreign_keys=[workflow_id]
    )
    # Instante desde el que su contador de vencimiento está congelado (completada o en
    # el estado DONE), o NULL si no lo está. DATETIME sin zona horaria con el instante
    # en UTC (la columna no guarda la zona).
    congelada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    # Instante desde el que la tarea está hibernada (su contador de vencimiento no
    # corre), o NULL si no lo está. DATETIME sin zona horaria con el instante en UTC.
    # Independiente de `congelada_en`.
    hibernada_desde: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    # Subestado opcional del catálogo. Borrar el subestado deja la tarea sin él (lo
    # hace la base de datos con ON DELETE SET NULL).
    subestado_id: Mapped[int | None] = mapped_column(
        ForeignKey("subestados.id", name="fk_tareas_subestado", ondelete="SET NULL"),
        nullable=True,
    )
    subestado: Mapped[SubestadoModelo | None] = relationship(
        lazy="selectin", foreign_keys=[subestado_id]
    )
    # Solo para leer: el repositorio guarda los vínculos con sentencias propias (los
    # dos sentidos a la vez). Se cargan las filas, no las tareas vinculadas enteras.
    vinculos: Mapped[list[TareaVinculadaModelo]] = relationship(
        lazy="selectin",
        viewonly=True,
        foreign_keys=[TareaVinculadaModelo.tarea_id],
        primaryjoin=lambda: TareaModelo.id == TareaVinculadaModelo.tarea_id,
    )


class FocoTrabajoModelo(Base):
    """Foco de trabajo: la tarea, o la subtarea de esa tarea, con la que se está
    trabajando ahora. Como mucho una fila, con ``id = 1`` (lo garantiza el CHECK):
    fijar otro foco la sustituye.

    Borrar la tarea o la subtarea en foco borra la fila (ON DELETE CASCADE);
    completarlas no. Que la subtarea sea de la tarea lo comprueba la aplicación.
    """

    __tablename__ = "foco_trabajo"
    __table_args__ = (CheckConstraint("id = 1", name="ck_foco_trabajo_una_fila"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    tarea_id: Mapped[int] = mapped_column(
        ForeignKey("tareas.id", name="fk_foco_trabajo_tarea", ondelete="CASCADE"), nullable=False
    )
    subtarea_id: Mapped[int | None] = mapped_column(
        ForeignKey("subtareas.id", name="fk_foco_trabajo_subtarea", ondelete="CASCADE"),
        nullable=True,
    )
    # DATETIME sin zona horaria con el instante en UTC (la columna no guarda la zona).
    desde: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)


# Valores admitidos en `cola_siguientes.lista`: los de `Lista`.
_LISTAS_SIGUIENTES = ", ".join(f"'{lista.value}'" for lista in Lista)


class ColaSiguientesModelo(Base):
    """Las dos listas de entradas para después del foco: la cola de siguientes y las
    sugerencias elegidas (``lista``, un valor de ``Lista``). Cada entrada es una tarea
    entera (``subtarea_id`` NULL) o una subtarea suya; cada una está como mucho una
    vez y en una sola lista: la columna generada ``subtarea_clave``
    (``COALESCE(subtarea_id, 0)``) hace que el índice único sobre ``(tarea_id,
    subtarea_clave)`` también valga para las tareas enteras. Cada lista se ordena por
    ``posicion`` (e ``id`` a igual posición). La aplicación comprueba que la subtarea
    es de la tarea. ``subtarea_clave`` es virtual (no guardada): MySQL no admite el
    borrado en cascada de ``subtarea_id`` si una columna generada guardada depende de
    ella.

    Las de tareas completadas o subtareas resueltas se conservan en su sitio (la
    aplicación no las muestra), para que al reabrirlas vuelvan a él. Borrar la tarea
    o la subtarea borra sus filas (ON DELETE CASCADE); fijar el foco también las
    borra.
    """

    __tablename__ = "cola_siguientes"
    __table_args__ = (
        CheckConstraint(f"lista IN ({_LISTAS_SIGUIENTES})", name="ck_cola_siguientes_lista_valida"),
        UniqueConstraint("tarea_id", "subtarea_clave", name="uq_cola_siguientes_entrada"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tarea_id: Mapped[int] = mapped_column(
        ForeignKey("tareas.id", name="fk_cola_siguientes_tarea", ondelete="CASCADE"),
        nullable=False,
    )
    subtarea_id: Mapped[int | None] = mapped_column(
        ForeignKey("subtareas.id", name="fk_cola_siguientes_subtarea", ondelete="CASCADE"),
        nullable=True,
    )
    subtarea_clave: Mapped[int] = mapped_column(
        Integer, Computed("COALESCE(subtarea_id, 0)", persisted=False), nullable=False
    )
    lista: Mapped[str] = mapped_column(String(20), nullable=False)
    posicion: Mapped[int] = mapped_column(Integer, nullable=False)


class HistorialFocoModelo(Base):
    """Historial del foco: un periodo por cada vez que se fijó el foco, con los
    nombres de la tarea y la subtarea de ese momento.

    ``hasta`` es NULL en el periodo en curso, el del foco actual; la columna generada
    ``en_curso`` (1 o NULL) con índice único impide que haya más de uno. Borrar la
    tarea o la subtarea deja su id a NULL (ON DELETE SET NULL) y conserva el periodo.
    """

    __tablename__ = "historial_foco"
    __table_args__ = (
        UniqueConstraint("en_curso", name="uq_historial_foco_en_curso"),
        Index("ix_historial_foco_desde", "desde"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tarea_id: Mapped[int | None] = mapped_column(
        ForeignKey("tareas.id", name="fk_historial_foco_tarea", ondelete="SET NULL"),
        nullable=True,
    )
    subtarea_id: Mapped[int | None] = mapped_column(
        ForeignKey("subtareas.id", name="fk_historial_foco_subtarea", ondelete="SET NULL"),
        nullable=True,
    )
    tarea_nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    subtarea_nombre: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # DATETIME sin zona horaria con el instante en UTC (la columna no guarda la zona).
    desde: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    en_curso: Mapped[int | None] = mapped_column(
        SmallInteger, Computed("IF(hasta IS NULL, 1, NULL)", persisted=True), nullable=True
    )


class PaginaNotionModelo(Base):
    """Una página de Notion del índice de Conocimiento. ``id`` es el de Notion;
    ``editada_en`` es su ``last_edited_time`` y ``sincronizada_en``, cuándo se bajó
    su texto (los dos en UTC, sin zona). Borrarla borra sus trozos (ON DELETE
    CASCADE)."""

    __tablename__ = "notion_paginas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    titulo: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    editada_en: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    sincronizada_en: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)


class FragmentoNotionModelo(Base):
    """Un trozo del texto de una página de Notion, en su ``orden`` dentro de ella. El
    índice FULLTEXT de ``texto`` es el de la búsqueda de Conocimiento."""

    __tablename__ = "notion_fragmentos"
    __table_args__ = (
        UniqueConstraint("pagina_id", "orden", name="uq_notion_fragmentos_pagina_orden"),
        Index("ft_notion_fragmentos_texto", "texto", mysql_prefix="FULLTEXT"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pagina_id: Mapped[str] = mapped_column(
        ForeignKey("notion_paginas.id", name="fk_notion_fragmentos_pagina", ondelete="CASCADE"),
        nullable=False,
    )
    orden: Mapped[int] = mapped_column(Integer, nullable=False)
    texto: Mapped[str] = mapped_column(Text, nullable=False)


class SincronizacionNotionModelo(Base):
    """Estado de la sincronización con Notion: una sola fila, con ``id = 1``.
    ``ultima_sincronizacion`` es cuándo terminó la última completa y
    ``en_curso_desde``, cuándo empezó la que está en curso (NULL si no hay
    ninguna). Los dos en UTC, sin zona."""

    __tablename__ = "notion_sincronizacion"
    __table_args__ = (CheckConstraint("id = 1", name="ck_notion_sincronizacion_una_fila"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    ultima_sincronizacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    en_curso_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)


_TIPOS_TAREA_GANTT = ", ".join(f"'{tipo}'" for tipo in TIPOS_TAREA)
_TIPOS_ENLACE_GANTT = ", ".join(f"'{tipo}'" for tipo in TIPOS_ENLACE)


class DiagramaGanttModelo(Base):
    """Diagrama de Gantt propio. El nombre es único sin distinguir mayúsculas;
    ``actualizado`` es la fecha y hora local (sin zona) de su última modificación.
    Borrarlo borra sus tareas y enlaces (ON DELETE CASCADE)."""

    __tablename__ = "gantt_diagramas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(
        String(200, collation=INTERCALACION_NOMBRES_CATALOGO), nullable=False, unique=True
    )
    descripcion: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    # Colores "#rrggbb" de las barras (ver ColoresGantt).
    color_tarea: Mapped[str] = mapped_column(
        String(7), nullable=False, server_default=COLORES_POR_DEFECTO.tarea
    )
    color_subtarea: Mapped[str] = mapped_column(
        String(7), nullable=False, server_default=COLORES_POR_DEFECTO.subtarea
    )
    color_resumen: Mapped[str] = mapped_column(
        String(7), nullable=False, server_default=COLORES_POR_DEFECTO.resumen
    )
    color_hito: Mapped[str] = mapped_column(
        String(7), nullable=False, server_default=COLORES_POR_DEFECTO.hito
    )


class TareaGanttModelo(Base):
    """Tarea de un diagrama de Gantt, en la posición ``orden`` del diagrama. ``padre_id``
    es otra tarea del mismo diagrama (lo garantiza el repositorio); borrar el diagrama o
    el padre la borra (ON DELETE CASCADE)."""

    __tablename__ = "gantt_tareas"
    __table_args__ = (
        CheckConstraint(f"tipo IN ({_TIPOS_TAREA_GANTT})", name="ck_gantt_tareas_tipo_valido"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    diagrama_id: Mapped[int] = mapped_column(
        ForeignKey("gantt_diagramas.id", ondelete="CASCADE"), nullable=False
    )
    padre_id: Mapped[int | None] = mapped_column(
        ForeignKey("gantt_tareas.id", ondelete="CASCADE"), nullable=True
    )
    orden: Mapped[int] = mapped_column(Integer, nullable=False)
    texto: Mapped[str] = mapped_column(String(200), nullable=False)
    inicio: Mapped[date] = mapped_column(Date, nullable=False)
    fin: Mapped[date] = mapped_column(Date, nullable=False)
    progreso: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)


class EnlaceGanttModelo(Base):
    """Dependencia entre dos tareas de un diagrama de Gantt. No se repite el mismo
    origen, destino y tipo; borrar el diagrama o cualquiera de las dos tareas la borra
    (ON DELETE CASCADE)."""

    __tablename__ = "gantt_enlaces"
    __table_args__ = (
        UniqueConstraint(
            "origen_id", "destino_id", "tipo", name="uq_gantt_enlaces_origen_destino_tipo"
        ),
        CheckConstraint(f"tipo IN ({_TIPOS_ENLACE_GANTT})", name="ck_gantt_enlaces_tipo_valido"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    diagrama_id: Mapped[int] = mapped_column(
        ForeignKey("gantt_diagramas.id", ondelete="CASCADE"), nullable=False
    )
    origen_id: Mapped[int] = mapped_column(
        ForeignKey("gantt_tareas.id", ondelete="CASCADE"), nullable=False
    )
    destino_id: Mapped[int] = mapped_column(
        ForeignKey("gantt_tareas.id", ondelete="CASCADE"), nullable=False
    )
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)


__all__ = [
    "Base",
    "ComentarioModelo",
    "ComentarioPasoModelo",
    "ComentarioSubtareaModelo",
    "ConsumoCpoModelo",
    "CpoModelo",
    "DiagramaGanttModelo",
    "EnlaceGanttModelo",
    "EstadoGrupoModelo",
    "EtiquetaModelo",
    "FocoTrabajoModelo",
    "FragmentoNotionModelo",
    "GrupoEstadosModelo",
    "HistorialFocoModelo",
    "OportunidadModelo",
    "PaginaNotionModelo",
    "PasoWorkflowModelo",
    "PersonaModelo",
    "ServicioModelo",
    "SincronizacionNotionModelo",
    "SubestadoModelo",
    "SubtareaModelo",
    "TareaGanttModelo",
    "TareaModelo",
    "WorkflowModelo",
    "cpo_personas",
    "servicio_personas",
    "tarea_etiquetas",
    "tarea_personas",
]
