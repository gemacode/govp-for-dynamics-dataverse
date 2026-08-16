from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from govp_crm_dataverse.canonical import event_bytes
from govp_crm_dataverse.conformance import verify_vectors
from govp_crm_dataverse.models import EvidenceEvent

VECTORS = Path(__file__).parents[1] / "conformance" / "vectors" / "vectors.json"


def test_frozen_vectors_verify() -> None:
    assert verify_vectors(VECTORS) == []


def test_every_vector_verifies_with_public_govp_cli(tmp_path) -> None:
    payload = json.loads(VECTORS.read_text(encoding="utf-8"))
    for index, vector in enumerate(payload["vectors"], 1):
        event_path = tmp_path / f"{index}.json"
        proof_path = tmp_path / f"{index}.govp"
        event_path.write_bytes(event_bytes(EvidenceEvent.model_validate(vector["event"])))
        proof_path.write_text(vector["proof"], encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "govp", "verify", str(proof_path), "--asset", str(event_path), "--json"],
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"{vector['name']}: {result.stdout}\n{result.stderr}"
