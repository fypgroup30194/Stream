import os
import tempfile
import unittest
from pathlib import Path

from database import get_conn, init_and_migrate


class DatabaseMigrationTests(unittest.TestCase):
    def test_initializes_and_keeps_existing_account_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "streaming.db"
            with get_conn(db) as conn:
                conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL)")
                conn.execute("INSERT INTO users(id,email,password_hash) VALUES(1,'person@example.com','existing-hash')")
            init_and_migrate(db)
            with get_conn(db) as conn:
                user = conn.execute("SELECT email,password_hash,role FROM users WHERE id=1").fetchone()
                self.assertEqual(user["email"], "person@example.com")
                self.assertEqual(user["password_hash"], "existing-hash")
                self.assertEqual(user["role"], "user")
                self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_repeated_migration_is_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "streaming.db"
            init_and_migrate(db)
            init_and_migrate(db)
            with get_conn(db) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
