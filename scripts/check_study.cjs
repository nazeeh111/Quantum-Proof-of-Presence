/* Exercise the bundled study controls on deterministic stand-ins. This checks
   code, data and event handling. A browser's layout is outside this test. */
"use strict";
const fs = require("node:fs");
const assert = require("node:assert/strict");
const path = require("node:path");
const crypto = require("node:crypto");
const vm = require("node:vm");
const html = fs.readFileSync(process.argv[2] || "output/delivery.html", "utf8");
const preview = process.argv[3];
const code = html.split("<script>")[1].split("</script>")[0];
const css = html.split("<style>")[1].split("</style>")[0];
for (const [tag, s] of [
  ["script", code],
  ["style", css],
]) {
  const h = crypto.createHash("sha256").update(s).digest("base64");
  assert.ok(html.includes(tag + "-src 'sha256-" + h + "'"));
}
const dataText = code.split("\n")[1];
assert.equal(dataText.startsWith("const DATA="), true);
const DATA = JSON.parse(dataText.slice(11, -1));
const own =
  fs.readFileSync(path.resolve(__dirname, "../study/projection.js"), "utf8") +
  "\n" +
  fs.readFileSync(path.resolve(__dirname, "../study/curves.js"), "utf8");
assert.equal(code, '"use strict";\n' + dataText + "\n" + own);
assert.equal(
  css,
  fs.readFileSync(path.resolve(__dirname, "../study/style.css"), "utf8"),
);

function control() {
  return {
    children: [],
    attrs: {},
    handlers: {},
    textContent: "",
    clientWidth: 752,
    hidden: false,
    checked: false,
    value: "",
    setAttribute(k, v) {
      this.attrs[k] = v;
    },
    addEventListener(k, f) {
      this.handlers[k] = f;
    },
    replaceChildren(...v) {
      this.children = v;
    },
    append(...v) {
      this.children.push(...v);
    },
    getBoundingClientRect() {
      return { left: 11, width: this.clientWidth };
    },
    emit(k, v) {
      if (v !== undefined) this.value = v;
      this.handlers[k]();
    },
  };
}
const elements = new Map(
  Array.from(html.matchAll(/\sid="([^"]+)"/g), (m) => [m[1], control()]),
);
function el(id) {
  assert.ok(elements.has(id), id);
  return elements.get(id);
}
el("law").value = "shift";
el("candidate").value = "completed";
el("regime").value = "reference";
el("prep").value = "cold";
el("penalty").value = "100";
el("shortfall").value = "0";
el("refinement").value = "registered";
const world = vm.createContext({
  window: control(),
  document: { getElementById: el, createElement: control },
});
vm.runInContext(code, world);
function svg(name) {
  const v = el("graph").innerHTML;
  assert.ok(v.startsWith("<svg "));
  assert.ok(!/NaN|undefined|Infinity|<script|<foreignObject/.test(v));
  for (const m of v.matchAll(/H([\d.]+)/g))
    assert.ok(Number(m[1]) <= el("graph").clientWidth - 15);
  if (name && preview) fs.writeFileSync(path.join(preview, name + ".svg"), v);
}
function target() {
  for (const side of ["A", "B"]) {
    const s = el("detail" + side).textContent;
    assert.ok(/^\[(0|1)\.[0-9]{9}, (0|1)\.[0-9]{9}\]/.test(s), s);
  }
}
const ns = 1e9;
let steps = 0,
  contrasts = 0,
  coverages = 0;
