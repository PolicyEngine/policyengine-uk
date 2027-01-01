from pathlib import Path

import pytest
import yaml

from policyengine_uk import Simulation, parameters
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.tests.test_year_specific_inputs_uprating import _observation

WEEKS = "jsa_contrib_assessed_payable_weeks"
CLAIM = {
    "jsa_contrib_use_assessed_award": True,
    "jsa_contrib_assessed_conditions_met": True,
    "would_claim_jsa_contrib": True,
}


def award(sim, year):
    return sim.calculate("jsa_contrib", year).item()


def test_two_year_entry_covers_exactly_two_years():
    facts = {key: {2026: value} for key, value in {"age": 40, **CLAIM}.items()}
    facts[WEEKS] = {"year:2026:2": 13}
    sim = Simulation(situation={"people": {"adult": facts}})
    # Regulation 49: 13 x £95.55, then 13 x £98.90 (projected).
    assert award(sim, 2026) == pytest.approx(1242.1500, abs=0.001)
    assert award(sim, 2027) == pytest.approx(1285.7000, abs=0.001)
    assert award(sim, 2028) == 0


def test_projection_does_not_renew_an_exhausted_award():
    source = _observation(2026, WEEKS, 26)
    for name, value in {"age": 40, **CLAIM}.items():
        source.person[name] = value
    sim = Simulation(
        dataset=extend_single_year_dataset(source, parameters, end_year=2028)
    )
    # Section 5: 26 x £95.55 uses all 182 days.
    assert award(sim, 2026) == pytest.approx(2484.3000, abs=0.001)
    assert award(sim, 2027) == 0


def test_documented_example_places_the_weeks_in_2026():
    facts = {
        "age": 60,
        **CLAIM,
        "jsa_contrib_assessed_weekly_net_earnings": 20.00,
        "jsa_contrib_assessed_weekly_pension": 70.00,
        WEEKS: {2026: 26},
    }
    repository = Path(__file__).parents[2]
    # The release workflow tests the installed wheel, which has no docs.
    if (repository / "myst.yml").is_file():
        page = (
            repository / "docs/book/programs/gov/dwp/jsa-contrib-assessed-awards.md"
        ).read_text(encoding="utf-8")
        assert yaml.safe_load(page.split("```yaml")[1].split("```")[0]) == facts
    sim = Simulation(situation={"people": {"adult": facts}})
    # 26 x (£95.55 - £15 earnings - £20 pension).
    assert award(sim, 2026) == pytest.approx(1574.3000, abs=0.001)
    assert award(sim, 2025) == 0


@pytest.mark.parametrize(
    "year, used, later, expected",
    [
        # An ended and a continuing claim look alike until the balance is
        # supplied. Multiply that balance by £95.55 or £98.90 respectively.
        (2025, 13, None, 0),
        (2025, 13, 13, 1242.1500),
        (2026, 13, None, 0),
        (2026, 13, 13, 1285.7000),
        (2026, 14, None, 0),
        (2026, 14, 12, 1186.8000),
        # Section 5(2): a later contribution pair needs its own 26 weeks.
        (2026, 26, None, 0),
        (2026, 26, 26, 2571.4000),
    ],
)
def test_remaining_or_new_weeks_need_an_entry(year, used, later, expected):
    weeks = {year: used}
    if later is not None:
        weeks[year + 1] = later
    person = {"age": 40 if used == 26 else 35, **CLAIM, WEEKS: weeks}
    home = {
        "members": ["adult"],
        "region": "LONDON",
        "tenure_type": "RENT_FROM_HA",
        "rent": 7200,
        "council_tax": 1400,
    }
    sim = Simulation(situation={"people": {"adult": person}, "households": {"h": home}})
    assert award(sim, year + 1) == pytest.approx(expected, abs=0.001)
