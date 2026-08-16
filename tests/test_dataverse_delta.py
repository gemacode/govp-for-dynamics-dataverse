from __future__ import annotations

import httpx
import pytest

from govp_crm_dataverse.config import DataverseConfig, FieldMapping, TableConfig
from govp_crm_dataverse.sources.dataverse_delta import DataverseDeltaSource, DeltaTokenExpired


class Tokens:
    def access_token(self) -> str:
        return "test-token"


def config() -> DataverseConfig:
    return DataverseConfig(
        tenant_id="tenant",
        client_id="client",
        credential_env="NOT_USED",
        org_url="https://example.crm.dynamics.com",
        environment_id="environment",
        tables=(table(),),
    )


def table() -> TableConfig:
    return TableConfig(
        logical_name="opportunity",
        entity_set="opportunities",
        id_field="opportunityid",
        fields=(FieldMapping(source="name", target="name", transform="sha256"),),
    )


def test_poll_follows_pagination_before_accepting_delta() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(
                200,
                json={
                    "value": [{"opportunityid": "a", "name": "first"}],
                    "@odata.nextLink": "https://example.crm.dynamics.com/page/2",
                },
            )
        return httpx.Response(
            200,
            json={
                "value": [{"opportunityid": "b", "name": "second"}],
                "@odata.deltaLink": "https://example.crm.dynamics.com/delta/token",
            },
        )

    source = DataverseDeltaSource(
        config(), Tokens(), client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    batch = source.poll(table())
    assert [change.record_id for change in batch.changes] == ["a", "b"]
    assert batch.delta_link.endswith("/delta/token")
    assert "$select" not in str(requests[1].url)


def test_poll_parses_dataverse_deleted_entity_context() -> None:
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200,
                json={
                    "value": [
                        {
                            "@odata.context": (
                                "https://example.crm.dynamics.com/api/data/v9.2/"
                                "$metadata#opportunities/$deletedEntity"
                            ),
                            "id": "deleted-record-id",
                            "reason": "deleted",
                        }
                    ],
                    "@odata.deltaLink": "https://example.crm.dynamics.com/delta/token",
                },
            )
        )
    )
    batch = DataverseDeltaSource(config(), Tokens(), client=client).poll(table())

    assert len(batch.changes) == 1
    assert batch.changes[0].kind == "deletion"
    assert batch.changes[0].record_id == "deleted-record-id"
    assert batch.changes[0].reason == "deleted"


def test_retry_after_is_respected() -> None:
    sleeps: list[float] = []
    attempts = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "3"})
        return httpx.Response(200, json={"value": [], "@odata.deltaLink": "https://x/delta"})

    source = DataverseDeltaSource(
        config(), Tokens(), client=httpx.Client(transport=httpx.MockTransport(handler)), sleep=sleeps.append
    )
    source.poll(table())
    assert sleeps == [3.0]


def test_410_is_explicit() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(410)))
    source = DataverseDeltaSource(config(), Tokens(), client=client)
    with pytest.raises(DeltaTokenExpired):
        source.poll(table(), "https://example.crm.dynamics.com/expired")


def test_change_tracking_must_be_enabled() -> None:
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200,
                json={
                    "LogicalName": "opportunity",
                    "EntitySetName": "opportunities",
                    "ChangeTrackingEnabled": False,
                },
            )
        )
    )
    source = DataverseDeltaSource(config(), Tokens(), client=client)
    with pytest.raises(ValueError, match="not enabled"):
        source.verify_table(table())


def test_verify_table_checks_every_configured_field() -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                200,
                json={
                    "LogicalName": "opportunity",
                    "EntitySetName": "opportunities",
                    "ChangeTrackingEnabled": True,
                },
            )
        return httpx.Response(
            200,
            json={
                "value": [
                    {"LogicalName": "opportunityid", "AttributeType": "Uniqueidentifier"},
                    {"LogicalName": "name", "AttributeType": "String"},
                ]
            },
        )

    source = DataverseDeltaSource(
        config(), Tokens(), client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    result = source.verify_table(table())
    assert result["ChangeTrackingEnabled"] is True
    assert len(result["Attributes"]) == 2


def test_verify_table_maps_odata_lookup_value_to_metadata_attribute() -> None:
    lookup_table = TableConfig(
        logical_name="opportunity",
        entity_set="opportunities",
        id_field="opportunityid",
        fields=(
            FieldMapping(source="_ownerid_value", target="owner", transform="guid"),
        ),
    )
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                200,
                json={
                    "LogicalName": "opportunity",
                    "EntitySetName": "opportunities",
                    "ChangeTrackingEnabled": True,
                },
            )
        return httpx.Response(
            200,
            json={
                "value": [
                    {"LogicalName": "opportunityid", "AttributeType": "Uniqueidentifier"},
                    {"LogicalName": "ownerid", "AttributeType": "Owner"},
                ]
            },
        )

    source = DataverseDeltaSource(
        config(), Tokens(), client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert source.verify_table(lookup_table)["ChangeTrackingEnabled"] is True
