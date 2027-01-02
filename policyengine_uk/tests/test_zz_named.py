import numpy as np, pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def home(y, people, unit=None, house=None, second=None):
    d = lambda v: {a: {y: b} for a, b in v.items()}
    names = [f"p{i}" for i in range(len(people))]
    s = dict(people={n: d(p) for n, p in zip(names, people)}, benunits={"u": dict(members=names, **d(unit or {}))})
    everyone = list(names)
    if second:
        s["people"]["q"] = d(second)
        s["benunits"]["v"] = dict(members=["q"], **d(dict(would_claim_uc=False)))
        everyone.append("q")
    s["households"] = {"h": dict(members=everyone, **d(house))}
    return y, s


SOC = dict(region="SOUTH_EAST", brma="MAIDSTONE", tenure_type="RENT_FROM_COUNCIL", rent=9600, num_bedrooms=3, council_tax=1500)
PRI = dict(region="SOUTH_EAST", brma="MAIDSTONE", tenure_type="RENT_PRIVATELY", rent=21000, num_bedrooms=1, housing_benefit_unused_bedrooms=0, council_tax=1500)
NI = dict(PRI, region="NORTHERN_IRELAND", brma="BELFAST")
UC = dict(would_claim_uc=True)
HB = dict(would_claim_uc=False, housing_benefit_shares_accommodation=False)
WORK = dict(age=35, is_household_head=True, esa_contrib_reported=4968.60, esa_includes_support_component=False)
KID = dict(age=8, dla_sc_category="MIDDLE")
F = dict(age=40, is_household_head=True, housing_benefit_reported=1, is_housing_benefit_approved_foster_parent_without_placement=True)
PLACED = dict(age=5, is_looked_after_by_local_authority=True)
CASES = {
    "3894-1": home(2026, [WORK, KID], UC, SOC),
    "3894-1 lcw entered": home(2026, [dict(WORK, uc_limited_capability_for_work=True), KID], UC, SOC),
    "3894-1 support left out": home(2026, [{k: v for k, v in WORK.items() if "support" not in k}, KID], UC, SOC),
    "3894-1 2017": home(2017, [dict(WORK, esa_contrib_reported=3801.20), KID], UC, SOC),
    "3894-1 2016": home(2016, [dict(WORK, esa_contrib_reported=5311.80), KID], UC, SOC),
    "3894-1 NI": home(2026, [WORK, KID], UC, dict(SOC, region="NORTHERN_IRELAND", brma="BELFAST")),
    "no child": home(2026, [WORK], UC, dict(SOC, num_bedrooms=2)),
    "childcare couple": home(2026, [dict(WORK), dict(age=35, employment_income=20000, hours_worked=1600), dict(age=3, childcare_expenses=6000)], UC, SOC),
    "childcare couple lcw": home(2026, [dict(WORK, uc_limited_capability_for_work=True), dict(age=35, employment_income=20000, hours_worked=1600), dict(age=3, childcare_expenses=6000)], UC, SOC),
    "saved ir-esa 2025": home(2025, [dict(age=45, is_household_head=True, esa_income_reported=6654.96, esa_includes_support_component=False), dict(age=8)], UC, SOC),
    "3894-2": home(2024, [dict(age=45, is_household_head=True, housing_benefit_reported=1, pip_m_category="STANDARD"), dict(age=8)], dict(HB, housing_benefit_applicable_income=7000), dict(SOC, rent=8000)),
    "3881": home(2024, [dict(F, employment_income=14500, pip_m_category="STANDARD")], HB, PRI),
    "3881 indicator": home(2024, [dict(F, employment_income=14500, pip_m_category="STANDARD", is_disabled_for_benefits=True)], HB, PRI),
    "3881 afip": home(2024, [dict(F, employment_income=14500, armed_forces_independence_payment=9000)], HB, PRI),
    "3881 no award": home(2024, [dict(F, employment_income=14500)], HB, PRI),
    "3881 social 2 rooms": home(2024, [dict(F, employment_income=14500)], HB, dict(PRI, tenure_type="RENT_FROM_COUNCIL", rent=8000, num_bedrooms=2)),
    "3881 at amount": home(2024, [dict(F, private_pension_income=4706)], HB, PRI),
    "credits": home(2024, [dict(F, private_pension_income=8000)], dict(HB, housing_benefit_claimant_has_limited_capability_for_work=True), PRI),
    "working son": home(2024, [dict(F, age=45)], HB, dict(PRI, num_bedrooms=2), dict(age=23, employment_income=15000, hours_worked=1400)),
    "esa son": home(2024, [dict(F, age=45)], HB, dict(PRI, num_bedrooms=2), dict(age=22, esa_income_reported=3000)),
    "esa son support left false": home(2024, [dict(F, age=45, esa_includes_support_component=False)], HB, dict(PRI, num_bedrooms=2), dict(age=22, esa_income_reported=3000, esa_includes_support_component=False)),
    "esa son support true": home(2024, [dict(F, age=45, esa_includes_support_component=False)], HB, dict(PRI, num_bedrooms=2), dict(age=22, esa_income_reported=3000, esa_includes_support_component=True)),
    "esa son own unit": home(2024, [dict(F, age=45), dict(age=22, esa_income_reported=3000, is_claimant_or_partner=False)], HB, dict(PRI, num_bedrooms=2)),
    "placed pay": home(2024, [dict(age=40, is_household_head=True, housing_benefit_reported=1, employment_income=14500), PLACED], HB, PRI),
    "placed pay NI": home(2024, [dict(age=40, is_household_head=True, housing_benefit_reported=1, employment_income=14500), PLACED], HB, NI),
    "placed overnight pay": home(2024, [dict(age=40, is_household_head=True, housing_benefit_reported=1, employment_income=14500), dict(PLACED, dla_sc_category="MIDDLE", dla_sc_middle_plus=True, has_non_resident_overnight_carer=True)], HB, PRI),
    "own child pay": home(2024, [dict(F, employment_income=14500), dict(age=8)], HB, dict(PRI, num_bedrooms=2)),
    "carer pay": home(2024, [dict(F, employment_income=7800, care_hours=40)], HB, PRI),
    "young 30": home(2024, [dict(F, age=30, employment_income=9000)], HB, PRI),
    "young 30 son": home(2024, [dict(F, age=34, employment_income=9000)], HB, dict(PRI, num_bedrooms=2), dict(age=19, employment_income=9000, hours_worked=1400)),
    "count left out": home(2024, [dict(F, employment_income=14500)], HB, {k: v for k, v in PRI.items() if "unused" not in k}),
    "private uc": home(2026, [WORK, KID], UC, dict(PRI, num_bedrooms=3, rent=9600)),
    "owner uc": home(2026, [WORK, KID], UC, dict(SOC, tenure_type="OWNED_WITH_MORTGAGE", rent=0)),
    "pensioner": home(2024, [dict(F, age=72, private_pension_income=14500)], HB, PRI),
    "temp": home(2024, [dict(F, employment_income=14500)], dict(HB, in_specified_or_temporary_accommodation=True), PRI),
}
VARS = ["universal_credit", "uc_housing_costs_element", "uc_childcare_element", "housing_benefit", "housing_benefit_LHA_rate", "housing_benefit_applicable_amount", "housing_benefit_applicable_income", "housing_benefit_non_dep_deductions", "household_net_income"]


def test_named():
    out = ["| " + " ".join(VARS)]
    for name, (y, s) in CASES.items():
        try:
            sim = Simulation(situation=s)
            out.append(f"{name}: " + " ".join(f"{float(np.asarray(sim.calculate(v, y))[0]):.2f}" for v in VARS))
        except Exception as e:
            out.append(f"{name}: STOP {type(e).__name__} {str(e)[:120]}")
    raise AssertionError("\n".join("DIAG " + o for o in out))
