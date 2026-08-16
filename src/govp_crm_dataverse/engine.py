"""Orchestrates source polling, normalization, evidence and cursor progress."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timezone

from .bundle import EvidenceBundle
from .config import DataverseConfig, TableConfig
from .mapping import changed_fields, normalize_record, state_hash
from .models import EventSource, EvidenceEvent, Gap, PreviousEvent
from .proof import GovpProofConfig, LocalKey
from .sources.base import ChangeBatch, ChangeSource, SourceChange
from .sources.dataverse_delta import DeltaTokenExpired
from .translog import TransLog


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class IngestionEngine:
    def __init__(
        self,
        config: DataverseConfig,
        source: ChangeSource,
        log: TransLog,
        key: LocalKey,
        proof_config: GovpProofConfig,
        *,
        clock: Callable[[], str] = utc_now,
    ):
        self.config = config
        self.source = source
        self.log = log
        self.key = key
        self.proof_config = proof_config
        self.clock = clock

    def poll_once(self, table: TableConfig, *, dry_run: bool = False) -> list[EvidenceBundle]:
        cursor = self.log.get_cursor(table.logical_name)
        gap_reason: str | None = "first_run" if cursor is None else None
        try:
            batch = self.source.poll(table, cursor)
        except DeltaTokenExpired:
            gap_reason = "deltatoken_expired"
            batch = self.source.poll(table, None)
        bundles = self._build_bundles(table, batch, gap_reason)
        if dry_run:
            return bundles
        self.log.append_many(
            tuple((bundle, state_hash(bundle.event.state)) for bundle in bundles),
            cursor=(table.logical_name, batch.delta_link, self.clock()),
        )
        return bundles

    def resync_once(self, table: TableConfig, *, dry_run: bool = False) -> list[EvidenceBundle]:
        batch = self.source.poll(table, None)
        bundles = self._build_bundles(table, batch, "manual")
        if dry_run:
            return bundles
        self.log.append_many(
            tuple((bundle, state_hash(bundle.event.state)) for bundle in bundles),
            cursor=(table.logical_name, batch.delta_link, self.clock()),
        )
        return bundles

    def _build_bundles(
        self, table: TableConfig, batch: ChangeBatch, gap_reason: str | None
    ) -> list[EvidenceBundle]:
        sequence = self.log.next_sequence()
        observed_at = self.clock()
        bundles: list[EvidenceBundle] = []
        current: dict[str, tuple[str, str, str, dict[str, object]]] = {}

        def lookup(subject: str) -> tuple[str, str, str, dict[str, object]] | None:
            if subject in current:
                return current[subject]
            row = self.log.last_state(subject)
            if not row:
                return None
            saved_event = json.loads(str(row["state_json"]))
            value = (
                str(row["event_digest"]),
                str(row["govp_id"]),
                str(row["state_hash"]),
                dict(saved_event["state"]),
            )
            current[subject] = value
            return value

        if gap_reason:
            stream_subject = self._stream_subject(table)
            previous = lookup(stream_subject)
            gap_event = EvidenceEvent(
                sequence=sequence,
                epoch=1,
                kind="resync",
                subject=stream_subject,
                observed_at=observed_at,
                source=self._event_source(table),
                state={},
                previous=(
                    PreviousEvent(event_digest=previous[0], govp_id=previous[1])
                    if previous else None
                ),
                gap=Gap(
                    reason=gap_reason,
                    last_known_event_digest=previous[0] if previous else None,
                ),
            )
            bundle = EvidenceBundle.create(gap_event, self.key, self.proof_config)
            bundles.append(bundle)
            current[stream_subject] = (bundle.event_digest, bundle.govp_id, state_hash({}), {})
            sequence += 1

        for change in batch.changes:
            subject = self._record_subject(table, change)
            previous = lookup(subject)
            if change.kind == "deletion":
                state: dict[str, object] = {"deleted": True, "reason": change.reason or "deleted"}
                kind = "deletion"
            else:
                state = normalize_record(change.values, table)
                kind = "observation" if previous is None else "transition"
            digest = state_hash(state)
            if previous and previous[2] == digest:
                continue
            changed = changed_fields(previous[3], state) if previous else ()
            event = EvidenceEvent(
                sequence=sequence,
                epoch=1,
                kind=kind,
                subject=subject,
                observed_at=observed_at,
                source=self._event_source(table),
                state=state,
                changed=changed,
                previous=(
                    PreviousEvent(event_digest=previous[0], govp_id=previous[1])
                    if previous else None
                ),
            )
            bundle = EvidenceBundle.create(event, self.key, self.proof_config)
            bundles.append(bundle)
            current[subject] = (bundle.event_digest, bundle.govp_id, digest, state)
            sequence += 1
        return bundles

    def _event_source(self, table: TableConfig) -> EventSource:
        return EventSource(
            environment_id=self.config.environment_id,
            table=table.logical_name,
            api_version=self.config.api_version,
            poll_interval_seconds=self.config.poll_interval_seconds,
        )

    def _record_subject(self, table: TableConfig, change: SourceChange) -> str:
        return f"dataverse:{self.config.environment_id}:{table.logical_name}:{change.record_id.lower()}"

    def _stream_subject(self, table: TableConfig) -> str:
        return f"dataverse:{self.config.environment_id}:{table.logical_name}:__stream__"
