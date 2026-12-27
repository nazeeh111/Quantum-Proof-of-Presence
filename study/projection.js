// The cost rank is shared across the two services only for the paired
// claim. Marginal curves have separate extrema at each plotted second.
function laggedOrders(rows, cost) {
  return [0, 1, 2].map((index) => {
    let limit = null;
    for (let j = 0; j < rows.length; j++) {
      const v = rows[j][index],
        d = cost[cost.length - 1 - j];
      if (v === null || d === null) continue;
      if (limit === null || limit > v + d) limit = v + d;
    }
    return limit;
  });
}

function allocationCurve(hits, cost, n, first, last) {
  const m = cost.length,
    den = n * m,
    rows = [];
  for (let t = first; t <= last; t++) {
    let worst = 0,
      best = den,
      total = 0,
      k = 0;
    for (let j = m - 1; j >= 0; j--) {
      const threshold = cost[j] === null ? -Infinity : t * ns - cost[j];
      while (k < hits.length && hits[k][0] <= threshold) k++;
      const count = k > 0 ? hits[k - 1][1] : 0;
      worst = Math.max(worst, count * m - (m - j - 1) * n);
      best = Math.min(best, count * m + j * n);
      total += count;
    }
    const prev = rows.at(-1);
    const entry = [t, worst / den, best / den, total / den];
    if (!prev || entry.slice(1).some((z, j) => z !== prev[j + 1]))
      rows.push(entry);
  }
  return rows;
}

function projection(reset) {
  const scenario = $("regime").value,
    clock = $("prep").value;
  const arm = $("candidate").value,
    factor = Number($("penalty").value);
  const v = DATA.transfer,
    panel = v.cases[scenario][clock];
  // Round additional finite nanoseconds up. Missing deliveries stay missing.
  const adjust = (a) =>
    v.delays[a].map((x) => (x === null ? null : Math.ceil((x * factor) / 100)));
  const extra = Number($("shortfall").value);
  const delays = [
    adjust("completed").slice(extra).concat(Array(extra).fill(null)),
    adjust("paper_stop"),
  ];
  const labels = [arm, "paper_stop"];
  const focus = clock === "cold" ? 600 : 0;
  if (reset) $("tail").checked = false;
  const start = $("tail").checked ? 0 : focus;
  const ends = labels.map(
    (a, j) =>
      ((panel[a].hits.at(-1)?.[0] || 0) +
        delays[j].filter((d) => d !== null).at(-1)) /
      ns,
  );
  const full = Math.max(
    focus + 360,
    ...ends.map((x) => 60 * Math.ceil(x / 60)),
  );
  $("tailBox").hidden = full <= focus + 360 && !focus;
  const end = $("tail").checked ? full : focus + 360;
  current.labels = labels;
  current.series = labels.map((a, j) =>
    allocationCurve(panel[a].hits, delays[j], v.n, start, end),
  );
  const paired = laggedOrders(panel["vs_stop." + arm].ranks, delays[0]);
  const projected = labels.map((a, j) =>
    laggedOrders(panel[a].ranks, delays[j]),
  );
  put("source", "Projection · 2,048 simulated days · 280 recorded delays");
  put("heading", "How delays affect acceptance");
  const setup =
    clock === "cold"
      ? "Cold includes 30 s of startup and the entire calibration history."
      : clock === "share"
        ? "One thirty-second of preparation is charged as a cost share. This accounting share does not define a service deadline."
        : "A clean calibration history and prepared equipment are assumed ready.";
  put(
    "interpretation",
    setup +
      " Each band spans the smallest and largest possible acceptance fractions across pairings at that second. The unresolved delay stays infinite." +
      (extra
        ? " Sensitivity analysis after evaluation. We treat " +
          extra +
          " more candidate " +
          (extra === 1 ? "receipt" : "receipts") +
          " as missing."
        : "") +
      (arm === "completed"
        ? ""
        : " This candidate borrows the completed score’s delay profile."),
  );
  put(
    "units",
    "Showing elapsed seconds from " +
      start +
      " to " +
      end +
      ". Every assignment counts.",
  );
  put("axis", "Projected fraction delivered");
  const upper = paired[2];
  put(
    "finding",
    upper !== null && upper < 0
      ? "Projected paired lead of at least " + wall(-upper, 0) + " s"
      : paired[0] === null
        ? "The paired target has no finite time"
        : paired[0] >= 0
          ? "No uniform positive lead at this cost"
          : "A positive paired lead is unresolved",
  );
  const signed =
    paired[1] === null
      ? "The empirical paired difference is unbounded."
      : "Empirical difference " + wall(paired[1], 1) + " s.";
  put(
    "evidence",
    "At 97.725%, the candidate time minus the earliest stopped release has a simultaneous model interval of [" +
      wall(paired[0], 0) +
      ", " +
      wall(upper, 1) +
      "] s under the worst assignment. " +
      signed +
      " Both services must succeed. Negative values favor the candidate.",
  );
  put(
    "allocation",
    "Separate worst-assignment target times, in seconds. " +
      labels
        .map(
          (a, j) =>
            names[a] +
            " [" +
            wall(projected[j][0], 0) +
            ", " +
            wall(projected[j][2], 1) +
            "]",
        )
        .join(" · ") +
      ". The 95% limits cover simulation uncertainty. Transferring recorded delays is an assumption.",
  );
  $("allocation").hidden = false;
  $("coverageBox").hidden = true;
  const marks = [90, 120, 150, 180, 210, 240, 300].map((s) => s + focus);
  controls(end, 1, reset ? focus + 180 : Number($("time").value), marks, start);
}
