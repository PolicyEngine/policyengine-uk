"""Prints the awards of made-up homes. It always fails, so that the log shows them."""

import numpy as np

from policyengine_uk import CountryTaxBenefitSystem, Simulation

Q = "has_qualifying_site_or_mooring_liability"
S = "qualifying_site_or_mooring_provider_is_social"
KNOWN = set(CountryTaxBenefitSystem().variables)
AREAS = {
    "LON": ("ENGLAND", "LONDON", "INNER_SOUTH_EAST_LONDON"),
    "BAR": ("ENGLAND", "YORKSHIRE", "BARNSLEY"),
    "CAR": ("WALES", "WALES", "CARDIFF"),
    "GLA": ("SCOTLAND", "SCOTLAND", "GREATER_GLASGOW"),
    "BEL": ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
}


def simulate(families, area="LON", year=2026, axes=None, **home):
    """families: (people, facts). A person is (age, facts)."""
    out = {"people": {}, "benunits": {}, "households": {}}

    def dated(facts):
        return {
            k: v if isinstance(v, dict) else {year: v}
            for k, v in facts.items()
            if k not in (Q, S) or k in KNOWN
        }

    names = []
    for i, (people, facts) in enumerate(families):
        mine = []
        for j, (age, more) in enumerate(people):
            n = f"p{i}_{j}"
            mine.append(n)
            base = {
                "age": age,
                "state_pension": 0,
                "employment_income": 0,
                "is_household_head": i == 0 and j == 0,
            }
            out["people"][n] = dated({**base, **more})
        names += mine
        pension = people[0][0] >= 67
        base = {
            "would_claim_uc": not pension,
            "would_claim_housing_benefit": pension,
            "would_claim_pc": False,
            "is_married": False,
        }
        out["benunits"][f"b{i}"] = {"members": mine, **dated({**base, **facts})}
    country, region, brma = AREAS[area]
    base = {
        "country": country,
        "region": region,
        "brma": brma,
        "tenure_type": "OWNED_OUTRIGHT",
        "accommodation_type": "MOBILE",
        "num_bedrooms": 1,
    }
    out["households"]["h"] = {
        "members": names,
        **dated({k: v for k, v in {**base, **home}.items() if v is not None}),
    }
    if axes:
        out["axes"] = axes
    return Simulation(situation=out)


def one(age=42, pay=0, site=True, social=False, person=None, children=(), **facts):
    facts = {Q: site, S: social, **facts}
    if site is None:
        facts.pop(Q)
        facts.pop(S)
    return (
        [(age, {"employment_income": pay, **(person or {})})]
        + [(c, {}) for c in children],
        facts,
    )


def couple(a=42, b=40, site=True, **facts):
    return ([(a, {}), (b, {})], {"is_married": True, Q: site, **facts})


def adult(age=42, **facts):
    return ([(age, {})], {"would_claim_uc": False, "would_claim_housing_benefit": False, **facts})


