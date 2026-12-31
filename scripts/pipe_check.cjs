// Adapt a strict nonseekable packet prefix to the independent browser reader.
"use strict";
const fs = require("node:fs");
const { webcrypto } = require("node:crypto");
if (!globalThis.crypto) globalThis.crypto = webcrypto;
const reader = require("../inspector/engine.js");

function metadata(file, max) {
  const stat = fs.statSync(file);
  if (!stat.isFile() || stat.size > max) throw Error("Metadata limits");
  const raw = fs.readFileSync(file);
  if (raw.length !== stat.size) throw Error("Changed metadata");
  return reader.decode(raw);
}

async function check([plan, trace, receipt, pin, ...rest]) {
  if (!pin || rest.length) throw Error("Supply PLAN TRACE CERTIFICATE PIN and a packed prefix on stdin");
  let consumed = 0;
  const verified = await reader.verify({
    planText: metadata(plan, reader.limits.record),
    traceText: metadata(trace, reader.limits.trace),
    certificateText: metadata(receipt, reader.limits.record),
    pin,
    readRaw: async (offset, length) => {
      if (offset !== consumed) throw Error("Nonsequential read");
      const block = Buffer.alloc(length);
      let i = 0;
      while (i < length) {
        const count = fs.readSync(0, block, i, length - i, null);
        if (!count) throw Error("Truncated packet");
        i += count;
      }
      consumed += length;
      return block;
    },
  });
  if (BigInt(consumed) !== verified.certificate.consumed ||
      fs.readSync(0, Buffer.alloc(1), 0, 1, null) !== 0)
    throw Error("Unexpected prefix extent");
}
check(process.argv.slice(2)).catch((error) => {
  console.error("REJECTED", error.message);
  process.exitCode = 1;
});
