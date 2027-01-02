"""Prints what a freeze in 2025 alone does to later bills; fails on purpose."""
from types import SimpleNamespace

import pandas as pd
from policyengine_core.periods import instant

from policyengine_uk import parameters
from policyengine_uk.data.economic_assumptions import uprate_council_tax


def step(old, p, **changes):
    new = SimpleNamespace(
        time_period=str(int(old.time_period) + 1),
        household=old.household.assign(**changes),
        person=old.person.copy(),
    )
    uprate_council_tax(new, old, p)
    return new


def test_probe():
    lines = []
    for zero in (False, True):
        p = parameters.clone()
        limit = p.gov.contrib.scotland.council_tax_growth_limit
        dates = {"start": instant("2025-04-01"), "stop": instant("2026-03-31")}
        limit.in_effect.update(**dates, value=True)
        limit.maximum_bill_growth.update(**dates, value=0)
        if zero:
            p.gov.local_authorities.council_tax.band_d.amounts.MORAY.update(
                start=instant("2025-01-01"), stop=instant("2025-12-31"), value=0
            )
        for council, band, bill in (("MORAY", "D", 1430.69), ("FIFE", "H", 3505.1905)):
            old = SimpleNamespace(
                time_period="2024",
                household=pd.DataFrame(
                    {
                        "household_id": [0],
                        "region": "SCOTLAND",
                        "local_authority": "MORAY",
                        "council_tax_band": band,
                        "council_tax": [bill],
                    }
                ),
                person=pd.DataFrame(
                    {"person_household_id": [0], "council_tax_benefit_reported": [0.0]}
                ),
            )
            frozen = step(old, p)
            after = step(frozen, p, local_authority=council)
            lines.append(
                f"zero={zero} to {council} {band}: "
                f"{frozen.household.council_tax.iloc[0]:.4f} {after.household.council_tax.iloc[0]:.4f}"
            )
    raise AssertionError("PROBE " + " | ".join(lines))
