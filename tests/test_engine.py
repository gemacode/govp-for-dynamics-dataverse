from __future__ import annotations

from govp_crm_dataverse.config import DataverseConfig, FieldMapping, TableConfig
from govp_crm_dataverse.engine import IngestionEngine
from govp_crm_dataverse.sources.base import ChangeBatch, SourceChange
from govp_crm_dataverse.translog import TransLog

from conftest import fixed_key, proof_config


class Source:
    def __init__(self, batches: list[ChangeBatch]):
        self.batches = batches

    def poll(self, table, delta_link=None):
        return self.batches.pop(0)

    def verify_table(self, table):
        return {"ChangeTrackingEnabled": True}


def test_end_to_end_observation_transition_and_deletion(tmp_path) -> None:
    table = TableConfig(
        logical_name="opportunity",
        entity_set="opportunities",
        id_field="opportunityid",
        fields=(
            FieldMapping(source="name", target="name", transform="sha256"),
            FieldMapping(source="amount", target="amount", transform="decimal"),
        ),
    )
    config = DataverseConfig(
        tenant_id="tenant",
        client_id="client",
        credential_env="NOT_USED",
        org_url="https://example.crm.dynamics.com",
        environment_id="env",
        tables=(table,),
    )
    source = Source(
        [
            ChangeBatch(
                (SourceChange("upsert", "ABC", {"name": "Deal", "amount": 10}),),
                "https://example/delta/1",
            ),
            ChangeBatch(
                (SourceChange("upsert", "ABC", {"name": "Deal", "amount": 20}),),
                "https://example/delta/2",
            ),
            ChangeBatch(
                (SourceChange("deletion", "ABC", {}, "deleted"),),
                "https://example/delta/3",
            ),
        ]
    )
    with TransLog(tmp_path / "log.db") as log:
        engine = IngestionEngine(
            config, source, log, fixed_key(), proof_config(),
            clock=lambda: "2026-08-15T10:00:00Z",
        )
        assert [b.event.kind for b in engine.poll_once(table)] == ["resync", "observation"]
        assert [b.event.kind for b in engine.poll_once(table)] == ["transition"]
        assert [b.event.kind for b in engine.poll_once(table)] == ["deletion"]
        assert log.get_cursor("opportunity") == "https://example/delta/3"
        assert [row["seq"] for row in log.rows()] == [1, 2, 3, 4]
        assert log.verify_all() == []
