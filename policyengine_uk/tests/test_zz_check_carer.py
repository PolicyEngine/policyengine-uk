"""Throwaway check: not for the pull request."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
EX = "carers_allowance_weekly_earnings_above_limit"
ANNUAL = "carers_allowance_earnings"


def people(year, rows, nation="ENGLAND"):
    return {
        "people": {
            f"p{i}": {k: {year: v} for k, v in r.items()} for i, r in enumerate(rows)
        },
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(len(rows))},
        "households": {
            f"h{i}": {"members": [f"p{i}"], "country": {year: nation}}
            for i in range(len(rows))
        },
    }


def test_more():
    from policyengine_core.reforms import Reform

    out = []

    def show(name, sim, year, *names):
        out.append(
            f"{name} {year}: "
            + "; ".join(
                f"{n[:26]}={np.round(np.asarray(sim.calculate(n, year)).astype(float), 3).tolist()}"
                for n in names
            )
        )

    base = Simulation(situation=people(2024, [dict(age=40)])).tax_benefit_system

    def update(**attributes):
        new = type(ANNUAL, (type(base.variables[ANNUAL]),), attributes)

        class Update(Reform):
            def apply(self):
                self.update_variable(new)

        return Update

    three = (EX, ANNUAL, "carers_allowance")
    man = dict(age=45, care_hours=40, gender="MALE", self_employment_income=9000)
    woman = man | dict(gender="FEMALE")
    small = woman | dict(self_employment_income=7852.52)
    mask = update(defined_for="is_female")
    show("mask", Simulation(situation=people(2024, [man, woman, small]), reform=mask), 2024, *three)
    show("mask reversed", Simulation(situation=people(2024, [small, woman, man]), reform=mask), 2024, *three)
    show("no reform", Simulation(situation=people(2024, [man, woman, small])), 2024, *three)
    # a formula of the reform's own from 2025 leaves 2024 on the days of the year
    dated = update(formula_2025=lambda person, period, parameters: person("age", period) * 0 + 9000)
    s = people(2024, [small])
    s["people"]["p0"]["self_employment_income"][2025] = 7852.52
    s["people"]["p0"]["care_hours"][2025] = 40
    s["people"]["p0"]["age"][2025] = 46
    sim = Simulation(situation=s, reform=dated)
    show("dated", sim, 2024, *three)
    show("dated", sim, 2025, *three)
    # the taper's first and second years
    for year in (2029, 2030, 2031):
        for nation in ("ENGLAND", "NORTHERN_IRELAND", "SCOTLAND"):
            sim = Simulation(
                situation=people(year, [dict(age=45, care_hours=40, self_employment_income=12500), dict(age=45, care_hours=40, employment_income=12500)], nation)
            )
            show(f"taper {nation}", sim, year, *three)
    # a made-up dataset, in its own year and later ones
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            dict(
                person_id=[1, 2],
                person_benunit_id=[1, 2],
                person_household_id=[1, 2],
                age=[45, 45],
                care_hours=[40.0, 40.0],
                self_employment_income=[7852.52, 7874.10],
            )
        ),
        benunit=pd.DataFrame(dict(benunit_id=[1, 2])),
        household=pd.DataFrame(
            dict(
                household_id=[1, 2],
                household_weight=[1.0, 1.0],
                region=["LONDON", "WALES"],
                tenure_type=["OWNED_OUTRIGHT"] * 2,
                rent=[0.0, 0.0],
                council_tax=[0.0, 0.0],
            )
        ),
        fiscal_year=2024,
    )
    sim = Microsimulation(dataset=data)
    show("dataset", sim, 2024, "self_employment_income", *three)
    show("dataset", sim, 2026, "self_employment_income", *three)
    raise AssertionError("RESULT\nRESULT " + "\nRESULT ".join(out))
