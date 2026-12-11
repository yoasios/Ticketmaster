from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("datapass")

# Increase pool size to handle concurrent test load
engine = create_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=40,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_columns():
    """Lightweight SQLite migration: add columns introduced after initial
    schema creation. create_all() only creates missing tables, not columns.
    Safe to call on every startup; no-ops on non-SQLite databases."""
    if not DATABASE_URL or not DATABASE_URL.startswith("sqlite"):
        return
    migrations = [
        ("book_venue", "seat_price", "FLOAT"),
    ]
    try:
        with engine.begin() as conn:
            for table, column, ddl_type in migrations:
                cols = {
                    row[1]
                    for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")
                }
                if column not in cols:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"
                    )
    except Exception:
        # Table may not exist yet (first run) - create_all handles it
        pass