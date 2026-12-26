"""Throwaway: which homes stop with an error? Not for merging."""

import json
import sys


def homes():
    D = dict(gift_aid=1000.0, personal_pension_contributions=1000.0)
    L = dict(property_income=900.0, property_finance_costs=2000.0)
    return {
        "worker": ([dict(age=45, employment_income=13000.0, **D)], False),
        "worker landlord": ([dict(age=45, employment_income=13000.0, **D, **L)], False),
        "worker, big landlord": ([dict(age=45, employment_income=13000.0, **D, property_income=6000.0, property_finance_costs=5500.0)], False),
        "couple": ([dict(age=45, employment_income=13000.0, **D), dict(age=44, employment_income=5000.0)], True),
        "couple landlord": ([dict(age=45, employment_income=13000.0, **D, **L), dict(age=44, employment_income=5000.0)], True),
        "couple, other is landlord": ([dict(age=45, employment_income=13000.0, **D), dict(age=44, employment_income=5000.0, **L)], True),
        "pensioner": ([dict(age=72, employment_income=6000.0, private_pension_income=6000.0, **D)], False),
        "pensioner landlord": ([dict(age=72, employment_income=6000.0, private_pension_income=6000.0, **D, **L)], False),
        "pensioners": ([dict(age=72, employment_income=6000.0, private_pension_income=6000.0, **D), dict(age=70, private_pension_income=4000.0)], True),
        "pensioners landlord": ([dict(age=72, employment_income=6000.0, private_pension_income=6000.0, **D, **L), dict(age=70, private_pension_income=4000.0)], True),
        "family landlord": ([dict(age=45, employment_income=13000.0, **D, **L), dict(age=44, employment_income=5000.0), dict(age=6)], True),
    }


ENTRY = ["income_tax", "household_net_income", "universal_credit", "council_tax_benefit", "in_poverty_ahc"]


def main(out, years):
    from policyengine_uk import Simulation

    res = {}
    for year in years:
        for name, (members, married) in homes().items():
            for entry in ENTRY:
                P = {f"p{i}": {k: {year: v} for k, v in m.items()} for i, m in enumerate(members)}
                s = Simulation(situation=dict(people=P, benunits={"b": {"members": list(P), "is_married": {year: married}}}, households={"h": {"members": list(P), "region": {year: "LONDON"}}}))
                try:
                    r = [round(float(x), 2) for x in s.calculate(entry, year)]
                except BaseException as e:  # noqa: BLE001
                    r = f"{type(e).__name__}: {' '.join(str(e).split())[:90]}"
                res[f"{year}|{name}|{entry}"] = r
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(sys.argv[1], [int(y) for y in sys.argv[2].split(",")])
