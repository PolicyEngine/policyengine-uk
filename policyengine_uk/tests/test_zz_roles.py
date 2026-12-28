"""Throwaway: someone away on operations, with roles entered or not. Prints; never for merging."""

import pytest

Y = 2026
ROLE = "is_claimant_or_partner"


def show(people, units, **home):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    def y(values):
        return {
            k: v if k == "members" else {Y: v}
            for k, v in values.items()
            if k == "members" or k in system.variables
        }

    facts = dict(rent=9_360, tenure_type="RENT_PRIVATELY", brma="MAIDSTONE") | home
    sim = Simulation(
        situation=dict(
            people={k: y(v) for k, v in people.items()},
            benunits={k: y(v) for k, v in units.items()},
            households={"home": y(dict(members=list(people)) | facts)},
        )
    )
    names = ["uc_housing_costs_element", "LHA_allowed_bedrooms", "universal_credit", ROLE]
    names += ["uc_non_dependant_claim"] * ("uc_non_dependant_claim" in system.variables)
    return [[round(float(x), 2) for x in sim.calculate(v, Y)] for v in names]


ON = dict(would_claim_uc=True)
JOINT = ON | dict(liable_for_share_of_household_rent=True)
OTHER = dict(uc_non_dependant_first_treated_by="OTHER_JOINT_OCCUPIERS")
HEAD = dict(uc_non_dependant_first_treated_by="HOUSEHOLD_HEAD_FAMILY")


def test_roles():
    lines = []
    for son in (dict(age=22), dict(age=18)):
        for entered in ("nobody", "parents", "everyone", "son false"):
            for tenants in ("Ava alone", "Ava and Ben"):
                for h, history in (("none", {}), ("head", HEAD), ("other", OTHER)):
                    for away in (True, False):
                        if not away and history:
                            continue
                        people = dict(ava=dict(age=45, is_household_head=True), noor=son | history)
                        units = dict(A=dict(members=["ava"]) | ON, N=dict(members=["noor"]))
                        rent = 9_360
                        if tenants != "Ava alone":
                            people["ben"], units["B"], rent = dict(age=45), dict(members=["ben"]) | JOINT, 18_720
                        for name in people:
                            if entered == "everyone" or entered != "nobody" and name != "noor":
                                people[name] = people[name] | {ROLE: True}
                        if entered == "son false":
                            people["noor"] = people["noor"] | {ROLE: False}
                        if away:
                            people["noor"] = people["noor"] | dict(is_away_on_armed_forces_operations=True)
                        try:
                            out = show(people, units, rent=rent)
                        except Exception as e:
                            out = f"{type(e).__name__} {str(e)[:100]}"
                        lines.append(f"case {son['age']} | roles {entered} | {tenants} | {h} | away {away}: {out}")
    pytest.fail("RESULTS\n" + "\n".join(lines), pytrace=False)
