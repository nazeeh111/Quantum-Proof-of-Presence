#!/usr/bin/env node
/* Recover every two-party bin independently, then compare the consumed prefix
   with the third checker. The signature check is in beacon_proof.py. */
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");
const assert = require("node:assert/strict");
const { webcrypto, createHash } = require("node:crypto");
if (!globalThis.crypto) globalThis.crypto = webcrypto;
const e = require("../inspector/engine.js");
const root = path.join(__dirname, "..");
const sha = (bytes, alg = "sha256") => createHash(alg).update(bytes).digest("hex");
function pinned(name, pin) {
  const bytes = fs.readFileSync(path.join(root, name));
  assert.equal(sha(bytes), pin, name + " digest");
  return JSON.parse(e.decode(bytes));
}
function pulse(file, pin, commitment, observe = null) {
  const stat = fs.statSync(file);
  assert(stat.isFile() && stat.size === pin.bytes && stat.size < 20000000);
  const bytes = fs.readFileSync(file);
  assert.equal(sha(bytes), pin.sha256);
  assert.equal(sha(bytes, "sha3-512"), commitment.data_sha3_512);
  const encoded = bytes.toString("latin1").replace(/[ \n\t\r]/g, "");
  const stream = Buffer.from(encoded, "base64");
  assert.equal(stream.toString("base64"), encoded, "Base64 format");
  const { buffer: rows, engine } = zlib.inflateSync(stream, {
    info: true,
    maxOutputLength: 100000000,
  });
  assert.equal(engine.bytesWritten, stream.length, "trailing compressed input");
  assert(rows.length >= 60000000 && rows.length % 4 === 0);
  const blocks = [];
  for (let b = 0; b < 60; b++) {
    const counts = Array(32).fill(0);
    for (let at = b * 1000000; at < (b + 1) * 1000000; at += 4) {
      const x = rows[at] - 1,
        y = rows[at + 1] - 1;
      if ((x | y) >>> 1) throw new Error("invalid setting");
      const a = rows[at + 2] > 0 ? 4 : 0,
        reply = rows[at + 3] > 0 ? 24 : 0;
      counts[x + 2 * y + a + reply]++;
      if (observe) observe(x + 2 * y + a + (reply ? 8 : 0));
    }
    blocks.push(counts);
  }
  return { round: pin.round, available: rows.length / 4, seconds: blocks };
}
async function run(folder) {
  const pins = pinned(
    "data/curby.json",
    "86575e2450afbda426556ce48e0952fe740cc17f9f11f4eac23d0b49537959ee",
  ).records;
  const signed = pinned(
    "results/beacon.json",
    "cef664919bdcd76c8205eb45dea5278b424fef62408a117a458faf82fb9e5124",
  ).rows;
  const want = pinned(
    "data/curby-bins.json",
    "f816977e52334223365a899c73417e7e4324d98c150d59120bd69ae0592c8eee",
  );
  const html = fs.readFileSync(path.join(root, "output", "inspector.html"), "utf8");
  const sample = JSON.parse(html.split("const EXAMPLES=")[1].split(";\n")[0]).transfer;
  assert.equal(sample.pin, "28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01");
  const { certificate: c, frames } = await e.verify(sample);
  assert.equal(c.plan.evidence, "two-party-surrogate");
  assert.equal(c.plan.source_sha256, sha(JSON.stringify([pins[0].sha256]) + "\n"));
  const got = [];
  // Independently find the union of the four calendars by slot counter.
  // The first pulse remains the original fitting record and is excluded.
  const derived = zlib.gunzipSync(fs.readFileSync(path.join(root, "data", "look-counts.json.gz")), {
    maxOutputLength: 2000000,
  });
  assert.equal(sha(derived), "afd0c52dbcd7a4ba6e16feb4ed43255d9643f34d4a8d63a2bf7341c372aad1e2");
  const splits = JSON.parse(derived.toString("ascii"));
  let at = 0,
    k = 0,
    hist = Array(16).fill(0);
  function observe(code) {
    hist[code]++;
    at++;
    if (at % 5000 && at % 200000 && at % 250000 && at % 603750) return;
    assert.deepEqual(hist, splits[k++], "calendar split ending at " + at);
    hist = Array(16).fill(0);
  }
  for (let i = 0; i < 5; i++) {
    const id = 28293 + i;
    assert.equal(signed[i].round, id);
    assert.equal(pins[i].round, id);
    const row = pulse(path.join(folder, id + ".bin"), pins[i], signed[i], i ? observe : null);
    got.push(row);
    assert.deepEqual(row, want[i], "Different pulse " + id);
  }
  assert.deepEqual(got, want);
  assert.equal(at, 60_000_000);
  assert.equal(k, splits.length);
  assert.equal(k, 12075);
  console.log("Matched 12,075 chronological histograms on the union of four look grids.");
  const history = got.slice(1).flatMap((r) => r.seconds);
  for (const f of frames) assert.deepEqual(f.counts, history[f.id - 1].map(BigInt));
  assert(c.status === "CROSSING" && c.consumed === 5750000n);
  console.log(
    "Independently decoded 75,000,000 two-party slots across five pulses, matched all 300 bins and checked the 23-block inspector example. Single reply copied. No physical conclusion.",
  );
}
if (require.main === module)
  run(process.argv[2] || path.join(root, "raw", "curby")).catch((err) => {
    console.error("REJECTED", err.message);
    process.exitCode = 1;
  });
module.exports = { pulse, run };
