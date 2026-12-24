"""Pension-age severe disability premium and the Guarantee Credit boundary.

These properties compare the pension-age Housing Benefit and Council Tax
Reduction applicable amounts with the Pension Credit minimum guarantee,
and exercise the income step where Guarantee Credit ends.

The structural and boundary properties draw single people and couples aged
at least 72 without children, carers or other household residents, who rent
from the council in England in 2026. A couple's members supply
is_claimant_or_partner, since the age presumption would read a partner 20 or
more years younger (72 and 95 are drawn) as the claimant's child. The
schedule property also draws younger claimants, and reads the model's own
claimant and partner:

1. Structural: where Housing Benefit is available, its applicable amount is
   at least the Pension Credit minimum guarantee, and so is the Council Tax
   Reduction applicable amount. In law the pension-age personal allowances
   (HB(SPC) Regs 2006 Sch 3 para 1; CTR (Prescribed Requirements) (England)
   Regs 2012 Sch 2 para 1) are at least the standard minimum guarantee (SPC
   Regs 2002 reg 6(1)). The severe disability premium (Sch 3 paras 6 and
   12(1)) equals the severe disability addition (SPC Regs Sch I para 1 and
   reg 6(5)) for these households. Their residence conditions differ: an
   18-year-old qualifying young person of another family can leave the
   Pension Credit addition payable while barring the HB premium. The
   property excludes other residents rather than asserting equivalence for
   them. Where only one partner qualifies and the other is blind, the model
   assumes the qualifying partner makes the HB claim, as reg 63(1) allows.
2. Boundary: on the private-pension step where Guarantee Credit ends,
   household net income, excluding the TV licence fee and Cold Weather
   Payment, does not fall. The free TV licence for over-75s on Pension Credit
   and Cold Weather Payment, which any Pension Credit award qualifies for
   (SI 1988/1724 reg 1A(2)(a)), are genuine statutory cliffs, so they are
   excluded.
3. Schedule: over State Pension age the premium is a whole number (0, 1 or
   2) of weekly severe disability rates, equals severe_disability_premium
   and, for these households in 2026, the separately calculated Pension
   Credit severe disability addition, and is the only premium besides the
   carer premium;
   below State Pension age it is zero and benefits_premiums is the sum of the
   four legacy premiums, so working-age applicable amounts are unchanged.

Carers and other household residents have separate attribution and residence
cases in the YAML tests. The income property checks the Guarantee Credit
boundary rather than asserting monotonicity at every possible income step.
"""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

YEAR = 2026
PENSIONS = np.arange(0, 20_001, 500)
PROPERTY_SETTINGS = settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
DISABILITY = st.sampled_from(
    [
        {},
        {"aa_category": "LOWER"},
        {"aa_category": "HIGHER"},
        {"dla_sc_category": "LOWER"},
        {"dla_sc_category": "MIDDLE"},
        {"dla_sc_category": "HIGHER"},
        {"pip_dl_category": "STANDARD"},
        {"pip_dl_category": "ENHANCED"},
    ]
)


def money(high):
    return st.floats(0, high, allow_nan=False, allow_infinity=False)


@st.composite
def adult(draw, minimum_age=67):
    return dict(
        age=draw(st.integers(minimum_age, 95)),
        disability=draw(DISABILITY),
        blind=draw(st.booleans()),
        state_pension=draw(money(15_000)),
    )


@st.composite
def standalone_family(draw):
    """Only a claimant and optional partner, in the older allowance cohort.

    No other residents, children or carers are added by situation(). This
    keeps the HB and Pension Credit residence conditions aligned, including
    the absence of young people belonging to another benefit unit.
    """
    return dict(
        adults=[draw(adult(minimum_age=72)) for _ in range(draw(st.integers(1, 2)))],
        rent=draw(money(12_000)),
        council_tax=draw(money(3_000)),
        savings=draw(st.one_of(st.just(0.0), money(15_000))),
    )


def situation(families):
    """Each family once per private pension on the PENSIONS grid."""
    people, benunits, households = {}, {}, {}
    for i, fam in enumerate(families):
        for k, pension in enumerate(PENSIONS):
            names = []
            for j, a in enumerate(fam["adults"]):
                name = f"p{i}_{k}_{j}"
                person = {
                    "age": {YEAR: a["age"]},
                    "is_claimant_or_partner": {YEAR: True},
                    "state_pension": {YEAR: a["state_pension"]},
                    # All private pension goes to the first adult.
                    "private_pension_income": {YEAR: float(pension) * (j == 0)},
                    "is_blind": {YEAR: a["blind"]},
                }
                for variable, value in a["disability"].items():
                    person[variable] = {YEAR: value}
                people[name] = person
                names.append(name)
            benunits[f"b{i}_{k}"] = {"members": names}
            households[f"h{i}_{k}"] = {
                "members": names,
                "country": {YEAR: "ENGLAND"},
                "region": {YEAR: "NORTH_WEST"},
                "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                "rent": {YEAR: fam["rent"]},
                "council_tax": {YEAR: fam["council_tax"]},
                "savings": {YEAR: fam["savings"]},
            }
    return {"people": people, "benunits": benunits, "households": households}


