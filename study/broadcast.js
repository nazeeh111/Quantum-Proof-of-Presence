// All comparisons use integers. A zero in an archived slot column is a timeout.
const NS = 1000000000, PACKET = 50000000, CAP = 240 * NS;
const $ = (id) => document.getElementById(id);
const write = (id, value) => { $(id).textContent = String(value); };
const on = (id, kind, fn) => $(id).addEventListener(kind, fn);
const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
const num = (x) => x.toLocaleString("en-US");
const times = (n) => n === null ? "Unreached" : decimal(n) + " s";
const pct = (n, d) => +(n * 100 / d).toFixed(2) + "%";
const positive = (v) => v !== 0;
const sorted = (xs) => xs.slice().sort((a, b) => a - b);
const hostIndex = (key) => DATA.clocks.indexOf(key);
const clock = (job, key) => job[0][hostIndex(key)];
const labels = {
  host: {hi:"Cold · upper clock", cold:"Cold · recorded", share20:"Projected · 20 jobs", warm:"Projected · no startup"},
  slots: {finite:"Primary", cutoff:"Short memory", white:"No memory", fog:"Low visibility", outages:"Outages", stable:"Stable order"},
  pairs: {fog:"Faint signal", finite:"Normal signal"},
};
const arms = {
  predict:"Predictive", delayed:"Lag of two slots", symmetric:"Symmetric", locked:"Fixed order",
  untuned:"Plain", always_directed:"Always directed", cover:"Four-way cover",
  paper_endpoint:"Reference endpoint", paper_stop:"Reference early stop",
  constant_ns_tuned:"Tuned constant", range_adapt:"Adaptive range", range_fixed:"Fixed range",
};
const pilotLabels = ["Isolated-bit pilot", "Original pilot", "Fixed D", "Fixed P", "Fixed F"];
const stages = {
  ready:"Launch to ready", wait:"Residual wait", decode:"Generation and decoding",
  pilot:"Pilot interval", score:"Other scoring work", check:"Serialization and check", return:"Return and exit",
};
const notes = {
  finite:["Order carries information", "A single click helps predict the stronger return on the next trial. The original pilot chose the directed score on all 320 histories. It gained nothing here over always using that score.", 2.55, 240],
  cutoff:["A second slot matters", "With recent order the rule reaches the target. None of the 128 two-slot or symmetric controls passed. The theoretical delay bound assumes the entire score uses information at least two slots old.", 13.05, 15],
  white:["No usable memory", "Each orientation is fresh. None of the twelve rules passed on any of the 32 histories. The pilot cannot create a predictive signal.", 240, 240],
  fog:["The first pilot missed the change", "Receiver disagreements alone did not reveal the lower visibility. All 32 predictive trials timed out. The paired study tests a revised pilot on a new set of histories.", 240, 240],
  outages:["Packet losses still count", "Every twentieth scored packet was erased. The schedule stayed fixed and all losses were kept in the score.", 2.55, 15],
  stable:["A fixed order can help", "One port stays stronger. The four-way cover, which includes both fixed orientations, pays a separate risk charge and can cross before the predictive rule.", 1, 5],
};

function decimal(ns) {
  const digits = String(ns % NS).padStart(9, "0").replace(/0+$/, "");
  return String(Math.floor(ns / NS)) + (digits ? "." + digits : "");
}

function nanos(raw) {
  const text = raw.trim();
  if (!/^(?:\d{1,3}(?:\.\d{0,9})?|\.\d{1,9})$/.test(text)) return null;
  const [s, f = ""] = text.split(".");
  const n = Number(s) * NS + Number(f.padEnd(9, "0"));
  return n <= CAP ? n : null;
}

function element(tag, content) {
  const el = document.createElement(tag);
  el.textContent = String(content);
  return el;
}

function options(id, names, selected) {
  const list = Object.entries(names).map(([key, name]) => {
    const item = element("option", name);
    item.value = key;
    return item;
  });
  $(id).replaceChildren(...list);
  $(id).value = selected;
}

function tableRow(title, ...items) {
  const row = element("tr", "");
  const heading = element("th", title);
  heading.setAttribute("scope", "row");
  row.append(heading, ...items.map((v) => element("td", v)));
  return row;
}

function digests(id, names, hashes) {
  $(id).replaceChildren(...names.flatMap((key, i) => [element("dt", key), element("dd", hashes[i])]));
}

