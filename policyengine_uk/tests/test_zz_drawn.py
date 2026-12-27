"""Throwaway: a percentage on rents against entering the changed rents."""

import numpy as np
import pytest
from policyengine_core import periods
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk.entities import BenUnit, Person
from policyengine_uk.tests.zz_homes import build, homes_for

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
RENT = "gov.contrib.policyengine.economy.rent"
# The variables to compare, each brought to the household.
NAMES = """housing_costs household_net_income household_net_income_ahc hbai_household_net_income
hbai_household_net_income_ahc household_benefits household_tax universal_credit housing_benefit pension_credit
income_tax national_insurance council_tax_benefit benefit_cap_reduction uc_eligible_rent
housing_benefit_eligible_rent housing_benefit_non_dep_deductions uc_non_dep_deductions rent_a_room_receipts
rent_from_boarders_and_lodgers working_tax_credit child_tax_credit income_support esa_income jsa_income
winter_fuel_allowance cost_of_living_support_payment expected_sdlt uc_housing_costs_element
housing_benefit_entitlement child_benefit""".split()


def at_home(sim, name, year):
    v = sim.tax_benefit_system.variables[name]
    x = np.asarray(sim.calculate(name, year), dtype=np.float64)
    if v.entity.key == "household":
        return x
    pop = sim.populations["person"]
    home = sim.populations["household"].members_entity_id
    if v.entity.key == "person":
        return np.bincount(home, x, minlength=sim.populations["household"].count)
    fam = sim.populations["benunit"].members_entity_id
    owner = np.zeros(sim.populations["benunit"].count, dtype=int)
    owner[fam] = home
    return np.bincount(owner, x, minlength=sim.populations["household"].count)


def amounts(sim, year):
    out = {}
    for name in NAMES:
        if name in sim.tax_benefit_system.variables:
            out[name] = at_home(sim, name, year)
    return out


@pytest.mark.parametrize("year", range(2015, 2031))
def test_drawn(year):
    r = {0.1: 0, -0.2: 0, 0.37: 0, -0.6: 0, -1: 0}
    text, worst = [], {}
    for rate in ([0.1, -0.2] + ([0.37] if year % 2 else [-0.6]) + ([-1] if year in (2017, 2022, 2026) else [])):
        nearer = further = same = homes = 0
        up = down = 0.0
        for kind, n in [("household", 30), ("person", 10), ("family", 10)]:
            hs = homes_for(1000 + year, kind, n)
            old = amounts(build(hs, year), year)
            new = amounts(build(hs, year, reform={RENT: {str(year): rate}}), year)
            true = amounts(build(hs, year, times=1 + rate), year)
            a = np.max([np.abs(old[k] - true[k]) for k in old], axis=0)
            b = np.max([np.abs(new[k] - true[k]) for k in old], axis=0)
            # Further if any single amount is further by over 2p.
            worse = np.max([np.abs(new[k] - true[k]) - np.abs(old[k] - true[k]) for k in old], axis=0)
            better = np.max([np.abs(old[k] - true[k]) - np.abs(new[k] - true[k]) for k in old], axis=0)
            homes += n
            further += int((worse > 0.02).sum())
            nearer += int(((worse <= 0.02) & (better > 0.02)).sum())
            up, down = max(up, float(better.max())), max(down, float(worse.max()))
            for k in old:
                g = float(np.abs(new[k] - true[k]).max())
                if g > 0.02:
                    worst[(rate, kind, k)] = round(g, 2)
            r[rate] = max(r[rate], float(b.max()))
        text.append(f"{rate}: n{homes} near {nearer} {up:.2f} far {further} {down:.4f} gap {r[rate]:.4f};")
    pytest.fail(f"Y{year} " + " ".join(text) + "\n" + str(list(worst.items())[:6])[:390], pytrace=False)


def reform_of(rate, year, alter):
    def set_rate(parameters):
        parameters.gov.contrib.policyengine.economy.rent.update(period=f"year:{year}:1", value=rate)
        return parameters

    class both(Reform):
        def apply(self):
            alter(self)
            self.modify_parameters(set_rate)

    return both


class half_person(Variable):
    value_type = float
    entity = Person
    definition_period = periods.YEAR

    def formula(person, period):
        return person.household("rent", period) * person("is_resolved_household_head", period) / 2


class flat_family(Variable):
    value_type = float
    entity = BenUnit
    definition_period = periods.YEAR

    def formula(benunit, period):
        return 3_000 * (benunit.household("rent", period) > 0) * benunit("benunit_contains_household_head", period)


def named(cls, name):
    return type(name, (Variable,), {k: v for k, v in vars(cls).items() if not k.startswith("__")})


