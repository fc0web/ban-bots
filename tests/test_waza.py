"""Format checks for data/waza/waza.json.

Written by a Claude update task, not by the daily bot. Every day up to 8
new w[] entries are added (none ever removed). The "w and src must not
shrink" rule is enforced in waza-check workflow. These tests check the
file parses and that each w[]'s category/layer/source references resolve.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "data" / "waza" / "waza.json"


def _load() -> dict:
    assert PATH.exists(), f"{PATH} is missing"
    return json.loads(PATH.read_text(encoding="utf-8"))


def test_file_parses() -> None:
    doc = _load()
    assert doc.get("board") == "waza"
    assert isinstance(doc.get("exported_at"), str) and doc["exported_at"]
    assert isinstance(doc.get("source_artifact"), str)
    assert isinstance(doc.get("src"), dict)
    assert isinstance(doc.get("kinds"), list) and doc["kinds"]
    assert isinstance(doc.get("layers"), list) and doc["layers"]
    assert isinstance(doc.get("w"), list)


def test_source_artifact_is_artifact_url() -> None:
    doc = _load()
    url = doc["source_artifact"]
    assert url.startswith("https://claude.ai/artifact/"), (
        f"source_artifact must start with https://claude.ai/artifact/ "
        f"(got {url!r})"
    )


def test_w_references_resolve() -> None:
    doc = _load()
    kinds = set(doc["kinds"])
    layers = set(doc["layers"])
    src_keys = set(doc["src"].keys())
    bad_k, bad_l, bad_s = [], [], []
    for i, w in enumerate(doc["w"]):
        if w.get("k") not in kinds:
            bad_k.append((i, w.get("n"), w.get("k")))
        if w.get("l") not in layers:
            bad_l.append((i, w.get("n"), w.get("l")))
        s = w.get("s")
        if s is not None and s not in src_keys:
            bad_s.append((i, w.get("n"), s))
    assert not bad_k, f"w[].k not in kinds: {bad_k[:5]}"
    assert not bad_l, f"w[].l not in layers: {bad_l[:5]}"
    assert not bad_s, f"w[].s not null and not in src: {bad_s[:5]}"


def test_src_entries_have_t_and_u() -> None:
    doc = _load()
    bad = []
    for key, v in doc["src"].items():
        if not isinstance(v, dict):
            bad.append((key, "not a dict"))
            continue
        if not isinstance(v.get("t"), str) or not v["t"]:
            bad.append((key, "t"))
        if not isinstance(v.get("u"), str) or not v["u"]:
            bad.append((key, "u"))
    assert not bad, f"src entries missing t/u: {bad[:5]}"
