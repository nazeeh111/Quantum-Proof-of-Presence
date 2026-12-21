"""Transfer the paired first-hit probabilities to conditional service margins.

Good execution must enclose both alternative clocks, with all timeouts
preserved. A bounded envelope failure pays twice unless the user supplies a
joint guarantee elsewhere. The input profile is hypothetical.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import delivery as pipeline
from scripts import paired_lead as evidence
from scripts.edgeworth import req
from scripts.law_link import GOAL, PPB

OUT = ROOT / "results/lead-delivery.json"


def bounds(rows, profile, kind):
    spec = pipeline.profile(profile)
    g = pipeline.plans()
    early0 = pipeline.origin(spec, kind)[0]
    t = range(1, evidence.END + 1)
    early = {
        i: early0 + pipeline.last_slot(g, 250000 * i)[0] + spec["transport"][0]
        for i in t
    }
    late = {
        i: pipeline.pipeline(spec, kind, g, 1000, 250000 * i)["finish_upper_ps"]
        for i in t
    }
    req(
        list(early.values()) == sorted(early.values())
        and list(late.values()) == sorted(late.values()),
        "nonmonotone receipt clock",
    )
    req(all(early[i] <= late[i] for i in t), "receipt envelope")
    data = {}
    for name, item in sorted(rows.items()):
        k = int(name)
        # r >= t+k on the lower event. On its complement and both hits, r <= t+k-1.
        slowest = min(early[i + k] - late[i] for i in t if i + k <= evidence.END)
        fastest = max(late[min(evidence.END, i + k - 1)] - early[i] for i in t)
        a, b = item["both_return_shift"]
        charge = 2 * spec["bad_ppb"]
        data[name] = {
            "floor_ps_if_gap_at_least_k": slowest,
            "ceiling_ps_if_gap_below_k": fastest,
            "both_and_at_least_floor_lower_ppb": max(0, a - charge),
            "both_and_above_ceiling_upper_ppb": min(PPB, b + charge),
            "max_bad_ppb_for_lower": (a - GOAL) // 2 if a >= GOAL else None,
            "max_bad_ppb_for_upper": (GOAL - 1 - b) // 2 if b < GOAL else None,
        }
    lower = max(
        (
            v["floor_ps_if_gap_at_least_k"]
            for v in data.values()
            if v["both_and_at_least_floor_lower_ppb"] >= GOAL
        ),
        default=None,
    )
    upper = min(
        (
            v["ceiling_ps_if_gap_below_k"]
            for v in data.values()
            if v["both_and_above_ceiling_upper_ppb"] < GOAL
        ),
        default=None,
    )
    req(lower is None or upper is None or lower <= upper, "incompatible bounds")
    return {
        "target_lead_ps": [lower, upper],
        "strict_lead_under_profile": lower is not None and lower > 0,
        "cases": data,
    }


def calculate(base, raw):
    outcomes = base["lead_seconds"]
    return {
        "scope": "Conditional paired receipt. Both procedures must cross by block 240. Receipt may follow. No measured service assumptions.",
        "per_job_bad_ppb": pipeline.profile(raw)["bad_ppb"],
        "profile_sha256": pipeline.sha(raw),
        "target_ppb": GOAL,
        "proof_sha256": pipeline.sha(evidence.OUT.read_bytes()),
        "clocks": {k: bounds(outcomes, raw, k) for k in ("cold", "warm")},
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--profile", type=Path, help="hypothetical alternative bell-delivery/1 profile"
    )
    p.add_argument("--write", type=Path)
    a = p.parse_args()
    base = json.loads(evidence.OUT.read_bytes())
    out = calculate(base, pipeline.EXAMPLE.read_bytes())
    if a.write:
        with a.write.open("x", encoding="ascii") as f:
            json.dump(out, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        req(out == json.loads(OUT.read_bytes()), "different conditional service result")
    if a.profile:
        out = calculate(base, a.profile.read_bytes())
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
