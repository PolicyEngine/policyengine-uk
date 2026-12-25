"""Throwaway: digests of results, to compare two commits."""

import hashlib
import logging
from types import MappingProxyType

from policyengine_core.parameters import Parameter
from policyengine_core.reforms import Reform, set_parameter

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario

LP = "gov.dwp.housing_benefit.means_test.income_disregard.lone_parent"
UC = "gov.dwp.universal_credit.elements.disabled.amount"
PA = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
GONE = (
    "gov.dwp.ESA.income.earn_disregard",
    "gov.dwp.ESA.income.income_disregard_lone_parent",
    "gov.dwp.ESA.income.income_disregard_single",
    "gov.dwp.ESA.income.pension_disregard",
    "gov.dwp.LHA.means_test.income_disregard_lone",
    "gov.dwp.LHA.means_test.income_disregard_lone_parent",
    "gov.dwp.LHA.means_test.pension_disregard",
    "gov.dwp.income_support.means_test.pension_disregard",
)
VARS = [
    "housing_benefit",
    "housing_benefit_special_earnings_disregard",
    "housing_benefit_applicable_income_disregard",
    "esa_income",
    "income_support",
    "jsa_income",
    "jsa_contrib",
    "tax_credits",
    "tax_credits_reduction",
    "pension_credit",
    "universal_credit",
    "council_tax_benefit",
    "hbai_household_net_income",
]


def situation(year):
    people, benunits, households = {}, {}, {}
    n = 0
    for region in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        for kind in ("lone", "couple", "single", "pensioner"):
            for pay in (0, 5_200, 10_400, 31_000):
                n += 1
                a = f"a{n}"
                members = [a]
                people[a] = {
                    "age": {year: 72 if kind == "pensioner" else 40},
                    "employment_income": {year: pay},
                    "weekly_hours": {year: 16 if pay else 0},
                    "private_pension_income": {year: 4_000 if n % 3 == 0 else 0},
                    "housing_benefit_reported": {year: 5_000},
                    "esa_income_reported": {year: 3_000 if n % 5 == 0 else 0},
                    "income_support_reported": {year: 3_000 if n % 7 == 0 else 0},
                }
                if kind == "couple":
                    people[f"b{n}"] = {
                        "age": {year: 38},
                        "employment_income": {year: 3_000},
                        "weekly_hours": {year: 8},
                    }
                    members.append(f"b{n}")
                if kind in ("lone", "couple"):
                    people[f"c{n}"] = {"age": {year: 5}}
                    members.append(f"c{n}")
                benunits[f"u{n}"] = {
                    "members": members,
                    "would_claim_uc": {year: n % 2 == 0},
                }
                households[f"h{n}"] = {
                    "members": members,
                    "region": {year: region},
                    "rent": {year: 9_000},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "council_tax": {year: 1_500},
                }
    return {"people": people, "benunits": benunits, "households": households}


def digest(simulation, years, drop=True):
    if drop:
        simulation.drop_computed_arrays()
    known = [v for v in VARS if v in simulation.tax_benefit_system.variables]
    h = hashlib.sha256()
    total = 0.0
    for v in known:
        for y in years:
            a = simulation.calculate(v, y)
            h.update(a.tobytes())
            total += float(a.sum())
    p = hashlib.sha256()
    for node in simulation.tax_benefit_system.parameters.get_descendants():
        if isinstance(node, Parameter) and not node.name.endswith(GONE):
            p.update(
                repr(
                    (node.name, [(e.instant_str, e.value) for e in node.values_list])
                ).encode()
            )
    return f"{len(known)} {total:.2f} {h.hexdigest()[:12]} {p.hexdigest()[:12]}"


class Written(Reform):
    def apply(self):
        self.parameters.get_child(LP).update(period="year:2025:3", value=40)


def callback(parameters):
    parameters.get_child(LP).update(period="year:2025:3", value=40)
    return parameters


def test_compare(monkeypatch, caplog):
    monkeypatch.setattr(
        "policyengine_uk.simulation.CountryTaxBenefitSystem", system.clone
    )
    out = []
    for year in (2015, 2018, 2021, 2024, 2025, 2026, 2029):
        out.append(f"base {year} {digest(Simulation(situation=situation(year)), [year])}")
    base = Simulation(situation=situation(2025))
    d = {LP: {"2025": 40}, PA: {"2025-01-01.2026-12-31": 15_000}}
    reforms = {
        "dict": d,
        "dict_scalar": {LP: 40},
        "dict_day": {LP: {"2025-01-01": 40}},
        "from_dict": Reform.from_dict(d),
        "from_dict_open": Reform.from_dict({LP: {"2025-04-06": 40}}),
        "proxy": Reform.from_dict(MappingProxyType(d)),
        "set": set_parameter(LP, 40, period="year:2025:2"),
        "tuple": (d, (Reform.from_dict({LP: {"2025": 45}}),), Written),
        "written": Written,
        "base_path": {f"baseline.{LP}": {"2025": 40}, LP: {"2025": 41}},
        "empty": {},
        "empty_entry": {LP: {}},
        "unknown": {LP: {"2025": 40}, "gov.dwp.not_there": {"2025": 1}},
        "male_child": {
            LP: {"2025": 40},
            "gov.dwp.state_pension.age.male.age[0].threshold": {"2025": 1},
        },
        "uc": {UC: {"2025": 9}},
    }
    routes = {
        "apply": lambda s, r: s.apply_reform(r),
        "set_": lambda s, r: s.tax_benefit_system.apply_reform_set(r),
        "scen": lambda s, r: Scenario.from_reform(r).apply(s),
        "modify": lambda s, r: s.tax_benefit_system.modify_parameters(r),
        "changes": lambda s, r: s.apply_parameter_changes(r),
        "pc": lambda s, r: Scenario(parameter_changes=r).apply(s),
    }
    for rn, route in routes.items():
        for name, reform in reforms.items():
            if rn in ("modify", "changes", "pc") and not isinstance(reform, dict):
                continue
            if rn == "pc":
                reform = {k: 40 for k in reform}
            s = base.clone()
            caplog.clear()
            err = ""
            with caplog.at_level(logging.WARNING):
                try:
                    route(s, reform)
                except Exception as e:
                    err = f"{type(e).__name__}:{str(e)[:50]!r}"
            logs = len(caplog.records)
            out.append(f"{rn} {name} {digest(s, [2025, 2026])} logs={logs} {err}")
    s = base.clone()
    s.tax_benefit_system.modify_parameters(modifier_function=callback)
    out.append(f"callback {digest(s, [2025])}")
    for name, reform in reforms.items():
        try:
            s = Simulation(situation=situation(2025), reform=reform)
            out.append(f"build {name} {digest(s, [2025, 2026], drop=False)}")
        except Exception as e:
            out.append(f"build {name} {type(e).__name__}:{str(e)[:50]!r}")
    both = Scenario.from_reform(d) + Scenario(parameter_changes={LP: {"2025": 44}})
    out.append(f"sum {digest(Simulation(situation=situation(2025), scenario=both), [2025])}")
    k = (len(out) + 1) // 2
    raise AssertionError("\n" + "\n".join(out[:]))
