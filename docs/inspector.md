# Inspect a stopped transcript

Use [the local inspector](../output/inspector.html) to answer three questions. Which block first qualified? How much evidence remained after the resource charge? Which timing and survey facts would a laboratory have to establish separately?

Save the HTML file, then open the saved copy in a modern browser with BigInt and Web Crypto. GitHub's source preview displays the file as text. The inspector has no dependencies or network calls. The bundled examples contain public or synthetic data only. When local browser policy disables SHA-256, the page reports a failure. The Node and Python commands below work independently of that policy.

## A five-minute check

1. Select **Colorado replay**. The 23rd block is the first eligible crossing. Click the previous-block control. Net evidence at block 22 is 60.265 bits. Block 23 has 65.925 bits. This is a two-party instrument with one remote answer copied into both reply fields.
2. Select **Simulated run** and turn on **Show before debit**. The dotted line crosses earlier. The solid line is tested after deducting the full resource charge. Inspect the 32 counts, or download the block ledger to see the integer arithmetic. Spreadsheet applications may round the long integers. Preserve the original CSV or import the tick columns as text.
3. Select **Loss timeout**. The inspector checks all 60 million slots. A valid record of a timeout carries no crossing claim.
4. Under **Try a failed check**, replace the resource bound, shift one count, remove the final block or change the window. Each control modifies a copy of the example and runs the same verifier.
5. Under **Plan, assumptions and exact digests**, download the plan, trace and certificate. Select **Open files**, supply these files and the appropriate public example pin below. A failed import leaves the previously selected record in place. Clear the form to remove a custom selection. Reload to discard page state.

The geometry panel draws a single axial slice at the midpoint station spacing. The numerical enclosure uses the entire survey interval and the full consumed prefix. The page omits the sketch at unresolved scales. A crossing gives conditional statistical evidence for a non-removable operation in at least one scored region. It does not locate a particular slot, prove a person was present or attest to every point inside the conservative enclosure.

## Independent checks on disk

From the project root run `./replay --node` with Python 3.10+ and Node 18+ available. This writes fresh records and checks both positive examples and altered allowances with the [Python checker](../check.py) and [JavaScript checker](../inspector/engine.js). No npm or Python packages are required. For the original Python-only path use `./replay`.

To examine one saved record, set `run` to the directory printed after `Artifacts`. The following command uses the transfer pin.

```sh
node inspector/verify.cjs data/curby.plan "$run/transfer/trace.jsonl" \
  "$run/transfer/certificate.json" --require-crossing --json \
  --pin 28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01
```

The simulation and loss examples use `data/demo.plan` with SHA-256 `546fbca9e7fa3ba88aa972883158710ff1ad900ea6eaba1e129b0312e7cc8e66`. A pin shipped with an example demonstrates consistency only. Operational use requires an authenticated preregistration from outside the files. Use an independently trusted copy of the checker.

For packed or time-tagged input add `--raw FILE` and supply the original bytes. Each block is hashed, decoded and counted again. The checker reads the consumed prefix only. Remaining raw bytes are outside that decision. Extra **transcript** rows after the first crossing, scheduled end or short block are rejected. A timeout can be a correct receipt. Pass `--require-crossing` to reject timeouts as well. The JSON output contains integers beyond the safe range of IEEE binary64. Use an arbitrary-precision JSON reader.

## What is independent

| Component | Computation |
|---|---|
| [Streaming producer](../qpv/core.py) | Chooses the next rule before reading the block. Uses high-precision decimal logs, outward rounding and exact integer totals. |
| [Python checker](../check.py) | Imports no producer code. Uses rational series with a tail bound and reconstructs both resource extrema and the geometry. |
| [JavaScript checker](../inspector/engine.js) | Reimplements the grammar, table selection, labels, geometry, gates and decision logic. Encloses logarithms using fixed-point integer intervals with 192 fractional bits. For the relaxed constant case it enumerates 36 deterministic and 72 parity vertices. |

The browser and Node share one calculation engine. They count as a single implementation. Shared protocol specifications, constants and source inputs can still carry common errors. The [differential tests](../tests/test_inspector.py) cover 128 tables, 49 logarithm inputs, all four extensions, both resource arms, three schedules, every input format, fractional final blocks, 30-digit epochs, malformed and recomputed digests and altered timing boundaries. The [interface checks](../scripts/check_controls.cjs) exercise the shipped script using stand-ins for browser controls. They do not assert browser compatibility or accessibility.

### Format limits

The offline page and Node CLI accept canonical LF-terminated Bell-XOR/2 integer records. Limits are 64 KiB per line, 16 MiB per trace, 16,384 blocks and 32 MiB per raw block. They cover a 240-second run at 20 ms intervals using 38-byte time tags. The trace is held in memory, while raw data is read blockwise. Use the streaming Python checker for larger traces. The inspector is a retrospective checker and does not allocate attempts.

### Rebuild and verify

```sh
python3 -I scripts/inspector.py --check
node scripts/prefix_figure.cjs --check
python3 -m unittest discover -s tests -p test_inspector.py
```

Omit `--check` on the first two commands to rebuild the self-contained HTML and its [illustration](../output/first-crossing.svg). The builder checks pinned plans and independently regenerates and checks all three examples. The content security policy uses SHA-256 hashes for its inlined script and stylesheet. These hashes constrain loading in a cooperating browser. They do not authenticate the file itself.

With the five original beacon binaries in `raw/curby/`, run `node scripts/check_beacon.cjs raw/curby`. This separately decodes the first 15 million ordered slots of each pulse and matches all 300 one-second histograms and the stopped transfer. It checks the source hashes against the pinned list and the earlier signed-data commitments. The separate [signature audit](beacon.md) verifies the signed records.

Before interpreting any laboratory result review the [physical contract](laboratory.md) and [proof assumptions](soundness.md). A matching digest cannot verify isolation, setting freshness, clock calibration, actual entanglement or absence of unrecorded retries.
