"use strict";
const titles = {
  signed: "Compressed signed files",
  serial: "One streaming service at a time",
  "paired-delivery": "March · Completed score at 250 kHz",
  "native-rate": "March · Two services at 100 kHz",
  triples: "March · Three services at 250 kHz",
  cold: "Full calibration period",
  paired: "Existing calibration summary",
  fixed: "Fixed analytical plans",
  service_endpoint: "Complete stored recording",
  service_stopped: "Stored first crossing",
  service_cold: "Cold archive request",
  service_timeout: "All-zero timeout control",
  archive_seconds: "Continuous packet release",
  archive_releases: "Signed whole-file releases",
  queues_warm_stored: "Circuit records · warm, stored",
  queues_warm_paced: "Circuit records · warm, paced",
  queues_cold_stored: "Circuit records · cold, stored",
  queues_cold_paced: "Circuit records · cold, paced",
};
const names = {
  wait: "Wait before calibration",
  overlap: "Overlap calibration",
  streamed: "Convert on demand",
  staged: "Convert everything",
  stopped: "Stopped reference",
  completed: "Completed score",
  range_adapt: "Tuned average",
  range_fixed: "Locked average",
  paper_stop: "Stopped reference",
  paper_endpoint: "Mandatory endpoint",
  constant_ns_tuned: "Tuned common score",
  reference: "Reference",
  projected: "One-pass checker",
  average: "Fixed average",
  same_score: "Setting-wise charge",
  coupled: "Coupling charge",
  setting: "Setting-wise CHSH",
  averaged: "Averaged CHSH",
  endpoint: "Mandatory endpoint",
  both: "Both accept",
  credit: "Reference timeout credited",
};
const focus = {
  "paired-delivery": [
    "paper_stop minus completed",
    160,
    [140, 150, 160, 168, 180, 240],
  ],
  "native-rate": [
    "paper_stop minus range_adapt",
    390,
    [350, 370, 390, 420, 450, 600],
  ],
  triples: [
    "paper_stop minus range_adapt",
    160,
    [140, 150, 160, 168, 180, 240],
  ],
  signed: ["staged minus streamed", 8, [4, 5, 6, 8, 12, 15, 18]],
  serial: ["wait minus overlap", 20, [10, 20, 30, 60, 75, 120]],
  cold: ["paper_stop minus range_adapt", 773, [600, 745, 773, 805, 835, 901]],
  paired: ["paper_stop minus range_adapt", 190, [120, 190, 195, 240]],
  fixed: ["same_score minus coupled", 194, [145, 173, 194, 200, 215]],
  archive_seconds: ["paper_stop minus range_adapt", 32, [27, 32, 35, 240]],
  archive_releases: [
    "paper_stop minus range_adapt",
    690,
    [687, 694, 1469, 3208],
  ],
};
const $ = (id) => document.getElementById(id);
const put = (id, value) => {
  $(id).textContent = value;
};
const digits = (x, n = 3) => Number(x).toFixed(n);
const interval = (a, b) => (a === b ? a : a + " – " + b);
const wall = (x, side) =>
  x == null ? "∞" : digits((side ? Math.ceil : Math.floor)(x / 1e6) / 1000);
const quantile = (a) =>
  a[0] === null ? "Not reached" : interval(...a.map(wall));
const percent = (p, n = 2) => digits(100 * p, n) + "%";
const goal = 3909 / 4000;
const ns = 1e9;
const colors = ["#00675e", "#a04d20"];
const current = {
  view: "measured",
  limit: 240,
  start: 0,
  series: [],
  labels: [],
  step: 1,
};
const pairTitle = (pair) =>
  pair
    .split(" minus ")
    .reverse()
    .map((a) => names[a])
    .join(" vs ");
