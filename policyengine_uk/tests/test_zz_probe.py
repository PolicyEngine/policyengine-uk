def test_probe():
    import pytest
    from policyengine_uk import Simulation

    rows = [
        (2016, {"employment_income": 43000}), (2015, {"employment_income": 42385}), (2016, {"employment_income": 50000}), (2015, {"employment_income": 50000}),
        (2016, {"employment_income": 43000, "personal_pension_contributions": 20000, "employer_pension_contributions": 40000}),
        (2016, {"employment_income": 40000, "savings_interest_income": 15000, "personal_pension_contributions": 20000, "employer_pension_contributions": 40000}),
        (2015, {"employment_income": 42385, "personal_pension_contributions": 20000, "employer_pension_contributions": 40000, "pension_input_share_before_9_july_2015": 0}),
        (2015, {"employment_income": 40000, "savings_interest_income": 15000, "personal_pension_contributions": 20000, "employer_pension_contributions": 40000, "pension_input_share_before_9_july_2015": 0}),
        (2016, {"employment_income": 42000, "employer_pension_contributions": 42000}),
        (2016, {"employment_income": 41856, "savings_interest_income": 1500, "personal_pension_contributions": 20000, "employer_pension_contributions": 76753}),
        (2016, {"employment_income": 43000, "savings_interest_income": 15000, "personal_pension_contributions": 20000, "employer_pension_contributions": 40000}),
        (2024, {"employment_income": 50000, "savings_interest_income": 15000, "personal_pension_contributions": 20000}),
    ]
    out = []
    for y, d in rows:
        got = []
        for c in ("SCOTLAND", "ENGLAND"):
            s = Simulation(situation={"people": {"a": {"age": {y: 45}, **{k: {y: v} for k, v in d.items()}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "country": {y: c}}}})
            got.append([round(float(s.calculate(v, y)[0]), 2) for v in ("income_tax", "personal_pension_contributions_tax", "received_allowances_savings_income")])
        out.append(f"P {y} {list(d.values())} {got}")
    s = Simulation(situation={"people": {n: {"age": {2016: 45}, "employment_income": {2016: 21000}, "savings_interest_income": {2016: 2000}} for n in "ab"}, "benunits": {n + "u": {"members": [n]} for n in "ab"}, "households": {n + "h": {"members": [n], "country": {2016: c}} for n, c in zip("ab", ("SCOTLAND", "ENGLAND"))}})
    s.tax_benefit_system.parameters.get_child("gov.hmrc.income_tax.rates.uk[0].rate").update(period="2016", value=0.22)
    s.tax_benefit_system.reset_parameter_caches(); s.reset_calculations()
    out.append(f"P uk22 {s.calculate('income_tax', 2016)}")
    pytest.fail("\n".join(["probe", *out]), pytrace=False)
