import pytest
from policyengine_uk import Simulation
NEW = False
HOMES = [("ENGLAND","SOUTH_EAST","MAIDSTONE",5323.24,8975.20),("WALES","WALES","CARDIFF",4381.00,7778.68),("SCOTLAND","SCOTLAND","LOTHIAN",5684.64,8975.20),("NORTHERN_IRELAND","NORTHERN_IRELAND","BELFAST",3939.00,7245.68)]
@pytest.mark.parametrize("year", [2026, 2027, 2028])
@pytest.mark.parametrize("country,region,brma,before,after", HOMES)
def test_later(country, region, brma, before, after, year):
    sim = Simulation(situation={
        "people": {"a": {"age": {year: 40}, "pip_dl_category": {year: "STANDARD"}, "housing_benefit_reported": {year: 3000}},
                   "b": {"age": {year: 38}, "would_receive_aa_or_dla_care_but_for_hospital_stay": {year: True}}},
        "benunits": {"u": {"members": ["a", "b"], "housing_benefit_shares_accommodation": {year: True}, "would_claim_uc": {year: False}}},
        "households": {"h": {"members": ["a", "b"], "country": {year: country}, "region": {year: region}, "brma": {year: brma},
                             "tenure_type": {year: "RENT_PRIVATELY"}, "rent": {year: 9880}, "council_tax": {year: 0 if country == "NORTHERN_IRELAND" else 2000}}}})
    assert sim.calculate("housing_benefit", year)[0] == pytest.approx(after if NEW else before, abs=0.001)
