"""Throwaway: reforms that build a family's rent from its members' rents."""

import pytest
from policyengine_core import periods
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation
from policyengine_uk.entities import BenUnit

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
Y = 2026
SHOW = "personal_rent benunit_rent family_rent uc_eligible_rent universal_credit housing_benefit housing_costs income_tax council_tax_benefit hbai_household_net_income_ahc".split()


def run(people, families, home, alter=None, rate=0, times=1):
    d = lambda v: {k: {Y: x} for k, x in v.items()}

    def set_rate(p):
        p.gov.contrib.policyengine.economy.rent.update(period=f"year:{Y}:1", value=rate)
        return p

    class both(Reform):
        def apply(self):
            if alter:
                alter(self)
            self.modify_parameters(set_rate)

    s = Simulation(
        situation={
            "people": {k: d(v) for k, v in people.items()},
            "benunits": {f"f{i}": {"members": m, **d(v)} for i, (m, v) in enumerate(families)},
            "households": {"h": {"members": list(people), **d(home)}},
        },
        reform=both,
    )
    return [round(float(s.calculate(k, Y).sum()), 2) for k in SHOW]


class total(Variable):
    value_type = float
    entity = BenUnit
    definition_period = periods.YEAR

    def formula(benunit, period):
        return benunit.sum(benunit.members("personal_rent", period)) / 2


def named(name, **k):
    return type(name, (Variable,), k)


half = named("benunit_rent", value_type=float, entity=BenUnit, definition_period=periods.YEAR, formula=total.formula)
more = {n: named(n, adds=["personal_rent", "employment_income"]) for n in ("benunit_rent", "family_rent")}


def tenant(age=35, rent=6_000, **home):
    uc = age < 66
    return (
        {"a": {"age": age, "employment_income": 1_000 if age == 34 else 0}},
        [(["a"], {"would_claim_uc": uc, "would_claim_housing_benefit": not uc, "would_claim_pc": not uc})],
        {"rent": rent, "tenure_type": "RENT_FROM_COUNCIL", **home},
    )


def test_probe():
    out = []
    for rate in (0, 0.1, -0.2):
        out.append(("adds", rate, *run(*tenant(34), alter=lambda s: [s.update_variable(v) for v in more.values()], rate=rate)))
        out.append(("half", rate, *run(*tenant(), alter=lambda s: s.update_variable(half), rate=rate)))
    lodger = (
        {"a": {"age": 45, "is_household_head": True, "employment_income": 20_000}, "b": {"age": 30, "employment_income": 25_000, "rent_paid_as_lodger": 10_000}},
        [(["a"], {}), (["b"], {})],
        {"tenure_type": "OWNED_OUTRIGHT"},
    )
    for label, h in [
        ("council35", tenant()),
        ("council80", tenant(80)),
        ("private30k", tenant(35, 30_000, tenure_type="RENT_PRIVATELY")),
        ("mortgage", tenant(35, 0, tenure_type="OWNED_WITH_MORTGAGE", mortgage_interest_repayment=4_000)),
        ("lodger", lodger),
    ]:
        for rate in (0, 0.1):
            out.append((label, rate, *run(*h, rate=rate)))
    pytest.fail("PROBE\n" + "\n".join("P " + " ".join(map(str, o)) for o in out), pytrace=False)
