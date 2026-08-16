from __future__ import annotations

from pathlib import Path

from govp_crm_dataverse.bundle import EvidenceBundle
from govp_crm_dataverse.cli import main
from govp_crm_dataverse.translog import TransLog

from conftest import fixed_key, proof_config, sample_event


def test_self_test_command(capsys) -> None:
    assert main(["self-test", "--vectors", "conformance/vectors/vectors.json"]) == 0
    assert "VALID" in capsys.readouterr().out


def test_verify_and_publish_commands(tmp_path, capsys) -> None:
    database = tmp_path / "log.db"
    bundle = EvidenceBundle.create(sample_event(), fixed_key(), proof_config())
    with TransLog(database) as log:
        log.append(bundle, state_hash="state")
    assert main(["verify", "--database", str(database)]) == 0
    destination = tmp_path / "publication"
    assert main(["publish", "--database", str(database), "--dest", str(destination)]) == 0
    assert (destination / "index.json").is_file()
    assert "VALID" in capsys.readouterr().out


def test_verify_refuses_missing_database(tmp_path, capsys) -> None:
    missing = tmp_path / "missing.db"
    assert main(["verify", "--database", str(missing)]) == 2
    assert not missing.exists()
    assert "does not exist" in capsys.readouterr().err
