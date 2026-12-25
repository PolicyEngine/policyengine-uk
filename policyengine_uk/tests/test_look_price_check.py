"""Throwaway: prints figures through a failure."""

import hashlib

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario

OBR = "gov.economic_assumptions.yoy_growth.obr."
FOOD = "food_and_non_alcoholic_beverages_consumption"
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def data(year, pensions=(10_000.0, 0.0, 200.0, 40_000.0)):
    ids = [1, 2, 3, 4]
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [70, 70, 45, 80],
                "private_pension_income": list(pensions),
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": REGIONS,
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
                FOOD: 1_000.0,
                "uk_total_" + FOOD: 100_000.0,
            }
        ),
        fiscal_year=year,
    )


def entered(year, pension=10_000, **more):
    return {
        "people": {
            "a": {
                "age": {year: 70},
                "private_pension_income": {year: pension},
                **more,
            }
        },
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"]}},
    }


def attempt(function):
    try:
        return function()
    except Exception as error:  # noqa: BLE001
        return f"{type(error).__name__}: {str(error)[:120]}"


def fmt(values):
    return " ".join(f"{float(v):.2f}" for v in values)


def leaves():
    for node in system.parameters.get_descendants():
        found = [node]
        for bracket in getattr(node, "brackets", None) or []:
            found += list(bracket.children.values())
        for leaf in found:
            try:
                leaf.values_list
            except (AttributeError, ValueError):
                continue
            yield leaf


def test_all():
    out = []
    # Every parameter, household and gov, outside the assumptions.
    groups = {}
    for p in leaves():
        top = "assume" if p.name.startswith("gov.economic_assumptions") else p.name.split(".")[0]
        first = 2023 if top == "assume" else 2005
        for year in range(first, 2101):
            for day in ("01-01", "04-06", "10-01"):
                groups.setdefault(top, set()).add(f"{p.name} {year}{day} {p(f'{year}-{day}')!r}")
    for top, lines in sorted(groups.items()):
        digest = hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()[:16]
        out.append(f"hash {top} {len(lines)} {digest}")

    cpi = {OBR + "consumer_price_index": {"2018": 0.05}}
    for changes in ({}, cpi):
        s = entered(2015, 0, company_car_list_price={2015: 10_000})
        sim = Simulation(situation=s, scenario=Scenario(parameter_changes=changes))
        out.append("cpi ref " + fmt(sim.calculate("company_car_list_price", y)[0] for y in (2017, 2018, 2021, 2026, 2029)))
        for year in (2016, 2019):
            s = entered(year, 0)
            s["households"]["h"]["household_net_income"] = {year: 20_000}
            sim = Simulation(situation=s, scenario=Scenario(parameter_changes=changes))
            out.append(f"real ref {year} " + fmt(sim.calculate("real_household_net_income", year)))
    raise AssertionError("\n" + "\n".join(out))


def test_households():
    out = []
    for changes in ({}, {OBR + "consumer_price_index": {"2018": 0.05}}):
        for income in (20_664.59, 20_664.61, 20_664.62, 20_664.64, 20_664.72, 20_664.73):
            person = {
                "age": {2029: 30},
                "housing_benefit_individual_non_dep_deduction_eligible": {2029: True},
                "housing_benefit_non_dep_gross_income": {2029: income},
                "weekly_hours": {2029: 20},
            }
            zero = (
                "universal_credit_pre_benefit_cap",
                "child_tax_credit",
                "working_tax_credit",
                "child_benefit",
            )
            sim = Simulation(
                situation={
                    "people": {"a": person},
                    "benunits": {"b": {"members": ["a"], **{n: {2029: 0} for n in zero}}},
                    "households": {"h": {"members": ["a"]}},
                },
                scenario=Scenario(parameter_changes=changes),
            )
            v = sim.calculate("household_benefits_individual_non_dep_deduction", 2029)
            out.append(f"band {bool(changes)} {income}: {float(v[0]):.2f}")
    sim = Simulation(situation=entered(2029))
    out.append(f"2029->2074 {float(sim.calculate('private_pension_income', 2074)[0]):.2f}")
    # Two pensioners in one home, one with an amount and one without.
    two = entered(2017, 12_000)
    two["people"]["b"] = {"age": {2017: 68}, "private_pension_income": {2017: 0}}
    two["benunits"]["b"]["members"] = ["a", "b"]
    two["households"]["h"]["members"] = ["a", "b"]
    for region in REGIONS:
        two["households"]["h"]["region"] = {2017: region}
        sim = Simulation(situation=two)
        out.append(
            f"couple {region} "
            + " | ".join(
                f"{y} {fmt(sim.calculate('private_pension_income', y))} tax "
                f"{fmt(sim.calculate('income_tax', y))} pc "
                f"{fmt(sim.calculate('pension_credit', y))}"
                for y in (2017, 2020, 2022, 2026)
            )
        )
    raise AssertionError("\n" + "\n".join(out))
