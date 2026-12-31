"""Oxford's Council Tax Reduction bands, to the penny, on both income routes.

The table in Part 1 paragraph 9 and Appendix 3 of each year's scheme runs from
one whole penny to the next: in 2025-26, 100% up to 500.00 a week, 75% from
500.01 to 575.00, and so on. A weekly amount is a fifty-second of the yearly
amount, so a penny a week is 52 pence a year.
"""

import pytest

from policyengine_uk import Simulation

COUNCIL_TAX = 1_800
# The top of each band, a week, and the reduction in it and in the next one.
LIMITS = {
    2025: [(500, 1_800, 1_350), (575, 1_350, 900), (650, 900, 450), (700, 450, 0)],
    2026: [(480, 1_800, 1_350), (530, 1_350, 900), (580, 900, 450), (660, 450, 0)],
}
ROUTES = {
    # Paragraphs 14 to 27, without Universal Credit.
    "council_tax_reduction_applicable_income": False,
    # Appendix 3, with it.
    "oxford_council_tax_reduction_universal_credit_income": True,
}


@pytest.mark.parametrize("savings", [0, 7_000])
@pytest.mark.parametrize("year", LIMITS)
def test_each_band_ends_on_its_penny(year, savings):
    people, benunits, households, cases = {}, {}, {}, []
    for income_variable, has_award in ROUTES.items():
        # Savings of 7,000 add 1,000 / 250 = 4 pounds a week without
        # Universal Credit, and nothing with it (Part 1 paras 35 and 36).
        tariff = 4 if savings and not has_award else 0
        for limit, within, above in LIMITS[year]:
            for pence, reduction in ((-52, within), (0, within), (52, above)):
                i = len(cases)
                yearly = (limit - tariff) * 52 + pence / 100
                people[f"person{i}"] = {"age": {year: 35}}
                benunits[f"benunit{i}"] = {
                    "members": [f"person{i}"],
                    income_variable: {year: yearly},
                    "council_tax_reduction_universal_credit_award": {year: has_award},
                }
                households[f"household{i}"] = {
                    "members": [f"person{i}"],
                    "country": {year: "ENGLAND"},
                    "local_authority": {year: "OXFORD"},
                    "council_tax": {year: COUNCIL_TAX},
                    "savings": {year: savings},
                }
                cases.append((income_variable, yearly, reduction))
    # An income given for some families is nil for the others, whose route
    # does not read it.
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    reductions = sim.calculate("oxford_council_tax_reduction", year)
    for (variable, yearly, expected), reduction in zip(cases, reductions, strict=True):
        assert reduction == pytest.approx(expected, abs=0.01), (variable, yearly)


def test_scottish_payments_at_weekly_limits():
    people, benunits, households, expected = {}, {}, {}, []
    for limit, within, above in LIMITS[2026][:2]:
        for penny in (-0.01, 0, 0.01):
            for weeks in (0, 13, 52):
                # Test the limit both in ordinary weeks and in paid weeks.
                for offset in (0, 22.10):
                    base = limit + penny - offset
                    ordinary = above if penny > 0 and not offset else within
                    paid = within if offset and penny <= 0 else above
                    i = len(expected)
                    expected.append((ordinary * (52 - weeks) + paid * weeks) / 52)
                    members = [f"adult{i}"]
                    people[members[0]] = {
                        "age": {2026: 35},
                        "carer_support_payment": {2026: 86.45 * weeks},
                        "carer_support_payment_weeks": {2026: weeks},
                        "carer_additional_people_count": {2026: int(weeks > 0)},
                    }
                    # Annual Oxford income includes the supplement only.
                    benunits[f"family{i}"] = {
                        "members": members,
                        "oxford_council_tax_reduction_universal_credit_income": {
                            2026: base * 52 + 11.70 * weeks
                        },
                        "council_tax_reduction_universal_credit_award": {2026: True},
                    }
                    households[f"home{i}"] = {
                        "members": members,
                        "country": {2026: "ENGLAND"},
                        "local_authority": {2026: "OXFORD"},
                        "council_tax": {2026: COUNCIL_TAX},
                    }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    assert sim.calculate("oxford_council_tax_reduction", 2026) == pytest.approx(
        expected, abs=0.01
    )


def test_two_carers_with_different_award_weeks():
    # At £465, only the 13 weeks with both supplements exceed £480.
    # The remaining 13 weeks of one supplement give £476.70.
    members = ["first", "second"]
    sim = Simulation(
        situation={
            "people": {
                name: {
                    "age": {2026: 35},
                    "carer_support_payment": {2026: weeks * 86.45},
                    "carer_support_payment_weeks": {2026: weeks},
                }
                for name, weeks in zip(members, (13, 26))
            },
            "benunits": {
                "family": {
                    "members": members,
                    "council_tax_reduction_universal_credit_award": {2026: True},
                    "oxford_council_tax_reduction_universal_credit_income": {
                        2026: 465 * 52 + 39 * 11.70
                    },
                }
            },
            "households": {
                "home": {
                    "members": members,
                    "country": {2026: "ENGLAND"},
                    "local_authority": {2026: "OXFORD"},
                    "council_tax": {2026: COUNCIL_TAX},
                }
            },
        }
    )
    assert sim.calculate("oxford_council_tax_reduction", 2026)[0] == pytest.approx(
        1687.50, abs=0.01
    )
