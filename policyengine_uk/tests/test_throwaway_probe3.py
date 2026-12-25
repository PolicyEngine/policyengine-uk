"""Throwaway: households for a check of what a transfer gives."""

import warnings

import numpy as np
import pandas as pd
import pytest
from policyengine_core.experimental.memory_config import MemoryConfig
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_adopted_populations_export import (
    GDP_PER_HEAD,
    OBR_SAVINGS_INCOME_2022_2025 as OBR,
    owners,
    pensioner,
)
from policyengine_uk.utils.household_subset import household_subset
from policyengine_uk.utils.state_pension import SPLIT_INPUTS
from policyengine_uk.utils.supplied_inputs import set_model_value

REPORT = "state_pension_reported"
LINES = []


def show(label, function):
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = function()
        kinds = sorted({w.category.__name__ for w in caught} - {"DeprecationWarning", "FutureWarning"})
        if isinstance(result, np.ndarray):
            result = result.tolist()
        LINES.append(f"{label}: {str(result)[:230]} {kinds or ''}")
    except Exception as error:
        LINES.append(f"{label}: RAISED {type(error).__name__}: {str(error)[:200]}")


def flush():
    text = "\n".join(LINES)
    LINES.clear()
    raise AssertionError("\nE   " + text.replace("\n", "\nE   "))


def v(sim, name, year):
    return np.asarray(sim.calculate(name, year))


def removes(name):
    class Remove(Reform):
        def apply(self):
            del self.variables[name]

    return Remove


def neutralizes(name):
    class Neutralize(Reform):
        def apply(self):
            self.neutralize_variable(name)

    return Neutralize


