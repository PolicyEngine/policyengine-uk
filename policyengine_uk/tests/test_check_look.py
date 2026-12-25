"""Throwaway look at the deferral. Not for merging."""
import functools
import random
import traceback

import numpy as np
import pandas as pd
import pytest
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.entities import Person
from policyengine_uk.model_api import YEAR as ANNUAL
from policyengine_uk.model_api import Variable

EL = "high_value_council_tax_surcharge_deferral_eligible"
DEF = "high_value_council_tax_surcharge_deferred"
SUR = "high_value_council_tax_surcharge"
P = "gov.hmrc.council_tax.high_value_surcharge.deferral"
LSR = "gov.simulation.labour_supply_responses"


def build(homes, year=2028, **kw):
    """homes: list of (household dict, [person dicts])."""
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (h, adults) in enumerate(homes):
        names = []
        for j, a in enumerate(adults):
            n = f"p{i}_{j}"
            names.append(n)
            s["people"][n] = {"age": {year: 50}} | {k: {year: v} for k, v in a.items()}
        s["benunits"][f"b{i}"] = {"members": names}
        base = {
            "region": "LONDON",
            "tenure_type": "OWNED_OUTRIGHT",
            "main_residence_value": 2_300_000,
            "savings": 100_000,
        }
        s["households"][f"h{i}"] = {"members": names} | {
            k: {year: v} for k, v in (base | h).items()
        }
    return Simulation(situation=s, **kw)


def remove(name, how, start=2028, stop=None):
    class R(Reform):
        def apply(self):
            if how == "neutralise":
                self.neutralize_variable(name)
                return
            gov = self.parameters.gov
            if "abolitions" not in gov.children:
                gov.add_child("abolitions", ParameterNode("gov.abolitions", data={}))
            values = {f"{start}-01-01": True}
            if stop:
                values[f"{stop}-01-01"] = False
            gov.abolitions.add_child(
                name, Parameter(f"gov.abolitions.{name}", data={"values": values})
            )

    return R


PENSION = {
    "employment_income_before_lsr": 94_161.08,
    "employee_pension_contributions_reported": 59_161.08,
    "salary_sacrifice_returned_to_income": 7_122.66,
}


LINES = []


def short(f):
    """One short line for each failure."""
    @functools.wraps(f)
    def run(*a, **k):
        try:
            return f(*a, **k)
        except AssertionError as e:
            text = str(e)
            text = text if text.startswith("figures") else " ".join(text.split())[:350]
            pytest.fail(f"SHORT {f.__name__} {a} {k} line {traceback.extract_tb(e.__traceback__)[-1].lineno}: {text}", pytrace=False)
        except Exception as e:
            tb = " < ".join(f"{t.filename.split('/')[-1]}:{t.lineno}" for t in traceback.extract_tb(e.__traceback__)[::-1][:9])
            pytest.fail(f"SHORT {f.__name__} {a} {k} {type(e).__name__} {str(e)[:200]} AT {tb}", pytrace=False)
    return run


def show(*a):
    LINES.append(" ".join(map(str, a)))


def out(sim, name=DEF, year=2028):
    return [round(float(x), 2) for x in sim.calculate(name, year)]


@short
def test_report_households():
    homes = []
    for d in (-0.01, 0, 0.01):
        homes.append(({}, [PENSION | {"employment_income_before_lsr": 94_161.08 + d}, {}]))
    got = {"pension": out(build(homes))}
    for how in ("abolish", "neutralise"):
        got[how] = [
            out(build([({}, [{"employment_income": 35_000, "dividend_income": 0.01}])],
                      reform=remove("taxable_dividend_income", how))),
            out(build([({"savings": 0}, [{"employment_income": 50_000, "cash_isa_balance": 30_000}])],
                      reform=remove("cash_isa", how))),
            out(build([({"savings": 0}, [{"employment_income": 50_000, "lifetime_isa_balance": 30_000}])],
                      reform=remove("lifetime_isa_countable_capital", how))),
        ]

    class total_income(Variable):
        value_type = float
        entity = Person
        definition_period = ANNUAL
        label = "t"

        def formula(person, period):
            return person("employment_income", period)

    class Two(Reform):
        def apply(self):
            self.replace_variable(total_income)

    got["two"] = out(build([({}, [{"employment_income": x}]) for x in (35_000, 35_000.01)], reform=Two))
    show("REPORT", got)
    assert got["pension"] == [2500, 2500, 0]
    assert got["abolish"] == got["neutralise"] == [[2500]] * 3
    assert got["two"] == [2500, 0]
    for t in (-0.25, 1.25):
        with pytest.raises(ValueError):
            out(build([({}, [{"employment_income": 20_000}])], reform={f"{P}.take_up": {"2028": t}}))


