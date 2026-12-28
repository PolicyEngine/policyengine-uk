"""No rate scale may hold two equal thresholds on any date.

policyengine-core refuses such a scale from 3.49.26, but only when a formula
reads it on that date, so a fault in the years before a scheme starts can stay
hidden. This test reads the parameter files and builds no model.
"""

from math import isinf
from pathlib import Path

import yaml

import policyengine_uk

PARAMETERS = Path(policyengine_uk.__file__).parent / "parameters"


class TextDates(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):
    """Keeps dates as text: 0000-01-01 is not a Python date."""


TextDates.yaml_implicit_resolvers = {
    first: [pair for pair in pairs if pair[0] != "tag:yaml.org,2002:timestamp"]
    for first, pairs in TextDates.yaml_implicit_resolvers.items()
}


def full_date(key):
    parts = str(key).split("-")
    return "-".join([parts[0].zfill(4), *(parts[1:] + ["01", "01"])[:2]])


def history(threshold):
    values = threshold.get("values", threshold)
    return sorted(
        (full_date(key), entry.get("value") if isinstance(entry, dict) else entry)
        for key, entry in values.items()
        if str(key)[:4].isdigit()
    )


def value_on(dated, day):
    found = None
    for start, value in dated:
        if start <= day:
            found = value
    return found


def repeated(node, path):
    """(path, date) for each date on which two brackets share a threshold."""
    if not isinstance(node, dict):
        return
    if isinstance(node.get("brackets"), list):
        histories = [history(b["threshold"]) for b in node["brackets"]]
        for day in sorted({start for h in histories for start, _ in h}):
            on_day = [value_on(h, day) for h in histories]
            finite = [v for v in on_day if v is not None and not isinf(float(v))]
            if len(finite) != len(set(finite)):
                yield path, day
    for key, child in node.items():
        if key != "brackets":
            yield from repeated(child, f"{path}.{key}")


def test_no_scale_repeats_a_threshold():
    faults = []
    for file in PARAMETERS.rglob("*.yaml"):
        text = file.read_text()
        if "brackets:" in text:
            faults += repeated(
                yaml.load(text, TextDates), str(file.relative_to(PARAMETERS))
            )
    assert faults == []


def test_the_check_sees_a_repeat_before_the_start_date():
    scale = """
brackets:
  - threshold: {0000-01-01: 0}
  - threshold: {0000-01-01: 0, 2026-01-01: {value: 70}}
"""
    assert list(repeated(yaml.load(scale, TextDates), "s")) == [("s", "0000-01-01")]