function study(mode, model, other) {
  const host = mode === "host", paired = mode === "pairs";
  let rows, names, preset, span, band;
  if (host) {
    rows = DATA.host.map(job => [clock(job, model), clock(job, "oracle_lo")]);
    names = [labels.host[model], "Ideal release · lower clock"];
    preset = 64;
    span = 240;
  } else {
    const source = paired ? DATA.pilots[model] : DATA.cases[model];
    const j = paired ? Number(other) : DATA.methods.indexOf(other);
    rows = source.rows.map(r => [r[0] * PACKET, r[j] * PACKET]);
    names = paired ? [pilotLabels[0], pilotLabels[j]] : [arms.predict, arms[other]];
    preset = paired ? source.deadline / 20 : notes[model][2];
    span = paired ? (model === "fog" ? 90 : 5) : notes[model][3];
    band = source.band;
  }
  const n = rows.length, rank = Math.ceil(3909 * n / 4000);
  const curves = [0, 1].map(j => sorted(rows.map(r => r[j]).filter(positive)));
  const events = sorted([...new Set(curves.flat())]);
  return {host, paired, model, other, rows, n, rank, names, curves, events, band,
          preset:Math.round(preset * NS), span};
}

// Count the closed prefix. Equal-time jumps enter together.
function count(values, time) {
  let l = 0, r = values.length;
  while (l < r) {
    const m = (l + r) >> 1;
    if (values[m] <= time) l = m + 1;
    else r = m;
  }
  return l;
}

function describe(s) {
  const {host, paired, model, other, n, rank, names} = s;
  const projected = model === "share20" || model === "warm";
  let title, finding, reason, limits, subtitle;
  if (host) {
    subtitle = projected
      ? "Projected delivery against the ideal lower clock. The symmetric path gets free processing."
      : "A measured software receipt versus the earliest data release for the symmetric rule.";
    title = projected ? "Startup sensitivity" : "Registered comparison";
    finding = projected ? "Only startup changes" : "All 320 requests met both limits";
    reason = projected
      ? "The projection " + (model === "warm" ? "removes readiness time" : "splits readiness time across 20 jobs") + " and preserves a floor at the last packet release plus 27 ms. There was no measured warm run."
      : "Every checked adaptive receipt arrived by 64 s on its upper clock. No symmetric input could be complete before 80 s on its lower clock. The smallest paired lead was 71.3424 s.";
    limits = projected
      ? "Synthetic inputs and a fixed schedule. Queueing, contention and worker reuse could change the result."
      : "The registered decision uses widened clocks and allows two misses. Its conditional error bound is 0.030365 for the encountered workload. Moving the deadline is descriptive.";
  } else if (paired) {
    title = "New simulation · 64 pairs";
    subtitle = "Time runs from the first pilot slot. One member of each matched pair is shown.";
    finding = model === "fog" ? "All 64 faint histories passed" : "Both pilots met the deadline";
    reason = model === "fog"
      ? "All 64 original trials timed out. Reading isolated outcomes during the same pilot brought all 64 within 66.8 s. Only acquisition is timed."
      : "Both pilots selected the directed score every time and reached all 64 deadlines by 2.4 s. The curves coincide for these two rules.";
    limits = "The revised pilot met both deadlines on 64/64 pairs. The 95% interval for this joint rate is [94.399%, 100%] assuming independent pairs. It cannot establish the 97.725% population target.";
    write("detailHead", "Where the signal lives");
    write("detail", "The paired histories have identical receiver records. The relation between a receiver click and the isolated outcome changes. The new pilot counts errors on 5,900 parity-zero slots. D, P and F are the directed, plain and faint scores.");
    write("instruction", "./broadcast-check");
  } else {
    title = labels.slots[model] + " · " + n + " histories";
    [finding, reason] = notes[model];
    subtitle = "Simulated slot time includes the pilot and omits computation and communication.";
    limits = "Across the 72 acquisition curves the simultaneous 95% band is ±" + (s.band / 10000).toFixed(4) + " percentage points, clipped to [0, 100%]. It assumes independent whole histories.";
    const legacy = DATA.methods.indexOf(other) >= 7;
    write("detailHead", legacy ? "A transfer failure" : "Same histories, separate rules");
    write("detail", legacy
      ? "Five historical controls timed out on every model. Their tuning assumes a very different disagreement rate. This transfer to synthetic data cannot rank the original optical experiment."
      : "No stream is rerouted and no failed run is dropped. Each curve includes all assigned histories. The symmetric score treats the two current return labels alike. The predictive score uses the previous disagreement.");
  }
  write("chartTitle", host ? "Delivery and release" : "Acceptance over time");
  write("subtitle", subtitle);
  write("noteTitle", title);
  write("finding", finding);
  write("reason", reason);
  write("limits", limits);
  write("target", "Empirical 97.725% target · rank " + rank + " of " + n);
  write("precision", host
    ? "Times use the indicated clocks. The two ranks can come from different requests. At full scale, shading marks 64–80 s."
    : "Each rank includes every assignment. A timeout has no crossing by 240 s. Identical curves overlap.");
  $("rows").replaceChildren(...s.curves.map((c, j) => tableRow(names[j], times(c[rank - 1] ?? null), n - c.length)));
  write("aName", names[0]);
  write("bName", names[1]);
  write("preset", times(s.preset));
  $("request").hidden = !host;
  $("other").hidden = host;
}

