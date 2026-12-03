from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

settings = get_settings()

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def ensure_schema_columns() -> None:
    """Apply idempotent additive column migrations for existing local SQLite/PostgreSQL databases."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    migrations = [
        ("projects", "owner_id", "ALTER TABLE projects ADD COLUMN owner_id VARCHAR(36)"),
        ("reference_documents", "file_hash", "ALTER TABLE reference_documents ADD COLUMN file_hash VARCHAR(64) DEFAULT ''"),
    ]
    with engine.begin() as conn:
        for tbl, col, ddl in migrations:
            if tbl in existing_tables:
                cols = {c["name"] for c in inspector.get_columns(tbl)}
                if col not in cols:
                    conn.execute(text(ddl))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
