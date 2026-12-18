"""Format checks for data/joutatsu/*.json.

This board family is written by a Claude update task, not by the daily bot.
These tests only check that each file parses as JSON and that every
`items[].tag` is one of A/B/C/D. The "items must not shrink" rule is
enforced separately in the joutatsu-check workflow, which compares the PR
to main.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JOUT_DIR = ROOT / "data" / "joutatsu"
BOARDS = ("kyouka", "shikaku", "ginou")
VALID_TAGS = frozenset("ABCD")


@pytest.mark.parametrize("board", BOARDS)
def test_file_parses(board: str) -> None:
    path = JOUT_DIR / f"{board}.json"
    assert path.exists(), f"{path} is missing"
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc.get("board") == board
    assert isinstance(doc.get("exported_at"), str) and doc["exported_at"]
    assert isinstance(doc.get("source_artifact"), str)
    assert isinstance(doc.get("queue"), list)
    assert isinstance(doc.get("items"), list)
    assert isinstance(doc.get("runs"), list)


@pytest.mark.parametrize("board", BOARDS)
def test_source_artifact_is_artifact_url(board: str) -> None:
    path = JOUT_DIR / f"{board}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    url = doc["source_artifact"]
    assert url.startswith("https://claude.ai/artifact/"), (
        f"{board}: source_artifact must start with https://claude.ai/artifact/ "
        f"(got {url!r})"
    )


@pytest.mark.parametrize("board", BOARDS)
def test_items_tag_in_abcd(board: str) -> None:
    path = JOUT_DIR / f"{board}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    bad = [
        (i, it.get("tag"))
        for i, it in enumerate(doc["items"])
        if it.get("tag") not in VALID_TAGS
    ]
    assert not bad, f"{board}: items with tag not in A/B/C/D: {bad[:5]}"
