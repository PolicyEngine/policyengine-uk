"""Council Tax Reduction at the pension credit age boundary."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("birthday", [19591006, 19591007])
def test_applicant_choice_by_family(reverse, birthday):
    # Age 66 on 6 October 2025 counts. One day later misses the midpoint.
    people, benunits, households = {}, {}, {}
    pensioners, supported = [], []
    for region, council in [
        ("SOUTH_EAST", "MAIDSTONE"),
        ("LONDON", "MERTON"),
        ("WALES", "CARDIFF"),
        ("SCOTLAND", "GLASGOW_CITY"),
    ]:
        for named in ["young", "old", "both", "neither"]:
            key = f"{council}_{named}"
            members = []
            for partner in ("young", "old") if reverse else ("old", "young"):
                name = f"{key}_{partner}"
                members.append(name)
                age = 66 if birthday == 19591006 else 65
                facts = {"age": {2025: age if partner == "old" else 60}}
                if partner == "old":
                    facts["date_of_birth"] = {2025: birthday}
                if named in (partner, "both"):
                    facts["is_council_tax_reduction_applicant"] = {2025: True}
                people[name] = facts
            benunits[key] = {"members": members, "would_claim_uc": {2025: False}}
            households[key] = {
                "members": members,
                "region": {2025: region},
                "local_authority": {2025: council},
            }
            pensioner = birthday == 19591006 and (
                named != "young" or region == "SCOTLAND"
            )
            pensioners.append(pensioner)
            supported.append(pensioner or council != "MAIDSTONE")

    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    assert sim.calculate("council_tax_reduction_pensioner", 2025).tolist() == pensioners
    assert (
        sim.calculate("council_tax_reduction_scheme_supported", 2025).tolist()
        == supported
    )
