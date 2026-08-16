"""Frozen end-to-end EvidenceEvent/GOVP-1 compatibility vectors."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .bundle import EvidenceBundle
from .canonical import event_bytes
from .models import EventSource, EvidenceEvent, Gap, PreviousEvent
from .proof import GovpProofConfig, LocalKey, verify_proof

VECTOR_FORMAT = "GOVP-CRM-CONFORMANCE-1"


def build_vectors() -> dict[str, object]:
    key = LocalKey(Ed25519PrivateKey.from_private_bytes(bytes(range(32))))
    config = GovpProofConfig(
        canonical_base_url="https://conformance.example/.well-known/govp",
        publisher="GOVP CRM Conformance",
    )
    source = EventSource(
        environment_id="00000000-0000-0000-0000-000000000001",
        table="opportunity",
        api_version="v9.2",
        poll_interval_seconds=300,
    )
    subject = (
        "dataverse:00000000-0000-0000-0000-000000000001:opportunity:"
        "00000000-0000-0000-0000-000000000002"
    )
    scenarios: list[tuple[str, str, dict[str, object]]] = [
        ("first-observation", "observation", {"stage": "open", "amount": "100.00"}),
        ("unicode-hashed-name", "transition", {"stage": "open", "amount": "100.00", "name_sha256": "sha256:70b8337e4ab551e50b43b29f5af0e12f52e5048cc630b1c8dbe93367f7e32110"}),
        ("stage-change", "transition", {"stage": "proposal", "amount": "100.00"}),
        ("amount-change", "transition", {"stage": "proposal", "amount": "125.50"}),
        ("close-date-backdating", "transition", {"stage": "proposal", "amount": "125.50", "close_date": "2026-06-30T23:59:59Z"}),
        ("won", "transition", {"stage": "won", "amount": "125.50", "close_date": "2026-06-30T23:59:59Z"}),
        ("lost", "transition", {"stage": "lost", "amount": "125.50", "close_date": "2026-06-30T23:59:59Z"}),
        ("null-value", "transition", {"stage": "lost", "amount": None, "close_date": "2026-06-30T23:59:59Z"}),
        ("deletion", "deletion", {"deleted": True, "reason": "deleted"}),
        ("recreated", "transition", {"stage": "open", "amount": "90.00"}),
        ("owner-guid", "transition", {"stage": "open", "amount": "90.00", "owner": "00000000-0000-0000-0000-000000000003"}),
        ("reverted-state", "transition", {"stage": "open", "amount": "100.00"}),
    ]
    vectors: list[dict[str, object]] = []
    previous: EvidenceBundle | None = None
    prior_state: dict[str, object] = {}
    for sequence, (name, kind, state) in enumerate(scenarios, 1):
        changed = tuple(sorted(key for key in set(prior_state) | set(state) if prior_state.get(key) != state.get(key)))
        event = EvidenceEvent(
            sequence=sequence,
            epoch=1,
            kind=kind,
            subject=subject,
            observed_at=f"2026-08-15T10:{sequence:02d}:00Z",
            source=source,
            state=state,
            changed=changed if previous else (),
            previous=(
                PreviousEvent(event_digest=previous.event_digest, govp_id=previous.govp_id)
                if previous else None
            ),
        )
        bundle = EvidenceBundle.create(event, key, config)
        vectors.append(
            {
                "name": name,
                "event": event.model_dump(mode="json", by_alias=True),
                "event_digest": bundle.event_digest,
                "govp_id": bundle.govp_id,
                "proof": bundle.proof_text,
            }
        )
        previous = bundle
        prior_state = state
    return {"format": VECTOR_FORMAT, "vectors": vectors}


def verify_vectors(path: Path) -> list[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("format") != VECTOR_FORMAT:
        return ["unknown vector format"]
    failures: list[str] = []
    previous: tuple[str, str] | None = None
    for vector in payload.get("vectors", []):
        name = str(vector.get("name", "unnamed"))
        try:
            event = EvidenceEvent.model_validate(vector["event"])
            bundle = EvidenceBundle(
                event=event,
                event_bytes=event_bytes(event),
                event_digest=str(vector["event_digest"]),
                govp_id=str(vector["govp_id"]),
                proof_text=str(vector["proof"]),
            )
            if not bundle.verify():
                failures.append(f"{name}: bundle verification failed")
            if event.previous and previous != (event.previous.event_digest, event.previous.govp_id):
                failures.append(f"{name}: chain mismatch")
            previous = (bundle.event_digest, bundle.govp_id)
        except (KeyError, TypeError, ValueError) as error:
            failures.append(f"{name}: {error}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.write:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(
            json.dumps(build_vectors(), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return 0
    if args.verify:
        failures = verify_vectors(args.verify)
        for failure in failures:
            print(failure)
        return 1 if failures else 0
    parser.error("choose --write or --verify")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
