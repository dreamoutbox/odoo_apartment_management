#!/usr/bin/env python3
"""Checks whether the target Odoo database exists and requested modules are installed.

Prints a comma-separated list of modules that need to be installed to stdout and
exits with a ModuleCheckExitCode status:
  0  - database exists and all requested modules are already installed
  10 - target database does not exist or has not been initialized yet
  11 - database exists, but one or more requested modules are not installed

Example usage:
  POSTGRES_HOST=db POSTGRES_USER=odoo POSTGRES_PASSWORD=secret \\
  ODOO_DB_NAME=apartment_prod ODOO_AUTO_INSTALL_MODULES=apartment_management,payment_stripe \\
  /usr/local/bin/check-odoo-modules.py
"""

from enum import IntEnum
import os
import sys

import psycopg2


class ModuleCheckExitCode(IntEnum):
    """Exit codes signaling whether Odoo module activation is needed."""

    INSTALLED = 0
    DB_MISSING = 10
    MODULES_MISSING = 11


def parse_module_list(raw_modules: str) -> list[str]:
    """Parse a comma-separated module string into an ordered deduplicated list.

    Args:
        raw_modules: Comma-separated Odoo module technical names.

    Returns:
        Deduplicated list of non-empty module names in original order.

    Example:
        parse_module_list("apartment_management, payment_stripe")
        # -> ["apartment_management", "payment_stripe"]
    """
    seen: set[str] = set()
    modules: list[str] = []
    for item in raw_modules.split(","):
        name = item.strip()
        if name and name not in seen:
            seen.add(name)
            modules.append(name)
    return modules


def database_exists(conn_params: dict[str, str | int], db_name: str) -> bool:
    """Check whether a PostgreSQL database exists.

    Args:
        conn_params: Base psycopg2 connection keyword arguments (host, port, user, password).
        db_name: Target PostgreSQL database name to look up.

    Returns:
        True if the database exists in pg_database, otherwise False.

    Example:
        database_exists({"host": "db", "port": 5432, "user": "odoo", "password": "pw"}, "apartment_prod")
    """
    with psycopg2.connect(dbname="postgres", **conn_params) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            return cursor.fetchone() is not None


def find_missing_modules(
    conn_params: dict[str, str | int],
    db_name: str,
    requested_modules: list[str],
) -> tuple[ModuleCheckExitCode, list[str]]:
    """Inspect ir_module_module in db_name and return modules not yet installed.

    Args:
        conn_params: Base psycopg2 connection keyword arguments.
        db_name: Target Odoo database name.
        requested_modules: Module technical names required to be in state 'installed'.

    Returns:
        Tuple of (exit_code, missing_modules).

    Example:
        find_missing_modules(conn_params, "apartment_prod", ["apartment_management"])
    """
    if not database_exists(conn_params, db_name):
        return ModuleCheckExitCode.DB_MISSING, requested_modules

    with psycopg2.connect(dbname=db_name, **conn_params) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT to_regclass('public.ir_module_module')")
            table_row = cursor.fetchone()
            if not table_row or table_row[0] is None:
                return ModuleCheckExitCode.DB_MISSING, requested_modules

            cursor.execute(
                "SELECT name FROM ir_module_module WHERE name = ANY(%s) AND state = 'installed'",
                (requested_modules,),
            )
            installed = {row[0] for row in cursor.fetchall()}

    missing = [name for name in requested_modules if name not in installed]
    if not missing:
        return ModuleCheckExitCode.INSTALLED, []

    return ModuleCheckExitCode.MODULES_MISSING, missing


def main() -> int:
    """Read environment configuration, check module state, and print missing modules."""
    db_name = os.environ.get("ODOO_DB_NAME", "").strip()
    requested_modules = parse_module_list(
        os.environ.get("ODOO_AUTO_INSTALL_MODULES", "apartment_management,payment_stripe")
    )

    if not db_name or not requested_modules:
        return int(ModuleCheckExitCode.INSTALLED)

    conn_params: dict[str, str | int] = {
        "host": os.environ.get("POSTGRES_HOST", "db"),
        "port": int(os.environ.get("POSTGRES_PORT", "5432")),
        "user": os.environ.get("POSTGRES_USER", "odoo"),
        "password": os.environ.get("POSTGRES_PASSWORD", ""),
    }

    exit_code, missing = find_missing_modules(conn_params, db_name, requested_modules)
    if missing:
        print(",".join(missing))

    return int(exit_code)


if __name__ == "__main__":
    sys.exit(main())
