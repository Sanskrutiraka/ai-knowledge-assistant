#!/usr/bin/env python3
"""
Apply SQL migration files to the database.

Usage:
    python -m scripts.apply_sql

Reads DATABASE_URL from environment (or .env file) and executes each .sql
file in backend/sql/ in alphabetical order.
"""

import asyncio
import os
import sys
from pathlib import Path

import asyncpg
from dotenv import load_dotenv


async def main() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()

    dsn = os.environ.get("DATABASE_URL", "").strip()
    if not dsn:
        print("ERROR: DATABASE_URL environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    sql_dir = Path(__file__).resolve().parent.parent / "backend" / "sql"
    sql_files = sorted(sql_dir.glob("*.sql"))

    if not sql_files:
        print(f"No .sql files found in {sql_dir}")
        return

    print("Connecting to database...")
    conn = await asyncpg.connect(dsn, statement_cache_size=0)

    try:
        for sql_file in sql_files:
            print(f"Applying {sql_file.name}...")
            sql = sql_file.read_text(encoding="utf-8")
            await conn.execute(sql)
            print(f"  ✓ {sql_file.name} applied successfully.")
    finally:
        await conn.close()

    print("All migrations applied.")


if __name__ == "__main__":
    asyncio.run(main())
