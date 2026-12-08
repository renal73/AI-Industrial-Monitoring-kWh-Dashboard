"""
Migration runner.

Applies `database/migrations/*.sql` then `database/seeds/*.sql` in filename order,
recording what has run in `schema_migrations`. Every file is idempotent
(`IF NOT EXISTS` / `ON CONFLICT`), so a re-run is safe.

Usage (from the repository root, with the project venv):
    python -m database.migrate            # apply pending files
    python -m database.migrate --status    # show what is applied
    python -m database.migrate --dry-run   # list files, touch nothing
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import psycopg2

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = REPO_ROOT / "database" / "migrations"
SEEDS = REPO_ROOT / "database" / "seeds"


def dsn_from_env() -> str:
    """Read the same DATABASE_URL the API uses, as a libpq DSN."""
    try:
        from app.core.config import settings  # type: ignore

        url = settings.database_url
    except Exception:  # noqa: BLE001 - runner must work without the app on path
        import os

        url = os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg2://postgres:0000@localhost:5433/power_monitoring",
        )
    return url.replace("postgresql+psycopg2://", "postgresql://").replace(
        "postgresql+psycopg://", "postgresql://"
    )


def files() -> list[Path]:
    out: list[Path] = []
    for folder in (MIGRATIONS, SEEDS):
        if folder.is_dir():
            out.extend(sorted(p for p in folder.glob("*.sql")))
    return out


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:32]


def ensure_ledger(cur) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS public.schema_migrations (
            filename   varchar(200) PRIMARY KEY,
            checksum   varchar(64) NOT NULL,
            applied_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply additive DB migrations")
    parser.add_argument("--status", action="store_true", help="list state and exit")
    parser.add_argument("--dry-run", action="store_true", help="list files only")
    args = parser.parse_args(argv)

    todo = files()
    if args.dry_run:
        for path in todo:
            print(f"[dry-run] {path.relative_to(REPO_ROOT)}")
        return 0

    conn = psycopg2.connect(dsn_from_env(), connect_timeout=10)
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            ensure_ledger(cur)
            conn.commit()

            applied = {}
            cur.execute("SELECT filename, checksum FROM public.schema_migrations")
            for name, digest in cur.fetchall():
                applied[name] = digest

            if args.status:
                for path in todo:
                    name = path.name
                    state = "applied" if name in applied else "PENDING"
                    if name in applied and applied[name] != checksum(path):
                        state = "CHANGED (checksum differs)"
                    print(f"{state:<24} {path.relative_to(REPO_ROOT)}")
                return 0

            for path in todo:
                name = path.name
                digest = checksum(path)
                if applied.get(name) == digest:
                    print(f"skip   {name} (already applied)")
                    continue
                print(f"apply  {name} ...", end=" ", flush=True)
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute(
                    """
                    INSERT INTO public.schema_migrations (filename, checksum)
                    VALUES (%s, %s)
                    ON CONFLICT (filename)
                    DO UPDATE SET checksum = EXCLUDED.checksum, applied_at = now()
                    """,
                    (name, digest),
                )
                conn.commit()
                print("ok")
        return 0
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        print(f"\nMIGRATION FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
