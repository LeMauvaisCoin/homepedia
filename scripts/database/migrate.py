# /// script
# requires-python = ">=3.13"
# dependencies = ["psycopg[binary]==3.3.5"]
# ///
"""Apply the pending migrations of `database/migrations` to `DATABASE_URL`.

Run with `bun run db:migrate` for the local database. Files are applied in
name order, each in its own transaction with its version (the timestamp before
the first underscore) recorded in `migrations.applied`: a file that fails leaves
no trace and stops the run.

With `--seed`, a database that had no migration yet also receives
`database/seeds`. Never pass it for a hosted database.
"""

import os
import sys
from pathlib import Path

import psycopg

DATABASE = Path(__file__).resolve().parents[2] / "database"

APPLIED = """
create schema if not exists migrations;
create table if not exists migrations.applied (
  version text primary key,
  applied_at timestamptz not null default now()
)
"""


def main() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute(APPLIED)
        rows = connection.execute("select version from migrations.applied")
        applied = {version for (version,) in rows}
        connection.commit()
        for path in sorted((DATABASE / "migrations").glob("*.sql")):
            version = path.name.split("_")[0]
            if version in applied:
                continue
            with connection.transaction():
                connection.execute(path.read_bytes())
                connection.execute(
                    "insert into migrations.applied (version) values (%s)", (version,)
                )
            sys.stdout.write(f"applied {path.name}\n")
        if "--seed" in sys.argv[1:] and not applied:
            for path in sorted((DATABASE / "seeds").glob("*.sql")):
                connection.execute(path.read_bytes())
                sys.stdout.write(f"seeded {path.name}\n")


if __name__ == "__main__":
    main()
