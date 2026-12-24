"""Throwaway: prints figures through a failure."""

import hashlib

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario

READ = (2016, 2017, 2018, 2019, 2020, 2021, 2022, 2025, 2029)
FOOD = "uk_total_food_and_non_alcoholic_beverages_consumption"


def data(year):
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": 70,
                "private_pension_income": 10_000.0,
                "company_car_list_price": 10_000.0,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
                FOOD: 10_000.0,
            }
        ),
        fiscal_year=year,
    )


def entered(year):
    return {
        "people": {
            "a": {
                "age": {year: 70},
                "private_pension_income": {year: 10_000},
                "company_car_list_price": {year: 10_000},
            }
        },
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], FOOD: {year: 10_000}}},
    }


@pytest.mark.parametrize("names", ["private_pension_income", "company_car_list_price", FOOD])
def test_ways(names):
    out = []
    for year in range(2015, 2024):
        sim = Simulation(situation=entered(year))
        projected = extend_single_year_dataset(data(year), system.parameters)
        table = "household" if names == FOOD else "person"
        for way in ("entered", "data"):
            row = []
            for read in READ:
                if read <= year:
                    row.append("-")
                elif way == "entered":
                    row.append(f"{float(sim.calculate(names, read)[0]):.2f}")
                else:
                    row.append(
                        f"{float(getattr(projected[read], table)[names].iloc[0]):.2f}"
                    )
            out.append(f"{names[:15]} {way} {year}: " + " ".join(row))
    raise AssertionError("\n".join(out))


def leaves():
    for node in system.parameters.gov.get_descendants():
        found = [node]
        for bracket in getattr(node, "brackets", None) or []:
            found += list(bracket.children.values())
        for leaf in found:
            try:
                leaf.values_list
            except (AttributeError, ValueError):
                continue
            yield leaf


def test_hash():
    outside, inside = hashlib.sha256(), hashlib.sha256()
    lines, count = [], [0, 0]
    for parameter in leaves():
        in_series = parameter.name.startswith("gov.economic_assumptions")
        count[in_series] += 1
        for year in range(2023 if in_series else 2010, 2100):
            for day in ("01-01", "04-30", "10-01"):
                value = parameter(f"{year}-{day}")
                lines.append(f"{in_series}{parameter.name} {year} {day} {value!r}")
    for line in sorted(set(lines)):
        (inside if line.startswith("True") else outside).update(line.encode())
    raise AssertionError(
        f"{count} outside {outside.hexdigest()[:16]} inside {inside.hexdigest()[:16]}"
    )


def test_tax():
    out = []
    for year in (2015, 2020, 2021):
        sim = Simulation(situation=entered(year))
        for read in (2022, 2029):
            out.append(
                f"tax entered {year} read {read}: "
                + f"{float(sim.calculate('income_tax', read)[0]):.2f} "
                + f"net {float(sim.calculate('household_net_income', read)[0]):.2f}"
            )
    raise AssertionError("\n".join(out))


def test_band():
    out = []
    cpi = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
    for changes in ({}, {cpi: {"2018": 0.05}}):
        person = {
            "age": {2029: 30},
            "housing_benefit_individual_non_dep_deduction_eligible": {2029: True},
            "housing_benefit_non_dep_gross_income": {2029: 20_664.64},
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
        value = sim.calculate("household_benefits_individual_non_dep_deduction", 2029)
        out.append(f"band {changes}: {float(value[0]):.2f}")
    raise AssertionError("\n".join(out))


def test_before():
    out = []
    for year in (2010, 2014):
        sim = Simulation(situation=entered(year))
        for name in ("private_pension_income", "company_car_list_price"):
            row = [f"{float(sim.calculate(name, r)[0]):.2f}" for r in (2015, 2016, 2022, 2029)]
            out.append(f"before {name} {year}: " + " ".join(row))
    raise AssertionError("\n".join(out))
