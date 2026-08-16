"""Crash-safe append-only SQLite evidence log."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .bundle import EvidenceBundle

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS translog (
  seq          INTEGER PRIMARY KEY,
  epoch        INTEGER NOT NULL,
  event_digest TEXT NOT NULL UNIQUE,
  govp_id      TEXT NOT NULL UNIQUE,
  subject      TEXT NOT NULL,
  event_kind   TEXT NOT NULL,
  prev_digest  TEXT,
  event_json   BLOB NOT NULL,
  proof_text   TEXT NOT NULL,
  created_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_translog_subject ON translog(subject, seq);

CREATE TABLE IF NOT EXISTS cursor (
  table_name TEXT PRIMARY KEY,
  delta_link TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS last_state (
  subject     TEXT PRIMARY KEY,
  event_digest TEXT NOT NULL,
  govp_id     TEXT NOT NULL,
  state_hash  TEXT NOT NULL,
  state_json  TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS translog_no_update
BEFORE UPDATE ON translog
BEGIN SELECT RAISE(ABORT, 'translog is append-only'); END;

CREATE TRIGGER IF NOT EXISTS translog_no_delete
BEFORE DELETE ON translog
BEGIN SELECT RAISE(ABORT, 'translog is append-only'); END;
"""


class TransLog:
    def __init__(self, path: Path):
        self.path = path
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "TransLog":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def next_sequence(self) -> int:
        row = self.connection.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM translog").fetchone()
        return int(row[0])

    def append(self, bundle: EvidenceBundle, *, state_hash: str) -> bool:
        """Append one verified bundle. Return False for an exact replay."""
        return self.append_many(((bundle, state_hash),)) == 1

    def append_many(
        self,
        entries: tuple[tuple[EvidenceBundle, str], ...],
        *,
        cursor: tuple[str, str, str] | None = None,
    ) -> int:
        """Atomically append a complete source batch and its last-state updates."""
        for bundle, _ in entries:
            if not bundle.verify():
                raise ValueError("bundle verification failed")
        inserted = 0
        with self.connection:
            for bundle, state_hash_value in entries:
                try:
                    self._insert_bundle(bundle, state_hash_value)
                    inserted += 1
                except sqlite3.IntegrityError:
                    row = self.connection.execute(
                        "SELECT event_digest, govp_id FROM translog WHERE seq = ? OR event_digest = ? OR govp_id = ?",
                        (bundle.event.sequence, bundle.event_digest, bundle.govp_id),
                    ).fetchone()
                    if not (
                        row
                        and row["event_digest"] == bundle.event_digest
                        and row["govp_id"] == bundle.govp_id
                    ):
                        raise
            if cursor:
                table, delta_link, updated_at = cursor
                self.connection.execute(
                    """
                    INSERT INTO cursor(table_name, delta_link, updated_at) VALUES (?, ?, ?)
                    ON CONFLICT(table_name) DO UPDATE SET
                      delta_link=excluded.delta_link, updated_at=excluded.updated_at
                    """,
                    (table, delta_link, updated_at),
                )
        return inserted

    def _insert_bundle(self, bundle: EvidenceBundle, state_hash: str) -> None:
        if not bundle.verify():
            raise ValueError("bundle verification failed")
        previous = bundle.event.previous
        self.connection.execute(
                    """
                    INSERT INTO translog (
                      seq, epoch, event_digest, govp_id, subject, event_kind,
                      prev_digest, event_json, proof_text, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        bundle.event.sequence,
                        bundle.event.epoch,
                        bundle.event_digest,
                        bundle.govp_id,
                        bundle.event.subject,
                        bundle.event.kind,
                        previous.event_digest if previous else None,
                        bundle.event_bytes,
                        bundle.proof_text,
                        bundle.event.observed_at,
                    ),
                )
        self.connection.execute(
                    """
                    INSERT INTO last_state(subject, event_digest, govp_id, state_hash, state_json)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(subject) DO UPDATE SET
                      event_digest=excluded.event_digest,
                      govp_id=excluded.govp_id,
                      state_hash=excluded.state_hash,
                      state_json=excluded.state_json
                    """,
                    (
                        bundle.event.subject,
                        bundle.event_digest,
                        bundle.govp_id,
                        state_hash,
                        bundle.event.model_dump_json(by_alias=True),
                    ),
                )

    def set_cursor(self, table: str, delta_link: str, updated_at: str) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO cursor(table_name, delta_link, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(table_name) DO UPDATE SET
                  delta_link=excluded.delta_link, updated_at=excluded.updated_at
                """,
                (table, delta_link, updated_at),
            )

    def get_cursor(self, table: str) -> str | None:
        row = self.connection.execute(
            "SELECT delta_link FROM cursor WHERE table_name = ?", (table,)
        ).fetchone()
        return str(row[0]) if row else None

    def last_state(self, subject: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT event_digest, govp_id, state_hash, state_json FROM last_state WHERE subject = ?",
            (subject,),
        ).fetchone()

    def rows(self) -> list[sqlite3.Row]:
        return list(self.connection.execute("SELECT * FROM translog ORDER BY seq"))

    def verify_all(self) -> list[tuple[int, str]]:
        """Return `(seq, reason)` failures; an empty list means a valid log."""
        from .canonical import sha256_digest
        from .models import EvidenceEvent
        from .proof import verify_proof

        failures: list[tuple[int, str]] = []
        expected_seq = 1
        seen: dict[str, tuple[str, str]] = {}
        for row in self.rows():
            seq = int(row["seq"])
            if seq != expected_seq:
                failures.append((seq, f"expected sequence {expected_seq}"))
            expected_seq = seq + 1
            raw = bytes(row["event_json"])
            if sha256_digest(raw) != row["event_digest"]:
                failures.append((seq, "event digest mismatch"))
                continue
            try:
                event = EvidenceEvent.model_validate_json(raw)
            except ValueError:
                failures.append((seq, "invalid event JSON"))
                continue
            ok, _ = verify_proof(str(row["proof_text"]), raw)
            if not ok:
                failures.append((seq, "GOVP proof failed"))
            if event.previous:
                prior = seen.get(event.subject)
                if prior != (event.previous.event_digest, event.previous.govp_id):
                    failures.append((seq, "subject chain mismatch"))
            elif event.subject in seen:
                failures.append((seq, "subject chain unexpectedly restarted"))
            seen[event.subject] = (str(row["event_digest"]), str(row["govp_id"]))
        return failures
