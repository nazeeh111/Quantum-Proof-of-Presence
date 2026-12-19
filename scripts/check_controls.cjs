/* Test the shipped script with simple stand-ins for controls. This checks UI state
   and downloads, not browser layout, accessibility or CSP enforcement. */
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const { webcrypto } = require("node:crypto");
const { Blob } = require("node:buffer");
const target = fs.readFileSync("output/inspector.html", "utf8");
const script = target.split("<script>")[1].split("</script>")[0];
const sample = JSON.parse(script.split("const EXAMPLES=")[1].split(";\n")[0]);
const downloads = new Map();
function field() {
  const listeners = {};
  return {
    clientWidth: 810,
    children: [],
    attrs: {},
    files: [],
    setAttribute(k, v) {
      this.attrs[k] = v;
    },
    toggleAttribute(k, v) {
      this.attrs[k] = v;
    },
    addEventListener(k, fn) {
      listeners[k] = fn;
    },
    replaceChildren(...args) {
      this.children = args;
    },
    append(...args) {
      this.children.push(...args);
    },
    showModal() {
      this.open = true;
    },
    focus() {},
    remove() {},
    close() {
      this.open = false;
      listeners.close();
    },
    click() {
      if (this.download) downloads.set(this.download, this.href);
      return this.onclick?.() || listeners.click?.();
    },
  };
}
async function main() {
  const ids = new Map(Array.from(target.matchAll(/ id="(\w+)"/g), (m) => [m[1], field()]));
  function el(k) {
    assert(ids.has(k), "missing id " + k);
    return ids.get(k);
  }
  const context = {
    crypto: webcrypto,
    Blob,
    AbortController,
    TextEncoder,
    TextDecoder,
    URL: { createObjectURL: (blob) => blob, revokeObjectURL() {} },
    setTimeout,
    window: { addEventListener() {} },
    document: { getElementById: el, body: field(), createElement: field },
  };
  vm.runInNewContext(script, context, { codeGeneration: { strings: false, wasm: false } });
  for (const [key, end, outcome] of [
    ["transfer", 23, "crossing"],
    ["timeout", 240, "Timeout"],
    ["model", 122, "crossing"],
  ]) {
    await el(key).click();
    assert(el("status").hidden && !el("record").hidden);
    assert(el("headline").textContent.includes(outcome));
    assert.equal(el("look").max, end);
    assert.equal(el("bodyCounts").children.length, 4);
    assert.equal(el("assumptions").children.length, 9);
    assert(el("cone").innerHTML.includes("<path"));
    assert(el("last").disabled);
    el("back").click();
    assert.equal(el("look").value, end - 1);
    el("look").oninput({ target: { value: "1" } });
    assert(el("back").disabled);
    el("forward").click();
    assert.equal(el("look").value, 2);
    el("last").click();
    el("gross").checked = true;
    el("gross").onchange();
    assert(!el("rawKey").hidden);
    for (const test of ["budget", "plan", "row", "look"]) {
      el("mutate").value = test;
      await el("breakIt").click();
      assert.match(el("failure").textContent, /^Rejected\./);
    }
    for (const type of ["Plan", "Trace", "Cert", "CSV"]) el("download" + type).click();
    assert.equal(await downloads.get("plan.json").text(), sample[key].planText);
    assert.equal(await downloads.get("certificate.json").text(), sample[key].certificateText);
    assert.equal(await downloads.get("trace.jsonl").text(), sample[key].traceText);
    const rows = (await downloads.get("block-ledger.csv").text()).trim().split("\n");
    assert.equal(rows.length, end + 1);
    assert(rows.every((v) => v.split(",").length === 10));
    const c = JSON.parse(sample[key].certificateText);
    assert.equal(rows.at(-1).split(",")[2], String(c.consumed));
  }
  el("openFiles").click();
  assert(el("files").open);
  for (const [id, key] of [
    ["planFile", "planText"],
    ["traceFile", "traceText"],
    ["certFile", "certificateText"],
  ])
    el(id).files = [new Blob([sample.transfer[key]])];
  const submit = () => el("load").onsubmit({ preventDefault() {} });
  el("pin").value = "0".repeat(64);
  await submit();
  assert.match(el("progress").textContent, /Rejected/);
  assert(el("files").open && el("custom").hidden);
  el("pin").value = sample.transfer.pin;
  const pending = submit();
  el("load").oninput();
  await pending;
  assert(el("files").open && el("custom").hidden);
  await submit();
  assert(!el("files").open && !el("custom").hidden);
  assert.equal(el("custom").attrs["aria-pressed"], "true");
  assert(el("try").hidden);
  assert.equal(el("look").max, 23);
  await el("model").click();
  await el("custom").click();
  assert.equal(el("look").max, 23);
  if (process.argv.includes("--endpoints")) {
    const inputs = JSON.parse(fs.readFileSync(0, "utf8"));
    assert.equal(inputs.length, 2);
    for (const [i, item] of inputs.entries()) {
      el("openFiles").click();
      for (const [id, key] of [
        ["planFile", "planText"],
        ["traceFile", "traceText"],
        ["certFile", "certificateText"],
      ])
        el(id).files = [new Blob([item[key]])];
      el("pin").value = item.pin;
      await submit();
      assert(!el("files").open);
      assert.match(el("headline").textContent, /Timeout/);
      assert.equal(
        el("decision").textContent,
        i === 0 ? "No look at this block" : "Incomplete block · no decision",
      );
      assert(Number(el("net").textContent) > 64);
    }
  }
  el("load").onreset();
  assert(el("custom").hidden);
  console.log(
    "Inspector controls checked for three examples, 12 altered records, exports, failed pin, canceled read, import and reset.",
  );
}
main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
