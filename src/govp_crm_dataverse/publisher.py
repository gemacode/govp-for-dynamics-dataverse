"""Rebuild a static publication tree entirely from the TransLog."""

from __future__ import annotations

import json
from pathlib import Path

from govp import parse_record

from .translog import TransLog


def publish(log: TransLog, destination: Path) -> int:
    events = destination / "events"
    records = destination / "records"
    events.mkdir(parents=True, exist_ok=True)
    records.mkdir(parents=True, exist_ok=True)
    index: list[dict[str, object]] = []
    for row in log.rows():
        proof = str(row["proof_text"])
        fields = parse_record(proof)
        asset_id = fields["asset-id"]
        govp_id = str(row["govp_id"])
        (events / f"{asset_id}.json").write_bytes(bytes(row["event_json"]))
        (records / f"{govp_id}.govp").write_text(proof, encoding="utf-8")
        index.append(
            {
                "sequence": int(row["seq"]),
                "govp_id": govp_id,
                "event_digest": str(row["event_digest"]),
                "subject": str(row["subject"]),
                "event": f"events/{asset_id}.json",
                "proof": f"records/{govp_id}.govp",
            }
        )
    (destination / "index.json").write_text(
        json.dumps({"format": "GOVP-CRM-INDEX-1", "entries": index}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (destination / "revoked.json").write_text(
        json.dumps({"format": "GOVP-CRM-REVOCATIONS-1", "revoked": []}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return len(index)