function timing(record, label) {
  const costs = label
    .split(" minus ")
    .reverse()
    .map((a) => record.arms[a].complete_pair_costs);
  const table = el("timingRows").children;
  const n = record.complete_pairs;
  for (const [i, c] of costs.entries()) {
    const fields = Object.values(c.stage_totals_ns || {});
    assert.equal(table.length, fields.length + 1);
    const total = fields.reduce((a, b) => a + b, 0);
    assert.equal(total, c.elapsed_ns?.sum || 0);
    assert.equal(
      table.at(-1).children[i + 1].textContent,
      n ? (total / n / ns).toFixed(4) : "—",
    );
    const expected = fields.map((v) => (v / n / ns).toFixed(4)).sort();
    assert.deepEqual(
      Array.from(
        table.slice(0, -1),
        (r) => r.children[i + 1].textContent,
      ).sort(),
      expected,
    );
  }
}
assert.equal(el("coverage").value, "seven");
for (const [panel, record] of Object.entries(DATA.panels)) {
  el("panel").emit("change", panel);
  svg(panel);
  const planned = {
    serial: 120,
    cold: 930,
    "paired-delivery": 240,
    "native-rate": 600,
    triples: 240,
  }[panel];
  const largest = Math.max(
    ...Object.values(DATA.curves[panel]).map((a) => a.at(-1)[0] / ns),
  );
  const grid = largest > 1000 ? 300 : 30;
  const focus =
    record.march && Math.ceil(largest / grid) * grid <= planned
      ? null
      : planned;
  assert.equal(el("tailBox").hidden, !focus);
  if (focus) {
    assert.equal(Number(el("time").max), focus);
    assert.match(el("units").textContent, /All requests count/);
    const snapshot = ["valueA", "valueB", "finding", "evidence"].map(
      (id) => el(id).textContent,
    );
    el("tail").checked = true;
    el("tail").emit("change");
    assert.deepEqual(
      ["valueA", "valueB", "finding", "evidence"].map(
        (id) => el(id).textContent,
      ),
      snapshot,
    );
    const end = Number(el("time").max);
    assert.ok(end > focus);
    el("time").emit("input", String(end));
    for (const curve of Object.values(DATA.curves[panel]))
      assert.ok(curve.at(-1)[0] <= end * ns);
    svg(panel + "-full");
    el("tail").checked = false;
    el("tail").emit("change");
    assert.equal(Number(el("time").value), focus);
  }
  assert.equal(el("rows").children.length, Object.keys(record.arms).length);
  assert.equal(
    el("pair").children.length,
    Object.keys(record.contrasts).length,
  );
  for (const [a, row] of Object.entries(record.arms)) {
    const curve = DATA.curves[panel][a];
    let x = -1,
      lo = 0,
      hi = 0;
    for (const [t, l, u] of curve) {
      assert.ok(
        Number.isSafeInteger(t) &&
          x < t &&
          lo <= l &&
          hi <= u &&
          l <= u &&
          u <= record.n,
      );
      x = t;
      lo = l;
      hi = u;
      steps++;
    }
    assert.equal(lo, row.crossings);
    assert.equal(hi, row.crossings + row.unresolved);
    const rank = Math.ceil((record.n * 3909) / 4000);
    assert.deepEqual(
      row.target_acceptance_ns,
      [2, 1].map((i) => curve.find((v) => v[i] >= rank)?.[0] ?? null),
    );
    assert.equal(row.crossings + row.timeouts + row.unresolved, record.n);
  }
  for (const label of Object.keys(record.contrasts)) {
    contrasts++;
    el("pair").emit("change", label);
    timing(record, label);
    if (record.march) {
      assert.ok(el("coverageBox").hidden && el("allocation").hidden);
      assert.match(
        el("finding").textContent,
        record.march.qualified ? /criterion met/ : /criterion missed/,
      );
      assert.ok(
        el("finding").textContent.includes(record.march.misses + " joint"),
      );
      assert.equal(Number(el("time").step), 1);
      assert.doesNotMatch(
        el("evidence").textContent + el("overlap").textContent,
        /undefined|null|NaN/,
      );
      const pair = record.contrasts[label];
      assert.equal(
        pair.certain_leads + pair.certain_losses + pair.overlap + pair.unknown,
        record.n,
      );
      const r = label.split(" minus ").reverse();
      for (const [j, k] of r.entries()) {
        const b = record.arms[k].band_ppm;
        assert.equal(b.length, panel === "native-rate" ? 601 : 301);
        for (const t of [0, panel === "native-rate" ? 390 : 160]) {
          el("time").emit("input", String(t));
          for (const p of b[t])
            assert.ok(
              el(j ? "detailB" : "detailA").textContent.includes(
                (p / 10000).toFixed(4) + "%",
              ),
            );
        }
      }
      if (panel === "triples") {
        assert.equal(record.n, 396);
        assert.equal(record.rank, 387);
        assert.equal(record.march.misses, 4);
        assert.equal(record.march.qualified, false);
        assert.equal(pair.unknown, 3);
        if (r[1] === "paper_stop") {
          assert.equal(pair.certain_leads, 393);
          assert.match(el("evidence").textContent, /393 comparisons/);
        } else {
          assert.deepEqual(
            [pair.certain_leads, pair.certain_losses, pair.overlap],
            [94, 185, 114],
          );
        }
      }
      if (panel === "paired-delivery") {
        assert.match(el("evidence").textContent, /278 comparisons/);
        assert.match(el("evidence").textContent, /18\.337 s/);
        assert.match(el("evidence").textContent, /25\.950 – 33\.523 s/);
        assert.match(el("detailA").textContent, /92\.3027%/);
      }
    }
    if (!el("coverageBox").hidden) {
      const before = [el("time").value, el("graph").innerHTML];
      const scopes =
        panel === "serial"
          ? ["registered", "seven"]
          : panel === "signed"
            ? ["registered", "six", "seven"]
            : ["registered", "five", "six", "seven"];
      assert.equal(el("coverage").children.length, scopes.length);
      for (const v of scopes) {
        coverages++;
        el("coverage").emit("change", v);
        assert.equal(el("coverage").value, v);
        assert.deepEqual([el("time").value, el("graph").innerHTML], before);
        assert.equal(el("allocation").hidden, false);
        assert.match(
          el("allocation").textContent,
          v === "registered"
            ? /65%/
            : v === "six"
              ? /930/
              : v === "seven"
                ? /1,348/
                : /734/,
        );
        assert.doesNotMatch(
          el("finding").textContent + el("evidence").textContent,
          /undefined|null|NaN/,
        );
        if (panel === "service_endpoint" && record.n === 608) {
          assert.match(
            el("finding").textContent,
            v === "registered"
              ? /above 20%/
              : v === "five"
                ? /Strict ordering/
                : /inconclusive/,
          );
        }
        if (panel === "signed" || panel === "serial") {
          const dest = v === "registered" ? DATA.tests[panel] : DATA[v][panel];
          const c = dest.comparisons[label];
          assert.equal(
            el("finding").textContent.includes("do not establish"),
            panel === "signed" ? !c.qualifies : c.strict_lead_ms == null,
          );
          assert.equal(
            el("evidence").textContent.includes("majority test passed"),
            c.majority,
          );
        }
      }
    } else {
      assert.ok(el("allocation").hidden);
    }
    for (const side of ["A", "B"])
      assert.ok(el("name" + side).textContent.length);
    for (const x of [0, Number(el("time").max) / 2, Number(el("time").max)]) {
      el("time").emit("input", String(x));
      svg();
      const selected = label.split(" minus ").reverse();
      for (const [i, v] of selected.entries()) {
        const data = DATA.curves[panel][v]
          .filter((e) => e[0] <= Math.round(x * ns))
          .at(-1);
        const [l, h] = data.slice(1);
        assert.equal(
          el(i ? "valueB" : "valueA").textContent,
          (l === h ? String(l) : l + " – " + h) + " / " + record.n,
        );
      }
    }
  }
}
for (const key of ["base", "shift"]) {
  el("law").value = key;
  for (const view of ["lead", "passage"]) {
    el(view).emit("click");
    assert.ok(el("tailBox").hidden);
    assert.ok(el("tableBox").hidden && el("picker").hidden);
    assert.ok(el("coverageBox").hidden && el("allocation").hidden);
    svg(view + "-" + key);
    for (const s of view === "lead"
      ? [0, 25, 26, 27, 42, 72]
      : [0, 1, 172, 173, 214, 215, 240]) {
      el("time").emit("input", String(s));
      svg();
      target();
      const keys = view === "lead" ? ["both", "credit"] : ["T", "R"];
      for (const [i, k] of keys.entries()) {
        const [l, u] = DATA.model[key][s][k];
        const verdict =
          l >= 977250000
            ? "Meets target"
            : u < 977250000
              ? "Below target"
              : "Unresolved";
        assert.ok(el(i ? "detailB" : "detailA").textContent.endsWith(verdict));
      }
    }
    el("zoom").checked = true;
    el("zoom").emit("change");
    el("graph").clientWidth = 295;
    world.window.emit("resize");
    svg(view + "-narrow");
    el("graph").handlers.pointerdown({ clientX: 61 });
    assert.equal(Number(el("time").value), 0);
    el("graph").clientWidth = 752;
    el("jumps").children[1].emit("click");
    assert.ok(Number(el("time").value) > 0);
    el("law").emit("change", key);
    svg();
    if (view === "lead") {
      assert.equal(el("fullBox").hidden, false);
      el("full").checked = true;
      el("full").emit("change");
      assert.equal(el("time").max, "240");
      el("time").emit("input", "240");
      target();
      svg("all-" + key);
      el("full").checked = false;
      el("full").emit("change");
      assert.equal(el("time").value, "72");
    }
  }
}
el("queues").emit("click");
assert.ok(
  el("lawBox").hidden && !el("sampleBox").hidden && el("picker").hidden,
);
assert.equal(el("sample").children.length, 4);
for (const phase of ["registered", "later"]) {
  el("refinement").emit("change", phase);
  for (let j = 0; j < 4; j++) {
    el("sample").emit("change", String(j));
    assert.equal(Number(el("time").max), 60000);
    assert.equal(Number(el("time").step), 500);
    svg("grouped-" + phase + "-" + j);
    if (j === 3) assert.equal(Number(el("time").value), 16000);
    assert.ok(
      el("evidence").textContent.includes(
        phase === "later" ? "99.9997903%" : "99.9803632%",
      ),
    );
    for (let u = 0; u <= 60000; u += 500) {
      el("time").emit("input", String(u));
      target();
      for (const [i, v] of ["averaged", "setting"].entries()) {
        const bounds =
          u === 0
            ? [0, 0]
            : j === 3 && i === 1 && u === 16000 && phase === "later"
              ? DATA.queues.refined.cdf
              : DATA.queues.batches[j].arms[v].first_ppb[u / 500 - 1];
        assert.ok(
          el(i ? "detailB" : "detailA").textContent.startsWith(
            "[" + bounds.map((x) => (x / ns).toFixed(9)).join(", ") + "]",
          ),
        );
      }
    }
  }
}
el("time").emit("input", "16000");
assert.match(el("detailB").textContent, /Below target/);
assert.match(el("finding").textContent, /13,000 vs 16,500/);
el("refinement").emit("change", "registered");
assert.equal(Number(el("time").value), 16000);
assert.match(el("detailB").textContent, /Unresolved/);
assert.match(el("finding").textContent, /13,000 vs 16,000–16,500/);
el("projection").emit("click");
assert.ok(
  !el("projectionBox").hidden && el("picker").hidden && el("tableBox").hidden,
);
assert.equal(el("projection").attrs["aria-pressed"], "true");
for (const [caseName, mode, key, factor, h = 0] of [
  ["reference", "cold", "completed", 100],
  ["drift", "ready", "range_adapt", 50],
  ["stress", "share", "range_fixed", 200],
  ["reference", "ready", "constant_ns_tuned", 0],
  ["reference", "cold", "completed", 300],
  ...Array.from({ length: 7 }, (_, h) =>
    [0, 100, 200].map((s) => ["reference", "cold", "completed", s, h]),
  ).flat(),
]) {
  el("regime").value = caseName;
  el("prep").value = mode;
  el("candidate").value = key;
  el("penalty").value = String(factor);
  el("prep").emit("change");
  el("shortfall").emit("change", String(h));
  const offset = mode === "cold" ? 600 : 0;
  assert.equal(Number(el("time").min), offset);
  assert.ok(el("coverageBox").hidden && !el("allocation").hidden);
  assert.doesNotMatch(
    el("evidence").textContent + el("allocation").textContent,
    /undefined|NaN/,
  );
  const projection = DATA.transfer,
    state = projection.cases[caseName][mode];
  const { n } = projection;
  const lag = (a) =>
    projection.delays[a].map((_, i) => {
      const x = projection.delays[a][i + (a === "completed" ? h : 0)];
      return x == null ? null : Math.ceil((x * factor) / 100);
    });
  for (const second of [
    offset,
    offset + 125,
    offset + 150,
    offset + 190,
    offset + 260,
  ]) {
    el("time").emit("input", String(second));
    for (const [a, s, d] of [
      [key, "A", "completed"],
      ["paper_stop", "B", "paper_stop"],
    ]) {
      const hits = state[a].hits;
      const costs = lag(d);
      let low = 0,
        high = n * costs.length;
      for (const [i, v] of costs.entries()) {
        const tally =
          v == null
            ? 0
            : hits.filter(([t]) => t + v <= second * ns).at(-1)?.[1] || 0;
        low = Math.max(low, costs.length * tally - (costs.length - i - 1) * n);
        high = Math.min(high, costs.length * tally + i * n);
      }
      const shown = Array.from(
        new Set(
          [low, high].map(
            (v) => (100 * (v / (n * costs.length))).toFixed(2) + "%",
          ),
        ),
      ).join(" – ");
      assert.equal(el("value" + s).textContent, shown);
    }
  }
  const req = state["vs_stop." + key].ranks;
  const paired = lag("completed").reverse();
  const ok = req.some(
    (r, i) => r[2] !== null && paired[i] !== null && r[2] + paired[i] < 0,
  );
  assert.equal(el("finding").textContent.includes("at least"), ok);
  if (
    caseName === "reference" &&
    mode === "cold" &&
    key === "completed" &&
    [0, 100, 200].includes(factor)
  ) {
    const lower = {
      0: ["41.844", "40.844", "40.839", "38.847"],
      100: ["25.446", "23.441", "12.656"],
      200: ["12.046", "8.036"],
    }[factor];
    assert.equal(ok, h < lower.length);
    if (ok) assert.ok(el("finding").textContent.includes(lower[h]));
  }
  el("graph").clientWidth = 295;
  world.window.emit("resize");
  svg("projection-" + caseName + "-" + factor + "-" + h);
  el("graph").handlers.pointerdown({ clientX: 61 });
  assert.equal(Number(el("time").value), offset);
  el("graph").clientWidth = 752;
  if (!el("tailBox").hidden) {
    el("tail").checked = true;
    el("tail").emit("change");
    assert.equal(Number(el("time").min), 0);
    el("tail").checked = false;
    el("tail").emit("change");
  }
}
el("measured").emit("click");
assert.ok(!el("tableBox").hidden && el("lawBox").hidden);
console.log(
  "Verified packaged controls,",
  steps,
  "measured steps and",
  contrasts,
  "contrasts and",
  coverages,
  "inference settings",
);
