"""A pensioner's Council Tax Reduction child amounts and tariff income.

Under their pensioner schemes, councils add an amount for each child or young
person in the family and, in Wales, a family premium (SI 2012/2885 Sch 1 para
6(1)(b)-(c) and Sch 2 paras 2-3; WSI 2013/3029 Sch 1 para 1(1)(b)-(c) and Sch
2 paras 2-3; SSI 2012/319 reg 20(b) and Sch 1 para 3). For 2018-19 to 2024-25
the Secretary of State limited England's child amounts to two unless a Child
Tax Credit award included more (SI 2017/1305 reg 7; SI 2025/39 reg 5(2)).
Councils treat a pensioner's capital as a weekly income of £1 for each £500,
or part of £500, over £10,000 (SI 2012/2885 Sch 1 para 37; WSI 2013/3029 Sch
1 para 31; SSI 2012/319 reg 27(2)), except on the Pension Credit routes. The
Secretary of State and Welsh Ministers count the excess up to £16,000; the
Scottish Ministers set no ceiling. council_tax_reduction_tariff_income
carries that pensioner tariff, and also the Welsh and Scottish working-age
tariffs, which these tests do not recompute.

Each invariant holds on a fixed route and status. The generated families
claim no Universal Credit, so neither capital nor a child can move a family
between the pensioner and working-age schemes, and the first invariant's
pensioners claim no Pension Credit, so capital cannot move them onto a
Pension Credit route. Off those routes both can move. For a
savings-credit-only pensioner, councils use the Secretary of State's
assessment, which includes Pension Credit's deemed income from capital, so
capital can raise their applicable income. A mixed-age couple who gain a
child, and so start to receive Universal Credit, move to the working-age
scheme, whose applicable amount can be lower.

1. For a pensioner off Pension Credit, tariff income is 52 times £1 for each
   £500, or part of £500, of capital above £10,000 (up to £16,000 in England
   and Wales), and it never falls as capital rises. Capital changes nothing
   else in the applicable income, and the award never rises with capital.
   Councils give no award where capital exceeds £16,000 (SI 2012/2885 reg
   11(2); WSI 2013/3029 reg 30; SSI 2012/319 reg 40), so Scotland's uncapped
   tariff changes no award.
2. For a family that claims no Universal Credit, adding a dependent child
   never lowers the applicable amount. For a pensioner, councils add 52 times
   the scheme's weekly rate for each extra child they count. In England from
   2018-19 to 2024-25, they count up to two children, or more where a Child
   Tax Credit award includes individual elements for more. In Wales, councils
   also add the family premium with the first child. The generated families
   report no Child Tax Credit, so none has an award.
3. A pensioner with no child and capital up to £10,000 gets no child amount,
   family premium or tariff income, and a working-age family gets no child
   amount or family premium under the pensioner rules. For the comparison
   households, their applicable amount and applicable income match main,
   except that a working-age family's income leaves out Child Benefit (#3160).
   We exclude lone parents where Schedule 7 changes their earnings disregard.
   Their awards match main too, except that leaving out Child Benefit changes
   lone parents' awards in Merton, Kingston and Westminster, that Merton counts
   tariff income (#3161), that Merton, Kingston, Newham and Westminster add
   their own amount for the lone parent's child (#3225), which also raises the
   applicable amount, and that Scottish and Welsh working-age families take
   theirs from the working-age route
   (council_tax_reduction_devolved_working_age). An English working-age
   family's applicable income leaves tariff income out, because its local
   scheme sets its own.
   test_matches_origin_main_on_unchanged_households checks that against values
   computed on main and, for those awards, by hand.
"""

import math

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

