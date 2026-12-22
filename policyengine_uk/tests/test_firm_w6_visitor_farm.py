"""Gate for the W6 visitor_farm family: the Scottish and Welsh visitor levies,
and the farm, meat and fish levies (AHDB, Quality Meat Scotland, Hybu Cig
Cymru, the Livestock and Meat Commission and Seafish).

Every levy is a firm-supplied quantity times a dated rate parameter: rates in
the law (the Welsh visitor levy, LMC, Seafish), rates a council or board
publishes for one named scheme and read on its own page (Edinburgh, West
Dunbartonshire, AHDB, QMS, HCC; the board rates are capped at the legal
maximum). Only Scottish councils whose own page was not read (Glasgow,
Aberdeen, Stirling and later ones) keep a firm-supplied rate. Every input
defaults to 0, so with the inputs unset each levy is 0, even under a reform to
its parameters. A reform to one parameter moves only its own levy. The levies
reach the firm totals through the fee table's `variable` rows, which the lead
adds, so this file does not test the totals.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml

import policyengine_uk

from policyengine_uk import Simulation

ALWAYS = "2000-01-01.2040-12-31"
YEARS = (2026, 2027)


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def one_firm(year, reform=None, **inputs):
    firm = {name: {year: value} for name, value in inputs.items()}
    return Simulation(situation={"firms": {"firm": firm}}, reform=reform)


_PARAMETERS = []


def parameter(path, instant):
    if not _PARAMETERS:
        system = Simulation(situation={"firms": {"firm": {}}}).tax_benefit_system
        _PARAMETERS.append(system.parameters)
    node = _PARAMETERS[0]
    for part in path.split("."):
        node = getattr(node, part)
    return node(instant)


# Visitor levy, Scotland


def test_scotland_supplied_rate_hand_case():
    # Another council (Glasgow, unconfirmed 5%): £200,000 x 5% = £10,000.
    simulation = one_firm(
        2027,
        firm_visitor_levy_rate=0.05,
        firm_visitor_levy_scotland_accommodation_charges=200_000,
    )
    assert values(simulation, "firm_visitor_levy_scotland", 2027) == pytest.approx(
        [10_000]
    )


def test_scotland_supplied_permitted_deduction():
    # A council letting providers keep 1.5% of a 5% levy.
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


def test_edinburgh_hand_case_with_no_rate_input():
    # £200,000 of charges on first-5-night stays x 5% = £10,000 (council page).
    simulation = one_firm(
        2027, firm_visitor_levy_edinburgh_accommodation_charges=200_000
    )
    assert values(simulation, "firm_visitor_levy_edinburgh", 2027) == (
        pytest.approx([10_000])
    )
    # Read at 30 April: the levy from 24 July 2026 first shows in 2027.
    simulation = one_firm(
        2026, firm_visitor_levy_edinburgh_accommodation_charges=200_000
    )
    assert values(simulation, "firm_visitor_levy_edinburgh", 2026) == [0]


def test_west_dunbartonshire_hand_case_with_no_rate_input():
    # £100,000 x 5% = £5,000, less the 1.5% providers keep = £4,925.
    simulation = one_firm(
        2028, firm_visitor_levy_west_dunbartonshire_accommodation_charges=100_000
    )
    assert values(simulation, "firm_visitor_levy_west_dunbartonshire", 2028) == (
        pytest.approx([4_925])
    )
    # From 1 July 2027, read at 30 April: nothing in model year 2027.
    simulation = one_firm(
        2027, firm_visitor_levy_west_dunbartonshire_accommodation_charges=100_000
    )
    assert values(simulation, "firm_visitor_levy_west_dunbartonshire", 2027) == [0]


def test_council_parameters():
    path = "gov.scottish_government.visitor_levy"
    assert parameter(f"{path}.edinburgh.rate", "2026-04-30") == 0
    assert parameter(f"{path}.edinburgh.rate", "2027-04-30") == 0.05
    assert parameter(f"{path}.edinburgh.max_nights", "2027-04-30") == 5
    assert parameter(f"{path}.west_dunbartonshire.rate", "2027-04-30") == 0
    assert parameter(f"{path}.west_dunbartonshire.rate", "2028-04-30") == 0.05
    assert parameter(
        f"{path}.west_dunbartonshire.permitted_deduction", "2028-04-30"
    ) == pytest.approx(0.015)
    # Carried forward, no end date.
    assert parameter(f"{path}.edinburgh.rate", "2035-04-30") == 0.05
    assert parameter(f"{path}.west_dunbartonshire.rate", "2035-04-30") == 0.05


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

AHDB = "gov.defra.ahdb"
QMS = "gov.scottish_government.quality_meat_scotland"
HCC = "gov.welsh_government.red_meat_levy"


def _head(prefix, table):
    """{(animal, role): (legal maximum, coded rate)} -> components."""
    return {
        f"{animal}_{role}": (f"firm_{prefix}_{animal}_{role}_head", maximum, rate)
        for (animal, role), (maximum, rate) in table.items()
    }


# Levies at a board's published rate, capped at the law's maximum.
# variable: (maximum node, rate node, {component: (quantity, maximum, rate in
# 2026-27)}).
CAPPED = {
    # SI 2008/576 Sch 3 para 3(8); AHDB rates from 1 April 2024.
    "firm_ahdb_beef_and_lamb_levy": (
        f"{AHDB}.maximum_rate.beef_and_lamb",
        f"{AHDB}.rate.beef_and_lamb",
        _head(
            "ahdb",
            {
                ("cattle", "producer"): (5.25, 5.06),
                ("cattle", "slaughterer"): (1.75, 1.69),
                ("calves", "producer"): (0.50, 0.10),
                ("calves", "slaughterer"): (0.50, 0.10),
                ("sheep", "producer"): (0.75, 0.75),
                ("sheep", "slaughterer"): (0.25, 0.25),
            },
        ),
    ),
    "firm_ahdb_pork_levy": (
        f"{AHDB}.maximum_rate.pork",
        f"{AHDB}.rate.pork",
        _head(
            "ahdb",
            {
                ("pigs", "producer"): (1.075, 1.02),
                ("pigs", "slaughterer"): (0.275, 0.24),
            },
        ),
    ),
    # Sch 3 para 11, pence per tonne stored in pounds.
    "firm_ahdb_cereals_and_oilseeds_levy": (
        f"{AHDB}.maximum_rate.cereals_and_oilseeds",
        f"{AHDB}.rate.cereals_and_oilseeds",
        {
            key: (f"firm_ahdb_{key}_tonnes", maximum, rate)
            for key, (maximum, rate) in {
                "cereal_grower": (0.60, 0.58),
                "cereal_buyer": (0.05, 0.048),
                "cereal_processor_feed": (0.06, 0.058),
                "cereal_processor_other": (0.12, 0.12),
                "oilseed_grower": (0.98, 0.94),
            }.items()
        },
    ),
    # Sch 3 para 21(3): 0.08p per litre.
    "firm_ahdb_milk_levy": (
        f"{AHDB}.maximum_rate.milk",
        f"{AHDB}.rate.milk",
        {"milk": ("firm_ahdb_milk_litres", 0.0008, 0.0008)},
    ),
    # SSI 2008/77 Sch 3 paras 7 and 8; QMS rates 2026-27.
    "firm_qms_levy": (
        f"{QMS}.maximum_rate",
        f"{QMS}.rate",
        _head(
            "qms",
            {
                ("cattle", "producer"): (9.00, 4.82),
                ("cattle", "slaughterer"): (3.00, 1.50),
                ("calves", "producer"): (0.50, 0.07),
                ("calves", "slaughterer"): (0.50, 0.08),
                ("sheep", "producer"): (1.50, 0.69),
                ("sheep", "slaughterer"): (0.50, 0.23),
                ("pigs", "producer"): (2.40, 1.17),
                ("pigs", "slaughterer"): (0.60, 0.28),
            },
        ),
    ),
    # Red Meat Industry (Wales) Measure 2010 Sch 2 paras 5 and 6; HCC rates
    # from 1 April 2026.
    "firm_hcc_levy": (
        f"{HCC}.maximum_rate",
        f"{HCC}.rate",
        _head(
            "hcc",
            {
                ("cattle", "producer"): (6.91, 5.30),
                ("cattle", "slaughterer"): (2.12, 1.62),
                ("calves", "producer"): (0.50, 0.10),
                ("calves", "slaughterer"): (0.50, 0.10),
                ("sheep", "producer"): (1.00, 0.77),
                ("sheep", "slaughterer"): (0.32, 0.25),
                ("pigs", "producer"): (1.67, 1.29),
                ("pigs", "slaughterer"): (0.40, 0.30),
            },
        ),
    ),
}

# Levies at a rate fixed in law or coded from a council's page.
# variable: (rate node, {category: (quantity, rate in 2028)}).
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
    # The council's own page.
    "firm_visitor_levy_edinburgh": (
        "gov.scottish_government.visitor_levy.edinburgh",
        {"rate": ("firm_visitor_levy_edinburgh_accommodation_charges", 0.05)},
    ),
}

# West Dunbartonshire: rate x (1 - permitted deduction).
WDC = "gov.scottish_government.visitor_levy.west_dunbartonshire"
WDC_INPUT = "firm_visitor_levy_west_dunbartonshire_accommodation_charges"

ALL_LEVIES = sorted(
    list(CAPPED)
    + list(FIXED)
    + ["firm_visitor_levy_scotland", "firm_visitor_levy_west_dunbartonshire"]
)
QUANTITY = 1_000
YEAR = 2028  # every coded rate, including West Dunbartonshire, is in force


def all_inputs(years=(YEAR,)):
    inputs = {"firm_visitor_levy_wales_applies": {y: True for y in years}}
    for _, _, components in CAPPED.values():
        for quantity, _, _ in components.values():
            inputs[quantity] = {y: QUANTITY for y in years}
    for _, categories in FIXED.values():
        for quantity, _ in categories.values():
            inputs[quantity] = {y: QUANTITY for y in years}
    inputs[WDC_INPUT] = {y: QUANTITY for y in years}
    inputs["firm_visitor_levy_rate"] = {y: 0.05 for y in years}
    inputs["firm_visitor_levy_scotland_accommodation_charges"] = {
        y: QUANTITY for y in years
    }
    return inputs


def expected(variable):
    if variable in CAPPED:
        return sum(QUANTITY * r for _, _, r in CAPPED[variable][2].values())
    if variable in FIXED:
        return sum(QUANTITY * r for _, r in FIXED[variable][1].values())
    if variable == "firm_visitor_levy_west_dunbartonshire":
        return QUANTITY * 0.05 * (1 - 0.015)
    return QUANTITY * 0.05


@pytest.fixture(scope="module")
def baseline():
    years = (2026, 2027, YEAR)
    return Simulation(
        situation={
            "firms": {
                "liable": all_inputs(years),
                "unset": {"firm_turnover": {year: 2_000_000 for year in years}},
            }
        }
    )


@pytest.mark.parametrize("variable", ALL_LEVIES)
def test_levy_at_the_coded_rates(baseline, variable):
    assert values(baseline, variable, YEAR) == pytest.approx(
        [expected(variable), 0], rel=1e-6
    )


@pytest.mark.parametrize("variable", sorted(CAPPED))
@pytest.mark.parametrize("year", YEARS)
def test_board_levies_in_2026_and_2027(baseline, variable, year):
    assert values(baseline, variable, year) == pytest.approx(
        [expected(variable), 0], rel=1e-6
    )


def test_board_hand_cases_with_no_rate_input():
    # QMS 2026-27: 1,000 cattle x £4.82 producer levy = £4,820.
    farm = one_firm(2026, firm_qms_cattle_producer_head=1_000)
    assert values(farm, "firm_qms_levy", 2026) == pytest.approx([4_820])
    # An abattoir slaughtering 1,000 cattle: £1.50 each = £1,500.
    abattoir = one_firm(2026, firm_qms_cattle_slaughterer_head=1_000)
    assert values(abattoir, "firm_qms_levy", 2026) == pytest.approx([1_500])
    # HCC from 1 April 2026: 500 lambs x £0.77 = £385.
    hcc = one_firm(2026, firm_hcc_sheep_producer_head=500)
    assert values(hcc, "firm_hcc_levy", 2026) == pytest.approx([385])
    # AHDB from 1 April 2024: 10,000 t of grain sold x 58p = £5,800.
    grower = one_firm(2026, firm_ahdb_cereal_grower_tonnes=10_000)
    assert values(grower, "firm_ahdb_cereals_and_oilseeds_levy", 2026) == (
        pytest.approx([5_800])
    )
    # 1m litres of milk x 0.08p = £800.
    dairy = one_firm(2026, firm_ahdb_milk_litres=1_000_000)
    assert values(dairy, "firm_ahdb_milk_levy", 2026) == pytest.approx([800])


def test_ahdb_rates_before_april_2024():
    # AHDB's page gives the rates replaced on 1 April 2024: grower 46p/t.
    grower = one_firm(2023, firm_ahdb_cereal_grower_tonnes=10_000)
    assert values(grower, "firm_ahdb_cereals_and_oilseeds_levy", 2023) == (
        pytest.approx([4_600])
    )
    assert parameter(f"{AHDB}.rate.beef_and_lamb.cattle_producer", "2023-04-30") == (
        pytest.approx(4.05)
    )
    assert parameter(f"{AHDB}.rate.milk.milk", "2023-04-30") == pytest.approx(0.0006)


def test_ahdb_2025_26_rates_unchanged():
    # AHDB levy rates for 2025/26, effective 1 April 2025: no increases.
    for sector, (_, rate_node, components) in CAPPED.items():
        if not sector.startswith("firm_ahdb"):
            continue
        for key, (_, _, rate) in components.items():
            for year in (2024, 2025, 2026, 2035):
                assert parameter(f"{rate_node}.{key}", f"{year}-04-30") == (
                    pytest.approx(rate)
                ), (key, year)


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
        2026, firm_qms_cattle_producer_head=-100, firm_seafish_sea_fish_kg=-1_000
    )
    assert values(simulation, "firm_qms_levy", 2026) == [0]
    assert values(simulation, "firm_seafish_levy", 2026) == [0]


@pytest.mark.parametrize("year", YEARS)
def test_parameters_match_the_sources(year):
    instant = f"{year}-04-30"
    for max_node, rate_node, components in CAPPED.values():
        for key, (_, maximum, rate) in components.items():
            assert parameter(f"{max_node}.{key}", instant) == pytest.approx(maximum)
            assert parameter(f"{rate_node}.{key}", instant) == pytest.approx(rate)
    for node, categories in FIXED.values():
        if node.endswith("edinburgh") and year == 2026:
            continue  # from 24 July 2026, read at 30 April
        for key, (_, rate) in categories.items():
            assert parameter(f"{node}.{key}", instant) == pytest.approx(rate), key


# First model year read at source: AHDB's page gives the rates it replaced in
# April 2024 (coded from 1 April 2008); QMS and HCC rates were first read for
# 2026-27, and earlier years back-fill them (Fable ruling, council and board
# rates).
FIRST_READ = {
    "firm_ahdb_beef_and_lamb_levy": 2008,
    "firm_ahdb_pork_levy": 2008,
    "firm_ahdb_cereals_and_oilseeds_levy": 2008,
    "firm_ahdb_milk_levy": 2008,
    "firm_qms_levy": 2026,
    "firm_hcc_levy": 2026,
}


@pytest.mark.parametrize("variable", sorted(CAPPED))
def test_rates_within_the_maximum_from_the_first_read(variable):
    max_node, rate_node, components = CAPPED[variable]
    for year in range(FIRST_READ[variable], 2041):
        instant = f"{year}-04-30"
        for key in components:
            assert parameter(f"{rate_node}.{key}", instant) <= parameter(
                f"{max_node}.{key}", instant
            ), (rate_node, key, year)


def _dated_values(relative_path, key):
    path = Path(policyengine_uk.__file__).parent / "parameters" / relative_path
    return {
        str(date): value
        for date, value in yaml.safe_load(path.read_text())[key]["values"].items()
    }


def test_earlier_legal_maxima():
    # SSI 2008/77 Sch 3 paras 7 and 8 at 21 December 2023; SSI 2023/378 from
    # 22 December 2023. Parameters are read at 30 April, so model year 2023
    # reads the earlier figures and 2024 the current ones.
    old_qms = {
        "cattle_producer": 5.25,
        "cattle_slaughterer": 1.75,
        "calves_producer": 0.50,
        "calves_slaughterer": 0.50,
        "sheep_producer": 0.60,
        "sheep_slaughterer": 0.20,
        "pigs_producer": 1.075,
        "pigs_slaughterer": 0.275,
    }
    _, _, qms = CAPPED["firm_qms_levy"]
    for key, maximum in old_qms.items():
        path = f"{QMS}.maximum_rate.{key}"
        assert parameter(path, "2008-04-30") == pytest.approx(maximum), key
        assert parameter(path, "2023-04-30") == pytest.approx(maximum), key
        assert parameter(path, "2024-04-30") == pytest.approx(qms[key][1]), key
        dated = _dated_values(
            "gov/scottish_government/quality_meat_scotland/maximum_rate.yaml", key
        )
        if maximum != qms[key][1]:
            assert dated == {
                "2008-04-01": pytest.approx(maximum),
                "2023-12-22": pytest.approx(qms[key][1]),
            }, key
    # SI 2008/576 Sch 3 para 3(8) sheep maxima before 14 October 2023; SI
    # 2023/1055 art 7(2)(d) from then.
    beef = f"{AHDB}.maximum_rate.beef_and_lamb"
    for key, (old, new) in {
        "sheep_producer": (0.60, 0.75),
        "sheep_slaughterer": (0.20, 0.25),
    }.items():
        assert parameter(f"{beef}.{key}", "2023-04-30") == pytest.approx(old)
        assert parameter(f"{beef}.{key}", "2024-04-30") == pytest.approx(new)
        dated = _dated_values("gov/defra/ahdb/maximum_rate/beef_and_lamb.yaml", key)
        assert dated == {
            "2008-04-01": pytest.approx(old),
            "2023-10-14": pytest.approx(new),
        }, key


@pytest.mark.parametrize("year", (2015, 2020, 2023, 2024, 2025))
def test_levy_in_a_back_filled_year_is_the_capped_rate(year):
    instant = f"{year}-04-30"
    simulation = Simulation(situation={"firms": {"liable": all_inputs((year,))}})
    for variable, (max_node, rate_node, components) in CAPPED.items():
        want = sum(
            QUANTITY
            * min(
                parameter(f"{rate_node}.{key}", instant),
                parameter(f"{max_node}.{key}", instant),
            )
            for key in components
        )
        assert values(simulation, variable, year) == pytest.approx([want], rel=1e-6), (
            variable
        )


def test_back_filled_qms_hand_cases():
    # 2020: QMS's 2026-27 sheep rate £0.69 is back-filled, but the maximum
    # then was £0.60, so 1,000 lambs pay £600; pigs slaughtered at £0.28 are
    # capped at £0.275, so 1,000 pigs pay £275.
    farm = one_firm(
        2020, firm_qms_sheep_producer_head=1_000, firm_qms_pigs_slaughterer_head=1_000
    )
    assert values(farm, "firm_qms_levy", 2020) == pytest.approx([875])
    # Cattle are under the old maximum (£5.25): 1,000 x £4.82 = £4,820.
    cattle = one_firm(2020, firm_qms_cattle_producer_head=1_000)
    assert values(cattle, "firm_qms_levy", 2020) == pytest.approx([4_820])
    # From 2024 the higher maxima apply: 1,000 lambs x £0.69 = £690.
    lambs = one_firm(2024, firm_qms_sheep_producer_head=1_000)
    assert values(lambs, "firm_qms_levy", 2024) == pytest.approx([690])
    # HCC back-filled to 2015 (within its 2012 maxima): 500 lambs x £0.77.
    hcc = one_firm(2015, firm_hcc_sheep_producer_head=500)
    assert values(hcc, "firm_hcc_levy", 2015) == pytest.approx([385])


def test_rates_carry_forward_flat():
    # No end date and no uplift: 2035 reads the last published value.
    paths = [f"{n}.{k}" for n, _, c in CAPPED.values() for k in c]
    paths += [f"{r}.{k}" for _, r, c in CAPPED.values() for k in c]
    paths += [f"{n}.{k}" for n, c in FIXED.values() for k in c]
    paths += [f"{WDC}.rate", f"{WDC}.permitted_deduction"]
    for path in paths:
        assert parameter(path, "2035-04-30") == parameter(path, "2028-04-30"), path


# Zero with the inputs unset


@pytest.mark.parametrize("year", (2026, 2027, YEAR))
@pytest.mark.parametrize("variable", ALL_LEVIES)
def test_zero_with_inputs_unset(baseline, variable, year):
    assert values(baseline, variable, year)[1] == 0


def every_parameter():
    """Each parameter a formula reads: (path, owning variable, reformed value,
    change in the owning variable for the `all_inputs` firm in YEAR)."""
    for variable, (max_node, rate_node, components) in CAPPED.items():
        for key, (_, maximum, rate) in components.items():
            # Halving the rate lowers the levy; a maximum below the rate binds.
            yield f"{rate_node}.{key}", variable, rate / 2, -QUANTITY * rate / 2
            yield f"{max_node}.{key}", variable, rate / 2, -QUANTITY * rate / 2
    for variable, (node, categories) in FIXED.items():
        for key, (_, rate) in categories.items():
            yield f"{node}.{key}", variable, 2 * rate, QUANTITY * rate
    levy = "firm_visitor_levy_west_dunbartonshire"
    yield f"{WDC}.rate", levy, 0.10, QUANTITY * 0.05 * (1 - 0.015)
    yield f"{WDC}.permitted_deduction", levy, 0.03, -QUANTITY * 0.05 * 0.015


PARAMETERS = {path: rest for path, *rest in every_parameter()}


def test_zero_with_inputs_unset_under_reform():
    reform = {path: {ALWAYS: 1_000} for path in PARAMETERS}
    simulation = Simulation(
        situation={"firms": {"firm": {"firm_turnover": {YEAR: 1}}}}, reform=reform
    )
    for variable in ALL_LEVIES:
        assert values(simulation, variable, YEAR).tolist() == [0], variable


@pytest.mark.parametrize("path", sorted(PARAMETERS))
def test_a_reform_moves_only_its_own_variable(path):
    variable, reformed, change_expected = PARAMETERS[path]
    simulation = Simulation(
        situation={"firms": {"liable": all_inputs()}},
        reform={path: {ALWAYS: reformed}},
    )
    for other in ALL_LEVIES:
        change = values(simulation, other, YEAR) - values(
            simulation.baseline, other, YEAR
        )
        if other == variable:
            assert change == pytest.approx([change_expected], rel=1e-4), path
        else:
            assert not change.any(), (path, other)


@pytest.mark.parametrize("year", (2015, 2019, 2023, 2028, 2035))
def test_every_levy_resolves_in_other_years(year):
    simulation = Simulation(situation={"firms": {"liable": all_inputs((year,))}})
    for variable in ALL_LEVIES:
        assert np.isfinite(values(simulation, variable, year)).all(), variable