PAID = {("employment_income" if k == "employment_income_before_lsr" else k): v for k, v in PENSION.items()}
MIX = [
    ({}, [PAID, {}], 2500),
    ({}, [PAID | {"dividend_income": 0.01}, {}], 0),
    ({"region": "WALES"}, [{"employment_income": 1_000}], 0),
    ({"region": "SCOTLAND"}, [{"employment_income": 1_000}], 0),
    ({"region": "NORTHERN_IRELAND"}, [{"employment_income": 1_000}], 0),
    ({"region": "NORTH_EAST"}, [{"employment_income": 35_000}], 2500),
    ({"tenure_type": "RENT_PRIVATELY"}, [{"employment_income": 1_000}], 0),
    ({"tenure_type": "OWNED_WITH_MORTGAGE"}, [{"employment_income": 1_000}], 2500),
    ({}, [{"employment_income": 0}], 2500),
    ({"savings": 0}, [{"employment_income": 9_000_000}], 2500),
    ({"savings": -5_000, "owned_land": 23_000}, [{"employment_income": 90_000}], 0),
    ({"savings": 16_000, "owned_land": 5_000, "owned_land_secured_debt": 9_000}, [{"employment_income": 90_000}], 2500),
    ({}, [{"employment_income": 35_000, "self_employment_income": -9_000}], 2500),
    ({}, [{"employment_income": 35_000.01, "property_income": -9_000}], 0),
    ({}, [{"employment_income": 36_000}, {"self_employment_income": -9_000}], 0),
    ({}, [{"employment_income": 90_000}, {"council_tax_liability_disregard_category": "SEVERELY_MENTALLY_IMPAIRED"}], 2500),
    ({"has_council_tax_disabled_band_reduction": True}, [{"employment_income": 90_000}], 2500),
    ({}, [{"employment_income": 90_000}], 0),
    ({}, [{"employment_income": 20_000}, {"employment_income": 15_000}, {"age": 10, "savings_interest_income": 0.01}], 0),
    ({"main_residence_value": 1_000_000}, [{"employment_income": 1}], 0),
    ({"has_council_tax_disabled_band_reduction": True, "region": "WALES"}, [{"employment_income": 90_000}], 0),
]


@pytest.mark.parametrize("year", [2028, 2029, 2030, 2031, 2033, 2040])
@short
def test_everybody_together_and_alone(year):
    grow = 1.6 if year > 2028 else 1
    homes = []
    for h, a, w in MIX:
        h = dict(h)
        if h.get("main_residence_value") is None:
            h["main_residence_value"] = 2_300_000 * grow
        if year > 2028:
            a = [{("private_pension_income" if k == "employment_income" else k): v for k, v in p.items()} for p in a]
            if "salary_sacrifice_returned_to_income" in a[0]:
                a = [{"private_pension_income": 35_000} | {k: v for k, v in a[0].items() if k == "dividend_income"}]
        homes.append((h, a))
    sim = build(homes, year)
    together = out(sim, EL, year)
    alone = [out(build([h], year), EL, year)[0] for h in homes]
    show("MIX", year, together)
    assert together == alone
    assert together == [float(w > 0) for *_, w in MIX]
    owed = sim.calculate("high_value_council_tax_surcharge_liability", year)
    assert out(sim, DEF, year) == [round(float(x), 2) for x in owed * np.array(together)]
    assert out(sim, SUR, year) == [round(float(x), 2) for x in owed]


@short
def test_before_2028_and_switch():
    homes = [(h, a) for h, a, _ in MIX]
    sim = build(homes, 2027, reform={f"{P}.deduct_from_tax": {"2020": True}})
    for v in (EL, DEF, SUR):
        assert not any(out(sim, v, 2027))


