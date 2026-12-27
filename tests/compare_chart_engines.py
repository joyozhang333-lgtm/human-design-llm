"""Offline, opt-in cross-check. See docs/chart-validation.md for reference setup."""
from __future__ import annotations

import json
import subprocess
from collections import Counter
from datetime import UTC, datetime, timedelta

from human_design.engine import calculate_chart

DATES = [datetime(1950, 1, 1, tzinfo=UTC) + i * timedelta(days=103, minutes=137) for i in range(256)]

# Run one Node process for the whole batch. References only see generated timestamps.
NATAL = """
import {calculateHumanDesign} from 'natalengine/humandesign';
const charts = JSON.parse(process.argv[1]).map(([date, hour]) => {
  const c = calculateHumanDesign(date, hour, 0);
  return {
    type: c.type.name, authority: c.authority.name, profile: c.profile.numbers,
    definition: c.definition, centers: c.centers.definedNames, channels: c.channels.map(x => x.gates),
    personality: c.gates.personality, design: c.gates.design
  };
});
console.log(JSON.stringify(charts));
"""


def reference_charts():
    # Only the offline calculation part of the pinned reference, prepared by the operator.
    import hd_reference

    dates = [[t.date().isoformat(), t.hour + t.minute / 60] for t in DATES]
    natal = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", NATAL, json.dumps(dates)], timeout=120,
    ))
    for t, first in zip(DATES, natal, strict=True):
        second = hd_reference.calculate_chart(t.year, t.month, t.day, t.hour, t.minute, 0)
        second["centers"] = second["defined_centers"]
        gates = set(second["all_active_gates"])
        second["channels"] = [pair for pair in hd_reference.CHANNELS if set(pair) <= gates]
        yield t, first, second


def compare(chart, other, counts):
    summary = chart.summary
    kind = summary.type.code
    kind = "Projector" if kind.endswith("projector") else kind.removeprefix("pure-").replace("-", " ").title()
    auth = summary.authority.code
    auth = {
        "solar-plexus": "Emotional", "ego-projected": "Ego", "ego-manifested": "Ego",
        "outer-authority": "Mental", "spleen": "Splenic",
    }.get(auth, auth.title())
    centers = {"solar": "solar-plexus", "Solar Plexus": "solar-plexus", "Self": "g"}
    counts["type"] += kind == other["type"]
    counts["authority"] += auth == other["authority"].split("/")[0].removesuffix(" Authority")
    counts["profile"] += summary.profile.code.replace("-", "/") == other["profile"]
    counts["centers"] += {c.code for c in chart.centers if c.defined} == {
        centers.get(name, name.lower()) for name in other["centers"]
    }
    counts["channels"] += {tuple(sorted(c.gates)) for c in chart.channels} == {
        tuple(sorted(gates)) for gates in other["channels"]
    }
    if "definition" in other:
        groups = summary.definition.code.removeprefix("simple-").removeprefix("wide-")
        counts["definition"] += groups.replace("-", " ").title() + " Definition" == other["definition"]
    names = {"N.Node": "north-node", "S.Node": "south-node", "northNode": "north-node", "southNode": "south-node"}
    for side in ("personality", "design"):
        reference = {names.get(p, p.lower()): a for p, a in other[side].items()}
        actual = {a.planet_code: a for a in getattr(chart, side).activations}
        assert set(reference) == set(actual) and len(actual) == 13
        for planet, activation in actual.items():
            gate = activation.gate == reference[planet]["gate"]
            counts["gate"] += gate
            counts["gate.line"] += gate and activation.line == reference[planet]["line"]


if __name__ == "__main__":
    natal, geode = Counter(), Counter()
    for instant, first, second in reference_charts():
        product = calculate_chart(instant)
        compare(product, first, natal)
        compare(product, second, geode)
    print("charts", len(DATES), "activations", 26 * len(DATES))
    print("NatalEngine", dict(natal))
    print("human-design-py", dict(geode))
