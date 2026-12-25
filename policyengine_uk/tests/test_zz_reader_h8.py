"""Throwaway reader's check of the interest income under reforms. Not for merging."""

import numpy as np
import pytest
from policyengine_core.periods import period as per
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.utils.student_loan_interest import plan_2_interest_income
from policyengine_uk.utils.student_loans import student_loan_income


class net_income(Variable):
    value_type = float
    entity = Person
    label = "x"
    definition_period = YEAR

    def formula(person, period, parameters):
        return person("employment_income", period) * 0.5


class net_income_before_trade_loss_relief(Variable):
    value_type = float
    entity = Person
    label = "x"
    definition_period = YEAR

    def formula(person, period, parameters):
        return person("employment_income", period) * 0.25


class r_net(Reform):
    def apply(self):
        self.update_variable(net_income)


class r_before(Reform):
    def apply(self):
        self.update_variable(net_income_before_trade_loss_relief)


class r_neutral(Reform):
    def apply(self):
        self.neutralize_variable("net_income_before_trade_loss_relief")


UBI = "gov.contrib.ubi_center.basic_income"
COMP = "gov.hmrc.income_tax.adjusted_net_income_components"
REFORMS = {
    "none": None,
    "taxable basic income": {
        f"{UBI}.amount.flat": {"2025": 1234.56},
        f"{UBI}.interactions.include_in_taxable_income": {"2025": True},
    },
    "components without dividends": {COMP: {"2025": ["taxable_employment_income", "taxable_pension_income"]}},
    "structural net income": r_net,
    "structural pre-loss": r_before,
    "neutral pre-loss": r_neutral,
}


def test_reforms():
    rng = np.random.default_rng(5)
    out = []
    people, bens, houses = {}, {}, {}
    y = 2025
    for i in range(400):
        inc = lambda p, lo, hi: {y: round(float(rng.random() < p) * float(rng.uniform(lo, hi)), 2)}
        big = 20 if i % 40 == 0 else 1
        people[f"p{i}"] = {
            "age": {y: int(rng.integers(20, 90))},
            "student_loan_plan": {y: "PLAN_2"},
            "employment_income": inc(0.7, 0, 80_000 * big),
            "self_employment_income": inc(0.3, -9_000, 40_000),
            "private_pension_income": inc(0.3, 0, 30_000),
            "state_pension_reported": inc(0.3, 0, 12_000),
            "savings_interest_income": inc(0.3, 0, 9_000),
            "dividend_income": inc(0.3, 0, 20_000),
            "property_income": inc(0.3, -4_000, 20_000),
            "miscellaneous_income": inc(0.2, 0, 5_000),
            "gift_aid": inc(0.2, 0, 3_000),
            "payroll_giving": inc(0.2, 0, 2_000),
            "benefits_in_kind": inc(0.2, 0, 9_000),
            "trading_loss": inc(0.1, 0, 20_000),
            "employee_pension_contributions": inc(0.3, 0, 6_000),
            "pension_contributions_via_salary_sacrifice": inc(0.2, 0, 6_000),
        }
        if i % 2:
            bens[f"b{i}"] = {"members": [f"p{i - 1}", f"p{i}"]}
            houses[f"h{i}"] = {"members": [f"p{i - 1}", f"p{i}"], "region": {y: ["SCOTLAND", "WALES", "LONDON", "NORTHERN_IRELAND"][i // 2 % 4]}}
    sit = {"people": people, "benunits": bens, "households": houses}
    for name, reform in REFORMS.items():
        try:
            sim = Simulation(situation=sit, reform=reform)
            rate = np.asarray(sim.calculate("plan_2_interest_rate", y))
            pop = sim.populations["person"]
            a = np.asarray(plan_2_interest_income(pop, per(y), sim.tax_benefit_system.parameters), dtype=float)
            b = np.asarray(student_loan_income(pop, per(y)), dtype=float)
            d = np.abs(a - b)
            ss = np.asarray(sim.calculate("taxable_social_security_income", y))
            rel = np.asarray(sim.calculate("trade_loss_relief_against_general_income", y))
            step = np.spacing(b.astype(np.float32))
            j = int(d.argmax())
            out.append(f"H {name}: mean income {a.mean():.0f}, >1p apart {(d > 0.0101).sum()} of {len(d)}, more than 8 float steps+1p {(d > 0.0101 + 8 * step).sum()}, max {d.max():.4f} at income {b[j]:.0f}; rates finite {np.isfinite(rate).all()} {rate.min():.5f}-{rate.max():.5f}; state benefits {(ss > 0).sum()} loss relief {(rel > 0).sum()}")
        except Exception as e:
            out.append(f"H {name}: {type(e).__name__} {str(e)[:150]}")
    pytest.fail("\n".join(out), pytrace=False)
