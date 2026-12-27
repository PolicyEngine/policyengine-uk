Some homes need over 800 nested Python calls, near Python's limit of 1,000

**What happens.** `household_net_income` for one kind of home nests calls so deep that a program which is itself some 180 calls deep gets a `RecursionError`. Python stops at 1,000 nested calls, and the caller's own count too.

The home has a couple on either side of pension age, on income-related Employment and Support Allowance and Child Tax Credit, and a grown-up child who cares for one of them and has Universal Credit with the carer element. Nested calls that the calculation needs, above the caller's own:

| Year | Calls | Variables in the chain |
|---|---:|---:|
| 2019-20 | 752 | 90 |
| 2020-21 | 819 | 98 |
| 2021-22 | 819 | 98 |
| 2026-27 | 306 | 36 |

Each variable takes about eight calls. A change that puts one more variable into the chain takes eight of the 180 that are left, and one that works out a benefit again in a branch can take a hundred or more.

**Example** (version 3.24.1)

```python
from policyengine_uk import Simulation

YEAR = 2021
people = {
    "parent": {"age": 55, "pip_dl_category": "STANDARD", "esa_income_reported": 7_146, "child_tax_credit_reported": 2_500},
    "partner": {"age": 73, "aa_category": "LOWER", "state_pension_reported": 4_079},
    "child": {"age": 8},
    "carer": {
        "age": 29,
        "employment_income": 9_450,
        "weekly_hours": 20,
        "pip_dl_category": "STANDARD",
        "uc_has_regular_and_substantial_caring_responsibilities": True,
    },
}
families = {
    "couple": {"members": ["parent", "partner", "child"], "would_claim_uc": False},
    "carer_family": {"members": ["carer"], "would_claim_uc": True},
}
home = {"members": list(people), "region": "NORTH_WEST", "tenure_type": "OWNED_OUTRIGHT", "council_tax": 2_390}


def dated(values):
    return {k: v if k == "members" else {YEAR: v} for k, v in values.items()}


def net_income():
    simulation = Simulation(
        situation={
            "people": {name: dated(v) for name, v in people.items()},
            "benunits": {name: dated(v) for name, v in families.items()},
            "households": {"home": dated(home)},
        }
    )
    return simulation.calculate("household_net_income", YEAR)[0]


def called_from(depth):
    return net_income() if depth == 0 else called_from(depth - 1)


print(called_from(0))
print(called_from(200))  # RecursionError
```

**Why.** The chain goes round the same benefits more than once. In 2021-22 it runs from Council Tax Reduction to Universal Credit, its benefit cap, Child Tax Credit and Pension Credit, then through Working Tax Credit and Income Support to the severe disability premium of the person cared for. That asks for the carer's Universal Credit award, whose housing costs element asks whether a non-dependant has Pension Credit (`uc_non_dep_receives_pension_credit`). This starts a second round in a branch, down to income-related Employment and Support Allowance and, below it, income tax and Carer's Allowance.

**What would shorten it**
- Leave the housing costs element's question out where it can't matter. The carer's home is owned outright, so there is no rent to take a contribution off, but the contribution is worked out all the same. Asking for the rent first would take out the second round, and more than half of the chain's variables come after that question.
- Work out the end of the chain early. Its last 20 or so variables are income tax and Carer's Allowance, which lead to no means-tested benefit. If the formulas at the top ask for them first, they are stored by the time that the bottom asks.
- `is_WTC_eligible` asks for the whole Income Support award to learn whether a person of 16 to 19 is on it. It could ask only where somebody has that age.

A test could keep it so: this home, in each year, under a limit of some 600.