AUTHORITIES = {"ENGLAND": "MAIDSTONE", "SCOTLAND": "GLASGOW_CITY", "WALES": "CARDIFF"}
# Weekly child or young person amounts and family premiums, from the
# parameter files' sources.
CHILD_AMOUNT = {
    ("ENGLAND", 2019): 66.90,
    ("ENGLAND", 2021): 68.60,
    ("ENGLAND", 2024): 83.24,
    ("ENGLAND", 2025): 84.66,
    ("ENGLAND", 2026): 87.88,
    ("WALES", 2019): 66.90,
    ("WALES", 2021): 66.90,
    ("WALES", 2024): 83.24,
    ("WALES", 2025): 84.66,
    ("WALES", 2026): 87.88,
    ("SCOTLAND", 2019): 83.63,
    ("SCOTLAND", 2021): 85.75,
    ("SCOTLAND", 2024): 104.05,
    ("SCOTLAND", 2025): 105.85,
    ("SCOTLAND", 2026): 109.85,
}
WELSH_FAMILY_PREMIUM = {2019: 17.45, 2021: 17.45, 2024: 19.15, 2025: 19.48, 2026: 20.22}
YEARS = (2019, 2021, 2024, 2025, 2026)
OUTPUTS = (
    "council_tax_reduction_pensioner",
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction_applicable_income",
    "council_tax_reduction_pensioner_child_amounts",
    "council_tax_reduction_pensioner_family_premium",
    "council_tax_reduction_tariff_income",
    "council_tax_benefit",
)
SETTINGS = settings(
    max_examples=5,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


def situation(households, year):
    """Build one benefit unit and household for each specification in one
    simulation."""
    data = {"people": {}, "benunits": {}, "households": {}}
    for index, spec in enumerate(households):
        members = []
        adults = [spec["age"]]
        if spec.get("partner_age") is not None:
            adults.append(spec["partner_age"])
        for number, age in enumerate(adults):
            name = f"adult_{index}_{number}"
            income = "state_pension" if age >= 67 else "employment_income"
            data["people"][name] = {
                "age": {year: age},
                income: {year: spec["income"] if number == 0 else 0},
            }
            members.append(name)
        for number, age in enumerate(spec.get("children", ())):
            name = f"child_{index}_{number}"
            data["people"][name] = {"age": {year: age}}
            members.append(name)
        data["benunits"][f"family_{index}"] = {
            "members": members,
            "would_claim_pc": {year: spec.get("claims_pc", False)},
            "would_claim_uc": {year: False},
        }
        data["households"][f"home_{index}"] = {
            "members": members,
            "country": {year: spec["country"]},
            "local_authority": {
                year: spec.get("local_authority") or AUTHORITIES[spec["country"]]
            },
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "council_tax": {year: 2_000},
            "savings": {year: spec["savings"]},
        }
    return data


def calculate(households, year, names=OUTPUTS):
    simulation = Simulation(situation=situation(households, year))
    return {name: np.asarray(simulation.calculate(name, year)) for name in names}


def tariff(capital, country):
    # The Secretary of State and the Welsh Ministers count the excess "not
    # exceeding £16,000"; the Scottish Ministers set no ceiling in reg 27(2).
    counted = capital if country == "SCOTLAND" else min(capital, 16_000)
    return 52 * math.ceil(max(0, counted - 10_000) / 500)


countries = st.sampled_from(sorted(AUTHORITIES))
pensioner = st.fixed_dictionaries(
    {
        "country": countries,
        "age": st.integers(70, 95),
        "partner_age": st.one_of(st.none(), st.integers(68, 95)),
        "children": st.lists(st.integers(0, 15), max_size=3),
        "income": st.integers(0, 30_000),
        "savings": st.integers(0, 10_000),
    }
)
family = st.fixed_dictionaries(
    {
        "country": countries,
        "age": st.one_of(st.integers(25, 60), st.integers(70, 95)),
        "partner_age": st.one_of(st.none(), st.integers(25, 60), st.integers(70, 95)),
        "children": st.lists(st.integers(0, 15), max_size=3),
        "income": st.integers(0, 30_000),
        "savings": st.integers(0, 20_000),
        "claims_pc": st.booleans(),
    }
)


@SETTINGS
@given(
    base=pensioner,
    capitals=st.lists(st.integers(0, 30_000), min_size=2, max_size=6).map(sorted),
    year=st.sampled_from(YEARS),
)
def test_tariff_income_is_the_tariff_and_never_falls_as_capital_rises(
    base, capitals, year
):
    households = [dict(base, savings=capital) for capital in capitals]
    result = calculate(households, year)
    assert result["council_tax_reduction_pensioner"].all()
    tariffs = result["council_tax_reduction_tariff_income"]
    np.testing.assert_allclose(
        tariffs, [tariff(c, base["country"]) for c in capitals], atol=0.01
    )
    assert (np.diff(tariffs) >= 0).all()
    # As capital rises, the model changes only the tariff income within the
    # applicable income.
    other_income = result["council_tax_reduction_applicable_income"] - tariffs
    np.testing.assert_allclose(other_income, other_income[0], atol=0.01)
    assert (np.diff(result["council_tax_benefit"]) <= 0.01).all()
    # Councils give no award where capital exceeds £16,000, so Scotland's
    # uncapped tariff changes no award.
    over_limit = np.asarray(capitals) > 16_000
    assert (result["council_tax_benefit"][over_limit] <= 0.01).all()


@SETTINGS
@given(
    households=st.lists(family, min_size=1, max_size=6),
    child_age=st.integers(0, 15),
    year=st.sampled_from(YEARS),
)
def test_adding_a_dependent_child_never_lowers_the_applicable_amount(
    households, child_age, year
):
    with_child = [
        dict(spec, children=[*spec["children"], child_age]) for spec in households
    ]
    before = calculate(households, year)
    after = calculate(with_child, year)
    rise = (
        after["council_tax_reduction_applicable_amount"]
        - before["council_tax_reduction_applicable_amount"]
    )
    assert (rise >= -0.01).all()
    for index, spec in enumerate(households):
        if not before["council_tax_reduction_pensioner"][index]:
            assert after["council_tax_reduction_pensioner_child_amounts"][index] == 0
            continue
        children = len(spec["children"])
        counted = (
            min(children + 1, 2) - min(children, 2)
            if spec["country"] == "ENGLAND" and 2018 <= year <= 2024
            else 1
        )
        expected = 52 * counted * CHILD_AMOUNT[(spec["country"], year)]
        if spec["country"] == "WALES" and children == 0:
            expected += 52 * WELSH_FAMILY_PREMIUM[year]
        added = (
            after["council_tax_reduction_pensioner_child_amounts"][index]
            + after["council_tax_reduction_pensioner_family_premium"][index]
            - before["council_tax_reduction_pensioner_child_amounts"][index]
            - before["council_tax_reduction_pensioner_family_premium"][index]
        )
        assert added == pytest.approx(expected, abs=0.01)


@SETTINGS
@given(households=st.lists(family, min_size=1, max_size=8), year=st.sampled_from(YEARS))
def test_no_new_amounts_without_a_child_or_capital_over_10000_or_at_working_age(
    households, year
):
    result = calculate(households, year)
    pensioner = result["council_tax_reduction_pensioner"]
    for index, spec in enumerate(households):
        child_amounts = result["council_tax_reduction_pensioner_child_amounts"][index]
        premium = result["council_tax_reduction_pensioner_family_premium"][index]
        tariff_income = result["council_tax_reduction_tariff_income"][index]
        if not pensioner[index]:
            assert child_amounts == premium == 0
            if spec["country"] == "ENGLAND":
                assert tariff_income == 0
            continue
        if not spec["children"]:
            assert child_amounts == premium == 0
        if spec["savings"] <= 10_000:
            assert tariff_income == 0


def test_northern_ireland_gets_no_new_amounts():
    spec = {
        "country": "NORTHERN_IRELAND",
        "local_authority": "BELFAST",
        "age": 72,
        "children": [10],
        "income": 12_000,
        "savings": 16_000,
    }
    result = calculate([spec], 2026)
    assert result["council_tax_reduction_pensioner_child_amounts"][0] == 0
    assert result["council_tax_reduction_pensioner_family_premium"][0] == 0
    assert result["council_tax_reduction_tariff_income"][0] == 0


# Pensioners with no child and capital up to £10,000, and working-age
# families with and without children and capital in each nation.
UNCHANGED_HOUSEHOLDS = [
    spec
    for country in sorted(AUTHORITIES)
    for spec in (
        {"country": country, "age": 72, "income": 12_000, "savings": 0},
        {
            "country": country,
            "age": 80,
            "partner_age": 75,
            "income": 18_000,
            "savings": 10_000,
        },
        {
            "country": country,
            "age": 70,
            "income": 9_000,
            "savings": 9_999,
            "claims_pc": True,
        },
        {
            "country": country,
            "age": 40,
            "children": [7],
            "income": 15_000,
            "savings": 12_000,
        },
        {
            "country": country,
            "age": 35,
            "partner_age": 33,
            "children": [3, 9],
            "income": 25_000,
            "savings": 16_000,
        },
        {"country": country, "age": 25, "income": 9_000, "savings": 8_000},
    )
]


def unchanged_lone_parents(year):
    # The model applies the £25 weekly disregard in Schedule 7 para 5
    # from 2023–24 in Newham and 2025–26 in Merton and Kingston.
    authorities = []
    if year < 2025:
        authorities.extend(["MERTON", "KINGSTON_UPON_THAMES"])
    if year < 2023:
        authorities.append("NEWHAM")
    return [
        {
            "country": "ENGLAND",
            "local_authority": authority,
            "age": 40,
            "children": [7],
            "income": 12_000,
            "savings": 14_000,
        }
        for authority in [*authorities, "WESTMINSTER", "OXFORD"]
    ]


DIFFERENTIAL_OUTPUTS = (
    "council_tax_reduction_applicable_amount",
    "council_tax_reduction_applicable_income",
    "council_tax_benefit",
)
# Main at 9dd44e142, for UNCHANGED_HOUSEHOLDS then unchanged_lone_parents:
# applicable amount, applicable income and council_tax_benefit. In Scotland
# and Wales the working-age families with savings of 12,000, 16,000 and 8,000
# have working-age tariff income of 1 a week for each 250, or part, over
# 6,000: 24 * 52 = 1,248, 40 * 52 = 2,080 and 8 * 52 = 416 a year. Their awards
# come from the working-age route, which sets its own amount and income: 2,000
# less 20% of the excess of net earnings after the earnings disregard, plus that
# tariff income, over the personal allowance and child amounts. For example, the
# Welsh family with savings of 8,000 in 2026 has 9,000 - 5 * 52 + 416 = 9,156
# against 101.85 * 52 = 5,296.20, so an award of 1,228.04.
#
# The rows for working-age families with children leave out Child Benefit,
# which main counted (#3160): 52 times 20.70 in 2019, 25.60 in 2024 and 27.05 in
# 2026 for one child, plus 52 times 13.70, 16.95 and 17.90 for the second. That
# lifts the lone parents' awards in Kingston and Westminster. Oxford's band
# already left it out.
#
# The lone parents in Merton, Kingston, Newham and Westminster have their
# council's amount for one child, which main left out (#3225): 52 x 66.90 =
# 3,478.80 in 2019, 52 x 83.24 = 4,328.48 in 2024 and 52 x 87.88 = 4,569.76 in
# 2026. Their 14,000 of savings adds (14,000 - 6,000) / 250 = 32 a week, 1,664 a
# year, of tariff income, which main left out in Merton (#3161). In 2019 the
# award is 2,000 - 20% x (11,595.84 + 1,664 - 7,280) = 804.03, and in Newham,
# which pays up to 90%, 1,800 - 1,195.97 = 604.03. In 2024 it is 2,000 - 20% x
# (12,000 + 1,664 - 9,034.48) = 1,074.10. In 2026 in Westminster it is 2,000 -
# 20% x (12,000 + 1,664 - 9,538.36) = 1,174.87.
#
# Three 2019 Scottish rows use 2019-20's Scottish limits, which main lacked;
# the notes beside them give the arithmetic.
ORIGIN_MAIN = {
    2019: [
        (9_412, 12_000, 1_482.4),
        (14_071.2, 17_150, 1_384.24),
        (9_412, 9_592.34, 1_963.93),
        (3_801.2, 13_735.84, 0),
        (5_972.2, 20_785.84, 0),
        (3_801.2, 8_955.84, 0),
        (9_412, 12_000, 1_482.4),
        # Scottish taxpayers pay 19% on the first 2,049 of taxable income in
        # 2019-20 and 20% up to 12,444 (S5M-15879), where main used 2018-19's
        # 2,000 and 12,150. This couple's 5,500 of taxable income pays 19%
        # rather than 20% on 49 more, so the tax falls by 0.49 and the award
        # by 20% of that.
        (14_071.2, 17_170.49, 1_380.14),
        (9_412, 9_592.34, 1_963.93),
        # The same 0.49 on this parent's 2,500 of taxable income.
        (3_801.2, 15_004.33, 889.13),
        # The Scottish couple on 25,000 of pay. The Marriage Allowance comes
        # off the tax at Step 6, so taxable income stays 12,500 and its last
        # 56 reach the 21% band from 12,444: 389.31 + 2,079 + 11.76 - 250 =
        # 2,230.07 of tax. At 2018-19's limits the tax was 2,233.50, so income
        # rises by 3.43 and the award falls by 20% of that. With the allowance
        # off taxable income the tax would be 2,229.51.
        (5_972.2, 22_885.77, 460.79),
        (3_801.2, 9_371.84, 937.87),
        (9_412, 12_000, 1_482.4),
        (14_071.2, 17_150, 1_384.24),
        (9_412, 9_592.34, 1_963.93),
        (3_801.2, 14_983.84, 950.63),
        (5_972.2, 22_865.84, 376.27),
        (3_801.2, 9_371.84, 987.79),
        (7_280, 11_595.84, 804.03),
        (7_280, 11_595.84, 804.03),
        (7_280, 11_595.84, 604.03),
        (7_280, 11_595.84, 804.03),
        (3_801.2, 11_595.84, 2_000),
    ],
    2024: [
        (12_230.4, 12_000, 2_000),
        (18_304, 17_166, 2_000),
        (12_230.4, 0, 2_000),
        (4_706, 14_319.6, 0),
        (7_397, 21_771.6, 0),
        (4_706, 9_000, 0),
        (12_230.4, 12_000, 2_000),
        (18_304, 17_189.06, 2_000),
        (12_230.4, 0, 2_000),
        (4_706, 15_590.66, 1_165.19),
        (7_397, 23_874.66, 972.71),
        (4_706, 9_416, 1_110),
        (12_230.4, 12_000, 2_000),
        (18_304, 17_166, 2_000),
        (12_230.4, 0, 2_000),
        (4_706, 15_567.6, 1_214.42),
        (7_397, 23_851.6, 839.31),
        (4_706, 9_416, 1_171.88),
        (9_034.48, 12_000, 1_074.1),
        (9_034.48, 12_000, 1_074.1),
        (9_034.48, 12_000, 1_074.1),
        (4_706, 12_000, 2_000),
    ],
    2026: [
        (13_312, 12_000, 2_000),
        (19_934.2, 17_166, 2_000),
        (12_376, 0, 2_000),
        (4_968.6, 14_319.6, 0),
        (7_807.8, 21_771.6, 0),
        (4_968.6, 9_000, 0),
        (13_312, 12_000, 2_000),
        (19_934.2, 17_205.67, 2_000),
        (13_312, 0, 2_000),
        (4_968.6, 15_591.9, 1_277.78),
        (7_807.8, 23_891.27, 1_172.19),
        (4_968.6, 9_416, 1_162.52),
        (13_312, 12_000, 2_000),
        (19_934.2, 17_166, 2_000),
        (13_312, 0, 2_000),
        (4_968.6, 15_567.6, 1_329.96),
        (7_807.8, 23_851.6, 1_034.31),
        (4_968.6, 9_416, 1_228.04),
        (9_538.36, 12_000, 1_174.87),
        (4_968.6, 12_000, 2_000),
    ],
}


@pytest.mark.parametrize("year", sorted(ORIGIN_MAIN))
def test_matches_origin_main_on_unchanged_households(year):
    households = UNCHANGED_HOUSEHOLDS + unchanged_lone_parents(year)
    result = calculate(households, year, DIFFERENTIAL_OUTPUTS)
    observed = np.stack([result[name] for name in DIFFERENTIAL_OUTPUTS], axis=1)
    np.testing.assert_allclose(observed, ORIGIN_MAIN[year], atol=0.01, rtol=0)
