// Separate proof-of-conversion control. NIST and ETH challenges differ.
// Check all six recorded packed bits against independent SHAKE expansion,
// the duplicated-response rule and each frozen tape's full digest.
"use strict";

const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const home = path.resolve(__dirname, "..");
const file = (name) => JSON.parse(fs.readFileSync(path.join(home, name)));
const cfg = file("data/eth26.json");
const data = file("results/eth26.json");
const where = process.argv[2];
assert.equal(process.argv.length, 3);
assert.equal(data.source.archive_sha256, cfg.sha256);
assert.deepEqual(
  data.source.records.map((r) => r.block),
  cfg.blocks,
);
for (const record of data.source.records) {
  const mask = crypto
    .createHash("shake256", { outputLength: cfg.slots / 8 })
    .update("eth26-" + record.block, "ascii")
    .digest();
  const raw = fs.readFileSync(path.join(where, record.block + ".slots"));
  assert.equal(raw.length, cfg.slots);
  assert.equal(crypto.createHash("sha256").update(raw).digest("hex"), record.tape_sha256);
  const cells = Array(16).fill(0);
  for (let k = 0; k < raw.length; ++k) {
    const row = raw[k];
    const u = (mask[k >>> 3] >>> (k & 7)) & 1;
    const v = (row >>> 2) & 1;
    if (((row >>> 1) & 1) !== u || ((row >>> 4) !== 0 && (row >>> 4) !== 3))
      throw Error("split or second output differs at " + k);
    const sym = (row & 1) + (u ^ v) * 2 + ((row >>> 1) & 12);
    cells[sym] += 1;
  }
  assert.deepEqual(cells, record.counts);
  console.log("Checked split, copy and full tally", record.block);
}
