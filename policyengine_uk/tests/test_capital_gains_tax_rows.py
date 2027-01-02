"""capital_gains_tax works its bands out for one of the people without gains.

Most people have no gains, and the exemption passes cost far more than the rest
of the formula. The Gift Aid charge can read this tax in each comparison of
allowance choices, so the cost can count many times over. All households here
are made up.

Invariants:

1. Under current law a person's tax has the same bits whoever else is in the
   simulation, with people without gains around them or not. So it does under a
   reform with rates below nothing. An infinite relief rate gives the same
   people a tax that is not a number, though not always with the same bits.
2. Under current law a person without gains pays exactly nothing, not minus
   nothing. Rates below nothing give minus nothing, as the full formula does.
3. The passes see the people with gains and one person without. They see
   everybody where a rate is infinite, an income is not a number, or a reform
   sets the exemption or a rate person by person.
4. An income that is not a number still gives a tax that is not a number, with
   or without gains, so checks for broken values keep seeing it.
5. A reform can set the exempt amount or the relief rate person by person, also
   with several people without gains. A calculation on some of the households
   refuses such a rate instead of taking another person's. Whole numbers too
   large for numpy still work.
6. The shortcut gives the bits that working everybody out gives, also for a
   gain of minus nothing, gains in a masked array, and lifetime limits set
   person by person or in two dimensions.
7. Bands near the largest number that fits don't overflow.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.household_subset import household_subset

YEAR = 2025
GAIN_INPUTS = (
    "capital_gains_badr",
    "capital_gains_investors_relief",
    "capital_gains_residential_property",
    "capital_gains_carried_interest",
)


def made_up_people(count, seed):
    """Incomes across every band; gains on each schedule and beyond the total."""
    rng = np.random.default_rng(seed)
    gains = rng.lognormal(10, 1.8, count).round(2)
    people = {
        "employment_income": where_drawn(rng, 0.8, rng.lognormal(10.3, 1.1, count)),
        "capital_gains_before_response": gains,
        "gift_aid": where_drawn(rng, 0.4, rng.lognormal(6, 1.5, count)),
        "personal_pension_contributions": where_drawn(
            rng, 0.4, rng.lognormal(7, 1.2, count)
        ),
    }
    for name in GAIN_INPUTS:
        people[name] = where_drawn(rng, 0.4, gains * rng.uniform(0, 1.3, count))
    return people


def where_drawn(rng, share, values):
    return np.where(rng.random(len(values)) < share, values, 0).round(2)


def simulate(people, reform=None):
    """One adult per household, from arrays."""
    count = len(people["employment_income"])
    situation = {
        "people": {
            f"p{i}": {
                "age": {YEAR: 40},
                **{name: {YEAR: float(v[i])} for name, v in people.items()},
            }
            for i in range(count)
        },
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(count)},
        "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(count)},
    }
    return Simulation(situation=situation, reform=reform)


def tax(people, reform=None):
    simulation = simulate(people, reform)
    return np.asarray(simulation.calculate("capital_gains_tax", YEAR))


CGT = "gov.hmrc.cgt."


def with_people_without_gains(people, copies):
    """The same people, with ``copies`` of them who have no gains between each."""
    spread = {}
    for name, values in people.items():
        others = np.zeros_like(values) if "capital_gains" in name else values
        spread[name] = np.stack([values] + [others] * copies, axis=1).ravel()
    return spread


@pytest.mark.parametrize("seed", range(3))
def test_the_tax_has_the_same_bits_among_people_without_gains(seed):
    people = made_up_people(120, seed)
    alone = tax(people)
    among = tax(with_people_without_gains(people, 2)).reshape(-1, 3)

    assert (alone > 0).sum() > 60
    assert alone.dtype == among.dtype
    assert alone.tobytes() == among[:, 0].tobytes()
    assert among[:, 1:].tobytes() == np.zeros_like(among[:, 1:]).tobytes()


def test_nobody_with_gains_gives_nil_for_everyone():
    people = made_up_people(5, 0)
    for name in people:
        if "capital_gains" in name:
            people[name] = np.zeros(5)
    result = tax(people)
    assert result.tobytes() == np.zeros_like(result).tobytes()


def rows_worked_out(monkeypatch, simulation):
    """How many people the exemption passes see."""
    variable = simulation.tax_benefit_system.get_variable("capital_gains_tax")
    module = variable.get_formula(YEAR).__globals__
    take, sizes = module["_take"], set()

    def counted(amount, band_left):
        sizes.add(len(amount))
        return take(amount, band_left)

    monkeypatch.setitem(module, "_take", counted)
    simulation.calculate("capital_gains_tax", YEAR)
    (size,) = sizes
    return size


def test_the_exemption_passes_see_one_person_without_gains(monkeypatch):
    people = with_people_without_gains(made_up_people(4, 0), 9)
    assert rows_worked_out(monkeypatch, simulate(people)) == 5


@pytest.mark.parametrize(
    "path,value",
    [
        ("badr.rate", float("inf")),
        ("higher_rate", float("inf")),
        ("annual_exempt_amount", 10**20),
        ("annual_exempt_amount", [3_000.0] * 40),
    ],
    ids=("relief-rate", "band-rate", "huge-exemption", "for-each-person"),
)
def test_the_exemption_passes_see_everybody_in_unusual_cases(monkeypatch, path, value):
    people = with_people_without_gains(made_up_people(4, 0), 9)
    simulation = simulate(people, {CGT + path: {str(YEAR): value}})
    assert rows_worked_out(monkeypatch, simulation) == 40


def test_an_income_that_is_not_a_number_still_shows():
    people = made_up_people(4, 0)
    for name in people:
        if "capital_gains" in name:
            people[name][:2] = 0
    simulation = simulate(people)
    # The engine refuses such an input, so store it as a calculated value.
    income = np.asarray(simulation.calculate("net_income", YEAR)).copy()
    income[[0, 2]] = np.nan
    simulation.get_holder("net_income").put_in_cache(
        income, simulation.default_calculation_period or YEAR, "default"
    )
    result = np.asarray(simulation.calculate("capital_gains_tax", YEAR))
    assert np.isnan(result).tolist() == [True, False, True, False]
    assert result[[1, 3]].tobytes() == tax(people)[[1, 3]].tobytes()


BELOW_NOTHING = {
    CGT + path: {str(YEAR): -0.1}
    for path in (
        "basic_rate",
        "higher_rate",
        "additional_rate",
        "badr.rate",
        *(
            f"{schedule}.{rate}_rate"
            for schedule in ("carried_interest", "residential_property")
            for rate in ("basic", "higher", "additional")
        ),
    )
}


INFINITE_RELIEF_RATE = {CGT + "badr.rate": {str(YEAR): float("inf")}}


@pytest.mark.parametrize(
    "reform,without_gains",
    [(None, 0.0), (INFINITE_RELIEF_RATE, np.nan), (BELOW_NOTHING, -0.0)],
    ids=("current-law", "infinite-rate", "rates-below-nothing"),
)
def test_everyone_gets_the_tax_they_would_get_alone(reform, without_gains):
    people = {
        "employment_income": np.array([30_000.0, 60_000, 0, 20_000]),
        "capital_gains_before_response": np.array([0.0, 40_000, 0, 9_000]),
    }
    alone = [
        tax({name: values[[i]] for name, values in people.items()}, reform)
        for i in range(4)
    ]
    together = tax(people, reform)
    alone = np.concatenate(alone)
    # The bits of a value that is not a number depend on the processor and on
    # how many people it works out at once, so compare only where they are.
    broken = np.isnan(alone)
    np.testing.assert_array_equal(np.isnan(together), broken)
    assert together.dtype == alone.dtype
    assert together[~broken].tobytes() == alone[~broken].tobytes()
    # Alone, too, the formula could lose the sign or the broken value.
    np.testing.assert_array_equal(together[[0, 2]], [without_gains] * 2)
    if not np.isnan(without_gains):
        assert (np.signbit(together[[0, 2]]) == np.signbit(without_gains)).all()


def fixed_gains(gains, gain_input=None):
    """£60,000 of pay each, and gains that don't respond to the tax rates."""
    gains = np.array(gains, dtype=float)
    people = {
        "employment_income": np.full(len(gains), 60_000.0),
        "capital_gains_before_response": gains,
        "capital_gains_behavioural_response": np.zeros(len(gains)),
        "capital_gains_badr_behavioural_response": np.zeros(len(gains)),
    }
    if gain_input:
        people[gain_input] = gains
    return people


