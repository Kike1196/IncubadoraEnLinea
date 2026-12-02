"""Render and Neon URL behavior and separate application/migration commands."""
import unittest
import os
import sys
from unittest.mock import patch
from app.database_url import normalized_database_url
from production_start import database_url
import production_start


class ProductionConfigTest(unittest.TestCase):
    def test_neon_uses_ssl_without_rds_certificate(self):
        parsed = normalized_database_url("postgresql://app:secret@ep-example.neon.tech/app")
        self.assertEqual(parsed.query["sslmode"], "require")
        self.assertNotIn("sslrootcert", parsed.query)

    def test_render_database_url_is_preserved(self):
        value = "postgresql://app:secret@db.example/app?sslmode=require"
        self.assertEqual(database_url({"DATABASE_URL": value}), value)

    def test_missing_database_url_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "DATABASE_URL"):
            database_url({})

    def test_non_postgresql_database_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "PostgreSQL"):
            normalized_database_url("sqlite:///not-for-production.db")

    def test_application_start_does_not_run_migrations(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://app:secret@db.example/app", "PORT": "10000"}), \
                patch.object(sys, "argv", ["production_start.py"]), \
                patch.object(production_start.os, "execvp") as execvp, \
                patch.object(production_start.subprocess, "call") as call:
            production_start.main()
        execvp.assert_called_once()
        self.assertEqual(execvp.call_args.args[1][-1], "10000")
        call.assert_not_called()

    def test_migrations_use_the_separate_command(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://app:secret@db.example/app"}), \
                patch.object(sys, "argv", ["production_start.py", "migrate"]), \
                patch.object(production_start.subprocess, "call", return_value=0) as call:
            self.assertEqual(production_start.main(), 0)
        call.assert_called_once()
