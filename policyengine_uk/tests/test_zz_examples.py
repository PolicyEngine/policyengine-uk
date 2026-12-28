"""Every worked household of the description, and a few beside them."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_contributory_esa_assessed_award import COUNCIL_TENANT, IN_HOSPITAL, claimant, simulate, with_pension

SHOW = "esa_contrib universal_credit council_tax_reduction housing_benefit income_tax household_net_income council_tax_reduction_working_age_applicable_amount council_tax_reduction_working_age_adult_premiums council_tax_reduction_esa_component uc_LCW_element uc_LCWRA_element winter_heating_payment child_benefit".split()


def test_examples():
    L = []

    def show(name, year, nation, family, extra=(), fam={}, home={}, **kw):
        sim = simulate(year, [(nation, [family])], family_inputs=fam, home_inputs=home, **kw)
        L.append(name + ": " + " ".join(f"{v.replace('council_tax_reduction','ctr').replace('working_age_','')}={sum(sim.calculate(v, year)):.2f}" for v in [*SHOW, *extra] if abs(sum(sim.calculate(v, year))) > 0 or v == "esa_contrib"))

    show("105 pension owner", 2025, "ENGLAND", [with_pension(105, support=52)])
    show("105 tenant both", 2025, "ENGLAND", [with_pension(105, support=52)], home=COUNCIL_TENANT)
    show("105 tenant weekly only", 2025, "ENGLAND", [claimant(52, pension=105)], home=COUNCIL_TENANT)
    show("2026 protected", 2026, "ENGLAND", [claimant(52)], home=COUNCIL_TENANT)
    show("2026 new", 2026, "ENGLAND", [claimant(52)], home=COUNCIL_TENANT, fam={"uc_receives_new_claimant_health_element": True})
    show("35 Scot 2015", 2015, "SCOTLAND", [claimant(work_related=52, age=35)], home=COUNCIL_TENANT)
    for uc in (False, True):
        for p in (366, 367):
            for group in ("support", "work_related"):
                for first in (False, True):
                    fam = {"would_claim_uc": uc}
                    more = {"housing_benefit_reported": 1} if not uc else {}
                    if first:
                        more["is_disabled_for_benefits"] = True
                    show(f"hospital uc{uc} {p} {group} dis{first}", 2025, "SCOTLAND", [with_pension(p, age=55, **{group: 52, IN_HOSPITAL: True}, **more)], ["housing_benefit_hospital_disability_premium"], fam=fam, home=COUNCIL_TENANT)
    tenant29 = dict(home={**COUNCIL_TENANT, "council_tax": 1500})
    for rent in ({}, {"rent": 7000}):
        show("29 WRA on", 2025, "SCOTLAND", [with_pension(60, work_related=52, age=29)], fam={"would_claim_uc": True, "would_claim_council_tax_reduction": True}, home={**COUNCIL_TENANT, "council_tax": 1500, **rent})
        show("29 WRA reported", 2025, "SCOTLAND", [{"age": 29, "esa_contrib_reported": 4786.60, "private_pension_income": 3120}], fam={"would_claim_uc": True, "would_claim_council_tax_reduction": True}, home={**COUNCIL_TENANT, "council_tax": 1500, **rent})
    W = {"would_claim_uc": True}
    for age in (30, 50):
        for more in ({}, {"is_disabled_for_benefits": True}, {"pip_dl_category": "ENHANCED", "is_disabled_for_benefits": True}):
            show(f"Wales 2019 report {age} {list(more)}", 2019, "WALES", [with_pension(0, work_related=52, age=age, esa_contrib_reported=4000, **more)], fam=W, home=COUNCIL_TENANT)
    base = {"would_claim_uc": False, "would_claim_council_tax_reduction": True}
    for area in ("MERTON", "KINGSTON_UPON_THAMES"):
        H = {"region": "LONDON", "local_authority": area, "council_tax": 1500}
        for facts in (dict(support=52), dict(support=39, assessment=13), dict(work_related=39, assessment=13), dict(assessment=52)):
            for p in (0, 105, 200, 250, 400):
                show(f"{area[:6]} {facts} pen{p}", 2025, "ENGLAND", [with_pension(p, age=50, **facts)], fam=base, home=H)
    pytest.fail("\n".join(L), pytrace=False)
