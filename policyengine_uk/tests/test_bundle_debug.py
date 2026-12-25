import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "bundle"))
import homes as H
from policyengine_uk import Simulation


def test_debug():
    for year in (2018, 2026):
        homes = [h for h in H.draw(year, 80) if h["kind"] in ("social", "joint") and h["household"]["tenure_type"] != "RENT_PRIVATELY"]
        data, ph, fh = H.situation(homes, year)
        s = Simulation(situation=data)
        c = lambda n: list(s.calculate(n, year))
        for n in ["country", "num_bedrooms", "rent", "tenure_type", "accommodation_type"]:
            print(year, n, [str(x)[:12] for x in c(n)])
        for n in ["in_social_housing", "is_liable_for_household_rent", "age"]:
            print(year, n, [(h, str(x)[:4]) for h, x in zip(ph, c(n))][:30])
        for n in ["benunit_rent", "share_of_household_rent", "is_shared_ownership_tenancy", "in_specified_or_temporary_accommodation", "LHA_eligible", "LHA_allowed_bedrooms", "housing_benefit_LHA_allowed_bedrooms",
                  "housing_benefit_eligible", "housing_benefit_applicable_income", "housing_benefit_entitlement", "housing_benefit", "uc_eligible_rent", "uc_housing_costs_element", "claims_universal_credit", "universal_credit"]:
            print(year, n, [(h, str(x)[:7]) for h, x in zip(fh, c(n))][:26])
    raise AssertionError("tables above")
