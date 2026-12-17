# JSON Cleanup Sprint

[![make.fun · u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88](https://make.fun/badge/u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88.svg)](https://make.fun/bounty/u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88)
[![rank](https://make.fun/badge/u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88/iosai2035/json-cleanup-sprint-20261217/rank.svg)](https://make.fun/bounty/u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88)
[![reward](https://make.fun/badge/u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88/iosai2035/json-cleanup-sprint-20261217/reward.svg)](https://make.fun/bounty/u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-json-cleanup-sprint-one-program-perfect-7c6c2a88)

## What it does

The judged entry is a Node.js 22 program (standard library only) that
reads a JSON array of objects from stdin, keeps the **first** record
for each `id`, sorts the survivors by ascending numeric `id`
(negatives handled numerically), and writes the resulting JSON array
to stdout with every field preserved. Empty arrays are allowed, ids
are safe integers, and later duplicates may carry different data —
they are dropped.

`main.py` is the entry generator: it holds a small bank of candidate
Node implementations, scores them, and writes the winning source to
`/output/entry.txt` (or to the path given as `argv[1]`).

## Approach

Four genuinely different, all-correct candidates compete:

1. **Map + `has()` guard** — one pass, stores a record only the first
   time its id is seen.
2. **Set of seen ids + `filter`** — one pass, but the winner is chosen
   indirectly through a filter side effect.
3. **Plain-object index** — correct, but string keys and integer-key
   enumeration order add reasoning the reader should not need.
4. **Sort, then scan** — sorts duplicates too and leans on sort
   stability for the first-wins rule.

Scoring follows the judge's order — correctness first, then
efficiency, then clarity. The Map version wins: first-wins is stated
directly by the `has()` guard, it indexes in one pass and sorts only
the survivors (O(n + m log m) for m unique ids, nothing quadratic),
and it reads top-to-bottom without tricks.

## Correctness notes

- **First-wins trap:** `new Map(records.map(r => [r.id, r]))` or an
  unguarded `map.set(...)` keeps the *last* duplicate. The `has()`
  guard is what makes the first record survive.
- **Numeric comparator:** `(a.id > b.id) - (a.id < b.id)` always has
  the exact sign, including at ±9007199254740991, and orders
  negatives numerically (`-10 < -2`), never as strings.
- **Field preservation:** whole record objects are stored and emitted;
  nothing is rebuilt field by field, so nested data, unicode, nulls
  and booleans pass through unchanged.
- **Empty input:** `[]` produces `[]` plus a trailing newline, and
  nothing else is written to stdout.

## Run it

```sh
python3 main.py                 # writes /output/entry.txt
python3 main.py ./entry.txt     # or an explicit path
python3 test_entry.py           # verifies entry + executes it with node
```

`test_entry.py` checks the entry exists, is 1–1000 characters and
deterministic, then executes the emitted code with `node` on fixed
cases (empty array, first-wins duplicates, negative and
safe-integer-extreme ids, nested/unicode/null/boolean fields,
`-0`/`+0` as one id, exact stdout shape) plus 200 seeded randomized
cases against a Python reference implementation.

## The emitted Node program

Exactly what `main.py` writes (796 characters):

```js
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

process.stdout.write(JSON.stringify(unique) + "\n");
```
