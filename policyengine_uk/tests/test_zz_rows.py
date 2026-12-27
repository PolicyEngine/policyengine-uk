"""Throwaway: the households named in the description and the notes."""
import numpy as np
from policyengine_uk.tests.test_zz_table import CARE, CLAIMS, NONE, OLD, OWN, one, rent, w
from policyengine_uk.tests.zz_law import PAYMENTS, results

PIP = {"pip_dl_category": "STANDARD"}
ROWS = {
    "scp nov": one("SCOTLAND", [w(28_600)], [{"age": 3}, {"age": 1}]),
    "scp not oct": one("SCOTLAND", [w(27_300)], [{"age": 3}, {"age": 1}]),
    "tfc": one("SCOTLAND", [w(37_900)], [{"age": 3, "childcare_expenses": 4_000}, {"age": 2}, {"age": 7}]),
    "mixed none reported": one("NORTH_WEST", [w(20_300, 60), {"age": 68, "state_pension_reported": 2_000}], [], more=rent(6_000), tax=1_800),
    "mixed 300 reported": one("NORTH_WEST", [w(20_300, 60, council_tax_benefit_reported=300), {"age": 68, "state_pension_reported": 2_000}], [], more=rent(6_000), tax=1_800),
    "mixed oxford": one("SOUTH_EAST", [w(20_300, 60), {"age": 68, "state_pension_reported": 2_000}], [], more={**rent(6_000), "local_authority": "OXFORD"}, tax=1_800),
    "oxford": one("SOUTH_EAST", [w(45_500), NONE], [{"age": 5}], more={**rent(9_000), "local_authority": "OXFORD"}, tax=1_800),
    "hb temp": one("LONDON", [w(31_500)], [{"age": 8}, {"age": 5}], {"in_specified_or_temporary_accommodation": True}, rent(14_000)),
    "hb nondep": one("NORTH_WEST", [{"age": 75, "state_pension_reported": 8_000}], [], OLD, rent(6_000), [({"age": 23, "esa_contrib": 3_625}, CLAIMS)]),
    "pc": one("NORTH_WEST", [{"age": 80, "state_pension_reported": 7_000, "aa_category": "HIGHER"}], [], OLD, OWN, [(w(10_850, 50, 20, **PIP, **{CARE: True}), CLAIMS)]),
    "is": one("NORTH_WEST", [{"age": 35, **PIP, "income_support_reported": 3_800}], [{"age": 3}], OLD, OWN, [(w(10_850, 30, 20, **PIP, **{CARE: True}), CLAIMS)]),
    "is opens scp": one("SCOTLAND", [{"age": 35, **PIP, "private_pension_income": 5_200, "income_support_reported": 2_000}], [{"age": 3}], OLD, OWN, [(w(10_850, 30, 20, **PIP, **{CARE: True}), CLAIMS)]),
    "bsf": one("SCOTLAND", [{"age": 35, "maternity_allowance": 5_900, "private_pension_income": 3_590}, NONE], [{"age": 0, "months_since_last_birthday": 5}]),
    "bsf child of 1": one("SCOTLAND", [{"age": 35, "private_pension_income": 8_967}, NONE], [{"age": 1, "months_since_last_birthday": 11}]),
    "bsg april": one("SCOTLAND", [w(26_700), NONE], [{"age": 0, "months_since_last_birthday": 5.8}]),
    "bsg second": one("SCOTLAND", [{"age": 35, "private_pension_income": 8_967}, NONE], [{"age": 1, "months_since_last_birthday": 10}]),
    "energy": one("NORTHERN_IRELAND", [{"age": 40, "private_pension_income": 3_898.08}], [], tax=0),
    "twos": one("NORTH_WEST", [w(17_200, widowed_parents_allowance=6_300)], [{"age": 2, "months_since_last_birthday": 5}], more=rent(5_800)),
    "twos sept": one("NORTH_WEST", [{"age": 35, "private_pension_income": 8_967}, NONE], [{"age": 2, "months_since_last_birthday": 1}]),
    "thirty": one("NORTH_WEST", [w(21_200), w(6_900, hours=14, **{CARE: True})], [{"age": 3, "months_since_last_birthday": 7}]),
    "wales": one("WALES", [w(36_400), {"age": 35, "uc_limited_capability_for_WRA": True}], [{"age": 3, "months_since_last_birthday": 7}]),
    "cap": one("NORTH_WEST", [w(6_000, hours=14)], [{"age": 3}], more=rent(13_000)),
    "cap no income": one("NORTH_WEST", [{"age": 40}], [], more=rent(9_500)),
    "lone parent": one("SOUTH_EAST", [w(20_000)], [{"age": 5}], more=rent(6_000)),
    "london 20": one("LONDON", [w(20_000), NONE], [{"age": 8}, {"age": 10}], more=rent(14_000)),
    "london 60": one("LONDON", [w(60_000), NONE], [{"age": 8}, {"age": 10}], more=rent(14_000)),
    "ni 7020": one("NORTHERN_IRELAND", [w(7_020, 40, 18)], [], tax=0),
    "pension 4440": one("NORTH_WEST", [{"age": 60, "private_pension_income": 4_440}], []),
    "four children": one("LONDON", [w(6_216, 40, 18), {"age": 39}], [{"age": 6}, {"age": 7}, {"age": 8}, {"age": 9}]),
    "no income couple": one("NORTH_WEST", [NONE, {"age": 34}], [{"age": 5}, {"age": 8}], more=rent(6_000)),
    "no income single": one("NORTH_WEST", [{"age": 40}], [], more=rent(4_000)),
    "tv and winter fuel": one("NORTH_WEST", [{"age": 88, "state_pension_reported": 7_000, "private_pension_income": 4_500, "aa_category": "HIGHER"}], [], OLD, OWN, [(w(9_800, 50, 20, **PIP, **{CARE: True}), CLAIMS), ({"age": 82, "state_pension_reported": 9_300, "private_pension_income": 6_000, "aa_category": "HIGHER"}, OLD)]),
    "winter fuel spring": one("NORTH_WEST", [{"age": 88, "state_pension_reported": 7_000, "private_pension_income": 4_500, "aa_category": "HIGHER"}], [], OLD, OWN, [(w(10_850, 50, 20, **PIP, **{CARE: True}), CLAIMS), ({"age": 82, "state_pension_reported": 9_300, "private_pension_income": 6_000, "aa_category": "HIGHER"}, OLD)]),
    "wtc": one("NORTH_WEST", [w(10_000, 67, 16, **PIP, working_tax_credit_reported=3_000)], [], OLD, OWN, [(w(9_800, 40, 20, **PIP, **{CARE: True}), CLAIMS)]),
    "esa": one("NORTH_WEST", [{"age": 60, **PIP, "esa_income_reported": 17_000}, {"age": 70, "aa_category": "HIGHER", "state_pension_reported": 7_000}], [], OLD, OWN, [(w(10_850, 35, 20, **PIP, **{CARE: True}), CLAIMS)]),
    "energy pc": one("NORTHERN_IRELAND", [{"age": 88, "state_pension_reported": 7_000, "private_pension_income": 4_500, "aa_category": "HIGHER"}], [], OLD, OWN, [(w(9_800, 50, 20, **PIP, **{CARE: True}), CLAIMS)], tax=0),
    "p2 pension 4600": one("NORTH_WEST", [{"age": 40, "private_pension_income": 4_600}], []),
}


def test_rows():
    drawn = []
    for i, (people, units, house) in enumerate(ROWS.values()):
        ren = {k: f"{k}_{i}" for k in people}
        drawn.append((
            {ren[k]: v for k, v in people.items()},
            {f"{k}_{i}": {**u, "members": [ren[m] for m in u["members"]]} for k, u in units.items()},
            {**house, "members": list(ren.values())},
        ))
    b, h, law, awards, chosen, of = results(drawn)
    out = []
    net = "household_net_income"
    for i, name in enumerate(ROWS):
        out.append(f"ROW {name} | net {b[net][i]:.2f}/{h[net][i]:.2f}/{law[net][i]:.2f} | " + " | ".join(
            f"{v[:26]} {b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in PAYMENTS if max(b[v][i], h[v][i], law[v][i]) > 0))
    raise AssertionError("\n".join(out))
