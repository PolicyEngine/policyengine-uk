import pytest
from policyengine_uk import Simulation


def test_foster():
    out = []
    for foster in (True, False):
        for award in ({"pip_m_category": "STANDARD"}, {"armed_forces_independence_payment": 9_000}):
            y = 2024
            p = {"age": 40, "is_housing_benefit_approved_foster_parent_without_placement": foster, "housing_benefit_reported": 5_000, "employment_income": 14_500, **award}
            s = Simulation(situation={"people": {"p": {k: {y: v} for k, v in p.items()}}, "benunits": {"b": {"members": ["p"], "claims_universal_credit": {y: False}, "housing_benefit_shares_accommodation": {y: False}}}, "households": {"h": {"members": ["p"], "tenure_type": {y: "RENT_PRIVATELY"}, "brma": {y: "MAIDSTONE"}, "region": {y: "SOUTH_EAST"}, "rent": {y: 21_000}, "num_bedrooms": {y: 1}, "housing_benefit_unused_bedrooms": {y: 0}}}})
            out.append(f"MEASURED|{foster}|{list(award)[0]}|{s.calculate('housing_benefit', y).sum():.2f}")
    pytest.fail("\n".join(out))