def grid(families):
    simulation = Simulation(situation=situation(families))
    shape = (len(families), len(PENSIONS))
    return {
        variable: np.asarray(simulation.calculate(variable, YEAR)).reshape(shape)
        for variable in [
            "household_net_income",
            "tv_licence",
            "cold_weather_payment",
            "minimum_guarantee",
            "guarantee_credit",
            "housing_benefit_eligible",
            "housing_benefit_applicable_amount",
            "council_tax_reduction_applicable_amount",
            "housing_benefit",
            "council_tax_benefit",
        ]
    }


@PROPERTY_SETTINGS
@given(st.lists(standalone_family(), min_size=1, max_size=4))
def test_pension_age_applicable_amounts_cover_the_minimum_guarantee(families):
    """Compare only older-cohort households with no other residents or carers.

    HB and Pension Credit do not have identical residence conditions: a
    qualifying young person of another family may bar only HB's premium.
    Those households are excluded by the generator. Couples can nominate
    the qualifying partner as claimant where the other partner is blind.
    """
    g = grid(families)
    for i, fam in enumerate(families):
        eligible = g["housing_benefit_eligible"][i].astype(bool)
        minimum_guarantee = g["minimum_guarantee"][i]
        hb = g["housing_benefit_applicable_amount"][i]
        ctr = g["council_tax_reduction_applicable_amount"][i]
        assert np.all(hb[eligible] >= minimum_guarantee[eligible] - 0.01), fam
        assert np.all(ctr >= minimum_guarantee - 0.01), fam


@PROPERTY_SETTINGS
@given(st.lists(standalone_family(), min_size=1, max_size=4))
def test_net_income_does_not_fall_where_guarantee_credit_ends(families):
    g = grid(families)
    net = g["household_net_income"] + g["tv_licence"] - g["cold_weather_payment"]
    step = np.diff(net, axis=1)
    gc = g["guarantee_credit"]
    ends = (gc[:, :-1] > 0) & (gc[:, 1:] <= 0)
    for i, fam in enumerate(families):
        for k in np.flatnonzero(ends[i]):
            assert step[i, k] >= -0.01, (
                fam,
                f"private pension {PENSIONS[k]} -> {PENSIONS[k + 1]}",
                f"net income change {step[i, k]:.2f}",
                f"HB {g['housing_benefit'][i, k]:.2f} -> "
                f"{g['housing_benefit'][i, k + 1]:.2f}",
                f"CTR {g['council_tax_benefit'][i, k]:.2f} -> "
                f"{g['council_tax_benefit'][i, k + 1]:.2f}",
            )


@PROPERTY_SETTINGS
@given(
    st.lists(adult(), min_size=1, max_size=2),
    st.integers(18, 95),
)
def test_premiums_follow_the_pension_age_and_working_age_schedules(adults, age):
    people = {}
    for j, a in enumerate(adults):
        person = {
            "age": {YEAR: age if j == 0 else a["age"]},
            "is_blind": {YEAR: a["blind"]},
        }
        for variable, value in a["disability"].items():
            person[variable] = {YEAR: value}
        people[f"p{j}"] = person
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"b": {"members": list(people)}},
            "households": {"h": {"members": list(people)}},
        }
    )

    def get(variable):
        return float(simulation.calculate(variable, YEAR)[0])

    # The premium needs a claimant or partner over the State Pension Credit
    # qualifying age; HB's own regime switch then chooses the schedule.
    over_qualifying_age = bool(
        (
            simulation.calculate("is_claimant_or_partner", YEAR)
            & simulation.calculate(
                "has_attained_state_pension_credit_qualifying_age", YEAR
            )
        ).any()
    )
    pension_regulations = bool(
        simulation.calculate("housing_benefit_pension_age_regulations_apply", YEAR)[0]
    )
    premium = get("pension_age_severe_disability_premium")
    if over_qualifying_age:
        weekly_rate = float(
            simulation.tax_benefit_system.parameters(
                YEAR
            ).gov.dwp.disability_premia.severe_single
        )
        rates = premium / (weekly_rate * 52)
        assert min(abs(rates - k) for k in (0, 1, 2)) < 1e-6, rates
        assert abs(premium - get("severe_disability_premium")) < 0.005
        # A cross-check, not the definition: with no other residents the
        # Pension Credit addition has the same conditions and, in 2026, the
        # same amounts, but its own parameter and residence test.
        assert (
            abs(premium - get("severe_disability_minimum_guarantee_addition")) < 0.005
        )
    else:
        assert premium == 0
    # Reg 5 needs the qualifying age, so the pension-age schedule implies it.
    assert over_qualifying_age or not pension_regulations
    if pension_regulations:
        expected = premium + get("carer_premium")
    else:
        expected = sum(
            get(variable)
            for variable in [
                "disability_premium",
                "enhanced_disability_premium",
                "severe_disability_premium",
                "carer_premium",
            ]
        )
    assert abs(get("benefits_premiums") - expected) < 0.005
