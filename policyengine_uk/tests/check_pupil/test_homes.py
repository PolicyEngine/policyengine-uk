"""Results for made-up homes, with and without housing costs entered."""

import base64
import hashlib
import json
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import homes  # noqa: E402

from policyengine_uk import Simulation  # noqa: E402
from policyengine_uk.system import system  # noqa: E402

OUT = Path("/tmp/check_pupil")
NEW = {
    "housing_costs_minimum_guarantee_addition",
    "pension_credit_eligible_housing_costs",
    "pension_credit_non_dependant_exception",
}
CHANGED = "pension_credit_eligible_housing_costs" in system.variables


def run(drawn, year, costs):
    tables, first = homes.tables(drawn, year, costs, CHANGED)
    return Simulation(situation=tables), first


def pence(sim, name, year, pick=slice(None)):
    values = np.asarray(sim.calculate(name, year), float)[pick]
    return [round(float(v) * 100) for v in values]


def fingerprints(sim, year):
    groups, count = {}, 0
    for name in sorted(system.variables):
        variable = system.variables[name]
        file = sys.modules[type(variable).__module__].__file__ or ""
        if name in NEW or str(variable.definition_period) not in ("year", "YEAR"):
            continue
        if not variable.formulas or not any(
            part in file for part in ("/gov/dwp/", "/local_authorities/", "/income/")
        ):
            continue
        try:
            values = np.asarray(sim.calculate(name, year))
        except Exception as error:  # a variable that no simulation can work out
            values = np.array([len(type(error).__name__)])
        count += 1
        if values.dtype.kind in "bif":
            groups.setdefault(name[:2], hashlib.sha1()).update(values.tobytes())
    whole = hashlib.sha1("".join(g.hexdigest() for g in groups.values()).encode())
    return f"{count} variables {whole.hexdigest()[:16]}"


@pytest.mark.parametrize("year", homes.YEARS)
def test_year(year):
    drawn = homes.draw(year)
    sim, first = run(drawn, year, False)
    data = dict(
        pc0=pence(sim, "pension_credit", year, first),
        net0=pence(sim, "household_net_income", year),
        hb0=pence(sim, "housing_benefit", year, first),
    )
    if CHANGED:
        with_costs, _ = run(drawn, year, True)
        for key, name, pick in (
            ("pc", "pension_credit", first),
            ("net", "household_net_income", slice(None)),
            ("hb", "housing_benefit", first),
        ):
            after = pence(with_costs, name, year, pick)
            data[key] = [a - b for a, b in zip(after, data[key + "0"])]
    text = json.dumps(data, separators=(",", ":"))
    packed = base64.b85encode(zlib.compress(text.encode(), 9)).decode()
    parts = [packed[i : i + 385] for i in range(0, len(packed), 385)]
    (OUT / f"data{year}.txt").write_text(
        "\n".join(f"@{year}{n:02d} {p}" for n, p in enumerate(parts))
    )
    (OUT / f"check{year}.txt").write_text(f"CHECK {year} {fingerprints(sim, year)}")


@pytest.mark.skipif(not CHANGED, reason="needs the new inputs")
@pytest.mark.parametrize("year", homes.YEARS)
def test_alone(year):
    """The first homes of each year give the same on their own."""
    drawn = homes.draw(year)[:4]
    sim, first = run(homes.draw(year), year, True)
    together = pence(sim, "pension_credit", year, first)[:4]
    alone = [
        pence(run([one], year, True)[0], "pension_credit", year, [0])[0]
        for one in drawn
    ]
    same = sum(abs(a - b) <= 1 for a, b in zip(alone, together))
    (OUT / f"alone{year}.txt").write_text(f"ALONE {year} {same} of 4 the same")