@pytest.mark.parametrize(
    "path,values,gain_input,expected",
    [
        # Gains bear 24% above the basic rate band: £7,000 and £5,000 after
        # the exemption.
        (
            "annual_exempt_amount",
            [0.0, 9_000, 3_000, 5_000],
            None,
            [0, 0, 1_680, 1_200],
        ),
        # £7,000 of relief gains after the exemption, at 10% and 20%.
        (
            "badr.rate",
            [0.0, 0.3, 0.1, 0.2],
            "capital_gains_badr",
            [0, 0, 700, 1_400],
        ),
    ],
)
def test_a_reform_can_set_a_value_for_each_person(path, values, gain_input, expected):
    people = fixed_gains([0, 0, 10_000, 10_000], gain_input)
    result = tax(people, {CGT + path: {str(YEAR): values}})
    assert result == pytest.approx(expected)


class EqualsFloat(type):
    """The type of a class that claims to equal float."""

    def __eq__(cls, other):
        return other is float or cls is other

    __hash__ = type.__hash__


@pytest.mark.parametrize("kind", [type, EqualsFloat])
def test_a_number_that_holds_a_rate_for_each_person_reaches_everybody(kind):
    class RateForEachPerson(float, metaclass=kind):
        __array_priority__ = 1000

        def __rmul__(self, amounts):
            # Fits any number of people, so a wrong row gives a wrong amount.
            return amounts * np.array([0.1, 0.2, 0.3, 0.4])[: len(amounts)]

    # Relief gains after the £3,000 exemption: £7,000 at 20%, £12,000 at 40%.
    people = fixed_gains([0, 10_000, 0, 15_000], "capital_gains_badr")
    reform = {CGT + "badr.rate": {str(YEAR): RateForEachPerson(0.14)}}
    assert tax(people, reform) == pytest.approx([0, 1_400, 0, 4_800])


