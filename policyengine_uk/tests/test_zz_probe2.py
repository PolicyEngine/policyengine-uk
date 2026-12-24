import numpy as np
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_probe import KID, S, TEEN, couple, lone, teen

PAY = {"employment_income": 12_000}
CASES = {
    # members, benunit inputs
    "couple, nothing entered": (couple(PAY), {}),
    "couple, is_couple entered": (couple(PAY), {"is_couple": True}),
    "couple 24, nothing entered": (couple(PAY, age=24), {}),
    "couple 24, unmarried": (couple(PAY, age=24), {"is_married": False}),
    "partner a student": (
        couple({**PAY, "maintenance_loan_in_higher_education": True}),
        {},
    ),
    "teen tax entered 500": (teen(income_tax=500, **PAY), {}),
    "teen tax entered 500 esa": (
        teen(income_tax=500, esa_contrib_reported=2_000, **PAY),
        {},
    ),
    "teen ni entered 50 ssp": (
        teen(national_insurance=50, statutory_sick_pay=1_000, **PAY),
        {},
    ),
    "teen negative ssp": (teen(statutory_sick_pay=-500, **PAY), {}),
    "teen negative esa": (
        teen(employment_income=15_000, esa_contrib_reported=-500),
        {},
    ),
    "teen negative lump": (teen(lump_sum_income=-500, **PAY), {}),
    "teen loss": (teen(trading_loss=20_000, **PAY), {}),
    "limit exact esa": (
        teen(savings_interest_income=0, esa_contrib_reported=3_000)[:2]
        + [{**TEEN, "tax_free_savings_income": 20_107.23, "esa_contrib_reported": 3e3}],
        {},
    ),
    "limit penny over esa": (
        [S, KID]
        + [
            {
                **TEEN,
                "tax_free_savings_income": 20_107.23,
                "lump_sum_income": 0.01,
                "esa_contrib_reported": 3e3,
            }
        ],
        {},
    ),
    "limit 3 parts": (
        [S, KID]
        + [
            {
                **TEEN,
                "tax_free_savings_income": 7_035.55,
                "lump_sum_income": 6_035.84,
                "private_transfer_income": 7_035.84,
                "esa_contrib_reported": 13_001.37,
            }
        ],
        {},
    ),
    "teen gift aid wages 60000 esa": (
        teen(employment_income=60_000, esa_contrib_reported=2_000, gift_aid=1_000),
        {},
    ),
    "teen gift aid wages 60000": (teen(employment_income=60_000, gift_aid=1_000), {}),
    "teen 101000 esa 5000": (
        teen(employment_income=101_000, esa_contrib_reported=5_000),
        {},
    ),
    "teen 101000": (teen(employment_income=101_000), {}),
    "two teens one esa": (
        [
            S,
            KID,
            {**TEEN, "employment_income": 5_000},
            {**TEEN, "employment_income": 13_000, "esa_contrib_reported": 1_000},
        ],
        {},
    ),
    "student esa own": (lone(esa_contrib_reported=9_000, statutory_sick_pay=9_000), {}),
}
NAMES = [
    "childcare_grant",
    "childcare_grant_estimated_dependants_income",
    "dependants_grants_partner_income",
    "student_support_dependants_income",
    "student_support_partner_income",
]


def table(cases, year=2026):
    people, benunits, households = {}, {}, {}
    for n, (members, unit) in enumerate(cases):
        names = [f"p{n}_{i}" for i in range(len(members))]
        for name, m in zip(names, members):
            people[name] = {k: {year: v} for k, v in m.items()}
        benunits[f"b{n}"] = {
            "members": names,
            **{k: {year: v} for k, v in unit.items()},
        }
        households[f"h{n}"] = {"members": names, "region": {year: "LONDON"}}
    s = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    first = np.cumsum([0] + [len(c[0]) for c in cases[:-1]])
    names = [n for n in NAMES if n in s.tax_benefit_system.variables]
    values = np.array([np.asarray(s.calculate(n, year))[first] for n in names]).T
    return names, values


def test_values():
    lines = []
    names, together = table(list(CASES.values()))
    for (label, case), row in zip(CASES.items(), together):
        _, one = table([case])
        text = " | ".join(f"{v:.2f}" for v in one[0])
        if not np.allclose(one[0], row, atol=0.004):
            text += "   TOGETHER " + " | ".join(f"{v:.2f}" for v in row)
        lines.append(f"{label}: {text}")
    raise AssertionError("\n" + "\n".join([", ".join(names)] + lines))
