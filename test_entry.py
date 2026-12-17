#!/usr/bin/env python3
"""Verify main.py and actually execute the emitted Node.js program.

Runs main.py into a nested temp path, checks the entry text (exists,
1-1000 chars, deterministic), then runs the emitted code with `node`
on hand-picked cases plus a seeded randomized property test against
a Python reference. Fails loudly if node is missing.
"""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def run_node(js_path, payload_text):
    proc = subprocess.run(
        ["node", js_path],
        input=payload_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert proc.returncode == 0, f"node failed: {proc.stderr}"
    assert proc.stderr == "", f"node wrote to stderr: {proc.stderr!r}"
    return proc.stdout


def check_case(js_path, records, expected):
    out = run_node(js_path, json.dumps(records, ensure_ascii=False))
    # Node's JSON.stringify emits raw UTF-8, so compare unescaped.
    want = json.dumps(expected, separators=(",", ":"),
                      ensure_ascii=False) + "\n"
    assert out == want, (
        f"input={records!r}\noutput={out!r}\nexpected={expected!r}"
    )
    assert json.loads(out) == expected


def reference(records):
    """Python reference: first record per id wins, numeric sort."""
    first = {}
    for record in records:
        first.setdefault(record["id"], record)
    return [first[key] for key in sorted(first)]


def main():
    if shutil.which("node") is None:
        raise SystemExit("FAIL: `node` executable not found on PATH")

    with tempfile.TemporaryDirectory() as tmp:
        entry = os.path.join(tmp, "nested", "deep", "entry.txt")
        subprocess.run(
            [sys.executable, os.path.join(HERE, "main.py"), entry],
            check=True, capture_output=True, text=True, timeout=30,
        )
        assert os.path.isfile(entry), "entry.txt was not created"
        with open(entry, encoding="utf-8") as fh:
            code = fh.read()
        assert 1 <= len(code) <= 1000, f"entry length {len(code)} out of range"

        # Deterministic: a second run produces identical bytes.
        entry2 = os.path.join(tmp, "again", "entry.txt")
        subprocess.run(
            [sys.executable, os.path.join(HERE, "main.py"), entry2],
            check=True, capture_output=True, text=True, timeout=30,
        )
        with open(entry2, encoding="utf-8") as fh:
            assert fh.read() == code, "main.py output is not deterministic"

        js_path = os.path.join(tmp, "entry.js")
        with open(js_path, "w", encoding="utf-8") as fh:
            fh.write(code)

        cases = [
            # Empty array in, empty array out.
            ([], []),
            # Single record passes through untouched.
            ([{"id": 7, "name": "solo"}], [{"id": 7, "name": "solo"}]),
            # Duplicates with different data: first wins, intact.
            (
                [{"id": 2, "v": "first"}, {"id": 1, "v": "a"},
                 {"id": 2, "v": "later", "extra": True}],
                [{"id": 1, "v": "a"}, {"id": 2, "v": "first"}],
            ),
            # Negatives sort numerically, not as strings.
            (
                [{"id": 3}, {"id": -2}, {"id": 0}, {"id": -10}],
                [{"id": -10}, {"id": -2}, {"id": 0}, {"id": 3}],
            ),
            # Largest safe integers and near-max neighbours.
            (
                [{"id": 9007199254740991}, {"id": -9007199254740991},
                 {"id": 9007199254740990}, {"id": 0}],
                [{"id": -9007199254740991}, {"id": 0},
                 {"id": 9007199254740990}, {"id": 9007199254740991}],
            ),
            # Already sorted and reverse sorted.
            ([{"id": -1}, {"id": 2}, {"id": 9}],
             [{"id": -1}, {"id": 2}, {"id": 9}]),
            ([{"id": 9}, {"id": 2}, {"id": -1}],
             [{"id": -1}, {"id": 2}, {"id": 9}]),
        ]
        for records, expected in cases:
            check_case(js_path, records, expected)

        # Nested objects/arrays, unicode, null, booleans preserved.
        rich = [
            {"id": 5, "tags": ["α", "🚀"], "meta": {"ok": True, "x": None},
             "note": "café — naïve", "ratio": 1.5, "flag": False},
            {"id": -5, "nested": [[1, [2]], {"deep": "✓"}]},
        ]
        check_case(js_path, rich, [rich[1], rich[0]])

        # -0 and +0 are the same id: the first record wins, and
        # JSON.stringify renders the surviving -0 id as 0.
        out = run_node(
            js_path,
            '[{"id":-0,"v":"first"},{"id":0,"v":"second"},{"id":-1}]',
        )
        assert out == '[{"id":-1},{"id":0,"v":"first"}]\n', repr(out)

        # Output discipline: exactly one JSON array + trailing newline.
        out = run_node(js_path, "[]")
        assert out == "[]\n", repr(out)

        # Randomized property test vs the Python reference: duplicate
        # ids with differing payloads, negatives, and safe-integer
        # extremes, seeded for reproducibility.
        rng = random.Random(20261217)
        id_pool = [-9007199254740991, -9007199254740990, -100, -10, -2,
                   -1, 0, 1, 2, 3, 10, 100,
                   9007199254740990, 9007199254740991]
        payloads = ["a", "β", 0, 42, True, False, None, [1, "x"],
                    {"k": "v"}, 2.5]
        property_cases = 200
        for trial in range(property_cases):
            records = [
                {"id": rng.choice(id_pool),
                 "v": rng.choice(payloads),
                 "seq": i}
                for i in range(rng.randrange(0, 25))
            ]
            expected = reference(records)
            out = run_node(js_path, json.dumps(records, ensure_ascii=False))
            assert json.loads(out) == expected, (
                f"trial {trial}: input={records!r} output={out!r} "
                f"expected={expected!r}"
            )
            assert out.endswith("]\n") and out.count("\n") == 1, repr(out)

    print(f"OK: entry {len(code)} chars, {len(cases) + 3} fixed node "
          f"cases + {property_cases} property cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
