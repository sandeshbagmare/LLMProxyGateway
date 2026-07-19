"""
Database module — SQLite async setup with auto-migration.
Tables: providers, virtual_models, model_provider_links, settings
"""

import aiosqlite
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gateway.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS providers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'openai_compatible',
    base_url TEXT NOT NULL,
    api_key TEXT NOT NULL DEFAULT '',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS virtual_models (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    strategy TEXT NOT NULL DEFAULT 'single',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS model_provider_links (
    id TEXT PRIMARY KEY,
    virtual_model_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    provider_model_name TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (virtual_model_id) REFERENCES virtual_models(id) ON DELETE CASCADE,
    FOREIGN KEY (provider_id) REFERENCES providers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


async def get_db() -> aiosqlite.Connection:
    """Get a database connection with row_factory enabled."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db():
    """Initialize the database schema and default settings."""
    db = await get_db()
    try:
        await db.executescript(SCHEMA)

        # Insert default settings if they don't exist
        defaults = {
            "gateway_key": "sandesh",
            "port": "1188",
        }
        for key, value in defaults.items():
            await db.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )
        await db.commit()
    finally:
        await db.close()


async def fetch_all(query: str, params: tuple = ()) -> list[dict]:
    """Execute a query and return all rows as dicts."""
    db = await get_db()
    try:
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        await db.close()


async def fetch_one(query: str, params: tuple = ()) -> dict | None:
    """Execute a query and return a single row as dict, or None."""
    db = await get_db()
    try:
        cursor = await db.execute(query, params)
        row = await cursor.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def execute(query: str, params: tuple = ()):
    """Execute a write query and commit."""
    db = await get_db()
    try:
        await db.execute(query, params)
        await db.commit()
    finally:
        await db.close()


async def execute_many(query: str, params_list: list[tuple]):
    """Execute a write query for many rows and commit."""
    db = await get_db()
    try:
        await db.executemany(query, params_list)
        await db.commit()
    finally:
        await db.close()
