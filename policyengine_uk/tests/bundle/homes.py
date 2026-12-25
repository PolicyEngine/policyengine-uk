"""Made-up households that several joined changes touch at once."""

from random import Random

YEARS = range(2015, 2031)
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
PLACE = {
    "ENGLAND": [("SOUTH_EAST", "MAIDSTONE"), ("LONDON", "MERTON"), ("LONDON", "NEWHAM"),
                ("LONDON", "KINGSTON_UPON_THAMES"), ("SOUTH_EAST", "OXFORD"), ("LONDON", "WESTMINSTER")],
    "WALES": [("WALES", "CARDIFF")],
    "SCOTLAND": [("SCOTLAND", "GLASGOW_CITY")],
    "NORTHERN_IRELAND": [("NORTHERN_IRELAND", "BELFAST")],
}
KINDS = ["social", "joint", "disabled_worker", "student", "couple", "scottish_child",
         "northern_ireland", "childcare", "pensioner", "uc_worker"]


ENTERED = ["social", "joint", "scottish_child", "northern_ireland"]


def draw(year, count, seed=1225):
    """Two sets of homes: rents worked out by the model, and rents entered."""
    r = Random(seed * 10_000 + year)
    first = [home(r, KINDS[i % len(KINDS)], year, False) for i in range(count)]
    return first, [home(r, ENTERED[i % len(ENTERED)], year, True) for i in range(count // 2)]


def adult(r, year, age=None):
    p = {"age": age if age is not None else r.choice([19, 20.5, 22.4, 24.6, 27, 35, 41, 50, 58, 64.5])}
    if r.random() < 0.6:
        p["employment_income"] = r.choice([3000, 7000, 9500, 12000, 16000, 21000, 30000, 52000])
        p["hours_worked"] = 52 * r.choice([10, 16, 24, 30, 37])
    if r.random() < 0.12:
        p["self_employment_income"] = r.choice([4000, 11000, 26000, 60000])
        p.setdefault("hours_worked", 52 * 30)
    if r.random() < 0.2:
        p["savings_interest_income"] = r.choice([300, 1500, 2500, 7000])
    if r.random() < 0.1:
        p["dividend_income"] = r.choice([900, 2600])
    if r.random() < 0.18:
        p["property_rental_income"] = r.choice([900, 5000, 11000])
        p["property_income"] = p["property_rental_income"] * r.choice([0.5, 0.95])
        if r.random() < 0.5:
            p["property_finance_costs"] = r.choice([400, 3000])
    if r.random() < 0.12:
        p["gift_aid"] = r.choice([100, 800])
    if r.random() < 0.15:
        p["student_loan_plan"] = r.choice(["PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"])
        p["student_loan_balance"] = r.choice([900, 30000])
    if r.random() < 0.08:
        p["claims_veteran_employer_ni_relief"] = True
    if r.random() < 0.08:
        p["claims_special_tax_site_employer_ni_relief"] = True
    if r.random() < 0.06:
        p["is_apprentice"] = True
    if r.random() < 0.06:
        p["esa_contrib_reported"] = 4000
    if r.random() < 0.05:
        p["jsa_contrib_reported"] = 1500
    return p


def disability(r, p, nation, year):
    level = r.choice(["STANDARD", "ENHANCED"])
    if nation == "SCOTLAND" and year >= 2022 and r.random() < 0.6:
        p["adp_daily_living_category"] = level
    elif r.random() < 0.25:
        p["dla_sc_category"] = r.choice(["LOWER", "MIDDLE", "HIGHER"])
    else:
        p[r.choice(["pip_dl_category", "pip_m_category"])] = level
    if r.random() < 0.15:
        p["meets_wtc_schedule_1"] = False


def child(r, nation, year, foster=0.0):
    p = {"age": r.choice([1, 3, 3.5, 6, 9, 10, 12, 15]), "is_male": r.random() < 0.5}
    if r.random() < foster:
        p["is_looked_after_by_local_authority"] = True
    if r.random() < (0.5 if nation == "SCOTLAND" else 0.12):
        category = r.choice(["LOWER", "MIDDLE", "HIGHER"])
        if nation == "SCOTLAND" and year >= 2021:
            p["cdp_care_category"] = category
        else:
            p["dla_sc_category"] = category
        p["has_non_resident_overnight_carer"] = r.random() < 0.4
    if r.random() < 0.3:
        p["childcare_expenses"] = r.choice([2000, 7000])
    return p


def home(r, kind, year, entered):
    """``entered``: every home in the simulation gives benunit_rent and cdp_care,
    because an amount given for one family or child makes the others' nil."""
    nation = {"scottish_child": "SCOTLAND", "northern_ireland": "NORTHERN_IRELAND"}.get(kind) or r.choice(NATIONS)
    region, authority = r.choice(PLACE[nation])
    h = {"region": region, "country": nation, "local_authority": authority,
         "council_tax": r.choice([900, 1500, 2400]), "savings": r.choice([0, 0, 3000, 6400, 9000, 13000, 18000])}
    tenure = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY", "OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"])
    if kind in ("social", "joint", "disabled_worker", "scottish_child"):
        tenure = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_FROM_HA", "RENT_PRIVATELY"])
    h["tenure_type"] = tenure
    rents = tenure.startswith("RENT")
    if rents:
        h["rent"] = r.choice([4800, 6000, 9600, 12000])
        if r.random() < 0.75:
            h["num_bedrooms"] = r.randint(1, 5)
    foster = 0.4 if kind in ("social", "joint", "northern_ireland") else 0.05
    families = []

    def family(first=None, partner=0.4, children=0.6, **facts):
        people = [first or adult(r, year)]
        if r.random() < partner:
            people.append(adult(r, year))
            facts["is_married"] = r.random() < 0.8
        for p in people:
            if r.random() < 0.05:
                p["is_housing_benefit_approved_foster_parent_without_placement"] = True
        if r.random() < children:
            people += [child(r, nation, year, foster) for _ in range(r.randint(1, 3))]
        families.append((people, facts))
        return people, facts

    if kind == "student":
        s = adult(r, year, r.choice([19, 20, 22]))
        s.update(maintenance_loan_in_higher_education=True, maintenance_loan_care_leaver=r.random() < 0.6)
        if r.random() < 0.5:   # lives with parents
            people, _ = family(children=0.3)
            families.append(([s], {}))
        else:
            family(first=s, children=0.3)
    elif kind == "couple":
        people, facts = family(partner=1)
        facts["is_married"] = True
        people[1]["employment_income"] = r.choice([0, 5000, 11800])
        if r.random() < 0.6:
            people[r.randint(0, 1)].update(property_rental_income=5000, property_income=4200, property_finance_costs=3000)
    elif kind == "childcare":
        people, facts = family(partner=0.5, children=1)
        people[0].update(employment_income=r.choice([98000, 112000, 130000, 149000]), hours_worked=52 * 40,
                         coronavirus_critical_worker_extra_income=r.choice([0, 15000, 40000]))
        facts["would_claim_uc"] = False
        for p in people:
            if p["age"] < 12:
                p["childcare_expenses"] = 6000
    elif kind == "pensioner":
        people, facts = family(first=adult(r, year, r.choice([67, 70, 78])), partner=0.6, children=0.1)
        for p in people:
            if p["age"] > 60:
                p["state_pension_reported"] = r.choice([0, 5000, 8000])
                p["private_pension_income"] = r.choice([0, 3000, 12000])
    else:
        family()
    if kind in ("social", "joint", "scottish_child", "northern_ireland") and r.random() < 0.8:
        for p in families[0][0]:   # low pay, so that rent support is due
            if "employment_income" in p:
                p["employment_income"] = r.choice([0, 3000, 7000, 9500, 12000])
            p.pop("self_employment_income", None)
    if kind == "joint":
        for _ in range(r.randint(1, 2)):
            family(partner=0.2, children=0.3, liable_for_share_of_household_rent=True)
        if entered and rents:
            parts = [1] + [r.choice([1, 2, 3]) for _ in families[1:]]
            for (_, facts), part in zip(families, parts):
                facts["benunit_rent"] = round(h["rent"] * part / sum(parts), 2)
            rest = h["rent"] - sum(f["benunit_rent"] for _, f in families[1:])
            families[0][1]["benunit_rent"] = round(rest, 2)
    joint_count = len(families)
    if rents and r.random() < (0.6 if kind in ("social", "joint", "northern_ireland") else 0.15):
        families.append(([adult(r, year, r.choice([22, 30, 45]))], {}))
        if len(families) > 2 and r.random() < 0.3 and joint_count > 1:
            families[-1][1]["non_dependant_normally_resides_with"] = r.choice(["HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"])
    families[0][0][0]["is_household_head"] = True

    if entered:
        for j, (people, facts) in enumerate(families):
            if rents:
                facts.setdefault("benunit_rent", 0 if kind == "joint" or j else h["rent"])
            for p in people:
                if "cdp_care_category" in p:
                    p["cdp_care"] = r.choice([900, 2000, 2990, 3990, 5900])

    # Older benefits and tax credits are paid from reports.
    old_rules = r.random() < {"uc_worker": 0.1, "northern_ireland": 0.8 if year < 2018 else 0.5}.get(kind, 0.55)
    for people, facts in families:
        first = people[0]
        if old_rules:
            facts.update(would_claim_uc=False, would_claim_uc_at_legacy_closure=False)
            if rents:
                first["housing_benefit_reported"] = 3000
            if year <= 2024:
                first["working_tax_credit_reported"] = 1000
                if len(people) > 1:
                    first["child_tax_credit_reported"] = 1000
        first["council_tax_benefit_reported"] = 100
    if kind == "disabled_worker" or r.random() < 0.15:
        p = families[0][0][0]
        disability(r, p, nation, year)
        if kind == "disabled_worker":
            p["employment_income"] = r.choice([500, 4000, 7000, 11000])
            p["hours_worked"] = 52 * r.choice([16, 20, 30])
    if nation == "NORTHERN_IRELAND" and r.random() < 0.6:
        p = families[0][0][0]
        p.update(pip_dl_category="STANDARD", pre_transfer_dla_weekly=r.choice([90.0, 139.75]),
                 ni_pip_supplementary_payment_weeks=r.choice([20, 52]))
    return dict(kind=kind, household=h, families=families)


def situation(homes, year):
    """The simulation input, with each person's and family's household number."""
    data = {"people": {}, "benunits": {}, "households": {}}
    person_home, family_home = [], []
    for i, one in enumerate(homes):
        everyone = []
        for j, (people, facts) in enumerate(one["families"]):
            names = [f"p{i}_{j}_{k}" for k in range(len(people))]
            for name, p in zip(names, people):
                data["people"][name] = {k: {year: v} for k, v in p.items()}
                person_home.append(i)
            data["benunits"][f"b{i}_{j}"] = {"members": names} | {k: {year: v} for k, v in facts.items()}
            family_home.append(i)
            everyone += names
        data["households"][f"h{i}"] = {"members": everyone} | {k: {year: v} for k, v in one["household"].items()}
    return data, person_home, family_home
