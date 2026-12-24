import traceback

import pytest

from policyengine_uk import Simulation


def test_old_losses():
    rows = []
    for year, reset, amount, pay, name in [
        (2013, 2015, 5_000, True, "loss_relief"),
        (2013, 2015, 5_000, False, "loss_relief"),
        (2013, 2015, 0, False, "loss_relief"),
        (2010, 2024, 5_000, False, "loss_relief"),
        (2010, 2024, 5_000, True, "loss_relief"),
        (2010, 2024, 5_000, True, "income_tax"),
        (2010, 2024, 5_000, True, "household_net_income"),
        (2010, 2020, 5_000, True, "household_net_income"),
        (2010, 2026, 5_000, True, "household_net_income"),
        (2010, 2025, 0, False, "loss_relief"),
        (2010, 2025, 0, True, "income_tax"),
        (2010, 2025, 0, True, "household_net_income"),
        (2010, 2026, 5_000, True, "income_tax"),
        (2018, 2026, 5_000, True, "household_net_income"),
    ]:
        person = {"age": {2010: 30}, "trading_loss": {year: 5_000}, "loss_relief": {reset: amount}}
        if pay:
            person["employment_income"] = {2010: 0, 2026: 40_000}
        try:
            stage = "build"
            sim = Simulation(situation=dict(people=dict(a=person), benunits=dict(b=dict(members=["a"])), households=dict(h=dict(members=["a"]))))
            stage = name
            rows.append(f"{year} {reset} {amount} {pay} {name}: {sim.calculate(name, 2026)[0]}")
        except Exception as error:
            chain = []
            for frame, _ in traceback.walk_tb(error.__traceback__):
                file = frame.f_code.co_filename
                if "/variables/" in file or "/utils/" in file:
                    chain.append(f"{file.split('/')[-1][:-3]}.{frame.f_code.co_name}({frame.f_locals.get('period', '')})")
            chain = [x for i, x in enumerate(chain) if i == 0 or x != chain[i - 1]]
            rows.append(f"{year} {reset} {amount} {pay} {name}: at {stage}: {str(error)[:60]} << " + " > ".join(chain)[-1100:])
    pytest.fail("\n".join(rows), pytrace=False)
