#!/usr/bin/env node
"use strict";
const { open } = require("node:fs/promises");
const { webcrypto } = require("node:crypto");
if (!globalThis.crypto) globalThis.crypto = webcrypto;
const engine = require("./engine.js");

async function run(argv) {
  const usage =
    "node inspector/verify.cjs PLAN TRACE CERTIFICATE --pin HEX [--raw FILE] [--require-crossing] [--json]";
  if (argv.includes("--help")) {
    console.log(usage);
    return;
  }
  if (argv.length < 5) throw new Error(usage);
  const [plan, trace, cert] = argv;
  let pin,
    source,
    crossing = false,
    json = false;
  for (let i = 3; i < argv.length; i++) {
    const opt = argv[i];
    if (opt === "--pin" && !pin) pin = argv[++i];
    else if (opt === "--raw" && !source && i + 1 < argv.length) source = argv[++i];
    else if (opt === "--json") json = true;
    else if (opt === "--require-crossing") crossing = true;
    else throw new Error(usage);
  }
  async function read(path, max) {
    const h = await open(path, "r");
    try {
      const info = await h.stat();
      if (!info.isFile() || info.size > max)
        throw new Error("Expected a regular file within the documented limits");
      const bytes = await h.readFile();
      if (bytes.length !== info.size) throw new Error("File size changed");
      return engine.decode(bytes);
    } finally {
      await h.close();
    }
  }
  const planText = await read(plan, engine.limits.record);
  const traceText = await read(trace, engine.limits.trace);
  const certificateText = await read(cert, engine.limits.record);
  const raw = source ? await open(source, "r") : null;
  try {
    const readRaw = raw
      ? async (offset, n) => {
          const bytes = Buffer.alloc(n);
          let start = 0;
          while (start < n) {
            const count = (await raw.read(bytes, start, n - start, offset + start)).bytesRead;
            if (!count) break;
            start += count;
          }
          return bytes.subarray(0, start);
        }
      : null;
    const { certificate: c } = await engine.verify({
      planText,
      traceText,
      certificateText,
      pin,
      readRaw,
    });
    if (crossing && c.status !== "CROSSING") throw new Error("No crossing");
    if (json)
      console.log(
        engine.canonical({ arithmetic: "checked", certificate: c, physical: "unverified" }),
      );
    else
      console.log(
        "CHECKED",
        c.plan.evidence,
        c.status,
        String(c.consumed),
        "slots. External registration and physical premises remain unverified.",
      );
  } finally {
    if (raw) await raw.close();
  }
}

run(process.argv.slice(2)).catch((e) => {
  console.error("REJECTED", e.message);
  process.exitCode = 1;
});
