/* Deterministic README figure. Only drawing coordinates use floating point. */
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { webcrypto } = require("node:crypto");
if (!globalThis.crypto) globalThis.crypto = webcrypto;
const e = require("../inspector/engine.js");
const { bits } = require("../inspector/figures.js");
const root = path.resolve(__dirname, "..");
async function figure() {
  const html = fs.readFileSync(path.join(root, "output/inspector.html"), "utf8");
  const { model } = JSON.parse(html.split("const EXAMPLES=")[1].split(";\n")[0]);
  assert.equal(model.pin, "546fbca9e7fa3ba88aa972883158710ff1ad900ea6eaba1e129b0312e7cc8e66");
  const { certificate: c, frames } = await e.verify(model);
  const hit = frames.at(-1),
    last = frames.at(-2);
  assert.equal(c.status, "CROSSING");
  assert.equal(hit.id, 122);
  assert.equal(c.consumed, 30500000n);
  assert.equal(c.max_total_standard_robustness, 480n);
  assert.equal(c.threshold_upper_ticks, 64n * 693147180559946n);
  assert(
    Math.min(...frames.map((f) => bits(f.net))) > -50 &&
      Math.max(...frames.map((f) => bits(f.score))) < 115,
  );
  const money = (t) => bits(t).toFixed(3);
  const ink = "#14343d",
    muted = "#445e68",
    sea = "#00675b",
    line = "#ccd9db",
    orange = "#9a471f";
  const parts = [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 398" role="img" aria-labelledby="title desc">',
    '<title id="title">Why the simulated verifier stops at block 122</title>',
    '<desc id="desc">After charging the entire entanglement allowance, the score increases from ' +
      money(last.net) +
      " bits at block 121 to " +
      money(hit.net) +
      " bits at block 122. The gate is 64 bits. This example uses simulated counts.</desc>",
    '<rect x="1" y="1" width="1078" height="396" rx="16" fill="#f8fbfb" stroke="' +
      line +
      '" stroke-width="2"/>',
    '<g font-family="Helvetica Neue, Helvetica, Arial, sans-serif">',
  ];
  const add = (s) => parts.push(s);
  function label(x, y, t, sz = 17, color = ink, weight = 400, anchor = "start") {
    add(
      '<text x="' +
        x +
        '" y="' +
        y +
        '" fill="' +
        color +
        '" font-size="' +
        sz +
        '" font-weight="' +
        weight +
        '" text-anchor="' +
        anchor +
        '">' +
        t +
        "</text>",
    );
  }
  function trace(d, color, weight = 1, dash = "") {
    add(
      '<path d="' +
        d +
        '" fill="none" stroke="' +
        color +
        '" stroke-width="' +
        weight +
        '" stroke-linejoin="round"' +
        (dash ? ' stroke-dasharray="' + dash + '"' : "") +
        "/>",
    );
  }
  const x = (i) => +(75 + (590 * (i - 1)) / 121).toFixed(2);
  const y = (v) => +(326 - ((v + 50) * 230) / 165).toFixed(2);
  label(32, 42, "The first eligible crossing", 28, ink, 650);
  label(32, 71, "Simulated Bell test · evidence in bits", 18, muted);
  trace("M400 65h30", muted, 2.4, "4 3");
  label(438, 71, "Before debit", 16, muted, 500);
  trace("M545 65h30", sea, 3.5);
  label(583, 71, "After debit", 16, sea, 600);
  for (const t of [-40, 0, 40, 80]) {
    trace("M75 " + y(t) + "H665", t === 0 ? "#adbec3" : line);
    label(61, y(t) + 5, String(t).replace("-", "−"), 16, muted, 400, "end");
  }
  trace("M75 " + y(64) + "H665", orange, 2, "7 5");
  label(61, y(64) + 5, "64", 17, orange, 700, "end");
  label(80, y(64) - 8, "Gate", 16, orange, 600);
  for (const k of [1, 30, 60, 90, 122]) {
    trace("M" + x(k) + " 331v5", muted);
    label(x(k), 356, String(k), 16, muted, k === 122 ? 700 : 400, "middle");
  }
  label(370, 381, "Block number", 16, muted, 500, "middle");
  for (const [field, color, thickness, style] of [
    ["score", muted, 2.3, "4 3"],
    ["net", sea, 3.1, ""],
  ]) {
    const d = frames.map((f, j) => (j ? "H" + x(f.id) + "V" : "M75 ") + y(bits(f[field]))).join("");
    trace(d, color, thickness, style);
  }
  const end = y(bits(hit.net));
  trace("M665 " + end + "V330", sea, 1.3, "3 5");
  add(
    '<circle cx="665" cy="' + end + '" r="7" fill="' + sea + '" stroke="#f8fbfb" stroke-width="2"/>',
  );
  trace("M706 28V370", line);
  label(740, 43, "Block 122", 24, ink, 650);
  label(740, 73, "30,500,000 slots", 18, muted);
  for (const [j, title, value] of [
    [0, "Gross score", money(hit.score)],
    [1, "Full debit", "−" + money(hit.debit)],
  ]) {
    label(740, 125 + j * 36, title, 19, muted);
    label(1046, 125 + j * 36, value, 21, ink, 500, "end");
  }
  trace("M740 180H1046", line, 1.5);
  label(740, 218, "Net score", 20, sea, 650);
  label(1046, 218, money(hit.net), 27, sea, 700, "end");
  label(740, 270, "Previous block", 18, muted);
  label(1046, 270, money(last.net), 19, muted, 500, "end");
  label(740, 311, "The full 480-unit allowance applies", 17, ink);
  label(740, 334, "at every look. The threshold is", 17, ink);
  label(740, 357, "tested before display rounding.", 17, ink);
  add("</g></svg>");
  return parts.join("\n") + "\n";
}
async function main() {
  const output = path.join(root, "output", "first-crossing.svg");
  const svg = await figure();
  if (process.argv.includes("--check"))
    assert(fs.readFileSync(output, "utf8") === svg, "stale figure");
  else fs.writeFileSync(output, svg);
}
if (require.main === module)
  main().catch((e) => {
    console.error(e);
    process.exitCode = 1;
  });
module.exports = { figure };