def test_some_of_the_households_never_get_another_persons_rate():
    people = fixed_gains([0, 10_000], "capital_gains_badr")
    simulation = simulate(people, {CGT + "badr.rate": {str(YEAR): [0.1, 0.2]}})
    with household_subset(simulation, "second", np.array([False, True])) as homes:
        assert homes.simulation.populations["person"].count == 1
        with pytest.raises(ValueError, match="length is 2 while there are 1"):
            homes.simulation.calculate("capital_gains_tax", YEAR)


def test_whole_numbers_too_large_for_numpy_still_work():
    people = fixed_gains([0, 10_000, 10_000])
    assert (
        tax(people, {CGT + "annual_exempt_amount": {str(YEAR): 10**20}}).tolist()
        == [0] * 3
    )
    # £7,000 of relief gains after the exemption at 14%, both under their limit.
    people = fixed_gains([0, 10_000, 10_000], "capital_gains_badr")
    limits = {CGT + "badr.lifetime_limit": {str(YEAR): [0, 10_000, 10**20]}}
    assert tax(people, limits) == pytest.approx([0, 980, 980])


def test_bands_near_the_largest_number_do_not_overflow():
    thresholds = [3.0 * 2**103, float(np.finfo(np.float32).max), 2.0**128]
    people = fixed_gains([0, 0])
    people["employment_income"][:] = 0
    reform = {
        f"gov.hmrc.income_tax.rates.uk[{i}].threshold": {str(YEAR): threshold}
        for i, threshold in enumerate(thresholds, start=1)
    }
    simulation = simulate(people, reform)
    simulation.calculate("net_income", YEAR)
    with np.errstate(over="raise"):
        assert simulation.calculate("capital_gains_tax", YEAR).tolist() == [0, 0]


MINUS_NOTHING = np.array([0.0, -0.0, 10_000.0, 0.0], dtype=np.float32)
MASKED = np.ma.array([0.0, 10_000.0, 0.0, 15_000.0], mask=[False, True, False, False])
LIMIT = CGT + "badr.lifetime_limit"


@pytest.mark.parametrize(
    "gains,reform",
    [
        (MINUS_NOTHING, BELOW_NOTHING),
        (MASKED, {}),
        (None, {LIMIT: {str(YEAR): [1_000.0, 2_000.0, 5_000.0, 10_000.0]}}),
        (None, {LIMIT: {str(YEAR): [[0.0], [5_000.0], [10_000.0], [15_000.0]]}}),
    ],
    ids=(
        "minus-nothing",
        "masked",
        "limit-for-each-person",
        "limits-in-two-dimensions",
    ),
)
def test_the_shortcut_gives_what_working_everybody_out_gives(
    monkeypatch, gains, reform
):
    def result(usual_size):
        simulation = simulate(
            fixed_gains([0, 10_000, 0, 15_000], "capital_gains_badr"), reform
        )
        if gains is not None:
            simulation.set_input("capital_gains", YEAR, gains.copy())
            simulation.set_input("net_income", YEAR, np.zeros(4))
        variable = simulation.tax_benefit_system.get_variable("capital_gains_tax")
        module = variable.get_formula(YEAR).__globals__
        if usual_size is not None:
            monkeypatch.setitem(module, "_USUAL_SIZE", usual_size)
        tax = simulation.calculate("capital_gains_tax", YEAR)
        monkeypatch.undo()
        return np.ma.getmaskarray(tax), np.ma.getdata(tax)

    # No number is under a usual size of nothing, so everybody is worked out.
    for values, expected in zip(result(None), result(0)):
        assert values.shape == expected.shape
        assert values.tobytes() == expected.tobytes()


def test_the_exemption_comes_off_the_highest_rate_first():
    # £5,000 of relief gains at 50% and £5,000 of others at 24%. The £3,000
    # exemption comes off the relief gains: £2,000 × 50% + £5,000 × 24%.
    people = fixed_gains([0, 10_000])
    people["capital_gains_badr"] = np.array([0.0, 5_000.0])
    reform = {CGT + "badr.rate": {str(YEAR): 0.5}}
    assert tax(people, reform) == pytest.approx([0, 2_200])
