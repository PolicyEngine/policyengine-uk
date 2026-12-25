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



def test_a_uplift():
    own = {"tenure_type": "OWNED_OUTRIGHT"}
    out = []
    for region in ("LONDON", "NORTHERN_IRELAND"):
        home = {"region": region, **own}
        for pay in (0, 6600, 7020, 7200):
            adult = dict(age=40, employment_income=pay)
            out.append(line(f"{region[:3]} pay{pay}", 2021, [([adult], {})], home, UC))
        for pension in (3600, 4080, 4440, 4920):
            adult = dict(age=60, private_pension_income=pension)
            out.append(
                line(f"{region[:3]} pen{pension}", 2021, [([adult], {})], home, UC)
            )
    show(out)


def families(rent, kids, adults, region, pays):
    out = []
    for pay in pays:
        people = [dict(age=32, employment_income=pay)]
        people += [dict(age=31)] * (adults - 1)
        people += [dict(age=a) for a in kids]
        home = {
            "region": region,
            "rent": rent,
            "tenure_type": "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT",
        }
        out.append(line(f"{pay}", 2021, [(people, {})], home, UC))
    return out


def test_b_scotland_lone_parent():
    show(families(0, (1, 3), 1, "SCOTLAND", range(20000, 30001, 1000)))


def test_c_scotland_renting_couple():
    show(families(9000, (1, 3, 5), 2, "SCOTLAND", range(36000, 60001, 2000)))


def test_d_northern_ireland_renting_couple():
    show(families(9000, (1, 3), 2, "NORTHERN_IRELAND", range(36000, 60001, 3000)))


def test_j_scotland_four_children():
    show(families(12000, (0, 1, 3, 5), 2, "SCOTLAND", range(52000, 70001, 1000)))


def test_e_london_renting_couple():
    show(families(14000, (8, 10), 2, "LONDON", range(20000, 80001, 5000)))


CTR = ("council_tax_reduction", "newham_council_tax_reduction", "newham_council_tax_reduction_non_dep_deductions")
CLAIMS = dict(would_claim_uc=False, claims_all_entitled_benefits=True)
NOT = dict(would_claim_uc=False, claims_all_entitled_benefits=False)


def newham(year, others, tax=1800, applicant=None, facts=CLAIMS, savings=0, tag=""):
    home = {
        "region": "LONDON",
        "local_authority": "NEWHAM",
        "council_tax": tax,
        "tenure_type": "OWNED_OUTRIGHT",
        "savings": savings,
    }
    units = [([dict(age=49, **(applicant or {}))], facts)]
    units += [([dict(weekly_hours=16, **o)], NOT) for o in others]
    return line(f"{year} {tag}", year, units, home, CTR)


def test_k_newham_by_hours():
    out = []
    for year in (2023, 2025):
        for tag, person in (
            ("esa212", dict(age=23, employment_income=9464, esa_contrib=11024)),
            ("sp212", dict(age=67, employment_income=9464, state_pension=11024)),
            ("misc212", dict(age=23, employment_income=9464, miscellaneous_income=11024)),
            ("wages394", dict(age=23, employment_income=20488)),
            ("loss", dict(age=23, employment_income=20488, self_employment_income=-12000)),
        ):
            out.append(newham(year, [person], tag=tag))
        for age in (17, 18, 19, 20, 21):
            out.append(newham(year, [dict(age=age, employment_income=20488)], tag=f"age{age}"))
    show(out)


def test_f_newham():
    out = []
    for year in (2023, 2025, 2026):
        for tag, person in (
            ("bank", dict(age=23, employment_income=9464, savings_interest_income=104)),
            ("other", dict(age=23, employment_income=9464, other_investment_income=104)),
            ("other212", dict(age=23, employment_income=9464, other_investment_income=11024)),
            ("bank212", dict(age=23, employment_income=9464, savings_interest_income=11024)),
            ("maint212", dict(age=23, employment_income=9464, maintenance_income=11024)),
            ("smp212", dict(age=23, employment_income=9464, statutory_maternity_pay=11024)),
            ("ca", dict(age=23, employment_income=5460, carers_allowance=4300)),
            ("plain316", dict(age=24, employment_income=16432)),
            ("part", dict(age=24, employment_income=16432, current_education="TERTIARY", in_HE=True, is_in_full_time_education=False)),
            ("full", dict(age=24, employment_income=16432, current_education="TERTIARY", in_HE=True, is_in_full_time_education=True)),
            ("full25k", dict(age=24, employment_income=25000, current_education="TERTIARY", in_HE=True, is_in_full_time_education=False)),
            ("a18", dict(age=18, employment_income=25000)),
            ("a19", dict(age=19, employment_income=25000)),
            ("a19not", dict(age=19, employment_income=25000, current_education="NOT_IN_EDUCATION")),
            ("a20", dict(age=20, employment_income=25000)),
        ):
            out.append(newham(year, [person], tag=tag))
        rich = dict(employment_income=9464, other_investment_income=11024)
        out.append(newham(year, [dict(age=a, **rich) for a in (23, 24, 25)], tax=4000, tag="three"))
        poor = dict(employment_income=9464, savings_interest_income=11024)
        out.append(newham(year, [dict(age=a, **poor) for a in (23, 24, 25)], tax=4000, tag="threebank"))
    for pip in ({}, dict(pip_dl_category="STANDARD")):
        out.append(
            newham(2025, [dict(age=24, employment_income=16432)], 1000, pip,
                   dict(would_claim_uc=True, claims_all_entitled_benefits=True), 14000, f"pip{len(pip)}")
        )
    out.append(newham(2025, [], 1000, {}, dict(would_claim_uc=True, claims_all_entitled_benefits=True), 8000, "uc8000"))
    show(out)


