from __future__ import annotations

import json

from govp_crm_dataverse.bundle import EvidenceBundle
from govp_crm_dataverse.publisher import publish
from govp_crm_dataverse.translog import TransLog

from conftest import fixed_key, proof_config, sample_event


def test_publication_is_rebuildable(tmp_path) -> None:
    bundle = EvidenceBundle.create(sample_event(), fixed_key(), proof_config())
    with TransLog(tmp_path / "log.db") as log:
        log.append(bundle, state_hash="sha256:state")
        destination = tmp_path / "well-known"
        assert publish(log, destination) == 1
    index = json.loads((destination / "index.json").read_text())
    assert index["entries"][0]["govp_id"] == bundle.govp_id
    assert (destination / "revoked.json").exists()
    assert len(list((destination / "events").iterdir())) == 1
    assert len(list((destination / "records").iterdir())) == 1