NET = {"employment_income": 0}
HOMES = {
    "01 single 42 London 5200": ([one()], dict(rent=5200)),
    "02 single 72 5200": ([one(72)], dict(rent=5200)),
    "03 single 42, inputs False": ([one(site=False)], dict(rent=5200)),
    "04 single 42, inputs left out": ([one(site=None)], dict(rent=5200)),
    "05 single 72, inputs False": ([one(72, site=False)], dict(rent=5200)),
    "06 single 42, no rent": ([one()], dict()),
    "07 social, 1 spare": ([one(social=True)], dict(rent=5200, num_bedrooms=2)),
    "08 social, 2 spare": ([one(social=True)], dict(rent=5200, num_bedrooms=3)),
    "09 private, 2 spare": ([one()], dict(rent=5200, num_bedrooms=3)),
    "10 Barnsley 4979.99": ([one()], dict(rent=4979.99, area="BAR")),
    "11 Barnsley 4980": ([one()], dict(rent=4980, area="BAR")),
    "12 Barnsley 4980.01": ([one()], dict(rent=4980.01, area="BAR")),
    "13 Barnsley social 6000": ([one(social=True)], dict(rent=6000, area="BAR")),
    "14 lone parent 9000, 1158.60": ([one(35, 9000, children=(6,))], dict(rent=1158.60, num_bedrooms=2)),
    "15 lone parent 9000, no input": ([one(35, 9000, site=None, children=(6,))], dict(rent=1158.60, num_bedrooms=2)),
    "16 pensioner capital 16000": ([one(73, housing_benefit_assessable_capital=16000)], dict(rent=5200)),
    "17 pensioner capital 16000.01": ([one(73, housing_benefit_assessable_capital=16000.01)], dict(rent=5200)),
    "18 three owners 7200,0,0": ([one(benunit_rent=7200), one(benunit_rent=0), one(benunit_rent=0)], dict(rent=7200, num_bedrooms=3)),
    "19 three owners 6000,600,600": ([one(benunit_rent=6000), one(benunit_rent=600), one(benunit_rent=600)], dict(rent=7200, num_bedrooms=3)),
    "20 three owners 7200 each": ([one(benunit_rent=7200), one(benunit_rent=7200), one(benunit_rent=7200)], dict(rent=7200, num_bedrooms=3)),
    "21 three owners none entered": ([one(), one(), one()], dict(rent=7200, num_bedrooms=3)),
    "22 three owners first only 5760": ([one(benunit_rent=5760), one(), one()], dict(rent=5760, num_bedrooms=3)),
    "23 single and couple 12000, 11000/1000": ([one(35, benunit_rent=11000), couple(39, 42, benunit_rent=1000, would_claim_uc=False)], dict(rent=12000, num_bedrooms=2)),
    "24 couple UC, single HB 5400 none entered": ([couple(), one(72)], dict(rent=5400, num_bedrooms=2)),
    "25 couple UC, single HB 5400 each": ([couple(benunit_rent=5400), one(72, benunit_rent=5400)], dict(rent=5400, num_bedrooms=2)),
    "26 separate 5200, 2600 rent 7800": ([one(benunit_rent=5200), one(benunit_rent=2600)], dict(rent=7800, num_bedrooms=2)),
    "27 separate 5200, 2600 rent left out": ([one(benunit_rent=5200), one(benunit_rent=2600)], dict(num_bedrooms=2)),
    "28 two pensioners 5200, 2600, adult 42": ([one(72, benunit_rent=5200), one(72, benunit_rent=2600), adult()], dict(rent=7800, num_bedrooms=3)),
    "29 the same by personal_rent": ([one(72, person=dict(personal_rent=5200)), one(72, person=dict(personal_rent=2600)), ([(42, {"personal_rent": 0})], {"would_claim_uc": False, "would_claim_housing_benefit": False})], dict(rent=7800, num_bedrooms=3)),
    "30 two pensioners none entered, adult": ([one(72), one(72), adult()], dict(rent=7800, num_bedrooms=3)),
    "31 head pays nothing, owner 42": ([adult(45), one()], dict(rent=5200, num_bedrooms=2)),
    "32 head pays nothing, owner 72": ([adult(45), one(72)], dict(rent=5200, num_bedrooms=2)),
    "33 owner 42 with adult 42": ([one(), adult()], dict(rent=5200, num_bedrooms=2)),
    "34 owner 72 with adult 42": ([one(72), adult()], dict(rent=5200, num_bedrooms=2)),
    "35 owner 42 with adult 20": ([one(), adult(20)], dict(rent=5200, num_bedrooms=2)),
    "36 owner 42 with adult 21": ([one(), adult(21)], dict(rent=5200, num_bedrooms=2)),
    "37 NI private 5200": ([one()], dict(rent=5200, area="BEL")),
    "38 NI social 1 spare 5200": ([one(social=True)], dict(rent=5200, num_bedrooms=2, area="BEL")),
    "39 NI social 2 spare 6000, pay 20400": ([one(42, 20400, social=True)], dict(rent=6000, num_bedrooms=3, area="BEL")),
    "40 NI social 2 spare 6000, pay 19600": ([one(42, 19600, social=True)], dict(rent=6000, num_bedrooms=3, area="BEL")),
    "41 NI council tenant 2 spare 6000, pay 20400": ([one(42, 20400, site=None)], dict(rent=6000, num_bedrooms=3, area="BEL", tenure_type="RENT_FROM_COUNCIL")),
    "42 NI two owners 3600 social, child 9": ([one(children=(9,), social=True), one(social=True)], dict(rent=3600, num_bedrooms=3, area="BEL")),
    "43 NI pensioner social 3 beds 6000": ([one(72, social=True)], dict(rent=6000, num_bedrooms=3, area="BEL")),
    "44 NI 2017 2400": ([one()], dict(rent=2400, area="BEL", year=2017)),
    "45 NI 2018 2400": ([one()], dict(rent=2400, area="BEL", year=2018)),
    "46 NI 2017 no input": ([one(site=None)], dict(rent=2400, area="BEL", year=2017)),
    "47 GB 2015 2400": ([one()], dict(rent=2400, year=2015)),
    "48 rented council, input True": ([one()], dict(rent=5200, tenure_type="RENT_FROM_COUNCIL")),
    "49 rented council, no input": ([one(site=None)], dict(rent=5200, tenure_type="RENT_FROM_COUNCIL")),
    "50 rented private, head, lodger input True": ([one(site=False), one(72)], dict(rent=5200, tenure_type="RENT_PRIVATELY", num_bedrooms=2)),
    "51 rented private, neither": ([one(site=None), one(72, site=None)], dict(rent=5200, tenure_type="RENT_PRIVATELY", num_bedrooms=2)),
    "52 pensioner type unknown 20000": ([one(72)], dict(rent=20000, accommodation_type=None)),
    "53 pensioner mobile 20000": ([one(72)], dict(rent=20000)),
    "54 continuing HB 2018 5200": ([one(42, would_claim_uc=False, would_claim_housing_benefit=True, housing_benefit_reported=100)], dict(rent=5200, year=2018)),
    "55 specified accommodation": ([one(42, would_claim_housing_benefit=True, in_specified_or_temporary_accommodation=True)], dict(rent=5200)),
    "56 2023 owner 43, 9000, 7200": ([one(43, 9000)], dict(rent=7200, num_bedrooms=4, year=2023)),
    "57 Glasgow lone parent 30000, child 6": ([one(35, 30000, children=(6,))], dict(rent=5200, num_bedrooms=2, area="GLA")),
    "58 parent two children 0.05": ([one(35, 9000, children=(2, 8))], dict(rent=0.05, num_bedrooms=2)),
    "59 renter two children 0.05": ([one(35, 9000, site=None, children=(2, 8))], dict(rent=0.05, num_bedrooms=2, tenure_type="RENT_PRIVATELY")),
    "60 renter two children 0": ([one(35, 9000, site=None, children=(2, 8))], dict(rent=0, num_bedrooms=2, tenure_type="RENT_PRIVATELY")),
    "61 pensioner 25.99": ([one(72)], dict(rent=25.99)),
    "62 renter pensioner 25.99": ([one(72, site=None)], dict(rent=25.99, tenure_type="RENT_PRIVATELY")),
    "63 renter pensioner mobile 40000": ([one(72, site=None)], dict(rent=40000, tenure_type="RENT_PRIVATELY")),
    "64 owner not liable entered": ([one(benunit_is_rent_liable=False)], dict(rent=5200)),
    "65 council tenant not liable entered": ([one(site=None, benunit_is_rent_liable=False)], dict(rent=3600, tenure_type="RENT_FROM_COUNCIL")),
    "66 owner also lodges, 72": ([adult(45), one(72, person=dict(rent_paid_as_lodger=2600))], dict(rent=5200, num_bedrooms=2)),
    "67 owner also lodges, 42": ([adult(45), one(42, person=dict(rent_paid_as_lodger=2600))], dict(rent=5200, num_bedrooms=2)),
    "68 Belfast lone parent social 20000": ([one(35, children=(6,), social=True)], dict(rent=20000, num_bedrooms=2, area="BEL")),
    "69 entered 2025, calculated 2026": None,
    "70 mixed-age couple 70, 60": ([([(70, {}), (60, {})], {"is_married": True, Q: True, "would_claim_uc": True, "would_claim_housing_benefit": False})], dict(rent=5200)),
    "71 two owners, second with adult son 25": ([one(), ([(50, {}), (25, {})], {Q: True})], dict(rent=5200, num_bedrooms=3)),
    "72 owner 42 private, mortgage": ([one()], dict(rent=5200, tenure_type="OWNED_WITH_MORTGAGE", mortgage_interest_repayment=3000)),
}
OUT = [
    "uc_housing_costs_element",
    "universal_credit",
    "housing_benefit",
    "uc_non_dep_deductions",
    "housing_benefit_non_dep_deductions",
    "housing_benefit_eligible",
]


