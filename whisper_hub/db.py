"""SQLite storage: devices, pairing codes, transcriptions and FTS5 search."""

from __future__ import annotations

import base64
import binascii
import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from collections.abc import Iterator
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'other',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'revoked')),
    key_hash TEXT UNIQUE,
    key_prefix TEXT,
    builtin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    activated_at TEXT,
    revoked_at TEXT,
    deleted_at TEXT,
    last_seen_at TEXT,
    last_ip TEXT,
    last_user_agent TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pairing_codes (
    code_hash TEXT PRIMARY KEY,
    device_id INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    claimed_at TEXT
);

CREATE TABLE IF NOT EXISTS transcriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id INTEGER REFERENCES devices(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    text TEXT NOT NULL,
    detected_language TEXT,
    language_probability REAL,
    task TEXT NOT NULL,
    audio_duration_s REAL,
    processing_ms INTEGER,
    model TEXT,
    endpoint TEXT,
    client_user_agent TEXT
);

CREATE INDEX IF NOT EXISTS idx_transcriptions_created
    ON transcriptions(created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_transcriptions_device_created
    ON transcriptions(device_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_devices_key_hash ON devices(key_hash);
CREATE INDEX IF NOT EXISTS idx_pairing_device ON pairing_codes(device_id);

CREATE VIRTUAL TABLE IF NOT EXISTS transcriptions_fts USING fts5(
    text,
    content='transcriptions',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS transcriptions_ai AFTER INSERT ON transcriptions BEGIN
    INSERT INTO transcriptions_fts(rowid, text) VALUES (new.id, new.text);
END;

CREATE TRIGGER IF NOT EXISTS transcriptions_ad AFTER DELETE ON transcriptions BEGIN
    INSERT INTO transcriptions_fts(transcriptions_fts, rowid, text)
    VALUES ('delete', old.id, old.text);
END;

CREATE TRIGGER IF NOT EXISTS transcriptions_au AFTER UPDATE OF text ON transcriptions BEGIN
    INSERT INTO transcriptions_fts(transcriptions_fts, rowid, text)
    VALUES ('delete', old.id, old.text);
    INSERT INTO transcriptions_fts(rowid, text) VALUES (new.id, new.text);
END;
"""

# Schema versions, applied in order on every start and recorded in ``PRAGMA user_version``.
# ``CREATE TABLE IF NOT EXISTS`` above only covers the original tables: without these,
# a new column would silently be missing on existing installs.
SCHEMA_VERSION = 5


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _add_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    if column not in _columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _migration_2(conn: sqlite3.Connection) -> None:
    # Per-device vocabulary: words and names Whisper should spell correctly.
    _add_column(conn, "devices", "vocabulary", "TEXT")


def _migration_3(conn: sqlite3.Connection) -> None:
    # The transcript as Whisper produced it, plus what the optional cleanup pass did.
    _add_column(conn, "transcriptions", "raw_text", "TEXT")
    _add_column(conn, "transcriptions", "cleanup_status", "TEXT")
    _add_column(conn, "transcriptions", "cleanup_model", "TEXT")
    _add_column(conn, "transcriptions", "cleanup_ms", "INTEGER")


def _migration_4(conn: sqlite3.Connection) -> None:
    # Notes: an optional title, a star, an edit marker and free-form tags.
    _add_column(conn, "transcriptions", "title", "TEXT")
    _add_column(conn, "transcriptions", "starred", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "transcriptions", "edited_at", "TEXT")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE
        );
        CREATE TABLE IF NOT EXISTS transcription_tags (
            transcription_id INTEGER NOT NULL REFERENCES transcriptions(id) ON DELETE CASCADE,
            tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
            PRIMARY KEY (transcription_id, tag_id)
        );
        CREATE INDEX IF NOT EXISTS idx_transcription_tags_tag
            ON transcription_tags(tag_id, transcription_id);
        CREATE INDEX IF NOT EXISTS idx_transcriptions_starred
            ON transcriptions(created_at DESC, id DESC) WHERE starred = 1;

        -- Background transcription jobs. The audio itself is held in memory only; a
        -- row records progress and, once finished, the timed segments for subtitles.
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            device_id INTEGER REFERENCES devices(id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'done', 'failed', 'cancelled')),
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT,
            filename TEXT,
            size_bytes INTEGER,
            duration_s REAL,
            progress_s REAL,
            error TEXT,
            transcription_id INTEGER REFERENCES transcriptions(id) ON DELETE SET NULL,
            text TEXT,
            result_json TEXT,
            params_json TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_jobs_device_created ON jobs(device_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);

        -- Where finished transcripts are forwarded (webhook, ntfy, markdown folder).
        CREATE TABLE IF NOT EXISTS destinations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            kind TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            config_json TEXT NOT NULL DEFAULT '{}',
            device_ids_json TEXT,
            created_at TEXT NOT NULL,
            last_attempt_at TEXT,
            last_success_at TEXT,
            last_status TEXT,
            last_error TEXT
        );
        """
    )


def _migration_5(conn: sqlite3.Connection) -> None:
    # The shared dictionary: words and the ways they are misheard (a JSON list).
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS dictionary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT NOT NULL,
            sounds_like_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL
        )
        """
    )


MIGRATIONS = ((2, _migration_2), (3, _migration_3), (4, _migration_4), (5, _migration_5))

TAG_SEPARATOR = "\x1f"

DEVICE_QUERY = """
SELECT d.*,
       (SELECT COUNT(*) FROM transcriptions t WHERE t.device_id = d.id) AS transcription_count,
       (SELECT t.created_at FROM transcriptions t
         WHERE t.device_id = d.id ORDER BY t.created_at DESC, t.id DESC LIMIT 1) AS last_transcription_at,
       (SELECT t.text FROM transcriptions t
         WHERE t.device_id = d.id ORDER BY t.created_at DESC, t.id DESC LIMIT 1) AS last_text,
       (SELECT t.detected_language FROM transcriptions t
         WHERE t.device_id = d.id ORDER BY t.created_at DESC, t.id DESC LIMIT 1) AS last_language,
       (SELECT t.task FROM transcriptions t
         WHERE t.device_id = d.id ORDER BY t.created_at DESC, t.id DESC LIMIT 1) AS last_task,
       (SELECT COALESCE(SUM(t.audio_duration_s), 0) FROM transcriptions t
         WHERE t.device_id = d.id) AS audio_seconds
FROM devices d
"""

TRANSCRIPTION_QUERY = """
SELECT t.id, t.device_id, t.created_at, t.text, t.raw_text, t.detected_language,
       t.language_probability, t.task, t.audio_duration_s, t.processing_ms,
       t.model, t.endpoint, t.client_user_agent,
       t.cleanup_status, t.cleanup_model, t.cleanup_ms,
       t.title, t.starred, t.edited_at,
       (SELECT group_concat(g.name, char(31)) FROM transcription_tags tt
          JOIN tags g ON g.id = tt.tag_id WHERE tt.transcription_id = t.id) AS tags_joined,
       d.name AS device_name, d.kind AS device_kind, d.deleted_at AS device_deleted_at
FROM transcriptions t
LEFT JOIN devices d ON d.id = t.device_id
"""

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def fts_query(raw: str) -> str | None:
    """Turn arbitrary user input into a safe FTS5 prefix query.

    Every token is quoted (so FTS syntax characters cannot be injected) and
    turned into a prefix term: ``"meet"* "notes"*``.
    """
    tokens: list[str] = []
    for match in _WORD_RE.finditer(raw or ""):
        token = match.group(0)[:64]
        if token:
            tokens.append(token)
        if len(tokens) >= 12:
            break
    if not tokens:
        return None
    return " ".join(f'"{token}"*' for token in tokens)


def _percentile(values: list[int], fraction: float) -> int | None:
    """Nearest-rank percentile of an unsorted list, or None when there is no data."""
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return ordered[index]


def encode_cursor(created_at: str, row_id: int) -> str:
    raw = f"{created_at}|{row_id}".encode()
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str | None) -> tuple[str, int] | None:
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        created_at, _, row_id = raw.rpartition("|")
        return created_at, int(row_id)
    except (ValueError, UnicodeDecodeError, binascii.Error):
        raise ValueError("invalid cursor") from None


class _Connection(sqlite3.Connection):
    """``with conn:`` commits/rolls back *and* closes, so write helpers do not leak handles."""

    def __exit__(self, exc_type, exc, tb):  # type: ignore[override]
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


class Database:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._write_lock = threading.RLock()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30, factory=_Connection)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
        # Deleted transcripts are overwritten on disk instead of lingering in free pages.
        conn.execute("PRAGMA secure_delete = ON")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)
            version = int(conn.execute("PRAGMA user_version").fetchone()[0])
            for target, migrate in MIGRATIONS:
                if version < target:
                    migrate(conn)
                    version = target
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            # WAL lets history reads and new transcriptions proceed concurrently instead of a
            # long write (delete-all, export) stalling every request. Persists in the file.
            conn.execute("PRAGMA journal_mode = WAL")
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    # ------------------------------------------------------------------ devices

    @staticmethod
    def _device(row: sqlite3.Row) -> dict[str, Any]:
        deleted = row["deleted_at"] is not None
        item = dict(row)
        item["deleted"] = deleted
        item["display_name"] = "Deleted device" if deleted else row["name"]
        item["has_key"] = row["key_hash"] is not None
        item["vocabulary"] = row["vocabulary"] or ""
        item.pop("key_hash", None)
        return item

    def get_device(self, device_id: int) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(DEVICE_QUERY + " WHERE d.id = ?", (device_id,)).fetchone()
        finally:
            conn.close()
        return self._device(row) if row else None

    def get_device_by_key_hash(self, key_hash: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            # Runs on every API request: plain row only, no history aggregates.
            row = conn.execute(
                "SELECT d.* FROM devices d"
                " WHERE d.key_hash = ? AND d.status = 'active' AND d.deleted_at IS NULL",
                (key_hash,),
            ).fetchone()
        finally:
            conn.close()
        return self._device(row) if row else None

    def list_devices(self) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(DEVICE_QUERY + " ORDER BY d.builtin ASC, d.id ASC").fetchall()
        finally:
            conn.close()
        return [self._device(row) for row in rows]

    def create_device(self, name: str, kind: str = "other", *, builtin: bool = False) -> dict[str, Any]:
        now = utc_now_iso()
        with self._write_lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO devices (name, kind, status, builtin, created_at) VALUES (?, ?, 'pending', ?, ?)",
                (name, kind, 1 if builtin else 0, now),
            )
            device_id = int(cur.lastrowid)
        device = self.get_device(device_id)
        assert device is not None
        return device

    def get_builtin_device(self, kind: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                DEVICE_QUERY + " WHERE d.builtin = 1 AND d.kind = ? ORDER BY d.id LIMIT 1", (kind,)
            ).fetchone()
        finally:
            conn.close()
        return self._device(row) if row else None

    def rename_device(
        self,
        device_id: int,
        name: str | None = None,
        kind: str | None = None,
        vocabulary: str | None = None,
    ) -> dict[str, Any] | None:
        fields: list[str] = []
        values: list[Any] = []
        if name is not None:
            fields.append("name = ?")
            values.append(name)
        if kind is not None:
            fields.append("kind = ?")
            values.append(kind)
        if vocabulary is not None:
            fields.append("vocabulary = ?")
            values.append(vocabulary)
        if fields:
            values.append(device_id)
            with self._write_lock, self._connect() as conn:
                conn.execute(f"UPDATE devices SET {', '.join(fields)} WHERE id = ?", values)
        return self.get_device(device_id)

    def set_device_key(self, device_id: int, key_hash: str, key_prefix: str) -> None:
        now = utc_now_iso()
        with self._write_lock, self._connect() as conn:
            conn.execute(
                "UPDATE devices SET key_hash = ?, key_prefix = ?, status = 'active', "
                "activated_at = COALESCE(activated_at, ?), revoked_at = NULL WHERE id = ?",
                (key_hash, key_prefix, now, device_id),
            )

    def activate_without_key(self, device_id: int) -> None:
        with self._write_lock, self._connect() as conn:
            conn.execute(
                "UPDATE devices SET status = 'active', activated_at = COALESCE(activated_at, ?) WHERE id = ?",
                (utc_now_iso(), device_id),
            )

    def delete_pairing_codes(self, device_id: int) -> None:
        with self._write_lock, self._connect() as conn:
            conn.execute("DELETE FROM pairing_codes WHERE device_id = ?", (device_id,))

    def revoke_device(self, device_id: int) -> None:
        with self._write_lock, self._connect() as conn:
            conn.execute(
                "UPDATE devices SET status = 'revoked', revoked_at = ?, key_hash = NULL, key_prefix = NULL "
                "WHERE id = ?",
                (utc_now_iso(), device_id),
            )
            # An outstanding QR/link must not be able to re-activate a revoked device.
            conn.execute(
                "DELETE FROM pairing_codes WHERE device_id = ? AND claimed_at IS NULL", (device_id,)
            )

    def touch_device(self, device_id: int, ip: str | None, user_agent: str | None) -> None:
        with self._write_lock, self._connect() as conn:
            conn.execute(
                "UPDATE devices SET last_seen_at = ?, last_ip = ?, last_user_agent = ? WHERE id = ?",
                (utc_now_iso(), (ip or "")[:100] or None, (user_agent or "")[:300] or None, device_id),
            )

    def delete_device(self, device_id: int, *, delete_history: bool) -> bool:
        with self._write_lock, self._connect() as conn:
            if delete_history:
                conn.execute("DELETE FROM transcriptions WHERE device_id = ?", (device_id,))
                cur = conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))
                return cur.rowcount > 0
            cur = conn.execute(
                "UPDATE devices SET deleted_at = ?, status = 'revoked', key_hash = NULL, key_prefix = NULL "
                "WHERE id = ? AND deleted_at IS NULL",
                (utc_now_iso(), device_id),
            )
            conn.execute("DELETE FROM pairing_codes WHERE device_id = ?", (device_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------ pairing

    def create_pairing_code(self, device_id: int, code_hash: str, expires_at: str) -> None:
        now = utc_now_iso()
        with self._write_lock, self._connect() as conn:
            conn.execute(
                "DELETE FROM pairing_codes WHERE device_id = ? AND claimed_at IS NULL", (device_id,)
            )
            conn.execute(
                "INSERT INTO pairing_codes (code_hash, device_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (code_hash, device_id, now, expires_at),
            )

    def get_pairing(self, code_hash: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT p.*, d.name AS device_name, d.kind AS device_kind, d.status AS device_status, "
                "d.deleted_at AS device_deleted_at "
                "FROM pairing_codes p JOIN devices d ON d.id = p.device_id WHERE p.code_hash = ?",
                (code_hash,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return None
        item = dict(row)
        item["expired"] = row["expires_at"] <= utc_now_iso()
        item["claimed"] = row["claimed_at"] is not None
        item["display_name"] = "Deleted device" if row["device_deleted_at"] else row["device_name"]
        return item

    def latest_pairing(self, device_id: int) -> dict[str, Any] | None:
        """State of a device's most recent pairing code, without the code itself."""
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT created_at, expires_at, claimed_at FROM pairing_codes "
                "WHERE device_id = ? ORDER BY created_at DESC LIMIT 1",
                (device_id,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return None
        return {
            "created_at": row["created_at"],
            "expires_at": row["expires_at"],
            "claimed": row["claimed_at"] is not None,
            "expired": row["expires_at"] <= utc_now_iso(),
        }

    def claim_pairing(self, code_hash: str, key_hash: str, key_prefix: str) -> dict[str, Any] | None:
        """Atomically consume a pairing code and install a fresh device key."""
        now = utc_now_iso()
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT p.device_id, p.claimed_at, p.expires_at, d.deleted_at "
                    "FROM pairing_codes p JOIN devices d ON d.id = p.device_id WHERE p.code_hash = ?",
                    (code_hash,),
                ).fetchone()
                if (
                    row is None
                    or row["claimed_at"] is not None
                    or row["expires_at"] <= now
                    or row["deleted_at"] is not None
                ):
                    conn.rollback()
                    return None
                conn.execute("UPDATE pairing_codes SET claimed_at = ? WHERE code_hash = ?", (now, code_hash))
                conn.execute(
                    "UPDATE devices SET key_hash = ?, key_prefix = ?, status = 'active', "
                    "activated_at = COALESCE(activated_at, ?), revoked_at = NULL WHERE id = ?",
                    (key_hash, key_prefix, now, row["device_id"]),
                )
                conn.commit()
                device_id = int(row["device_id"])
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.close()
        return self.get_device(device_id)

    # ------------------------------------------------------------- transcriptions

    @staticmethod
    def _transcription(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["device_name"] = "Deleted device" if row["device_deleted_at"] else row["device_name"]
        item["device_deleted"] = row["device_deleted_at"] is not None
        item.pop("device_deleted_at", None)
        joined = item.pop("tags_joined", None)
        item["tags"] = sorted(joined.split(TAG_SEPARATOR), key=str.lower) if joined else []
        item["starred"] = bool(item.get("starred"))
        return item

    def insert_transcription(
        self,
        *,
        device_id: int,
        text: str,
        detected_language: str | None,
        language_probability: float | None,
        task: str,
        audio_duration_s: float | None,
        processing_ms: int | None,
        model: str | None,
        endpoint: str | None,
        client_user_agent: str | None,
        raw_text: str | None = None,
        cleanup_status: str | None = None,
        cleanup_model: str | None = None,
        cleanup_ms: int | None = None,
    ) -> dict[str, Any] | None:
        created_at = utc_now_iso()
        try:
            with self._write_lock, self._connect() as conn:
                cur = conn.execute(
                    "INSERT INTO transcriptions (device_id, created_at, text, raw_text, detected_language, "
                    "language_probability, task, audio_duration_s, processing_ms, model, endpoint, "
                    "client_user_agent, cleanup_status, cleanup_model, cleanup_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        device_id,
                        created_at,
                        text,
                        raw_text,
                        detected_language,
                        language_probability,
                        task,
                        audio_duration_s,
                        processing_ms,
                        model,
                        endpoint,
                        (client_user_agent or "")[:500] or None,
                        cleanup_status,
                        cleanup_model,
                        cleanup_ms,
                    ),
                )
                row_id = int(cur.lastrowid)
        except sqlite3.IntegrityError:
            # The device was hard-deleted while this request was transcribing: the caller
            # still gets its text, the history simply does not keep it.
            return None
        return self.get_transcription(row_id)

    def get_transcription(self, row_id: int) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(TRANSCRIPTION_QUERY + " WHERE t.id = ?", (row_id,)).fetchone()
        finally:
            conn.close()
        return self._transcription(row) if row else None

    def list_transcriptions(
        self,
        *,
        device_id: int | None = None,
        q: str | None = None,
        before: tuple[str, int] | None = None,
        limit: int = 50,
        starred: bool = False,
        tag: str | None = None,
    ) -> tuple[list[dict[str, Any]], bool]:
        filters = self._filters(device_id=device_id, q=q, starred=starred, tag=tag)
        if filters is None:
            return [], False
        clauses, params = filters
        if before is not None:
            clauses.append("(t.created_at, t.id) < (?, ?)")
            params.extend([before[0], before[1]])
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(limit + 1)
        conn = self._connect()
        try:
            rows = conn.execute(
                TRANSCRIPTION_QUERY + where + " ORDER BY t.created_at DESC, t.id DESC LIMIT ?", params
            ).fetchall()
        finally:
            conn.close()
        has_more = len(rows) > limit
        return [self._transcription(row) for row in rows[:limit]], has_more

    @staticmethod
    def _filters(
        *,
        device_id: int | None = None,
        q: str | None = None,
        starred: bool = False,
        tag: str | None = None,
    ) -> tuple[list[str], list[Any]] | None:
        """WHERE clauses for the history filters, or None when nothing can match."""
        clauses: list[str] = []
        params: list[Any] = []
        if device_id is not None:
            clauses.append("t.device_id = ?")
            params.append(device_id)
        if starred:
            clauses.append("t.starred = 1")
        if tag:
            clauses.append(
                "t.id IN (SELECT tt.transcription_id FROM transcription_tags tt"
                " JOIN tags g ON g.id = tt.tag_id WHERE g.name = ? COLLATE NOCASE)"
            )
            params.append(tag)
        query = fts_query(q or "")
        if query:
            clauses.append(
                "t.id IN (SELECT rowid FROM transcriptions_fts WHERE transcriptions_fts MATCH ?)"
            )
            params.append(query)
        elif (q or "").strip():
            # Punctuation/emoji-only search: nothing can match, not "everything matches".
            return None
        return clauses, params

    def update_transcription(
        self,
        row_id: int,
        *,
        text: str | None = None,
        title: str | None = None,
        starred: bool | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """Edit a note. The first text edit keeps the previous text as the original."""
        with self._write_lock, self._connect() as conn:
            row = conn.execute(
                "SELECT text, raw_text FROM transcriptions WHERE id = ?", (row_id,)
            ).fetchone()
            if row is None:
                return None
            fields: list[str] = []
            values: list[Any] = []
            if text is not None and text != row["text"]:
                fields += ["text = ?", "edited_at = ?"]
                values += [text, utc_now_iso()]
                if row["raw_text"] is None:
                    fields.append("raw_text = ?")
                    values.append(row["text"])
            if title is not None:
                fields.append("title = ?")
                values.append(title or None)
            if starred is not None:
                fields.append("starred = ?")
                values.append(1 if starred else 0)
            if fields:
                conn.execute(
                    f"UPDATE transcriptions SET {', '.join(fields)} WHERE id = ?", (*values, row_id)
                )
            if tags is not None:
                conn.execute("DELETE FROM transcription_tags WHERE transcription_id = ?", (row_id,))
                for name in tags:
                    conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
                    conn.execute(
                        "INSERT OR IGNORE INTO transcription_tags (transcription_id, tag_id) "
                        "SELECT ?, id FROM tags WHERE name = ? COLLATE NOCASE",
                        (row_id, name),
                    )
                conn.execute(
                    "DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM transcription_tags)"
                )
        return self.get_transcription(row_id)

    def list_tags(self) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT g.name, COUNT(tt.transcription_id) AS count FROM tags g "
                "JOIN transcription_tags tt ON tt.tag_id = g.id "
                "GROUP BY g.id ORDER BY count DESC, g.name COLLATE NOCASE"
            ).fetchall()
        finally:
            conn.close()
        return [{"name": row["name"], "count": row["count"]} for row in rows]

    def delete_transcription(self, row_id: int) -> bool:
        with self._write_lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM transcriptions WHERE id = ?", (row_id,))
            return cur.rowcount > 0

    def matching_ids(
        self,
        *,
        device_id: int | None = None,
        q: str | None = None,
        starred: bool = False,
        tag: str | None = None,
    ) -> list[int]:
        """Ids of every transcript the history filters match, newest first."""
        filters = self._filters(device_id=device_id, q=q, starred=starred, tag=tag)
        if filters is None:
            return []
        clauses, params = filters
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        conn = self._connect()
        try:
            rows = conn.execute(
                f"SELECT t.id FROM transcriptions t{where} ORDER BY t.created_at DESC, t.id DESC", params
            ).fetchall()
        finally:
            conn.close()
        return [int(row["id"]) for row in rows]

    def transcriptions_by_id(self, ids: list[int]) -> Iterator[list[dict[str, Any]]]:
        """The given transcripts in chronological order, in pages (ids grow with time)."""
        ordered = sorted(set(ids))
        for start in range(0, len(ordered), 500):
            chunk = ordered[start : start + 500]
            conn = self._connect()
            try:
                rows = conn.execute(
                    TRANSCRIPTION_QUERY
                    + f" WHERE t.id IN ({', '.join('?' * len(chunk))}) ORDER BY t.id ASC",
                    chunk,
                ).fetchall()
            finally:
                conn.close()
            yield [self._transcription(row) for row in rows]

    def delete_transcriptions(self, ids: list[int]) -> int:
        with self._write_lock, self._connect() as conn:
            before = conn.total_changes
            deleted = 0
            for start in range(0, len(ids), 500):
                chunk = ids[start : start + 500]
                deleted += conn.execute(
                    f"DELETE FROM transcriptions WHERE id IN ({', '.join('?' * len(chunk))})", chunk
                ).rowcount
            if conn.total_changes != before:
                # Merge FTS segments so deleted tokens leave the index blobs too.
                conn.execute("INSERT INTO transcriptions_fts(transcriptions_fts) VALUES('optimize')")
        return deleted

    def star_transcriptions(self, ids: list[int]) -> int:
        with self._write_lock, self._connect() as conn:
            return sum(
                conn.execute(
                    "UPDATE transcriptions SET starred = 1 "
                    f"WHERE id IN ({', '.join('?' * len(ids[start : start + 500]))})",
                    ids[start : start + 500],
                ).rowcount
                for start in range(0, len(ids), 500)
            )

    def stats(self) -> dict[str, Any]:
        local_now = datetime.now().astimezone()
        local_midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
        today = local_midnight.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        # Words are counted in SQL (whitespace runs are not collapsed, so the count is a
        # close estimate) to avoid pulling every transcript into memory.
        words = (
            "CASE WHEN TRIM(text) = '' THEN 0 ELSE "
            "LENGTH(TRIM(text)) - LENGTH(REPLACE(TRIM(text), ' ', '')) + 1 END"
        )
        # Notes saved without audio were typed, not spoken: they save no typing time.
        totals = (
            "SELECT COUNT(*) AS total, "
            "COALESCE(SUM(audio_duration_s), 0) AS audio_seconds, "
            f"COALESCE(SUM({words}), 0) AS words, "
            f"COALESCE(SUM(CASE WHEN audio_duration_s > 0 THEN {words} ELSE 0 END), 0) AS spoken_words "
            "FROM transcriptions"
        )
        conn = self._connect()
        try:
            overall = conn.execute(totals).fetchone()
            today_row = conn.execute(totals + " WHERE created_at >= ?", (today,)).fetchone()
            devices = conn.execute(
                "SELECT COUNT(*) AS total, "
                "SUM(CASE WHEN status = 'active' AND deleted_at IS NULL THEN 1 ELSE 0 END) AS active, "
                "SUM(CASE WHEN status = 'pending' AND deleted_at IS NULL THEN 1 ELSE 0 END) AS pending "
                "FROM devices"
            ).fetchone()
            last = conn.execute("SELECT MAX(created_at) FROM transcriptions").fetchone()[0]
            # Latency percentiles over the most recent clips only: a bounded scan that
            # stays cheap on a large history and still reflects the current model.
            latencies = [
                int(row[0])
                for row in conn.execute(
                    "SELECT processing_ms FROM transcriptions WHERE processing_ms IS NOT NULL "
                    "ORDER BY id DESC LIMIT 2000"
                )
            ]
        finally:
            conn.close()
        return {
            "transcriptions_total": overall["total"] or 0,
            "transcriptions_today": today_row["total"] or 0,
            "audio_seconds_total": round(float(overall["audio_seconds"] or 0), 1),
            "audio_seconds_today": round(float(today_row["audio_seconds"] or 0), 1),
            "words_total": int(overall["words"] or 0),
            "words_today": int(today_row["words"] or 0),
            "spoken_words_total": int(overall["spoken_words"] or 0),
            "spoken_words_today": int(today_row["spoken_words"] or 0),
            "latency_p50_ms": _percentile(latencies, 0.50),
            "latency_p95_ms": _percentile(latencies, 0.95),
            "latency_samples": len(latencies),
            "last_transcription_at": last,
            "devices_total": devices["total"] or 0,
            "devices_active": devices["active"] or 0,
            "devices_pending": devices["pending"] or 0,
        }

    def iter_transcriptions(
        self,
        page_size: int = 2000,
        *,
        device_id: int | None = None,
        q: str | None = None,
        starred: bool = False,
        tag: str | None = None,
    ) -> Iterator[list[dict[str, Any]]]:
        """Every (matching) transcript in chronological order, one keyset page at a time.

        A fresh connection per page: the export streams from a worker thread and must not
        hold a read transaction (or a connection) across yields.
        """
        filters = self._filters(device_id=device_id, q=q, starred=starred, tag=tag)
        if filters is None:
            return
        clauses, params = filters
        extra = "".join(f" AND {clause}" for clause in clauses)
        after: tuple[str, int] = ("", 0)
        while True:
            conn = self._connect()
            try:
                rows = conn.execute(
                    TRANSCRIPTION_QUERY
                    + " WHERE (t.created_at, t.id) > (?, ?)"
                    + extra
                    + " ORDER BY t.created_at ASC, t.id ASC LIMIT ?",
                    (after[0], after[1], *params, page_size),
                ).fetchall()
            finally:
                conn.close()
            if not rows:
                return
            after = (rows[-1]["created_at"], rows[-1]["id"])
            yield [self._transcription(row) for row in rows]

    def all_transcriptions(self) -> list[dict[str, Any]]:
        """Every transcript in chronological order (used by the data export)."""
        conn = self._connect()
        try:
            rows = conn.execute(
                TRANSCRIPTION_QUERY + " ORDER BY t.created_at ASC, t.id ASC"
            ).fetchall()
        finally:
            conn.close()
        return [self._transcription(row) for row in rows]

    def clear_transcriptions(self) -> int:
        with self._write_lock:
            with self._connect() as conn:
                cur = conn.execute("DELETE FROM transcriptions")
                count = cur.rowcount
                # Merge FTS segments so deleted tokens leave the index blobs too.
                conn.execute("INSERT INTO transcriptions_fts(transcriptions_fts) VALUES('optimize')")
            conn = self._connect()
            try:
                conn.execute("VACUUM")
            finally:
                conn.close()
        return count

    # ------------------------------------------------------------------ settings

    def get_settings(self) -> dict[str, str]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        finally:
            conn.close()
        return {row["key"]: row["value"] for row in rows}

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        finally:
            conn.close()
        return row["value"] if row else default

    def set_settings(self, values: dict[str, str]) -> None:
        if not values:
            return
        now = utc_now_iso()
        with self._write_lock, self._connect() as conn:
            conn.executemany(
                "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                [(key, value, now) for key, value in values.items()],
            )

    def set_setting(self, key: str, value: str) -> None:
        self.set_settings({key: value})

    def delete_setting(self, key: str) -> None:
        with self._write_lock, self._connect() as conn:
            conn.execute("DELETE FROM settings WHERE key = ?", (key,))

    # ------------------------------------------------------------------ dictionary

    @staticmethod
    def _dictionary_entry(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "word": row["word"],
            "sounds_like": json.loads(row["sounds_like_json"]),
            "created_at": row["created_at"],
        }

    def list_dictionary(self) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM dictionary ORDER BY word COLLATE NOCASE, id").fetchall()
        finally:
            conn.close()
        return [self._dictionary_entry(row) for row in rows]

    def create_dictionary_entry(self, word: str, sounds_like_json: str) -> dict[str, Any]:
        with self._write_lock, self._connect() as conn:
            row = conn.execute(
                "INSERT INTO dictionary (word, sounds_like_json, created_at) VALUES (?, ?, ?) RETURNING *",
                (word, sounds_like_json, utc_now_iso()),
            ).fetchone()
            return self._dictionary_entry(row)

    def update_dictionary_entry(
        self, entry_id: int, word: str, sounds_like_json: str
    ) -> dict[str, Any]:
        with self._write_lock, self._connect() as conn:
            row = conn.execute(
                "UPDATE dictionary SET word = ?, sounds_like_json = ? WHERE id = ? RETURNING *",
                (word, sounds_like_json, entry_id),
            ).fetchone()
            return self._dictionary_entry(row)

    def delete_dictionary_entry(self, entry_id: int) -> bool:
        with self._write_lock, self._connect() as conn:
            return conn.execute("DELETE FROM dictionary WHERE id = ?", (entry_id,)).rowcount > 0

    # ------------------------------------------------------------------ jobs

    JOB_QUERY = (
        "SELECT j.*, d.name AS device_name, d.kind AS device_kind, d.deleted_at AS device_deleted_at "
        "FROM jobs j LEFT JOIN devices d ON d.id = j.device_id"
    )

    @staticmethod
    def _job(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["device_name"] = "Deleted device" if row["device_deleted_at"] else row["device_name"]
        item.pop("device_deleted_at", None)
        return item

    def create_job(
        self,
        job_id: str,
        *,
        device_id: int,
        filename: str | None,
        size_bytes: int,
        duration_s: float | None,
        params_json: str,
    ) -> dict[str, Any]:
        with self._write_lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO jobs (id, device_id, status, created_at, filename, size_bytes, "
                "duration_s, progress_s, params_json) VALUES (?, ?, 'queued', ?, ?, ?, ?, 0, ?)",
                (job_id, device_id, utc_now_iso(), (filename or "")[:200] or None, size_bytes,
                 duration_s, params_json),
            )
        job = self.get_job(job_id)
        assert job is not None
        return job

    JOB_FIELDS = frozenset(
        {"status", "started_at", "finished_at", "duration_s", "progress_s", "error",
         "transcription_id", "text", "result_json"}
    )

    def update_job(self, job_id: str, **fields: Any) -> None:
        unknown = set(fields) - self.JOB_FIELDS
        if unknown:
            raise ValueError(f"unknown job fields: {unknown}")
        if not fields:
            return
        assignments = ", ".join(f"{name} = ?" for name in fields)
        with self._write_lock, self._connect() as conn:
            conn.execute(f"UPDATE jobs SET {assignments} WHERE id = ?", (*fields.values(), job_id))

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(self.JOB_QUERY + " WHERE j.id = ?", (job_id,)).fetchone()
        finally:
            conn.close()
        return self._job(row) if row else None

    def list_jobs(self, *, device_id: int | None = None, limit: int = 50) -> list[dict[str, Any]]:
        where = " WHERE j.device_id = ?" if device_id is not None else ""
        params: tuple[Any, ...] = (device_id,) if device_id is not None else ()
        conn = self._connect()
        try:
            rows = conn.execute(
                self.JOB_QUERY + where + " ORDER BY j.created_at DESC LIMIT ?", (*params, limit)
            ).fetchall()
        finally:
            conn.close()
        return [self._job(row) for row in rows]

    def delete_job(self, job_id: str) -> bool:
        with self._write_lock, self._connect() as conn:
            return conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,)).rowcount > 0

    def fail_unfinished_jobs(self, message: str) -> int:
        """Jobs whose audio was lost with the previous process can never finish."""
        with self._write_lock, self._connect() as conn:
            return conn.execute(
                "UPDATE jobs SET status = 'failed', error = ?, finished_at = ? "
                "WHERE status IN ('queued', 'running')",
                (message, utc_now_iso()),
            ).rowcount

    def purge_jobs(self, before_iso: str) -> int:
        with self._write_lock, self._connect() as conn:
            return conn.execute(
                "DELETE FROM jobs WHERE status IN ('done', 'failed', 'cancelled') AND created_at < ?",
                (before_iso,),
            ).rowcount

    # ------------------------------------------------------------------ destinations

    def list_destinations(self) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM destinations ORDER BY id").fetchall()
        finally:
            conn.close()
        return [dict(row) for row in rows]

    def get_destination(self, destination_id: int) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM destinations WHERE id = ?", (destination_id,)).fetchone()
        finally:
            conn.close()
        return dict(row) if row else None

    def create_destination(
        self, *, name: str, kind: str, enabled: bool, config_json: str, device_ids_json: str | None
    ) -> dict[str, Any]:
        with self._write_lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO destinations (name, kind, enabled, config_json, device_ids_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (name, kind, 1 if enabled else 0, config_json, device_ids_json, utc_now_iso()),
            )
            destination_id = int(cur.lastrowid)
        item = self.get_destination(destination_id)
        assert item is not None
        return item

    def update_destination(self, destination_id: int, **fields: Any) -> dict[str, Any] | None:
        allowed = {"name", "kind", "enabled", "config_json", "device_ids_json"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"unknown destination fields: {unknown}")
        if fields:
            assignments = ", ".join(f"{name} = ?" for name in fields)
            values = [int(v) if isinstance(v, bool) else v for v in fields.values()]
            with self._write_lock, self._connect() as conn:
                row = conn.execute(
                    "SELECT kind FROM destinations WHERE id = ?", (destination_id,)
                ).fetchone()
                conn.execute(
                    f"UPDATE destinations SET {assignments} WHERE id = ?", (*values, destination_id)
                )
                if row is not None and fields.get("kind") not in (None, row["kind"]):
                    # A different type of destination has a different outcome history.
                    conn.execute(
                        "UPDATE destinations SET last_attempt_at = NULL, last_success_at = NULL, "
                        "last_status = NULL, last_error = NULL WHERE id = ?",
                        (destination_id,),
                    )
        return self.get_destination(destination_id)

    def delete_destination(self, destination_id: int) -> bool:
        with self._write_lock, self._connect() as conn:
            return conn.execute("DELETE FROM destinations WHERE id = ?", (destination_id,)).rowcount > 0

    def record_delivery(self, destination_id: int, *, ok: bool, error: str | None) -> None:
        now = utc_now_iso()
        with self._write_lock, self._connect() as conn:
            if ok:
                conn.execute(
                    "UPDATE destinations SET last_attempt_at = ?, last_success_at = ?, "
                    "last_status = 'ok', last_error = NULL WHERE id = ?",
                    (now, now, destination_id),
                )
            else:
                conn.execute(
                    "UPDATE destinations SET last_attempt_at = ?, last_status = 'error', "
                    "last_error = ? WHERE id = ?",
                    (now, (error or "")[:500], destination_id),
                )
