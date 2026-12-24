import pytest

from policyengine_uk import Simulation


def test_old_losses():
    rows = []
    for year in (2012, 2013, 2014, 2015):
        for reset in (None, 2014, 2015):
            person = {"age": {2010: 30}, "trading_loss": {year: 5_000}, "employment_income": {2010: 0, 2026: 40_000}}
            if reset:
                person["loss_relief"] = {reset: 5_000}
            try:
                sim = Simulation(situation=dict(people=dict(a=person), benunits=dict(b=dict(members=["a"])), households=dict(h=dict(members=["a"]))))
                rows.append(f"{year} {reset}: {sim.calculate('loss_relief', 2026)[0]} {sim.calculate('income_tax', 2026)[0]:.2f}")
            except Exception as error:
                rows.append(f"{year} {reset}: {type(error).__name__} {error}")
    pytest.fail("\n".join(rows), pytrace=False)
