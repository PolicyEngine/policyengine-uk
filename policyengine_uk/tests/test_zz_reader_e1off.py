"""Throwaway comparison table. Not for merging."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

NEW = {
    "esa_contrib_use_assessed_award",
    "esa_contrib_calculated",
    "esa_contrib_reported_or_calculated",
    "has_assessed_esa_contrib_award",
}
REGIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST")
KEYS = (
    "esa_contrib esa social_security_income income_tax tax_credits_current_year_income "
    "working_tax_credit child_tax_credit universal_credit housing_benefit council_tax_benefit "
    "pension_credit income_support income_support_eligible child_benefit tax_free_childcare "
    "extended_childcare_entitlement uc_limited_capability_for_WRA uc_limited_capability_for_work "
    "esa_includes_support_component has_own_esa_award uc_is_excepted_from_education_condition "
    "housing_benefit_hospital_disability_premium carers_allowance household_net_income"
).split()


def is_new(name):
    return name in NEW or name.startswith("esa_contrib_assessed")


def person(r, year, adult, facts):
    p = {"age": r.choice([16, 18, 19, 20, 24, 25, 33, 45, 55, 64, 66, 70, 82]) if adult else r.randint(0, 19)}
    pick = lambda name, chance, *values: p.__setitem__(name, r.choice(values)) if r.random() < chance else None
    if adult:
        pick("employment_income", 0.5, 0, 3_000, 9_000, 12_570, 17_570, 30_000, 101_000)
        pick("self_employment_income", 0.15, -4_000, 0, 6_000, 20_000)
        pick("hours_worked", 0.5, 0, 15 * 52, 16 * 52, 24 * 52, 30 * 52, 37 * 52)
        pick("private_pension_income", 0.2, 0, 5_000, 19_084)
        pick("savings_interest_income", 0.2, 0, 400, 3_000)
        pick("esa_contrib_reported", 0.4, 0, 0.01, 3_801, 4_786.6, 7_308.6, -5)
        pick("esa_contrib", 0.05, 0, 4_000)
        pick("esa_income_reported", 0.15, 0, 2_000, 6_000)
        pick("jsa_contrib_reported", 0.05, 0, 3_000)
        pick("income_support_reported", 0.25, 0, 100, 3_000)
        pick("is_carer_for_benefits", 0.3, True, False)
        pick("carers_allowance_reported", 0.1, 0, 4_000)
        pick("incapacity_benefit_reported", 0.05, 0, 3_000)
        pick("receives_limited_capability_for_work_credits", 0.1, True)
        pick("would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay", 0.15, True)
        pick("is_in_full_time_education", 0.1, True)
        pick("student_loans", 0.03, 5_000)
        pick("pip_dl_category", 0.25, "STANDARD", "ENHANCED")
    else:
        pick("childcare_expenses", 0.4, 0, 2_000, 8_000)
        pick("esa_contrib_reported", 0.05, 100)
    pick("is_disabled_for_benefits", 0.3, True, False)
    # Facts without the switch, where the version knows them.
    extra = {
        "esa_contrib_assessed_conditions_met": facts.choice([True, True, False]),
        "esa_contrib_assessed_support_group_weeks": facts.choice([0, 1, 26, 52, 60]),
        "esa_contrib_assessed_work_related_group_weeks": facts.choice([0, 25, 39, 52, -3]),
        "esa_contrib_assessed_assessment_phase_weeks": facts.choice([0, 13]),
        "esa_contrib_assessed_weekly_pension": facts.choice([0, 85, 366, 400]),
        "esa_contrib_use_assessed_award": False,
    }
    if facts.random() < 0.5:
        p.update({k: v for k, v in extra.items() if k in system.variables})
    unknown = [k for k in p if k not in system.variables]
    assert not unknown, unknown
    return {k: {year: v} for k, v in p.items()}


def homes(year, seed, n):
    r, facts = random.Random(f"{year}-{seed}"), random.Random(f"f{year}-{seed}")
    s = {"people": {}, "benunits": {}, "households": {}}
    for h in range(n):
        members = []
        for f in range(r.choice([1, 1, 2])):
            names = []
            kinds = [True] * r.choice([1, 2, 2]) + [False] * r.choice([0, 0, 1, 2, 3])
            for i, adult in enumerate(kinds):
                name = f"p{h}_{f}_{i}"
                s["people"][name] = person(r, year, adult, facts)
                names.append(name)
            unit = {"members": names}
            if r.random() < 0.5:
                unit["would_claim_uc"] = {year: r.choice([True, False])}
            if r.random() < 0.4:
                s["people"][names[0]]["housing_benefit_reported"] = {year: 1}
            s["benunits"][f"b{h}_{f}"] = unit
            members += names
        s["households"][f"h{h}"] = {
            "members": members,
            "region": {year: REGIONS[h % 5]},
            "rent": {year: r.choice([0, 6_000, 12_000, 24_000])},
            "council_tax": {year: r.choice([0, 1_200, 2_400])},
            "tenure_type": {year: r.choice(["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])},
        }
    return s


REFORM = {
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2015-01-01.2035-12-31": 11_000},
    "gov.dwp.universal_credit.means_test.reduction_rate": {"2015-01-01.2035-12-31": 0.5},
}


@pytest.mark.parametrize("year", range(2015, 2031))
def test_off(year):
    lines = []
    for label, seed, n, reform in (("law", 1, 40, None), ("reform", 2, 10, REFORM)):
        sim = Simulation(situation=homes(year, seed, n), **({"reform": reform} if reform else {}))
        whole, errors, count, letters = hashlib.sha256(), [], 0, {}
        keys = []
        for name in sorted(system.variables):
            v = system.variables[name]
            if is_new(name) or v.definition_period != "year":
                continue
            try:
                a = np.asarray(sim.calculate(name, year))
            except Exception as e:
                errors.append(name)
                continue
            if a.dtype.kind == "f":
                b = np.round(a.astype(float), 3) + 0.0
            else:
                b = a.astype(str) if a.dtype.kind in "OUS" else a
            d = f"{name}:{b.tolist()}".encode()
            whole.update(d)
            letters.setdefault(name[0], hashlib.sha256()).update(d)
            count += 1
            if name in KEYS and label == "law":
                keys.append(f"{name[:9]}={float(a.sum()):.0f}/{int((a != 0).sum())}")
        lines.append(f"T {year} {label} homes={n} vars={count} err={len(errors)} {whole.hexdigest()[:12]} " + "".join(k + h.hexdigest()[:2] for k, h in letters.items()))
        if keys:
            lines.append(f"K {year} " + " ".join(keys))
    pytest.fail("\n".join(lines), pytrace=False)
