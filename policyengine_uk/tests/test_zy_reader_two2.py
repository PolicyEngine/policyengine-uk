"""Named cases for a reader's comparison of two versions. Not for the pull request."""

import pytest


def test_reader_two2():
    import numpy as np

    from policyengine_uk import Simulation

    lines = []

    def run(label, people, outs, year, unit=None, region="LONDON", rent=0):
        names = list(people)
        simulation = Simulation(
            situation={
                "people": {n: {k: {year: v} for k, v in p.items()} for n, p in people.items()},
                "benunits": {"b": {"members": names, **{k: {year: v} for k, v in (unit or {}).items()}}},
                "households": {"h": {"members": names, "region": {year: region}, "rent": {year: rent}, "council_tax": {year: 1300}}},
            }
        )
        got = []
        for out in outs:
            try:
                got.append(f"{out}={float(np.sum(simulation.calculate(out, year))):.2f}")
            except Exception as e:
                got.append(f"{out}=STOPS {type(e).__name__}")
        lines.append(label + " | " + " ".join(got))

    OUT = ["sda", "tax_credits_current_year_income", "WTC_maximum_rate", "working_tax_credit", "child_tax_credit", "household_net_income"]
    known = {"meets_wtc_childcare_partner_exception": True}
    for year, full in ((2016, 4461.60), (2019, 4752.80), (2024, 5881.20)):
        for label, x in {
            "sda alone": {},
            "esa a penny less": {"esa_contrib_reported": full - 0.01},
            "esa the same": {"esa_contrib_reported": full},
            "esa the same, exception entered": {"esa_contrib_reported": full, **known},
            "esa the same, exception entered, no sda": {"esa_contrib_reported": full, "sda_reported": 0, **known},
            "war widow the same": {"war_widows_pension": full},
        }.items():
            run(
                f"rep {year} {label}",
                {
                    "w": {"age": 35, "is_claimant_or_partner": True, "hours_worked": 832, "employment_income": 9152, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1},
                    "s": {"age": 35, "is_claimant_or_partner": True, "sda_reported": 1, **x},
                    "c": {"age": 5, "childcare_expenses": 7800},
                    "d": {"age": 7, "childcare_expenses": 7800},
                },
                OUT, year, unit={"would_claim_uc": False},
            )
    pytest.fail("\n".join(["TWOB", *["M " + x for x in lines]]), pytrace=False)