@short
def test_abolition_for_one_year_only():
    s = [({}, [{"private_pension_income": 35_000, "dividend_income": 0.01}])]
    r = remove("taxable_dividend_income", "abolish", 2028, 2029)
    assert out(build(s, reform=r)) == [2500]
    assert out(build(s, 2029, reform=r), EL, 2029) == [0]


@pytest.mark.parametrize("switch", [False, True])
@pytest.mark.parametrize("reform_tax", [False, True])
@short
def test_labour_supply_responses(switch, reform_tax):
    r = {
        f"{LSR}.substitution_elasticity": {"2028": 0.25},
        f"{LSR}.income_elasticity": {"2028": -0.05},
        f"{P}.deduct_from_tax": {"2028": switch},
    }
    if reform_tax:
        r["gov.hmrc.income_tax.rates.uk[0].rate"] = {"2028": 0.25}
    sim = build([(h, a) for h, a, _ in MIX], reform=r)
    net = sim.calculate("household_net_income", 2028)
    el = np.array(out(sim, EL))
    income = sim.calculate("total_income", 2028, map_to="household")
    show("LSR", switch, reform_tax, out(sim, "employment_income_behavioral_response")[:12], el.tolist())
    assert np.isfinite(net).all()
    sim2 = build([(h, a) for h, a, _ in MIX], reform=r)
    assert out(sim2, EL) == el.tolist()  # asked for first
    clear = np.abs(income - 35_000) > 1
    poor = income <= 35_000
    assert (el[clear & poor & (sim.calculate(SUR + "_liability", 2028) > 0)] == 1).all()


@short
def test_other_sources_of_income():
    homes = [({}, [{"employment_income": x}, {"employment_income": y}]) for x, y in
             ((20_000.3, 14_999.7), (20_000.31, 14_999.7), (35_000, 0.01))]
    for sources in (["employment_income"], ["taxable_employment_income", "dividend_income"],
                    ["household_market_income"], ["hbai_household_net_income"]):
        sim = build(homes, reform={f"{P}.income.sources": {"2028": sources}})
        show("SOURCES", sources, out(sim, EL))
        if sources[0] != "hbai_household_net_income":
            assert out(sim, EL) == [1, 0, 0]


@short
def test_taxed_basic_income_and_components():
    ubi = "gov.contrib.ubi_center.basic_income"
    r = {f"{ubi}.amount.flat": {"2028": 100}, f"{ubi}.interactions.include_in_taxable_income": {"2028": True}}
    homes = [({}, [{"employment_income": x}]) for x in (29_000, 29_800, 29_800.01, 35_000)]
    sim = build(homes, reform=r)
    show("UBI", out(sim, "basic_income"), out(sim, "total_income"), out(sim, EL))
    t = sim.calculate("total_income", 2028)
    assert out(sim, EL) == [float(round(float(x), 2) <= 35_000) for x in t]
    part = ["taxable_employment_income", "maintenance_income"]
    r = {"gov.hmrc.income_tax.adjusted_net_income_components": {"2028": part}}
    homes = [({}, [{"employment_income": 30_000.3, "maintenance_income": x, "dividend_income": 9_000}])
             for x in (4_999.7, 4_999.71)]
    sim = build(homes, reform=r)
    show("PARTS", out(sim, "total_income"), out(sim, EL))
    assert out(sim, EL) == [1, 0]


@short
def test_trace_clone_branch_and_order():
    homes = [(h, a) for h, a, _ in MIX]
    want = [float(w > 0) for *_, w in MIX]
    sim = build(homes, trace=True)
    assert out(sim, EL) == want
    a = build(homes)
    a.calculate(EL, 2028)
    b = build(homes)
    for v in ("total_income", "household_net_income", "income_tax", "housing_benefit", "cash_isa"):
        np.testing.assert_array_equal(a.calculate(v, 2028), b.calculate(v, 2028))
    c = a.clone()
    assert out(c, EL) == want
    branch = a.get_branch("more")
    pay = np.array(b.calculate("dividend_income", 2028)) + 0.01
    branch.set_input("dividend_income", 2028, pay)
    got = out(branch, EL)
    assert got[0] == 0 and got[5] == 0 and out(a, EL) == want
    # An input changed after a calculation.
    a.set_input("dividend_income", 2028, pay)
    assert out(a, EL) == got


