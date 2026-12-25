"""Throwaway: the reviewer's cases and others, with figures."""

from types import MappingProxyType

from policyengine_core.reforms import Reform, set_parameter

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.tests.test_removed_unread_benefit_disregard_parameters import (
    SITUATION,
    parameters_and_arrays,
)
from policyengine_uk.utils.dated_reforms import ALL_PERIODS, LegacyOverride
from policyengine_uk.utils.scenario import DatedReform, Scenario

LP = "gov.dwp.housing_benefit.means_test.income_disregard.lone_parent"
E = "gov.dwp.ESA.income.earn_disregard"
OBR = "gov.simulation.labor_supply_responses.obr_elasticities"
V = {LP: {"2025": 40}}
X = {E: {"2025": 40}}
STANDARD = "housing_benefit_special_earnings_disregard"
FD = Reform.from_dict


class Note(Reform):
    parameter_values = {E: {"2025": 40}}

    def apply(self):
        self.parameters.get_child(LP).update(period="2025", value=40)


class Child(FD({**V, **X})):
    pass


class Super(FD({**V, **X})):
    def apply(self):
        super().apply()


Borrowed = type("Borrowed", (Reform,), {"apply": FD({**V, **X}).apply})


class CallsModify(Reform):
    def apply(self):
        self.modify_parameters({**V, **X})


def mutated():
    s = Scenario.from_reform(V)
    s.dated_reforms[0].changes.update(X)
    return s


def tbs(s):
    return s.tax_benefit_system


def branch(s, r):
    s.get_branch("b").apply_reform(r)


CASES = {
    "P1a tuple(valid, from_dict)": lambda s: Scenario.from_reform((V, FD(X))).apply(s),
    "P1b modify dict": lambda s: tbs(s).modify_parameters({**V, **X}),
    "P1b modify empty": lambda s: tbs(s).modify_parameters({E: {}}),
    "P2 baseline apply": lambda s: s.apply_reform({**V, f"baseline.{E}": {"2025": 40}}),
    "P2 baseline set": lambda s: tbs(s).apply_reform_set(
        {**V, f"baseline.{E}": {"2025": 40}}
    ),
    "P2 baseline empty": lambda s: s.apply_reform({**V, f"baseline.{E}": {}}),
    "P2 note apply (runs)": lambda s: s.apply_reform(Note),
    "P2 note set (runs)": lambda s: tbs(s).apply_reform_set(Note),
    "P2 note scenario (runs)": lambda s: Scenario.from_reform(Note).apply(s),
    "P2 proxy apply": lambda s: s.apply_reform(FD(MappingProxyType({**V, **X}))),
    "P2 proxy set": lambda s: tbs(s).apply_reform_set(FD(MappingProxyType({**V, **X}))),
    "P3 empty from_dict": lambda s: Scenario.from_reform(FD({E: {}})).apply(s),
    "P3 valid, empty": lambda s: Scenario.from_reform((V, FD({E: {}}))).apply(s),
    "subclass of from_dict": lambda s: s.apply_reform(Child),
    "super().apply()": lambda s: s.apply_reform(Super),
    "borrowed apply": lambda s: s.apply_reform(Borrowed),
    "class calls modify": lambda s: s.apply_reform(CallsModify),
    "labor alias": lambda s: s.apply_reform({**V, OBR: {"2025": True}}),
    "labor alias baseline": lambda s: s.apply_reform(
        {**V, f"baseline.{OBR}": {"2025": True}}
    ),
    "labor alias modify": lambda s: tbs(s).modify_parameters({**V, OBR: {}}),
    "bracket": lambda s: s.apply_reform({**V, f"{E}[0].amount": {"2025": 4}}),
    "child": lambda s: s.apply_reform({**V, f"{E}.x": {"2025": 4}}),
    "pc nested": lambda s: Scenario(
        parameter_changes={LP: 40, "gov.dwp.ESA.income": {"earn_disregard": 40}}
    ).apply(s),
    "pc baseline nested": lambda s: Scenario(
        parameter_changes={LP: 40, "baseline": {E: 40}}
    ).apply(s),
    "pc baseline empty": lambda s: Scenario(
        parameter_changes={LP: 40, f"baseline.{E}": {}}
    ).apply(s),
    "mutated scenario": lambda s: mutated().apply(s),
    "sum": lambda s: (
        Scenario(parameter_changes={LP: 40})
        + Scenario(dated_reforms=[DatedReform(reading="reform_dict", changes=X)])
    ).apply(s),
    "overrides": lambda s: tbs(s).add_legacy_overrides(
        [LegacyOverride(p, None, 40, ALL_PERIODS) for p in (LP, E)]
    ),
    "branch": lambda s: branch(s, (V, X)),
    "set_parameter": lambda s: s.apply_reform((V, set_parameter(E, 40, period="2025"))),
    "from_dict on a system": lambda s: FD({**V, **X})(tbs(s)),
    "core apply by hand": lambda s: FD({**V, **X}).apply(tbs(s)),
    "off-list deleted name": lambda s: s.apply_reform(
        {**V, "gov.hmrc.income_tax.income_tax_additions": {"2025": 1}}
    ),
    "int key": lambda s: s.apply_reform({**V, 7: {"2025": 1}}),
    "list": lambda s: s.apply_reform([V, X]),
}


def test_probe(monkeypatch):
    monkeypatch.setattr(
        "policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone
    )
    base = Simulation(situation=SITUATION)
    out = []
    for name in ("housing_benefit", "universal_credit", STANDARD):
        out.append(f"base {name} {base.calculate(name, 2025)}")
    for name, case in CASES.items():
        s = base.clone()
        s.calculate("housing_benefit", 2025)
        before = parameters_and_arrays(s)
        try:
            case(s)
            err = "RAN"
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:75]}"
        same = parameters_and_arrays(s) == before
        weekly = tbs(s).parameters.get_child(LP)("2025")
        s.drop_computed_arrays()
        out.append(
            f"{name} | same={same} weekly={weekly} "
            f"annual={s.calculate(STANDARD, 2025)[0]} | {err}"
        )
    raise AssertionError("\n" + "\n".join(out))
