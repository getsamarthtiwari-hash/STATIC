"""Explicit command-line entry point for encrypted local database migration."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from static_core.config import get_settings
from static_core.storage_crypto import (
    EncryptedPayloadCodec,
    StorageCryptoError,
    WindowsDpapiKeyProvider,
)
from static_core.storage_migration import StorageMigrationError, migrate_sqlite_store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="static-storage-migrate",
        description=(
            "Create a verified encrypted copy of an existing STATIC SQLite database. "
            "The source is preserved; the destination must not already exist."
        ),
    )
    parser.add_argument("--store", choices=("memory", "tasks"), required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument(
        "--confirm-migration",
        action="store_true",
        help="Explicitly authorize creation of the encrypted destination copy.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if not args.confirm_migration:
        print(
            "Refusing to migrate without --confirm-migration. "
            "The source will be preserved and the destination will not be overwritten.",
            file=sys.stderr,
        )
        return 2
    try:
        settings = get_settings()
        codec = EncryptedPayloadCodec(WindowsDpapiKeyProvider(settings.storage_key_path))
        count = migrate_sqlite_store(
            args.source,
            args.destination,
            store=args.store,
            codec=codec,
            confirmed=True,
        )
    except (OSError, ValueError, StorageCryptoError, StorageMigrationError) as exc:
        print(f"Migration failed safely: {exc}", file=sys.stderr)
        return 1

    setting_name = (
        "STATIC_MEMORY_DB_PATH"
        if args.store == "memory"
        else "STATIC_TASK_HISTORY_DB_PATH"
    )
    print(f"Verified encrypted copy created: {args.destination.resolve()}")
    print(f"Logical records migrated: {count}")
    print("Original database was preserved.")
    print(f"Update {setting_name} to the destination path before enabling encryption.")
    print("Keep a separate protected backup of the original until the new store is verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
