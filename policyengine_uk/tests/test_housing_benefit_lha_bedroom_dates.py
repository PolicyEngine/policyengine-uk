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
