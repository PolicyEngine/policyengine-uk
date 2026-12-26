"""Throwaway comparison on made-up households. Not for merging."""

import base64
import json
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SMI = "support_for_mortgage_interest_"
KNOWN = set(CountryTaxBenefitSystem().variables)
OUT = (
    "universal_credit pension_credit housing_benefit income_support esa_income jsa_income "
    "child_benefit income_tax national_insurance household_market_income household_benefits "
    "household_net_income hbai_household_net_income gov_spending gov_balance household_tax "
    "council_tax_benefit winter_heating_payment warm_home_discount"
).split()
SMIOUT = [SMI + "loan", SMI + "non_dependant_deductions", SMI + "eligible"]


def simulate(homes, year, outputs, reform=None):
    """homes: list of {family: [(person facts...)], ...}"""
    people, units, houses = {}, {}, {}
    for h, home in enumerate(homes):
        inside = []
        for f, (family, members) in enumerate(home["families"]):
            names = []
            for i, facts in enumerate(members):
                n = f"p{h}_{f}_{i}"
                people[n] = {k: {year: v} for k, v in facts.items() if k in KNOWN}
                names.append(n)
            inside += names
            units[f"b{h}_{f}"] = {
                "members": names,
                **{k: {year: v} for k, v in family.items() if k in KNOWN},
            }
        houses[f"h{h}"] = {
            "members": inside,
            **{k: {year: v} for k, v in home["house"].items()},
        }
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=houses),
        **({"reform": reform} if reform else {}),
    )
    system = sim.tax_benefit_system
    result = {}
    for v in outputs:
        if v not in system.variables:
            continue
        entity = system.variables[v].entity.key
        a = np.asarray(sim.calculate(v, year), float)
        result[v] = [entity, [round(float(x), 2) for x in a]]
    return result


def show(table):
    raw = json.dumps(table, separators=(",", ":"))
    blob = base64.b64encode(zlib.compress(raw.encode(), 9)).decode()
    parts = [blob[i : i + 6000] for i in range(0, len(blob), 6000)]
    pytest.fail(
        "\n".join(f"ZZ{i:02d}/{len(parts):02d}:{p}" for i, p in enumerate(parts)),
        pytrace=False,
    )


NEUTRAL = {
    "is_in_full_time_education": False,
    "current_education": "NOT_IN_EDUCATION",
    "smi_esa_assessment_phase": False,
    "esa_includes_support_component": False,
    "esa_income_reported": 0,
    "jsa_income_reported": 0,
    "income_support_reported": 0,
    "weekly_hours": 0,
    "employment_income": 0,
    "private_pension_income": 0,
}



def test_part_year():
    C = SMI + "loan_capital"
    IS = {"income_support": 4000, "would_claim_uc": False}
    rows = []
    def go(name, year, family, age, adult_family, adult):
        h = {"families": [(family, [{"age": age}]), (adult_family, [adult])], "house": {"region": "SOUTH_EAST", "tenure_type": "OWNED_WITH_MORTGAGE"}}
        r = simulate([h], year, SMIOUT[:2] + ["universal_credit"])
        rows.append(f"{name}: loan {r[SMIOUT[0]][1][0]} deduction {r[SMIOUT[1]][1][0]} adult UC {r['universal_credit'][1][1]}")
    for ft in (True, False, None):
        a = {"age": 21, "employment_income": 35_000, "weekly_hours": 35, "current_education": "TERTIARY"}
        if ft is not None:
            a["is_in_full_time_education"] = ft
        for debt in (78_000, 100_000):
            go(f"PC 2026 {debt} full-time {ft}", 2026, {"would_claim_pc": True, C: debt}, 75, {}, a)
        go(f"PC 2026 200000 kept limit full-time {ft}", 2026, {"would_claim_pc": True, C: 200_000, SMI + "higher_limit_override": 1}, 75, {}, a)
        go(f"IS 2025 200000 full-time {ft}", 2025, {**IS, C: 200_000}, 50, {}, a)
    for phase in (True, False, None):
        for claim in (False, None):
            for award in (True, False):
                f = {"claimant_or_partner_esa_income": 3700, "esa_income": 3700} if award else {}
                if claim is not None:
                    f["would_claim_uc"] = claim
                a = {"age": 23, "esa_income_reported": 3700, "esa_includes_support_component": False}
                if phase is not None:
                    a["smi_esa_assessment_phase"] = phase
                for debt in (26_000, 100_000):
                    for year in (2018, 2025):
                        go(f"IS {year} {debt} phase {phase} would_claim_uc {claim} award entered {award}", year, {**IS, C: debt}, 50, f, a)
    pytest.fail("\n".join(["RR"] + rows), pytrace=False)
