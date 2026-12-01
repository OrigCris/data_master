"""Biblioteca de transformações compartilhadas (camada Silver)."""
from .parse import (
    add_load_audit,
    add_period_and_dates,
    rename_columns,
    validate_contract,
)
from .stream_merge import (
    SilverStream,
    add_transfer_indicators,
    assert_fqn,
    build_create_table,
    build_merge_on,
    ensure_table,
    merge_quarantine,
    merge_upsert,
    schema_to_ddl,
)

__all__ = [
    "SilverStream",
    "build_merge_on",
    "build_create_table",
    "schema_to_ddl",
    "assert_fqn",
    "ensure_table",
    "merge_upsert",
    "merge_quarantine",
    "rename_columns",
    "add_load_audit",
    "add_period_and_dates",
    "add_transfer_indicators",
    "validate_contract",
]
