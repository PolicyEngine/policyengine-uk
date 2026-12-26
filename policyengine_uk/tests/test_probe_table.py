"""Made-up households: a table of amounts. Fails on purpose, to print it."""

import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

KNOWN = set(CountryTaxBenefitSystem().variables)


def by_year(inputs, year):
    return {
        k: v if isinstance(v, dict) else {year: v}
        for k, v in inputs.items()
        if k in KNOWN
    }


def run(year, units, home, outputs, reform=None):
    """units: a list of (people, facts); amounts for the whole home."""
    s = {"people": {}, "benunits": {}, "households": {}}
    everyone = []
    for g, (members, facts) in enumerate(units):
        names = [f"u{g}p{i}" for i in range(len(members))]
        for n, p in zip(names, members):
            s["people"][n] = by_year(p, year)
        s["benunits"][f"u{g}"] = {"members": names, **by_year(facts, year)}
        everyone += names
    s["households"]["home"] = {"members": everyone, **by_year(home, year)}
    sim = Simulation(situation=s, reform=reform)
    return [
        f"{sim.calculate(o, year, map_to='household').tolist()[0]:.2f}"
        if o in KNOWN
        else "-"
        for o in outputs
    ]


def line(tag, *args, **kw):
    try:
        return f"{tag}: " + " ".join(run(*args, **kw))
    except Exception as e:  # noqa
        return f"{tag}: ERR {type(e).__name__} {str(e)[:90]}"


def show(lines):
    packed, text = [], ""
    for row in lines:
        if len(text) + len(row) > 380:
            packed.append(text)
            text = ""
        text += row + " ; "
    pytest.fail("\n" + "\n".join([*packed, text]), pytrace=False)


UC = (
    "universal_credit",
    "uc_maximum_amount",
    "uc_earned_income_before_work_allowance",
    "uc_work_allowance",
    "uc_unearned_income",
    "northern_ireland_energy_payment",
    "scottish_child_payment",
    "council_tax_benefit",
    "household_net_income",
)
ALL_YEAR = {
    "gov.dwp.universal_credit.standard_allowance.temporary_increase.months": {
        "2021": 12
    }
}




def test_m_newham_plain():
    out = []
    names = ("council_tax_reduction", "newham_council_tax_reduction_non_dep_deductions", "council_tax", "universal_credit")
    for year in (2023, 2025, 2026):
        for age in (18, 19, 20):
            for tag, home in (
                ("tax", dict(region="LONDON", local_authority="NEWHAM", council_tax=1800, tenure_type="OWNED_OUTRIGHT")),
                ("notax", dict(region="LONDON", local_authority="NEWHAM")),
            ):
                first = dict(age=49)
                other = dict(age=age, employment_income=25000)
                out.append(line(f"{year} {age} {tag} two units", year, [([first], {}), ([other], {})], home, names))
                out.append(line(f"{year} {age} {tag} one unit", year, [([first, other], {})], home, names))
    show(out)


def test_n_esa():
    out = []
    names = ("ni_class_2", "esa_exempt_work_earnings", "esa_exempt_work_higher_earnings_limit", "esa_income", "household_net_income")
    for profit in (6990, 6994, 6995, 6997, 6998):
        person = dict(age=40, self_employment_income=profit, weekly_hours=10, esa_income_reported=5000)
        out.append(line(f"{profit}", 2019, [([person], dict(would_claim_uc=False))], {"region": "SOUTH_EAST"}, names))
    show(out)


def test_o_uplift():
    out = []
    home = {"region": "SCOTLAND", "rent": 12000, "tenure_type": "RENT_FROM_COUNCIL"}
    for pay in (62000, 62500, 63000, 63400):
        people = [dict(age=32, employment_income=pay), dict(age=31)] + [dict(age=a) for a in (0, 1, 3, 5)]
        out.append(line(f"{pay}", 2021, [(people, {})], home, UC))
    show(out)
