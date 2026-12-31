"""SSI 2023/302 regulations 16, 14A and 14B, 2026-27."""

import pytest

from policyengine_uk import Simulation


def awards(*rows, reverse=False):
    people, units, homes = {}, {}, {}
    for i, row in enumerate(rows):
        facts = dict(
            age=35,
            care_hours=40,
            cares_for_severely_disabled_person=True,
            would_claim_carers_allowance=True,
            jsa_contrib_use_assessed_award=True,
            jsa_contrib_assessed_conditions_met=True,
            would_claim_jsa_contrib=True,
            jsa_contrib_assessed_payable_weeks=26,
            jsa_contrib_assessed_weekly_net_earnings=0,
        )
        facts.update(row)
        carer = f"carer{i}"
        family = {carer: {k: {2026: v} for k, v in facts.items()}}
        if i == 0 and len(rows) > 1:
            family["partner"] = {"age": {2026: 36}}
        members = list(reversed(family)) if reverse else list(family)
        people.update({k: family[k] for k in members})
        units[f"b{i}"] = dict(members=members, would_claim_uc={2026: False})
        homes[f"h{i}"] = dict(
            members=members,
            region={2026: "SCOTLAND"},
            tenure_type={2026: "OWNED_OUTRIGHT"},
            council_tax={2026: 1500},
        )
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    return [
        sim.calculate(name, 2026)
        for name in (
            "carer_support_payment",
            "scottish_carer_supplement",
            "carer_additional_person_payment",
        )
    ]


def partial(weeks):
    return dict(
        carer_support_payment_pre_overlap=2247.70,
        war_widows_pension=520,
        war_widows_pension_weeks=52,
        carer_support_payment_weeks=weeks,
    )


@pytest.mark.parametrize("weeks", [0, 1, 13, 25, 26, 27, 52, -1])
def test_partial_award(weeks):
    # £95.55 JSA cancels each shared week. Outside it £86.45 - £10
    # remains. Impossible counts keep JSA separate and still set supplement weeks.
    paid, supplement, additional = awards(partial(weeks))
    left = weeks if 0 <= weeks <= 26 else 26
    assert paid[0] == pytest.approx(left * 76.4500, abs=0.001)
    assert supplement[0] == pytest.approx(
        (26 if weeks == -1 else weeks) * 11.7000, abs=0.001
    )
    assert additional[0] == 0.0000


@pytest.mark.parametrize("weeks", [13, 26])
def test_coincident_pension(weeks):
    # All £150 pension weeks lie inside the 26 JSA weeks.
    paid, supplement, additional = awards(
        dict(
            war_widows_pension=150 * weeks,
            war_widows_pension_weeks=weeks,
            carer_support_payment_weeks=26,
            carer_additional_people_count=1,
        )
    )
    assert paid[0] == pytest.approx(26 * 86.4500, abs=0.001)
    assert supplement[0] == pytest.approx(26 * 11.7000, abs=0.001)
    assert additional[0] == pytest.approx(26 * 10.4000, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_mixed_households(reverse):
    paid, supplement, additional = awards(
        dict(
            **partial(13),
            carer_additional_people_count=1,
            carer_additional_person_weeks=1,
        ),
        partial(-1),
        reverse=reverse,
    )
    i = int(reverse)
    assert paid[i] == pytest.approx(13 * 76.4500, abs=0.001)
    assert supplement[i] == pytest.approx(13 * 11.7000, abs=0.001)
    assert additional[i] == pytest.approx(10.4000, abs=0.001)
    assert paid[2] == pytest.approx(26 * 76.4500, abs=0.001)


def test_reported_payment():
    paid, supplement, _ = awards(dict(**partial(0), carer_support_payment=100))
    assert paid[0] == 100.0000
    assert supplement[0] == 0.0000


@pytest.mark.parametrize("earnings", [24.09, 24.10, 24.11])
def test_cancellation_boundary(earnings):
    # JSA = £95.55 - (earnings - £5). Below £76.45 even shared
    # weeks remain payable, so zero weeks cannot be matched.
    row = partial(0)
    row["jsa_contrib_assessed_weekly_net_earnings"] = earnings
    paid, _, _ = awards(row)
    expected = 1987.7000 if earnings > 24.10 else 0.0000
    assert paid[0] == pytest.approx(expected, abs=0.001)


def test_nearest_matching_start():
    # Pension cancels 13 weeks. £50 JSA must cover all 13 maternity-only
    # weeks (£41.45 left). Starting 13 weeks back is closest to 26 weeks
    # back and puts the other 13 JSA weeks outside both deductions.
    paid, supplement, _ = awards(
        dict(
            war_widows_pension=1950,
            war_widows_pension_weeks=13,
            maternity_allowance=1170,
            maternity_allowance_weeks=26,
            jsa_contrib_assessed_weekly_net_earnings=50.55,
            carer_support_payment_weeks=26,
        )
    )
    assert paid[0] == pytest.approx(13 * (86.4500 + 36.4500), abs=0.001)
    assert supplement[0] == pytest.approx(26 * 11.7000, abs=0.001)
