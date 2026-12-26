"""Throwaway check of early years. Not for merging."""


def test_early_years():
    import pytest

    from policyengine_uk import Simulation

    lines = ["BEGINH"]
    for year in range(2011, 2016):
        for kind, extra in (("no award", {}), ("flag", {"is_disabled_for_benefits": True})):
            row = [f"{year} {kind}"]
            for name in ("working_tax_credit", "child_tax_credit", "housing_benefit_applicable_amount", "housing_benefit", "income_support", "council_tax_reduction", "household_net_income"):
                s = {
                    "people": {
                        "a": {"age": {year: 35}, "employment_income": {year: 9000}, "hours_worked": {year: 1040}, "working_tax_credit_reported": {year: 1}, "child_tax_credit_reported": {year: 1}, "housing_benefit_reported": {year: 1}, **{k: {year: v} for k, v in extra.items()}},
                        "c": {"age": {year: 6}},
                    },
                    "benunits": {"b": {"members": ["a", "c"], "would_claim_uc": {year: False}}},
                    "households": {"h": {"members": ["a", "c"], "rent": {year: 5000}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "num_bedrooms": {year: 2}}},
                }
                try:
                    row.append(f"{name}={float(Simulation(situation=s).calculate(name, year).sum()):.2f}")
                except Exception as e:
                    row.append(f"{name}={type(e).__name__}")
            lines.append(" ".join(row))
    pytest.fail("\n".join(lines + ["ENDH"]), pytrace=False)
