"""Source-neutral change batch contract."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..config import TableConfig


@dataclass(frozen=True)
class SourceChange:
    kind: str
    record_id: str
    values: dict[str, Any]
    reason: str | None = None


@dataclass(frozen=True)
class ChangeBatch:
    changes: tuple[SourceChange, ...]
    delta_link: str


class ChangeSource(Protocol):
    def poll(self, table: TableConfig, delta_link: str | None = None) -> ChangeBatch: ...

    def verify_table(self, table: TableConfig) -> dict[str, Any]: ...