NI = ("ni_employee", "ni_class_2", "ni_class_4", "national_insurance", "household_net_income")


def test_g_contributions():
    out = []
    for year, age, birth, pays, profits in (
        (2016, 65, 19510512, (14078, 14079, 14080, 14082, 14084, 14086), (70000, 200000)),
        (2021, 66, 19550512, (16116, 16118, 16122, 16124, 16128), (55000, 70000, 200000)),
        (2020, 66, 19540512, (), ()),
        (2023, 66, 19570512, (30000,), (70000,)),
        (2025, 66, 19590512, (30000,), (70000,)),
        (2023, 66, 19570512, (19986, 19988, 19990, 19992, 19994, 19996), (70000, 200000)),
        (2019, 65, 19540306, (), ()),
        (2015, 65, 19500512, (14079, 14080, 14082, 14084, 14086), (70000,)),
    ):
        for profit in profits:
            for pay in pays:
                person = dict(age=age, date_of_birth=birth, is_male=True, employment_income=pay, self_employment_income=profit)
                out.append(line(f"{year} {pay}/{profit}", year, [([person], {})], {"region": "SOUTH_EAST"}, NI))
    # Facts an ordinary user enters: age, pay and profit, with no birthday.
    for year in (2016, 2018, 2021, 2023, 2025):
        for age in (15, 16, 64, 65, 66, 67):
            person = dict(age=age, self_employment_income=30000)
            out.append(line(f"{year} age{age}", year, [([person], {})], {"region": "SOUTH_EAST"}, NI[1:4]))
    for year, age, birth, profit in (
        (2018, 65, 19530825, 70000), (2021, 65, 19551106, 30000), (2021, 66, 19551006, 30000)):
        person = dict(age=age, date_of_birth=birth, is_male=True, self_employment_income=profit)
        out.append(line(f"{year} b{birth}", year, [([person], {})], {"region": "SOUTH_EAST"}, NI))
    show(out)


def test_h_esa_week():
    out = []
    names = ("ni_class_2", "esa_exempt_work_earnings", "carers_allowance_earnings")
    for tag, person in (
        ("turns16", dict(age=16, date_of_birth=20030407, self_employment_income=7000)),
        ("turns16later", dict(age=16, date_of_birth=20030414, self_employment_income=7000)),
        ("a40 7000", dict(age=40, self_employment_income=7000)),
        ("a40 6994", dict(age=40, self_employment_income=6994)),
        ("a40 6997", dict(age=40, self_employment_income=6997)),
    ):
        out.append(line(tag, 2019, [([person], {})], {"region": "SOUTH_EAST"}, names))
    show(out)


def test_i_months_of_uplift():
    if not _has_months():
        show(["no months parameter"])
    out = []
    for region, rent, kids, adults, pays in (
        ("SCOTLAND", 0, (1, 3), 1, range(20000, 30001, 1000)),
        ("SCOTLAND", 9000, (1, 3, 5), 2, range(36000, 60001, 2000)),
        ("LONDON", 14000, (8, 10), 2, range(20000, 80001, 5000)),
    ):
        for pay in pays:
            people = [dict(age=32, employment_income=pay)]
            people += [dict(age=31)] * (adults - 1) + [dict(age=a) for a in kids]
            home = {"region": region, "rent": rent, "tenure_type": "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"}
            out.append(line(f"{region[:3]}{len(kids)} {pay}", 2021, [(people, {})], home, ("universal_credit", "scottish_child_payment", "household_net_income"), reform=ALL_YEAR))
    show(out)


def _has_months():
    p = CountryTaxBenefitSystem().parameters.gov.dwp.universal_credit.standard_allowance
    return hasattr(p, "temporary_increase")
