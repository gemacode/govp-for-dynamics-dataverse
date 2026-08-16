from __future__ import annotations

import pytest

from govp_crm_dataverse.config import FieldMapping, TableConfig
from govp_crm_dataverse.mapping import normalize_record


def table() -> TableConfig:
    return TableConfig(
        logical_name="opportunity",
        entity_set="opportunities",
        id_field="opportunityid",
        fields=(
            FieldMapping(source="name", target="name", transform="sha256"),
            FieldMapping(source="estimatedvalue", target="amount", transform="decimal"),
            FieldMapping(source="_ownerid_value", target="owner", transform="guid"),
        ),
    )


def test_mapping_hashes_free_text_and_normalizes_values() -> None:
    result = normalize_record(
        {
            "name": "Operación confidencial",
            "estimatedvalue": 1000.50,
            "_ownerid_value": "{AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA}",
        },
        table(),
    )
    assert result["name"].startswith("sha256:")
    assert result["amount"] == "1000.5"
    assert result["owner"] == "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"


def test_plain_float_is_rejected() -> None:
    config = TableConfig(
        logical_name="x", entity_set="xs", id_field="xid",
        fields=(FieldMapping(source="value", target="value"),),
    )
    with pytest.raises(ValueError, match="transform=decimal"):
        normalize_record({"value": 1.5}, config)
