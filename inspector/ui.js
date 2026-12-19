"use strict";
(() => {
  const el = (id) => document.getElementById(id);
  const put = (id, text) => {
    el(id).textContent = text;
  };
  const fmt = (n) => n.toLocaleString("en-US");
  const amount = (ticks) => Charts.bits(ticks).toFixed(3);
  const length = (mm) => (Number(mm) / 1000).toLocaleString("en-US", { maximumFractionDigits: 3 });
  const sampleNames = ["transfer", "model", "timeout", "custom"];
  const evidence = {
    simulation: "Simulation",
    "two-party-surrogate": "Two-party diagnostic",
    "binned-replay": "Binned replay",
    "packed-replay": "Packed replay",
    laboratory: "Laboratory format",
    "timed-lab": "Time-tag format",
  };
  const note = {
    transfer:
      "Colorado beacon round 28294. One measured remote answer was copied to both reply fields. This checks the computation only.",
    model:
      "This synthetic run uses simulated Bell outcomes and one-second blocks. The stopping time is a worked example, not an estimate of honest success.",
    timeout:
      "Every scheduled slot was kept. Both detectors returned zero throughout this constructed loss control. The valid timeout gives no position evidence.",
  };
  let current,
    saved,
    coords,
    index = 0,
    version = 0,
    controller,
    importVersion = 0;
  const setSVG = (svg, plot) => {
    svg.setAttribute("viewBox", "0 0 " + plot.W + " " + plot.H);
    svg.innerHTML = plot.svg;
  };
  function save(name, body, type) {
    const url = URL.createObjectURL(new Blob([body], { type }));
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function draw() {
    if (!current || el("record").hidden) return;
    const { certificate: c, frames } = current.result;
    const frame = frames[index];
    const gate = Number(c.threshold_upper_ticks / 693147180559946n);
    const before = el("gross").checked;
    el("rawKey").hidden = !before;
    const svg = el("plot");
    coords = Charts.evidence(svg.clientWidth, frames, c.threshold_upper_ticks, index, before);
    setSVG(svg, coords);
    svg.setAttribute(
      "aria-label",
      "After-debit evidence in bits across " +
        frames.length +
        " blocks. Selected block " +
        (index + 1) +
        " has " +
        amount(frame.net) +
        " bits. Gate " +
        gate +
        " bits.",
    );
    el("look").max = frames.length;
    el("look").value = index + 1;
    el("look").setAttribute(
      "aria-valuetext",
      "Block " + (index + 1) + " of " + frames.length + ", " + amount(frame.net) + " bits",
    );
    el("back").disabled = index === 0;
    el("forward").disabled = el("last").disabled = index === frames.length - 1;
    put("blockId", "Block " + (index + 1) + " of " + frames.length);
    put("blockSlots", fmt(frame.count) + " slots");
    put("net", amount(frame.net));
    let desc;
    if (!frame.eligible)
      desc = frame.full ? "No look at this block" : "Incomplete block · no decision";
    else if (frame.net >= c.threshold_upper_ticks) desc = "First eligible crossing";
    else if (index === frames.length - 1) desc = "No crossing · timeout";
    else desc = "Below the gate";
    put("decision", desc);
    put("sum", amount(frame.score) + " bits");
    put("debit", "−" + amount(frame.debit) + " bits");
    put("gate", gate + " bits");
    put("target", gate + "-bit gate");
    put("choice", frame.choice + 1 + " of " + current.result.menu.length);
    put("mismatch", fmt(frame.counts.slice(8, 24).reduce((u, v) => u + v, 0n)));
    const exp = "Display rounded to 0.001 bits. Decisions use integer ticks.";
    put(
      "rounding",
      c.max_total_standard_robustness
        ? "The full 480-unit allowance applies at every look. " + exp
        : "The basic arm permits zero prior standard robustness. " + exp,
    );
    put("exact", "Net " + fmt(frame.net) + " / gate " + fmt(c.threshold_upper_ticks) + " ticks");
    const table = el("bodyCounts");
    table.replaceChildren();
    for (const [x, y] of [
      [0, 0],
      [0, 1],
      [1, 0],
      [1, 1],
    ]) {
      const row = document.createElement("tr");
      const title = document.createElement("th");
      title.scope = "row";
      title.textContent = x + " " + y;
      row.append(title);
      for (let k = 0; k < 8; k++) {
        const td = document.createElement("td");
        const a = k >> 2,
          b = (k >> 1) & 1,
          d = k & 1;
        td.textContent = fmt(frame.counts[x + 2 * y + 4 * a + 8 * b + 16 * d]);
        row.append(td);
      }
      table.append(row);
    }
  }
  function geometry() {
    if (!current || el("record").hidden) return;
    const c = current.result.certificate,
      g = c.plan.geometry,
      e = c.enclosure;
    const box = el("cone"),
      image = Charts.cones(box.clientWidth, g);
    const split = Number(g.d_mm[0] + g.d_mm[1]) / 2000;
    put(
      "geoCaption",
      "One slot at " +
        split.toLocaleString("en-US", { maximumFractionDigits: 4 }) +
        " m station spacing. Solid lines show sends and dashed lines show return deadlines.",
    );
    // Hide numerically degenerate slices. Enclosures above were verified in integer arithmetic.
    const normal =
      Number.isFinite(image.D) &&
      image.poly.length >= 3 &&
      !/Infinity|NaN/.test(image.svg) &&
      image.separated &&
      image.D > 0 &&
      image.D <= 9999 &&
      Math.max(...g.gates_ps.map(Number)) < 1000000000;
    box.toggleAttribute("hidden", !normal);
    if (normal) setSVG(box, image);
    else {
      box.replaceChildren();
      put(
        "geoCaption",
        "This scale is outside the illustrated slice. The integer enclosure is shown.",
      );
    }
    put("axial", e.axial_mm.map(length).join(" – ") + " m");
    put("radius", length(e.radius_mm) + " m");
    put("slack", fmt(e.epoch_slack_ps) + " ps");
    put("distance", g.d_mm.map(length).join(" – ") + " m");
    put(
      "window",
      "Checked window relative to slot zero, from " +
        fmt(e.window_ps[0] - g.t0_ps) +
        " to " +
        fmt(e.window_ps[1] - g.t0_ps) +
        " ps.",
    );
    const close = g.gates_ps.reduce((a, b) => (a > b ? a : b));
    const wholeSlot = g.period_ps * (1000000000n - g.drift_ppb) > close * 1000000000n;
    put(
      "spacing",
      wholeSlot
        ? "The drift-adjusted period exceeds the latest gate. Check physical slot attribution independently."
        : "Caution. Separation from sync through the latest gate is unconfirmed. The registered job checker would reject this profile.",
    );
    put(
      "geoLimit",
      (normal ? "The shaded lens is a single axial slice at the midpoint distance. " : "") +
        "The bounds include the stated uncertainties for the entire consumed prefix. Their physical accuracy requires independent measurement.",
    );
  }
  function bindings(c) {
    const p = c.plan;
    const data = [
      ["Job", p.job],
      ["Source", p.source],
      ["Schedule", p.schedule + " · " + p.extension],
      ["Attempt", p.attempt + " of " + p.slots],
      ["False acceptance", "1 / " + fmt(c.risk_denominator) + " per attempt"],
      ["Total robustness", String(c.max_total_standard_robustness)],
      ["Epoch", p.geometry.epoch + " · " + p.geometry.t0_ps + " ps"],
      [
        "Claimed cylinder",
        p.geometry.target_mm.slice(0, 2).map(length).join(" – ") +
          " m, radius " +
          length(p.geometry.target_mm[2]) +
          " m",
      ],
      ["Claimed window", p.geometry.window_ps.map(fmt).join(" – ") + " ps"],
      ["Calibration", p.source_sha256],
      ["Plan SHA-256", c.plan_sha256],
      ["Trace chain", c.chain_sha256],
    ];
    const d = el("bindings"),
      list = el("assumptions");
    d.replaceChildren();
    list.replaceChildren();
    for (const [key, value] of data) {
      const pair = document.createElement("div"),
        t = document.createElement("dt"),
        v = document.createElement("dd");
      t.textContent = key;
      v.textContent = value;
      pair.append(t, v);
      d.append(pair);
    }
    for (const a of p.assumptions) {
      const li = document.createElement("li");
      li.textContent = a;
      list.append(li);
    }
  }
  function render(view) {
    current = view;
    const { key, result } = view,
      { certificate: c, frames } = result;
    index = frames.length - 1;
    el("status").hidden = true;
    el("record").hidden = false;
    for (const id of sampleNames) el(id).setAttribute("aria-pressed", String(id === key));
    el("custom").hidden = !saved;
    el("try").hidden = key === "custom";
    el("try").open = false;
    put("failure", "");
    put("evidence", evidence[c.plan.evidence]);
    const hit = c.status === "CROSSING";
    put(
      "headline",
      hit
        ? "First crossing at block " + fmt(c.frames)
        : "Timeout after " + fmt(c.frames) + (c.frames === 1n ? " block" : " blocks"),
    );
    const raw = ["laboratory", "timed-lab", "packed-replay"].includes(c.plan.evidence);
    put(
      "boundary",
      note[key] ??
        (raw
          ? "The original raw prefix matched every recorded block. "
          : "Only the binned transcript was checked. ") +
          (c.reason === "premature-eof" ? "The stream ended early. " : "") +
          "A plan pin cannot establish physical location or provenance.",
    );
    put("slots", fmt(c.consumed));
    put("remaining", "of " + fmt(c.plan.expected_slots) + " scheduled");
    put(
      "what",
      "The pinned plan, " +
        fmt(c.frames) +
        " ordered blocks, " +
        (raw ? "raw data hashes, " : "") +
        "factor choices, resource debit and enclosure agree with the certificate. " +
        (hit
          ? "This was the first eligible crossing under that plan."
          : "No eligible crossing occurred in this prefix."),
    );
    el("gross").checked = false;
    bindings(c);
    geometry();
    draw();
  }
  async function showExample(key) {
    version++;
    const token = version;
    if (key === "custom" && saved) {
      render(saved);
      return;
    }
    el("record").hidden = true;
    el("status").hidden = false;
    put("status", "Checking the selected example…");
    try {
      const source = EXAMPLES[key],
        result = await BellCheck.verify(source);
      if (token === version) render({ key, result, source });
    } catch (e) {
      if (token === version) put("status", "Check failed. " + e.message);
    }
  }
  for (const id of sampleNames) el(id).addEventListener("click", () => showExample(id));
  function seek(i) {
    index = Math.max(0, Math.min(i, current.result.frames.length - 1));
    draw();
  }
  el("back").onclick = () => seek(index - 1);
  el("forward").onclick = () => seek(index + 1);
  el("last").onclick = () => seek(current.result.frames.length - 1);
  el("look").oninput = (e) => seek(Number(e.target.value) - 1);
  el("gross").onchange = draw;
  el("plot").onpointerdown = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - rect.left) * coords.W) / rect.width;
    seek(Math.round(((x - coords.L) / (coords.R - coords.L)) * (coords.n - 1)));
  };
  window.addEventListener("resize", () => {
    draw();
    geometry();
  });
  for (const [id, field, name] of [
    ["downloadPlan", "planText", "plan.json"],
    ["downloadTrace", "traceText", "trace.jsonl"],
    ["downloadCert", "certificateText", "certificate.json"],
  ]) {
    el(id).onclick = () => save(name, current.source[field], "application/octet-stream");
  }
  el("downloadCSV").onclick = () => {
    const h =
      "block,slots,consumed,candidate_one_based,increment_ticks,gross_ticks,debit_ticks,net_ticks,threshold_ticks,eligible\n";
    const { frames, certificate: c } = current.result;
    save(
      "block-ledger.csv",
      h +
        frames
          .map(
            (f) =>
              [
                f.id,
                f.count,
                f.used,
                f.choice + 1,
                f.inc,
                f.score,
                f.debit,
                f.net,
                c.threshold_upper_ticks,
                f.eligible,
              ].join(",") + "\n",
          )
          .join(""),
      "text/csv",
    );
  };
  el("mutate").onchange = () => put("failure", "");
  el("breakIt").onclick = async () => {
    if (!current || current.key === "custom") return;
    const copy = { ...current.source },
      token = version;
    const rows = copy.traceText.trimEnd().split("\n");
    const change = el("mutate").value;
    if (change === "budget") {
      const c = BellCheck.parse(copy.certificateText);
      c.max_total_standard_robustness = 0n;
      copy.certificateText = BellCheck.line(c);
    } else if (change === "row") {
      const b = BellCheck.parse(rows[0] + "\n");
      b.counts[0]--;
      b.counts[1]++;
      rows[0] = BellCheck.canonical(b);
      copy.traceText = rows.join("\n") + "\n";
    } else if (change === "plan") {
      const p = BellCheck.parse(copy.planText);
      p.geometry.window_ps[1]++;
      copy.planText = BellCheck.line(p);
    } else copy.traceText = rows.slice(0, -1).join("\n") + "\n";
    try {
      await BellCheck.verify(copy);
      if (version === token) put("failure", "Unexpected acceptance. Do not rely on this check.");
    } catch (e) {
      if (version === token) put("failure", "Rejected. " + e.message);
    }
  };
  const dialog = el("files");
  const clearAction = () => {
    importVersion++;
    if (controller) controller.abort();
    el("loadBtn").disabled = false;
    put("progress", "");
  };
  el("openFiles").onclick = () => {
    clearAction();
    dialog.showModal();
  };
  el("dismiss").onclick = () => dialog.close();
  dialog.addEventListener("close", clearAction);
  el("load").oninput = clearAction;
  el("load").onreset = () => {
    clearAction();
    if (current?.key === "custom") showExample("transfer");
    saved = null;
    el("custom").hidden = true;
  };
  const chosen = (id) => el(id).files[0];
  async function asText(file, max) {
    if (!file || !file.size || file.size > max)
      throw new Error("File is empty or exceeds the documented limit");
    return BellCheck.decode(await file.arrayBuffer());
  }
  el("load").onsubmit = async (e) => {
    e.preventDefault();
    clearAction();
    controller = new AbortController();
    const token = importVersion,
      signal = controller.signal;
    el("loadBtn").disabled = true;
    put("progress", "Reading locally…");
    try {
      const raw = chosen("rawFile"),
        pin = el("pin").value;
      const [planText, traceText, certificateText] = await Promise.all([
        asText(chosen("planFile"), BellCheck.limits.record),
        asText(chosen("traceFile"), BellCheck.limits.trace),
        asText(chosen("certFile"), BellCheck.limits.record),
      ]);
      if (token !== importVersion) return;
      const input = { planText, traceText, certificateText, pin };
      const result = await BellCheck.verify({
        ...input,
        signal,
        readRaw: raw
          ? async (start, n) => new Uint8Array(await raw.slice(start, start + n).arrayBuffer())
          : null,
        onFrame: async (i, n) => {
          if (token === importVersion && (raw || i % 128 === 0))
            put("progress", "Checked " + fmt(n) + " slots…");
          if (i % 128 === 0) await new Promise((resolve) => setTimeout(resolve, 0));
        },
      });
      if (token !== importVersion) return;
      version++;
      saved = { key: "custom", result, source: input };
      render(saved);
      dialog.close();
      el("custom").focus();
    } catch (err) {
      if (token === importVersion)
        put("progress", "Rejected. " + err.message + ". The previous record is unchanged.");
    } finally {
      if (token === importVersion) el("loadBtn").disabled = false;
    }
  };
  showExample("transfer");
})();
