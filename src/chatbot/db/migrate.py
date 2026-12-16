"""Minimal forward-only SQL migration runner.

Migrations are ``NNN_name.sql`` files in ``db/migrations``. Each runs once, in
order, inside a transaction, and is recorded in ``chatbot_app.schema_migrations``.
"""

import logging
from pathlib import Path

import asyncpg

logger = logging.getLogger(__name__)

SCHEMA = "chatbot_app"
MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_LOCK_ID = 727_001  # arbitrary, shared by all app instances


def load_migrations(directory: Path = MIGRATIONS_DIR) -> list[tuple[str, str]]:
    """Return ``(version, sql)`` pairs sorted by version."""
    return [
        (path.stem, path.read_text(encoding="utf-8")) for path in sorted(directory.glob("*.sql"))
    ]


async def run_migrations(
    pool: asyncpg.Pool, migrations: list[tuple[str, str]] | None = None
) -> list[str]:
    """Apply pending migrations and return the versions that were applied."""
    if migrations is None:
        migrations = load_migrations()
    applied: list[str] = []

    async with pool.acquire() as conn:
        # Serialise concurrent startups.
        await conn.execute("SELECT pg_advisory_lock($1)", _LOCK_ID)
        try:
            await conn.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
            await conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {SCHEMA}.schema_migrations (
                    version    text PRIMARY KEY,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            done = {
                row["version"]
                for row in await conn.fetch(f"SELECT version FROM {SCHEMA}.schema_migrations")
            }

            for version, sql in migrations:
                if version in done:
                    continue
                async with conn.transaction():
                    await conn.execute(sql)
                    await conn.execute(
                        f"INSERT INTO {SCHEMA}.schema_migrations (version) VALUES ($1)",
                        version,
                    )
                applied.append(version)
                logger.info("Applied migration %s", version)
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", _LOCK_ID)

    return applied
