"""Throwaway look at a few households; not for the pull request."""

import numpy as np, pandas as pd, pytest
from policyengine_core.model_api import YEAR
from policyengine_core.parameters import Parameter
from policyengine_uk import Microsimulation, Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset, UKMultiYearDataset
from policyengine_uk.data.economic_assumptions import (
    extend_single_year_dataset,
    _unmapped_uprating_indices,
    _uprating_index_map,
)
from policyengine_uk.entities import Household
from policyengine_uk.model_api import Scenario, Variable, Reform
from policyengine_uk.system import system
from policyengine_uk.utils.uk_totals import KEYS, add_uk_totals, components, total_name

COLS = [c for k in KEYS for c in components(k)]
P = parameters


def out(lines):
    pytest.fail("\n" + "\n".join("ZZ " + str(l)[:380] for l in lines), pytrace=False)


def data(year, cols, regions=("LONDON",), weights=None, **more):
    n = len(regions)
    ids = list(range(1, n + 1))
    hh = pd.DataFrame(
        {
            "household_id": ids,
            "region": list(regions),
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "council_tax": [0.0] * n,
            "rent": [0.0] * n,
            **{k: list(v) for k, v in cols.items()},
            **more,
        }
    )
    if weights is not None:
        hh["household_weight"] = list(weights)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [40] * n,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=hh,
        fiscal_year=year,
    )


def test_a_reviewer():
    L = []
    for w in (None, [1.0], [1000.0]):
        d = add_uk_totals(
            data(
                2019,
                {"health_consumption": [100.0], "corporate_wealth": [200.0]},
                weights=w,
            )
        )
        p = extend_single_year_dataset(d, P)
        s = Simulation(dataset=d)
        for y in (2019, 2020, 2032, 2040):
            if y <= 2032:
                h = p[y].household
                L.append(
                    (
                        w,
                        y,
                        "proj",
                        h.get("household_weight", pd.Series([None])).iloc[0],
                        float(h.health_consumption.iloc[0]),
                        float(h.uk_total_health_consumption.iloc[0]),
                        float(h.corporate_wealth.iloc[0]),
                        float(h.uk_total_corporate_wealth.iloc[0]),
                    )
                )
            L.append(
                (
                    w,
                    y,
                    "sim",
                    *(
                        float(s.calculate(v, y)[0])
                        for v in (
                            "household_weight",
                            "health_consumption",
                            "uk_total_health_consumption",
                            "corporate_wealth",
                            "uk_total_corporate_wealth",
                            "shareholding",
                            "consumption_shareholding",
                        )
                    ),
                )
            )
    out(L)


def test_b_registry():
    L = [("unmapped", _unmapped_uprating_indices(_uprating_index_map()))]
    names = [
        "pension_contributions_via_salary_sacrifice",
        "water_and_sewerage_charges",
        "housing_service_charges",
        "rail_usage",
        "employee_pension_contributions_reported",
    ]
    for n in names:
        L.append(
            (
                n,
                getattr(system.variables.get(n), "uprating", "MISSING"),
                system.variables[n].entity.key if n in system.variables else None,
            )
        )
    d = data(
        2020,
        {
            n: [100.0]
            for n in names
            if n in system.variables and system.variables[n].entity.key == "household"
        },
    )
    for n in names:
        if n in system.variables and system.variables[n].entity.key == "person":
            d.person[n] = [100.0]
    p = extend_single_year_dataset(d, P)
    for n in names:
        if n in system.variables:
            t = lambda y: p[y].household if n in p[y].household else p[y].person
            L.append((n, [round(float(t(y)[n].iloc[0]), 2) for y in range(2020, 2033)]))
    yoy = P.gov.economic_assumptions.yoy_growth
    for s in yoy.get_descendants():
        if (
            isinstance(s, Parameter)
            and s.values_list
            and "index_base_year" not in (s.metadata or {})
        ):
            path = s.name.replace("yoy_growth", "indices")
            users = [v for v, o in system.variables.items() if o.uprating == path]
            vals = sorted((x.instant_str[:4], x.value) for x in s.values_list)
            if users:
                nz = next(
                    ((a, b) for i, (a, b) in enumerate(vals) if i and b != vals[0][1]),
                    None,
                )
                idx = P.get_child(path)
                steps = [
                    (
                        y,
                        round(idx(f"{y}-01-01") / idx(f"{y - 1}-01-01") - 1, 4),
                        round(s(f"{y}-01-01"), 4),
                    )
                    for y in range(2016, 2024)
                ]
                bad = [z for z in steps if abs(z[1] - z[2]) > 1e-4]
                L.append(
                    (
                        s.name[32:],
                        vals[0],
                        len(users),
                        users[:3],
                        "index step != growth:",
                        bad,
                    )
                )
    out(L)


