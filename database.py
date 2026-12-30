import logging
import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger("aetherstream.db")

DB_PATH = Path(os.getenv("AETHER_DB_PATH", "data/streaming.db"))
BACKUP_DIR = DB_PATH.parent / "backups"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    avatar_url TEXT DEFAULT 'assets/fallback_poster.svg',
    is_kids INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS titles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content_type TEXT NOT NULL CHECK (content_type IN ('movie', 'series')),
    synopsis TEXT NOT NULL,
    poster_url TEXT,
    poster_valid INTEGER NOT NULL DEFAULT 0,
    backdrop_url TEXT,
    backdrop_valid INTEGER NOT NULL DEFAULT 0,
    release_year INTEGER,
    genres TEXT NOT NULL DEFAULT '',
    rating TEXT DEFAULT 'TV-MA',
    cast_members TEXT DEFAULT '',
    director TEXT DEFAULT '',
    language TEXT DEFAULT 'en',
    runtime_min INTEGER DEFAULT 105,
    trailer_url TEXT DEFAULT '',
    stream_url TEXT DEFAULT '',
    is_featured INTEGER NOT NULL DEFAULT 0,
    is_original INTEGER NOT NULL DEFAULT 0,
    is_award_winner INTEGER NOT NULL DEFAULT 0,
    is_trending INTEGER NOT NULL DEFAULT 0,
    availability TEXT NOT NULL DEFAULT 'available',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS seasons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title_id INTEGER NOT NULL REFERENCES titles(id) ON DELETE CASCADE,
    season_number INTEGER NOT NULL,
    name TEXT NOT NULL,
    UNIQUE(title_id, season_number)
);

CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    episode_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    synopsis TEXT DEFAULT '',
    runtime_min INTEGER DEFAULT 48,
    stream_url TEXT DEFAULT '',
    UNIQUE(season_id, episode_number)
);

CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title_id INTEGER NOT NULL REFERENCES titles(id) ON DELETE CASCADE,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(profile_id, title_id)
);

CREATE TABLE IF NOT EXISTS viewing_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title_id INTEGER NOT NULL REFERENCES titles(id) ON DELETE CASCADE,
    episode_id INTEGER REFERENCES episodes(id) ON DELETE SET NULL,
    progress_pct REAL NOT NULL DEFAULT 0.0,
    completed INTEGER NOT NULL DEFAULT 0,
    watched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(profile_id, title_id, episode_id)
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    active_profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS preferences (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    theme TEXT NOT NULL DEFAULT 'aurora-dark',
    language TEXT NOT NULL DEFAULT 'en'
);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

"""

def backup_database(db_path: Path = DB_PATH) -> Path | None:
    """Create a timestamped backup before the first schema migration only."""
    if not db_path.exists() or db_path.stat().st_size == 0:
        return None
    try:
        check = sqlite3.connect(db_path)
        applied = check.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
        ).fetchone()
        if applied:
            versions = check.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
            if versions:
                check.close()
                return None
        check.close()
    except sqlite3.DatabaseError:
        # An unreadable database must not be overwritten by a migration.
        raise
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    dest = backup_dir / f"{db_path.stem}_{stamp}.db"
    shutil.copy2(db_path, dest)
    logger.info("Created pre-migration database backup: %s", dest)
    return dest

@contextmanager
def get_conn(db_path: Path = DB_PATH):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    return column in cols

def init_and_migrate(db_path: Path = DB_PATH) -> None:
    backup_database(db_path)
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        # Preserve legacy tables if migrating from an older schema
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "history" in tables and "profiles" in tables:
            legacy_cols = {r["name"] for r in conn.execute("PRAGMA table_info(history)").fetchall()}
            first_profile = conn.execute("SELECT id FROM profiles ORDER BY id LIMIT 1").fetchone()
            if first_profile and "title_id" in legacy_cols:
                progress_expr = "COALESCE(progress, 0)" if "progress" in legacy_cols else "0"
                completed_expr = "COALESCE(completed, 0)" if "completed" in legacy_cols else "0"
                conn.execute(
                    f"""INSERT OR IGNORE INTO viewing_history (profile_id, title_id, progress_pct, completed)
                        SELECT ?, title_id, {progress_expr}, {completed_expr} FROM history
                        WHERE title_id IN (SELECT id FROM titles)""",
                    (first_profile["id"],),
                )
        # Add columns introduced after the earliest app version without dropping user data.
        for table, columns in {
            "users": {"role": "TEXT NOT NULL DEFAULT 'user'", "created_at": "TEXT"},
            "profiles": {"avatar_url": "TEXT DEFAULT 'assets/fallback_poster.svg'", "is_kids": "INTEGER NOT NULL DEFAULT 0", "created_at": "TEXT"},
        }.items():
            for column, declaration in columns.items():
                if not _column_exists(conn, table, column):
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")
        title_columns = {
            "poster_valid": "INTEGER NOT NULL DEFAULT 0",
            "backdrop_valid": "INTEGER NOT NULL DEFAULT 0",
            "release_year": "INTEGER",
            "genres": "TEXT NOT NULL DEFAULT ''",
            "rating": "TEXT DEFAULT 'TV-MA'",
            "cast_members": "TEXT DEFAULT ''",
            "director": "TEXT DEFAULT ''",
            "language": "TEXT DEFAULT 'en'",
            "runtime_min": "INTEGER DEFAULT 105",
            "trailer_url": "TEXT DEFAULT ''",
            "stream_url": "TEXT DEFAULT ''",
            "is_featured": "INTEGER NOT NULL DEFAULT 0",
            "is_original": "INTEGER NOT NULL DEFAULT 0",
            "is_award_winner": "INTEGER NOT NULL DEFAULT 0",
            "is_trending": "INTEGER NOT NULL DEFAULT 0",
            "availability": "TEXT NOT NULL DEFAULT 'available'",
        }
        for column, declaration in title_columns.items():
            if not _column_exists(conn, "titles", column):
                conn.execute(f"ALTER TABLE titles ADD COLUMN {column} {declaration}")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_titles_type_year ON titles(content_type, release_year DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_titles_flags ON titles(is_featured, is_original, is_award_winner, is_trending)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_watchlist_profile ON watchlist(profile_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_history_profile ON viewing_history(profile_id, watched_at DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_exp ON sessions(user_id, expires_at)")
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)",
            ("001_initial_hbo_inspired_schema",),
        )
        conn.commit()
