"""Gate for the W6 visitor_farm family: the Scottish and Welsh visitor levies,
and the farm, meat and fish levies (AHDB, Quality Meat Scotland, Hybu Cig
Cymru, the Livestock and Meat Commission and Seafish).

Where the law fixes the rate (the Welsh visitor levy, LMC, Seafish) the levy
is a firm-supplied quantity times a parameter. Where a council or levy board
sets the rate (Scottish councils, AHDB, QMS, HCC) the firm supplies the rate;
for AHDB, QMS and HCC it is capped at the maximum in the law. Every input
defaults to 0, so with the inputs unset each levy is 0, even under a reform to
its parameters. A reform to one parameter moves only its own levy. The levies
reach the firm totals through the fee table's `variable` rows, which the lead
adds, so this file does not test the totals.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ALWAYS = "2000-01-01.2040-12-31"
YEARS = (2026, 2027)


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def one_firm(year, reform=None, **inputs):
    firm = {name: {year: value} for name, value in inputs.items()}
    return Simulation(situation={"firms": {"firm": firm}}, reform=reform)


def parameter(path, instant):
    node = Simulation(situation={"firms": {"firm": {}}}).tax_benefit_system.parameters
    for part in path.split("."):
        node = getattr(node, part)
    return node(instant)


# Visitor levy, Scotland


def test_scotland_edinburgh_hand_case():
    # £200,000 of accommodation charges on first-5-night stays at Edinburgh's
    # 5% = £10,000.
    simulation = one_firm(
        2027,
        firm_visitor_levy_rate=0.05,
        firm_visitor_levy_scotland_accommodation_charges=200_000,
    )
    assert values(simulation, "firm_visitor_levy_scotland", 2027) == pytest.approx(
        [10_000]
    )


def test_scotland_permitted_deduction():
    # West Dunbartonshire: 5%, provider keeps 1.5% of the levy.
    # £100,000 x 5% = £5,000; less 1.5% = £4,925.
    simulation = one_firm(
        2027,
        firm_visitor_levy_rate=0.05,
        firm_visitor_levy_scotland_accommodation_charges=100_000,
        firm_visitor_levy_scotland_deduction_rate=0.015,
    )
    assert values(simulation, "firm_visitor_levy_scotland", 2027) == pytest.approx(
        [4_925]
    )


def test_scotland_inputs_are_floored_and_clipped():
    simulation = one_firm(
        2027,
        firm_visitor_levy_rate=0.05,
        firm_visitor_levy_scotland_accommodation_charges=-1_000,
    )
    assert values(simulation, "firm_visitor_levy_scotland", 2027) == [0]
    simulation = one_firm(
        2027,
        firm_visitor_levy_rate=0.05,
        firm_visitor_levy_scotland_accommodation_charges=1_000,
        firm_visitor_levy_scotland_deduction_rate=2,
    )
    assert values(simulation, "firm_visitor_levy_scotland", 2027) == [0]


def test_edinburgh_reference_parameters():
    # Dated 24 July 2026 and read at 30 April, as every firm parameter is:
    # model year 2026 reads 0, 2027 reads 5%. Reference only.
    path = "gov.scottish_government.visitor_levy.edinburgh"
    assert parameter(f"{path}.rate", "2026-04-30") == 0
    assert parameter(f"{path}.rate", "2027-04-30") == 0.05
    assert parameter(f"{path}.max_nights", "2027-04-30") == 5


# Visitor levy, Wales


def test_wales_cardiff_hand_case():
    # 10,000 person-nights at £1.30 + 2,000 at £0.75 = £13,000 + £1,500.
    simulation = one_firm(
        2027,
        firm_visitor_levy_wales_applies=True,
        firm_visitor_levy_wales_higher_rate_nights=10_000,
        firm_visitor_levy_wales_lower_rate_nights=2_000,
    )
    assert values(simulation, "firm_visitor_levy_wales", 2027) == pytest.approx(
        [14_500]
    )


def test_wales_needs_the_council_flag():
    simulation = one_firm(
        2027,
        firm_visitor_levy_wales_higher_rate_nights=10_000,
        firm_visitor_levy_wales_lower_rate_nights=2_000,
    )
    assert values(simulation, "firm_visitor_levy_wales", 2027) == [0]


def test_wales_rates_match_the_act():
    path = "gov.welsh_government.visitor_levy"
    # s32(1), in force 19 September 2025; nothing before.
    assert parameter(f"{path}.higher_rate", "2025-04-30") == 0
    for year in YEARS:
        assert parameter(f"{path}.higher_rate", f"{year}-04-30") == 1.30
        assert parameter(f"{path}.lower_rate", f"{year}-04-30") == 0.75


# Farm, meat and fish levies

AHDB = "gov.defra.ahdb.maximum_rate"
QMS = "gov.scottish_government.quality_meat_scotland.maximum_rate"
HCC = "gov.welsh_government.red_meat_levy.maximum_rate"


def _head(prefix, maxima):
    return {
        f"{animal}_{role}": (
            f"firm_{prefix}_{animal}_{role}_head",
            f"firm_{prefix}_{animal}_{role}_rate",
            value,
        )
        for (animal, role), value in maxima.items()
    }


# Levies where the levy board sets the rate: the firm supplies it and the
# law's maximum caps it. variable: (maximum node, {component: (quantity,
# rate input, legal maximum)}).
CAPPED = {
    # SI 2008/576 Sch 3 para 3(8).
    "firm_ahdb_beef_and_lamb_levy": (
        f"{AHDB}.beef_and_lamb",
        _head(
            "ahdb",
            {
                ("cattle", "producer"): 5.25,
                ("cattle", "slaughterer"): 1.75,
                ("calves", "producer"): 0.50,
                ("calves", "slaughterer"): 0.50,
                ("sheep", "producer"): 0.75,
                ("sheep", "slaughterer"): 0.25,
            },
        ),
    ),
    "firm_ahdb_pork_levy": (
        f"{AHDB}.pork",
        _head("ahdb", {("pigs", "producer"): 1.075, ("pigs", "slaughterer"): 0.275}),
    ),
    # Sch 3 para 11, pence per tonne stored in pounds.
    "firm_ahdb_cereals_and_oilseeds_levy": (
        f"{AHDB}.cereals_and_oilseeds",
        {
            key: (f"firm_ahdb_{key}_tonnes", f"firm_ahdb_{key}_rate", value)
            for key, value in {
                "cereal_grower": 0.60,
                "cereal_buyer": 0.05,
                "cereal_processor_feed": 0.06,
                "cereal_processor_other": 0.12,
                "oilseed_grower": 0.98,
            }.items()
        },
    ),
    # Sch 3 para 21(3): 0.08p per litre.
    "firm_ahdb_milk_levy": (
        f"{AHDB}.milk",
        {"milk": ("firm_ahdb_milk_litres", "firm_ahdb_milk_rate", 0.0008)},
    ),
    # SSI 2008/77 Sch 3 paras 7 and 8.
    "firm_qms_levy": (
        QMS,
        _head(
            "qms",
            {
                ("cattle", "producer"): 9.00,
                ("cattle", "slaughterer"): 3.00,
                ("calves", "producer"): 0.50,
                ("calves", "slaughterer"): 0.50,
                ("sheep", "producer"): 1.50,
                ("sheep", "slaughterer"): 0.50,
                ("pigs", "producer"): 2.40,
                ("pigs", "slaughterer"): 0.60,
            },
        ),
    ),
    # Red Meat Industry (Wales) Measure 2010 Sch 2 paras 5 and 6.
    "firm_hcc_levy": (
        HCC,
        _head(
            "hcc",
            {
                ("cattle", "producer"): 6.91,
                ("cattle", "slaughterer"): 2.12,
                ("calves", "producer"): 0.50,
                ("calves", "slaughterer"): 0.50,
                ("sheep", "producer"): 1.00,
                ("sheep", "slaughterer"): 0.32,
                ("pigs", "producer"): 1.67,
                ("pigs", "slaughterer"): 0.40,
            },
        ),
    ),
}

# Levies whose rates are fixed in law. variable: (rate node, {category:
# (quantity, rate)}).
FIXED = {
    # SR 2003/104 reg 2(3), (4).
    "firm_lmc_levy": (
        "gov.daera.livestock_and_meat_commission.levy_rate",
        {
            "owner_bovine": ("firm_lmc_bovine_owner_head", 1.00),
            "owner_sheep": ("firm_lmc_sheep_owner_head", 0.20),
            "premises_bovine": ("firm_lmc_bovine_premises_head", 1.00),
            "premises_sheep": ("firm_lmc_sheep_premises_head", 0.10),
        },
    ),
    # SI 1999/837, pence per kg stored in pounds.
    "firm_seafish_levy": (
        "gov.seafish.levy_rate",
        {
            "sea_fish": ("firm_seafish_sea_fish_kg", 0.009030),
            "cockles_mussels": ("firm_seafish_cockles_mussels_kg", 0.002580),
            "whelks": ("firm_seafish_whelks_kg", 0.004515),
            "pelagic_fish": ("firm_seafish_pelagic_fish_kg", 0.002580),
            "sea_fish_for_fishmeal": (
                "firm_seafish_sea_fish_for_fishmeal_kg",
                0.000350,
            ),
            "sea_fishmeal": ("firm_seafish_sea_fishmeal_kg", 0.001750),
        },
    ),
    # Visitor Accommodation (Register and Levy) Etc. (Wales) Act 2025 s32.
    "firm_visitor_levy_wales": (
        "gov.welsh_government.visitor_levy",
        {
            "higher_rate": ("firm_visitor_levy_wales_higher_rate_nights", 1.30),
            "lower_rate": ("firm_visitor_levy_wales_lower_rate_nights", 0.75),
        },
    ),
}

ALL_LEVIES = sorted(list(CAPPED) + list(FIXED) + ["firm_visitor_levy_scotland"])
QUANTITY = 1_000
ABOVE_ANY_MAXIMUM = 100.0


def all_inputs(years=YEARS, rate=ABOVE_ANY_MAXIMUM):
    """Every quantity at QUANTITY; every firm-supplied rate at `rate`."""
    inputs = {"firm_visitor_levy_wales_applies": {y: True for y in years}}
    for _, components in CAPPED.values():
        for quantity, rate_input, _ in components.values():
            inputs[quantity] = {y: QUANTITY for y in years}
            inputs[rate_input] = {y: rate for y in years}
    for _, categories in FIXED.values():
        for quantity, _ in categories.values():
            inputs[quantity] = {y: QUANTITY for y in years}
    inputs["firm_visitor_levy_rate"] = {y: 0.05 for y in years}
    inputs["firm_visitor_levy_scotland_accommodation_charges"] = {
        y: QUANTITY for y in years
    }
    return inputs


def expected_at_maximum(variable):
    if variable in CAPPED:
        return sum(QUANTITY * m for _, _, m in CAPPED[variable][1].values())
    if variable in FIXED:
        return sum(QUANTITY * r for _, r in FIXED[variable][1].values())
    return QUANTITY * 0.05


@pytest.fixture(scope="module")
def baseline():
    return Simulation(
        situation={
            "firms": {
                "liable": all_inputs(),
                "unset": {"firm_turnover": {year: 2_000_000 for year in YEARS}},
            }
        }
    )


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("variable", ALL_LEVIES)
def test_levy_at_the_law(baseline, variable, year):
    # Firm-supplied rates above every maximum are capped at the maximum.
    assert values(baseline, variable, year) == pytest.approx(
        [expected_at_maximum(variable), 0], rel=1e-6
    )


def test_qms_2026_27_hand_case():
    # QMS published rates for 2026-27: cattle £4.82 producer, £1.50
    # slaughterer. A farm with 1,000 cattle slaughtered: £4,820. An abattoir
    # slaughtering 1,000 cattle: £1,500 (it passes on the producer levy).
    farm = one_firm(
        2026, firm_qms_cattle_producer_head=1_000, firm_qms_cattle_producer_rate=4.82
    )
    assert values(farm, "firm_qms_levy", 2026) == pytest.approx([4_820])
    abattoir = one_firm(
        2026,
        firm_qms_cattle_slaughterer_head=1_000,
        firm_qms_cattle_slaughterer_rate=1.50,
    )
    assert values(abattoir, "firm_qms_levy", 2026) == pytest.approx([1_500])


def test_hcc_2026_27_hand_case():
    # HCC from 1 April 2026: sheep £0.77 producer; 500 lambs = £385.
    simulation = one_firm(
        2026, firm_hcc_sheep_producer_head=500, firm_hcc_sheep_producer_rate=0.77
    )
    assert values(simulation, "firm_hcc_levy", 2026) == pytest.approx([385])


def test_ahdb_hand_cases():
    # 10,000 tonnes of wheat sold by a grower at 58p = £5,800.
    grower = one_firm(
        2026, firm_ahdb_cereal_grower_tonnes=10_000, firm_ahdb_cereal_grower_rate=0.58
    )
    assert values(grower, "firm_ahdb_cereals_and_oilseeds_levy", 2026) == (
        pytest.approx([5_800])
    )
    # 1m litres of milk at 0.08p = £800.
    dairy = one_firm(2026, firm_ahdb_milk_litres=1_000_000, firm_ahdb_milk_rate=0.0008)
    assert values(dairy, "firm_ahdb_milk_levy", 2026) == pytest.approx([800])
    # A cattle producer rate of £6 is capped at the £5.25 maximum.
    capped = one_firm(
        2026, firm_ahdb_cattle_producer_head=100, firm_ahdb_cattle_producer_rate=6
    )
    assert values(capped, "firm_ahdb_beef_and_lamb_levy", 2026) == pytest.approx([525])


def test_fixed_rate_hand_cases():
    # Seafish: 1,000 tonnes of whole white fish at 0.903p/kg = £9,030, plus
    # 100 tonnes of mackerel at 0.258p/kg = £258.
    simulation = one_firm(
        2026,
        firm_seafish_sea_fish_kg=1_000_000,
        firm_seafish_pelagic_fish_kg=100_000,
    )
    assert values(simulation, "firm_seafish_levy", 2026) == pytest.approx([9_288])
    # LMC: 200 cattle as owner at £1 and 1,000 sheep slaughtered at 10p.
    simulation = one_firm(
        2026, firm_lmc_bovine_owner_head=200, firm_lmc_sheep_premises_head=1_000
    )
    assert values(simulation, "firm_lmc_levy", 2026) == pytest.approx([300])


def test_negative_inputs_pay_nothing():
    simulation = one_firm(
        2026,
        firm_qms_cattle_producer_head=-100,
        firm_qms_cattle_producer_rate=4.82,
        firm_seafish_sea_fish_kg=-1_000,
    )
    assert values(simulation, "firm_qms_levy", 2026) == [0]
    assert values(simulation, "firm_seafish_levy", 2026) == [0]


@pytest.mark.parametrize("year", YEARS)
def test_parameters_match_the_law(year):
    instant = f"{year}-04-30"
    for node, components in CAPPED.values():
        for key, (_, _, maximum) in components.items():
            assert parameter(f"{node}.{key}", instant) == pytest.approx(maximum), key
    for node, categories in FIXED.values():
        for key, (_, rate) in categories.items():
            assert parameter(f"{node}.{key}", instant) == pytest.approx(rate), key


def test_rates_carry_forward():
    # No end date in any of the instruments: the last value carries forward.
    for node, categories in FIXED.values():
        for key in categories:
            assert parameter(f"{node}.{key}", "2035-04-30") == parameter(
                f"{node}.{key}", "2027-04-30"
            )
    for node, components in CAPPED.values():
        for key in components:
            assert parameter(f"{node}.{key}", "2035-04-30") == parameter(
                f"{node}.{key}", "2027-04-30"
            )


# Zero with the inputs unset


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("variable", ALL_LEVIES)
def test_zero_with_inputs_unset(baseline, variable, year):
    assert values(baseline, variable, year)[1] == 0


def every_parameter():
    for node, components in CAPPED.values():
        for key in components:
            yield f"{node}.{key}"
    for node, categories in FIXED.values():
        for key in categories:
            yield f"{node}.{key}"


def test_zero_with_inputs_unset_under_reform():
    reform = {path: {ALWAYS: 1_000} for path in every_parameter()}
    simulation = Simulation(
        situation={"firms": {"firm": {"firm_turnover": {2026: 1}}}}, reform=reform
    )
    for variable in ALL_LEVIES:
        for year in YEARS:
            assert values(simulation, variable, year).tolist() == [0], variable


# A reform to each parameter moves only its own variable

OWNER = {}
for _variable, (_node, _components) in CAPPED.items():
    for _key, (_, _, _maximum) in _components.items():
        OWNER[f"{_node}.{_key}"] = (_variable, _maximum)
for _variable, (_node, _categories) in FIXED.items():
    for _key, (_, _rate) in _categories.items():
        OWNER[f"{_node}.{_key}"] = (_variable, _rate)


@pytest.mark.parametrize("path", sorted(OWNER))
def test_a_reform_moves_only_its_own_variable(path):
    variable, value = OWNER[path]
    # Doubling a maximum lets a firm-supplied rate of £100 through up to the
    # new maximum; doubling a fixed rate doubles that category.
    simulation = Simulation(
        situation={"firms": {"liable": all_inputs((2026,))}},
        reform={path: {ALWAYS: 2 * value}},
    )
    for other in ALL_LEVIES:
        change = values(simulation, other, 2026) - values(
            simulation.baseline, other, 2026
        )
        if other == variable:
            assert change == pytest.approx([QUANTITY * value], rel=1e-5)
        else:
            assert not change.any(), other


@pytest.mark.parametrize("year", (2015, 2019, 2023, 2028, 2035))
def test_every_levy_resolves_in_other_years(year):
    simulation = Simulation(situation={"firms": {"liable": all_inputs((year,))}})
    for variable in ALL_LEVIES:
        assert np.isfinite(values(simulation, variable, year)).all(), variable
