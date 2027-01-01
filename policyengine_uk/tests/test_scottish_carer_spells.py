"""Scottish transfer and overlap weeks under SSI 2023/302."""

import pytest

from policyengine_uk import Simulation


def households(year, rows, reverse=False):
    people, units, homes = {}, {}, {}
    for i, row in enumerate(rows):
        name = f"carer{i}"
        members = [name]
        family = {name: {key: {year: value} for key, value in row.items()}}
        family[name]["age"] = {year: 35}
        if "carers_allowance_pre_couple_limit" in row:
            partner = f"partner{i}"
            family[partner] = {"age": {year: 36}}
            members.append(partner)
            if reverse:
                members.reverse()
        people.update({member: family[member] for member in members})
        units[f"b{i}"] = {"members": members}
        homes[f"h{i}"] = {"members": members, "region": {year: "SCOTLAND"}}
    return Simulation(situation=dict(people=people, benunits=units, households=homes))


def test_earlier_allowance():
    # Schedule 1 ends CA immediately before transfer. At £81.90 a week,
    # 20 CSP weeks leave room for up to £2,620.80 of earlier CA.
    amounts = [1556.10, 1638, 1719.90, 2129.40, 2620.79, 2620.80, 2620.81, 4258.80]
    sim = households(
        2024,
        [
            dict(carers_allowance_pre_overlap=a, carer_support_payment=1638)
            for a in amounts
        ],
    )
    assert sim.calculate("carers_allowance", 2024) == pytest.approx(
        [min(a, 2620.8000) for a in amounts], abs=0.001
    )
    # 2018 Act s81, one qualifying date for the shorter spells, both
    # for the full year (2 x £288.60).
    assert sim.calculate("carers_allowance_supplement", 2024) == pytest.approx(
        [288.6000] * 4 + [577.2000] * 4, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_before_couple_limit(reverse):
    sim = households(
        2024,
        [
            dict(carers_allowance_pre_couple_limit=2620.80, carer_support_payment=c)
            for c in (1638, 0)
        ],
        reverse,
    )
    i = int(reverse)
    assert sim.calculate("carers_allowance", 2024)[i::2] == pytest.approx(
        [2620.8000, 2620.8000], abs=0.001
    )
    assert sim.calculate("carers_allowance_supplement", 2024)[i] == pytest.approx(
        577.2000, abs=0.001
    )


def test_first_transfer_year():
    # SI 2023/316, 44 x £76.75 before eight weeks of CSP.
    sim = households(
        2023, [dict(carers_allowance_pre_overlap=3377, carer_support_payment=614)]
    )
    assert sim.calculate("carers_allowance", 2023)[0] == pytest.approx(
        3377.0000, abs=0.001
    )


def test_maternity_weeks():
    # Regs 16 and 14A. JSA exhausts its weeks. In the other weeks deduct
    # at most £86.45 per maternity week and pay £11.70 per positive week.
    cases = [
        (26, 1170, 26, 1077.7000, 26),
        (25, 1170, 26, 1164.1500, 27),
        (1, 1170, 26, 3238.9500, 51),
        (26, 13 * 194.32, 13, 1123.8500, 13),
        (26, 2247.69, 26, 0.0100, 26),
        (26, 2247.70, 26, 0.0000, 0),
        (26, 2247.71, 26, 0.0000, 0),
        # Unknown duration retains £4,495.40 - £2,484.30 - £1,170
        # and the annual estimate of 52 positive weeks.
        (26, 1170, -1, 841.1000, 52),
        (26, 1170, 0, 841.1000, 52),
    ]
    sim = households(
        2026,
        [
            dict(
                carer_support_payment_pre_overlap=4495.40,
                jsa_contrib_use_assessed_award=True,
                jsa_contrib_assessed_conditions_met=True,
                would_claim_jsa_contrib=True,
                jsa_contrib_assessed_payable_weeks=j,
                maternity_allowance=amount,
                maternity_allowance_weeks=weeks,
            )
            for j, amount, weeks, _, _ in cases
        ],
    )
    assert sim.calculate("carer_support_payment", 2026) == pytest.approx(
        [case[3] for case in cases], abs=0.001
    )
    assert sim.calculate("scottish_carer_supplement", 2026) == pytest.approx(
        [case[4] * 11.7000 for case in cases], abs=0.001
    )
