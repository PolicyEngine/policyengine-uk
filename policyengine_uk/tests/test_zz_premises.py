"""Prints the amounts of four homes on main, then stops on purpose."""
import traceback
from policyengine_uk import Simulation

OUT = []


def home(year, people, benunit=None, household=None, reform=None):
    at = lambda d: {k: (v if isinstance(v, dict) else {year: v}) for k, v in d.items()}
    n = list(people)
    return Simulation(
        situation={
            "people": {k: at(v) for k, v in people.items()},
            "benunits": {"b": {"members": n, **at(benunit or {})}},
            "households": {"h": {"members": n, **at(household or {})}},
        },
        reform=reform,
    )


def show(name, make, year, variables):
    try:
        s = make()
        OUT.append(f"ZZ {name}: " + ", ".join(f"{v}={[round(float(x), 2) if x.dtype.kind in 'fiub' else str(x) for x in s.calculate(v, year)]}" for v in variables))
    except Exception:
        OUT.append(f"ZZ {name}: ERROR " + traceback.format_exc().strip().splitlines()[-1][:300])


def test_zz():
    k = "gov.dwp.universal_credit.elements.disabled.amount"
    for new in (False, True):
        for amount in (None, 0, 0.01, 1):
            reform = None if amount is None else {k: {"2026-01-01": amount}}
            person = {"age": 40, "uc_limited_capability_for_WRA": True}
            show(
                f"UC new={new} amount={amount}",
                lambda: home(2026, {"p": person}, {"would_claim_uc": True, "uc_receives_new_claimant_health_element": new}, {}, reform),
                2026,
                ["universal_credit", "uc_LCWRA_element"],
            )
    for spare in (-1, 0):
        for excluded in (True, False):
            for small in (True, False):
                people = {
                    "carer": {"age": 40, "is_claimant_or_partner": True},
                    "teen": {"age": 17, "is_claimant_or_partner": False, "current_education": "UPPER_SECONDARY", "is_looked_after_by_local_authority": True, "is_excluded_from_benefits_under_leaving_care_act": excluded},
                }
                if small:
                    people["small"] = {"age": 5, "is_claimant_or_partner": False, "is_looked_after_by_local_authority": True, "is_excluded_from_benefits_under_leaving_care_act": False}
                show(
                    f"HB spare={spare} excluded={excluded} child5={small}",
                    lambda: home(2024, people, {"would_claim_uc": False, "would_claim_housing_benefit": True, "housing_benefit_eligible": True}, {"country": "ENGLAND", "region": "SOUTH_EAST", "brma": "MAIDSTONE", "tenure_type": "RENT_PRIVATELY", "rent": 21000, "num_bedrooms": 3, "savings": 0, "council_tax": 0, "housing_benefit_unused_bedrooms": spare}),
                    2024,
                    ["housing_benefit_LHA_allowed_bedrooms", "housing_benefit"],
                )
    for year, age, births in ((2019, 18, ("2000-10-20", "2000-10-21", "2000-10-22")), (2025, 19, ("2005-11-15", "2005-11-16", "2005-11-17"))):
        for b in births:
            show(
                f"YCG {year} born {b}",
                lambda: home(year, {"c": {"age": age, "care_hours": 16, "cares_for_severely_disabled_person": True, "date_of_birth": int(b.replace("-", ""))}}, {}, {"region": "SCOTLAND"}),
                year,
                ["age", "young_carer_grant"],
            )
    for age in (45, 88, 89, 90):
        for paid in (2334.15, 4495.40):
            show(
                f"CAS 2026 age={age} allowance={paid}",
                lambda: home(2026, {"c": {"age": age, "care_hours": 40, "carers_allowance": paid, "carer_support_payment": 0}}, {}, {"country": "SCOTLAND"}),
                2026,
                ["carers_allowance_supplement"],
            )
    for weeks in (38, 39, 40):
        show(
            f"CAS 2025 pension 83.28, 0.02 x {weeks}",
            lambda: home(2025, {"c": {"age": 90, "care_hours": 40, "state_pension": 83.28 * 52, "carer_support_payment": 0.02 * weeks}}, {}, {"country": "SCOTLAND"}),
            2025,
            ["carers_allowance_supplement", "carer_support_payment_overlapping_benefits"],
        )
    print("\n".join(OUT))
    assert False, "\n" + "\n".join(OUT)
