"""JSON Schema loading and validation helpers (Draft 2020-12)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

CBOM_SCHEMA_NAME = "cbom_asset.schema.json"
EVIDENCE_PACK_SCHEMA_NAME = "evidence_pack.schema.json"


def repo_root() -> Path:
    """Repository root (``.../open_pqc_transition_planner``) from the source tree."""
    return Path(__file__).resolve().parents[2]


def schemas_dir() -> Path:
    candidates = [
        repo_root() / "schemas",
        Path.cwd() / "schemas",
        Path(__file__).resolve().parent / "schemas",
    ]
    for c in candidates:
        if (c / CBOM_SCHEMA_NAME).is_file():
            return c
    raise FileNotFoundError(
        "schemas/ directory not found; run from the repository checkout (expected schemas/cbom_asset.schema.json)"
    )


@lru_cache(maxsize=None)
def load_schema(name: str) -> dict[str, Any]:
    path = schemas_dir() / name
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=None)
def _validator(name: str) -> Draft202012Validator:
    schema = load_schema(name)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def validate_cbom_record(record: dict[str, Any]) -> list[str]:
    """Return a list of schema error strings for one CBOM asset record (empty = valid)."""
    validator = _validator(CBOM_SCHEMA_NAME)
    errors = []
    for err in sorted(validator.iter_errors(record), key=lambda e: list(e.absolute_path)):
        errors.append(f"{list(err.absolute_path)}: {err.message}")
    return errors


def validate_cbom_records(records: list[dict[str, Any]]) -> list[str]:
    """Validate many CBOM records; error strings are prefixed with the record index."""
    errors: list[str] = []
    for i, rec in enumerate(records):
        for msg in validate_cbom_record(rec):
            errors.append(f"record[{i}] ({rec.get('asset_id', '?')}): {msg}")
    return errors


def validate_evidence_pack(pack: dict[str, Any]) -> list[str]:
    """Return a list of schema error strings for an evidence pack (empty = valid)."""
    validator = _validator(EVIDENCE_PACK_SCHEMA_NAME)
    errors = []
    for err in sorted(validator.iter_errors(pack), key=lambda e: list(e.absolute_path)):
        errors.append(f"{list(err.absolute_path)}: {err.message}")
    return errors