@pytest.mark.parametrize("weights", [None, [0.0, 3.5, 700.0, 1e6]])
def test_c_nations_shares_and_money(weights):
    regions = ("SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST")
    rng = np.random.default_rng(3)
    cols = {c: rng.uniform(0, 1e5, 4) for c in COLS}
    cols["education_consumption"] = np.zeros(4)
    cols["health_consumption"] = np.array([-50.0, 150.0, 0.0, 33.33])
    worst = (0, None)
    L = []
    for year in (2015, 2021, 2026, 2032):
        for changes in (
            {},
            {"gov.economic_assumptions.yoy_growth.ons.population": 0.05},
            {
                "gov.economic_assumptions.yoy_growth.obr.consumer_price_index": {
                    "2027-01-01.2034-12-31": -0.03
                }
            },
        ):
            s = Microsimulation(
                dataset=add_uk_totals(data(year, cols, regions, weights)),
                scenario=Scenario(parameter_changes=changes),
            )
            for y in list(range(year, 2042)) + [2060, 2090]:
                w = np.asarray(s.calculate("household_weight", y), dtype=float)
                if weights is None:
                    assert (w == 1).all()
                for c in COLS:
                    a = float((np.asarray(s.calculate(c, y), dtype=float) * w).sum())
                    b = float(np.asarray(s.calculate(total_name(c), y))[0])
                    e = abs(a - b) / max(abs(a), 1e-9) if a or b else 0
                    if e > worst[0]:
                        worst = (e, (year, changes, y, c, a, b))
                for v in ("shareholding", "consumption_shareholding"):
                    t = float(s.calculate(v, y).sum())
                    if abs(t - 1) > worst[0]:
                        worst = (abs(t - 1), (year, changes, y, v, t))
        for v in ("corporate_sdlt", "business_rates"):
            if v in system.variables:
                L.append(
                    (
                        year,
                        v,
                        [
                            round(float(s.calculate(v, y).sum()) / 1e9, 4)
                            for y in (2026, 2030, 2036)
                        ],
                    )
                )
    out([("worst", worst)] + L)


def test_d_level_reform_and_branch():
    cols = {c: [100.0, 300.0] for c in COLS}
    d = add_uk_totals(data(2024, cols, ("WALES", "LONDON")))
    L = []
    s = Simulation(
        dataset=d,
        scenario=Scenario(
            parameter_changes={
                "gov.economic_assumptions.indices.obr.consumer_price_index": {
                    "2034-01-01.2034-12-31": 9.0
                }
            }
        ),
    )
    L.append(
        (
            "CPI level set for 2034",
            [
                (
                    y,
                    [
                        float(s.calculate(v, y).sum())
                        for v in (
                            "health_consumption",
                            "uk_total_health_consumption",
                            "consumption_shareholding",
                        )
                    ],
                )
                for y in (2032, 2033, 2034, 2035)
            ],
        )
    )
    s = Simulation(dataset=d)
    a = float(s.calculate("uk_total_health_consumption", 2036)[0])
    b = s.get_branch("other", clone_system=False)
    b.set_input("household_weight", 2032, [2.0, 2.0])
    L.append(
        (
            "branch",
            a,
            float(b.calculate("uk_total_health_consumption", 2036)[0]),
            float(s.calculate("uk_total_health_consumption", 2036)[0]),
            b.calculate("household_weight", 2036).tolist(),
            s.calculate("household_weight", 2036).tolist(),
        )
    )
    m = UKMultiYearDataset(datasets=[d])
    q = Simulation(dataset=m)
    L.append(
        (
            "multi-year of one",
            [
                float(q.calculate("consumption_shareholding", y).sum())
                for y in (2023, 2024, 2030, 2032, 2033, 2040)
            ],
        )
    )
    L.append(
        (
            "month",
            float(s.calculate("uk_total_health_consumption", "2036-04")[0]) * 12,
            a,
        )
    )
    for w in (None, [600.0, 400.0]):
        dd = add_uk_totals(data(2024, cols, ("WALES", "LONDON"), w))
        s = Simulation(dataset=dd)
        f = s.to_input_dataframe()
        t = Simulation(dataset=f)
        L.append(
            (
                "frame",
                w,
                "household_weight__2024" in f.columns,
                [
                    float(
                        (
                            t.calculate("consumption_shareholding", y)
                            * t.calculate("household_weight", y)
                        ).sum()
                    )
                    for y in (2024, 2032, 2033, 2040)
                ],
            )
        )
        one = Simulation(dataset=f[[c for c in f.columns if c.endswith("__2024")]])
        L.append(
            (
                "frame one year",
                w,
                [
                    float(
                        (
                            one.calculate("consumption_shareholding", y)
                            * one.calculate("household_weight", y)
                        ).sum()
                    )
                    for y in (2024, 2032, 2033, 2040)
                ],
            )
        )
        z = (
            Simulation(dataset=dd, disable_economic_assumptions=True)
            if "disable_economic_assumptions"
            in Simulation.__init__.__code__.co_varnames
            else None
        )
        if z:
            L.append(
                (
                    "frozen",
                    w,
                    [
                        float(
                            (
                                z.calculate("consumption_shareholding", y)
                                * z.calculate("household_weight", y)
                            ).sum()
                        )
                        for y in (2024, 2032, 2033, 2040)
                    ],
                )
            )
    out(L)


def test_e_own_variable_with_the_prefix():
    class uk_total_things(Variable):
        value_type = float
        entity = Household
        definition_period = YEAR
        label = "things"
        uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"

    class add(Reform):
        def apply(self):
            self.add_variable(uk_total_things)

    s = Simulation(dataset=data(2024, {"health_consumption": [100.0]}), reform=add)
    s.set_input("uk_total_things", 2032, [100.0])
    out([(float(s.calculate("uk_total_things", 2034)[0]))])


def test_f_situations():
    L = []
    for y0, y1 in ((2019, 2020), (2026, 2034)):
        for w in ({}, {"household_weight": {y0: 1000}}):
            s = Simulation(
                situation={
                    "people": {"a": {"age": {y0: 40}}},
                    "benunits": {"b": {"members": ["a"]}},
                    "households": {
                        "h": {
                            "members": ["a"],
                            "uk_total_health_consumption": {y0: 100_000},
                            **w,
                        }
                    },
                }
            )
            L.append(
                (y0, y1, w, float(s.calculate("uk_total_health_consumption", y1)[0]))
            )
    out(L)
