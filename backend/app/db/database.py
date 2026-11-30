"""
MEDRAS AI - Database engine and session management.
SQLite for keyless local default; PostgreSQL-compatible via DATABASE_URL.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator, Dict, List, Tuple

from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


def normalize_database_url(db_url: str) -> str:
    """Normalize standard postgres:// / postgresql:// URLs to asyncpg for cloud deployments."""
    url = (db_url or "").strip()
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://"):]
    if url.startswith("postgresql://") and "+asyncpg" not in url.split("://", 1)[0]:
        return "postgresql+asyncpg://" + url[len("postgresql://"):]
    return url


def _ensure_sqlite_parent(db_url: str) -> None:
    if db_url.startswith("sqlite"):
        raw_path = db_url.split("///", 1)[-1]
        if raw_path and raw_path != ":memory:":
            Path(raw_path).parent.mkdir(parents=True, exist_ok=True)


settings = get_settings()
_DB_URL = normalize_database_url(settings.DATABASE_URL)
_ensure_sqlite_parent(_DB_URL)

engine = create_async_engine(
    _DB_URL,
    echo=settings.DEBUG,
    connect_args={"check_same_thread": False, "timeout": 15.0} if _DB_URL.startswith("sqlite") else {},
)

async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for database sessions."""
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


_COLUMN_MIGRATIONS: Dict[str, List[Tuple[str, str]]] = {
    "documents": [
        ("processing_stage", "VARCHAR(32) DEFAULT 'READY'"),
        ("index_status", "VARCHAR(32) DEFAULT 'indexed'"),
        ("extraction_version", "VARCHAR(32) DEFAULT '1.0'"),
        ("quality_flags_json", "TEXT DEFAULT '[]'"),
        ("quality_suggestions_json", "TEXT DEFAULT '[]'"),
    ],
    "document_pages": [
        ("width", "INTEGER DEFAULT 0"),
        ("height", "INTEGER DEFAULT 0"),
        ("has_embedded_text", "BOOLEAN DEFAULT 0"),
        ("has_images", "BOOLEAN DEFAULT 0"),
        ("is_mixed_page", "BOOLEAN DEFAULT 0"),
        ("ocr_details_json", "TEXT DEFAULT '{}'"),
    ],
    "document_spans": [
        ("bbox_json", "TEXT"),
        ("observation_id", "VARCHAR(64)"),
    ],
    "observations": [
        ("report_date", "VARCHAR(32)"),
        ("normalized_unit", "VARCHAR(64)"),
        ("qualitative_value", "VARCHAR(64)"),
        ("operator_symbol", "VARCHAR(8)"),
        ("extraction_engine", "VARCHAR(64) DEFAULT 'legacy'"),
        ("verification_status", "VARCHAR(32) DEFAULT 'unverified'"),
        ("extraction_run_id", "VARCHAR(64)"),
        ("bbox_json", "TEXT"),
    ],
}


def _apply_column_migrations(sync_conn) -> None:
    insp = inspect(sync_conn)
    existing_tables = set(insp.get_table_names())
    for table_name, columns in _COLUMN_MIGRATIONS.items():
        if table_name not in existing_tables:
            continue
        existing_cols = {col["name"] for col in insp.get_columns(table_name)}
        for col_name, col_ddl in columns:
            if col_name not in existing_cols:
                sync_conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))


async def init_db() -> None:
    """Create all tables on startup and migrate existing schemas idempotently."""
    async with engine.begin() as conn:
        from app.models import audit, care_task, document, extraction, observation, patient  # noqa: F401
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_apply_column_migrations)

    # Seed/sync MedicalTerminology table idempotently
    from sqlalchemy import select
    from app.models.extraction import MedicalTerminology
    from app.services.retrieval.terminology import terminology_catalog_rows

    async with async_session_maker() as session:
        existing = {
            row.canonical_id: row
            for row in (await session.execute(select(MedicalTerminology))).scalars().all()
        }
        now = datetime.now(timezone.utc)
        for item in terminology_catalog_rows():
            cid = item["canonical_id"]
            if cid in existing:
                row = existing[cid]
                row.display_name = item["display_name"]
                row.panel = item["panel"]
                row.synonyms_json = json.dumps(item["synonyms"])
                row.expected_units_json = json.dumps(item["expected_units"])
                row.distinct_from_json = json.dumps(item["distinct_from"])
                row.tamil_label = item["tamil_label"]
                row.tanglish_aliases_json = json.dumps(item["tanglish_aliases"])
                row.updated_at = now
            else:
                session.add(
                    MedicalTerminology(
                        canonical_id=cid,
                        display_name=item["display_name"],
                        panel=item["panel"],
                        synonyms_json=json.dumps(item["synonyms"]),
                        expected_units_json=json.dumps(item["expected_units"]),
                        distinct_from_json=json.dumps(item["distinct_from"]),
                        tamil_label=item["tamil_label"],
                        tanglish_aliases_json=json.dumps(item["tanglish_aliases"]),
                        updated_at=now,
                    )
                )
        await session.commit()


async def close_db() -> None:
    """Close database engine."""
    await engine.dispose()