function choose(id, items, value) {
  const element = $(id);
  element.replaceChildren(
    ...items.map(([v, s]) => {
      const o = document.createElement("option");
      o.textContent = s;
      o.value = v;
      return o;
    }),
  );
  element.value = value;
}
function jump(x) {
  $("time").value = String(Math.min(current.limit, Math.max(current.start, x)));
  cursor();
}
function controls(max, step, at, quick, start = 0) {
  current.start = start;
  current.limit = max;
  current.step = step;
  Object.assign($("time"), {
    max: String(max),
    min: String(start),
    step: String(step),
  });
  $("jumps").replaceChildren(
    ...quick
      .filter((q) => q <= max)
      .map((q) => {
        const b = document.createElement("button");
        b.textContent =
          current.view === "queues" ? q.toLocaleString("en-US") : q + " s";
        b.type = "button";
        b.addEventListener("click", () => jump(q));
        return b;
      }),
  );
  jump(at);
}
function findAt(data, x) {
  let a = 0,
    b = data.length;
  while (a + 1 < b) {
    const m = Math.floor((a + b) / 2);
    if (data[m][0] <= x) a = m;
    else b = m;
  }
  return data[a];
}
function graph(series, x, max, lower, width) {
  const w = Math.max(260, Math.floor(width)),
    h = w < 480 ? 268 : 306;
  const l = 50,
    r = w - 15,
    u = 18,
    b = h - 34;
  const start = current.start;
  const xx = (t) => l + ((r - l) * (t - start)) / (max - start);
  // Keep off-scale horizontals outside the viewing area in the magnified view.
  const yy = (p) =>
    p < lower ? b + 6 : b - ((b - u) * (p - lower)) / (1 - lower);
  const num = (v) => v.toFixed(2);
  const lines = [];
  const label = (a, b, s, anchor = "end") =>
    '<text x="' +
    num(a) +
    '" y="' +
    num(b) +
    '" text-anchor="' +
    anchor +
    '" font-family="Arial,sans-serif" font-size="12" fill="#385660">' +
    s +
    "</text>";
  const dash = (a, c, d, e, color, mark = "") =>
    '<path d="M' +
    num(a) +
    " " +
    num(c) +
    "L" +
    num(d) +
    " " +
    num(e) +
    '" fill="none" stroke="' +
    color +
    '" ' +
    mark +
    "/>";
  for (const y of lower === 0
    ? [0, 0.25, 0.5, 0.75, 1]
    : [0.94, 0.96, 0.98, 1]) {
    lines.push(
      dash(l, yy(y), r, yy(y), "#d6e1df"),
      label(l - 7, yy(y) + 4, Math.round(y * 100) + "%"),
    );
  }
  const nt = w < 420 ? 3 : w < 620 ? 4 : 6;
  for (let i = 0; i <= nt; i++) {
    const t = start + ((max - start) * i) / nt;
    lines.push(
      label(
        xx(t),
        b + 22,
        String(Number(t.toFixed(max < 2 ? 3 : max < 6 ? 2 : 1))),
        i === nt ? "end" : i === 0 ? "start" : "middle",
      ),
    );
  }
  function path(pts, k) {
    let prev = null;
    const parts = [];
    for (const row of pts) {
      const pos = num(yy(row[k]));
      if (prev === null) parts.push("M" + num(l) + " " + pos);
      else if (pos !== prev) parts.push("H" + num(xx(row[0])) + "V" + pos);
      prev = pos;
    }
    parts.push("H" + num(r));
    return parts.join("");
  }
  const data = [];
  // Lower and upper curves are inclusive. Their fill is an enclosure.
  lines.push(
    '<defs><clipPath id="bounds"><rect x="' +
      l +
      '" y="' +
      (u - 2) +
      '" width="' +
      (r - l) +
      '" height="' +
      (b - u + 4) +
      '"/></clipPath></defs><g clip-path="url(#bounds)">',
  );
  series.forEach((source, j) => {
    const curve = source.filter((row) => row[0] <= max);
    const p = path(curve, 1);
    let polygon = p;
    for (let i = curve.length - 1; i >= 0; i--) {
      const v = curve[i];
      polygon += "V" + num(yy(v[2])) + "H" + num(xx(v[0]));
    }
    lines.push(
      '<path d="' +
        polygon +
        'Z" fill="' +
        colors[j] +
        '" fill-opacity=".16"/>',
    );
    const style = ' fill="none" stroke="' + colors[j] + '"';
    data.push(
      '<path d="' +
        path(curve, 2) +
        '"' +
        style +
        ' stroke-opacity=".45" stroke-width="1"/>',
    );
    data.push(
      '<path d="' +
        p +
        '"' +
        style +
        ' stroke-width="2.6" stroke-linejoin="round"' +
        (j ? ' stroke-dasharray="6 4"' : "") +
        "/>",
    );
  });
  lines.push(
    dash(
      l,
      yy(goal),
      r,
      yy(goal),
      "#37525c",
      'stroke-dasharray="2 4" stroke-width="1.4"',
    ),
  );
  lines.push(...data, "</g>");
  lines.push(dash(xx(x), u - 5, xx(x), b, "#183941", 'stroke-opacity=".64"'));
  series.forEach((v, i) => {
    const [, a, c] = findAt(v, x);
    if (a >= lower)
      lines.push(
        '<circle cx="' +
          num(xx(x)) +
          '" cy="' +
          num(yy(Math.max(lower, a))) +
          '" r="' +
          (i ? 3.5 : 5) +
          '" fill="' +
          colors[i] +
          '" stroke="#fff" stroke-width="1.5"/>',
      );
  });
  return (
    '<svg viewBox="0 0 ' +
    w +
    " " +
    h +
    '" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><rect width="100%" height="100%" fill="#fff"/>' +
    lines.join("") +
    "</svg>"
  );
}
function renderPlot() {
  const el = $("graph");
  el.innerHTML = graph(
    current.series,
    Number($("time").value),
    current.limit,
    $("zoom").checked ? 0.94 : 0,
    el.clientWidth || 800,
  );
}
function cursor() {
  const t = Number($("time").value);
  const label =
    current.view === "queues"
      ? t.toLocaleString("en-US") + " slots"
      : t + (current.view === "lead" ? " s or more" : " s elapsed");
  put("cursor", label);
  $("time").setAttribute("aria-valuetext", label);
  for (let j = 0; j < 2; j++) {
    const k = j ? "B" : "A",
      v = current.labels[j];
    put(
      "name" + k,
      current.view === "passage"
        ? j
          ? names.same_score
          : names.coupled
        : names[v],
    );
    const [, a, b] = findAt(current.series[j], t);
    if (current.view === "projection") {
      const chance = findAt(current.series[j], t)[3];
      put("value" + k, interval(percent(a), percent(b)));
      put(
        "detail" + k,
        "Independent pairing " +
          percent(chance) +
          ". Range covers every pairing at this second.",
      );
    } else if (current.view === "measured") {
      const n = current.panel.n;
      put(
        "value" + k,
        interval(String(Math.round(a * n)), String(Math.round(b * n))) +
          " / " +
          n,
      );
      const band = current.panel.arms[v].band_ppm?.[t];
      put(
        "detail" + k,
        interval(percent(a), percent(b)) +
          " of all requests" +
          (band
            ? " · Conditional sensitivity band " +
              interval(...band.map((p) => percent(p / 1e6, 4)))
            : ""),
      );
    } else {
      put("value" + k, interval(percent(a, 3), percent(b, 3)));
      put(
        "detail" + k,
        "[" +
          digits(a, 9) +
          ", " +
          digits(b, 9) +
          "] · " +
          (a >= goal
            ? "Meets target"
            : b < goal
              ? "Below target"
              : "Unresolved"),
      );
    }
  }
  renderPlot();
}

