/* Differential harness for generated Python cases and the hand-written JS checker.
   No browser environment, network or npm dependencies. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { webcrypto } = require("node:crypto");
if (!globalThis.crypto) globalThis.crypto = webcrypto;
const e = require("../inspector/engine.js");
const chart = require("../inspector/figures.js");

async function checkOne({ file, raw, want, failure }) {
  const reads = [];
  const data = raw == null ? null : Buffer.from(raw, "base64");
  const args = { ...file };
  if (data) {
    args.readRaw = async (start, length) => {
      reads.push([start, length]);
      return data.subarray(start, start + length);
    };
  }
  if (failure) {
    await assert.rejects(e.verify(args), new RegExp(failure));
    return;
  }
  const { certificate: c, frames } = await e.verify(args);
  assert.equal(e.line(c), file.certificateText);
  assert.equal(c.reason, want);
  assert.equal(frames.length, Number(c.frames));
  assert(
    frames.every(
      (f, i) =>
        f.net === f.score - f.debit &&
        f.debit === f.slope * c.max_total_standard_robustness &&
        (i === 0 || f.debit >= frames[i - 1].debit) &&
        (i === frames.length - 1 || !f.eligible || f.net < c.threshold_upper_ticks),
    ),
  );
  if (data) {
    const width = c.plan.evidence === "timed-lab" ? 38 : 1;
    assert.deepEqual(
      reads,
      frames.map((f) => [width * Number(f.used - f.count), width * Number(f.count)]),
    );
  }
  for (const w of [248, 416, 800]) {
    for (const before of [false, true]) {
      const plot = chart.evidence(w, frames, c.threshold_upper_ticks, frames.length - 1, before);
      assert(plot.L < plot.R && !/NaN|Infinity|undefined/.test(plot.svg));
    }
    const plot = chart.cones(w, c.plan.geometry);
    assert(!/NaN|Infinity|undefined/.test(plot.svg));
    const [s, t, r, u] = c.plan.geometry.gates_ps.map((k) => Number(k) / 1000);
    for (const [x, at] of plot.poly) {
      assert(at - s + 1e-6 >= Math.abs(x) / 0.299792458);
      assert(r - at + 1e-6 >= Math.abs(x) / 0.299792458);
      assert(at - t + 1e-6 >= Math.abs(x - plot.D) / 0.299792458);
      assert(u - at + 1e-6 >= Math.abs(x - plot.D) / 0.299792458);
    }
  }
}
async function main() {
  const { tables, cases, logs } = JSON.parse(fs.readFileSync(0, "utf8"));
  for (const [diag, mode, ticks, slope] of tables) {
    assert.deepEqual(e.compile(diag.map(BigInt), mode), {
      ticks: ticks.map(BigInt),
      slope: BigInt(slope),
    });
  }
  for (const [a, b, lo, hi] of logs)
    assert.deepEqual(e.logPair(BigInt(a), BigInt(b)), [BigInt(lo), BigInt(hi)]);
  for (const item of cases) await checkOne(item);
  const base = e.parse(cases[0].file.planText).geometry;
  const tiny = { ...base, d_mm: [1n, 1n] };
  const small = chart.cones(800, tiny);
  assert(!small.separated && small.svg.includes(">0.001 m<"));
  assert(chart.cones(248, base).separated);
  assert.throws(() => e.parse("0\r\n"));
  assert.throws(() => e.decode(Uint8Array.of(255)));
  assert.throws(() => e.parse("[".repeat(10) + "]".repeat(10) + "\n"));
  assert.throws(() => e.parse('"' + "x".repeat(65536) + '"\n'));
  const cancel = new AbortController();
  await assert.rejects(
    e.verify({ ...cases[0].file, signal: cancel.signal, onFrame: () => cancel.abort() }),
    /canceled/,
  );
  console.log(JSON.stringify([tables.length, cases.length, logs.length]));
}
main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
