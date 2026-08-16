"""Read-only Dataverse Change Tracking source."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import Any, Protocol

import httpx
import msal

from ..config import DataverseConfig, TableConfig
from .base import ChangeBatch, SourceChange


class DeltaTokenExpired(RuntimeError):
    pass


def _metadata_logical_name(selected_field: str) -> str:
    """Map OData lookup value properties to their Dataverse attribute name."""
    if selected_field.startswith("_") and selected_field.endswith("_value"):
        return selected_field[1:-6]
    return selected_field


class TokenProvider(Protocol):
    def access_token(self) -> str: ...


class MsalTokenProvider:
    def __init__(self, config: DataverseConfig):
        self.config = config
        self.app = msal.ConfidentialClientApplication(
            client_id=config.client_id,
            authority=f"https://login.microsoftonline.com/{config.tenant_id}",
            client_credential=config.credential(),
        )

    def access_token(self) -> str:
        result = self.app.acquire_token_for_client(
            scopes=[f"{str(self.config.org_url).rstrip('/')}/.default"]
        )
        token = result.get("access_token")
        if not isinstance(token, str):
            detail = result.get("error_description", result.get("error", "unknown error"))
            raise RuntimeError(f"Dataverse authentication failed: {detail}")
        return token


class DataverseDeltaSource:
    def __init__(
        self,
        config: DataverseConfig,
        tokens: TokenProvider,
        *,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        random_value: Callable[[], float] = random.random,
        max_retries: int = 5,
    ):
        self.config = config
        self.tokens = tokens
        self.client = client or httpx.Client(timeout=30.0)
        self.sleep = sleep
        self.random_value = random_value
        self.max_retries = max_retries

    @property
    def api_root(self) -> str:
        return f"{str(self.config.org_url).rstrip('/')}/api/data/{self.config.api_version}"

    def verify_table(self, table: TableConfig) -> dict[str, Any]:
        url = f"{self.api_root}/EntityDefinitions(LogicalName='{table.logical_name}')"
        response = self._get(url, params={"$select": "LogicalName,EntitySetName,ChangeTrackingEnabled"})
        payload = response.json()
        if payload.get("EntitySetName") != table.entity_set:
            raise ValueError(
                f"entity set mismatch: configured {table.entity_set}, metadata says {payload.get('EntitySetName')}"
            )
        if payload.get("ChangeTrackingEnabled") is not True:
            raise ValueError(f"Change Tracking is not enabled for {table.logical_name}")
        attributes_url = f"{url}/Attributes"
        attributes_response = self._get(
            attributes_url, params={"$select": "LogicalName,AttributeType"}
        )
        attributes_payload = attributes_response.json()
        attributes = attributes_payload.get("value")
        if not isinstance(attributes, list):
            raise ValueError("Dataverse attribute metadata value must be an array")
        available = {
            item.get("LogicalName") for item in attributes if isinstance(item, dict)
        }
        missing = sorted(
            selected_field
            for selected_field in table.selected_fields
            if _metadata_logical_name(selected_field) not in available
        )
        if missing:
            raise ValueError(f"configured fields missing from metadata: {', '.join(missing)}")
        return {**payload, "Attributes": attributes}

    def poll(self, table: TableConfig, delta_link: str | None = None) -> ChangeBatch:
        if delta_link:
            url = delta_link
            params = None
        else:
            url = f"{self.api_root}/{table.entity_set}"
            params = {"$select": ",".join(table.selected_fields)}
        changes: list[SourceChange] = []
        final_delta: str | None = None
        while url:
            response = self._get(
                url,
                params=params,
                headers={"Prefer": "odata.track-changes"},
            )
            payload = response.json()
            values = payload.get("value")
            if not isinstance(values, list):
                raise ValueError("Dataverse response value must be an array")
            changes.extend(self._parse_change(item, table) for item in values)
            next_link = payload.get("@odata.nextLink")
            delta = payload.get("@odata.deltaLink")
            if next_link:
                url = str(next_link)
                params = None
            else:
                url = ""
                final_delta = str(delta) if delta else None
        if not final_delta:
            raise ValueError("final Dataverse page did not include @odata.deltaLink")
        return ChangeBatch(tuple(changes), final_delta)

    def _parse_change(self, item: Any, table: TableConfig) -> SourceChange:
        if not isinstance(item, dict):
            raise ValueError("Dataverse change item must be an object")
        context = str(item.get("@odata.context", ""))
        deleted = item.get("@removed") or (
            "#$deleted" in context or "/$deletedEntity" in context
        )
        record_id = item.get("id") if deleted else item.get(table.id_field)
        if not isinstance(record_id, str):
            raise ValueError(f"Dataverse item lacks record id {table.id_field}")
        if deleted:
            reason = item.get("reason")
            if isinstance(item.get("@removed"), dict):
                reason = item["@removed"].get("reason", reason)
            return SourceChange("deletion", record_id, {}, str(reason or "deleted"))
        return SourceChange("upsert", record_id, item)

    def _get(
        self,
        url: str,
        *,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        request_headers = {
            "Authorization": f"Bearer {self.tokens.access_token()}",
            "Accept": "application/json",
            "OData-MaxVersion": "4.0",
            "OData-Version": "4.0",
            **(headers or {}),
        }
        for attempt in range(self.max_retries + 1):
            response = self.client.get(url, params=params, headers=request_headers)
            if response.status_code == 410:
                raise DeltaTokenExpired("Dataverse delta token expired")
            if response.status_code not in {429, 503}:
                response.raise_for_status()
                return response
            if attempt == self.max_retries:
                response.raise_for_status()
            retry_after = response.headers.get("Retry-After")
            if retry_after is not None:
                delay = float(retry_after)
            else:
                delay = min(60.0, 2.0**attempt) + self.random_value()
            self.sleep(delay)
        raise AssertionError("unreachable")