function model() {
  const lead = current.view === "lead";
  const key = $("law").value;
  current.labels = lead ? ["both", "credit"] : ["T", "R"];
  current.series = current.labels.map((k) =>
    DATA.model[key].map((z) => [z.s, z[k][0] / ns, z[k][1] / ns]),
  );
  put("source", "Analytical bounds · common input");
  put(
    "heading",
    lead
      ? "How much earlier on the same stream?"
      : "The same score, two entanglement charges",
  );
  put(
    "interpretation",
    lead
      ? "For each required lead, count every stream. The second curve also credits a reference timeout if the coupled procedure accepts. No finite saving is observed for such a timeout."
      : "One score per trial, checked every second. The coupling bound reduces the charge while preserving all raw increments and the 480-unit allowance.",
  );
  put(
    "axis",
    lead
      ? "Probability of saving at least this many seconds"
      : "Probability of crossing by each second",
  );
  put(
    "finding",
    lead
      ? "25 seconds when both must accept"
      : "A 42-second difference between quantiles",
  );
  put(
    "evidence",
    lead
      ? "The largest lead supported at 97.725% increases to 26 seconds if a reference timeout counts as success. With law changes allowed and both required to accept, the 26-second upper bound falls 29 parts per billion short."
      : "The coupled plan reaches the 97.725% target at 173 seconds and the setting-wise plan at 215. These are separate percentiles. Switch to the paired lead to see how often a specific saving occurs on the same input.",
  );
  put("cost", "");
  controls(
    lead && !$("full").checked ? 72 : 240,
    1,
    lead ? 26 : 173,
    lead ? [25, 26, 27, 42, 60] : [172, 173, 214, 215, 240],
  );
}
function queues(keepTime = false) {
  const group = Number($("sample").value);
  const trial = DATA.queues.batches[group];
  const later = $("refinement").value === "later";
  const joint = later && group === 3;
  const coverage = later ? DATA.queues.refined : DATA.queues;
  const prior = Number($("time").value);
  const [lo, hi] = trial.lead || [];
  current.labels = ["averaged", "setting"];
  current.series = current.labels.map((k) => [
    [0, 0, 0],
    ...trial.arms[k].first_ppb.map((point, i) => {
      const slot = (i + 1) * 500;
      const [a, b] =
        joint && k === "setting" && slot === 16000
          ? DATA.queues.refined.cdf
          : point;
      return [slot, a / ns, b / ns];
    }),
  ]);
  put("source", "Grouped circuit shots · uniform scheduler model");
  put("heading", "How many archived pairs are needed?");
  put("axis", "Probability of crossing by this slot");
  put(
    "interpretation",
    "The four setting lists have no shared clock. For each request, take the next unused pair in that setting’s original order. Bands bound the chance of a first crossing over all schedules drawn under the specified law.",
  );
  const text = (a) =>
    a[0] === a[1]
      ? a[0].toLocaleString("en-US")
      : a.map((x) => x?.toLocaleString("en-US") || "∞").join("–");
  const a = trial.arms.averaged.quantile_slots,
    b = joint
      ? DATA.queues.refined.quantile
      : trial.arms.setting.quantile_slots;
  put(
    "finding",
    "97.725% crossing at " + text(a) + " vs " + text(b) + " slots",
  );
  put(
    "evidence",
    (trial.lead
      ? "With both tests required to accept, the paired saving lies between " +
        lo.toLocaleString("en-US") +
        " and " +
        hi.toLocaleString("en-US") +
        " slots on an event of probability at least " +
        digits(100 * (1 - coverage.failure / ns), 7) +
        "%. "
      : "The simultaneous count event does not force both crossings. ") +
      (later
        ? "A later calculation bounds the chance of ever leaving the count band. Only batch 4 gets a tighter crossing bound, at 16,000 slots. "
        : group === 3
          ? "The registered calculation leaves 16,000 slots unresolved. Switch to the later bound to include crossings lost between checks. "
          : "") +
      "This statement conditions on the lists. It does not describe execution time or new measurements.",
  );
  const marks = [a[0] - 500, ...a, b[0] - 500, ...b, 60000].filter(
    (z) => z > 0,
  );
  controls(60000, 500, keepTime ? prior : group === 3 ? 16000 : a[1] || 60000, [
    ...new Set(marks),
  ]);
}
const stageTitle = {
  process_start: "Dispatch, imports and barrier",
  imports_and_launch: "Launch and imports",
  launch: "Launch",
  libraries: "Initialize libraries",
  wait_before_history: "Wait before calibration",
  history: "Read calibration slots",
  startup: "Overlapping setup",
  input: "Input",
  source: "Source and calibration history",
  load: "Load files",
  calibration: "Calibration schedule",
  calibration_link: "Calibration link",
  calibration_lag: "Last calibration packet lag",
  serialize: "Serialize history",
  import_after_history: "Remaining startup",
  prior_read: "Read history",
  read_pin: "Read plan digest",
  fit_plan: "Fit and prepare plan",
  fit: "Fit and validate",
  wait_after_fit: "Join background tasks",
  prepare_score: "Prepare fixed score",
  plan_and_register: "Plan and registration",
  register: "Registration",
  registration: "Registration",
  origin_ack: "Acknowledgment",
  remaining_release: "Release and link after readiness",
  late_request: "Last request after release",
  send_lag: "Final send delay",
  transfer: "Final transfer",
  wait_for_release: "Uncovered release waits",
  wake_delay: "Scheduling delay",
  active_stream: "Stream processing",
  reads: "Read scored packets",
  on_request_reads: "On-demand reads",
  production_and_checking: "Other production and checking",
  finish_to_publication: "Remaining work to publication",
  issue_and_check: "Issue and check",
  issue_check: "Issue and check excluding reads",
  publish: "Publication",
  check_and_readback: "Check and read back",
  return: "Return to caller",
  return_and_exit: "Return and exit",
  delivery_exit: "Delivery and exit",
};
const marchStages = {
  startup: "Request to calibration",
  calibration_hold: "Calibration waits",
  calibration_io: "Calibration I/O",
  calibration_decode: "Decode calibration",
  fit: "Fit and validate",
  registration: "Registration",
  test_hold: "Scored packet waits",
  test_io: "Scored packet I/O",
  test_decode: "Decode scored packets",
  other_stream_work: "Other work and gaps",
  receipt: "Publication to receipt",
};
function breakdown(panel, key) {
  const n = panel.complete_pairs;
  const entries = current.labels.map((x) => panel.arms[x].complete_pair_costs);
  const mean = (t) => digits(t / n / ns, 4);
  put("firstClock", names[current.labels[0]]);
  put("secondClock", names[current.labels[1]]);
  const labels = panel.march ? marchStages : stageTitle;
  const fields = Object.keys(labels).filter((k) =>
    Object.hasOwn(entries[0].stage_totals_ns || {}, k),
  );
  const row = (label, values) => {
    const tr = document.createElement("tr");
    [label, ...values].forEach((s, i) => {
      const cell = document.createElement(i ? "td" : "th");
      cell.textContent = s;
      if (!i) cell.scope = "row";
      tr.append(cell);
    });
    return tr;
  };
  $("timingRows").replaceChildren(
    ...fields.map((k) =>
      row(
        labels[k],
        entries.map((e) => mean(e.stage_totals_ns[k])),
      ),
    ),
    row(
      "Mean service",
      entries.map((e) => (n ? mean(e.elapsed_ns.sum) : "—")),
    ),
  );
  put(
    "basis",
    n
      ? "Mean elapsed seconds on " +
          n +
          " complete comparisons, including timeouts. Intervals partition the clock before rounding. A release interval may include computation."
      : "No complete comparison supplied a measurable service cost.",
  );
  const pair = (v) => entries.map((e) => mean(e[v].sum)).join(" and ") + " s";
  let text = "";
  if (n && panel.march) {
    text =
      "Build time averaged " +
      pair("compile_ns") +
      ". It overlapped calibration by " +
      pair("overlap_ns") +
      ". Both are already inside the request clock. The completed score uses no separate compiler.";
    const prep = panel.march.preparation_ns;
    if (prep)
      text +=
        " Shared setup before enrollment took " +
        prep.map((v) => digits(v / ns)).join(" and ") +
        " s on the two clocks.";
  } else if (n && key === "serial") {
    text =
      "Signature verification overlapped calibration and fitting by " +
      pair("overlap_ns") +
      ". Both services completed authentication before registration. Each request used a fresh process and a new checker build.";
  } else if (n && key === "signed") {
    text =
      "Signature checks averaged " +
      pair("authentication_ns") +
      ", builds " +
      pair("build_ns") +
      " and libraries " +
      pair("libraries_ns") +
      ". Overlapping setup removed " +
      pair("overlap_ns") +
      " of duplicate time from those three totals. Each request started four fresh processes.";
  } else if (n && key === "cold") {
    text =
      "Launch overlapped calibration by " +
      pair("launch_overlap_ns") +
      ". The 600 s period already includes earlier calibration processing. Kernel compilation and input simulation preceded the request.";
  } else if (n && key.startsWith("queues_")) {
    text =
      "The schedule overlapped work by " +
      pair("overlap_with_release_ns") +
      ". The table counts only the remaining waits.";
  } else if (key.startsWith("service_")) {
    text =
      key === "service_cold"
        ? "Input includes archive preparation. Each request uses a new process."
        : "File conversion and authentication precede launch. The one-pass checker reuses its compiled kernel.";
  } else if (n) {
    text =
      "The release interval extends from readiness to the last eligible packet. Earlier processing can overlap this wait. Process exit after receipt is outside this clock.";
  }
  put("overlap", text);
}
function policyFor(panel, which) {
  if (panel === "cold" && which.endsWith(" minus range_adapt")) return "fresh";
  if (
    panel === "paired" &&
    [
      "paper_stop minus range_adapt",
      "paper_endpoint minus range_adapt",
    ].includes(which)
  )
    return "prior";
  if (
    panel === "fixed" &&
    ["reference minus average", "same_score minus coupled"].includes(which)
  )
    return "fixed";
  if (panel.startsWith("queues_warm")) return "queues";
  if (panel === "signed") return "signed";
  if (panel === "serial") return "serial";
  if (panel === "service_endpoint") return "stored";
  return null;
}
function boundsText(pair, bounds, units) {
  return (
    pair
      .split(" minus ")
      .reverse()
      .map((k) => {
        const [l, u] = bounds[k];
        return names[k] + " (" + (l ?? "?") + ", " + (u ?? "?") + "] " + units;
      })
      .join(" · ") + ". A question mark marks an unresolved edge."
  );
}
function margin(q, d, unit) {
  if (!q) return "The intervals do not establish a strict lead";
  return d === 0
    ? "A strict receipt lead"
    : "Receipt lead above " + d + " " + unit;
}
function marchFinding(panel, which) {
  const experiment = panel.march;
  const pair = panel.contrasts[which];
  const [first, second] = current.labels.map((key) => names[key]);
  const leads = pair.certain_leads;
  const order = pair.certain_losses;
  const gap = pair.empirical_rank_gain_ns;
  const headroom = pair.empirical_rank_lead_over_floor_ns;
  const misses = experiment.misses;
  const target = experiment.qualified ? "met" : "missed";
  const rule =
    $("panel").value === "native-rate"
      ? "Every pair had to deliver the tuned result by 390 s and the reference within 419.95–600 s."
      : $("panel").value === "triples"
        ? "Both averages had to arrive by 160 s and the reference within 167.98–300 s. The joint test allowed three misses."
        : "The completed score had to arrive by 160 s and the reference within 167.98–300 s. Three misses made success impossible at the final look.";
  $("coverageBox").hidden = true;
  $("allocation").hidden = true;
  put(
    "finding",
    "Registered criterion " +
      target +
      " · " +
      misses +
      " joint " +
      (misses === 1 ? "miss" : "misses"),
  );
  put(
    "evidence",
    rule +
      " This calendar alone has a timing error bound of at most " +
      (Math.ceil(experiment.risk_ppt / 1e8) / 100).toFixed(2) +
      "%. " +
      first +
      " arrived strictly earlier in " +
      leads +
      " comparisons, " +
      second +
      " in " +
      order +
      ". " +
      pair.overlap +
      " had overlapping clocks and " +
      pair.unknown +
      " were unresolved. " +
      (gap[0] !== null && gap[1] !== null
        ? "At the empirical target, " +
          second.toLowerCase() +
          " minus " +
          first.toLowerCase() +
          " was " +
          interval(...gap.map(wall)) +
          " s. "
        : "The empirical difference lacks a finite bound on both sides. ") +
      (headroom != null && headroom > 0
        ? "Even against the earliest permissible reference release, " +
          first.toLowerCase() +
          " at rank " +
          panel.rank +
          " had at least " +
          wall(headroom, 0) +
          " s to spare."
        : ""),
  );
}

