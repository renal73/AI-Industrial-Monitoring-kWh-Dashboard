"""
Create or reset the initial administrator.

    python -m database.seed_admin --username admin --password 'Str0ng-Pass!'

The password is never echoed and never written to a file. Existing users are left
untouched unless `--reset` is passed.
"""
from __future__ import annotations

import argparse
import getpass
import sys

import psycopg2

from database.migrate import dsn_from_env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed an application user")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--full-name", default="System Administrator")
    parser.add_argument("--role", default="ADMIN", choices=["ADMIN", "ENGINEERING", "VIEWER"])
    parser.add_argument("--password", help="omit to be prompted without echo")
    parser.add_argument("--reset", action="store_true", help="overwrite an existing user")
    args = parser.parse_args(argv)

    password = args.password or getpass.getpass("Password: ")
    if len(password) < 8:
        print("Password must be at least 8 characters.", file=sys.stderr)
        return 2

    # Imported lazily so the module works when the API package is not on the path.
    sys.path.insert(0, str((__import__("pathlib").Path(__file__).resolve().parents[1] / "services" / "api")))
    from app.core.security import hash_password  # noqa: PLC0415

    conn = psycopg2.connect(dsn_from_env(), connect_timeout=10)
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM public.app_roles WHERE role_code = %s", (args.role,))
            row = cur.fetchone()
            if not row:
                print("Roles are missing — run `python -m database.migrate` first.", file=sys.stderr)
                return 2
            role_id = row[0]

            cur.execute("SELECT id FROM public.app_users WHERE username = %s", (args.username,))
            existing = cur.fetchone()
            if existing and not args.reset:
                print(f"User {args.username!r} already exists (use --reset to overwrite).")
                return 0

            digest = hash_password(password)
            if existing:
                cur.execute(
                    """
                    UPDATE public.app_users
                       SET password_hash = %s, role_id = %s, full_name = %s,
                           is_active = true, updated_at = now()
                     WHERE id = %s
                    """,
                    (digest, role_id, args.full_name, existing[0]),
                )
                print(f"Reset password for {args.username!r} ({args.role}).")
            else:
                cur.execute(
                    """
                    INSERT INTO public.app_users
                        (username, full_name, password_hash, role_id)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (args.username, args.full_name, digest, role_id),
                )
                print(f"Created {args.username!r} ({args.role}).")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
