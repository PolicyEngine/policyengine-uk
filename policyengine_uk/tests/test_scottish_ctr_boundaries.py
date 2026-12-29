import pytest

from policyengine_uk import Simulation


def claim(year, people, families, country, bill):
    def dated(values):
        return {k: v if k == "members" else {year: v} for k, v in values.items()}

    return Simulation(
        situation={
            "people": {k: dated(v) for k, v in people.items()},
            "benunits": {
                k: dated(
                    dict(
                        would_claim_pc=False,
                        would_claim_uc=False,
                        would_claim_council_tax_reduction=k == "head",
                        liable_for_share_of_household_rent=k != "head",
                        **v,
                    )
                )
                for k, v in families.items()
            },
            "households": {
                "home": dated(
                    dict(
                        members=list(people),
                        country=country,
                        region=country,
                        council_tax_band="F",
                        council_tax=bill,
                        tenure_type="RENT_PRIVATELY",
                        rent=12000,
                        savings=0,
                    )
                )
            },
        }
    )


@pytest.mark.parametrize("delta", [-0.01, 0, 0.01])
@pytest.mark.parametrize(
    "year,country,bill,children,applicable,income,payment,amount",
    [
        # (150.15 + 3 * 109.85) * 52. Four liable adults.
        (
            2026,
            "SCOTLAND",
            2600.02,
            3,
            24944.40,
            28194.40,
            "household_energy_payment",
            100,
        ),
        # (82.10 + 5 * 70.80 + 17.85) * 52. Two liable adults.
        (2022, "WALES", 2000.01, 5, 23605.40, 28605.40, "ebr_council_tax_rebate", 150),
    ],
)
def test_calculated_allowances_at_half_penny(
    year, country, bill, children, applicable, income, payment, amount, delta
):
    people = {"a": dict(age=40, is_household_head=True), "b": dict(age=25)}
    kids = [f"child{i}" for i in range(children)]
    people.update({k: dict(age=5) for k in kids})
    families = {
        "head": dict(
            members=["a", *kids],
            council_tax_reduction_working_age_applicable_income=income + delta,
        ),
        "other": dict(members=["b"]),
    }
    if country == "SCOTLAND":
        for name, family in [("c", "head"), ("d", "other")]:
            people[name] = dict(age=40)
            families[family]["members"].append(name)
    sim = claim(year, people, families, country, bill)
    assert sim.calculate("council_tax_reduction_working_age_applicable_amount", year)[
        0
    ] == pytest.approx(applicable, abs=0.01)
    # The share less the taper leaves 0.7, 0.5 or 0.3 pence.
    award = sim.calculate("council_tax_reduction", year)[0]
    assert (award > 0) == (delta <= 0)
    assert award == pytest.approx(0.005 - delta * 0.2 if delta <= 0 else 0, abs=0.01)
    assert sim.calculate(payment, year)[0] == pytest.approx(
        amount if delta <= 0 else 0, abs=0.01
    )


@pytest.mark.parametrize("year,adult", [(2026, 72), (2021, 40)])
@pytest.mark.parametrize(
    "age,excluded,expected", [(16, True, 0), (17, True, 0), (17, False, 216.67)]
)
def test_placed_young_person(year, adult, age, excluded, expected):
    # SSI 2012/319 and 2012/303 reg 4(2)(b). At £460 a week the
    # £321 threshold exhausts the award, £479 leaves 1950 - 1950/1.125.
    people = {
        "a": dict(age=adult, is_claimant_or_partner=True),
        "child": dict(
            age=age,
            is_claimant_or_partner=False,
            in_FE=True,
            is_looked_after_by_local_authority=True,
            scottish_council_tax_reduction_child_placement="FOSTER_CARER",
            is_excluded_from_benefits_under_leaving_care_act=excluded,
        ),
    }
    route = "" if adult == 72 else "working_age_"
    family = {
        "members": list(people),
        f"council_tax_reduction_{route}applicable_income": 23920,
    }
    sim = claim(year, people, {"head": family}, "SCOTLAND", 1950)
    assert sim.calculate("is_child_or_young_person_placed_with_family", year)[1]
    assert sim.calculate("council_tax_reduction", year)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("weekly", [321, 479])
@pytest.mark.parametrize("delta", [-0.01, 0, 0.01])
def test_full_reduction_income_threshold(weekly, delta):
    people = {"adult": {"age": 40}}
    if weekly == 479:
        people["partner"] = {"age": 38}
    family = {
        "members": list(people),
        "council_tax_reduction_working_age_applicable_income": (weekly + delta) * 52,
    }
    sim = claim(2026, people, {"head": family}, "SCOTLAND", 1950)
    # A penny a week above the threshold withdraws 10.4 pence annually.
    expected = 1950 - 1950 / 1.125 - (0.104 if delta > 0 else 0)
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "capital,expected", [(15999.99, 216.67), (16000, 216.67), (16000.01, 0)]
)
def test_capital_limit(capital, expected):
    family = {
        "members": ["adult"],
        "council_tax_reduction_working_age_applicable_income": 16692,
        "council_tax_reduction_assessable_capital": capital,
    }
    sim = claim(2026, {"adult": {"age": 40}}, {"head": family}, "SCOTLAND", 1950)
    assert sim.calculate("council_tax_reduction", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )
