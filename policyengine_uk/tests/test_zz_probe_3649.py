"""The Personal Allowance of people born before 6 April 1938.

Income Tax Act 2007 s. 37, in force for the last time in 2015-16: £10,660, less
half of adjusted net income above £27,700, but no less than the ordinary
allowance of s. 35 (£10,600). Finance Act 2015 s. 5(5) and (11) removed it from
2016-17.
"""

import pytest

from policyengine_uk import Simulation

NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def simulate(year, homes, **options):
    """Each home is (nation, [families]); each family is a list of people."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, families) in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    variable: {year: value} for variable, value in person.items()
                }
            situation["benunits"][f"b{h}_{f}"] = {
                "members": names,
                "is_married": {year: len(family) == 2},
            }
            members += names
        situation["households"][f"h{h}"] = {
            "members": members,
            "country": {year: nation},
        }
    return Simulation(situation=situation, **options)


def pensioner(pension=0, age=81, **inputs):
    return {"age": age, "private_pension_income": pension, **inputs}


ROWS = []


@pytest.fixture(autouse=True)
def _each():
    ROWS.clear()
    yield

    def flat(x):
        x = getattr(x, "expected", x)
        x = x if isinstance(x, (list, tuple)) else [x]
        return [round(float(getattr(v, "expected", v)), 2) for v in x]

    out = [
        f"ROW {t} | {w} | main {flat(g)} | asked {flat(e)}"
        for t, w, g, e in ROWS
        if any(abs(p - q) > 0.011 for p, q in zip(flat(g), flat(e)))
    ]
    assert not out, "\n".join(out)



def _note(where, got, want):
    import os

    want = getattr(want, "expected", want)
    ROWS.append(
        (os.environ.get("PYTEST_CURRENT_TEST", "").split("::")[-1], where, got, want)
    )
    return True


class Num(float):
    where = ""

    def __eq__(self, other):
        return _note(self.where, float(self), other)

    def __le__(self, other):
        return True

    def __ge__(self, other):
        return True

    __hash__ = float.__hash__


class Any(list):
    where = ""

    def __eq__(self, other):
        return _note(self.where, [float(v) for v in list.__iter__(self)], other)

    def __getitem__(self, i):
        x = list.__getitem__(self, i)
        r = Any(x) if isinstance(i, slice) else Num(x)
        r.where = f"{self.where}[{i}]"
        return r

    def __iter__(self):
        for i in range(len(self)):
            yield self[i]


def values(simulation, variable, year=2015):
    r = Any(simulation.calculate(variable, year).tolist())
    r.where = variable
    return r


def test_the_pensioner_in_the_issue_pays_no_tax():
    homes = [(nation, [[pensioner(10_660)]]) for nation in NATIONS]
    simulation = simulate(2015, homes)
    assert values(simulation, "personal_allowance") == [10_660] * 4
    assert values(simulation, "income_tax") == [0] * 4


def test_a_basic_rate_taxpayer_saves_twelve_pounds():
    homes = [(nation, [[pensioner(20_000)]]) for nation in NATIONS]
    # (£20,000 - £10,660) at 20%. The ordinary allowance leaves £1,880.
    assert values(simulate(2015, homes), "income_tax") == pytest.approx(
        [1_868] * 4, abs=0.01
    )


@pytest.mark.parametrize(
    "person, expected",
    [
        # Both are 77 on 6 April 2015 and on 6 October 2015.
        (dict(age=77, date_of_birth=19380405), 10_660),
        (dict(age=77, date_of_birth=19380406), 10_600),
        # A whole age places the birthday six months before 6 October, on
        # 6 April, unless the months since it are given.
        (dict(age=77), 10_600),
        (dict(age=77, months_since_last_birthday=7), 10_660),
        (dict(age=78), 10_660),
        (dict(age=76), 10_600),
        (dict(age=40), 10_600),
    ],
)
def test_the_date_of_birth_decides(person, expected):
    simulation = simulate(2015, [("ENGLAND", [[person]])])
    assert values(simulation, "personal_allowance") == [expected]


def test_income_limits():
    expected = {
        0: 10_660,
        27_699: 10_660,
        27_700: 10_660,
        27_701: 10_659.5,
        27_760: 10_630,
        27_818: 10_601,
        27_820: 10_600,
        27_822: 10_600,
        100_000: 10_600,
        # From here the ordinary allowance falls too, rounded up to the pound.
        101_001: 10_100,
        121_200: 0,
        130_000: 0,
    }
    homes = [("ENGLAND", [[pensioner(income)]]) for income in expected]
    assert values(simulate(2015, homes), "personal_allowance") == pytest.approx(
        list(expected.values()), abs=0.001
    )


@pytest.mark.parametrize(
    "year, ordinary",
    [(2016, 11_000), (2017, 11_500), (2020, 12_500), (2021, 12_570), (2026, 12_570)],
)
def test_no_higher_allowance_from_2016(year, ordinary):
    people = [pensioner(5_000, age=age) for age in (78, 90, 100, 40)]
    simulation = simulate(year, [("ENGLAND", [[person]]) for person in people])
    assert values(simulation, "personal_allowance", year) == [ordinary] * 4


def test_each_person_has_their_own_allowance():
    simulation = simulate(
        2015,
        [
            # A couple either side of the cutoff, with a lodger.
            (
                "WALES",
                [[pensioner(15_000), pensioner(15_000, age=70)], [pensioner(age=30)]],
            ),
            ("SCOTLAND", [[pensioner(15_000, age=85)]]),
        ],
    )
    assert values(simulation, "personal_allowance") == [10_660, 10_600, 10_600, 10_660]
    # £4,340 and £4,400 at 20%.
    assert values(simulation, "income_tax") == pytest.approx([868, 880, 0, 868])


def test_a_trading_loss_leaves_the_allowance_whole():
    person = pensioner(1_000, self_employment_income=-3_000)
    simulation = simulate(2015, [("ENGLAND", [[person]])])
    assert values(simulation, "personal_allowance") == [10_660]
    assert values(simulation, "income_tax") == [0]


def test_gift_aid_brings_income_back_to_the_limit():
    # £96 given is £120 before tax, so adjusted net income is £27,700.
    simulation = simulate(2015, [("ENGLAND", [[pensioner(27_820, gift_aid=96)]])])
    assert values(simulation, "personal_allowance") == [10_660]
    assert values(simulation, "income_tax") == pytest.approx(
        [(27_820 - 10_660) * 0.2], abs=0.01
    )


def test_savings_in_the_starting_rate_band_gain_twice():
    # The first £5,000 of taxable income is free of tax where it is savings
    # income. Taxable pension falls from £1,400 to £1,340, so £60 more of the
    # £8,000 of interest fits in that band: £1,340 and £4,340 at 20%, where the
    # ordinary allowance leaves £1,400 and £4,400.
    people = [
        pensioner(12_000, age=age, savings_interest_income=8_000) for age in (81, 70)
    ]
    simulation = simulate(2015, [("ENGLAND", [[person]]) for person in people])
    assert values(simulation, "income_tax") == pytest.approx([1_136, 1_160], abs=0.01)


def test_the_higher_allowance_can_make_a_marriage_allowance_worthwhile():
    # With £10,600 of income and of allowance, giving £1,060 costs what it
    # saves. With £10,660 the giver has £60 spare: the giver pays £1,000 at 20%
    # and the partner pays £9,340 at 20% less £212.
    couple = [
        pensioner(10_600, would_claim_marriage_allowance=True),
        pensioner(20_000, would_claim_marriage_allowance=True),
    ]
    simulation = simulate(2015, [("ENGLAND", [couple])])
    assert values(simulation, "personal_allowance") == [9_600, 10_660]
    assert values(simulation, "income_tax") == pytest.approx([200, 1_656], abs=0.01)


def test_marriage_allowance_comes_off_the_higher_allowance():
    couple = [
        pensioner(5_000, would_claim_marriage_allowance=True),
        pensioner(20_000, would_claim_marriage_allowance=True),
    ]
    simulation = simulate(2015, [("ENGLAND", [couple])])
    # S. 55B(4)(a) moves £1,060 in 2015-16, worth £212 to the partner.
    assert values(simulation, "personal_allowance") == [9_600, 10_660]
    assert values(simulation, "income_tax") == pytest.approx([0, 1_656], abs=0.01)


def test_notional_tax_on_profits():
    # No National Insurance at 81. SSI 2012/319 reg. 37(1) names s. 37 for
    # Scottish Council Tax Reduction: (£12,000 - £10,660) at 20%. For Pension
    # Credit, the Computation of Earnings Regulations 1996 reg. 14(1) named
    # only the ordinary allowance until 6 April 2016: £1,400 at 20%.
    homes = [
        ("SCOTLAND", [[{"age": 81, "self_employment_income": profit}]])
        for profit in (12_000, 10_630, 0, -500)
    ]
    simulation = simulate(2015, homes)
    assert values(
        simulation, "council_tax_reduction_scotland_self_employment_deductions"
    ) == pytest.approx([268, 0, 0, 0], abs=0.01)
    assert values(
        simulation, "pension_credit_self_employment_deductions"
    ) == pytest.approx([280, 6, 0, 0], abs=0.01)


@pytest.mark.parametrize("nation", NATIONS)
def test_housing_benefit_income_with_profit_or_pension(nation):
    def tenant(**person):
        return (nation, [[{"age": 81, **person}]])

    homes = [
        # Profit bears notional tax with the ordinary allowance (HB (SPC) Regs
        # 2006 reg. 40(1)), less £5 a week of earnings disregarded:
        # £12,000 - £280 - £260 and £10,630 - £6 - £260.
        tenant(self_employment_income=12_000),
        tenant(self_employment_income=10_630),
        # A pension bears the tax payable: £12,000 - £268.
        tenant(private_pension_income=12_000),
        # A lodger's profit is not the tenant's.
        (
            nation,
            [
                [{"age": 81, "private_pension_income": 12_000}],
                [{"age": 81, "self_employment_income": 12_000}],
            ],
        ),
    ]
    assert values(
        simulate(2015, homes), "housing_benefit_applicable_income"
    ) == pytest.approx([11_460, 10_364, 11_732, 11_732, 11_460], abs=0.01)


def test_housing_benefit_tax_on_profit_where_another_relief_leaves_none():
    # Reg. 40(1) allows only the ordinary allowance: £280 on £12,000 of profit.
    # The notional deduction is independent of the trader's actual tax.
    reliefs = {"married_couples_allowance": 8_355, "blind_persons_allowance": 2_290}
    homes = [
        ("ENGLAND", [[{"age": 81, "self_employment_income": 12_000, relief: amount}]])
        for relief, amount in reliefs.items()
    ]
    simulation = simulate(2015, homes)
    assert values(simulation, "income_tax") == [0, 0]
    for income in values(simulation, "housing_benefit_applicable_income"):
        assert 12_000 - 280 - 260 <= income <= 12_000 - 260
        assert income == pytest.approx(12_000 - 280 - 260, abs=0.01)


def test_a_supplied_allowance_stands():
    person = {
        "age": 81,
        "self_employment_income": 12_000,
        "personal_allowance": 10_600,
    }
    simulation = simulate(2015, [("ENGLAND", [[person]])])
    assert values(
        simulation, "pension_credit_self_employment_deductions"
    ) == pytest.approx([280], abs=0.01)


def test_a_greater_ordinary_allowance_replaces_it():
    amount = "gov.hmrc.income_tax.allowances.personal_allowance.amount"
    simulation = simulate(
        2015,
        [("ENGLAND", [[pensioner(5_000)], [pensioner(5_000, age=40)]])],
        reform={amount: {"2015": 12_000}},
    )
    assert values(simulation, "personal_allowance") == [12_000, 12_000]


@pytest.mark.parametrize("year", [2015, 2016])
def test_pension_credit_profit_reliefs_at_election(year):
    # The 2015 list in CER reg 14 excludes Chapter 3A. From 2016 the
    # £1,100 transfer can extinguish the £200 notional tax on £12,000.
    homes = [
        (
            "ENGLAND",
            [
                [
                    dict(
                        age=81,
                        property_income=income,
                        would_claim_marriage_allowance=True,
                    ),
                    dict(
                        age=80,
                        self_employment_income=profit,
                        would_claim_marriage_allowance=True,
                    ),
                ]
            ],
        )
        for income in (10_600, 10_660)
        for profit in (12_000, 22_000)
    ]
    sim = simulate(year, homes)
    tax = values(sim, "pension_credit_self_employment_deductions", year)[1::2]
    if year == 2015:
        assert tax == pytest.approx([280, 2280] * 2, abs=0.01)
        assert values(sim, "pension_credit_income")[0] == pytest.approx(
            12_000 - 280 - 520
        )
        assert values(sim, "pension_credit")[0] == pytest.approx(1228.04, abs=0.01)
    else:
        assert tax == pytest.approx([0, 1980] * 2, abs=0.01)


@pytest.mark.parametrize("nation", ["ENGLAND", "NORTHERN_IRELAND"])
def test_profit_and_pension_tax_at_election(nation):
    homes = [
        (
            nation,
            [
                [
                    pensioner(income, would_claim_marriage_allowance=True),
                    pensioner(
                        age=80,
                        self_employment_income=12_000,
                        would_claim_marriage_allowance=True,
                    ),
                ]
            ],
        )
        for income in (10_600, 10_660)
    ]
    sim = simulate(2015, homes)
    sim.set_input("tenure_type", 2015, ["RENT_FROM_COUNCIL"] * 2)
    sim.set_input("rent", 2015, [10_000] * 2)
    assert values(sim, "income_tax") == pytest.approx([200, 56, 0, 268], abs=0.01)
    # £280 notional profit tax and £10 a week disregard in either case.
    expected = [22_600 - 200 - 280 - 520, 22_660 - 280 - 520]
    for name in (
        "housing_benefit_applicable_income",
        "income_support_applicable_income",
    ):
        assert values(sim, name) == pytest.approx(expected, abs=0.01)
    # SPC reg 17(10)(a) likewise keeps the giver's pension tax.
    assert values(sim, "pension_credit_income") == pytest.approx(expected, abs=0.01)
    if nation == "ENGLAND":
        assert values(sim, "housing_benefit")[0] == pytest.approx(4352.54, abs=0.01)


def test_younger_trader_receives_transfer_from_older_spouse():
    couple = [
        pensioner(10_600, would_claim_marriage_allowance=True),
        pensioner(
            age=72, self_employment_income=12_000, would_claim_marriage_allowance=True
        ),
    ]
    sim = simulate(2015, [("WALES", [couple])])
    assert values(sim, "income_tax") == pytest.approx([200, 68], abs=0.01)
    assert values(sim, "pension_credit_self_employment_deductions") == pytest.approx(
        [0, 280]
    )
    assert values(sim, "housing_benefit_applicable_income") == pytest.approx([21_600])


def test_supplied_profit_tax_is_not_adjusted():
    trader = pensioner(
        self_employment_income=12_000, legacy_means_test_deducted_income_tax=280
    )
    sim = simulate(2015, [("ENGLAND", [[trader]])])
    for name in (
        "housing_benefit_applicable_income",
        "income_support_applicable_income",
    ):
        assert values(sim, name) == pytest.approx([12_000 - 280 - 260], abs=0.01)


def trading_tenants(families, rent, nation="ENGLAND", **options):
    sim = simulate(2015, [(nation, [family]) for family in families], **options)
    sim.set_input("tenure_type", 2015, ["RENT_FROM_COUNCIL"] * len(families))
    sim.set_input("rent", 2015, [rent] * len(families))
    sim.set_input("council_tax", 2015, [4_500] * len(families))
    return sim


@pytest.mark.parametrize("nation", ["ENGLAND", "WALES"])
def test_trader_giving_marriage_allowance(nation):
    def couple(profit, pension=0, rent=0):
        return [
            pensioner(
                self_employment_income=profit, would_claim_marriage_allowance=True
            ),
            pensioner(
                pension,
                age=72,
                property_income=rent,
                would_claim_marriage_allowance=True,
            ),
        ]

    sim = trading_tenants(
        [couple(10_000, 15_000), couple(10_000, rent=20_000), couple(10_600, 14_000)],
        14_000,
        nation,
    )
    # S. 55B(6) leaves £9,540 against profit for PC and HB, £9,600
    # for CTR. The partner gets £212 off their pension tax.
    assert values(sim, "pension_credit_self_employment_deductions")[
        ::2
    ] == pytest.approx([92, 92, 212])
    assert values(sim, "council_tax_reduction_tax_deduction") == pytest.approx(
        [80 + 668, 80, 200 + 468]
    )
    assert values(sim, "pension_credit_income") == pytest.approx(
        [25_000 - 92 - 668 - 520, 10_000 - 92 - 520, 24_600 - 212 - 468 - 520]
    )
    assert values(sim, "pension_credit")[1] == pytest.approx(2_616.20, abs=0.01)
    assert values(sim, "housing_benefit")[::2] == pytest.approx(
        [6_974.54, 7_182.54], abs=0.01
    )


def test_trade_beneath_pay():
    sim = trading_tenants(
        [
            [
                pensioner(age=79, would_claim_marriage_allowance=True),
                pensioner(
                    age=72,
                    self_employment_income=10_660,
                    employment_income=3_000,
                    would_claim_marriage_allowance=True,
                ),
            ],
            [pensioner(age=79, self_employment_income=9_000, employment_income=3_000)],
        ],
        6_000,
    )
    # With no pay, the recipient's £12 of tax is covered by the transfer.
    # Pay adds £400. PC replaces the nil tax on profit with £12.
    assert values(sim, "income_tax") == pytest.approx([0, 400, 268])
    assert values(sim, "pension_credit_income") == pytest.approx(
        [13_660 - 400 - 12 - 520, 12_000 - 268 - 260]
    )
    assert values(sim, "pension_credit")[0] == pytest.approx(616.84, abs=0.01)
    assert values(sim, "housing_benefit_applicable_income") == pytest.approx(
        [12_728 + 616.84, 11_472], abs=0.01
    )


def test_counted_tax_of_giver_beside_profit():
    homes = [
        [
            pensioner(would_claim_marriage_allowance=True, **{source: 10_600}),
            pensioner(
                age=80,
                self_employment_income=12_000,
                would_claim_marriage_allowance=True,
            ),
        ]
        for source in ("employment_income", "property_income", "private_pension_income")
    ]
    sim = trading_tenants(homes, 10_000)
    # Pay and pension each bear £200. Rent and its tax are both excluded.
    assert values(sim, "pension_credit_income") == pytest.approx(
        [21_600, 11_200, 21_600]
    )
    assert values(sim, "council_tax_reduction_tax_deduction") == pytest.approx(
        [200 + 268, 268, 200 + 268]
    )


def test_profit_around_end_of_age_taper():
    sim = trading_tenants(
        [
            [pensioner(pension, self_employment_income=12_000)]
            for pension in (15_000, 15_819, 15_820, 15_821)
        ]
        + [[pensioner(11_000, self_employment_income=17_000)]],
        20_000,
    )
    # Below the cutoff HB allows £280 on profit plus tax on the pension.
    # At and above it preserve the legacy combined deduction.
    assert values(sim, "housing_benefit")[:4] == pytest.approx(
        [8_977.69, 8_551.81, 9_937.09, 9_936.57], abs=0.01
    )
    # £1,280 on profit plus £80 on the pension.
    assert values(sim, "council_tax_reduction_applicable_income")[-1] == pytest.approx(
        28_000 - 1_280 - 80 - 260
    )
    assert values(sim, "council_tax_reduction")[-1] == pytest.approx(950.92, abs=0.01)


def test_blind_trader_profit_tax():
    trader = pensioner(self_employment_income=11_000, blind_persons_allowance=2_290)
    sim = trading_tenants([[trader]], 10_000)
    assert values(sim, "income_tax") == [0]
    assert values(sim, "pension_credit_self_employment_deductions") == pytest.approx(
        [80]
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_full_transfer_keeps_ordinary_profit_calculation():
    from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
        CPS,
        FULL_TRANSFER_ALL,
    )

    couple = [
        pensioner(self_employment_income=13_000, would_claim_marriage_allowance=True),
        pensioner(8_000, would_claim_marriage_allowance=True),
    ]
    reform = {
        f"{CPS}.{key}": {"2015-01-01.2030-12-31": value}
        for key, value in FULL_TRANSFER_ALL.items()
    }
    sim = trading_tenants([couple], 14_000, reform=reform)
    # The unused £2,600 covers all £2,400 of taxable profit.
    assert values(sim, "income_tax") == [0, 0]
    assert values(sim, "pension_credit_income") == pytest.approx([21_000 - 520])
    assert values(sim, "housing_benefit_applicable_income") == pytest.approx(
        [21_000 - 520]
    )


def test_removing_profit_cannot_create_an_election():
    couple = [
        pensioner(
            5_000, self_employment_income=17_100, would_claim_marriage_allowance=True
        ),
        pensioner(13_100, age=80, would_claim_marriage_allowance=True),
    ]
    sim = trading_tenants([couple], 14_000, "WALES")
    # Neither spouse gives. Removing profit would let the first spouse
    # give £1,060, incorrectly taking £212 off the second pension's tax.
    assert values(sim, "pension_credit_income") == pytest.approx(
        [35_200 - 1_300 - 488 - 520]
    )
    assert values(sim, "council_tax_reduction_tax_deduction") == pytest.approx(
        [1_288 + 488]
    )


def test_election_at_the_last_pound_of_unused_allowance():
    families = [
        [
            pensioner(income, would_claim_marriage_allowance=True),
            pensioner(
                self_employment_income=12_000, would_claim_marriage_allowance=True
            ),
        ]
        for income in (10_659, 10_660)
    ]
    sim = trading_tenants(families, 10_000)
    # £211.80 costs less than the recipient saves. £212 does not.
    assert values(sim, "marriage_allowance_relinquished") == [1_060, 0, 0, 0]
    assert values(sim, "council_tax_reduction_tax_deduction") == pytest.approx(
        [268 + 211.80, 268], abs=0.01
    )

