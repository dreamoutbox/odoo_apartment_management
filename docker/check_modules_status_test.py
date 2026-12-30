"""Unit tests for docker/check_modules_status.py without requiring a live PostgreSQL server."""

from unittest.mock import MagicMock, patch
import sys
import types
import unittest

# Provide a lightweight psycopg2 stub so tests run outside the Odoo container.
if "psycopg2" not in sys.modules:
    stub = types.ModuleType("psycopg2")
    stub.connect = MagicMock()
    sys.modules["psycopg2"] = stub

from check_modules_status import (  # noqa: E402
    ModuleCheckExitCode,
    find_missing_modules,
    parse_module_list,
)


def make_mock_connection(fetchone_values=None, fetchall_values=None):
    """Build a context-manager mock mimicking a psycopg2 connection and cursor.

    Args:
        fetchone_values: List of return values for successive cursor.fetchone() calls.
        fetchall_values: List of return values for successive cursor.fetchall() calls.

    Returns:
        MagicMock usable with `with psycopg2.connect(...) as conn:`.
    """
    cursor = MagicMock()
    cursor.__enter__.return_value = cursor
    if fetchone_values is not None:
        cursor.fetchone.side_effect = fetchone_values
    if fetchall_values is not None:
        cursor.fetchall.side_effect = fetchall_values

    conn = MagicMock()
    conn.__enter__.return_value = conn
    conn.cursor.return_value = cursor
    return conn


class TestCheckModulesStatus(unittest.TestCase):
    """Verify module parsing and database state detection exit codes."""

    def setUp(self):
        self.conn_params = {
            "host": "db",
            "port": 5432,
            "user": "odoo",
            "password": "secret",
        }

    def test_parse_module_list_trims_and_deduplicates(self):
        result = parse_module_list(" apartment_management , payment_stripe, , apartment_management ")
        self.assertEqual(result, ["apartment_management", "payment_stripe"])

    @patch("check_modules_status.psycopg2.connect")
    def test_returns_db_missing_when_database_not_found(self, mock_connect):
        mock_connect.return_value = make_mock_connection(fetchone_values=[None])

        code, missing = find_missing_modules(
            self.conn_params,
            "apartment_prod",
            ["apartment_management", "payment_stripe"],
        )

        self.assertEqual(code, ModuleCheckExitCode.DB_MISSING)
        self.assertEqual(missing, ["apartment_management", "payment_stripe"])

    @patch("check_modules_status.psycopg2.connect")
    def test_returns_db_missing_when_ir_module_table_absent(self, mock_connect):
        mock_connect.side_effect = [
            make_mock_connection(fetchone_values=[(1,)]),
            make_mock_connection(fetchone_values=[(None,)]),
        ]

        code, missing = find_missing_modules(
            self.conn_params,
            "apartment_prod",
            ["apartment_management"],
        )

        self.assertEqual(code, ModuleCheckExitCode.DB_MISSING)
        self.assertEqual(missing, ["apartment_management"])

    @patch("check_modules_status.psycopg2.connect")
    def test_returns_modules_missing_with_only_uninstalled_modules(self, mock_connect):
        mock_connect.side_effect = [
            make_mock_connection(fetchone_values=[(1,)]),
            make_mock_connection(
                fetchone_values=[("ir_module_module",)],
                fetchall_values=[[("payment_stripe",)]],
            ),
        ]

        code, missing = find_missing_modules(
            self.conn_params,
            "apartment_prod",
            ["apartment_management", "payment_stripe"],
        )

        self.assertEqual(code, ModuleCheckExitCode.MODULES_MISSING)
        self.assertEqual(missing, ["apartment_management"])

    @patch("check_modules_status.psycopg2.connect")
    def test_returns_installed_when_all_modules_active(self, mock_connect):
        mock_connect.side_effect = [
            make_mock_connection(fetchone_values=[(1,)]),
            make_mock_connection(
                fetchone_values=[("ir_module_module",)],
                fetchall_values=[[("apartment_management",), ("payment_stripe",)]],
            ),
        ]

        code, missing = find_missing_modules(
            self.conn_params,
            "apartment_prod",
            ["apartment_management", "payment_stripe"],
        )

        self.assertEqual(code, ModuleCheckExitCode.INSTALLED)
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
