import numpy as np, pytest, warnings
from policyengine_uk import Microsimulation
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.model_api import add, where, Variable, Person, YEAR
from policyengine_core.reforms import Reform
from policyengine_uk.tests.test_state_pension_components import year_dataset
from policyengine_uk.utils.state_pension import state_pension_cap_components, state_pension_split_applies
from policyengine_uk.tests.test_state_pension_legal_split import abolish
from policyengine_uk.tests.test_state_pension_computed_export import NeutralizedAdditional
pytestmark = [pytest.mark.usefixtures("cloned_uk_tax_benefit_system"), pytest.mark.filterwarnings("ignore")]

def old(person, period, age_addition_overlaps):
    state_pension = person("state_pension", period)
    additional = person("additional_state_pension", period)
    age_addition = person("state_pension_age_addition", period)
    components = add(person, period, ["basic_state_pension", "new_state_pension", "additional_state_pension", "state_pension_age_addition", "category_d_state_pension"])
    pension_type = person("state_pension_type", period)
    old_system = (pension_type == pension_type.possible_values.BASIC) | person("state_pension_use_assessed_category_d", period)
    assessed = person("state_pension_use_assessed_category_d", period)
    uses_split = np.zeros_like(assessed)
    if not np.all(assessed):
        uses_split = state_pension_split_applies(person, period, applies=~assessed)
    if uses_split.any():
        parameters = person.simulation.tax_benefit_system.parameters
        cb, cn, ca = state_pension_cap_components(person, period, parameters)
        additional = where(uses_split, ca, additional)
        components = where(uses_split, cb + cn + ca + age_addition, components)
    no = old_system * additional
    if not age_addition_overlaps:
        no = no + age_addition
    share = np.divide(no, components, out=np.zeros_like(components, dtype=float), where=components > 0)
    return state_pension * (1 - share)

class old_ca(Variable):
    label = "old"; value_type = float; entity = Person; definition_period = YEAR
    def formula(person, period, parameters): return old(person, period, False)
class old_csp(Variable):
    label = "old"; value_type = float; entity = Person; definition_period = YEAR
    def formula(person, period, parameters): return old(person, period, True)
class Add(Reform):
    def apply(self):
        self.add_variables(old_ca, old_csp)

REFORMS = [None, {"gov.contrib.abolish_state_pension": True}, {"gov.contrib.cec.state_pension_increase": 0.1},
    {"gov.dwp.state_pension.basic_state_pension.amount": {"2024-01-01.2100-12-31": 200}}, NeutralizedAdditional, abolish("additional_state_pension", year=2024)]

@pytest.mark.parametrize("reform", range(len(REFORMS)))
@pytest.mark.parametrize("year0", [2024, 2026])
def test_same(reform, year0):
    rng = np.random.default_rng(7 + reform)
    seen = 0
    for draw in range(6):
        n = 12
        people = [dict(age=int(rng.integers(60, 95)), male=bool(rng.integers(2)), months=3, weekly=float(rng.choice([0, .01, 100, 160, 169.5, 200, 221.2, 300]))) for _ in range(n)]
        share = rng.choice([0, .25, .5, 1], n)
        kind = rng.choice(["BASIC", "NEW"], n)
        full = np.where(kind == "BASIC", 169.5, 221.2) if year0 == 2024 else np.where(kind == "BASIC", 184.9, 241.3)
        w = np.array([p["weekly"] for p in people])
        share = np.minimum(share, w / full)
        inputs = dict(state_pension_flat_share=share, state_pension_addon_weekly_base=w - share * full, state_pension_split_type=list(kind))
        if draw == 1: inputs["basic_state_pension"] = rng.choice([0, 1000.], n)
        if draw == 2: inputs = {}
        if draw == 3 and year0 == 2026: inputs["state_pension_use_assessed_category_d"] = rng.integers(0, 2, n).astype(bool)
        if draw == 4 and year0 == 2026: inputs["state_pension_use_assessed_category_d"] = np.ones(n, bool)
        sim = Microsimulation(dataset=UKMultiYearDataset(datasets=[year_dataset(people, year0, person_inputs=inputs)]), reform=REFORMS[reform])
        sim.apply_reform(Add)
        for year in (year0, year0 + 1, year0 + 3):
            for name, flag in (("overlapping_state_pension", "old_ca"), ("carer_support_payment_overlapping_state_pension", "old_csp")):
                new = np.asarray(sim.calculate(name, year))
                np.testing.assert_array_equal(new, np.asarray(sim.calculate(flag, year)))
            seen += int(np.asarray(sim.calculate("state_pension_uses_split", year)).sum())
    print("rows with a split in use", seen)
    assert reform >= 4 or seen > 0
