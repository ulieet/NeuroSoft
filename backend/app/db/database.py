import os
import logging
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session

logger = logging.getLogger(__name__)

Base = declarative_base()

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None
_db_available: Optional[bool] = None
_configured_url: Optional[str] = None


def _load_env_if_needed() -> None:
    """Carga variables desde .env si DATABASE_URL aún no está en el entorno."""
    if os.getenv("DATABASE_URL"):
        return
    for d in (".", "backend", ".."):
        env_path = os.path.join(d, ".env")
        if os.path.exists(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip('"').strip("'")
                        if k and k not in os.environ:
                            os.environ[k] = v
            except Exception:
                pass


def get_database_url() -> str:
    _load_env_if_needed()
    return os.getenv("DATABASE_URL", "").strip()


def reset_db_state() -> None:
    """Reinicia el estado cacheado de la conexión (útil para tests o recargas)."""
    global _engine, _SessionLocal, _db_available, _configured_url
    if _engine is not None:
        try:
            _engine.dispose()
        except Exception:
            pass
    _engine = None
    _SessionLocal = None
    _db_available = None
    _configured_url = None


def _build_engine(db_url: str) -> Engine:
    kwargs = {"pool_pre_ping": True, "future": True}
    if db_url.startswith("postgresql"):
        kwargs["connect_args"] = {"connect_timeout": 3}
    elif db_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(db_url, **kwargs)


def init_db(force: bool = False) -> bool:
    """
    Inicializa el motor SQLAlchemy y crea las tablas si la base está disponible.
    Retorna True si se conectó correctamente a la base SQL (PostgreSQL/SQLite),
    o False si se debe operar en modo fallback con archivos JSON locales.
    """
    global _engine, _SessionLocal, _db_available, _configured_url

    db_url = get_database_url()
    if not force and _db_available is not None and _configured_url == db_url:
        return _db_available

    if force or _configured_url != db_url:
        reset_db_state()

    _configured_url = db_url
    if not db_url:
        _db_available = False
        logger.info("DATABASE_URL no configurado. Usando persistencia local en archivos JSON.")
        return False

    try:
        # Importar modelos para registrar metadata antes de create_all
        from app.db import models  # noqa: F401

        engine = _build_engine(db_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))

        Base.metadata.create_all(bind=engine)
        _engine = engine
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
        _db_available = True
        logger.info("Persistencia SQL híbrida (relacional + JSONB) inicializada correctamente.")
        return True
    except Exception as exc:
        logger.warning(
            "No se pudo conectar a la base de datos (%s). Activando fallback a archivos JSON locales.",
            exc,
        )
        _engine = None
        _SessionLocal = None
        _db_available = False
        return False


def is_db_available() -> bool:
    if _db_available is None or _configured_url != get_database_url():
        return init_db()
    return _db_available


def get_engine() -> Optional[Engine]:
    if not is_db_available():
        return None
    return _engine


def get_persistence_mode() -> str:
    """Retorna el modo activo de persistencia para monitoreo y healthcheck."""
    if not is_db_available():
        return "json_files_fallback"
    db_url = get_database_url()
    if db_url.startswith("postgresql"):
        return "postgresql_jsonb"
    return "sql_json"


@contextmanager
def get_session() -> Iterator[Session]:
    if not is_db_available() or _SessionLocal is None:
        raise RuntimeError("Base de datos SQL no disponible.")
    session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
