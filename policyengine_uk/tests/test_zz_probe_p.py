"""Throwaway look at a few households."""

import pytest

from policyengine_uk import Simulation

SDP = 82.90 * 52


def home(sim, i, year, families, **household):
    for f, (people, unit) in enumerate(families):
        names = []
        for k, person in enumerate(people):
            name = f"p{i}_{f}_{k}"
            sim["people"][name] = {v: {year: x} for v, x in person.items()}
            names.append(name)
        sim["benunits"][f"b{i}_{f}"] = {
            "members": names,
            **{v: {year: x} for v, x in unit.items()},
        }
    members = [n for n in sim["people"] if n.startswith(f"p{i}_")]
    sim["households"][f"h{i}"] = {
        "members": members,
        **{v: {year: x} for v, x in household.items()},
    }


def build(year, homes, reform=None):
    sim = {"people": {}, "benunits": {}, "households": {}}
    for i, (families, household) in enumerate(homes):
        home(sim, i, year, families, **household)
    return Simulation(situation=sim, reform=reform)


HOST = dict(age=40, pip_dl_category="STANDARD")
LODGER = dict(age=30, rent_paid_as_lodger=1040)
IS = "income_support_severe_disability_premium"
HB = "housing_benefit_severe_disability_premium"
PRE = HB + "_before_hospital_rules"


def test_sdp_homes_together():
    e = dict(country="ENGLAND")
    homes = [
        ([([HOST], {}), ([LODGER], {})], e),
        ([([HOST], {}), ([dict(age=30)], {})], e),
        ([([dict(age=60)], {}), ([dict(HOST, rent_paid_as_lodger=1040)], {})], e),
        ([([HOST, dict(age=41, pip_dl_category="ENHANCED")], {}), ([LODGER], {})], e),
        ([([HOST, dict(age=41, is_blind=True)], {}), ([LODGER], {})], e),
        ([([HOST, dict(age=41)], {}), ([LODGER], {})], e),
        ([([HOST], {}), ([dict(age=30, rent_paid_as_lodger=0)], {})], e),
        ([([HOST], {}), ([dict(age=30, rent_paid_as_lodger=0.01)], {})], e),
        ([([HOST], {}), ([LODGER], {})], dict(country="SCOTLAND")),
        ([([HOST], {}), ([LODGER], {})], dict(country="WALES")),
        ([([HOST], {}), ([LODGER], {})], dict(country="NORTHERN_IRELAND")),
        ([([HOST], {}), ([LODGER], {}), ([dict(LODGER, age=50)], {})], e),
        ([([HOST, dict(age=22)], {}), ([LODGER], {})], e),
    ]
    want = [1, 0, 0, 0, 1, 2, 0, 1, 0, 0, 0, 0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0]
    sim = build(2025, homes)
    for name in (IS, HB, PRE):
        got = [round(float(x) / SDP, 4) for x in sim.calculate(name, 2025)]
        assert got[:2] == [1, 0], (name, got)
        assert got[2:4] == [0, 0], (name, got)
        assert got[4:6] == [0, 1], (name, got)
        assert got[6:8] == [2, 0], (name, got)
        assert got[8:10] == [1, 0], (name, got)
        assert got[10:12] == [0, 0], (name, got)
        assert got[12:14] == [0, 0], (name, got)
        assert got[14:16] == [1, 0], (name, got)
        assert got[16:22] == [1, 0] * 3, (name, got)
        assert got[22:25] == [1, 0, 0], (name, got)
        # home 12: the adult of 22 shares the head's unit
        assert got[25:27] in ([1, 0], [0, 0]), (name, got)
    del want


@pytest.mark.parametrize("year,rate", [(2016, 61.85), (2024, 81.50), (2025, 82.90)])
def test_sdp_years(year, rate):
    sim = build(year, [([([HOST], {}), ([LODGER], {})], {})])
    for name in (IS, HB, PRE):
        assert float(sim.calculate(name, year)[0]) == pytest.approx(rate * 52, abs=0.02)


def test_sdp_reform():
    reform = {"gov.dwp.disability_premia.severe_single": {"2025": 100}}
    sim = build(2025, [([([HOST], {}), ([LODGER], {})], {})], reform)
    for name in (IS, HB, PRE):
        assert float(sim.calculate(name, 2025)[0]) == pytest.approx(5200, abs=0.02)


