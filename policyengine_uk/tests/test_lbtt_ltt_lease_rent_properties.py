"""SDLT, LBTT and LTT on the rent of a lease granted in the year.

Each tax applies its rent bands once, in the year of the grant, to the net
present value of the rent payable over the term: the rent for year i of the
term counts as rent / 1.035 ** i. SDLT: Finance Act 2003 schedule 5 paragraphs
2, 3 and 8(1). LBTT: LBTT (Scotland) Act 2013 schedule 19 paragraphs 4, 6 and
7(1). LTT: Land Transaction Tax and Anti-avoidance of Devolved Taxes (Wales) Act
2017 schedule 6 paragraphs 29, 31 and 32.

Scotland: Table C of the Schedule to SSI 2015/126 bands the value at 0% to
£150,000 and 1% above. SSI 2020/24 article 2 caps the 1% band at £2 million and
adds 2% above it, for effective dates on or after 7 February 2020 (article
1(2)). Residential leases, other than qualifying long leases, are exempt
transactions: LBTT (Scotland) Act 2013 schedule 1 paragraph 3(1)(a).

Wales: Table 4 of the Schedule to SI 2018/128 bands the value for
non-residential and mixed leases at 0% to £150,000, 1% to £2,000,000 and 2%
above; SI 2020/1618 regulation 6(4) raises the zero rate band to £225,000 for
effective dates on or after 22 December 2020. No tax is chargeable on
residential lease rent: Land Transaction Tax and Anti-avoidance of Devolved
Taxes (Wales) Act 2017 schedule 6 paragraph 27(1).

England and Northern Ireland: Finance Act 2003 schedule 5 paragraph 2(3) bands a
non-residential lease at 0% to £150,000, 1% to £5,000,000 and 2% above.

The model reads each parameter at 30 April of the model year (the fiscal year
starting that April).

Invariants, for households in all four countries:

1. Value: the net present value equals a sum over the years of the term, worked
   out here one year at a time.
2. Residential exemption: LBTT and LTT on residential lease rent are zero.
3. Bands: SDLT, LBTT and LTT on non-residential lease rent equal the bands above
   on that value. Each country charges only its own tax.
4. No lease: with a term of zero, no rent is charged, whatever its amount.
5. Once: a lease entered for one year is charged in that year and in no later
   year, while its rent goes on.
"""

import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

