"""Annual awards for one person, using weekly rates for each test year."""

import pytest

from policyengine_uk import Simulation

AFIP = "armed_forces_independence_payment"
FULL = 194.60 * 52
PIP = dict(pip_dl_category="ENHANCED", pip_m_category="ENHANCED")
DLA = dict(dla_sc_category="HIGHER", dla_m_category="HIGHER")


def payments(region="LONDON", age=40, year=2026, **inputs):
    sim = Simulation(
        situation={
            "people": {"p": {k: {year: v} for k, v in dict(age=age, **inputs).items()}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {year: region}}},
        }
    )
    return lambda name: sim.calculate(name, year)[0]


def test_afip_and_pip_entered():
    get = payments(**{AFIP: FULL}, **PIP)
    assert get(AFIP) + get("pip") == pytest.approx(FULL)
    assert get("pip_dl") == get("pip_m") == 0
    assert not get("receives_enhanced_pip_dl")
    assert get("is_uc_benefit_cap_exempt_specified_benefit")


def test_pip_replaces_dla():
    get = payments(**DLA, pip_m_category="STANDARD")
    assert get("pip") == pytest.approx(30.30 * 52)
    assert get("dla") == 0
    assert not get("dla_sc_middle_plus")
    assert not get("receives_highest_dla_sc")
    assert not get("uc_non_dep_deductions_renter_exempt")
    assert get("is_uc_benefit_cap_exempt_specified_benefit")


@pytest.mark.parametrize("region", ["WALES", "NORTHERN_IRELAND", "SCOTLAND"])
def test_afip_and_dla_entered(region):
    get = payments(region, **{AFIP: FULL}, **DLA)
    assert get("dla_sc") == get("dla_m") == 0
    assert not get("dla_sc_middle_plus")
    assert not get("has_highest_dla_sc_award")


@pytest.mark.parametrize("award, total", [(PIP, "pip"), (DLA, "dla")])
def test_smaller_annual_afip_is_deducted_once(award, total):
    get = payments(**{AFIP: 150 * 52}, **award)
    assert get(total) == pytest.approx((114.60 + 80 - 150) * 52)


def test_entered_payments_are_preserved():
    get = payments(**{AFIP: FULL}, pip_dl=500, dla_m=200)
    assert get("pip") == 500
    assert get("dla") == 200


def test_afip_excludes_scottish_adult_payment_even_when_smaller():
    get = payments("SCOTLAND", **{AFIP: 100}, **PIP, **DLA)
    assert get("adult_disability_payment") == get("pip") == get("dla") == 0
    assert not get("has_enhanced_adp_daily_living_award")


def test_afip_excludes_scottish_child_payment():
    get = payments("SCOTLAND", age=15, **{AFIP: 100}, **DLA)
    assert get("child_disability_payment") == get("dla") == 0
    assert not get("has_middle_or_higher_cdp_care_award")


def test_transferred_pip_replaces_legacy_dla():
    get = payments("SCOTLAND", pip_dl_points=12, **DLA)
    assert get("adult_disability_payment") == pytest.approx(114.60 * 52)
    assert get("dla") == 0


def test_overlap_applies_only_to_the_recipient():
    sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    AFIP: {2026: FULL},
                    "pip_dl_points": {2026: 12},
                },
                "b": {"age": {2026: 40}, "dla_sc_category": {2026: "MIDDLE"}},
            },
            "benunits": {"couple": {"members": ["a", "b"]}},
            "households": {"home": {"members": ["a", "b"]}},
        }
    )
    assert sim.calculate("dla", 2026) == pytest.approx([0, 76.70 * 52])
    assert sim.calculate("pip", 2026) == pytest.approx([0, 0])
    assert list(sim.calculate("dla_sc_middle_plus", 2026)) == [False, True]


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize("age", [10, 15, 16])
def test_pip_transfer_minimum_age(region, age):
    get = payments(region, age, **DLA, pip_m_points=8)
    assert get("dla") + get("child_disability_payment") == pytest.approx(
        FULL if age < 16 else 0
    )
    assert get("pip") + get("adult_disability_payment") == pytest.approx(30.30 * 52)


