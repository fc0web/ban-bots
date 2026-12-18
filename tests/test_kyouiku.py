"""Format checks for data/kyouiku/kyouiku.json.

Written by a Claude update task, not by the daily bot. The artifact caps its
RECORDS at 30 (oldest dropped). ban-bots keeps every record it has ever seen
(same id overwrites, new id appends), so the file grows over time. The
"records must not shrink" rule is enforced in kyouiku-check workflow.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "data" / "kyouiku" / "kyouiku.json"
VALID_SRC = frozenset({"arxiv", "zenodo"})


def _load() -> dict:
    assert PATH.exists(), f"{PATH} is missing"
    return json.loads(PATH.read_text(encoding="utf-8"))


def test_file_parses() -> None:
    doc = _load()
    assert doc.get("board") == "kyouiku"
    assert isinstance(doc.get("exported_at"), str) and doc["exported_at"]
    assert isinstance(doc.get("source_artifact"), str)
    assert isinstance(doc.get("version"), str) and doc["version"]
    assert isinstance(doc.get("fetched"), str) and doc["fetched"]
    assert isinstance(doc.get("records"), list)


def test_source_artifact_is_artifact_url() -> None:
    doc = _load()
    url = doc["source_artifact"]
    assert url.startswith("https://claude.ai/artifact/"), (
        f"source_artifact must start with https://claude.ai/artifact/ "
        f"(got {url!r})"
    )


def test_records_shape() -> None:
    doc = _load()
    bad = []
    for i, r in enumerate(doc["records"]):
        if r.get("src") not in VALID_SRC:
            bad.append((i, "src", r.get("src")))
            continue
        if not isinstance(r.get("id"), str) or not r["id"]:
            bad.append((i, "id", r.get("id")))
        if not isinstance(r.get("title"), str):
            bad.append((i, "title", r.get("title")))
    assert not bad, f"records with bad shape: {bad[:5]}"
