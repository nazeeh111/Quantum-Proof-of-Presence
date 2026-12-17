/* Unit tests for the standalone report's numeric lookup. Requires no browser. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const script = fs.readFileSync(process.argv[2], "utf8");
const study = JSON.parse(script.split("const study=")[1].split(";\n")[0]);
const start = script.indexOf("function at("), end = script.indexOf("function draw(");
assert(start > 0 && end > start);
const at = vm.runInNewContext("(" + script.slice(start, end) + ")", {},
                             {codeGeneration: {strings: false, wasm: false}});
let curves = 0, queries = 0, unattained = 0, stress = 0;
for (const [key, group] of Object.entries(study)) {
  for (const profiles of Object.values(group.profiles)) {
    for (const {time, points, failed} of Object.values(profiles)) {
      assert.deepEqual(points[0], [0, 0, 0, 0]);
      assert.equal(at(points, Infinity)[1] + failed, group.n);
      let first = null;
      for (let i = 0; i < points.length; i++) {
        const point = points[i], t = point[0];
        if (i) {
          const prev = points[i - 1];
          assert(prev[0] < t);
          assert.deepEqual(at(points, (prev[0] + t)/2), prev);
          queries++;
        }
        assert.deepEqual(at(points, t), point);
        queries++;
        if (first === null && point[1] * 4000 >= group.n * 3909) first = t;
      }
      assert.equal(first, time);
      if (time === null) {
        unattained++;
        assert((group.n - failed) * 4000 < group.n * 3909);
      }
      if (key.endsWith("_stress")) {
        assert.equal(time, null);
        stress++;
      }
      curves++;
    }
  }
}
assert.equal(curves, 312);
assert.equal(stress, 104);
console.log("Report deadlines checked", {curves, queries, unattained, stress});
