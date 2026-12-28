"""Named cases for a reader's comparison of two versions. Not for the pull request."""

import pytest


def test_reader_cases():
    import numpy as np

    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    lines = []

    def build(people, year, region, reform=None, unit=None, rent=0):
        names = list(people)
        return Simulation(
            situation={
                "people": {n: {k: {year: v} for k, v in p.items() if k in system.variables} for n, p in people.items()},
                "benunits": {"b": {"members": names, **{k: {year: v} for k, v in (unit or {}).items()}}},
                "households": {"h": {"members": names, "region": {year: region}, "rent": {year: rent}, "council_tax": {year: 1300}}},
            },
            reform=reform,
        )

    def run(label, people, outs, year=2026, region="LONDON", **o):
        for out in outs:
            try:
                value = f"{float(np.sum(build(people, year, region, **o).calculate(out, year))):.2f}"
            except Exception as e:
                value = f"STOPS {type(e).__name__}"
            lines.append(f"{label} | {out}={value}")

    # An age that disagrees with the date of birth.
    ALL = ["sda", "state_pension", "carers_allowance", "pension_credit", "universal_credit", "housing_benefit", "income_support", "tax_free_childcare",
           "council_tax_benefit", "household_benefits", "gov_spending", "household_net_income", "hbai_household_net_income", "income_tax", "benefit_cap_welfare_benefits"]
    run("bad dob", {"p": {"age": 65, "date_of_birth": 19601206, "sda_reported": 1}}, ALL, year=2027)
    run("bad dob, pension entered", {"p": {"age": 65, "date_of_birth": 19601206, "sda_reported": 1, "state_pension": 2000}}, ALL, year=2027)
    run("starts 6 december, pension entered", {"p": {"age": 65, "date_of_birth": 19600906, "sda_reported": 1, "state_pension": 9000}}, ["state_pension", "sda"], year=2026)
    # Working Tax Credit for a couple in 2024-25 with a child of 5.
    for label, x in {"no sda": {"sda_reported": 0}, "sda": {}, "sda, war widow": {"war_widows_pension": 9000}, "sda, esa": {"esa_contrib": 7000}, "sda, ib": {"incapacity_benefit": 7000}}.items():
        run("wtc " + label, {"w": {"age": 35, "is_claimant_or_partner": True, "hours_worked": 832, "employment_income": 6656, "working_tax_credit_reported": 1},
                             "s": {"age": 35, "is_claimant_or_partner": True, "sda_reported": 1, **x}, "c": {"age": 5}},
            ["sda", "working_tax_credit", "household_net_income"], year=2024, unit={"would_claim_uc": False})
    # Income Support and Housing Benefit in 2024-25, a premium for the allowance.
    for x in ({}, {"widowed_parents_allowance": 5881.20}, {"widowed_parents_allowance": 2000}):
        run(f"is {x}", {"p": {"age": 45, "is_parent": True, "income_support_reported": 4706, "sda_reported": 1, **x}, "c": {"age": 3}},
            ["sda", "income_support", "household_net_income"], year=2024, unit={"would_claim_IS": True, "would_claim_uc": False})
    # Pension Credit and Housing Benefit disregards for a pensioner who earns.
    for x in ({}, {"state_pension_reported": 9000}):
        run(f"pensioner earns {x}", {"p": {"age": 76, "sda_reported": 1, "employment_income": 1560, "housing_benefit_reported": 1, **x}}, ["sda", "pension_credit", "housing_benefit", "household_net_income"], rent=5200)
    # Unclaimed State Pension beside the allowance and a widowed parent's allowance.
    for x in ({}, {"incapacity_benefit": 2000}):
        run(f"unclaimed {x}", {"p": {"age": 76, "sda_reported": 1, "unclaimed_state_pension": 8000, **x}}, ["sda", "pension_credit_unclaimed_state_pension_income", "pension_credit"])
    if "sda_pre_overlap" in system.variables:
        # Everything that moves where the deduction is switched off and on.
        off = {"gov.dwp.sda.overlapping_benefits": {"2015-01-01.2100-12-31": []}}
        F = lambda **k: {"s": {"age": 47, "sda_reported": 1, **k}, "w": {"age": 41, "employment_income": 6000}, "c": {"age": 3, "childcare_expenses": 6000}}
        S = {"age": 57, "sda_reported": 1, "esa_contrib": 4857.32}
        for label, year, region, people in (("family 2018", 2018, "LONDON", F(incapacity_benefit=4641.0)), ("single 2021", 2021, "NORTHERN_IRELAND", {"p": S}),
                                            ("single 2022", 2022, "LONDON", {"p": S}), ("pensioner 2021", 2021, "LONDON", {"p": {"age": 85, "sda_reported": 1, "state_pension_reported": 5000}})):
            a, b = (build(people, year, region, reform=r) for r in (off, None))
            seen = []
            for name, variable in system.variables.items():
                if variable.definition_period != "year" or variable.value_type is not float or variable.is_input_variable():
                    continue
                try:
                    d = float(np.sum(b.calculate(name, year)) - np.sum(a.calculate(name, year)))
                except Exception:
                    continue
                if abs(d) > 0.05 and name in system.parameters(year).gov.dwp.sda.overlapping_benefits or abs(d) > 0.05 and ("payment" in name or "meal" in name or "benefit" in name or "allowance" in name or "credit" in name or "start" in name or "childcare" in name or name == "sda"):
                    seen.append(f"{name}={d:.0f}")
            for k in range(0, len(seen), 8):
                lines.append(f"moves {label}: " + " ".join(seen[k : k + 8]))
    pytest.fail("\n".join(["CASES", *["C " + x for x in lines]]), pytrace=False)