def dataset(rng, n, year=2025):
    ppl, hh = [], []
    for i in range(n):
        for j in range(rng.randint(1, 3)):
            ppl.append({
                "person_id": len(ppl) + 1, "person_benunit_id": i + 1, "person_household_id": i + 1,
                "age": rng.choice([25, 45, 58, 63, 70, 82]) if j < 2 else 10,
                "employment_income": rng.choice([0, 0, 8_000.5, 20_000.13, 45_000, 160_000.77]) if j < 2 else 0,
                "self_employment_income": rng.choice([0, 0, 0, 900.4, 12_345.67, -3_000]) if j < 2 else 0,
                "private_pension_income": rng.choice([0, 0, 9_876.54]) if j < 2 else 0,
                "dividend_income": rng.choice([0, 0, 321.09]),
                "property_income": rng.choice([0, 0, 5_000.01, -400]) if j < 2 else 0,
                "savings_interest_income": rng.choice([0, 55.55]),
                "employee_pension_contributions": rng.choice([0, 0, 2_222.22, 30_000]) if j < 2 else 0,
                "state_pension_reported": 0.0,
                "cash_isa_balance": rng.choice([0, 0, 1_234.56, 9_999.99]),
                "lifetime_isa_balance": rng.choice([0, 0, 4_321.01]) if j < 2 else 0,
                "stocks_and_shares_isa_balance": rng.choice([0, 0, 7_777.77]),
            })
        hh.append({
            "household_id": i + 1, "household_weight": 1.0,
            "region": rng.choice(["LONDON", "SOUTH_EAST", "WALES", "SCOTLAND"]),
            "tenure_type": rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY"]),
            "main_residence_value": rng.choice([400_000.0, 2_600_000.0, 6_000_000.0]),
            "council_tax": 2_000.0, "rent": 0.0,
            "savings": rng.choice([0.0, 0.0, 2_000.02, 15_000, 90_000]),
            "corporate_wealth": rng.choice([0.0, 0.0, 6_000.06, 40_000]),
            "owned_land": rng.choice([0.0, 0.0, 0.0, 5_000.5]),
            "other_residential_property_value": rng.choice([0.0, 0.0, 300_000.0]),
            "other_residential_property_secured_debt": rng.choice([0.0, 0.0, 290_000.0]),
        })
    return UKSingleYearDataset(
        person=pd.DataFrame(ppl), benunit=pd.DataFrame({"benunit_id": range(1, n + 1)}),
        household=pd.DataFrame(hh), fiscal_year=year)


REFORMS = {
    "current law": None,
    "abolish dividends": remove("dividend_income", "abolish"),
    "neutralise pensions": remove("employee_pension_contributions", "neutralise"),
    "abolish savings": remove("savings", "abolish"),
    "trading allowance": {"gov.hmrc.income_tax.allowances.trading_allowance": {"2028": 1_234.56}},
    "limits": {f"{P}.income.limit": {"2028": 20_000}, f"{P}.capital.limit": {"2028": 6_000}},
    "both": {f"{P}.require_both_tests": {"2028": True}},
}


