"""Named cases for a reader's comparison of two versions. Not for the pull request."""

import pytest


def test_reader_more():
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

    OUT = ["sda", "working_tax_credit", "child_tax_credit", "housing_benefit", "household_net_income"]
    known = {"meets_wtc_childcare_partner_exception": True}
    ill = {
        "nothing": {"sda_reported": 0},
        "esa 7000, no sda": {"sda_reported": 0, "esa_contrib": 7000},
        "esa 7000": {"esa_contrib": 7000},
        "esa 7000, exception entered": {"esa_contrib": 7000, **known},
        "esa 4000": {"esa_contrib": 4000},
        "ib 7000": {"incapacity_benefit": 7000},
        "war widow 9000": {"war_widows_pension": 9000},
        "jsa 3000, wpa 6000": {"jsa_contrib": 3000, "widowed_parents_allowance": 6000},
    }
    for year in (2016, 2024):
        for cost in (0, 9100):
            for label, x in ill.items():
                run(
                    f"wtc {year} childcare {cost} {label}",
                    {
                        "w": {"age": 35, "is_claimant_or_partner": True, "hours_worked": 832, "employment_income": 9152, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1},
                        "s": {"age": 35, "is_claimant_or_partner": True, "sda_reported": 1, **x},
                        "c": {"age": 5, "childcare_expenses": cost},
                    },
                    OUT, year, unit={"would_claim_uc": False},
                )
    # Pension-age Housing Benefit: £20 of a couple's earnings.
    for label, x in {"nothing": {"sda_reported": 0}, "sda": {}, "ib": {"incapacity_benefit": 7000}, "ib, no sda": {"sda_reported": 0, "incapacity_benefit": 7000},
                     "esa": {"esa_contrib": 7000}, "esa, no sda": {"sda_reported": 0, "esa_contrib": 7000}, "war widow": {"war_widows_pension": 9000}}.items():
        run(
            f"hb 2018 {label}",
            {
                "p": {"age": 72, "is_claimant_or_partner": True, "state_pension_reported": 8000, "employment_income": 2080, "housing_benefit_reported": 1},
                "q": {"age": 60, "is_claimant_or_partner": True, "sda_reported": 1, **x},
            },
            ["sda", "housing_benefit_applicable_income", "housing_benefit", "pension_credit", "council_tax_benefit", "household_net_income"], 2018, unit={"would_claim_uc": False}, rent=6240,
        )
    pytest.fail("\n".join(["MORE", *["M " + x for x in lines]]), pytrace=False)
