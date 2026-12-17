#!/usr/bin/env python3
"""Emit the best Node.js JSON-cleanup program to the entry file.

The competition judges the written Node.js source alone: correctness
first (first record per id wins, numeric sort, every field kept),
then efficiency, then clarity. This program keeps a small bank of
genuinely different, all-correct Node implementations, scores each
on those criteria, and writes the winner's source as the entry.

Usage: python3 main.py [output_path]   (default /output/entry.txt)
Standard library only, deterministic, no network.
"""

import os
import sys
from collections import namedtuple

Candidate = namedtuple(
    "Candidate",
    ["name", "source", "correctness", "efficiency", "clarity", "notes"],
)

# --- Candidate 1: Map with a has() guard -------------------------------
# One pass over the input; a record is stored only the first time its
# id is seen, so the first record wins and later duplicates (even with
# different data) are dropped. Whole record objects are kept, so no
# field can be lost or reordered by reconstruction.
MAP_HAS = """\
const fs = require("node:fs");

// Read the whole input: a JSON array of records.
const records = JSON.parse(fs.readFileSync(0, "utf8"));

// Keep only the first record for each id. The has() guard matters:
// an unguarded set() would let a later duplicate replace the first.
const firstById = new Map();
for (const record of records) {
  if (!firstById.has(record.id)) {
    firstById.set(record.id, record);
  }
}

// Sort by numeric id, negatives included. Comparing with > and <
// keeps the sign exact even at the largest safe integers, where a
// subtraction comparator can round. Whole records are emitted, so
// every field survives unchanged.
const unique = [...firstById.values()].sort(
  (a, b) => (a.id > b.id) - (a.id < b.id)
);

process.stdout.write(JSON.stringify(unique) + "\\n");
"""

# --- Candidate 2: Set of seen ids + filter -----------------------------
# Also one pass and first-wins, but the surviving records are picked
# by a filter callback, so "first wins" is one step less explicit
# than storing the winning record directly.
SET_FILTER = """\
const fs = require("node:fs");

const records = JSON.parse(fs.readFileSync(0, "utf8"));

const seenIds = new Set();
const unique = records.filter((record) => {
  if (seenIds.has(record.id)) return false;
  seenIds.add(record.id);
  return true;
});

unique.sort((a, b) => (a.id > b.id) - (a.id < b.id));
process.stdout.write(JSON.stringify(unique) + "\\n");
"""

# --- Candidate 3: plain-object index -----------------------------------
# Correct, but object keys are strings: ids are stringified, integer-
# like keys get their own enumeration order, and a null-prototype
# object is needed to avoid inherited-property surprises. The final
# numeric sort fixes the order, yet the reader must reason about all
# of that, so clarity suffers.
OBJECT_INDEX = """\
const fs = require("node:fs");

const records = JSON.parse(fs.readFileSync(0, "utf8"));

const firstById = Object.create(null);
for (const record of records) {
  if (!Object.prototype.hasOwnProperty.call(firstById, record.id)) {
    firstById[record.id] = record;
  }
}

const unique = Object.values(firstById).sort(
  (a, b) => (a.id > b.id) - (a.id < b.id)
);
process.stdout.write(JSON.stringify(unique) + "\\n");
"""

# --- Candidate 4: sort first, then scan --------------------------------
# Relies on Array.prototype.sort being stable (guaranteed since
# ES2019) so equal ids stay in input order and the first of each run
# is the original first record. It sorts duplicates too, so it does
# strictly more work than indexing first, and the first-wins rule is
# implicit rather than stated.
SORT_THEN_SCAN = """\
const fs = require("node:fs");

const records = JSON.parse(fs.readFileSync(0, "utf8"));

const sorted = [...records].sort(
  (a, b) => (a.id > b.id) - (a.id < b.id)
);
const unique = sorted.filter(
  (record, i) => i === 0 || record.id !== sorted[i - 1].id
);
process.stdout.write(JSON.stringify(unique) + "\\n");
"""

CANDIDATES = [
    Candidate(
        name="map-has-guard",
        source=MAP_HAS,
        correctness=10,
        efficiency=10,
        clarity=10,
        notes="first-wins stated by the has() guard; one pass; "
              "sorts only survivors; whole records preserved",
    ),
    Candidate(
        name="set-filter",
        source=SET_FILTER,
        correctness=10,
        efficiency=10,
        clarity=8,
        notes="one pass and correct, but the winner is chosen "
              "indirectly through a filter side effect",
    ),
    Candidate(
        name="object-index",
        source=OBJECT_INDEX,
        correctness=9,
        efficiency=10,
        clarity=6,
        notes="string keys and key-ordering rules add reasoning "
              "the reader should not need",
    ),
    Candidate(
        name="sort-then-scan",
        source=SORT_THEN_SCAN,
        correctness=9,
        efficiency=7,
        clarity=7,
        notes="sorts duplicates as well and leans on sort "
              "stability for the first-wins rule",
    ),
]


def score(candidate):
    """Judge order: correctness first, then efficiency, then clarity."""
    return (
        candidate.correctness * 100
        + candidate.efficiency * 10
        + candidate.clarity
    )


def choose_winner(candidates=CANDIDATES):
    """Return the highest-scoring candidate (stable on ties)."""
    return max(candidates, key=score)


def main(argv):
    output_path = argv[1] if len(argv) > 1 else "/output/entry.txt"
    winner = choose_winner()
    # The gate accepts 1-1000 characters; never emit outside it.
    if not 1 <= len(winner.source) <= 1000:
        raise SystemExit(
            f"winning candidate {winner.name!r} is "
            f"{len(winner.source)} chars, outside 1-1000"
        )
    parent = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(parent, exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(winner.source)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