@pytest.mark.parametrize("name", list(REFORMS))
@short
def test_against_the_models_own_totals_on_made_up_data(name):
    """Away from the limits, eligibility is what the stored totals say."""
    sim = Microsimulation(dataset=dataset(random.Random(5), 1500), reform=REFORMS[name])
    for year in (2028, 2030, 2032):
        el = np.asarray(sim.calculate(EL, year)).astype(bool)
        inc = np.asarray(sim.calculate("total_income", year, map_to="household"), float)
        hh = sim.populations["household"]
        v = lambda n: np.asarray(hh.simulation.calculate(n, year, map_to="household"), float)
        cap = np.maximum(v("savings"), 0) + v("cash_isa") + v("lifetime_isa_countable_capital")
        cap += np.maximum(v("share_like_capital_without_sale_expenses"), 0)
        for n in ("share_like_capital_with_sale_expenses", "owned_land", "other_property_value",
                  "overseas_property_value", "non_residential_property_value"):
            cap += 0.9 * np.maximum(v(n), 0)
        cap += np.maximum(0, 0.9 * v("other_residential_property_value") - v("other_residential_property_secured_debt"))
        p = sim.tax_benefit_system.parameters(f"{year}-01-01").gov.hmrc.council_tax.high_value_surcharge.deferral
        a, b = inc <= p.income.limit, cap <= p.capital.limit
        dis = v("is_severely_disabled_for_benefits") > 0
        want = (v("high_value_council_tax_surcharge_liability") > 0) & (((a & b) if p.require_both_tests else (a | b)) | dis)
        clear = (np.abs(inc - p.income.limit) > 0.05) & (np.abs(cap - p.capital.limit) > 0.05)
        show("DATA", name, year, len(el), el.sum(), clear.sum(), (el != want)[clear].sum())
        np.testing.assert_array_equal(el[clear], want[clear])
        assert el.sum() > 20


@short
def test_worked_out_amounts_match_the_stored_ones():
    """The totals added up again are within pennies of the stored ones."""
    from policyengine_uk.utils import exact_amounts as ea

    find = ea.ExactAmounts._find
    seen = []

    def record(self, name):
        found = find(self, name)
        if name == "total_income":
            stored = np.asarray(self._population(name, self._period), float)
            seen.append(np.abs(np.asarray(found[0], float) - stored))
        return found

    ea.ExactAmounts._find = record
    try:
        sim = Microsimulation(dataset=dataset(random.Random(9), 1500))
        for year in (2028, 2032):
            sim.calculate(EL, year)
    finally:
        ea.ExactAmounts._find = find
    show("GAP", [(gap.max(), (gap > 0).mean()) for gap in seen])
    assert seen and max(gap.max() for gap in seen) < 0.1


@short
def test_speed():
    import time

    sim = Microsimulation(dataset=dataset(random.Random(1), 20_000))
    sim.calculate("household_net_income", 2028)
    sim.calculate("total_income", 2028)
    t = time.time()
    sim.calculate(EL, 2028)
    show("SPEED", time.time() - t)
    assert time.time() - t < 20


@short
def test_show_the_figures():
    """Fails on purpose, to print."""
    LINES.clear()
    test_report_households()
    test_everybody_together_and_alone(2030)
    test_labour_supply_responses(True, True)
    test_other_sources_of_income()
    test_taxed_basic_income_and_components()
    test_worked_out_amounts_match_the_stored_ones()
    test_against_the_models_own_totals_on_made_up_data("current law")
    raise AssertionError("\n".join(["figures", *LINES]))


def test_dump():
    """Fails on purpose, to print every amount behind one total."""
    from policyengine_uk.utils import exact_amounts as ea

    lines = []
    for extra in ({}, {"dividend_income": 0.01}):
        kept = []
        init = ea.ExactAmounts.__init__

        def keep(self, *a, **k):
            init(self, *a, **k)
            kept.append(self)

        ea.ExactAmounts.__init__ = keep
        try:
            sim = build([({}, [PENSION | extra, {}])])
            lines.append(f"figures {extra} {out(sim, EL)} {out(sim, 'high_value_council_tax_surcharge_liability')}")
        finally:
            ea.ExactAmounts.__init__ = init
        for k in kept:
            for name, (amount, count, largest) in k._known.items():
                amount = np.asarray(amount, float)
                if amount.any():
                    lines.append(f"{name} {amount[0]!r} stored {float(sim.calculate(name, 2028)[0])!r} {count} {largest}")
    pytest.fail("\n".join(lines), pytrace=False)


def test_two_names_for_pay():
    """Fails on purpose, to print."""
    a = ({}, [PENSION | {"dividend_income": 0.01}, {}])
    b = ({}, [{"employment_income": 90_000}])
    lines = ["figures"]
    for homes in ([a], [a, b]):
        sim = build(homes)
        for v in ("employment_income_before_lsr", "employment_income", "total_income", EL):
            lines.append(f"{len(homes)} {v} {out(sim, v)}")
    pytest.fail("\n".join(lines), pytrace=False)
