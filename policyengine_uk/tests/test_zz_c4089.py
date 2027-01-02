import numpy as np
import pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
REGION = {"GB": "NORTH_EAST", "NI": "NORTHERN_IRELAND"}


def course(when):
    return {
        "current_education": {when: "TERTIARY"},
        "is_in_full_time_education": {when: True},
    }


def worker(age, **more):
    return {
        "age": age,
        "weekly_hours": {2024: 31},
        "self_employment_income": {2024: 4_800},
        "working_tax_credit_reported": {2018: 1_800},
        **more,
    }


def fam(people, unit, region="GB"):
    names = [f"p{i}" for i in range(len(people))]
    sim = Simulation(
        situation={
            "people": dict(zip(names, people)),
            "benunits": {"b": {"members": names, **unit}},
            "households": {
                "h": {
                    "members": names,
                    "region": {2018: REGION[region]},
                    "tenure_type": {2018: "OWNED_OUTRIGHT"},
                }
            },
        }
    )
    return sim


def claim(when, **more):
    return {"would_claim_uc": {when: True, 2024: False}, **more}


def homes(r):
    young = {2018: True}
    return {
        "k1": lambda a: fam([worker({2024: 30}, **course(2021)), {"age": {2024: 1}}], {"would_claim_uc": {2021: True, **a}}, r),
        "k2": lambda a: fam([worker({2024: 60}, **course(2021)), {"age": {2024: 77}}], {"would_claim_uc": {2021: True, **a}, "is_married": young}, r),
        "k2at57": lambda a: fam([worker({2021: 57}, **course(2021)), {"age": {2021: 74}}], {"would_claim_uc": {2021: True, **a}, "is_married": young}, r),
        "k3": lambda a: fam([worker({2020: 65})], {"would_claim_uc": {2022: True, **a}}, r),
        "k4": lambda a: fam([worker({2024: 30}, **course(2022))], {"would_claim_uc": {"2022-06" if r == "GB" else "2022-07": True, **a}}, r),
        "jan": lambda a: fam([worker({2024: 30}, **course(2022))], {"would_claim_uc": {"2022-01": True, **a}}, r),
        "born after month": lambda a: fam([worker({2024: 30}, **course(2021)), {"age": {2024: 2}, "date_of_birth": {2024: 20211215}}], {"would_claim_uc": {"2021-06": True, **a}}, r),
    }


NAMES = ["working_tax_credit", "child_tax_credit", "universal_credit", "pension_credit", "child_benefit", "household_net_income"]


@pytest.mark.parametrize("r", ["GB", "NI"])
@pytest.mark.parametrize("a", [{}, {2024: False}])
def test_homes(r, a):
    out = []
    for name, build in homes(r).items():
        sim = build(a)
        v = [f"{float(np.sum(sim.calculate(n, 2024))):.2f}" for n in NAMES]
        out.append(f"DIAG {r} {name} {'no' if a else 'omitted'}: " + " ".join(v))
    raise AssertionError("\n" + "\n".join(out))
