from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Index, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.db.database import Base

# En PostgreSQL usa JSONB nativo; en SQLite (tests) usa JSON estándar.
JSONBColumn = JSONB().with_variant(JSON(), "sqlite")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PacienteModel(Base):
    __tablename__ = "pacientes"

    id = Column(String(32), primary_key=True)  # clean_dni
    dni = Column(String(32), nullable=False, index=True)
    nombre = Column(String(255), nullable=True)
    fecha_nacimiento = Column(String(64), nullable=True)
    obra_social = Column(String(255), nullable=True)
    nro_afiliado = Column(String(128), nullable=True)
    observaciones = Column(Text, nullable=False, default="")
    ultima_actualizacion = Column(String(64), nullable=False)
    datos_extra = Column(JSONBColumn, nullable=True)

    historias = relationship(
        "HistoriaClinicaModel",
        back_populates="paciente",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class HistoriaClinicaModel(Base):
    __tablename__ = "historias_clinicas"

    id = Column(String(64), primary_key=True)
    paciente_id = Column(
        String(32),
        ForeignKey("pacientes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    paciente_dni = Column(String(32), nullable=True, index=True)
    dedup_key = Column(String(128), unique=True, nullable=True, index=True)
    estado = Column(String(64), nullable=False, default="pendiente_validacion", index=True)
    nivel_criticidad = Column(String(32), nullable=False, default="medio")
    fecha_consulta = Column(String(64), nullable=True, index=True)
    diagnostico = Column(String(255), nullable=True)
    forma = Column(String(32), nullable=True)
    nombre_archivo = Column(String(255), nullable=True)

    # Columnas JSONB: almacenan el borrador NLP y la versión validada sin rigidez de esquema
    borrador = Column(JSONBColumn, nullable=True)
    validada = Column(JSONBColumn, nullable=True)
    extra_payload = Column(JSONBColumn, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)

    paciente = relationship("PacienteModel", back_populates="historias")

    __table_args__ = (
        Index(
            "ix_historias_borrador_gin",
            "borrador",
            postgresql_using="gin",
        ),
        Index(
            "ix_historias_validada_gin",
            "validada",
            postgresql_using="gin",
        ),
    )


class ImportJobModel(Base):
    __tablename__ = "import_jobs"

    job_id = Column(String(64), primary_key=True)
    status = Column(String(32), nullable=False, default="received", index=True)
    payload = Column(JSONBColumn, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)
