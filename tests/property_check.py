#!/usr/bin/python3 -I
"""Property-based tests for omarchy-agents collectors and bridge (Hypothesis)."""

import importlib.machinery
import importlib.util
import os
import pathlib
import sys
import tempfile

sys.dont_write_bytecode = True

from hypothesis import given, settings, strategies as st

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_script(name):
    path = ROOT / "bin" / name
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


grok = load_script("collect-grok")
bridge = load_script("usage-bridge")


@settings(max_examples=120)
@given(
    lines=st.lists(st.text(alphabet='abcdef0123456789{}:," ', max_size=40).map(str.encode), min_size=0, max_size=40),
    max_line=st.integers(1, 24),
    trailing_nl=st.booleans(),
)
def test_bounded_lines_matches_reference_oracle(lines, max_line, trailing_nl):
    """Commit 2de615e: bounded_lines skips >max_line lines without dropping adjacent valid lines."""
    raw = b"\n".join(lines) + (b"\n" if trailing_nl and lines else b"")
    raw_lines = raw.split(b"\n")[:-1] if raw.endswith(b"\n") else (raw.split(b"\n") if raw else [])
    expected = [ln for ln in raw_lines if len(ln) <= max_line]
    with tempfile.TemporaryFile() as tf:
        tf.write(raw)
        tf.seek(0)
        got = list(grok.bounded_lines(tf.fileno(), max_line))
    assert got == expected


@settings(max_examples=100)
@given(
    inp=st.one_of(st.booleans(), st.integers(-1000, 100000), st.floats(allow_nan=True, allow_infinity=True)),
    out=st.one_of(st.booleans(), st.integers(-1000, 100000)),
    cr=st.one_of(st.booleans(), st.integers(-1000, 100000)),
    cw=st.one_of(st.booleans(), st.integers(-1000, 100000)),
)
def test_grok_turn_usage_always_non_negative_and_ignores_bools(inp, out, cr, cw):
    i, o, r, w = grok.turn_usage({
        "inputTokens": inp, "outputTokens": out, "cachedReadTokens": cr, "cacheCreationTokens": cw
    })
    assert i >= 0 and o >= 0 and r >= 0 and w >= 0
    if isinstance(cr, bool):
        assert r == 0


@settings(max_examples=100)
@given(
    year=st.integers(2020, 2030),
    month=st.integers(1, 15),
    day=st.integers(1, 35),
    hour=st.integers(0, 30),
)
def test_usage_bridge_rejects_impossible_calendar_iso_dates(year, month, day, hour):
    s = f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:00:00Z"
    ok = bridge.valid_iso_time(s)
    if month > 12 or day > 31 or hour > 23 or (month == 2 and day > 29):
        assert ok is False


def test_usage_bridge_sanitize_rejects_bad_ids_and_clamps_limits():
    assert bridge.sanitize_record({"id": "../bad"}) is None
    rec = bridge.sanitize_record({
        "id": "claude",
        "limits": [{"label": "Weekly", "percent": 2.5}, {"label": "Neg", "percent": -0.1}, {"label": "Bool", "percent": True}],
        "limitsAsOf": "2026-02-30T12:00:00Z",
    })
    assert len(rec["limits"]) == 1
    assert rec["limits"][0]["percent"] == 1.0
    assert rec["limitsAsOf"] == ""


def main():
    test_bounded_lines_matches_reference_oracle()
    test_grok_turn_usage_always_non_negative_and_ignores_bools()
    test_usage_bridge_rejects_impossible_calendar_iso_dates()
    test_usage_bridge_sanitize_rejects_bad_ids_and_clamps_limits()
    print("All 4 Hypothesis property suites passed!")


if __name__ == "__main__":
    main()
