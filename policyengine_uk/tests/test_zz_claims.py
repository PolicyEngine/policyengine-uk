"""Throwaway: the description's sentences, one simulation each. Prints; never for merging."""

import pytest

Y = 2026


def show(people, units, **home):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    def y(values):
        return {k: v if k == "members" else {Y: v} for k, v in values.items() if k == "members" or k in system.variables}

    facts = dict(rent=12_000, tenure_type="RENT_PRIVATELY", brma="MAIDSTONE", region="SOUTH_EAST") | home
    sim = Simulation(
        situation=dict(
            people={k: y(v) for k, v in people.items()},
            benunits={k: y(v) for k, v in units.items()},
            households={"home": y(dict(members=list(people)) | facts)},
        )
    )
    out = [[round(float(x), 2) for x in sim.calculate(v, Y)] for v in ("uc_housing_costs_element", "LHA_allowed_bedrooms", "universal_credit", "uc_child_element")]
    if "uc_non_dependant_claim" in system.variables:
        out.append([int(x) for x in sim.calculate("uc_non_dependant_claim", Y)])
    return out


ON = dict(would_claim_uc=True)
JOINT = dict(would_claim_uc=True, liable_for_share_of_household_rent=True)
AVA = dict(age=31, is_household_head=True, is_claimant_or_partner=True)
BEN = dict(age=29, is_claimant_or_partner=True)
NOOR = dict(age=25)
IN = dict(is_claimant_or_partner=False)


def shared(noor=None, where=None, ava=AVA, more=None, **home):
    noor = NOOR | (noor or {})
    noor = noor | (IN if where else {})
    people = dict(ava=ava, ben=BEN, noor=noor)
    units = dict(A=dict(members=["ava"]) | ON, B=dict(members=["ben"]) | JOINT)
    if where:
        units[where]["members"] = units[where]["members"] + ["noor"]
    else:
        units["N"] = dict(members=["noor"])
    for name, facts in (more or {}).items():
        people[name] = facts
        units["U" + name] = dict(members=[name])
    return show(people, units, **home)


H, O = (dict(uc_non_dependant_first_treated_by=k) for k in ("HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"))


def cases():
    for where in (None, "A", "B"):
        for h, f in (("none", {}), ("H", H), ("O", O)):
            yield f"worked {where} {h}", lambda: shared(f, where)
    yield "two nondeps, none entered", lambda: shared(more={"omar": dict(age=40)})
    yield "two nondeps, Noor=2 entered only", lambda: shared(dict(uc_non_dependant_claim=2), more={"omar": dict(age=40)})
    yield "two nondeps, Noor=2 Omar=1", lambda: shared(dict(uc_non_dependant_claim=2), more={"omar": dict(age=40, uc_non_dependant_claim=1)})
    away = dict(is_away_on_armed_forces_operations=True)
    for where in (None, "A", "B"):
        for h, f in (("none", {}), ("H", H), ("O", O)):
            yield f"3425 rent 18000 away {where} {h}", lambda: shared(away | f, where, rent=18_000)
            yield f"3425 rent 18720 away {where} {h}", lambda: shared(away | f, where, rent=18_720)
    care = dict(age=16, is_looked_after_by_local_authority=True, current_education="NOT_IN_EDUCATION", is_qualifying_young_person_for_universal_credit=False)
    for e in (None, 0, 1):
        f = care | ({} if e is None else dict(uc_non_dependant_claim=e))
        yield f"foster16 in Ava entered {e}", lambda: shared(f, "A", ava=AVA | dict(is_parent=True))

    def lee(claims, entered=None, noor_where=None):
        noor = NOOR | ({} if entered is None else dict(uc_non_dependant_claim=entered))
        people = dict(ava=AVA, lee=dict(age=34, is_claimant_or_partner=True, rent_paid_as_lodger=4_000), noor=noor)
        units = dict(A=dict(members=["ava"], would_claim_uc=claims, claims_universal_credit=claims), L=dict(members=["lee"]) | ON, N=dict(members=["noor"]))
        return show(people, units)

    yield "lee default", lambda: lee(False)
    yield "lee entered 2", lambda: lee(False, 2)
    yield "lee ava claims", lambda: lee(True)

    def grandchild(rel=None, parent=False, ava_parent=False):
        k = dict(age=3, is_claimant_or_partner=False, is_parent=False) | ({} if rel is None else dict(householder_relationship=rel))
        people = dict(ava=AVA | dict(is_parent=ava_parent), noor=NOOR | IN | dict(is_parent=parent), kit=k, ben=BEN)
        return show(people, dict(A=dict(members=["ava", "noor", "kit"]) | ON, B=dict(members=["ben"]) | JOINT))

    yield "grandchild noor parent", lambda: grandchild(parent=True)
    yield "grandchild both parents", lambda: grandchild(parent=True, ava_parent=True)
    yield "grandchild both, NOT_CLOSE", lambda: grandchild("NOT_CLOSE_RELATIVE", True, True)
    yield "grandchild nobody marked", lambda: grandchild()


def test_claims():
    lines = []
    run = []
    gen = cases()
    for name, f in gen:
        try:
            lines.append(f"{name}: {f()}")
        except Exception as e:
            lines.append(f"{name}: {type(e).__name__} {str(e)[:120]}")
    pytest.fail("RESULTS\n" + "\n".join(lines), pytrace=False)