@pytest.mark.parametrize("adjusted", [False, True])
@pytest.mark.parametrize(
    "award,total",
    [
        (dict(pip_dl_category="STANDARD"), "pip"),
        (dict(dla_sc_category="MIDDLE"), "dla"),
    ],
)
def test_afip_payment_history(adjusted, award, total):
    standard = 76.70 * 52
    get = payments(**{AFIP: FULL - standard}, **award, afip_already_adjusted=adjusted)
    assert get(total) == pytest.approx(standard if adjusted else 0)


@pytest.mark.parametrize("year,expected", [(2025, (110.40 + 77.05) * 52), (2026, 0)])
def test_scottish_adult_dla_transfer(year, expected):
    get = payments("SCOTLAND", 62, year, **{AFIP: 100}, **DLA)
    assert get("dla") == pytest.approx(expected)
    assert bool(get("receives_highest_dla_sc")) == (year == 2025)


@pytest.mark.parametrize("year", [2015, 2016])
def test_northern_ireland_pip_commencement(year):
    get = payments(
        "NORTHERN_IRELAND",
        41,
        year,
        **{AFIP: 100},
        **PIP,
        dla_sc_category="MIDDLE",
        dla_m_category="LOWER",
    )
    assert get("pip") == pytest.approx(
        (82.30 + 57.45) * 52 - (100 if year == 2016 else 0)
    )
    assert get("dla") == pytest.approx(
        (55.10 + 21.80) * 52 - 100 if year == 2015 else 0
    )


@pytest.mark.parametrize(
    "year,region,pip,care_counts",
    [
        (2013, "LONDON", {}, True),
        (2014, "LONDON", {}, True),
        (2014, "LONDON", dict(pip_dl_category="STANDARD"), False),
        (2014, "NORTHERN_IRELAND", dict(pip_dl_category="STANDARD"), True),
    ],
)
def test_dla_care_before_the_model_has_rates(year, region, pip, care_counts):
    # SI 2013/387 regs 1 and 3(1): PIP starts on 8 April 2013 and transfers
    # after 27 October 2013, so none has happened when the model reads 2013
    # on 1 January. Reg 17(1)(b) ends DLA on a transfer. Northern Ireland
    # transfers start on 20 June 2016 (SR 2016/227).
    get = payments(region, year=year, dla_sc_category="HIGHER", **pip)
    assert bool(get("dla_sc_middle_plus")) == care_counts
    assert bool(get("receives_highest_dla_sc")) == care_counts


@pytest.mark.parametrize("adjusted", [False, True])
def test_afip_before_the_model_has_rates(adjusted):
    # SI 2011/517 art 24A(3) set AFIP at £134.40 a week from 8 April 2013,
    # more than any DLA care or PIP daily living rate.
    award = {AFIP: 134.40 * 52, "afip_already_adjusted": adjusted}
    get = payments(year=2014, dla_sc_category="HIGHER", **award)
    assert bool(get("dla_sc_middle_plus")) == adjusted
    get = payments(year=2014, pip_dl_category="ENHANCED", **award)
    assert bool(get("receives_enhanced_pip_dl")) == adjusted


@pytest.mark.parametrize(
    "age,pip_rate,qualifies",
    [
        (54, "STANDARD", False),
        (54, "NONE", True),
        (54, "ENHANCED", True),
        (15, "STANDARD", True),
    ],
)
def test_severe_disability_after_transfer(age, pip_rate, qualifies):
    get = payments(
        age=age, year=2025, dla_sc_category="HIGHER", pip_dl_category=pip_rate
    )
    assert bool(get("is_severely_disabled_for_benefits")) == qualifies
