# Check a decision with a deterministic acquisition lead

```sh
./advance-check --export build/advance-example
python3 -I advance_check.py build/advance-example/checked/plan \
  build/advance-example/checked/trace.jsonl build/advance-example/checked/certificate.json \
  --raw build/advance-example/checked/prefix.slots --exact-size --require-crossing \
  --pin d4c2231f968588437f9c93a02d7f94ae0d7f4c805e32d162523a76a10c91c5d7
```

Use a fresh output directory. This self-contained example requires Python 3.10+ and contains deliberately ordered synthetic agreements. The issuer stops at 249,386 slots. The first authorized reference look would need 250,000. All scores are charged for 480 units of total conditional standard robustness and a single attempt at 2⁻⁶⁴.

| Original agreement table | Original mismatch charge | Guaranteed acquisition lead | Margin one slot earlier, in ticks |
|---|---|---:|---:|
| Fixed shrunken reference | Setting-wise | 614 slots | −13,475,214,927,997 |
| Same reference | Coupling | 234 slots | −14,029,543,983,352 |
| Repaired printed diagonal | Setting-wise | 625 slots | See [controls](../results/advance-bounds.json) |
| Repaired printed diagonal | Coupling | 238 slots | See [controls](../results/advance-bounds.json) |

These are sharp uniform advances for the specified completed scores with the stated full-packet reference looks. A benign record may admit a much larger lead. See [the mathematical argument](pointwise.md). The rule also works with arbitrary predictable menus. For a given plan the shortest packet and menu bound can reduce the uniform lead to zero. An earlier logical slot is useful on a continuous stream only if it is released on time and the saved wait survives validation.

## Protocol

Use an original [Bell-XOR/2 plan](laboratory.md) with a packed or tagged stream. Set `version` to `bell-advance/1` before registration. Keep `extension`, schedule, menu, fixed-point calibration, prior, source identity, claim, assumptions, geometry, slots, attempt count and nominal window unchanged. The version uniquely selects the completion and the additional opportunities. The new protocol also supports `timed-replay` for a tagged replay. No conversion of a recording into a laboratory observation is authorized. The plan digest must come from an authenticated registry independent of the supplied trace. Preserve the trusted clock, gate and attempt controls of the original protocol.

```sh
python3 -I scripts/advance.py PLAN RAW NEW_DIRECTORY --pin PIN --ledger LEDGER
python3 -I advance_check.py PLAN NEW_DIRECTORY/trace.jsonl NEW_DIRECTORY/certificate.json \
  --pin PIN --raw NEW_DIRECTORY/prefix.slots --exact-size
```

The issuer accepts `-` as raw input. Allocation is committed before the input is opened. Each planned packet can have two fragments. A new score and the two fragment lengths are fixed before either fragment is read. The original predictor uses the original log scores and original maximum charge and is updated only after the complete packet. Stop at the first charged crossing at either boundary. A short application read can be completed by a subsequent read. Premature EOF aborts without granting a look. Retain all complete zeros, losses, late pulses and disagreements. The final planned partial packet is eligible under exactly the same rule.

The [independent checker](../advance_check.py) uses only the standard library and [check.py](../check.py). It computes the table in rational units, uses the CHSH identity for the debit, bisects to find the earliest guaranteed look, reconstructs each raw fragment and checks the complete prefix. Separate one-byte notifications mark appended data. The checker compares the final certificate only after notification EOF. The register, reader and file permissions must prevent replacement and rollback. A truncated run never creates another free attempt.

`reference_not_before` is a necessary lower bound in slots for the original registered decision. It uses the original score on the consumed prefix, the charged peak already incurred, and the most favorable log tick across all future candidates. It rounds to the next eligible original look including any final partial packet. A JSON null means that a reference hit within the plan is already excluded by this test. The field is neither an observed crossing nor a promise of future success.

## Why the old predictor matters

Take the fixed reference and a second candidate that swaps X. Start with one prior count of symbol 10 and choose the first maximizing utility. Under the original scores there is a tie. After completing the tables, recomputing the choice on the changed utilities would select the second candidate. On 250,000 copies of symbol 30 the first candidate accepts and the second times out. The [executable example](../scripts/advance_demo.py) verifies that keeping the original choice preserves acceptance. These manufactured histories establish necessity of the qualification. Their frequency in actual data is unknown.

## Archive check

The [post-evaluation design](advance-reservation.md) keeps all five earlier fitted plans on each of three two-party tapes. No new physical or timed measurements enter this check. A count-only calculation can independently bound the earliest and latest possible stopping slots among all within-packet orderings. For a head of a fixed length, assign the largest or smallest log ticks first up to their recorded multiplicities. If the head does not pass, the complete packet, score, shadow history and next choice are independent of the order. Thus the first attainable and the first unavoidable hit are both sharp. This argument is an information bound. The actual replays always follow original order.

With the [original inputs](reproduce.md) present under `raw`, Python 3.12, NumPy 2.3.5 and cryptography, use `./advance-check --source raw --node --export build/advanced-tapes`. Node checks the historical conversions. A C11 compiler enables the additional split check on the March and separated sequences. The actual advanced decisions use the new independent Python checker. Without the recordings only the slot ranges and prior claims can be rederived. This excludes any assertion that the new subpacket order was held out before this project or measured on position-test hardware.