def switch(name):
    return lambda s: s.parameters.gov.add_child(
        "abolitions", ParameterNode("gov.abolitions", data={name: {"values": {"2000-01-01": True}}})
    )


WAYS = {
    "plain": lambda s: None,
    "half": lambda s: s.update_variable(named(half_person, "personal_rent")),
    "flat": lambda s: s.update_variable(named(flat_family, "benunit_rent")),
    "neutral": lambda s: s.neutralize_variable("personal_rent"),
    "off": switch("benunit_rent"),
    "limited": lambda s: s.update_variable(type("personal_rent", (Variable,), {"defined_for": "is_SP_age"})),
}


@pytest.mark.parametrize("way", list(WAYS))
def test_alone(way):
    """Each home alone, beside its twin, and among all."""
    year, text, gap = 2026, [], 0.0
    homes = homes_for(77, "household", 9)
    # A home where the reform's amount equals the model's at -50%.
    homes.append(({"head": {"age": 35}}, [(["head"], {"would_claim_uc": True})], {"rent": 6_000, "tenure_type": "RENT_FROM_COUNCIL"}))
    for rate in (-0.5, 0.1):
        ref = reform_of(rate, year, WAYS[way])
        together = amounts(build(homes, year, reform=ref), year)
        for i, h in enumerate(homes):
            alone = amounts(build([h], year, reform=ref), year)
            for k in alone:
                d = abs(alone[k][0] - together[k][i])
                gap = max(gap, d)
                if d > 0.02:
                    text.append((rate, i, k, round(d, 2)))
            if i == 9:
                text.append((rate, "last UC", round(float(alone["universal_credit"][0]), 2), round(float(together["universal_credit"][9]), 2)))
    pytest.fail(f"ALONE {way} gap {gap:.4f} {text[:8]}", pytrace=False)


def tenant(rent=6_000):
    return ({"head": {"age": 35}}, [(["head"], {"would_claim_uc": True})], {"rent": rent, "tenure_type": "RENT_FROM_COUNCIL"})


def test_family_rent_built_on_personal_rent():
    """benunit_rent replaced by one that sums personal_rent, by formula and by adds."""

    class by_formula(Variable):
        value_type = float
        entity = BenUnit
        definition_period = periods.YEAR

        def formula(benunit, period):
            return benunit.sum(benunit.members("personal_rent", period))

    adds = type("benunit_rent", (Variable,), {"adds": ["personal_rent", "employment_income"]})
    text = []
    h = tenant()
    h[0]["head"]["employment_income"] = 1_000
    for label, alter in [
        ("formula", lambda s: s.update_variable(named(by_formula, "benunit_rent"))),
        ("adds", lambda s: s.update_variable(adds)),
    ]:
        for rate in (0, -0.2, 0.1):
            try:
                sim = build([h], 2026, reform=reform_of(rate, 2026, alter))
                text.append((label, rate, *[round(float(sim.calculate(k, 2026)[0]), 2) for k in ("personal_rent", "benunit_rent", "uc_eligible_rent", "housing_benefit_eligible_rent", "universal_credit")]))
            except Exception as e:
                text.append((label, rate, repr(e)[:90]))
    pytest.fail("BUILT " + "\n".join(map(str, text)), pytrace=False)


def test_the_twelve():
    """Householders whose payer's rent falls to nothing."""
    text = []
    for age in (42, 70):
        for region in ("WALES", "SCOTLAND", "NORTH_EAST"):
            for how in ("lodger", "boarder"):
                old = age == 70
                h = (
                    {
                        "head": {"age": age, "is_household_head": True, "employment_income": 12_400},
                        "payer": {"age": 29, "employment_income": 27_000, f"rent_paid_as_{how}": 5_400},
                    },
                    [
                        (["head"], {"would_claim_uc": not old, "would_claim_housing_benefit": old, "would_claim_pc": old, "would_claim_council_tax_reduction": True}),
                        (["payer"], {"would_claim_uc": True, "would_claim_housing_benefit": False, "would_claim_pc": False, "would_claim_council_tax_reduction": True}),
                    ],
                    {"region": region, "tenure_type": "OWNED_OUTRIGHT", "rent": 0, "council_tax": 1_640},
                )
                got = [
                    round(float(at_home(s, "council_tax_benefit", 2026)[0]), 2)
                    for s in (build([h], 2026), build([h], 2026, reform={RENT: {"2026": -1}}), build([h], 2026, times=0))
                ]
                text.append(f"{age}{region[:2]}{how[0]} {got}")
    pytest.fail("TWELVE " + "; ".join(text[:6]) + "\n" + "; ".join(text[6:]), pytrace=False)
