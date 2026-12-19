/* Bell-XOR/2 independent integer checker. No Python runtime, network or dependencies.
   The same source runs in a local browser and under Node. */
"use strict";
const BellCheck = (() => {
  const UNIT = 10n ** 15n,
    BILLION = 10n ** 9n,
    C = 299792458n;
  const LIMITS = { record: 65536, trace: 16 * 1024 * 1024, rows: 16384, block: 32 * 1024 * 1024 };
  const TRUST = [
    "Kavuri-v2-II-VB-VE-finite-dimensional-relativistic-circuit",
    "stationary-frame-survey-clock-envelopes-local-gates-and-trial-order",
    "isolated-verifiers-including-Aprime-and-authenticated-records",
    "fresh-mutually-independent-uniform-X-U-V-independent-of-state-and-history",
    "source-and-memory-in-standard-robustness-cut-QAprime-JA-vs-JB-at-M_in",
    "pathwise-conditional-sum-per-attempt-including-all-scored-trials",
    "precommitted-policy-calibration-and-nonrollback-attempt-allocation",
    "complete-ordered-slots-no-postselection-late-absent-invalid-reply-to-zero",
    "direct-target-inputs-routed-consistently-before-cut-and-removal",
  ];
  const check = (ok, message) => {
    if (!ok) throw new Error(message);
  };
  const sum = (v) => v.reduce((a, b) => a + b, 0n);
  const range = (n) => Array.from({ length: n }, (_, j) => j);
  const min = (...v) => v.reduce((a, b) => (a < b ? a : b));
  const max = (...v) => v.reduce((a, b) => (a > b ? a : b));
  const floor = (a, b) => a / b - (a % b < 0n ? 1n : 0n);
  const ceil = (a, b) => -floor(-a, b);
  const hashForm = (s) => typeof s === "string" && /^[0-9a-f]{64}$/.test(s);
  const pat = (s, n) => typeof s === "string" && s.length <= n && /^[A-Za-z0-9_.:-]+$/.test(s);
  const between = (v, a, b) => typeof v === "bigint" && a <= v && v <= b;
  const vector = (v, n, a, b) =>
    Array.isArray(v) && v.length === n && v.every((x) => between(x, a, b));
  const fields = (v, names) =>
    v !== null &&
    typeof v === "object" &&
    !Array.isArray(v) &&
    Object.keys(v).sort().join(" ") === names.split(" ").sort().join(" ");
  const enc = new TextEncoder();
  const utf8 = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  async function sha(bytes) {
    check(
      typeof crypto !== "undefined" && crypto.subtle,
      "SHA-256 is unavailable in this browser context",
    );
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    return Array.from(digest, (b) => b.toString(16).padStart(2, "0")).join("");
  }
  function canonical(x) {
    if (x === null) return "null";
    if (typeof x === "bigint") return x.toString();
    if (typeof x === "string") return JSON.stringify(x);
    if (Array.isArray(x)) return "[" + x.map(canonical).join(",") + "]";
    check(typeof x === "object", "Invalid field type");
    return (
      "{" +
      Object.keys(x)
        .sort()
        .map((k) => JSON.stringify(k) + ":" + canonical(x[k]))
        .join(",") +
      "}"
    );
  }
  const line = (x) => canonical(x) + "\n";

  // All valid fields are unescaped ASCII identifiers, integers or null.
  // Read integers before any conversion to a double, including 30-digit epochs.
  function parse(raw, label = "record") {
    check(
      typeof raw === "string" && raw.length <= LIMITS.record && raw.endsWith("\n"),
      label + " needs one LF-terminated line up to 64 KiB",
    );
    const tokens = raw.match(/"[A-Za-z0-9_./:-]*"|-?\d+|null|[\[\]{},:]/g);
    check(tokens && tokens.join("") === raw.slice(0, -1), label + " has an invalid encoding");
    let j = 0;
    const read = (depth) => {
      check(depth <= 8, label + " exceeds the nesting limit");
      const a = tokens[j++];
      if (a === "null") return null;
      if (a === "[") {
        const v = [];
        if (tokens[j] !== "]") {
          do {
            v.push(read(depth + 1));
          } while (tokens[j] === "," && j++);
        }
        check(tokens[j++] === "]", label + " has an invalid array");
        return v;
      }
      if (a === "{") {
        const v = Object.create(null);
        if (tokens[j] !== "}") {
          do {
            const key = tokens[j++];
            check(key?.startsWith('"') && tokens[j++] === ":", label + " has an invalid field");
            const k = key.slice(1, -1);
            check(!Object.hasOwn(v, k), label + " has a duplicate field");
            v[k] = read(depth + 1);
          } while (tokens[j] === "," && j++);
        }
        check(tokens[j++] === "}", label + " has an invalid object");
        return v;
      }
      if (a?.startsWith('"')) return a.slice(1, -1);
      check(a && /^-?\d{1,48}$/.test(a), label + " requires an integer");
      return BigInt(a);
    };
    const value = read(0);
    check(j === tokens.length && line(value) === raw, label + " is not canonical");
    return value;
  }

  // Atanh series using a binary fixed-point interval at every product and quotient.
  // After summing through k, enclose the tail by 2 u^(k+2)/((k+2)(1-u^2)).
  function logPair(a, b) {
    check(a > 0n && b > 0n && max(a, b) <= 3n * min(a, b), "Log argument outside certified range");
    if (a === b) return [0n, 0n];
    const p = max(a, b) - min(a, b),
      d = a + b,
      scale = 1n << 192n,
      pp = p * p,
      dd = d * d;
    let lo = (scale * p) / d,
      hi = ceil(scale * p, d),
      left = 0n,
      right = 0n;
    for (let k = 1n; k <= 201n; k += 2n) {
      left += (2n * lo) / k;
      right += ceil(2n * hi, k);
      lo = (lo * pp) / dd;
      hi = ceil(hi * pp, dd);
      if (k % 16n !== 15n) continue;
      const last = right + ceil(2n * hi * dd, (k + 2n) * (dd - pp));
      const l = (left * UNIT) / scale,
        h = ceil(last * UNIT, scale);
      if (h === l + 1n && left * UNIT > l * scale && last * UNIT < h * scale)
        return a > b ? [l, h] : [-h, -l];
    }
    throw new Error("Could not enclose a logarithm to one tick");
  }
  const LN2 = logPair(2n, 1n)[1];
  function compile(diag, mode) {
    check(vector(diag, 16, 5000000000n, 15000000000n), "Invalid factor table");
    const value = (x, y, a, z) => diag[4 * (x + 2 * y) + a + 2 * z];
    const means = range(16).map((s) =>
      sum(
        range(4).map((i) => {
          const x = i & 1,
            y = i >> 1;
          return value(x, y, (s >> x) & 1, (s >> (2 + y)) & 1);
        }),
      ),
    );
    // Unit is 1/(4*10^10) before dividing by the maximum deterministic mean.
    const high = max(...means);
    const m = min(
      ...[0, 1].map((y) =>
        sum([0, 1].map((x) => min(...[0, 1].map((a) => value(x, y, a, 0) + value(x, y, a, 1))))),
      ),
    );
    const fixed = mode === "constant" || mode === "constant_ns";
    const raw = range(32).map((t) => {
      const x = t & 1,
        y = (t >> 1) & 1,
        a = (t >> 2) & 1,
        b = (t >> 3) & 1,
        c = t >> 4;
      return fixed && b !== c ? m : 2n * (value(x, y, a, b) + value(x, y, a, c));
    });
    // All bounds below are in units of eight times the same score unit.
    let low8 = 8n * min(...means);
    if (mode === "floor" || mode === "constant") {
      low8 = 2n * sum(range(4).map((i) => min(...range(8).map((k) => raw[4 * k + i]))));
    }
    if (mode === "constant_ns") {
      // Enumerate the relaxed binary-vs-three-symbol nonsignaling vertices.
      // Local: Alice fixes a0,a1, the other party fixes z0,z1.
      // Parity: adjacent labels are the two distinct choices at each y.
      const z = [0, 24, 8];
      const scores = [];
      for (let a = 0; a < 4; a++)
        for (const left of z)
          for (const right of z) {
            scores.push(
              2n *
                sum(range(4).map((i) => raw[i + 4 * ((a >> (i & 1)) & 1) + (i < 2 ? left : right)])),
            );
          }
      const pairs = [
        [0, 8],
        [0, 24],
        [8, 24],
      ];
      for (const l of pairs)
        for (const r of pairs)
          for (let mask = 0; mask < 16; mask++) {
            const bits = range(4).map((i) => (mask >> i) & 1);
            if (bits.reduce((a, b) => a ^ b) !== 1) continue;
            scores.push(
              sum(
                range(4).map((i) => {
                  const opts = i < 2 ? l : r;
                  return raw[i + opts[bits[i]]] + raw[i + 4 + opts[1 - bits[i]]];
                }),
              ),
            );
          }
      low8 = min(...scores);
    }
    return {
      ticks: raw.map((w) => logPair(w, high)[0]),
      slope: ceil((8n * high - low8) * UNIT, 8n * high),
    };
  }

  function enclose(g, count) {
    check(
      fields(
        g,
        "d_mm aprime_min_mm gates_ps epoch t0_ps offset_ps drift_ppb period_ps target_mm window_ps",
      ),
      "Unknown geometry fields",
    );
    const T = 10n ** 12n,
      E = 10n ** 30n;
    check(
      pat(g.epoch, 80) &&
        between(g.t0_ps, 1n - E, E - 1n) &&
        vector(g.d_mm, 2, 1n, BILLION) &&
        vector(g.gates_ps, 6, 0n, T) &&
        vector(g.target_mm, 3, -(10n ** 10n), 10n ** 10n) &&
        vector(g.window_ps, 2, -E, E) &&
        vector([g.aprime_min_mm, g.offset_ps, g.period_ps], 3, 0n, T) &&
        between(g.drift_ppb, 0n, 1000000n),
      "Invalid survey or clock bounds",
    );
    const [s, t, r, u, m, z] = g.gates_ps,
      [l, h] = g.d_mm;
    const ra = C * (r - s),
      rb = C * (u - t),
      axis = C * min(r - t, u - s);
    check(
      l <= h && ra > 0n && rb > 0n && axis >= h * BILLION && ra + rb >= 2n * h * BILLION,
      "Empty region",
    );
    check(
      m <= z && g.aprime_min_mm * BILLION > C * max(0n, z - t, u - m),
      "Local apparatus is not isolated in time",
    );
    check(
      g.period_ps * (BILLION - g.drift_ppb) > BILLION * (max(r, u, z) - min(s, t, m)),
      "Overlapping trials",
    );
    const lo = floor(max(-ra, 2n * l * BILLION - rb, l * BILLION - axis), 2n * BILLION);
    const hi = ceil(min(ra, 2n * h * BILLION + rb, h * BILLION + axis), 2n * BILLION);
    const sq = min(ra * ra, rb * rb, axis * axis - (l * BILLION) ** 2n);
    let x = 0n,
      y = ceil(min(ra, rb), 2n * BILLION);
    while (x < y) {
      const w = (x + y) >> 1n;
      if ((w * 2n * BILLION) ** 2n >= sq) y = w;
      else x = w + 1n;
    }
    const elapsed = (count - 1n) * g.period_ps;
    const slack = g.offset_ps + ceil(elapsed * g.drift_ppb, BILLION);
    const begin = g.t0_ps - slack + max(s, t, floor(C * (s + t) + l * BILLION, 2n * C));
    const end = g.t0_ps + slack + elapsed + min(r, u, ceil(C * (r + u) - l * BILLION, 2n * C));
    check(
      g.target_mm[0] <= lo &&
        lo <= hi &&
        hi <= g.target_mm[1] &&
        x <= g.target_mm[2] &&
        g.window_ps[0] <= begin &&
        begin <= end &&
        end <= g.window_ps[1],
      "Outside the claimed region or window",
    );
    return {
      axial_mm: [lo, hi],
      radius_mm: x,
      window_ps: [begin, end],
      slot_count: count,
      slot_stride_ps: g.period_ps,
      epoch_slack_ps: slack,
    };
  }

  function plan(p) {
    check(
      fields(
        p,
        "version arm job source evidence source_sha256 schedule extension candidates prior attempt slots geometry assumptions claim block expected_slots",
      ),
      "Plan fields differ",
    );
    check(
      p.version === "bell-xor/2" &&
        canonical(p.assumptions) === canonical(TRUST) &&
        p.claim === "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions",
      "Unknown claim or altered assumptions",
    );
    check(
      pat(p.job, 128) && pat(p.source, 128) && hashForm(p.source_sha256),
      "Invalid source or job",
    );
    check(
      ["basic", "bounded"].includes(p.arm) &&
        [
          "simulation",
          "two-party-surrogate",
          "binned-replay",
          "packed-replay",
          "laboratory",
          "timed-lab",
        ].includes(p.evidence),
      "Unsupported evidence",
    );
    const n = p.arm === "basic" ? 30000000n : 60000000n;
    check(
      between(p.expected_slots, 1n, n) && between(p.block, 1n, 15000000n),
      "Invalid scheduled length",
    );
    check(
      [1n, 2n, 4n, 8n, 16n, 32n, 64n].includes(p.slots) && between(p.attempt, 1n, p.slots),
      "Invalid attempt allocation",
    );
    check(
      ["constant", "constant_ns", "floor", "range"].includes(p.extension) &&
        ["endpoint", "anytime", "adaptive"].includes(p.schedule) &&
        vector(p.prior, 32, 0n, 100000000000n) &&
        Array.isArray(p.candidates) &&
        p.candidates.length > 0 &&
        p.candidates.length <= (p.schedule === "adaptive" ? 12 : 1),
      "Invalid plan settings",
    );
    enclose(p.geometry, n);
    const width =
      p.evidence === "timed-lab" ? 38 : ["packed-replay", "laboratory"].includes(p.evidence) ? 1 : 0;
    return {
      n,
      width,
      B: p.arm === "basic" ? 0n : 480n,
      threshold: BigInt(63 + p.slots.toString(2).length) * LN2,
      menu: p.candidates.map((d) => compile(d, p.extension)),
    };
  }

  function rawCounts(data, width, first, gates) {
    const freq = Array(32).fill(0);
    if (width === 1) {
      for (const b of data) {
        check(b < 64, "Invalid packed slot");
        const y = ((b >>> 1) ^ (b >>> 2)) & 1;
        ++freq[(b & 1) + 2 * y + 4 * (b >>> 3)];
      }
    } else {
      const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
      const [s, t, r, u, lo, hi] = gates.map(Number);
      for (let i = 0, k = Number(first); i < data.length; i += 38, k++) {
        check(
          view.getUint32(i, true) === k && view.getUint32(i + 4, true) === 0,
          "Slot gap in time tags",
        );
        const x = data[i + 8],
          a = data[i + 11],
          b = data[i + 12],
          c = data[i + 13];
        const y = data[i + 9] ^ data[i + 10];
        check((x | data[i + 9] | data[i + 10] | a | b | c) <= 1, "Invalid time-tag bits");
        const e = view.getInt32(i + 14, true),
          f = view.getInt32(i + 18, true);
        const start = view.getInt32(i + 22, true),
          end = view.getInt32(i + 26, true);
        const ra = view.getInt32(i + 30, true),
          rb = view.getInt32(i + 34, true);
        check(
          s <= e &&
            e <= r &&
            t <= f &&
            f <= u &&
            lo <= start &&
            start <= end &&
            end <= hi &&
            ra >= -1 &&
            rb >= -1,
          "Time tag outside the trusted gate",
        );
        const ab = ra >= 0 && ra <= r ? b : 0,
          bc = rb >= 0 && rb <= u ? c : 0;
        ++freq[x + 2 * y + 4 * a + 8 * ab + 16 * bc];
      }
    }
    return freq.map(BigInt);
  }
  function dot(a, b) {
    return a.reduce((s, v, i) => s + v * b[i], 0n);
  }

  // readRaw(byteOffset,length) returns a Uint8Array of exactly the requested prefix.
  // Scores and eligibility are independent of all presentation code.
  async function verify({ planText, traceText, certificateText, pin, readRaw, onFrame, signal }) {
    const guard = () => {
      if (signal?.aborted) throw new Error("Check canceled");
    };
    guard();
    check(hashForm(pin), "Use the independently obtained 64-character plan pin");
    const p = parse(planText, "Plan");
    check(pin === (await sha(enc.encode(planText))), "Plan digest does not match the supplied pin");
    const { n, width, B, threshold, menu } = plan(p);
    check(
      width ? typeof readRaw === "function" : !readRaw,
      width ? "A raw recording is required for this plan" : "This plan cannot bind raw input",
    );
    const given = parse(certificateText, "Certificate");
    check(
      given !== null && typeof given === "object" && !Array.isArray(given),
      "Expected a certificate object",
    );
    check(
      typeof traceText === "string" && traceText.endsWith("\n") && traceText.length <= LIMITS.trace,
      "Trace must end with LF and fit in 16 MiB",
    );
    const history = p.prior.slice(),
      frames = [];
    let offset = 0,
      used = 0n,
      score = 0n,
      cost = 0n,
      full = true,
      crossed = false;
    while (offset < traceText.length) {
      guard();
      check(frames.length < LIMITS.rows, "More than 16,384 frames. Use the Python checker.");
      const end = traceText.indexOf("\n", offset);
      const id = frames.length + 1;
      const label = "Block " + id;
      check(!crossed && full && used < p.expected_slots, label + " follows the stopping decision");
      // Select the table using strictly past data. Preserve the first tie.
      let choice = 0,
        utility;
      const weight = sum(history) * B;
      for (let h = 0; h < menu.length; h++) {
        const val = dot(history, menu[h].ticks) * n - weight * max(cost, menu[h].slope);
        if (h === 0 || val > utility) {
          choice = h;
          utility = val;
        }
      }
      const row = parse(traceText.slice(offset, end + 1), label);
      offset = end + 1;
      check(fields(row, "first choice counts packed_sha256"), label + " contains unexpected fields");
      check(row.first === used, label + " has a gap or duplicate slots");
      check(
        row.choice === BigInt(choice),
        label + " uses a different factor than the past data predict",
      );
      check(vector(row.counts, 32, 0n, p.block), label + " contains invalid counts");
      const count = sum(row.counts),
        expected = min(p.block, p.expected_slots - used);
      check(count > 0n && count <= expected, label + " has the wrong number of slots");
      if (width) {
        const length = width * Number(count);
        check(length <= LIMITS.block, "Raw block exceeds 32 MiB. Use the Python checker.");
        const data = await readRaw(width * Number(used), length);
        check(
          data instanceof Uint8Array && data.byteLength === length,
          label + " has a short raw recording",
        );
        check(
          hashForm(row.packed_sha256) && row.packed_sha256 === (await sha(data)),
          label + " raw digest differs",
        );
        const freq = rawCounts(data, width, used, p.geometry.gates_ps);
        check(
          freq.every((v, k) => v === row.counts[k]),
          label + " raw histogram differs",
        );
      } else check(row.packed_sha256 === null, label + " has a raw digest in a binned trace");
      const inc = dot(row.counts, menu[choice].ticks);
      cost = max(cost, menu[choice].slope);
      used += count;
      score += inc;
      full = count === expected;
      const eligible = full && (p.schedule !== "endpoint" || used === p.expected_slots);
      crossed = eligible && score - B * cost >= threshold;
      frames.push({
        id,
        count,
        used,
        choice,
        score,
        inc,
        debit: B * cost,
        net: score - B * cost,
        full,
        eligible,
        counts: row.counts,
        raw: row.packed_sha256,
        slope: cost,
      });
      for (let k = 0; k < 32; k++) history[k] += row.counts[k];
      if (onFrame) await onFrame(id, used);
    }
    check(frames.length > 0, "No evidence frames");
    const chain = await sha(enc.encode("bell-xor/2\x00" + planText + traceText));
    guard();
    const certificate = {
      plan: p,
      plan_sha256: pin,
      chain_sha256: chain,
      frames: BigInt(frames.length),
      status: crossed ? "CROSSING" : "TIMEOUT",
      reason: crossed ? "threshold" : used === p.expected_slots ? "scheduled-end" : "premature-eof",
      consumed: used,
      nominal_n: n,
      max_total_standard_robustness: B,
      max_slope_ticks: cost,
      log_lower_ticks: score,
      debit_upper_ticks: B * cost,
      unit: UNIT,
      risk_denominator: p.slots * (1n << 64n),
      threshold_upper_ticks: threshold,
      enclosure: enclose(p.geometry, used),
    };
    for (const [key, v] of Object.entries(certificate)) {
      check(
        Object.hasOwn(given, key) && canonical(given[key]) === canonical(v),
        "Certificate mismatch in " + key,
      );
    }
    check(line(certificate) === certificateText, "Unexpected certificate fields");
    return { certificate, frames, menu };
  }

  return Object.freeze({
    verify,
    parse,
    canonical,
    line,
    compile,
    enclose,
    logPair,
    sha,
    decode: (b) => utf8.decode(b),
    limits: Object.freeze(LIMITS),
  });
})();
if (typeof module === "object" && module.exports) module.exports = BellCheck;
