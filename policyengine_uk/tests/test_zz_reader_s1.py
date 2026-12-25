"""Throwaway table: every benefit and tax that moves in the year after. Not for merging."""

import logging

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

logging.disable(logging.WARNING)
T = "tax_free_childcare_"
GROUPS = {
    "exempt": {"uc_is_in_pregnancy_or_post_confinement_period": True},
    "pregnant": {"best_start_pregnancy_weeks": 26, "best_start_foods_pregnancy_paid_weeks": 28},
    "withdrawal": {"lifetime_isa_withdrawals": 8_000},
    "uc start-up": {"uc_is_in_startup_period": True},
    "adopter": {"uc_is_adopter_in_first_year": True},
    "foster": {"uc_is_responsible_foster_parent_of_child_under_one": True},
    "tfc start-up": {T + "self_employment_start_up_period": True},
    "absence": {T + "qualifying_temporary_absence": True},
    "carers leave": {T + "on_carers_leave": True},
    "leaver terminal": {"is_before_child_benefit_terminal_date": True},
    "leaver extension": {"is_in_child_benefit_extension_period": True},
    "smp": {"statutory_maternity_pay": 7_000},
    "spp": {"statutory_paternity_pay": 374},
    "ma": {"maternity_allowance_reported": 7_000},
    "grant": {"ssmg_reported": 500},
}


def parts(name, seen):
    v = system.variables.get(name)
    if v is None or name in seen:
        return
    seen.add(name)
    adds = v.adds
    if isinstance(adds, str):
        adds = getattr(system.parameters, "get_child", None) and system.parameters.get_child(adds)("2027-01-01")
    for part in list(adds or []) + list(v.subtracts if isinstance(v.subtracts, list) else []):
        parts(part, seen)


@pytest.mark.parametrize("group", ("leaver terminal", "spp", "smp", "tfc start-up"))
def test_moves(group):
    leaver = group.startswith("leaver")

    def build(nothing):
        s = {"people": {}, "benunits": {}, "households": {}}
        for region in ("LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"):
            for adults in (1, 2):
                for k, work in enumerate(({}, {"employment_income": 9_000}, {"employment_income": 24_000}, {"employment_income": 64_000}, {"self_employment_income": 4_000, "hours_worked": 1_900, "employment_status": "FT_SELF_EMPLOYED"}, {"age": 70, "state_pension_reported": 9_000})):
                    h = f"{region}{adults}{k}"
                    names = []
                    for a in range(adults):
                        me = {"age": 35, **(work if a == 0 or k == 5 else {"employment_income": 12_000 if k in (3, 4) else 0})}
                        me = {x: {2026: v} for x, v in me.items()}
                        if a == 0 and not leaver:
                            me |= {x: {2026: v, **({2027: 0 if not isinstance(v, bool) else False} if nothing else {})} for x, v in GROUPS[group].items()}
                        s["people"][f"{h}a{a}"] = me
                        names.append(f"{h}a{a}")
                    child = {"age": {2026: 17 if leaver else 2}, "childcare_expenses": {2026: 0 if leaver else 5_000}}
                    if leaver:
                        child["current_education"] = {2026: "NOT_IN_EDUCATION"}
                        child |= {x: {2026: v, **({2027: False} if nothing else {})} for x, v in GROUPS[group].items()}
                    s["people"][f"{h}c"] = child
                    names.append(f"{h}c")
                    s["benunits"][h] = {"members": names, "would_claim_uc": {2026: k != 2}, "would_claim_tfc": {2026: True}, "would_claim_child_benefit": {2026: True}, "would_claim_pc": {2026: True}}
                    s["households"][h] = {"members": names, "region": {2026: region}, "rent": {2026: 7_000}, "tenure_type": {2026: "RENT_FROM_COUNCIL"}, "council_tax": {2026: 1_200}}
        return Simulation(situation=s)

    a, b = build(False), build(True)
    seen = set()
    for top in ("household_benefits", "household_tax", "household_net_income"):
        parts(top, seen)
    seen |= {"household_net_income", "extended_childcare_entitlement", "council_tax_benefit", "housing_benefit", "pension_credit", "universal_credit", "child_benefit"}
    out = []
    for name in sorted(seen):
        try:
            gap = np.asarray(b.calculate(name, 2027, map_to="household") - a.calculate(name, 2027, map_to="household"), dtype=float)
        except Exception:  # noqa: BLE001
            continue
        if (np.abs(gap) > 0.05).any():
            out.append(f"{name}: {int((np.abs(gap) > 0.05).sum())} {gap.min():.0f}..{gap.max():.0f}")
    homes = [f"{r}/{n}ad/{w}" for r in ("LON", "NE", "SCO", "WAL", "NI") for n in (1, 2) for w in ("none", "9k", "24k", "64k", "selfemp", "pens")]
    net = np.asarray(b.calculate("household_net_income", 2027) - a.calculate("household_net_income", 2027), dtype=float)
    order = np.argsort(net)
    vs = ("council_tax_benefit", "universal_credit", "uc_childcare_element", "child_benefit", "extended_childcare_entitlement", "housing_benefit", "pension_credit")
    def row(h):
        return f"{homes[h]} net {net[h]:.0f} " + ", ".join(f"{v[:12]} {float(a.calculate(v, 2027, map_to='household')[h]):.0f}>{float(b.calculate(v, 2027, map_to='household')[h]):.0f}" for v in vs)
    out = [row(h) for h in list(order[:4]) + list(order[-2:])]
    text = "; ".join(out)
    pytest.fail(f"MOVES {group} ({len(seen)} looked at)\n" + "\n".join(text[i:i + 380] for i in range(0, len(text), 380)), pytrace=False)