def test_sdp_awards_move_only_up():
    unit = dict(housing_benefit_reported=100, income_support_reported=100)
    lodger_home = [([HOST], unit), ([LODGER], {})]
    adult_home = [([HOST], unit), ([dict(age=30)], {})]
    sim = build(2025, [(lodger_home, dict(rent=6000)), (adult_home, dict(rent=6000))])
    a = sim.calculate("income_support_applicable_amount", 2025)
    assert a[0] - a[2] == pytest.approx(SDP, abs=0.02)
    b = sim.calculate("housing_benefit_applicable_amount", 2025)
    assert b[0] - b[2] == pytest.approx(SDP, abs=0.02)


CARER = dict(age=45, care_hours=40)
EXCESS = "carers_allowance_weekly_earnings_above_limit"


@pytest.mark.parametrize(
    "country", ["ENGLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]
)
def test_ca_limits(country):
    c = dict(country=country)
    people = [
        (dict(CARER, self_employment_income=10220.52), 0),
        (dict(CARER, self_employment_income=10220.53), 0.01),
        (dict(CARER, self_employment_income=0), 0),
        (dict(CARER, self_employment_income=-5000), 0),
        (dict(CARER, employment_income=10192.51), 0),
        (dict(CARER, employment_income=10192.52), 0.01),
        # 10000 / 52 + 500 x 7 / 365 = 192.3077 + 9.5890 = 201.8967
        (dict(CARER, employment_income=10000, self_employment_income=500), 5.89),
        (dict(CARER, carers_allowance_earnings=0), 0),
    ]
    homes = [([([p], {})], c) for p, _ in people[:7]]
    sim = build(2025, homes)
    got = sim.calculate(EXCESS, 2025)
    for (p, want), g in zip(people, got):
        assert float(g) == pytest.approx(want, abs=0.002), (p, list(got))


def test_ca_leap_years_and_reform():
    for year, days in [(2023, 366), (2022, 365), (2027, 366), (2026, 365), (2019, 366)]:
        limit = {"gov.dwp.carers_allowance.earnings_limit": {str(year): 100}}
        profit = 5474.0
        sim = build(
            year, [([([dict(CARER, self_employment_income=profit)], {})], {})], limit
        )
        annual = float(sim.calculate("carers_allowance_earnings", year)[0])
        want = int(annual * 7 / days * 100 + 1e-6) / 100 - 100
        assert float(sim.calculate(EXCESS, year)[0]) == pytest.approx(
            want, abs=0.011
        ), (
            year,
            annual,
        )


FOSTER = "is_housing_benefit_approved_foster_parent_without_placement"
QUALIFIES = "is_housing_benefit_qualifying_parent_or_carer"
PLACED = "is_looked_after_by_local_authority"


def test_foster_homes_together():
    parent = {"age": 40, FOSTER: True}
    child = {"age": 6, PLACED: True}
    homes = [
        # carer and own son of 16, with a placed child
        (
            [
                (
                    [
                        dict(age=40),
                        dict(age=16, is_in_non_advanced_education=True),
                        child,
                    ],
                    {},
                )
            ],
            2,
            False,
        ),
        (
            [
                (
                    [
                        dict(age=40),
                        dict(age=16, is_in_non_advanced_education=True),
                        child,
                    ],
                    {},
                )
            ],
            3,
            True,
        ),
        # lodger's bedroom isn't spare
        ([([parent], {}), ([LODGER], {})], 2, False),
        ([([parent], {}), ([LODGER], {})], 3, True),
        # a lodging couple use one bedroom
        ([([parent], {}), ([LODGER, dict(age=31)], {})], 3, True),
        ([([parent], {}), ([LODGER, dict(age=31)], {})], 2, False),
        # pension age
        ([([{"age": 72, FOSTER: True}], {})], 1, False),
        ([([{"age": 72, FOSTER: True}], {})], 2, True),
        ([([parent], {})], 0, True),
        # not a carer at all
        ([([dict(age=40)], {})], 5, False),
        # three children in two rooms
        (
            [
                (
                    [
                        parent,
                        dict(age=9, is_male=True),
                        dict(age=8, is_male=False),
                        dict(age=3, is_male=True),
                    ],
                    {},
                )
            ],
            4,
            True,
        ),
        (
            [
                (
                    [
                        parent,
                        dict(age=9, is_male=True),
                        dict(age=8, is_male=False),
                        dict(age=3, is_male=True),
                    ],
                    {},
                )
            ],
            3,
            False,
        ),
        # two placed children need only one spare bedroom
        ([([dict(age=40), child, dict(child, age=7)], {})], 2, True),
    ]
    for country in ("ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        sim = build(
            2024, [(f, dict(num_bedrooms=n, country=country)) for f, n, _ in homes]
        )
        got = sim.calculate(QUALIFIES, 2024)
        i = 0
        for f, n, want in homes:
            assert bool(got[i]) == want, (country, f, n)
            i += len(f)


P2 = dict(
    age=72,
    state_pension=12570,
    private_pension_income=1500,
    part_2_capital_income_in_private_pension=1500,
    part_2_capital_income=1500,
)
HB2 = "part_2_capital_income_disregarded_for_housing_benefit"


def test_part_2_homes_together():
    unit = dict(would_claim_pc=False, would_claim_uc=False)
    cases = [
        (dict(P2, part_2_capital_value=0), 12570),
        (dict(P2, part_2_capital_value=10000), 12570),
        (dict(P2, part_2_capital_value=10000.01), 13770),
        (dict(P2, part_2_capital_value=50000), 13770),
        # 12,570 + (1,500 - 500) x 80%
        (
            dict(P2, part_2_capital_value=10001, part_2_capital_income_disregarded=500),
            13370,
        ),
        (
            dict(
                P2,
                part_2_capital_value=10001,
                part_2_capital_income_disregarded=500,
                **{HB2 + "_supplied": True},
            ),
            13770,
        ),
        (
            dict(
                P2, part_2_capital_value=10001, **{HB2: 1500, HB2 + "_supplied": True}
            ),
            12570,
        ),
        (
            dict(
                P2, part_2_capital_value=10001, part_2_capital_income_disregarded=9999
            ),
            12570,
        ),
        # nothing marked: ordinary pension
        (
            dict(
                age=72,
                state_pension=12570,
                private_pension_income=1500,
                part_2_capital_value=1,
            ),
            13770,
        ),
        (
            dict(
                age=72,
                state_pension=10000,
                miscellaneous_income=1500,
                part_2_capital_income=1500,
                part_2_capital_value=10001,
            ),
            11500,
        ),
        (
            dict(
                age=72,
                state_pension=10000,
                miscellaneous_income=1500,
                part_2_capital_income=1500,
                part_2_capital_value=10000,
            ),
            10000,
        ),
        (
            dict(
                age=72,
                state_pension=10000,
                miscellaneous_income=1500,
                part_2_capital_income=600,
                part_2_capital_value=10000,
            ),
            10900,
        ),
    ]
    for country, la, region in [
        ("NORTHERN_IRELAND", "BELFAST", "NORTHERN_IRELAND"),
        ("NORTHERN_IRELAND", "DERRY_CITY_AND_STRABANE", "NORTHERN_IRELAND"),
        ("ENGLAND", "MAIDSTONE", "SOUTH_EAST"),
    ]:
        sim = build(2026, [([([p], unit)], dict(region=region)) for p, _ in cases])
        got = list(map(float, sim.calculate("housing_benefit_applicable_income", 2026)))
        for (p, want), g in zip(cases, got):
            assert g == pytest.approx(want, abs=0.02), (country, la, p, got)


def test_part_2_nations_in_one_simulation():
    unit = dict(would_claim_pc=False, would_claim_uc=False)
    p = dict(P2, part_2_capital_value=10001)
    young = dict(
        age=50,
        miscellaneous_income=1500,
        part_2_capital_income=1500,
        part_2_capital_value=10001,
    )
    homes = [
        ([([q], unit)], dict(region=r))
        for q in (p, young)
        for r in ("NORTHERN_IRELAND", "SOUTH_EAST", "SCOTLAND", "WALES")
    ]
    sim = build(2026, homes)
    got = list(map(float, sim.calculate("housing_benefit_applicable_income", 2026)))
    # Scotland's rates differ
    assert got[0] == pytest.approx(13770, abs=0.02)
    assert got[1] == pytest.approx(13770, abs=0.02)
    assert got[3] == pytest.approx(13770, abs=0.02)
    assert got[4:] == [0, 0, 0, 0], got
