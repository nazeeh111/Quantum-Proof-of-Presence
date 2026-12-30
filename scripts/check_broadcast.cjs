// Recount each step and exercise the actual bundled controls without a browser.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const crypto = require("node:crypto");
const path = require("node:path");
const vm = require("node:vm");
const html = fs.readFileSync(process.argv[2] || "output/broadcast.html", "utf8");
const body = tag => html.split("<" + tag + ">")[1].split("</" + tag + ">")[0];
const code = body("script");
for (const tag of ["script", "style"]) {
  const hash = crypto.createHash("sha256").update(body(tag)).digest("base64");
  assert.ok(html.includes(tag + "-src 'sha256-" + hash + "'"));
}
assert.ok(html.includes("default-src 'none'"));
const source = suffix => fs.readFileSync(path.resolve(__dirname, "../study/broadcast." + suffix), "utf8");
const line = code.split("\n")[1];
assert.equal(code, '"use strict";\n' + line + "\n" + source("js"));
assert.equal(body("style"), source("css"));
const data = JSON.parse(line.slice(11, -1));
const nodes = {};
let width = 710;
function element(tag) {
  return {
    tag, attrs:{}, handlers:{}, children:[], value:"", textContent:"", hidden:false,
    setAttribute(k,v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k]; },
    append(...a) { this.children.push(...a); },
    replaceChildren(...a) { this.children = a; },
    getBoundingClientRect() { return {width, left:12}; },
    addEventListener(k,fn) { this.handlers[k] = fn; },
  };
}
for (const [,tag,id] of html.split("<script>")[0].matchAll(/<(\w+)[^>]*? id="([\w-]+)"/g)) {
  assert.equal(nodes[id], undefined);
  nodes[id] = element(tag);
}
nodes.mode.value = "host";
nodes.zoom.value = "240";
const context = vm.createContext({
  window:element("window"), document:{
    getElementById:id => nodes[id],
    createElement:element, createElementNS:(_, tag) => element(tag),
  },
});
vm.runInContext(code, context, {filename:"broadcast.js", timeout:5000});
const txt = id => nodes[id].textContent;
const change = (id, value, type = "change") => {
  nodes[id].value = String(value);
  nodes[id].handlers[type]({});
};
const click = id => nodes[id].handlers.click({});
const sec = t => (t / 1e9).toFixed(9).replace(/0+$/, "").replace(/\.$/, "");
const scale = 50000000;
const tick = (a, j) => a[0][data.clocks.indexOf(j)];
assert.deepEqual(data.methods, ["predict","delayed","symmetric","locked","untuned","always_directed","cover",
  "paper_endpoint","paper_stop","constant_ns_tuned","range_adapt","range_fixed"]);
assert.deepEqual(data.stages, ["ready","wait","decode","pilot","score","check","return"]);
assert.equal(txt("aCount"), "320 / 320");
assert.equal(txt("bCount"), "0 / 320");
assert.ok(txt("command").includes("960aafae32df5bfd8fe965b3aa996258233a5da7979d3c6a2bf83b846ac2dda5"));
assert.equal(nodes.rows.children[0].children[1].textContent, "20.650348729 s");
assert.equal(nodes.rows.children[1].children[1].textContent, "191.429855 s");
assert.equal(data.host.length, 320);
assert.equal(data.cases.finite.rows.length, 320);
assert.equal(data.pilots.fog.rows.length, 64);
assert.equal(data.pilots.finite.rows.length, 64);

let steps = 0, checks = 0, studies = 0;
function series(rows) {
  studies++;
  const n = rows.length;
  const points = new Set([0,240e9]);
  const rank = Math.ceil(n * 97725 / 100000);
  for (const j of [0,1]) {
    const good = rows.map(r => r[j]).filter(t => t > 0).sort((a,b) => a-b);
    const target = good[rank-1];
    const cells = nodes.rows.children[j].children;
    assert.equal(cells[1].textContent, target ? sec(target) + " s" : "Unreached");
    assert.equal(cells[2].textContent, String(n - good.length));
    for (const t of new Set(good)) { points.add(t); points.add(t-1); steps++; }
  }
  for (const t of [...points].sort((a,b) => a-b)) {
    const a = rows.filter(row => row[0] && row[0] <= t).length;
    const b = rows.filter(row => row[1] && row[1] <= t).length;
    const both = rows.filter(row => row[0] && row[1] && Math.max(...row) <= t).length;
    change("seconds", sec(t));
    assert.equal(txt("aCount"), a + " / " + n);
    assert.equal(txt("bCount"), b + " / " + n);
    assert.ok(txt("together").includes(both + " for both, " + (a-both) + " for the first rule only, " +
      (b-both) + " for the second only and " + (n-a-b+both) + " for neither."));
    assert.equal(nodes.seconds.value, sec(t));
    if (nodes.mode.value === "slots") {
      assert.equal(txt("instruction"), "./memory-check --case " + nodes.case.value + " --at " + sec(t));
    }
    checks++;
  }
  const paths = nodes.graph.children.filter(e => e.tag === "path");
  assert.equal(paths.length, 2);
  for (const [j, item] of paths.entries()) {
    const jumps = new Set(rows.map(r => r[j]).filter(t => t > 0));
    assert.equal(item.attrs.d.split("V").length-1, jumps.size);
    assert.doesNotMatch(item.attrs.d, /NaN|Infinity/);
    const heights = [...item.attrs.d.matchAll(/V([0-9.]+)/g)].map(v => Number(v[1]));
    const at = [...jumps].sort((a,b) => a-b);
    for (const [k, t] of at.entries()) {
      const hits = rows.filter(r => r[j] > 0 && r[j] <= t).length;
      assert.ok(Math.abs(heights[k] - (241 - 209*hits/n)) <= .000051);
    }
  }
}

