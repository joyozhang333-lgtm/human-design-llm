"""Encrypted, durable Human Design documents keyed by the shared account id.

Only opaque ids, ownership and timestamps are visible to SQLite. Birth details,
readings, reports and conversations are authenticated and encrypted as one payload.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import stat
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import fields, is_dataclass
from pathlib import Path
from types import UnionType
from typing import Any, get_args, get_origin, get_type_hints

from cryptography.fernet import Fernet
from fastapi import HTTPException

from .web_models import SavedChart


_guest_digest: ContextVar[str | None] = ContextVar("guest_chart_digest", default=None)


@contextmanager
def guest_chart_access(token: str | None):
    """Keep the guest credential request-local, including in FastAPI worker threads."""
    context = _guest_digest.set(hashlib.sha256(token.encode()).hexdigest() if token else None)
    try:
        yield
    finally:
        _guest_digest.reset(context)


# A guest must present the credential of the parent chart, including when the URL
# only identifies a child resource. SQL equality deliberately rejects NULL digests.
_READABLE_DOCUMENTS = """
    SELECT doc.payload FROM documents AS doc
    JOIN documents AS parent ON parent.kind='chart' AND parent.document_id=doc.chart_id
    WHERE doc.owner_user_id IS parent.owner_user_id AND parent.owner_user_id IS ?
      AND (parent.owner_user_id IS NOT NULL OR parent.claim_digest=?)