function finding(panel, which) {
  if (current.panel.march) return marchFinding(current.panel, which);
  let h = "Descriptive comparison",
    t =
      "The empirical quantiles describe this cohort. The registered probability test covers a different comparison.";
  const progress = DATA.tests;
  const family = policyFor(panel, which);
  const opts = [
    ["seven", "All seven studies · 95%"],
    ["registered", "Within this study · 95%"],
  ];
  if (family !== "serial") {
    opts.push(["six", "First six studies · 95%"]);
    if (family !== "signed") opts.push(["five", "Original five studies · 95%"]);
  }
  const prior = $("coverage").value;
  const scope = opts.some(([id]) => id === prior) ? prior : "seven";
  choose("coverage", opts, scope);
  $("coverageBox").hidden = !family;
  const registered = scope === "registered";
  const tests = registered || !family ? null : DATA[scope][family];
  $("allocation").hidden = !family;
  put(
    "allocation",
    !family
      ? ""
      : registered
        ? "The original 5% timing allowance applies to this study alone. Reading all seven this way gives only a 65% simultaneous guarantee."
        : (scope === "seven"
            ? "One 5% allowance across 1,348 tests in seven studies."
            : scope === "six"
              ? "One 5% allowance across 930 tests in six studies."
              : "One 5% allowance across 734 tests in the original five studies.") +
          " This sensitivity check keeps the original clocks and stopping rules.",
  );
  if (family === "fresh") {
    const info = tests || progress.cold;
    const end = which.startsWith("paper_endpoint");
    h = info.qualifies
      ? "Receipt lead above " + (end ? 62 : 32) + " seconds"
      : "Cold comparison inconclusive";
    t =
      progress.cold.joint_timely +
      " requests met all three deadlines. The tuned average must arrive by 773 s and both references by 901 s. The second gate tests possible acceptance of the stopped reference by 805 s or the endpoint by 835 s. The distribution uses the registered index order.";
  } else if (family === "prior") {
    h = (tests || progress.paired).qualifies
      ? "Receipt lead above 5 seconds"
      : "The 5-second lead is inconclusive";
    t =
      "The test requires the tuned average by 190 s and both references by 360 s, with the reference quantiles above 195 s. " +
      progress.paired.joint_timely +
      " requests cleared all three delivery deadlines. The locked and common-score comparisons are descriptive.";
  } else if (family === "fixed") {
    const coupled = which.startsWith("same_score");
    const info = tests || progress.fixed;
    const pass = coupled
      ? info.coupled_vs_same_score
      : info.average_vs_reference;
    const d = coupled ? 6 : 32;
    h = pass
      ? "Receipt lead above " + d + " seconds"
      : "The " + d + "-second lead is inconclusive";
    t =
      "The target deadline is " +
      (coupled ? 194 : 168) +
      " s for the candidate. The required comparator range is above 200 s through 300 s. The test uses shared-host deliveries and allows dependence across requests.";
  } else if (family === "serial") {
    const detail = tests || progress.serial;
    const v = detail.comparisons[which];
    h = margin(v.strict_lead_ms != null, v.strict_lead_ms, "ms");
    t =
      boundsText(which, detail.limits_ms, "ms") +
      " The candidate saved at least 100 ms on " +
      v.wins +
      " of " +
      detail.n +
      " groups. " +
      (v.majority
        ? "The paired majority test passed."
        : "A paired majority is unresolved.") +
      (v.paired_target
        ? " The paired 97.725% test also passed."
        : " The paired 97.725% test was inconclusive.") +
      (which === "wait minus overlap"
        ? " The two procedures return identical bytes."
        : " The reference also changes the score and stop.");
  } else if (family === "signed") {
    const detail = tests || progress.signed;
    const v = detail.comparisons[which];
    h = margin(v.qualifies, v.strict_lead_s, "s");
    t =
      boundsText(which, detail.open_left_s, "s") +
      " The candidate saved at least 100 ms on " +
      v.wins +
      " of " +
      detail.n +
      " groups with both deliveries certain. " +
      (v.majority
        ? "The paired majority test passed."
        : "A paired majority is unresolved.") +
      (which === "staged minus streamed"
        ? " Both tuned arms return identical bytes."
        : which === "endpoint minus stopped"
          ? " Both arms use the same score with different looks."
          : " Both the scoring and stopping policies can differ.");
  } else if (family === "queues") {
    const s = DATA.panels[panel];
    const detail = tests?.[panel.endsWith("paced") ? "paced" : "stored"];
    const bounds =
      detail?.open_left_ms ||
      Object.fromEntries(
        Object.entries(s.arms).map(([k, v]) => [k, v.conditional_ms_open_left]),
      );
    const [later, earlier] = which.split(" minus ");
    const ok = detail
      ? detail.qualified.includes(which)
      : s.contrasts[which].qualifies;
    h = margin(ok, bounds[later][0] - bounds[earlier][1], "ms");
    t =
      boundsText(which, bounds, "ms") +
      " The limits cover the average conditional success quantiles on this schedule.";
  } else if (panel.startsWith("queues_cold")) {
    h = "Costs of a new process and a fresh read";
    t =
      "Each clock starts before interpreter launch and includes all four source files. Eight groups give descriptive measurements only. OS caches were uncontrolled.";
  } else if (family === "stored") {
    const s = tests || progress.service;
    const a = s.candidate_at_most_s,
      b = s.reference_above_s;
    h = s.qualifies
      ? "Receipt reduction above 20%"
      : a != null && b != null && a <= b
        ? "Strict ordering only. A 20% lead is unresolved"
        : "The 20% reduction is inconclusive";
    t =
      (a != null
        ? "The candidate quantile is at most " + a + " s. "
        : "No finite candidate limit passed. ") +
      (b != null
        ? "The reference exceeds " +
          b +
          " s" +
          (a != null ? " and is at most 360 s" : "") +
          ". "
        : "") +
      "The checkers must return exactly the same bytes. These launches repeat one stored recording without an acquisition delay.";
  } else if (panel === "service_timeout") {
    h = "A fast timeout never counts as acceptance";
    t =
      "The original settings are preserved. All three replies are zero in every slot. The service time includes the complete scan even though the time to acceptance is infinite.";
  } else if (panel.startsWith("service_")) {
    h =
      panel === "service_cold"
        ? "The cold request includes archive preparation"
        : "Both services process the identical stopped prefix";
    t =
      "These are descriptive measurements on a known path. Repeated launches do not provide independent optical recordings.";
  } else if (panel.startsWith("archive_")) {
    h =
      panel === "archive_releases"
        ? "One file boundary erases the acquisition lead"
        : "One recorded path under a paced release";
    t =
      "All four early stops use the first file. Each service receives exactly the same prefix under both calendars. Only the release schedule and local execution differ. One request cannot estimate an honest success probability.";
  }
  put("finding", h);
  put("evidence", t);
}
function measured(reset) {
  const key = $("panel").value;
  const s = DATA.panels[key];
  current.panel = s;
  const pairs = Object.keys(s.contrasts);
  const grouped = key.startsWith("queues_");
  const cold = key.startsWith("queues_cold");
  const paced = key.endsWith("_paced");
  const selected = focus[key] ||
    (grouped
      ? [
          "endpoint minus averaged",
          paced ? 0.251 : 0.125,
          [0.1, 0.2, 0.3, 0.5, 1],
        ]
      : null) || [pairs[0], 16, [8, 16, 32, 40, 60]];
  if (reset)
    choose(
      "pair",
      pairs.map((p) => [p, pairTitle(p)]),
      selected[0],
    );
  $("pair").disabled = pairs.length === 1;
  const selection = $("pair").value;
  current.labels = selection.split(" minus ").reverse();
  current.series = current.labels.map((a) =>
    DATA.curves[key][a].map(([x, l, h]) => [x / ns, l / s.n, h / s.n]),
  );
  const pilot = key === "paired" || key === "fixed" || key === "cold";
  const tape = key.startsWith("archive_");
  put(
    "source",
    (pilot
      ? "Simulated trials"
      : grouped
        ? "Grouped circuit replay"
        : "Two-party replay") +
      " · " +
      s.n +
      " request" +
      (s.n === 1 ? "" : "s"),
  );
  put("heading", titles[key]);
  put(
    "interpretation",
    s.march
      ? "Cold replay of ten NIST Bell files from 8 March 2017. The setting split is synthetic and one reply is copied. Each fresh process refits the same five million calibration slots, then checks the consumed prefix. " +
          (key === "native-rate"
            ? "The imposed 100 kHz clock adds 27 ms per release."
            : "Packets arrive on an illustrative 250 kHz schedule.") +
          (key === "triples"
            ? " Tuned and locked choices coincide on this tape."
            : "")
      : key === "serial"
        ? "Each service runs alone within the group. Both arms stream on demand from the same signed Colorado recording. The candidate prepares the prior while authenticating the files. The reference uses early looks and the same overlap. A single remote reply is copied."
        : key === "signed"
          ? "Four concurrent services share a clock origin and the same signed Colorado files. Times include imports, all 27 signature checks, conversion, fitting, compilation, registration, independent checking and exit. One measured return is copied. There is no live acquisition."
          : grouped
            ? "Four public setting lists supply both measured bits. The order across lists and the XOR split are synthetic, and one reply is copied. " +
              (paced
                ? "Each 500-slot block waits for an imposed 2 ms cadence with 27 ms initial delay. "
                : "All stored responses are available immediately, without an imposed wait. ") +
              (cold
                ? "The clock includes a fresh process and file load."
                : "A persistent process loads files before requests.")
            : key === "cold"
              ? "One request includes 600 paced calibration packets before the scored stream. Fresh workers start during the last ten seconds of calibration. The clock includes processing, local handoffs and independent checking. All observations are simulated."
              : key === "paired"
                ? "Five calibrated procedures share the same generated history and timed packets. Elapsed time includes fitting, registration, the release clock, local transfer and independent checking. The prior is already available."
                : key === "fixed"
                  ? "Four fixed plans run on the same simulated trials with a separate one-pass checker per arm. A fresh process prepares the public score for each request. There is no new training period."
                  : tape
                    ? "A signed Colorado Bell recording supplies one remote response, copied to both reply fields. The two calendars impose different availability times. Neither supplies position evidence."
                    : "A two-party Bell recording with a copied return tests the software. From process launch to verified local receipt, the clock includes registration, checking, publication and exit. There is no optical acquisition.",
  );
  put("axis", "Fraction accepted by elapsed second");
  finding(key, selection);
  breakdown(s, key);
  const rows = Object.entries(s.arms).map(([a, row]) => {
    const tr = document.createElement("tr");
    const costs = row.complete_pair_costs;
    [
      names[a],
      row.crossings,
      row.timeouts,
      row.unresolved,
      quantile(row.target_acceptance_ns),
      s.complete_pairs
        ? digits(costs.elapsed_ns.sum / s.complete_pairs / ns)
        : "—",
    ].forEach((v, j) => {
      const td = document.createElement(j ? "td" : "th");
      if (!j) td.scope = "row";
      td.textContent = String(v);
      tr.append(td);
    });
    return tr;
  });
  $("rows").replaceChildren(...rows);
  put(
    "cost",
    "The empirical time uses rank " +
      s.rank +
      " of " +
      s.n +
      ". Intervals show timing and missingness bounds. Means include timeouts in complete groups. " +
      (s.march
        ? "The bands at whole seconds are a sensitivity analysis. March uses separate tests and sits outside the seven-study allocation."
        : policyFor(key, selection)
          ? "The confidence scope changes the statistical conclusion above. The empirical steps and ranks stay fixed."
          : "No conditional population inference for this contrast."),
  );
  const observed = Object.values(s.arms).map(
    (a) => a.complete_pair_costs.elapsed_ns?.maximum || 0,
  );
  // Keep the same extent when switching between the arms of a study.
  const points = Object.values(DATA.curves[key]).map((v) => v.at(-1)[0] / ns);
  const lim = Math.max(...observed.map((x) => x / ns), ...points);
  const grid =
    grouped && lim < 5
      ? lim < 1
        ? 0.1
        : 0.5
      : pilot
        ? 30
        : lim > 1000
          ? 300
          : lim > 100
            ? 30
            : lim > 25
              ? 6
              : 3;
  const full = Math.max(grid * 2, Math.ceil(lim / grid) * grid);
  // Keep the discrepant clock intervals in every calculation. Only the
  // visible time range changes, and the full extent remains selectable.
  const focusEnd =
    {
      serial: 120,
      cold: 930,
      "paired-delivery": 240,
      "native-rate": 600,
      triples: 240,
    }[key] || full;
  $("tailBox").hidden = full <= focusEnd;
  if (reset) $("tail").checked = false;
  const limit = $("tail").checked ? full : Math.min(full, focusEnd);
  put(
    "units",
    limit < full
      ? "Showing the first " +
          limit +
          " s. Some clock intervals extend further. All requests count."
      : "The horizontal axis shows seconds.",
  );
  const quick =
    key.startsWith("service_") || cold
      ? [0.125, 0.25, 0.5, 0.75].map((x) => Number((x * limit).toFixed(2)))
      : selected[2];
  const defaultT = cold
    ? limit / 2
    : grouped
      ? (s.arms.averaged.conditional_ms_open_left[1] ||
          Math.round(limit * 500)) / 1000
      : key === "service_endpoint" && DATA.tests.service.qualifies
        ? DATA.tests.service.candidate_at_most_s
        : key.startsWith("service_")
          ? limit / 2
          : selected[1];
  const step = s.march
    ? 1
    : grouped
      ? 0.001
      : pilot
        ? 0.1
        : focusEnd >= 1000
          ? 1
          : 0.01;
  controls(limit, step, reset ? defaultT : Number($("time").value), quick);
}
function show(view) {
  current.view = view;
  for (const id of ["measured", "projection", "passage", "lead", "queues"])
    $(id).setAttribute("aria-pressed", String(view === id));
  $("picker").hidden = $("tableBox").hidden = view !== "measured";
  if (view !== "measured") {
    $("coverageBox").hidden = true;
    $("allocation").hidden = true;
  }
  $("lawBox").hidden = !["lead", "passage"].includes(view);
  $("projectionBox").hidden = view !== "projection";
  $("sampleBox").hidden = view !== "queues";
  put(
    "units",
    view === "queues"
      ? "The horizontal axis counts scheduled slots."
      : "The horizontal axis shows seconds.",
  );
  put(
    "timeLabel",
    view === "queues" ? "Number of scheduled slots" : "Time in seconds",
  );
  $("fullBox").hidden = view !== "lead";
  $("tailBox").hidden = true;
  $("full").checked = false;
  $("zoom").checked = false;
  if (view === "projection") projection(true);
  else if (view === "measured") measured(true);
  else if (view === "queues") queues();
  else model();
}
function setup() {
  choose(
    "sample",
    DATA.queues.batches.map((v, i) => [
      String(i),
      "Batch " +
        (i + 1) +
        " · rows " +
        (10001 + i * 22500).toLocaleString("en-US") +
        "–" +
        (32500 + i * 22500).toLocaleString("en-US"),
    ]),
    "0",
  );
  $("sample").addEventListener("change", () => queues());
  $("refinement").addEventListener("change", () => queues(true));
  choose(
    "panel",
    Object.keys(titles)
      .filter((k) => Object.hasOwn(DATA.panels, k))
      .map((k) => [k, titles[k]]),
    "signed",
  );
  for (const id of ["measured", "projection", "passage", "lead", "queues"])
    $(id).addEventListener("click", () => show(id));
  $("panel").addEventListener("change", () => measured(true));
  $("pair").addEventListener("change", () => measured(false));
  $("tail").addEventListener("change", () =>
    current.view === "projection" ? projection(false) : measured(false),
  );
  for (const id of ["regime", "candidate", "prep", "penalty", "shortfall"])
    $(id).addEventListener("change", () => projection(id === "prep"));
  $("coverage").addEventListener("change", () =>
    finding($("panel").value, $("pair").value),
  );
  for (const elem of ["law", "full"])
    $(elem).addEventListener("change", () => {
      const prior = $("time").value;
      model();
      jump(Number(prior));
    });
  $("zoom").addEventListener("change", renderPlot);
  $("time").addEventListener("input", cursor);
  $("graph").addEventListener("pointerdown", (ev) => {
    const box = $("graph").getBoundingClientRect();
    const x = (ev.clientX - box.left - 50) / (box.width - 65);
    jump(
      current.start +
        current.step *
          Math.round((x * (current.limit - current.start)) / current.step),
    );
  });
  window.addEventListener("resize", renderPlot);
  put(
    "stamp",
    "SHA-256 prefixes · measured " +
      DATA.stamp +
      " · simulated " +
      DATA.transfer.source,
  );
  show("measured");
}
setup();
