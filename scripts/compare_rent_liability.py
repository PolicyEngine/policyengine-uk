"""Compare rent support and Council Tax Reduction for synthetic households.

Use the same script and environment for both trees. From the edited tree run

    script="$PWD/scripts/compare_rent_liability.py"
    PYTHONPATH="$base" python "$script" --save "$TMPDIR/base.npz"
    PYTHONPATH="$PWD" python "$script" --compare "$TMPDIR/base.npz"

Here $base is a checkout of the base code. To check sensitivity to member
order, save and compare on the same tree, adding --reverse to the comparison.
Count a household once per group if any family's annual amount differs by
more than a penny. CTR covers both deductions and the simulated award.
Bills, payments and agreements are drawn independently, so these are stress
tests and the samples do not estimate how often benefits change in practice.
"""

import argparse

import numpy as np

from policyengine_uk import Simulation

YEAR = 2026
PLACES = [
    ("LONDON", "MERTON"),
    ("SOUTH_EAST", "MAIDSTONE"),
    ("WALES", "CARDIFF"),
    ("SCOTLAND", "GLASGOW_CITY"),
    ("NORTHERN_IRELAND", "BELFAST"),
]
CTR = (
    "council_tax_reduction_non_dep_deductions",
    "simulated_council_tax_reduction_benunit",
)
HOUSING = (
    "housing_benefit_eligible_rent",
    "uc_eligible_rent",
    "housing_benefit_entitlement",
    "uc_housing_costs_element",
)


def dated(**values):
    return {name: {YEAR: value} for name, value in values.items()}


def generate(count, seed, *, focused, reverse):
    rng = np.random.default_rng(seed)
    people, units, homes = {}, {}, {}
    unit_home, agreements = [], set()
    ages = (40, 40, 40, 45, 70) if focused else (19, 25, 38, 45, 60, 70)
    terms = ("COMMERCIAL", "NON_COMMERCIAL")
    if focused:
        terms += ("NON_COMMERCIAL",)

    def pick(options):
        return options[rng.integers(len(options))]

    def thousands(low, high):
        return float(rng.integers(low, high) * 1_000)

    for h in range(count):
        members = []
        if focused:
            rent = thousands(4, 16)
            families = rng.integers(2, 4)
        else:
            families = rng.integers(1, 4)
            rent = thousands(4, 16)
        for u in range(families):
            family = {}
            for i in range(rng.integers(1, 4)):
                person = dict(age=pick(ages), is_claimant_or_partner=i == 0)
                if rng.random() < (0.7 if focused else 0.3):
                    person["personal_rent"] = thousands(0, 7)
                if u and rng.random() < (0.2 if focused else 0.3):
                    person["rent_paid_as_lodger"] = thousands(0, 4)
                if u and rng.random() < (0.6 if focused else 0.4):
                    person["householder_rent_agreement_type"] = pick(terms)
                    agreements.add(h)
                if focused and rng.random() < 0.6:
                    person["is_liable_for_household_rent"] = rng.random() < 0.5
                if rng.random() < (0.2 if focused else 0.3):
                    person["employment_income"] = thousands(5, 35)
                if u == i == 0:
                    person["is_household_head"] = True
                family[f"p{h}_{u}_{i}"] = dated(**person)
            people.update(reversed(family.items()) if reverse else family)
            names = list(family)
            if not focused and rng.random() < 0.5:
                names.reverse()
            if reverse:
                names.reverse()
            unit = dated(
                would_claim_uc=not focused and rng.random() < 0.5,
                would_claim_council_tax_reduction=True,
            )
            if u and rng.random() < (0.6 if focused else 0.4):
                unit.update(dated(liable_for_share_of_household_rent=True))
            units[f"b{h}_{u}"] = dict(members=names, **unit)
            unit_home.append(h)
            members.extend(names)
        region, authority = pick(PLACES)
        home = dated(
            region=region,
            local_authority=authority,
            rent=rent,
            council_tax=1_800.0,
            tenure_type=pick(("RENT_PRIVATELY", "RENT_FROM_COUNCIL")),
        )
        homes[f"h{h}"] = dict(members=members, **home)
    return (
        dict(people=people, benunits=units, households=homes),
        np.array(unit_home),
        agreements,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--save", metavar="BASE.npz")
    mode.add_argument("--compare", metavar="BASE.npz")
    parser.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    base = None
    if args.compare:
        with np.load(args.compare) as archive:
            base = dict(archive)
    output = {}
    for sample, count, seed in (("mixed", 600, 3065), ("agreements", 500, 20261216)):
        situation, unit_home, agreements = generate(
            count, seed, focused=sample == "agreements", reverse=args.reverse
        )
        sim = Simulation(situation=situation)
        print(f"{sample}, seed {seed}, {count} homes, {len(unit_home)} families")
        for group, variables in (("CTR", CTR), ("housing", HOUSING)):
            changed = set()
            for variable in variables:
                key = f"{sample}_{variable}"
                output[key] = np.asarray(sim.calculate(variable, YEAR))
                if base is not None:
                    differs = np.abs(output[key] - base[key]) > 0.01
                    homes = set(unit_home[differs])
                    changed.update(homes)
                    print(f"  {variable} differs in {len(homes)} homes")
            if base is not None:
                print(
                    f"  Any {group} difference in {len(changed)} homes, "
                    f"{len(changed - agreements)} without an agreement"
                )
    if args.save:
        np.savez(args.save, **output)


if __name__ == "__main__":
    main()