def test_reviewers_households():
    donor = pensioner(1, OBR, state_pension_reported=np.array([5967], dtype=np.float32))
    r = pensioner(2, GDP_PER_HEAD)
    r.build_from_populations(donor.populations)
    donor.dataset[2023].tables[0][REPORT].array[0] = 5200
    show("3102 P1a dataset report", lambda: r.dataset[2023].tables[0][REPORT].tolist())
    show("3102 P1a pension", lambda: v(r, "state_pension", 2023))
    e = UKSingleYearDataset.from_simulation(r, 2023)
    show("3102 P1a export", lambda: e.person[REPORT].tolist())
    show("3102 P1a reload", lambda: v(Simulation(dataset=e), "state_pension", 2023))
    show("3102 P1a donor", lambda: v(donor, "state_pension", 2023))

    donor = pensioner(1, OBR)
    set_model_value(donor, "adjusted_net_income", 2023, [50000])
    r = pensioner(2, GDP_PER_HEAD)
    r.build_from_populations(donor.populations)
    for label, sim in (
        ("donor", donor),
        ("recipient", r),
        ("donor reload", Simulation(dataset=UKSingleYearDataset.from_simulation(donor, 2023))),
        ("recipient frame", Simulation(dataset=r.to_input_dataframe())),
        ("recipient reload", Simulation(dataset=UKSingleYearDataset.from_simulation(r, 2023))),
    ):
        show(f"3102 P1b {label}", lambda: (v(sim, "net_income", 2023).tolist(), v(sim, "income_tax", 2023).tolist()))

    from policyengine_uk.tests import test_trading_allowance_claim_status_data_year as t

    core = t.core_simulation_over_a_claimant_frame()
    r = Simulation(situation={"people": {"a": {"age": {2025: 40}}}})
    show("3102 P2 core", lambda: r.build_from_populations(core.populations))
    show("3102 P2 core owners", lambda: (owners(core) == {id(core)}, owners(r) == {id(r)}))

    whole = pensioner([1, 2], GDP_PER_HEAD)
    s = Simulation(situation={"people": {"a": {"age": {2023: 40}}}})
    with household_subset(whole, "x", np.array([True, False])) as sub:
        show("3102 P2 subset takes", lambda: sub.simulation.build_from_populations(s.populations))
        show("3102 P2 subset months after", lambda: v(sub.simulation, "months_since_last_birthday", 2023))
        show("subset subsample", lambda: sub.simulation.subsample(n=1, seed=0, time_period=2023).populations["person"].count)
        show("subset after subsample", lambda: v(sub.simulation, "savings_interest_income", 2023))

    # 3250
    r = Simulation(situation={"people": {"a": {"age": {2026: 30}, "employment_income": {2026: 1}}}})
    d = Simulation(situation={"people": {"a": {"age": {2026: 40}, "employment_income": {2026: 30000}}}})
    r.baseline = CoreSimulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation={"people": {"p": {"age": {2026: 50}}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"]}}},
    )
    show("3250 P1a", lambda: r.build_from_populations(d.populations))
    show("3250 P1a donor owned", lambda: [p.simulation is d for p in d.populations.values()])

    split = dict(state_pension_flat_share=0.5, state_pension_addon_weekly_base=60.0, state_pension_split_type="BASIC")
    d = pensioner(3, OBR, state_pension_reported=8320.0, **split)
    for name in SPLIT_INPUTS:
        r = pensioner(1, GDP_PER_HEAD)
        r.baseline = pensioner(1, GDP_PER_HEAD, reform=removes(name))
        show(f"3250 P1b {name}", lambda: r.build_from_populations(d.populations))
        show("   ids", lambda: [np.asarray(x.populations["household"].ids).tolist() for x in (r, r.baseline, r.baseline.baseline)])
    r = pensioner(1, GDP_PER_HEAD)
    r.baseline = pensioner(1, GDP_PER_HEAD, reform=neutralizes(SPLIT_INPUTS[0]))
    r.build_from_populations(d.populations)
    show("3250 P3 same dataset object / tables", lambda: (r.dataset is r.baseline.dataset, r.dataset[2023].tables[0] is r.baseline.dataset[2023].tables[0]))
    flush()



@pytest.mark.parametrize("name", [*SPLIT_INPUTS, "capital_gains_badr", "attends_private_school"])
def test_after_a_removed_variable(name):
    split = dict(state_pension_flat_share=0.5, state_pension_addon_weekly_base=12.825, state_pension_split_type="NEW", capital_gains_badr=5000.0, attends_private_school=False)
    donor = lambda: pensioner([3, 4], OBR, state_pension_reported=5967.0, **split)
    fresh = lambda: pensioner([3, 4], OBR, reform=removes(name), state_pension_reported=5967.0, **split)

    def taken():
        r = pensioner(1, GDP_PER_HEAD, reform=removes(name))
        r.build_from_populations(donor().populations)
        return r

    def as_baseline():
        r = pensioner(1, GDP_PER_HEAD)
        r.baseline = pensioner(1, GDP_PER_HEAD, reform=removes(name))
        r.build_from_populations(donor().populations)
        return r.baseline

    def ask(make, what):
        try:
            s = make()
            if what == "keys":
                return (name in s.input_variables, any(k[0] == name for k in s._user_input_keys))
            if what == "hours":
                s.set_input("hours_worked", 2023, [5, 6])
                return v(s, "hours_worked", 2023).tolist()
            if what == "report":
                v(s, "age", 2025)
                s.set_input(REPORT, 2023, [5000, 0])
            if what == "delete":
                s.delete_arrays(REPORT)
            if what == "reset":
                s.reset_calculations()
            if what == "branch":
                s = s.get_branch("b")
            if what == "clone":
                s = s.clone()
            if what == "subsample":
                s = s.subsample(n=5, seed=0, time_period=2023)
            if what == "frame":
                return sorted(s.to_input_dataframe())
            if what == "export":
                return sorted(UKSingleYearDataset.from_simulation(s, 2023).person)
            return [v(s, x, y).tolist() for x in ("state_pension", "capital_gains_tax", "household_net_income") for y in (2023, 2025)]
        except Exception as error:
            return f"{type(error).__name__}"

    for what in ("keys", "hours", "plain", "report", "delete", "reset", "branch", "clone", "subsample", "frame", "export"):
        f, t, b = ask(fresh, what), ask(taken, what), ask(as_baseline, what)
        if what in ("subsample",):
            b = t
        LINES.append(f"{name} {what}: " + (f"all equal {str(f)[:90]}" if f == t == b else f"fresh {str(f)[:110]} | taken {str(t)[:110]} | baseline {str(b)[:110]}"))
    flush()


def test_own_reforms_and_later_changes():
    pay = lambda **k: pensioner([1, 2], OBR, employment_income=30000.0, **k)
    tax25 = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2023": 0.25}}

    class Flat(Reform):
        def apply(self):
            from policyengine_core.variables import Variable
            from policyengine_core.periods import YEAR
            from policyengine_uk.entities import Person

            class income_tax(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR
                label = "Income tax"

                def formula(person, period, parameters):
                    return 0.1 * person("employment_income", period)

            self.update_variable(income_tax)

    for label, reform in (("neutralized", neutralizes("income_tax")), ("flat", Flat), ("rate", tax25)):
        r = pensioner(9, GDP_PER_HEAD, reform=reform)
        d = pay()
        r.build_from_populations(d.populations)
        f = pay(reform=reform)
        for year in (2023, 2026):
            show(f"{label} own reform {year} taken", lambda: (v(r, "income_tax", year).tolist(), v(r, "household_net_income", year).tolist(), v(r.baseline, "income_tax", year).tolist()))
            show(f"{label} own reform {year} fresh", lambda: (v(f, "income_tax", year).tolist(), v(f, "household_net_income", year).tolist(), v(f.baseline, "income_tax", year).tolist()))
    # reform applied after the transfer
    r, f = pensioner(9, GDP_PER_HEAD), pay()
    v(r, "household_net_income", 2025)
    r.build_from_populations(pay().populations)
    v(r, "household_net_income", 2025), v(f, "household_net_income", 2025)
    for s in (r, f):
        s.apply_reform(neutralizes("national_insurance"))
        show("later neutralize", lambda: (v(s, "national_insurance", 2025).tolist(), v(s, "household_net_income", 2025).tolist(), v(s.baseline, "national_insurance", 2025).tolist()))
        s.set_input("employment_income_before_lsr", 2025, [20000, 40000])
        show("later input", lambda: (v(s, "income_tax", 2025).tolist(), v(s, "household_net_income", 2025).tolist(), v(s, "household_net_income", 2027).tolist()))
        s.set_input("employment_income_before_lsr", 2024, [-100, 0])
        show("later earlier year", lambda: (v(s, "income_tax", 2024).tolist(), v(s, "household_net_income", 2025).tolist()))
        s.delete_arrays("employment_income_before_lsr", 2025)
        show("deleted", lambda: (v(s, "employment_income", 2025).tolist(), v(s, "household_net_income", 2025).tolist()))
        show("subsample", lambda: v(s.subsample(n=1, seed=1, time_period=2025), "household_net_income", 2025))
        show("subsample baseline", lambda: v(s.baseline, "household_net_income", 2025))
    flush()


def test_warning_given_before():
    bad = dict(state_pension_flat_share=0.9, state_pension_addon_weekly_base=99.0, state_pension_split_type="NEW")
    d = pensioner(1, OBR, state_pension_reported=5967.0, **bad)
    r = pensioner(2, GDP_PER_HEAD, state_pension_reported=5200.0, **bad)
    show("recipient's own", lambda: v(r, "state_pension", 2024))
    r.build_from_populations(d.populations)
    show("after taking a misfit", lambda: v(r, "state_pension", 2024))
    show("its baseline", lambda: v(r.baseline, "state_pension", 2024))
    c = pensioner(2, GDP_PER_HEAD, state_pension_reported=5200.0, **bad)
    c.build_from_populations(d.populations)
    show("without a first warning", lambda: v(c, "state_pension", 2024))
    flush()


