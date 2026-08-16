"""Operational command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from importlib.resources import as_file, files
from pathlib import Path

from .config import AppConfig, TableConfig, load_config
from .conformance import verify_vectors
from .engine import IngestionEngine
from .proof import GovpProofConfig, LocalKey
from .publisher import publish
from .sources.dataverse_delta import DataverseDeltaSource, MsalTokenProvider
from .translog import TransLog


def _table(config: AppConfig, name: str) -> TableConfig:
    for table in config.dataverse.tables:
        if table.logical_name == name:
            return table
    raise ValueError(f"table is not configured: {name}")


def _runtime(config: AppConfig) -> tuple[TransLog, DataverseDeltaSource, LocalKey, GovpProofConfig]:
    key = LocalKey.load(config.local_key)
    tokens = MsalTokenProvider(config.dataverse)
    source = DataverseDeltaSource(config.dataverse, tokens)
    proof = GovpProofConfig(
        canonical_base_url=str(config.publication.canonical_base_url).rstrip("/"),
        publisher=config.publication.publisher,
    )
    return TransLog(config.database), source, key, proof


def command_keygen(args: argparse.Namespace) -> int:
    path: Path = args.key
    if path.exists() and not args.force:
        print(f"refusing to overwrite existing key: {path}", file=sys.stderr)
        return 2
    LocalKey.generate(path)
    print(f"created development Ed25519 key with permissions 0600: {path}")
    return 0


def command_init(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    log, source, _, _ = _runtime(config)
    try:
        for table in config.dataverse.tables:
            metadata = source.verify_table(table)
            print(
                f"{table.logical_name}: entity_set={metadata['EntitySetName']} "
                f"change_tracking=enabled fields={len(metadata['Attributes'])}"
            )
        print(f"database ready: {config.database}")
        return 0
    finally:
        log.close()


def command_verify_schema(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    log, source, _, _ = _runtime(config)
    try:
        table = _table(config, args.table)
        metadata = source.verify_table(table)
        output = {
            "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "environment_id": config.dataverse.environment_id,
            "org_url": str(config.dataverse.org_url),
            "api_version": config.dataverse.api_version,
            "table": table.logical_name,
            "metadata": metadata,
        }
        text = json.dumps(output, indent=2, sort_keys=True) + "\n"
        if args.output:
            args.output.write_text(text, encoding="utf-8")
            print(f"wrote verified metadata: {args.output}")
        else:
            print(text, end="")
        return 0
    finally:
        log.close()


def command_poll(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    log, source, key, proof = _runtime(config)
    try:
        engine = IngestionEngine(config.dataverse, source, log, key, proof)
        while True:
            total = 0
            for table in config.dataverse.tables:
                bundles = engine.poll_once(table, dry_run=args.dry_run)
                total += len(bundles)
                for bundle in bundles:
                    print(
                        json.dumps(
                            {
                                "sequence": bundle.event.sequence,
                                "kind": bundle.event.kind,
                                "subject": bundle.event.subject,
                                "event_digest": bundle.event_digest,
                                "govp_id": bundle.govp_id,
                                "persisted": not args.dry_run,
                            },
                            sort_keys=True,
                        )
                    )
            if args.once or args.dry_run:
                return 0
            if total == 0:
                print("no state changes")
            time.sleep(config.dataverse.poll_interval_seconds)
    finally:
        log.close()


def command_resync(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    log, source, key, proof = _runtime(config)
    try:
        table = _table(config, args.table)
        bundles = IngestionEngine(config.dataverse, source, log, key, proof).resync_once(
            table, dry_run=args.dry_run
        )
        print(f"resync produced {len(bundles)} evidence bundles")
        return 0
    finally:
        log.close()


def command_verify(args: argparse.Namespace) -> int:
    if not args.database.is_file():
        print(f"database does not exist: {args.database}", file=sys.stderr)
        return 2
    with TransLog(args.database) as log:
        failures = log.verify_all()
    if failures:
        for sequence, reason in failures:
            print(f"seq={sequence}: {reason}", file=sys.stderr)
        return 1
    print("TransLog and all GOVP proofs: VALID")
    return 0


def command_chain(args: argparse.Namespace) -> int:
    if not args.database.is_file():
        print(f"database does not exist: {args.database}", file=sys.stderr)
        return 2
    with TransLog(args.database) as log:
        rows = log.connection.execute(
            "SELECT seq, event_kind, event_digest, govp_id, created_at FROM translog "
            "WHERE subject = ? ORDER BY seq",
            (args.subject,),
        ).fetchall()
    for row in rows:
        print(
            f"{row['seq']} {row['created_at']} {row['event_kind']} "
            f"{row['govp_id']} {row['event_digest']}"
        )
    return 0 if rows else 1


def command_publish(args: argparse.Namespace) -> int:
    if not args.database.is_file():
        print(f"database does not exist: {args.database}", file=sys.stderr)
        return 2
    with TransLog(args.database) as log:
        failures = log.verify_all()
        if failures:
            print("refusing to publish an invalid TransLog", file=sys.stderr)
            return 1
        count = publish(log, args.dest)
    print(f"published {count} evidence bundles to {args.dest}")
    return 0


def command_self_test(args: argparse.Namespace) -> int:
    if args.vectors:
        failures = verify_vectors(args.vectors)
    else:
        workspace_vectors = Path("conformance/vectors/vectors.json")
        if workspace_vectors.is_file():
            failures = verify_vectors(workspace_vectors)
        else:
            resource = files("govp_crm_dataverse").joinpath("_resources/vectors.json")
            with as_file(resource) as vector_path:
                failures = verify_vectors(vector_path)
    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        return 1
    print("GOVP CRM conformance vectors: VALID")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="govp-crm")
    sub = parser.add_subparsers(dest="command", required=True)

    keygen = sub.add_parser("keygen", help="create a development-only local key")
    keygen.add_argument("--key", type=Path, required=True)
    keygen.add_argument("--force", action="store_true")
    keygen.set_defaults(handler=command_keygen)

    init = sub.add_parser("init", help="validate credentials, schema and Change Tracking")
    init.add_argument("--config", type=Path, required=True)
    init.set_defaults(handler=command_init)

    schema = sub.add_parser("verify-schema", help="verify configured fields against metadata")
    schema.add_argument("--config", type=Path, required=True)
    schema.add_argument("--table", required=True)
    schema.add_argument("--output", type=Path)
    schema.set_defaults(handler=command_verify_schema)

    poll = sub.add_parser("poll", help="ingest Dataverse changes")
    poll.add_argument("--config", type=Path, required=True)
    poll.add_argument("--once", action="store_true")
    poll.add_argument("--dry-run", action="store_true")
    poll.set_defaults(handler=command_poll)

    resync = sub.add_parser("resync", help="perform a declared full resynchronization")
    resync.add_argument("--config", type=Path, required=True)
    resync.add_argument("--table", required=True)
    resync.add_argument("--dry-run", action="store_true")
    resync.set_defaults(handler=command_resync)

    verify = sub.add_parser("verify", help="verify every event, proof and chain")
    verify.add_argument("--database", type=Path, required=True)
    verify.set_defaults(handler=command_verify)

    chain = sub.add_parser("chain", help="print one subject history")
    chain.add_argument("--database", type=Path, required=True)
    chain.add_argument("--subject", required=True)
    chain.set_defaults(handler=command_chain)

    publication = sub.add_parser("publish", help="rebuild static publication")
    publication.add_argument("--database", type=Path, required=True)
    publication.add_argument("--dest", type=Path, required=True)
    publication.set_defaults(handler=command_publish)

    self_test = sub.add_parser("self-test", help="verify frozen vectors without network")
    self_test.add_argument(
        "--vectors",
        type=Path,
        default=None,
    )
    self_test.set_defaults(handler=command_self_test)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except (OSError, RuntimeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