for (const key of ["hi","cold","share20","warm"]) {
  change("case", key);
  series(data.host.map(j => [tick(j, key), tick(j, "oracle_lo")]));
}
for (const [i, job] of data.host.entries()) {
  const id = i+10000, dir = "sample-" + id;
  change("job", id);
  assert.equal(txt("quick"), "./memory-check --replay " + id);
  assert.equal(txt("command"), "./memory-check --replay " + id + " --export " + dir +
    " &&\npython3 -IBS memory_check.py " + dir + "/plan.json " + dir + "/prefix.bin " +
    dir + "/certificate.json --require-crossing --pin " + job[2][0]);
  assert.deepEqual(nodes.digests.children.filter(el => el.tag === "dd").map(el => el.textContent), job[2]);
  const total = nodes.contributions.children.reduce((n,row) => n + Math.round(Number(row.children[1].textContent)*1e9), 0);
  assert.equal(total, tick(job, "cold"));
  assert.equal(txt("total"), sec(total));
}
change("job", "10320");
assert.equal(nodes.job.value, "10319");
click("ranked");
const selected = () => data.host[Number(nodes.job.value) - 10000];
assert.equal(tick(selected(), "hi"), 20650348729);
click("closest");
assert.equal(tick(selected(), "oracle_lo") - tick(selected(), "hi"), 71342400505);
click("last");
assert.equal(tick(selected(), "hi"), Math.max(...data.host.map(j => tick(j, "hi"))));
change("mode","slots");
assert.ok(nodes.request.hidden && !nodes.other.hidden);
for (const [key, spec] of Object.entries(data.cases)) {
  change("case", key);
  for (const [j, name] of data.methods.entries()) {
    if (!j) continue;
    change("arm", name);
    series(spec.rows.map(r => [r[0]*scale, r[j]*scale]));
    assert.equal(txt("instruction"), "./memory-check --case " + key + " --at 240");
  }
}
change("case","white");
assert.ok(nodes.earlier.disabled && nodes.later.disabled);
change("mode","pairs");
assert.equal(nodes.case.value, "fog");
assert.equal(txt("aCount"),"64 / 64");
assert.equal(txt("bCount"),"0 / 64");
assert.equal(nodes.seconds.value, "66.8");
for (const [key,spec] of Object.entries(data.pilots)) {
  change("case",key);
  for (const j of [1,2,3,4]) {
    change("arm",j);
    series(spec.rows.map(r => [r[0]*scale, r[j]*scale]));
  }
}
click("reset");
assert.equal(nodes.job.value, "10000");
assert.equal(nodes.mode.value, "host");
assert.ok(!nodes.request.hidden && nodes.other.hidden);
for (const bad of ["", "12s", "1.0000000001", "-1", "1e6", "241", "NaN"]) {
  change("seconds",bad);
  assert.equal(nodes.seconds.value, "64");
}
change("seconds", "20.650348728");
assert.equal(txt("aCount"),"312 / 320");
click("later");
assert.equal(nodes.seconds.value,"20.650348729");
click("earlier");
assert.equal(txt("aCount"),"312 / 320");
change("cursor", "20","input");
assert.equal(txt("aCount"),"308 / 320");
for (const w of [248, 298, 480, 974]) {
  width = w;
  context.window.handlers.resize();
  assert.ok(nodes.graph.attrs.viewBox.startsWith("0 0 " + w + " "));
  for (const span of [5, 15, 90, 240]) {
    change("zoom", span);
    nodes.graph.handlers.click({clientX:width+12});
    assert.equal(nodes.seconds.value,String(span));
    nodes.graph.handlers.click({clientX:12});
    assert.equal(nodes.seconds.value,"0");
    nodes.cursor.handlers.keydown({key:"ArrowRight", preventDefault(){}});
    assert.equal(nodes.seconds.value,"0.05");
  }
}
click("preset");
assert.equal(nodes.seconds.value,"64");
click("end");
assert.equal(nodes.seconds.value,"240");
assert.equal(studies,78);
console.log("Checked", studies, "comparisons,", steps, "series steps,", checks,
            "deadline lookups and all 320 replay commands.");
