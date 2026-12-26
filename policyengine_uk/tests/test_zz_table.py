"""Throwaway: one ordinary household for each payment, main / here / law."""
import numpy as np
from policyengine_uk.tests.zz_law import PAYMENTS, results

CARE = "uc_has_regular_and_substantial_caring_responsibilities"
OWN = {"tenure_type": "OWNED_OUTRIGHT"}


def rent(x, kind="RENT_FROM_COUNCIL"):
    return {"tenure_type": kind, "rent": x}


def home(people, units, region, **more):
    return people, units, {"members": list(people), "region": region, **more}


def one(region, adults, kids, unit=None, more=None, others=None, tax=1_500):
    people = {f"a{i}": dict(a) for i, a in enumerate(adults)}
    people.update({f"c{i}": dict(k) for i, k in enumerate(kids)})
    units = {"b": {"members": list(people), "would_claim_uc": True, **(unit or {})}}
    for n, (person, u) in enumerate(others or []):
        people[f"o{n}"] = dict(person)
        units[f"ob{n}"] = {"members": [f"o{n}"], **u}
    return home(people, units, region, council_tax=tax, **(more or OWN))


def w(pay, age=35, hours=37.5, **k):
    return {"age": age, "employment_income": pay, "weekly_hours": hours, **k}


NONE = {"age": 35}
CLAIMS = {"would_claim_uc": True}
OLD = {"would_claim_uc": False}
TEMPLATES = {
    "scp": (5, "scottish_child_payment", range(22_000, 48_000, 100), lambda p: one("SCOTLAND", [w(p)], [{"age": 3}, {"age": 1}])),
    "scp6": (6, "scottish_child_payment", range(18_000, 48_000, 100), lambda p: one("SCOTLAND", [NONE | {"private_pension_income": p / 4}, NONE], [{"age": 3}, {"age": 1}])),
    "tfc": (5, "tax_free_childcare", range(22_000, 60_000, 100), lambda p: one("SOUTH_EAST", [w(p)], [{"age": 3, "childcare_expenses": 5_000}, {"age": 6}])),
    "ctr_scot": (5, "council_tax_benefit", range(12_000, 60_000, 100), lambda p: one("SCOTLAND", [w(p), NONE], [{"age": 8}, {"age": 10}], more=rent(5_000))),
    "ctr_wales": (5, "council_tax_benefit", range(12_000, 60_000, 100), lambda p: one("WALES", [w(p), NONE], [{"age": 8}, {"age": 10}], more=rent(6_000))),
    "ctr_mixed": (5, "council_tax_benefit", range(9_000, 40_000, 100), lambda p: one("NORTH_WEST", [w(p, 60), {"age": 68, "state_pension_reported": 4_000}], [], tax=1_800)),
    "ctr_mixed6": (6, "council_tax_benefit", range(9_000, 40_000, 100), lambda p: one("NORTH_WEST", [{"age": 60, "private_pension_income": p / 8}, {"age": 68, "state_pension_reported": 4_000}], [], tax=1_800)),
    "hb_temp": (5, "housing_benefit", range(15_000, 60_000, 100), lambda p: one("LONDON", [w(p)], [{"age": 8}, {"age": 5}], {"in_specified_or_temporary_accommodation": True}, rent(14_000))),
    "hb_nondep": (6, "housing_benefit", range(24_000, 44_000, 100), lambda p: one("NORTH_WEST", [{"age": 75, "state_pension_reported": 7_000}], [], OLD, rent(6_000), [({"age": 40, "private_pension_income": p / 8}, CLAIMS)])),
    "pc_carer": (5, "pension_credit", range(8_000, 20_000, 50), lambda p: one("NORTH_WEST", [{"age": 80, "state_pension_reported": 7_000, "aa_category": "HIGHER"}], [], OLD, OWN, [(w(p, 50, 20, pip_dl_category="STANDARD", **{CARE: True}), CLAIMS)])),
    "is_carer": (5, "income_support", range(8_000, 20_000, 50), lambda p: one("NORTH_WEST", [{"age": 50, "pip_dl_category": "STANDARD", "income_support_reported": 3_800}], [], OLD, OWN, [(w(p, 30, 20, pip_dl_category="STANDARD", **{CARE: True}), CLAIMS)])),
    "foods": (6, "best_start_foods", range(24_000, 48_000, 100), lambda p: one("SCOTLAND", [{"age": 30, "maternity_allowance": 5_900}, {"age": 32, "private_pension_income": p / 10}], [{"age": 0, "months_since_last_birthday": 5}])),
    "grant_baby": (5, "best_start_grant", range(22_000, 48_000, 100), lambda p: one("SCOTLAND", [w(p), NONE], [{"age": 0, "months_since_last_birthday": 5.8}])),
    "grant_two": (6, "best_start_grant", range(24_000, 60_000, 100), lambda p: one("SCOTLAND", [{"age": 30, "private_pension_income": p / 6}, NONE], [{"age": 1, "months_since_last_birthday": 10}])),
    "ni_energy": (6, "northern_ireland_energy_payment", range(24_000, 44_000, 100), lambda p: one("NORTHERN_IRELAND", [{"age": 40, "private_pension_income": p / 8}], [])),
    "twos": (5, "targeted_childcare_entitlement", range(11_000, 18_000, 25), lambda p: one("NORTH_WEST", [w(p, widowed_parents_allowance=6_300)], [{"age": 2, "months_since_last_birthday": 8}], more=rent(4_800))),
    "twos6": (6, "targeted_childcare_entitlement", range(24_000, 60_000, 100), lambda p: one("NORTH_WEST", [{"age": 30, "private_pension_income": p / 6}, NONE], [{"age": 2, "months_since_last_birthday": 0.5}])),
    "thirty": (5, "extended_childcare_entitlement", range(14_000, 50_000, 100), lambda p: one("NORTH_WEST", [w(p), w(7_000, hours=14, **{CARE: True})], [{"age": 3, "months_since_last_birthday": 7}])),
    "wales_offer": (5, "wales_childcare_offer", range(14_000, 50_000, 100), lambda p: one("WALES", [w(p), w(7_000, hours=14, **{CARE: True})], [{"age": 3, "months_since_last_birthday": 7}])),
    "cap": (0, "universal_credit", range(5_000, 9_000, 100), lambda p: one("NORTH_WEST", [w(p, hours=16)], [{"age": 3}], more=rent(13_000))),
}


