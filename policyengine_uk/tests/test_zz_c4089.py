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


CASES = {
    "k1 born2023 claim2021": lambda r: fam([worker({2024: 30}, **course(2021)), {"age": {2024: 1}}], claim(2021), r),
    "k1 born2023 claim2018": lambda r: fam([worker({2024: 30}, **course(2018)), {"age": {2024: 1}}], claim(2018), r),
    "k1 dob202306 claim2021": lambda r: fam([worker({2024: 30}, **course(2021)), {"age": {2024: 1}, "date_of_birth": {2024: 20230615}}], claim(2021), r),
    "k1 newborn age3": lambda r: fam([worker({2024: 30}, **course(2021)), {"age": {2024: 3}}], claim(2021), r),
    "k1 age2": lambda r: fam([worker({2024: 30}, **course(2021)), {"age": {2024: 2}}], claim(2021), r),
    "k2 57s 74": lambda r: fam([worker({2024: 60}, **course(2021)), {"age": {2024: 77}}], claim(2021, is_married={2018: True}), r),
    "k2 57 74s": lambda r: fam([worker({2024: 60}), {"age": {2024: 77}, **course(2021)}], claim(2021, is_married={2018: True}), r),
    "k2 57 74": lambda r: fam([worker({2024: 60}), {"age": {2024: 77}}], claim(2021, is_married={2018: True}), r),
    "k3 65in2020 claim2022": lambda r: fam([worker({2020: 65})], claim(2022), r),
    "k3 65in2020 claim2022 no2024": lambda r: fam([worker({2020: 65})], {"would_claim_uc": {2022: True}}, r),
    "k3 64in2020 claim2022": lambda r: fam([worker({2020: 64})], claim(2022), r),
    "k3 63in2020 claim2022": lambda r: fam([worker({2020: 63})], claim(2022), r),
    "k3 65in2020 claim2021": lambda r: fam([worker({2020: 65})], claim(2021), r),
    "k4 2022-06": lambda r: fam([worker({2024: 30}, **course(2022))], claim("2022-06"), r),
    "k4 2022-07": lambda r: fam([worker({2024: 30}, **course(2022))], claim("2022-07"), r),
    "k4 2022-08": lambda r: fam([worker({2024: 30}, **course(2022))], claim("2022-08"), r),
    "k4 2021-06": lambda r: fam([worker({2024: 30}, **course(2021))], claim("2021-06"), r),
    "k4 2022": lambda r: fam([worker({2024: 30}, **course(2022))], claim(2022), r),
    "k4 mig2022-06": lambda r: fam([worker({2024: 30}, **course(2022))], {"uc_migration_claim": {"2022-06": "QUALIFYING"}, "would_claim_uc": {2024: False}}, r),
    "k4 mfl2022-06": lambda r: fam([worker({2024: 30}, **course(2022))], {"uc_migration_from_tax_credits": {"2022-06": True}, "would_claim_uc": {2024: False}}, r),
    "k4 nonstudent 2022-06": lambda r: fam([worker({2024: 30})], claim("2022-06"), r),
    "k4 student child10 2022-06": lambda r: fam([worker({2024: 30}, **course(2022)), {"age": {2024: 10}}], claim("2022-06"), r),
    "k4 pensioner72 2022-06": lambda r: fam([worker({2024: 72})], claim("2022-06"), r),
    "k4 pensioner72 2021-06": lambda r: fam([worker({2024: 72})], claim("2021-06"), r),
    "k4 pensioner72 2022-09": lambda r: fam([worker({2024: 72})], claim("2022-09"), r),
    "k4 direct 2022-06": lambda r: fam([worker({2024: 30}, **course(2022))], {"claims_universal_credit": {"2022-06": True}, "would_claim_uc": {2024: False}}, r),
}


@pytest.mark.parametrize("part", range(4))
def test_diag(part):
    out = []
    for name, build in list(CASES.items())[part::4]:
        line = []
        for r in ("GB", "NI"):
            try:
                v = build(r).calculate("working_tax_credit", 2024)[0]
                line.append(f"{r} {float(v):.4f}")
            except Exception as e:
                line.append(f"{r} {type(e).__name__} {str(e)[:80]}")
        out.append(f"DIAG {name}: " + "; ".join(line))
    raise AssertionError("\n".join(out))
