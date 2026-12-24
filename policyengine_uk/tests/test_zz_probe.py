import pytest

from policyengine_uk import Simulation


def test_old_losses():
    rows = []
    for year in (2000, 2006, 2010, 2012, 2013, 2014, 2015):
        for reset in ({}, {2014: 5_000}, {2015: 5_000}, {2024: 5_000}, {2025: 0}, {2026: 0}):
            person = {"age": {2000: 30}, "trading_loss": {year: 5_000}, "employment_income": {2000: 0, 2026: 40_000}}
            if reset:
                person["loss_relief"] = reset
            try:
                sim = Simulation(situation=dict(people=dict(a=person), benunits=dict(b=dict(members=["a"])), households=dict(h=dict(members=["a"]))))
                rows.append(f"{year} {reset}: " + " ".join(f"{sim.calculate(v, y)[0]:.2f}" for v, y in (("household_net_income", 2026), ("income_tax", 2026), ("loss_relief", 2015), ("loss_relief", 2026))))
            except Exception as error:
                rows.append(f"{year} {reset}: {type(error).__name__} {error}")
    pytest.fail("\n".join(rows), pytrace=False)
