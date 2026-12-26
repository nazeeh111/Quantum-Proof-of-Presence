"use strict";
// Independent NIST byte reader. No access to the scorer or its counts.
const fs = require("node:fs"),
  path = require("node:path"),
  crypto = require("node:crypto");
const strict = require("node:assert/strict");
const read = (name) =>
  JSON.parse(fs.readFileSync(path.join(__dirname, "../data", name)));
const hash = () => crypto.createHash("sha256");
const ids = read("march2017-pins.json");
const frozen = read("march2017-prefit.json");

function compare(block, packed, start, rows, table) {
  for (let j = 0; j < rows; j++) {
    const i = j * 8;
    const x = block.readUInt16LE(i),
      y = block.readUInt16LE(i + 2);
    const ma = block.readUInt16LE(i + 4),
      mb = block.readUInt16LE(i + 6);
    if (
      (x !== 1 && x !== 2) ||
      (y !== 1 && y !== 2) ||
      ma >= 16384 ||
      mb >= 16384
    )
      throw Error("invalid original field");
    if (table)
      table[(x - 1) * 2 + (y - 1)][(ma === 0 ? 2 : 0) + (mb === 0 ? 1 : 0)]++;
    if (packed) {
      const s = packed[start + j];
      if (
        s >= 64 ||
        (s & 1) !== x - 1 ||
        (((s >> 1) ^ (s >> 2)) & 1) !== y - 1 ||
        ((s >> 3) & 1) !== Number(ma !== 0) ||
        ((s >> 4) & 1) !== Number(mb !== 0) ||
        ((s >> 5) & 1) !== Number(mb !== 0)
      )
        throw Error("original and packed observations disagree");
    }
  }
}

function histogram(table) {
  const bins = Array(32).fill(0);
  for (let row = 0; row < 4; row++)
    for (let col = 0; col < 4; col++) {
      bins[(row >>> 1) + 2 * (row & 1) + [28, 4, 24, 0][col]] = table[row][col];
    }
  return bins;
}

function load(fd, block, n) {
  let offset = 0;
  while (offset < n) {
    const got = fs.readSync(fd, block, offset, n - offset, null);
    if (!got) throw Error("short recording");
    offset += got;
  }
}
const fresh = () => Array.from({ length: 4 }, () => [0, 0, 0, 0]);
function check(directory, output) {
  const spool = fs.openSync(output, "r");
  const packet = Buffer.alloc(131072);
  const body = Buffer.alloc(packet.length * 8);
  let seen = 0,
    used = 0;
  const training = fresh(),
    first = hash();
  try {
    for (const [index, entry] of ids.files.entries()) {
      strict.equal(path.basename(entry.file), entry.file);
      const input = fs.openSync(path.join(directory, entry.file), "r");
      const sha = hash();
      const control = fresh();
      try {
        strict.equal(fs.fstatSync(input).size, entry.bytes);
        let pending = entry.bytes / 8;
        if (index < 4) strict.equal(pending, ids.development[index]);
        while (pending) {
          const history = index >= 4 && seen < 5000000;
          const n = Math.min(
            pending,
            packet.length,
            history ? 5000000 - seen : Infinity,
          );
          load(input, body, 8 * n);
          const raw = body.subarray(0, 8 * n);
          sha.update(raw);
          if (index < 4) compare(raw, null, 0, n, control);
          else {
            if (history) {
              first.update(raw);
              compare(raw, null, 0, n, training);
            } else {
              load(spool, packet, n);
              compare(raw, packet, 0, n, null);
              used += n;
            }
            seen += n;
          }
          pending -= n;
        }
        strict.equal(fs.readSync(input, body, 0, 1, null), 0);
        strict.equal(sha.digest("hex"), entry.sha256);
        if (index < 4)
          strict.deepEqual(
            histogram(control),
            frozen.development_counts[index],
          );
      } finally {
        fs.closeSync(input);
      }
    }
    strict.equal(fs.readSync(spool, packet, 0, 1, null), 0);
  } finally {
    fs.closeSync(spool);
  }
  strict.equal(first.digest("hex"), ids.training_sha256);
  strict.deepEqual(training, ids.table_s2);
  strict.deepEqual(histogram(training), frozen.history);
  strict.equal(used, 55110210);
  strict.equal(seen, 60110210);
  console.log(
    "Independent reader checked the 14 files, Table S2 and every transformed test slot.",
  );
}
function selftest() {
  const raw = Buffer.alloc(16 * 8);
  const packed = Buffer.alloc(16);
  for (let i = 0; i < 16; i++) {
    let x = i & 1,
      y = (i >> 1) & 1,
      a = (i >> 2) & 1,
      b = (i >> 3) & 1;
    raw.writeUInt16LE(x + 1, i * 8);
    raw.writeUInt16LE(y + 1, i * 8 + 2);
    raw.writeUInt16LE(a * 8193, i * 8 + 4);
    raw.writeUInt16LE(b * 128, i * 8 + 6);
    packed[i] = x + 2 + 4 * (y ^ 1) + 8 * a + 48 * b;
  }
  const counts = fresh();
  compare(raw, packed, 0, 16, counts);
  strict.deepEqual(counts.flat(), Array(16).fill(1));
  for (let i = 0; i < 8; i++) {
    const corrupt = Buffer.from(packed);
    corrupt[2] ^= 1 << i;
    strict.throws(() => compare(raw, corrupt, 0, 16, null));
  }
  const bad = Buffer.from(raw);
  bad.writeUInt16LE(3, 0);
  strict.throws(() => compare(bad, packed, 0, 16, null));
  strict.throws(() => compare(raw.subarray(0, 127), packed, 0, 16, null));
  console.log("All 16 original symbols and invalid packed bits checked.");
}
if (process.argv.length === 3 && process.argv[2] === "--test") selftest();
else if (process.argv.length === 4) check(process.argv[2], process.argv[3]);
else throw Error("Pass the recording folder and packed spool, or --test.");