function svg(parent, name, attrs, value) {
  const tag = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [k, v] of Object.entries(attrs)) tag.setAttribute(k, v);
  if (value !== undefined) tag.textContent = value;
  parent.append(tag);
  return tag;
}

let active, deadline, axis;
function plot(at, values) {
  const g = $("graph"), {names, n, curves, host} = active;
  const width = Math.max(248, Math.floor(g.getBoundingClientRect().width));
  const height = width > 510 ? 270 : 224;
  const x0 = 43, x1 = width - 16, top = 32, bottom = height - 29;
  const max = Number($("zoom").value);
  const x = t => x0 + (x1 - x0) * t / (max * NS);
  const y = v => bottom - (bottom - top) * v / n;
  axis = {width, x0, x1, max};
  g.setAttribute("viewBox", "0 0 " + width + " " + height);
  g.replaceChildren();
  svg(g, "title", {id:"graphTitle"}, $("chartTitle").textContent);
  svg(g, "desc", {id:"graphDesc"}, "Cumulative fractions through " + max + " seconds. At " + times(at) + ", " +
      names.map((name, j) => name + " " + values[j] + " of " + n).join(", ") + ".");
  if (host && max >= 80) svg(g, "rect", {class:"zone", x:x(64*NS), y:top, width:x(80*NS)-x(64*NS), height:bottom-top});
  for (const p of [0,25,50,75,100]) {
    const y1 = y(p*n/100);
    svg(g, "line", {x1:x0, x2:x1, y1, y2:y1, class:"guide"});
    svg(g, "text", {x:x0-6, y:y1+4, "text-anchor":"end"}, p + "%");
  }
  const every = ({5:1,15:3,90:15,240:30})[max] * (width < 430 && max > 15 ? 2 : 1);
  for (let s = 0; s <= max; s += every) {
    const tick = x(s*NS);
    svg(g, "line", {x1:tick, x2:tick, y1:top, y2:bottom, class:"guide"});
    svg(g, "text", {x:tick, y:bottom+19, "text-anchor":"middle"}, s + (s === max ? " s" : ""));
  }
  curves.forEach((curve, j) => {
    let path = "M" + x0 + " " + bottom, i = 0;
    while (i < curve.length && curve[i] <= max*NS) {
      const t = curve[i];
      while (curve[i] === t) i++;
      path += "H" + x(t).toFixed(4) + "V" + y(i).toFixed(4);
    }
    svg(g, "path", {d:path + "H" + x1, class:"trace curve" + j});
  });
  const here = x(at);
  svg(g, "line", {x1:here, x2:here, y1:22, y2:bottom, class:"limit"});
  svg(g, "text", {x:clamp(here,57,width-57), y:15, "text-anchor":"middle", class:"cursorLabel"}, times(at));
  values.forEach((v, j) => svg(g, "circle", {cx:here, cy:y(v), r:(j ? 4 : 5.5), class:"dot curve" + j}));
}

function show(t) {
  deadline = clamp(t, 0, CAP);
  if (deadline > Number($("zoom").value) * NS) $("zoom").value = "240";
  $("cursor").max = $("zoom").value;
  $("cursor").value = decimal(deadline);
  $("cursor").setAttribute("aria-valuetext", times(deadline));
  $("seconds").value = decimal(deadline);
  const {curves, n, rows, host, paired, events, model} = active;
  const values = curves.map(c => count(c, deadline));
  for (const [j, name] of ["a", "b"].entries()) {
    write(name + "Count", values[j] + " / " + n);
    write(name + "Pct", pct(values[j], n));
  }
  const both = rows.filter(([a,b]) => a && b && a <= deadline && b <= deadline).length;
  write("together", "At " + times(deadline) + " the counts on the same " + (host ? "requests" : "histories") +
    " are " + both + " for both, " + (values[0] - both) + " for the first rule only, " +
    (values[1] - both) + " for the second only and " + (n - values[0] - values[1] + both) + " for neither.");
  if (!host && !paired) write("instruction", "./memory-check --case " + model + " --at " + decimal(deadline));
  $("earlier").disabled = !events.length || events[0] >= deadline;
  $("later").disabled = !events.length || events[events.length - 1] <= deadline;
  plot(deadline, values);
}