RTOL = 1e-6
ATOL = 0.01
PROPERTY_SETTINGS = settings(
    max_examples=25,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
COUNTRIES = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
YEARS = [2019, 2020, 2021, 2025, 2030]
SDLT_RENT_BANDS = [(0, 0), (150_000, 0.01), (5_000_000, 0.02)]


def banded(value, bands):
    """Tax on value under marginal (threshold, rate) bands."""
    tax = np.zeros_like(value, dtype=float)
    for i, (threshold, rate) in enumerate(bands):
        upper = bands[i + 1][0] if i + 1 < len(bands) else np.inf
        tax += rate * np.clip(value - threshold, 0, upper - threshold)
    return tax


def lbtt_rent_bands(year):
    # SSI 2020/24 is in force at 30 April from model year 2020.
    if year >= 2020:
        return [(0, 0), (150_000, 0.01), (2_000_000, 0.02)]
    return [(0, 0), (150_000, 0.01)]


def ltt_rent_bands(year):
    # SI 2020/1618 is in force at 30 April from model year 2021.
    zero_band = 225_000 if year >= 2021 else 150_000
    return [(0, 0), (zero_band, 0.01), (2_000_000, 0.02)]


def net_present_value(rent, half_years):
    """Add up the discounted rent for each year of a term in half years."""
    value = 0.0
    year = 1
    while half_years > 0:
        share_of_year = min(half_years, 2) / 2
        value += rent * share_of_year / 1.035**year
        half_years -= 2
        year += 1
    return value


def situation_for(households, inputs_for):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, household in enumerate(households):
        situation["people"][f"p{i}"] = {"age": {2019: 40}}
        situation["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        situation["households"][f"h{i}"] = {
            "members": [f"p{i}"],
            **inputs_for(household),
        }
    return situation


rents = st.one_of(
    st.sampled_from([0, 40_000, 250_000]),
    st.integers(0, 60_000),
    st.integers(0, 2_000_000),
)
half_year_terms = st.one_of(
    st.just(0), st.integers(1, 12), st.integers(1, 60), st.integers(1, 400)
)
lease = st.fixed_dictionaries(
    {
        "country": st.sampled_from(COUNTRIES),
        "rent": rents,
        "residential_half_years": half_year_terms,
        "non_residential_rent": rents,
        "non_residential_half_years": half_year_terms,
    }
)
LEASES = st.lists(lease, min_size=1, max_size=6)


@PROPERTY_SETTINGS
@given(leases=LEASES, year=st.sampled_from(YEARS))
@example(
    leases=[
        {
            "country": country,
            "rent": 250_000,
            "residential_half_years": 20,
            "non_residential_rent": 250_000,
            "non_residential_half_years": 20,
        }
        for country in COUNTRIES
    ],
    year=2025,
)
def test_lease_rent_matches_bands_and_exemptions(leases, year):
    simulation = Simulation(
        situation=situation_for(
            leases,
            lambda h: {
                "country": {year: h["country"]},
                "rent": {year: h["rent"]},
                "new_residential_lease_term": {year: h["residential_half_years"] / 2},
                "non_residential_rent": {year: h["non_residential_rent"]},
                "new_non_residential_lease_term": {
                    year: h["non_residential_half_years"] / 2
                },
            },
        )
    )

    def calc(variable):
        return np.asarray(simulation.calculate(variable, year), dtype=float)

    def check(actual, expected):
        np.testing.assert_allclose(actual, expected, rtol=RTOL, atol=ATOL)

    country = np.array([h["country"] for h in leases])

    # 1 and 4. Value, which is zero without a lease.
    values = {}
    for kind, rent in (
        ("residential", "rent"),
        ("non_residential", "non_residential_rent"),
    ):
        values[kind] = np.array(
            [net_present_value(h[rent], h[f"{kind}_half_years"]) for h in leases]
        )
        np.testing.assert_allclose(
            calc(f"new_{kind}_lease_rent_net_present_value"),
            values[kind],
            rtol=RTOL,
            atol=ATOL,
        )

    # 2. Residential exemption.
    assert np.all(calc("lbtt_on_residential_property_rent") == 0)
    assert np.all(calc("ltt_on_residential_property_rent") == 0)

    # 3. The bands on the value.
    value = values["non_residential"]
    sdlt = banded(value, SDLT_RENT_BANDS)
    lbtt = np.where(country == "SCOTLAND", banded(value, lbtt_rent_bands(year)), 0)
    ltt = banded(value, ltt_rent_bands(year))
    check(calc("sdlt_on_non_residential_property_rent"), sdlt)
    check(calc("lbtt_on_rent"), lbtt)
    check(calc("ltt_on_rent"), ltt)
    check(calc("land_and_buildings_transaction_tax"), lbtt)
    check(calc("land_transaction_tax"), np.where(country == "WALES", ltt, 0))
    outside_sdlt = np.isin(country, ["SCOTLAND", "WALES"])
    assert np.all(calc("stamp_duty_land_tax")[outside_sdlt] == 0)


@settings(PROPERTY_SETTINGS, max_examples=10)
@given(
    leases=st.lists(
        st.tuples(
            st.sampled_from(COUNTRIES),
            st.integers(50_000, 2_000_000),
            st.integers(8, 50),
        ),
        min_size=1,
        max_size=6,
    )
)
@example(leases=[(country, 250_000, 10) for country in COUNTRIES])
def test_a_lease_is_charged_only_in_the_year_of_its_grant(leases):
    # 5. Every lease here is worth more than its nil band: at least
    # 50,000 x 6.87 = £343,698. The rent carries on; the term does not.
    years = [2025, 2026, 2027]
    simulation = Simulation(
        situation=situation_for(
            leases,
            lambda h: {
                "country": {year: h[0] for year in years},
                "non_residential_rent": {year: h[1] for year in years},
                "new_non_residential_lease_term": {2025: h[2]},
            },
        )
    )
    # Ask for the later years first as well as last, so that no answer depends
    # on which year was worked out first.
    for year in (2027, 2025, 2026, 2027):
        tax = sum(
            np.asarray(simulation.calculate(variable, year), dtype=float)
            for variable in (
                "stamp_duty_land_tax",
                "land_and_buildings_transaction_tax",
                "land_transaction_tax",
            )
        )
        if year == 2025:
            assert np.all(tax > 0)
        else:
            assert np.all(tax == 0), year
