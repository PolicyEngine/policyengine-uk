"""Throwaway: prints results for made-up homes in the year after an entry."""
NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
S = "uc_is_in_startup_period"; A = "uc_is_adopter_in_first_year"
F = "uc_is_responsible_foster_parent_of_child_under_one"
P = "uc_is_foster_parent_or_new_friend_or_family_carer"
TS = "tax_free_childcare_self_employment_start_up_period"
TA = "tax_free_childcare_qualifying_temporary_absence"
TC = "tax_free_childcare_on_carers_leave"


def homes():
    """(kind, nation, outcome year, detail)"""
    out = []
    for y in range(2018, 2027):
        for n in NATIONS:
            k = [("start", 1), ("start", 2000), ("start", 4000), ("both", 4000),
                 ("foster", 1), ("foster", 3000), ("student", 0), ("goeson", 0),
                 ("tstart", 1), ("tstart", 4000), ("absent", 0), ("carer", 0),
                 ("none", 2000), ("start2", 4000)]
            if y >= 2021 and y != 2023:
                k += [("adopt1", a) for a in (1, 2, 3)] + [("adopt2", a) for a in (2, 3)]
            if y == 2023:
                k += [("adopt1", 1), ("adopt1", 2), ("adopt2", 2)]
            out += [(kind, n, y, d) for kind, d in k]
    return out


def situation(chosen):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (kind, n, y, d) in enumerate(chosen):
        e = y - (2 if kind == "start2" else 1); ys = (e, y)
        every = lambda v: dict.fromkeys(ys, v)
        trader = {"age": every(35), "hours_worked": every(1820)}
        unit = {"would_claim_uc": every(True), "would_claim_tfc": every(False)}
        people = {"t": trader}
        if kind in ("start", "start2", "both", "none", "foster"):
            trader["self_employment_income"] = every(d)
            if kind != "none":
                trader[F if kind == "foster" else S] = every(True) if kind == "both" else {e: True}
        elif kind in ("student", "goeson"):
            people["t"] = {"age": every(25), "current_education": every("TERTIARY"),
                "is_in_full_time_education": every(True), F: {e: True}}
            if kind == "goeson":
                people["t"][P] = {y: True}
        elif kind in ("tstart", "absent", "carer"):
            unit = {"would_claim_uc": every(False), "would_claim_tfc": every(True), "would_claim_extended_childcare": every(True)}
            people["c"] = {"age": {e: 2, y: 3}, "childcare_expenses": every(5000)}
            if kind == "tstart":
                trader["self_employment_income"] = every(d); trader[TS] = {e: True}
            elif kind == "absent":
                trader["hours_worked"] = every(0); trader[TA] = {e: True}
            else:
                trader["hours_worked"] = every(0); trader[TC] = {e: True}
                people["p"] = {"age": every(35), "employment_income": every(30000), "hours_worked": every(1820)}
        elif kind in ("adopt1", "adopt2"):
            trader["self_employment_income"] = every(6000); trader[A] = {e: True}
            if kind == "adopt2":
                people["p"] = {"age": every(35), "employment_income": every(8000), "hours_worked": every(1000)}
            people["c"] = {"age": {e: d - 1, y: d}}
        names = [f"{m}{i}" for m in people]
        s["people"] |= dict(zip(names, people.values()))
        s["benunits"][f"b{i}"] = {"members": names, **unit}
        s["households"][f"h{i}"] = {"members": names, "region": every(n)}
    return s


def test_homes():
    import pytest
    from policyengine_uk import Simulation
    every = homes(); cells = {}
    for y in range(2018, 2027):
        # A home entered for this year too would hide the others' carried entries.
        group = lambda k: k if k in ("start2", "both", "goeson") else ""
        for which in ("", "start2", "both", "goeson"):
            chosen = [(i, h) for i, h in enumerate(every) if h[2] == y and group(h[0]) == which]
            sim = Simulation(situation=situation([h for _, h in chosen]))
            columns = [sim.calculate(v, y, map_to="household") for v in (
                "universal_credit", "cost_of_living_means_tested_payment", "tax_free_childcare",
                "extended_childcare_entitlement", "targeted_childcare_entitlement", "household_net_income")]
            for j, (i, _) in enumerate(chosen):
                cells[i] = "/".join(f"{float(c[j]):.2f}".replace(".00", "") for c in columns)
    lines, line = [], ""
    for i in sorted(cells):
        cell = f"{i}:{cells[i]} "
        if len(line) + len(cell) > 380:
            lines.append("H " + line); line = ""
        line += cell
    pytest.fail("\n".join(["homes"] * 3 + [*lines, "H " + line]), pytrace=False)