"""


class EncryptedArchive:
    def __init__(self, path: str | Path, key: str) -> None:
        self.path = Path(path).expanduser().resolve()
        if not key:
            raise ValueError("HD_ARCHIVE_KEY is required for encrypted archives")
        self.cipher = Fernet(key.encode("ascii"))
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if stat.S_IMODE(self.path.parent.stat().st_mode) & 0o077:
            raise ValueError("Archive directory must be private to the service account (mode 0700)")
        self.lock_dir = self.path.parent / ".session-locks"
        self.lock_dir.mkdir(mode=0o700, exist_ok=True)
        if stat.S_IMODE(self.lock_dir.stat().st_mode) & 0o077:
            raise ValueError("Session lock directory must be private to the service account (mode 0700)")
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    kind TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    chart_id TEXT NOT NULL,
                    owner_user_id TEXT,
                    claim_digest TEXT,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    payload BLOB NOT NULL,
                    PRIMARY KEY (kind, document_id)
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS documents_owner ON documents(owner_user_id, kind, updated_at_utc)")
            db.execute("CREATE INDEX IF NOT EXISTS documents_chart ON documents(chart_id, kind, updated_at_utc)")
        os.chmod(self.path, 0o600)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @contextmanager
    def session_lock(self, session_id: str):
        """Serialize one conversation across threads and Uvicorn worker processes.

        The OS releases the lock if a worker dies during model generation.
        """
        import fcntl  # Only the persistent, multi-worker server uses POSIX file locks.

        name = hashlib.sha256(session_id.encode()).hexdigest() + ".lock"
        descriptor = os.open(self.lock_dir / name, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
            os.close(descriptor)

    def _encrypt(self, value: dict[str, Any]) -> bytes:
        return self.cipher.encrypt(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    def _decrypt(self, value: bytes) -> dict[str, Any]:
        return json.loads(self.cipher.decrypt(value))

    def save_chart(self, chart: SavedChart, owner_user_id: str | None, claim_token: str | None) -> None:
        now = chart.created_at_utc
        with self._connect() as db:
            db.execute(
                "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    "chart", chart.chart_id, chart.chart_id, owner_user_id,
                    hashlib.sha256(claim_token.encode()).hexdigest() if claim_token else None,
                    now, now, self._encrypt(chart.to_dict(include_svg=True)),
                ),
            )

    def save_document(
        self, kind: str, document_id: str, chart_id: str, owner_user_id: str | None,
        payload: dict[str, Any], created_at_utc: str,
        updated_at_utc: str | None = None,
    ) -> None:
        with self._connect() as db:
            # Check ownership in the same statement as the write. Claiming a chart
            # while an answer is in flight must never restore guest ownership.
            saved = db.execute(
                """INSERT INTO documents
                   (kind, document_id, chart_id, owner_user_id, claim_digest, created_at_utc, updated_at_utc, payload)
                   SELECT ?, ?, document_id, owner_user_id, NULL, ?, ?, ? FROM documents
                   WHERE kind='chart' AND document_id=? AND owner_user_id IS ?
                     AND (owner_user_id IS NOT NULL OR claim_digest=?)
                   ON CONFLICT(kind, document_id) DO UPDATE SET
                   updated_at_utc=excluded.updated_at_utc,
                   payload=excluded.payload
                   WHERE documents.chart_id=excluded.chart_id
                     AND documents.owner_user_id IS excluded.owner_user_id""",
                (kind, document_id, created_at_utc, updated_at_utc or created_at_utc,
                 self._encrypt(payload), chart_id, owner_user_id, _guest_digest.get()),
            ).rowcount
            if not saved:
                raise HTTPException(status_code=404, detail="人类图不存在。")

    def load_document(self, kind: str, document_id: str, owner_user_id: str | None) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute(
                _READABLE_DOCUMENTS + " AND doc.kind=? AND doc.document_id=?",
                (owner_user_id, _guest_digest.get(), kind, document_id),
            ).fetchone()
        if row is None:
            return None
        return self._decrypt(row["payload"])

    def list_documents(self, kind: str, chart_id: str, owner_user_id: str | None) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                _READABLE_DOCUMENTS + " AND doc.kind=? AND doc.chart_id=? ORDER BY doc.updated_at_utc DESC",
                (owner_user_id, _guest_digest.get(), kind, chart_id),
            ).fetchall()
        return [self._decrypt(row["payload"]) for row in rows]

    def list_charts(self, owner_user_id: str) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                """SELECT payload FROM documents WHERE kind='chart' AND owner_user_id=?
                   ORDER BY created_at_utc DESC""", (owner_user_id,)
            ).fetchall()
        result = []
        for row in rows:
            chart = self._decrypt(row["payload"])
            result.append({
                "chart_id": chart["chart_id"],
                "user_name": chart.get("user_name"),
                "created_at_utc": chart["created_at_utc"],
                "type": chart["chart"]["summary"]["type"]["label"],
            })
        return result

    def claim_chart(self, chart_id: str, claim_token: str, owner_user_id: str) -> bool:
        digest = hashlib.sha256(claim_token.encode()).hexdigest()
        with self._connect() as db:
            updated = db.execute(
                """UPDATE documents SET owner_user_id=?, claim_digest=NULL
                   WHERE kind='chart' AND document_id=? AND owner_user_id IS NULL AND claim_digest=?""",
                (owner_user_id, chart_id, digest),
            ).rowcount
            if updated:
                db.execute(
                    "UPDATE documents SET owner_user_id=? WHERE chart_id=? AND kind!='chart' AND owner_user_id IS NULL",
                    (owner_user_id, chart_id),
                )
        return bool(updated)


def decode_dataclass(cls: type, payload: dict[str, Any]) -> Any:
    """Restore our versioned JSON dataclasses without executing serialized code."""
    hints = get_type_hints(cls)
    return cls(**{
        field.name: _decode_value(hints[field.name], payload[field.name])
        for field in fields(cls)
        if field.name in payload
    })


def _decode_value(annotation: Any, value: Any) -> Any:
    if value is None:
        return None
    origin = get_origin(annotation)
    if origin in (UnionType, __import__("typing").Union):
        choices = [choice for choice in get_args(annotation) if choice is not type(None)]
        return _decode_value(choices[0], value) if choices else value
    if origin in (tuple, list):
        inner = get_args(annotation)[0]
        values = [_decode_value(inner, item) for item in value]
        return tuple(values) if origin is tuple else values
    if origin is dict:
        return value
    if isinstance(annotation, type) and is_dataclass(annotation):
        return decode_dataclass(annotation, value)
    return value
