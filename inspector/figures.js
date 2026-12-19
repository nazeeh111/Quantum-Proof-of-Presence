/* Numeric drawing coordinates are for display only. Neither plot is used as a gate. */
"use strict";
const Charts = (() => {
  const number = (x) => Number(x.toFixed(3));
  const bits = (x) => Number(x) / 1e15 / Math.LN2;
  const path = (d, c, weight = 1, opts = "") =>
    '<path d="' +
    d +
    '" stroke="var(--' +
    c +
    ')" stroke-width="' +
    weight +
    '" fill="none" ' +
    opts +
    "/>";
  const text = (x, y, s, anchor = "middle", cls = "") =>
    '<text x="' +
    number(x) +
    '" y="' +
    number(y) +
    '" text-anchor="' +
    anchor +
    '" class="' +
    cls +
    '">' +
    s +
    "</text>";
  const dot = (x, y, r, color) =>
    '<circle cx="' +
    number(x) +
    '" cy="' +
    number(y) +
    '" r="' +
    r +
    '" fill="var(--' +
    color +
    ')"/>';
  function tick(span, n = 5) {
    const s = span / n,
      a = 10 ** Math.floor(Math.log10(s));
    return [1, 2, 2.5, 5, 10].find((v) => a * v >= s) * a;
  }

  function evidence(w, frames, threshold, index, before) {
    const W = Math.max(248, Math.round(w)),
      H = W < 520 ? 244 : 272;
    const target = bits(threshold);
    let low = 0,
      high = target;
    for (const f of frames) {
      low = Math.min(low, bits(f.net));
      high = Math.max(high, bits(before ? f.score : f.net));
    }
    const step = tick(high - low, 5);
    low = Math.floor(low / step) * step;
    high = Math.ceil(high / step) * step;
    const n = frames.length,
      L = Math.max(42, Math.ceil(String(Math.round(Math.abs(low))).length * 8 + 20));
    const R = W - 16,
      T = 24,
      B = H - 36;
    const x = (i) => (n === 1 ? (L + R) / 2 : L + ((R - L) * i) / (n - 1));
    const y = (s) => B - ((B - T) * (s - low)) / (high - low);
    let svg = text(L - 8, 12, "bits", "end");
    for (let j = low; j < high + step / 2; j += step) {
      svg += path("M" + L + " " + y(j) + "H" + R, j === 0 ? "rule" : "grid");
      svg += text(L - 8, y(j) + 4, String(number(j)), "end");
    }
    const span = Math.min(n - 1, Math.max(2, Math.floor((R - L) / 90)));
    const ticks = n === 1 ? [0] : range(span + 1).map((j) => Math.round(((n - 1) * j) / span));
    ticks.forEach((i) => {
      svg += text(
        x(i),
        B + 24,
        (i === 0 && n > 1 && R - L > 240 ? "Block " : "") + (i + 1),
        i === 0 && n > 1 ? "start" : i === n - 1 && n > 1 ? "end" : "middle",
      );
    });
    const styles = 'stroke-dasharray="6 5"';
    svg += path("M" + L + " " + y(target) + "H" + R, "notice", 1.5, styles);
    const steps = (field) => {
      let d = "M" + number(x(0)) + " " + number(y(bits(frames[0][field])));
      for (let i = 1; i < n; i++) d += "H" + number(x(i)) + "V" + number(y(bits(frames[i][field])));
      return d;
    };
    const shape = steps("net");
    if (before) svg += path(steps("score"), "sub", 1.7, 'stroke-dasharray="2 4"');
    const selected = frames[index],
      px = x(index),
      py = y(bits(selected.net));
    svg +=
      '<path d="' +
      shape +
      "V" +
      B +
      "H" +
      number(x(0)) +
      'Z" fill="var(--hi)" fill-opacity="0.055"/>';
    svg += path(shape, "hi", 2.3, 'stroke-linejoin="round"');
    if (W > 500 && n <= 35)
      frames.forEach((f, i) => {
        svg += dot(x(i), y(bits(f.net)), 2, "hi");
      });
    svg += path("M" + px + " " + (T - 4) + "V" + B, "sub", 1, 'stroke-dasharray="3 4"');
    if (before) svg += dot(px, y(bits(selected.score)), 3.5, "sub");
    svg += dot(px, py, 7, "panel") + dot(px, py, 5, "hi");
    return { W, H, svg, L, R, n };
  }

  function range(n) {
    return Array.from({ length: n }, (_, i) => i);
  }

  // Clip a finite rectangle by the eight affine inequalities of the axial slice.
  // Each constraint is evaluated on the same slot in the verifier-rest frame.
  function clip(vertices, slack) {
    const out = [];
    for (let i = 0; i < vertices.length; i++) {
      const a = vertices[i],
        b = vertices[(i + 1) % vertices.length],
        u = slack(...a),
        v = slack(...b);
      if (u >= 0) out.push(a);
      if (u < 0 !== v < 0) {
        const t = u / (u - v);
        out.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]);
      }
    }
    return out;
  }

  function cones(w, g) {
    const W = Math.max(248, Math.round(w)),
      H = W < 440 ? 236 : 264;
    const speed = 0.299792458;
    const [a, b, r, u] = g.gates_ps.map((x) => Number(x) / 1000);
    const D = Number(g.d_mm[0] + g.d_mm[1]) / 2000;
    const bound = Math.max(((r - a) * speed) / 2, ((u - b) * speed) / 2);
    const t0 = Math.min(a, b),
      t1 = Math.max(r, u);
    const gates = [
      [0, a, r],
      [D, b, u],
    ];
    const constraints = [];
    for (const [v, start, end] of gates)
      for (const k of [-1, 1]) {
        constraints.push(
          (x, t) => t - start - (k * (x - v)) / speed,
          (x, t) => end - t - (k * (x - v)) / speed,
        );
      }
    const poly = constraints.reduce(clip, [
      [-bound, t0],
      [D + bound, t0],
      [D + bound, t1],
      [-bound, t1],
    ]);
    const low = Math.min(0, ...poly.map((p) => p[0])),
      high = Math.max(D, ...poly.map((p) => p[0]));
    const L = W < 440 ? 54 : 66,
      R = W - 20,
      T = 28,
      B = H - 36;
    const x = (v) => number(L + ((R - L) * (v - low)) / (high - low)),
      y = (t) => number(B - ((B - T) * (t - t0)) / (t1 - t0));
    const round = (t) => Number(t.toFixed(4));
    let svg = text(L - 8, 12, "ns", "end");
    const dt = tick(t1 - t0, 4);
    for (let j = Math.ceil(t0 / dt) * dt; j <= t1; j += dt) {
      svg += path("M" + L + " " + y(j) + "H" + R, "grid");
      svg += text(L - 8, y(j) + 4, String(number(j)), "end");
    }
    for (const [v, start, end] of gates) {
      const sign = v === 0 ? 1 : -1;
      svg += path("M" + x(v) + " " + T + "V" + B, "rule", 1.2);
      for (const k of [1, -1]) {
        const extent = k === 1 ? high - v : v - low;
        for (const [t0, s] of [
          [start, 1],
          [end, -1],
        ]) {
          const delta = Math.min(extent, (s > 0 ? t1 - t0 : t0 - Math.min(a, b)) * speed);
          if (delta <= 0) continue;
          svg += path(
            "M" + x(v) + " " + y(t0) + "L" + x(v + k * delta) + " " + y(t0 + (s * delta) / speed),
            s > 0 ? "hi" : "sub",
            1.4,
            s > 0 ? "" : 'stroke-dasharray="5 4"',
          );
        }
      }
      svg += dot(x(v), y(start), 4, "hi") + dot(x(v), y(end), 4, "ink");
      svg += text(x(v), T - 12, sign === 1 ? "A" : "B", "middle", "em");
      svg += text(x(v), B + 24, round(v) + " m", sign === 1 ? "start" : "end");
    }
    if (poly.length > 2) {
      const d = poly.map(([v, t], i) => (i === 0 ? "M" : "L") + x(v) + " " + y(t)).join("") + "Z";
      svg +=
        '<path d="' +
        d +
        '" stroke="var(--hi)" fill="var(--hi)" fill-opacity=".24" stroke-width="2"/>';
    }
    return { W, H, svg, D, poly, separated: x(D) - x(0) >= 112 };
  }
  return { bits, evidence, cones };
})();
if (typeof module === "object" && module.exports) module.exports = Charts;
