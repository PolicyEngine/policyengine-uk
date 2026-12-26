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
    "is_carer": (6, "income_support", range(8_000, 20_000, 50), lambda p: one("NORTH_WEST", [{"age": 35, "pip_dl_category": "STANDARD", "income_support_reported": 3_800}], [{"age": 3}], OLD, OWN, [(w(p, 30, 20, pip_dl_category="STANDARD", **{CARE: True}), CLAIMS)])),
    "twos": (5, "targeted_childcare_entitlement", range(5_000, 7_500, 10), lambda p: one("NORTH_WEST", [w(17_200, widowed_parents_allowance=6_300)], [{"age": 2, "months_since_last_birthday": 5}], more=rent(p))),
    "scp11": (11, "scottish_child_payment", range(18_000, 48_000, 100), lambda p: one("SCOTLAND", [w(p)], [{"age": 3}, {"age": 1}])),
    "ctr_nondep": (5, "council_tax_benefit", range(9_000, 26_000, 50), lambda p: one("SCOTLAND", [{"age": 75, "state_pension_reported": 8_000}], [], OLD, OWN, [(w(p, 30, 37.5, private_pension_income=0), CLAIMS)], tax=1_800)),
    "wales_lcw": (5, "wales_childcare_offer", range(14_000, 60_000, 200), lambda p: one("WALES", [w(p), {"age": 35, "uc_limited_capability_for_WRA": True}], [{"age": 3, "months_since_last_birthday": 7}])),
    "scp_other": (5, "scottish_child_payment", range(24_000, 34_000, 100), lambda p: one("SCOTLAND", [w(p), NONE], [{"age": 3}])),
    "ctr_wales_nochild": (5, "council_tax_benefit", range(9_000, 40_000, 100), lambda p: one("WALES", [w(p)], [], more=rent(8_000), tax=1_800)),
    "ctr_merton": (5, "council_tax_benefit", range(9_000, 50_000, 100), lambda p: one("LONDON", [w(p), NONE], [{"age": 5}], more={**rent(9_000), "local_authority": "MERTON"}, tax=1_800)),
    "ctr_oxford": (5, "council_tax_benefit", range(9_000, 50_000, 100), lambda p: one("SOUTH_EAST", [w(p), NONE], [{"age": 5}], more={**rent(9_000), "local_authority": "OXFORD"}, tax=1_800)),
    "ctr_newham": (5, "council_tax_benefit", range(9_000, 50_000, 100), lambda p: one("LONDON", [w(p), NONE], [{"age": 5}], more={**rent(9_000), "local_authority": "NEWHAM"}, tax=1_800)),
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