def test_table():
    out = []
    for name, (months, payment, pays, make) in TEMPLATES.items():
        drawn = []
        for i, pay in enumerate(pays):
            people, units, house = make(pay)
            ren = {k: f"{k}_{i}" for k in people}
            drawn.append((
                {ren[k]: v for k, v in people.items()},
                {f"{k}_{i}": {**u, "members": [ren[m] for m in u["members"]]} for k, u in units.items()},
                {**house, "members": list(ren.values())},
            ))
        try:
            b, h, law, awards, chosen, of = results(drawn)
        except Exception as e:
            out.append(f"{name} ERROR {str(e)[:200]}")
            continue
        count = np.zeros(len(drawn), int)
        for unit, a in enumerate(awards):
            on = 6 * (a[0][1] > 0) + (a[1][1] > 0) + 5 * (a[2][1] > 0)
            if on and (count[of[unit]] in (0, 12)):
                count[of[unit]] = on
        fits = np.flatnonzero(count == months) if months else np.flatnonzero(np.abs(h["universal_credit"] - b["universal_credit"]) > 1)
        if not len(fits):
            out.append(f"{name}: no home with {months} periods; seen {sorted(set(count.tolist()))}")
            continue
        size = np.abs(law[payment] - b[payment]) + np.abs(h[payment] - b[payment])
        best = fits[np.argmax(size[fits])]
        net = "household_net_income"
        text = f"{name} pay-step {list(pays)[best]} fits {len(fits)} net {b[net][best]:.2f}/{h[net][best]:.2f}/{law[net][best]:.2f} "
        text += " ".join(f"{v[:22]}:{b[v][best]:.2f}/{h[v][best]:.2f}/{law[v][best]:.2f}" for v in PAYMENTS if max(b[v][best], h[v][best], law[v][best]) > 0)
        out.append(text)
        far = np.abs(h[net] - law[net]) > np.abs(b[net] - law[net]) + 0.01
        if far.any():
            k = np.argmax(np.abs(h[net] - law[net]) - np.abs(b[net] - law[net]))
            out.append(f"   FURTHER {far.sum()} e.g. {list(pays)[k]} {b[net][k]:.2f}/{h[net][k]:.2f}/{law[net][k]:.2f} " + " ".join(f"{v[:14]}:{b[v][k]:.2f}/{h[v][k]:.2f}/{law[v][k]:.2f}" for v in PAYMENTS if abs(h[v][k] - law[v][k]) > .02))
    raise AssertionError("\n".join(out))
