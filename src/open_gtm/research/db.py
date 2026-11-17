"""SQLite storage for the research corpus. Private: lives under OPEN_GTM_HOME."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

from ..util import home

DB_VERSION = "1"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS discoveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    original_url TEXT NOT NULL, canonical_url TEXT, category TEXT NOT NULL,
    source TEXT NOT NULL, query TEXT, discovered_at TEXT NOT NULL, outcome TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_url TEXT NOT NULL UNIQUE, original_url TEXT NOT NULL, category TEXT NOT NULL,
    source TEXT NOT NULL, query TEXT, discovered_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
    detail TEXT, document_id TEXT, updated_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS queue_status ON queue(status);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, queue_id INTEGER NOT NULL, canonical_url TEXT NOT NULL,
    original_url TEXT NOT NULL, final_url TEXT NOT NULL, redirects TEXT NOT NULL,
    category TEXT NOT NULL, title TEXT, fetched_at TEXT NOT NULL, http_status INTEGER,
    content_type TEXT, word_count INTEGER NOT NULL, content_hash TEXT NOT NULL,
    minhash TEXT NOT NULL, duplicate_cluster TEXT NOT NULL, near_duplicate_of TEXT,
    injection_flags TEXT NOT NULL, text TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS documents_hash ON documents(content_hash);
CREATE TABLE IF NOT EXISTS records (
    document_id TEXT PRIMARY KEY, source_type TEXT NOT NULL, summary TEXT NOT NULL,
    applicability TEXT NOT NULL, limitations TEXT NOT NULL, business_types TEXT NOT NULL,
    topics TEXT NOT NULL, claims TEXT NOT NULL, playbook TEXT, tool TEXT, post TEXT,
    extracted_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL,
    review_type TEXT NOT NULL, reviewer TEXT NOT NULL, review_version TEXT,
    scores TEXT NOT NULL, decision TEXT NOT NULL, reason TEXT, reviewed_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS reviews_doc ON reviews(document_id);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, command TEXT NOT NULL, started_at TEXT NOT NULL,
    finished_at TEXT, status TEXT NOT NULL, stop_reason TEXT,
    requests INTEGER NOT NULL DEFAULT 0, sources INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL,
    ref TEXT, detail TEXT);
"""


def default_db_path() -> Path:
    return home() / "research" / "corpus.db"


def connect(path: Optional[Path] = None) -> sqlite3.Connection:
    path = Path(path) if path else default_db_path()
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    conn.execute("INSERT OR IGNORE INTO meta(key, value) VALUES ('db_version', ?)", (DB_VERSION,))
    conn.commit()
    return conn
