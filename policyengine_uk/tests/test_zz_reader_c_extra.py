import pytest

from policyengine_uk import Simulation

REL = "is_relevant_person_for_council_tax_exemption"
OTH = "has_other_council_tax_discount_disregard"
CAT = "council_tax_liability_disregard_category"
ENTRY = "age_started_or_accepted_current_education_or_training"
RATE, NET = "council_tax_discount_rate", "simulated_council_tax_less_discounts"


def sim(people, year, reform=None, units=None):
    names = [f"p{i}" for i in range(len(people))]
    return Simulation(situation={
        "people": {n: {k: ({year: v} if not isinstance(v, dict) else v) for k, v in p.items()} for n, p in zip(names, people)},
        "benunits": {"b": {"members": names}} if not units else {f"b{i}": {"members": [n]} for i, n in enumerate(names)},
        "households": {"h": {"members": names, "region": {year: "SOUTH_EAST"}, "council_tax_band_d_amount": {y: 1800 for y in range(year, year + 3)}}},
    }, reform=reform)


def test_extra():
    out = []
    pupil = {"age": 19, "current_education": "UPPER_SECONDARY"}
    for y in (2015, 2026):
        for name, p in {"19 pupil no entry age": pupil, "19 pupil entry 17": {**pupil, ENTRY: 17}, "19 pupil entry 19": {**pupil, ENTRY: 19},
                        "18 pupil apprentice": {"age": 18, "current_education": "UPPER_SECONDARY", "is_apprentice": True},
                        "18 left, before terminal date": {"age": 18, "current_education": "NOT_IN_EDUCATION", "is_before_child_benefit_terminal_date": True},
                        "student cat": {"age": 20, CAT: "STUDENTS_ETC"}, "student rel": {"age": 20, REL: True}, "carer oth": {"age": 50, OTH: True}}.items():
            try:
                s = sim([{"age": 45}, p], y)
                out.append(f"{y} 45+{name}: cb {s.calculate('child_benefit', y)[0]:.0f} rate {s.calculate(RATE, y)[0]:.2f} net {s.calculate(NET, y)[0]:.0f}")
            except Exception as e:
                out.append(f"{y} 45+{name}: {type(e).__name__}")
    for var, home in ((REL, [{"age": {2025: 20, 2026: 21, 2027: 22}, REL: {2025: True}}]), (OTH, [{"age": {2025: 45, 2026: 46, 2027: 47}, OTH: {2025: True}}])):
        try:
            s = sim(home, 2025)
            out.append(f"carry {var}: " + " ".join(f"{y}:{s.calculate(NET, y)[0]:.0f}" for y in (2025, 2026, 2027)))
        except Exception as e:
            out.append(f"carry {var}: {type(e).__name__}")
    pytest.fail("\n".join(out), pytrace=False)
