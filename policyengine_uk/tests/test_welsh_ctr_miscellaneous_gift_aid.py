"""WSI 2013/3029, Schedule 6 paragraphs 16–17 and Schedule 9 paragraph 4."""

import pytest

from policyengine_uk import Simulation


def test_gift_aid_on_counted_non_earnings():
    # A copyright successor, not an original creator. £400 net is £500
    # gross, so ITA 2007 ss 414 and 423 withdraw relief worth £100.
    receipt = dict(age=40, miscellaneous_income=12000, gift_aid=400)
    partner = dict(age=41)
    cases = [
        [receipt],
        [dict(receipt, gift_aid=0, income_not_otherwise_charged=0)],
        [dict(age=40, private_pension_income=12000, gift_aid=400)],
        [dict(receipt, miscellaneous_income=200, private_pension_income=11800)],
        [dict(age=40, savings_interest_income=12000, gift_aid=400)],
        # A creator trading on their own account pays tax on the trade.
        [dict(age=40, self_employment_income=12000, gift_aid=400)],
        [receipt, partner],
        [partner, receipt],
        # A trade worth £300 after relief bears £60 of the £100.
        [
            dict(
                receipt,
                miscellaneous_income=10000,
                self_employment_income=1300,
                self_employment_gross_receipts=1300,
            )
        ],
    ]
    people, units, households = {}, {}, {}
    for i, members in enumerate(cases):
        names = []
        for j, facts in enumerate(members):
            name = f"p{i}_{j}"
            names.append(name)
            people[name] = {k: {2026: v} for k, v in facts.items()}
        units[f"b{i}"] = {"members": names, "is_married": {2026: len(names) == 2}}
        households[f"h{i}"] = {
            "members": names,
            "region": {2026: "WALES"},
            "council_tax": {2026: 2400},
        }
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=households)
    )
    # £2,400 - 20% × (£12,000 - tax - 52 × £101.85).
    awards = sim.calculate("council_tax_benefit", 2026)
    assert awards[:4].tolist() == pytest.approx(
        [1079.24, 1059.24, 1079.24, 1079.24], abs=0.001
    )
    tax = sim.calculate("council_tax_reduction_working_age_unearned_income_tax", 2026)
    assert tax.tolist() == pytest.approx(
        [100, 0, 100, 100, 0, 0, 100, 100, 40], abs=0.001
    )
