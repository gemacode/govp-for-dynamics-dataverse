from __future__ import annotations

import sqlite3

import pytest

from govp_crm_dataverse.bundle import EvidenceBundle
from govp_crm_dataverse.translog import TransLog

from conftest import fixed_key, proof_config, sample_event


def test_translog_is_append_only_and_idempotent(tmp_path) -> None:
    bundle = EvidenceBundle.create(sample_event(), fixed_key(), proof_config())
    with TransLog(tmp_path / "log.db") as log:
        assert log.append(bundle, state_hash="sha256:state")
        assert not log.append(bundle, state_hash="sha256:state")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            with log.connection:
                log.connection.execute("UPDATE translog SET subject = 'tampered' WHERE seq = 1")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            with log.connection:
                log.connection.execute("DELETE FROM translog WHERE seq = 1")


def test_batch_and_cursor_are_atomic(tmp_path, monkeypatch) -> None:
    first = EvidenceBundle.create(sample_event(1), fixed_key(), proof_config())
    second = EvidenceBundle.create(sample_event(2), fixed_key(), proof_config())
    with TransLog(tmp_path / "log.db") as log:
        original = log._insert_bundle
        calls = 0

        def fail_second(bundle, state_hash):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("injected failure")
            original(bundle, state_hash)

        monkeypatch.setattr(log, "_insert_bundle", fail_second)
        with pytest.raises(RuntimeError, match="injected"):
            log.append_many(
                ((first, "state-1"), (second, "state-2")),
                cursor=("opportunity", "https://example/delta", "2026-08-15T10:00:00Z"),
            )
        assert log.rows() == []
        assert log.get_cursor("opportunity") is None


def test_offline_rewrite_is_detected(tmp_path) -> None:
    bundle = EvidenceBundle.create(sample_event(), fixed_key(), proof_config())
    with TransLog(tmp_path / "log.db") as log:
        log.append(bundle, state_hash="state")
        log.connection.execute("DROP TRIGGER translog_no_update")
        log.connection.execute("UPDATE translog SET event_json = ? WHERE seq = 1", (b"{}\n",))
        assert log.verify_all() == [(1, "event digest mismatch")]