def show(sim, year):
    parts = [
        ",".join(f"{v:.4f}" for v in np.asarray(sim.calculate(n, year), dtype=float))
        for n in OUT
    ]
    net = ",".join(f"{v:.4f}" for v in sim.calculate("household_net_income", year))
    return " | ".join(parts + [net])


def test_homes():
    lines = ["DIAG home | UC housing | UC | HB | UC ded | HB ded | HB eligible | net income"]
    for name, spec in HOMES.items():
        try:
            if spec is None:
                people = {"p": {"age": {2025: 42}, "employment_income": {2025: 0}, "state_pension": {2025: 0}}}
                facts = {"members": ["p"], Q: {2025: True}, "would_claim_uc": {2025: True}}
                if Q not in KNOWN:
                    facts.pop(Q)
                sim = Simulation(
                    situation={
                        "people": people,
                        "benunits": {"b": facts},
                        "households": {
                            "h": {
                                "members": ["p"],
                                "region": {2025: "LONDON"},
                                "brma": {2025: "INNER_SOUTH_EAST_LONDON"},
                                "tenure_type": {2025: "OWNED_OUTRIGHT"},
                                "accommodation_type": {2025: "MOBILE"},
                                "rent": {2025: 5200, 2026: 5200},
                            }
                        },
                    }
                )
                year = 2026
            else:
                families, home = spec
                home = dict(home)
                year = home.get("year", 2026)
                sim = simulate(families, **home)
            text = show(sim, year)
            extra = ""
            if name[:2] == "56":
                extra = f" | CoL {sim.calculate('cost_of_living_support_payment', year)[0]:.2f}" if "cost_of_living_support_payment" in KNOWN else ""
            lines.append(f"DIAG {name} | {text}{extra}")
        except Exception as error:
            lines.append(f"DIAG {name} | ERROR {type(error).__name__} {str(error)[:150]}")
    pairs = [" ## ".join(lines[i : i + 2]) for i in range(0, len(lines), 2)]
    raise AssertionError("\n".join(pairs))


def test_axes():
    lines = []
    for age in (42, 73):
        family = one(age, site=None)
        sim = simulate(
            [family],
            rent=3600,
            tenure_type="RENT_FROM_COUNCIL",
            axes=[
                [
                    {"name": "benunit_is_rent_liable", "period": "2026", "index": -1, "count": 1, "min": True, "max": True},
                    {"name": "employment_income", "period": "2026", "index": 0, "count": 3, "min": 0, "max": 2},
                ]
            ],
        )
        lines.append(f"DIAG axis {age} | {show(sim, 2026)}")
    raise AssertionError("\n".join(lines))
