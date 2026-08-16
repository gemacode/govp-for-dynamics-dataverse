"""Validated YAML configuration. Secrets are referenced by environment name."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class FieldMapping(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    transform: Literal["plain", "sha256", "guid", "decimal", "datetime"] = "plain"


class TableConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    logical_name: str = Field(min_length=1)
    entity_set: str = Field(min_length=1)
    id_field: str = Field(min_length=1)
    fields: tuple[FieldMapping, ...]

    @model_validator(mode="after")
    def unique_targets(self) -> "TableConfig":
        targets = [field.target for field in self.fields]
        if len(targets) != len(set(targets)):
            raise ValueError("field mapping targets must be unique")
        return self

    @property
    def selected_fields(self) -> tuple[str, ...]:
        values = [self.id_field, *(field.source for field in self.fields)]
        return tuple(dict.fromkeys(values))


class DataverseConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    tenant_id: str = Field(min_length=1)
    client_id: str = Field(min_length=1)
    credential_env: str = Field(min_length=1)
    org_url: HttpUrl
    environment_id: str = Field(min_length=1)
    api_version: str = Field(default="v9.2", pattern=r"^v[0-9]+\.[0-9]+$")
    poll_interval_seconds: int = Field(default=300, gt=0, le=86400)
    tables: tuple[TableConfig, ...]

    def credential(self) -> str:
        value = os.environ.get(self.credential_env)
        if not value:
            raise RuntimeError(f"missing credential environment variable: {self.credential_env}")
        return value


class PublicationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    canonical_base_url: HttpUrl
    publisher: str = Field(min_length=1, max_length=200)


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    dataverse: DataverseConfig
    publication: PublicationConfig
    database: Path
    local_key: Path


def load_config(path: Path) -> AppConfig:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("configuration must be a YAML object")
    config = AppConfig.model_validate(data)
    base = path.resolve().parent
    updates = {}
    if not config.database.is_absolute():
        updates["database"] = base / config.database
    if not config.local_key.is_absolute():
        updates["local_key"] = base / config.local_key
    return config.model_copy(update=updates)
