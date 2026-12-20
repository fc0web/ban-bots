"""Format checks for data/sougou/*.json.

This family is written by a Claude aggregation task (separate session), not by
the daily bot. These tests only check that each file parses as JSON and that
the shape matches registry.json. The "items must not shrink" rule is enforced
separately in the sougou-check workflow, which compares the PR to its base.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOUGOU_DIR = ROOT / "data" / "sougou"
REGISTRY = SOUGOU_DIR / "registry.json"

VALID_KINDS = frozenset({"盤", "検査票", "探索", "台帳", "候補帳", "placeholder"})
VALID_SCOPES = frozenset({"full", "summary", "exclude", "placeholder"})
VALID_SOURCE_KINDS = frozenset({"artifact", "inbox", "ledger", "link_only", "placeholder"})
VALID_FREQS = frozenset({"daily", "every-other-day", "weekly", "none", "on-demand"})

# ISO 8601 with offset (+09:00 or similar). Must include seconds.
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:?\d{2}$")


def _load_registry() -> dict:
    assert REGISTRY.exists(), f"{REGISTRY} is missing"
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def test_registry_parses() -> None:
    reg = _load_registry()
    assert reg.get("_schema", {}).get("version") == "sougou-registry-v1"
    assert isinstance(reg.get("items"), list)
    assert len(reg["items"]) > 0


def test_registry_ids_are_unique_and_kebab() -> None:
    reg = _load_registry()
    ids = [it["id"] for it in reg["items"]]
    assert len(ids) == len(set(ids)), "duplicate id in registry.json"
    for i in ids:
        assert re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", i), f"id must be kebab-case ASCII: {i!r}"


def test_registry_fields_in_allowed_values() -> None:
    reg = _load_registry()
    for it in reg["items"]:
        assert it["kind"] in VALID_KINDS, f"{it['id']}: kind={it['kind']!r} not in {VALID_KINDS}"
        assert it["scope"] in VALID_SCOPES, f"{it['id']}: scope={it['scope']!r} not in {VALID_SCOPES}"
        assert it["source_kind"] in VALID_SOURCE_KINDS, (
            f"{it['id']}: source_kind={it['source_kind']!r} not in {VALID_SOURCE_KINDS}"
        )
        assert it["update_frequency"] in VALID_FREQS, (
            f"{it['id']}: update_frequency={it['update_frequency']!r} not in {VALID_FREQS}"
        )


def _data_items():
    reg = _load_registry()
    # Items that should have a corresponding <id>.json file.
    for it in reg["items"]:
        if it["source_kind"] in ("link_only", "placeholder"):
            continue
        yield it


@pytest.mark.parametrize("item", list(_data_items()), ids=lambda it: it["id"])
def test_item_file_exists_and_parses(item: dict) -> None:
    path = SOUGOU_DIR / f"{item['id']}.json"
    assert path.exists(), f"{path} is missing (registry has id={item['id']!r})"
    doc = json.loads(path.read_text(encoding="utf-8"))
    # Required keys
    for key in ("id", "name_ja", "kind", "scope", "source_artifact", "exported_at", "summary"):
        assert key in doc, f"{item['id']}.json: missing key {key!r}"
    # id matches
    assert doc["id"] == item["id"], (
        f"{item['id']}.json: id={doc['id']!r} does not match registry {item['id']!r}"
    )
    # kind / scope allowed
    assert doc["kind"] in VALID_KINDS, f"{item['id']}.json: kind={doc['kind']!r}"
    assert doc["scope"] in VALID_SCOPES, f"{item['id']}.json: scope={doc['scope']!r}"
    # exported_at ISO 8601
    assert isinstance(doc["exported_at"], str) and ISO_RE.match(doc["exported_at"]), (
        f"{item['id']}.json: exported_at must match ISO 8601 with offset, got {doc.get('exported_at')!r}"
    )
    # summary shape
    s = doc["summary"]
    assert isinstance(s, dict), f"{item['id']}.json: summary must be object"
    for key in ("verdict", "count", "last_updated", "note"):
        assert key in s, f"{item['id']}.json: summary missing key {key!r}"


@pytest.mark.parametrize("item", list(_data_items()), ids=lambda it: it["id"])
def test_scope_matches_data_presence(item: dict) -> None:
    """scope == 'summary' | 'placeholder' must not carry `data`;
    scope == 'full' must carry `data` unless the summary.note explicitly says
    'まだ書き出されていません'."""
    path = SOUGOU_DIR / f"{item['id']}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    scope = doc["scope"]
    has_data = "data" in doc
    note = (doc.get("summary", {}) or {}).get("note") or ""

    if scope in ("summary", "placeholder"):
        assert not has_data, (
            f"{item['id']}.json: scope={scope!r} must not include `data` field"
        )
    elif scope == "full":
        if not has_data:
            # Placeholder before first write is OK, but only if note says so.
            assert note == "まだ書き出されていません", (
                f"{item['id']}.json: scope='full' without `data` must set "
                f"summary.note to 'まだ書き出されていません'; got {note!r}"
            )
