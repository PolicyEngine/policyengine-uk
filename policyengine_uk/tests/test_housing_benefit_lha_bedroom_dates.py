"""Housing Benefit size criteria in GB reg 13D and Northern Ireland reg 14D."""

from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.parameters import ParameterNode
from policyengine_core.simulations import Simulation

from policyengine_uk.system import COUNTRY_DIR, system


def test_northern_ireland_bedroom_commencement():
    # Read the statutory dates before the model samples 30 April.
    lha = ParameterNode(directory_path=str(COUNTRY_DIR / "parameters/gov/dwp/LHA"))
    for date, expected in [("2017-02-19", False), ("2017-02-20", True)]:
        raw = lha(date)
        assert (
            raw.qualifying_parent_or_carer.northern_ireland,
            raw.cannot_share_bedroom.child.housing_benefit_northern_ireland,
        ) == (expected, expected)


def test_great_britain_carer_exemption_started_after_the_bedroom():
    lha = ParameterNode(directory_path=str(COUNTRY_DIR / "parameters/gov/dwp/LHA"))
    carer = lha.qualifying_parent_or_carer
    assert carer.great_britain("2013-03-31") is False
    assert carer.great_britain("2013-04-01") is True
    assert carer.great_britain_young_individual_exemption("2013-12-03") is False
    assert carer.great_britain_young_individual_exemption("2013-12-04") is True


def test_supplied_child_qualification_applies_only_in_its_year_and_branch():
    qualification = "is_child_who_cannot_share_bedroom"
    members = ["parent", "older", "younger"]
    sim = Simulation(
        tax_benefit_system=system,
        situation={
            "people": {
                "parent": {"age": {2015: 40}, "is_household_head": {2015: True}},
                "older": {
                    "age": {2015: 9},
                    qualification: {2015: True},
                    "dla_sc_middle_plus": {2016: True},
                    "cannot_reasonably_share_bedroom_due_to_disability": {2016: True},
                },
                "younger": {"age": {2015: 7}},
            },
            "benunits": {"family": {"members": members}},
            "households": {
                "home": {
                    "members": members,
                    "region": {2015: "NORTHERN_IRELAND"},
                    "num_bedrooms": {2015: 3},
                }
            },
        },
    )
    hb = "housing_benefit_LHA_allowed_bedrooms"
    uc = "LHA_allowed_bedrooms"
    branch = sim.get_branch("family")
    # The branch inherits the 2015 answer. In 2016 the model calculates
    # the qualification again, before the NI Housing Benefit rule starts.
    assert branch.calculate(hb, 2015).tolist() == [3]
    assert branch.calculate(hb, 2016).tolist() == [2]
    assert branch.calculate(uc, 2016).tolist() == [3]
    branch.set_input(qualification, 2016, [False, True, False])
    assert branch.calculate(hb, 2016).tolist() == [3]
    assert sim.calculate(hb, 2016).tolist() == [2]
    branch.set_input(qualification, 2016, [False, False, False])
    assert branch.calculate(uc, 2016).tolist() == [2]


@settings(max_examples=20, derandomize=True, deadline=None)
@example(2016, "placed", True, True)
@example(2017, "approved", True, False)
@given(
    st.integers(2015, 2026),
    st.sampled_from(["none", "approved", "placed"]),
    st.booleans(),
    st.booleans(),
)
def test_housing_benefit_bedroom_dates(year, foster, cannot_share, overnight):
    people, benunits, households = {}, {}, {}
    regions = ("NORTHERN_IRELAND", "SOUTH_EAST", "SCOTLAND", "WALES")
    for region in regions:
        adult, child, sibling = [f"{region}_{i}" for i in range(3)]
        people[adult] = {
            "age": {year: 40},
            "is_household_head": {year: True},
            "is_approved_foster_parent_without_placement": {year: foster == "approved"},
            "meets_lha_overnight_care_condition": {year: overnight},
        }
        people[child] = {
            "age": {year: 9},
            "dla_sc_middle_plus": {year: True},
            "cannot_reasonably_share_bedroom_due_to_disability": {year: cannot_share},
        }
        people[sibling] = {"age": {year: 7}}
        members = [adult, child, sibling]
        if foster == "placed":
            members.append(f"{region}_placed")
            people[members[-1]] = {
                "age": {year: 5},
                "is_looked_after_by_local_authority": {year: True},
            }
        benunits[region] = {"members": members}
        households[region] = {
            "members": members,
            "region": {year: region},
            "tenure_type": {year: "RENT_PRIVATELY"},
            "num_bedrooms": {year: 5},
        }
    sim = Simulation(
        tax_benefit_system=system,
        situation={"people": people, "benunits": benunits, "households": households},
    )
    # One adult and two children under ten use two rooms. A placed child
    # is excluded. The claimant's overnight carer has a room in every year.
    ordinary = 2 + overnight
    full = ordinary + (foster != "none") + cannot_share
    ni = ordinary if year < 2017 else full  # SR 2016/326 as amended by SR 2016/432.
    rooms = sim.calculate("housing_benefit_LHA_allowed_bedrooms", year)
    assert rooms.tolist() == [ni, full, full, full]
    assert sim.calculate("LHA_allowed_bedrooms", year).tolist() == [full] * 4
