"""Gate for the W6 roads family: London road user charges, the Dart Charge,
river crossing tolls, clean air zone charges, the Durham road user charge and
the Nottingham Workplace Parking Levy.

Each computed charge is a firm-supplied count of chargeable vehicle days,
crossings or parking places times a charge read at source. Mersey Gateway,
Mersey Tunnels, Humber Bridge, Itchen Bridge and Oxford Zero Emission Zone
amounts are supplied by the firm. Every input defaults to 0, so with the
inputs unset each charge is 0, even under a reform to its rate. A reform to
one charge moves only its own scheme. Annual parameters are read at 30 April.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

ALWAYS = "2015-01-01.2035-12-31"
YEARS = (2026, 2027)
LA = "gov.local_authorities.road_charges"
CAZ = f"{LA}.clean_air_zones"
TUNNELS = f"{LA}.london.thames_tunnels"

# charge variable: [(count input, charge parameter), ...]
SCHEMES = {
    "firm_london_congestion_charge": [
        ("firm_congestion_charge_days", f"{LA}.london.congestion_charge.daily_charge"),
        (
            "firm_congestion_charge_late_days",
            f"{LA}.london.congestion_charge.late_payment_daily_charge",
        ),
    ],
    "firm_ulez_charge": [
        ("firm_ulez_chargeable_days", f"{LA}.london.ulez.daily_charge"),
    ],
    "firm_london_lez_charge": [
        ("firm_lez_heavy_euro_iv_days", f"{LA}.london.lez.heavy_euro_iv"),
        ("firm_lez_heavy_pre_euro_iv_days", f"{LA}.london.lez.heavy_pre_euro_iv"),
    ],
    "firm_blackwall_silvertown_tunnels_charge": [
        (f"firm_thames_tunnels_{k}_{band}_crossings", f"{TUNNELS}.{band}.{k}")
        for k in ("car_or_small_van", "large_van", "hgv")
        for band in ("peak", "off_peak")
    ],
    "firm_dart_charge": [
        (f"firm_dart_charge_{k}_crossings", f"gov.dft.dart_charge.charge.{k}")
        for k in ("car", "two_axle", "multi_axle")
    ],
    "firm_tyne_tunnels_tolls": [
        ("firm_tyne_tunnels_light_crossings", f"{LA}.tyne_tunnels.light"),
        ("firm_tyne_tunnels_heavy_crossings", f"{LA}.tyne_tunnels.heavy"),
    ],
    "firm_tamar_bridge_tolls": [
        (f"firm_tamar_bridge_{k}_crossings", f"{LA}.tamar_bridge.{k}")
        for k in (
            "car_or_van",
            "heavy_two_axles",
            "heavy_three_axles",
            "heavy_four_or_more_axles",
        )
    ],
    "firm_mersey_gateway_tolls": [
        (f"firm_mersey_gateway_{k}_crossings", f"{LA}.mersey_gateway.{k}")
        for k in ("class_2", "class_3", "class_4")
    ],
    "firm_durham_road_user_charge": [
        ("firm_durham_road_user_charge_days", f"{LA}.durham.daily_charge"),
    ],
}
CAZ_CLASSES = {
    "bath": ("heavy", "light", "taxi"),
    "birmingham": ("heavy", "light", "taxi"),
    "bradford": ("heavy", "light", "taxi"),
    "bristol": ("heavy", "light", "taxi"),
    "portsmouth": ("heavy", "taxi"),
    "sheffield": ("heavy", "light", "taxi"),
    "tyneside": ("heavy", "light", "taxi"),
}
for city, classes in CAZ_CLASSES.items():
    SCHEMES[f"firm_{city}_clean_air_zone_charge"] = [
        (f"firm_{city}_caz_{c}_vehicle_days", f"{CAZ}.{city}.{c}") for c in classes
    ]

WPL = "firm_nottingham_workplace_parking_levy"
WPL_INPUT = "firm_nottingham_wpl_liable_places"
WPL_RATE = f"{LA}.nottingham_workplace_parking_levy.charge_per_place"

AMOUNTS = (
    "firm_mersey_tunnels_tolls",
    "firm_humber_bridge_tolls",
    "firm_itchen_bridge_tolls",
    "firm_oxford_zero_emission_zone_charge",
)

CHARGES = sorted(SCHEMES) + [WPL] + list(AMOUNTS)
ALL = CHARGES


def values(simulation, variable, year):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def one_firm(year, reform=None, **inputs):
    firm = {name: {year: value} for name, value in inputs.items()}
    return Simulation(situation={"firms": {"firm": firm}}, reform=reform)


def every_input(value=10, years=YEARS):
    inputs = {
        count: {year: value for year in years}
        for pairs in SCHEMES.values()
        for count, _ in pairs
    }
    inputs[WPL_INPUT] = {year: 50 for year in years}
    for amount in AMOUNTS:
        inputs[amount] = {year: 1_000 for year in years}
    return inputs


def calc(variable, year, **inputs):
    return values(one_firm(year, **inputs), variable, year)[0]


# Hand-computed cases from the charges read at source


def test_congestion_charge():
    # 2026: 100 days at £18 and 10 paid late at £21 (from 2 January 2026).
    inputs = dict(firm_congestion_charge_days=100, firm_congestion_charge_late_days=10)
    assert calc("firm_london_congestion_charge", 2026, **inputs) == 2_010
    # 2025: £15 and £17.50.
    assert calc("firm_london_congestion_charge", 2025, **inputs) == 1_675


def test_ulez_and_lez():
    assert calc("firm_ulez_charge", 2026, firm_ulez_chargeable_days=40) == 500
    lez = dict(firm_lez_heavy_euro_iv_days=10, firm_lez_heavy_pre_euro_iv_days=2)
    assert calc("firm_london_lez_charge", 2026, **lez) == 1_600
    assert calc("firm_london_lez_charge", 2020, **lez) == 1_600  # earliest value


def test_blackwall_silvertown_tunnels():
    inputs = dict(
        firm_thames_tunnels_car_or_small_van_peak_crossings=100,
        firm_thames_tunnels_car_or_small_van_off_peak_crossings=200,
        firm_thames_tunnels_hgv_peak_crossings=10,
        firm_thames_tunnels_large_van_off_peak_crossings=20,
    )
    variable = "firm_blackwall_silvertown_tunnels_charge"
    # 30 April 2026: opening charges of 7 April 2025.
    assert calc(variable, 2026, **inputs) == pytest.approx(
        100 * 4.00 + 200 * 1.50 + 10 * 10.00 + 20 * 2.50
    )
    # 30 April 2027: charges from 1 March 2027.
    assert calc(variable, 2027, **inputs) == pytest.approx(
        100 * 4.30 + 200 * 1.60 + 10 * 10.70 + 20 * 2.65
    )
    # No charge before the Silvertown Tunnel opened.
    assert calc(variable, 2024, **inputs) == 0


def test_dart_charge():
    inputs = dict(
        firm_dart_charge_car_crossings=100,
        firm_dart_charge_two_axle_crossings=50,
        firm_dart_charge_multi_axle_crossings=10,
    )
    # SI 2025/853 from 1 September 2025.
    assert calc("firm_dart_charge", 2026, **inputs) == pytest.approx(644)
    assert calc("firm_dart_charge", 2027, **inputs) == pytest.approx(644)
    assert calc("firm_dart_charge", 2025, **inputs) == pytest.approx(460)


def test_tyne_tunnels():
    inputs = dict(
        firm_tyne_tunnels_light_crossings=100, firm_tyne_tunnels_heavy_crossings=10
    )
    # SI 2025/449 (from 1 May 2025) read at 30 April 2026; SI 2026/403 in 2027.
    assert calc("firm_tyne_tunnels_tolls", 2026, **inputs) == pytest.approx(300)
    assert calc("firm_tyne_tunnels_tolls", 2027, **inputs) == pytest.approx(312)


def test_tamar_bridge():
    inputs = dict(
        firm_tamar_bridge_car_or_van_crossings=10,
        firm_tamar_bridge_heavy_two_axles_crossings=5,
        firm_tamar_bridge_heavy_three_axles_crossings=2,
        firm_tamar_bridge_heavy_four_or_more_axles_crossings=1,
    )
    assert calc("firm_tamar_bridge_tolls", 2026, **inputs) == pytest.approx(107)


@pytest.mark.parametrize(
    "city, expected",
    [
        ("bath", 2 * 100 + 3 * 9 + 1 * 9),
        ("birmingham", 2 * 50 + 3 * 8 + 1 * 8),
        ("bradford", 2 * 50 + 3 * 9 + 1 * 7),
        ("bristol", 2 * 100 + 3 * 9 + 1 * 9),
        ("portsmouth", 2 * 50 + 1 * 10),
        ("sheffield", 2 * 50 + 3 * 10 + 1 * 10),
        ("tyneside", 2 * 50 + 3 * 12.5 + 1 * 12.5),
    ],
)
def test_clean_air_zones(city, expected):
    counts = {"heavy": 2, "light": 3, "taxi": 1}
    inputs = {f"firm_{city}_caz_{c}_vehicle_days": counts[c] for c in CAZ_CLASSES[city]}
    for year in YEARS:
        assert calc(f"firm_{city}_clean_air_zone_charge", year, **inputs) == (
            pytest.approx(expected)
        )
    # No charge before the zones started (Sheffield, 27 February 2023).
    if city == "sheffield":
        assert calc("firm_sheffield_clean_air_zone_charge", 2022, **inputs) == 0


def test_durham():
    assert (
        calc("firm_durham_road_user_charge", 2026, firm_durham_road_user_charge_days=20)
        == 100
    )


@pytest.mark.parametrize(
    "places, expected",
    [(0, 0), (10, 0), (11, 11 * 592), (250, 250 * 592), (-5, 0)],
)
def test_workplace_parking_levy(places, expected):
    for year in YEARS:  # 2027-28 carries the 2026-27 charge forward
        assert calc(WPL, year, **{WPL_INPUT: places}) == pytest.approx(expected)


def test_mersey_gateway():
    # Merseyflow, tolls from 1 April 2025, unregistered vehicles
    inputs = dict(
        firm_mersey_gateway_class_2_crossings=100,
        firm_mersey_gateway_class_3_crossings=10,
        firm_mersey_gateway_class_4_crossings=5,
    )
    for year in YEARS:
        assert calc("firm_mersey_gateway_tolls", year, **inputs) == pytest.approx(
            100 * 2.40 + 10 * 7.20 + 5 * 9.60
        )


def test_negative_counts_pay_nothing():
    assert calc("firm_ulez_charge", 2026, firm_ulez_chargeable_days=-5) == 0


@pytest.fixture(scope="module")
def baseline():
    return Simulation(
        situation={
            "firms": {
                "driver": every_input(),
                "unset": {"firm_turnover": {year: 2_000_000 for year in YEARS}},
            }
        }
    )


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("variable", sorted(AMOUNTS))
def test_supplied_amounts_pass_through(baseline, variable, year):
    assert values(baseline, variable, year).tolist() == [1_000, 0]


# Zero with the inputs unset


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("variable", ALL)
def test_zero_with_inputs_unset(baseline, variable, year):
    assert values(baseline, variable, year)[1] == 0


def test_zero_with_inputs_unset_under_rate_reform():
    reform = {
        param: {ALWAYS: 1_000} for pairs in SCHEMES.values() for _, param in pairs
    }
    reform[WPL_RATE] = {ALWAYS: 1_000}
    simulation = Simulation(
        situation={"firms": {"firm": {"firm_turnover": {2026: 1}}}}, reform=reform
    )
    for year in YEARS:
        for variable in CHARGES:
            assert values(simulation, variable, year).tolist() == [0]


# A reform to each charge moves only its own scheme


REFORMS = [
    (variable, param) for variable, pairs in SCHEMES.items() for _, param in pairs
] + [(WPL, WPL_RATE)]


@pytest.mark.parametrize("variable, param", REFORMS, ids=[p for _, p in REFORMS])
def test_a_reform_moves_only_its_own_scheme(baseline, variable, param):
    reformed = Simulation(
        situation={"firms": {"driver": every_input()}},
        reform={param: {ALWAYS: 1_000}},
    )
    for year in YEARS:
        for other in CHARGES:
            before = values(baseline, other, year)[0]
            after = values(reformed, other, year)[0]
            if other == variable:
                assert after > before
            else:
                assert after == pytest.approx(before)
