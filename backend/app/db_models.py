"""Tables SQLAlchemy de la persistance (P1).

- ``images``          une ligne par contenu distinct (SHA256 unique), fichier dans STORAGE_DIR
- ``model_versions``  une ligne par modèle servi (SHA256 ONNX unique)
- ``inspections``     une analyse réelle d'une image par un modèle (enregistrement de détection)
- ``regions``         régions segmentées renvoyées par le modèle
- ``class_stats``     statistiques par classe renvoyées par le modèle
- ``status_history``  historique des changements manuels (statut, sévérité, notes)

Aucune valeur n'est inventée : tout provient de la réponse du moteur ou d'une saisie manuelle.
La sévérité est uniquement MANUELLE (``severity_source = 'manual'``) ; le modèle n'en produit pas.

Propriété (P2) : ``inspections.created_by`` est le PROPRIÉTAIRE de l'inspection (``sub`` du jeton
Supabase vérifié, ou ``local`` en mode local). Toutes les requêtes de l'API filtrent sur cette
colonne. Les inspections créées avant P2 ont ``created_by`` NULL : elles ne sont visibles par
personne via l'API et ne sont ni supprimées ni attribuées automatiquement.
``images`` est partagé par contenu (SHA256) et ne porte aucune donnée propre à un utilisateur :
le nom de fichier d'origine est enregistré par inspection (``inspections.original_filename``).

Version du schéma : ``SCHEMA_VERSION`` (table ``schema_version``) ; voir ``migrate.py``.
Version 3 (P3) : table additive ``inspection_locations`` (position GPS EXIF réelle, enregistrée
seulement si l'utilisateur l'a demandé). Une base en version 2 reste utilisable
(``MIN_COMPATIBLE_VERSION``) : seules les positions sont alors indisponibles.
Version 4 (équipes) : tables additives ``teams`` (équipes créées par l'utilisateur, propres à
son compte) et ``inspection_assignments`` (historique des affectations : une affectation est
close par ``ended_at``, jamais supprimée). Bases en version 2 ou 3 : équipes indisponibles.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

SCHEMA_VERSION = 4
MIN_COMPATIBLE_VERSION = 2
LOCATION_SOURCES = ("exif",)
STATUSES = ("new", "in_review", "confirmed", "false_positive", "assigned", "resolved")
SEVERITIES = ("low", "medium", "high", "critical")


def utcnow():
    return datetime.now(timezone.utc)


def _in(column, values):
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass


class SchemaVersion(Base):
    __tablename__ = "schema_version"

    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Image(Base):
    __tablename__ = "images"

    id: Mapped[int] = mapped_column(primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    # rempli uniquement par les bases P1 (avant P2) ; plus écrit ni exposé (donnée personnelle)
    original_filename: Mapped[str | None] = mapped_column(String(255))
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    onnx_sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    model_id: Mapped[str | None] = mapped_column(String(32))
    architecture: Mapped[str | None] = mapped_column(String(64))
    variant: Mapped[str | None] = mapped_column(String(16))
    onnx_file: Mapped[str | None] = mapped_column(String(255))
    opset: Mapped[int | None] = mapped_column(Integer)
    classes: Mapped[list] = mapped_column(JSON, nullable=False)
    val_miou_fg: Mapped[float | None] = mapped_column(Float)
    mlflow_run_id: Mapped[str | None] = mapped_column(String(64))
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Inspection(Base):
    __tablename__ = "inspections"
    __table_args__ = (
        CheckConstraint(_in("status", STATUSES), name="ck_inspections_status"),
        CheckConstraint(
            f"severity IS NULL OR {_in('severity', SEVERITIES)}",
            name="ck_inspections_severity",
        ),
        CheckConstraint(
            "(severity IS NULL AND severity_source IS NULL) OR severity_source = 'manual'",
            name="ck_inspections_severity_manual",
        ),
        # déduplication PAR PROPRIÉTAIRE : une même image peut être inspectée par chacun
        UniqueConstraint(
            "created_by",
            "image_id",
            "model_version_id",
            "params_key",
            name="uq_inspection_owner_identity",
        ),
        Index("ix_inspections_created_by", "created_by"),
        Index("ix_inspections_created_at", "created_at"),
        Index("ix_inspections_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    image_id: Mapped[int] = mapped_column(ForeignKey("images.id"), nullable=False)
    model_version_id: Mapped[int] = mapped_column(
        ForeignKey("model_versions.id"), nullable=False
    )
    task: Mapped[str] = mapped_column(String(16), nullable=False, default="road")
    # paramètres de post-traitement (min_region_pixels…) : un même modèle avec d'autres
    # paramètres donne d'autres régions, donc une autre inspection
    params: Mapped[dict] = mapped_column(JSON, nullable=False)
    params_key: Mapped[str] = mapped_column(String(64), nullable=False)
    region_count: Mapped[int] = mapped_column(Integer, nullable=False)
    image_width: Mapped[int] = mapped_column(Integer, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, nullable=False)
    mask_path: Mapped[str] = mapped_column(String(255), nullable=False)
    mask_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    timing_ms: Mapped[dict] = mapped_column(JSON, nullable=False)
    inference_ms: Mapped[float] = mapped_column(Float, nullable=False)
    server_ms: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="new")
    severity: Mapped[str | None] = mapped_column(String(16))
    severity_source: Mapped[str | None] = mapped_column(String(16))
    notes: Mapped[str | None] = mapped_column(Text)
    original_filename: Mapped[str | None] = mapped_column(String(255))
    created_by: Mapped[str | None] = mapped_column(String(64))  # propriétaire
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    image: Mapped[Image] = relationship(lazy="joined")
    model_version: Mapped[ModelVersion] = relationship(lazy="joined")
    regions: Mapped[list["Region"]] = relationship(
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="Region.position",
    )
    class_stats: Mapped[list["ClassStat"]] = relationship(
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="ClassStat.class_id",
    )
    history: Mapped[list["StatusChange"]] = relationship(
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="StatusChange.id",
    )


class Region(Base):
    __tablename__ = "regions"
    __table_args__ = (
        Index("ix_regions_inspection_class", "inspection_id", "class_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_id: Mapped[int] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, nullable=False)
    class_name: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bbox: Mapped[list] = mapped_column(JSON, nullable=False)
    polygon: Mapped[list] = mapped_column(JSON, nullable=False)
    area_pixels: Mapped[int | None] = mapped_column(Integer)
    area_ratio: Mapped[float] = mapped_column(Float, nullable=False)

    inspection: Mapped[Inspection] = relationship(back_populates="regions")


class ClassStat(Base):
    __tablename__ = "class_stats"
    __table_args__ = (
        UniqueConstraint("inspection_id", "class_id", name="uq_class_stat"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_id: Mapped[int] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False
    )
    class_id: Mapped[int] = mapped_column(Integer, nullable=False)
    class_name: Mapped[str] = mapped_column(String(32), nullable=False)
    pixel_count: Mapped[int] = mapped_column(Integer, nullable=False)
    pixel_ratio: Mapped[float] = mapped_column(Float, nullable=False)
    mean_confidence: Mapped[float] = mapped_column(Float, nullable=False)

    inspection: Mapped[Inspection] = relationship(back_populates="class_stats")


class StatusChange(Base):
    __tablename__ = "status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_id: Mapped[int] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False
    )
    field: Mapped[str] = mapped_column(String(16), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)
    changed_by: Mapped[str | None] = mapped_column(String(64))
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    inspection: Mapped[Inspection] = relationship(back_populates="history")


class InspectionLocation(Base):
    """Position GPS RÉELLE d'une inspection (version 3). Jamais estimée ni inventée.

    ``source = 'exif'`` : lue dans les métadonnées GPS de l'image envoyée, uniquement si
    l'utilisateur l'a demandé (``store_gps``). Une inspection sans position n'a pas de ligne.
    """

    __tablename__ = "inspection_locations"
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_location_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_location_longitude"),
        CheckConstraint(_in("source", LOCATION_SOURCES), name="ck_location_source"),
    )

    inspection_id: Mapped[int] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), primary_key=True
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Team(Base):
    """Équipe d'intervention créée par un utilisateur (aucune équipe prédéfinie)."""

    __tablename__ = "teams"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_team_owner_name"),
        Index("ix_teams_owner", "owner_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    active: Mapped[bool] = mapped_column(nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class InspectionAssignment(Base):
    """Affectation d'une inspection à une équipe. Close par ``ended_at`` ; jamais supprimée."""

    __tablename__ = "inspection_assignments"
    __table_args__ = (
        Index("ix_assignments_inspection", "inspection_id", "ended_at"),
        Index("ix_assignments_team", "team_id", "ended_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_id: Mapped[int] = mapped_column(
        ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False
    )
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    assigned_by: Mapped[str] = mapped_column(String(64), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(Text)
