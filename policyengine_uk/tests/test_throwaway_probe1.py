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


@pytest.mark.parametrize("name", [*SPLIT_INPUTS, "capital_gains_badr"])
def test_after_a_removed_variable(name):
    split = dict(state_pension_flat_share=0.5, state_pension_addon_weekly_base=12.825, state_pension_split_type="NEW", capital_gains_badr=5000.0)

    def donor():
        return pensioner([3, 4], OBR, state_pension_reported=5967.0, **split)

    def fresh():
        return pensioner([3, 4], OBR, reform=removes(name), state_pension_reported=5967.0, **split)

    def taken():
        r = pensioner(1, GDP_PER_HEAD, reform=removes(name))
        r.build_from_populations(donor().populations)
        return r

    def as_baseline():
        r = pensioner(1, GDP_PER_HEAD)
        r.baseline = pensioner(1, GDP_PER_HEAD, reform=removes(name))
        r.build_from_populations(donor().populations)
        return r.baseline

    for label, make in (("fresh", fresh), ("taken", taken), ("baseline", as_baseline)):
        show(f"{label} variable names in inputs", lambda: (name in make().input_variables, any(k[0] == name for k in make()._user_input_keys)))
        show(f"{label} pension 2023", lambda: v(make(), "state_pension", 2023))
        show(f"{label} pension 2025", lambda: v(make(), "state_pension", 2025))
        show(f"{label} net income 2025", lambda: v(make(), "household_net_income", 2025))

        def set_later():
            s = make()
            v(s, "household_net_income", 2025)
            s.set_input(REPORT, 2023, [5000, 0])
            return v(s, "state_pension", 2023)

        def delete():
            s = make()
            s.delete_arrays(REPORT)
            return v(s, "state_pension", 2023)

        def reset():
            s = make()
            s.reset_calculations()
            return v(s, "state_pension", 2023)

        def hours():
            s = make()
            s.set_input("hours_worked", 2023, [5, 6])
            return v(s, "hours_worked", 2023)

        show(f"{label} set report", set_later)
        show(f"{label} set hours", hours)
        show(f"{label} delete report", delete)
        show(f"{label} reset", reset)
        show(f"{label} frame", lambda: len(make().to_input_dataframe()))
        show(f"{label} export", lambda: len(UKSingleYearDataset.from_simulation(make(), 2023).person))
        show(f"{label} branch", lambda: v(make().get_branch("b"), "state_pension", 2023))
        show(f"{label} clone", lambda: v(make().clone(), "state_pension", 2023))
        if label != "baseline":
            show(f"{label} subsample", lambda: v(make().subsample(n=5, seed=0, time_period=2023), "state_pension", 2023))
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


@pytest.mark.parametrize("year", [2023, 2026])
def test_health_element(year):
    who = dict(age=[40, 40, 40], uc_limited_capability_for_WRA=[True, True, False], would_claim_uc=True, savings_interest_income=0.0)

    def make(ids, **k):
        n = len(ids)
        cols = {a: (b if not isinstance(b, list) else b[:n]) for a, b in who.items()}
        benunit = cols.pop("would_claim_uc")
        sim = Simulation(
            dataset=UKSingleYearDataset(
                person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "gender": "MALE", "months_since_last_birthday": 0, **cols}),
                benunit=pd.DataFrame({"benunit_id": ids, "would_claim_uc": benunit}),
                household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "WALES", "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
                fiscal_year=year,
            ),
            **k,
        )
        return sim

    d = make([1, 2, 3])
    r = make([9])
    r.build_from_populations(d.populations)
    ed, er = (UKSingleYearDataset.from_simulation(s, year) for s in (d, r))
    show("columns donor", lambda: ed.benunit.to_dict("list"))
    show("columns recipient", lambda: er.benunit.to_dict("list"))
    for label, s in (("donor", d), ("recipient", r), ("donor reload", Simulation(dataset=ed)), ("recipient reload", Simulation(dataset=er)), ("recipient frame", Simulation(dataset=r.to_input_dataframe()))):
        for y in (2025, 2026, 2027, 2030):
            show(f"{label} {y}", lambda: (v(s, "uc_LCWRA_element", y).round(2).tolist(), v(s, "universal_credit", y).round(2).tolist()))
    flush()


def test_disk_microsimulation_and_chains():
    d = pensioner([1, 2], OBR, state_pension_reported=5967.0)
    d.memory_config = MemoryConfig(max_memory_occupation=0)
    d.set_input("hours_worked", 2023, [520, 104])
    r = pensioner(5, GDP_PER_HEAD)
    r.build_from_populations(d.populations)
    d.set_input("hours_worked", 2023, [7, 7])
    show("disk recipient", lambda: v(r, "hours_worked", 2023))
    r.set_input("hours_worked", 2023, [8, 8])
    show("disk donor", lambda: v(d, "hours_worked", 2023))
    show("disk baseline", lambda: v(r.baseline, "hours_worked", 2023))
    a, b, c = pensioner(1, OBR, state_pension_reported=5967.0), pensioner(2, GDP_PER_HEAD, state_pension_reported=5200.0), pensioner([3, 4], GDP_PER_HEAD)
    b0 = pensioner(2, GDP_PER_HEAD, state_pension_reported=5200.0)
    b.build_from_populations(a.populations)
    c.build_from_populations(b.populations)
    a.build_from_populations(b0.populations)
    show("chain", lambda: [(v(s, "state_pension", 2024).tolist(), v(s, "savings_interest_income", 2024).tolist(), v(s.baseline, "state_pension", 2024).tolist()) for s in (a, b, c)])
    b.build_from_populations(b.populations)
    show("own again", lambda: (v(b, "state_pension", 2024).tolist(), owners(b) == {id(b)}))
    m = Microsimulation(dataset=pensioner([1, 2, 3], OBR, state_pension_reported=5967.0).dataset)
    s = pensioner(9, GDP_PER_HEAD)
    s.build_from_populations(m.populations)
    show("from micro", lambda: v(s, "state_pension", 2023))
    m2 = Microsimulation(dataset=pensioner([9], OBR).dataset)
    m2.build_from_populations(s.populations)
    show("micro sum", lambda: float(m2.calculate("state_pension", 2023).sum()))
    show("micro subsample", lambda: float(m2.subsample(n=2, seed=3, time_period=2023).calculate("state_pension", 2023).sum()))
    # Tables shared by a donor's other year or a plain single-year dataset
    x = pensioner(1, OBR, state_pension_reported=-10.0, self_employment_income=-5000.0)
    y = pensioner(2, GDP_PER_HEAD)
    y.build_from_populations(x.populations)
    show("negative", lambda: [(v(s, "self_employment_income", 2023).tolist(), v(s, "income_tax", 2023).tolist(), v(s, "household_net_income", 2024).tolist()) for s in (x, y)])
    flush()