function changeStudy() {
  const mode = $("mode").value;
  const initial = {host:"hi", slots:"finite", pairs:"fog"}[mode];
  write("caseText", mode === "host" ? "Timing assumption" : mode === "pairs" ? "Visibility" : "Channel");
  options("case", labels[mode], initial);
  $("armGroup").hidden = mode === "host";
  const entries = mode === "slots" ? Object.entries(arms) : Object.entries(pilotLabels);
  options("arm", Object.fromEntries(entries.slice(1)), mode === "slots" ? "symmetric" : "1");
  select(true);
}

function select(reset) {
  const mode = $("mode").value;
  active = study(mode, $("case").value, $("arm").value);
  describe(active);
  if (reset) $("zoom").value = String(active.span);
  show(reset ? active.preset : deadline);
}

function trace(i) {
  const job = DATA.host[i], id = 10000 + i;
  $("job").value = String(id);
  $("job").setAttribute("data-record", String(id));
  const slots = DATA.cases.finite.rows[i][0] * 12500;
  const bracket = ["lo","hi"].map(k => times(clock(job, k))).join(" to ");
  write("jobText", "Stopped at slot " + num(slots) + ". The delivery bracket runs from " + bracket +
    ". The ideal lower clock reads " + times(clock(job, "oracle_lo")) + ".");
  $("contributions").replaceChildren(...DATA.stages.map((key, k) => tableRow(stages[key], decimal(job[1][k]))));
  write("total", decimal(clock(job, "cold")));
  write("quick", "./memory-check --replay " + id);
  const dir = "sample-" + id;
  write("command", "./memory-check --replay " + id + " --export " + dir + " &&\n" +
    "python3 -IBS memory_check.py " + dir + "/plan.json " + dir + "/prefix.bin " + dir +
    "/certificate.json --require-crossing --pin " + job[2][0]);
  digests("digests", ["Plan", "Prefix", "Certificate"], job[2]);
}

function chooseJob(rank, measure) {
  const order = DATA.host.map((job, i) => [measure(job), i]);
  order.sort((a,b) => a[0] - b[0] || a[1] - b[1]);
  trace(order[rank - 1][1]);
}

on("mode", "change", changeStudy);
on("case", "change", () => select($("mode").value !== "host"));
on("arm", "change", () => select(false));
on("zoom", "change", () => show(Math.min(deadline, Number($("zoom").value)*NS)));
on("seconds", "change", () => show(nanos($("seconds").value) ?? deadline));
on("seconds", "keydown", e => { if (e.key === "Enter") $("seconds").blur(); });
on("cursor", "input", () => show(Math.round(Number($("cursor").value) * 20) * PACKET));
on("cursor", "keydown", e => {
  const offset = {ArrowLeft:-1, ArrowDown:-1, ArrowRight:1, ArrowUp:1}[e.key];
  if (offset) {
    e.preventDefault();
    const next = offset > 0 ? Math.floor(deadline / PACKET) + 1 : Math.ceil(deadline / PACKET) - 1;
    show(clamp(next * PACKET, 0, Number($("zoom").value) * NS));
  }
});
on("graph", "click", e => {
  const {width, x0, x1, max} = axis;
  const rect = $("graph").getBoundingClientRect();
  const px = (e.clientX - rect.left) * width / rect.width;
  const point = clamp((px - x0) / (x1 - x0), 0, 1);
  show(Math.round(point * max * 20) * PACKET);
});
on("preset", "click", () => show(active.preset));
on("end", "click", () => show(CAP));
on("earlier", "click", () => show(active.events[count(active.events, deadline - 1) - 1] ?? deadline));
on("later", "click", () => show(active.events[count(active.events, deadline)] ?? deadline));
on("job", "change", () => {
  const value = Number($("job").value);
  if (Number.isInteger(value) && value >= 10000 && value <= 10319) trace(value - 10000);
  else $("job").value = $("job").getAttribute("data-record");
});
on("ranked", "click", () => chooseJob(313, j => clock(j,"hi")));
on("last", "click", () => chooseJob(320, j => clock(j,"hi")));
on("closest", "click", () => chooseJob(1, j => clock(j,"oracle_lo") - clock(j,"hi")));
on("reset", "click", () => {
  $("mode").value = "host";
  changeStudy();
  trace(0);
});
window.addEventListener("resize", () => plot(deadline, active.curves.map(c => count(c, deadline))));
digests("sources", ["memory-days", "memory-host", "broadcast-states", "visibility-pairs"], DATA.sha);
$("mode").value = "host";
changeStudy();
trace(0);
