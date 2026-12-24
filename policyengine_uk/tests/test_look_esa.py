"""A quick look at households. Not for merging."""

import pytest

from policyengine_uk import Simulation

Y = 2025
NAMES = ["esa_income", "claimant_or_partner_esa_income", "esa_income_eligible", "esa_income_assessable_capital", "esa_income_tariff_income", "is_on_income_related_esa", "esa_income_payable_share", "esa_includes_support_component", "esa_income_report_closed", "claims_universal_credit", "pension_credit"]


def unit(i, age, esa, capital, child):
    p = {f"p{i}": {"age": {Y: age}, "is_claimant_or_partner": {Y: True}, "esa_income_reported": {Y: esa}}, f"c{i}": {"age": {Y: 25}, "is_claimant_or_partner": {Y: False}, "esa_income_reported": {Y: 4000}, **child}}
    b = {"members": list(p), "would_claim_uc": {Y: False}}
    if capital is not None:
        b["esa_income_assessable_capital"] = {Y: capital}
    return p, b


@pytest.mark.parametrize("last", [None, 16_001, 0])
def test_look(last):
    specs = [(55, 0, None, {}), (75, 0, None, {}), (75, 0, None, {"esa_includes_support_component": {Y: False}}), (55, 3000, None, {}), (55, 0, last, {})]
    people, benunits, households = {}, {}, {}
    for i in range(5):
        p, b = unit(i, *specs[i])
        people.update(p)
        benunits[f"b{i}"] = b
        households[f"h{i}"] = {"members": list(p), "region": {Y: "NORTH_EAST"}}
    s = Simulation(situation={"people": people, "benunits": benunits, "households": households})
    out = [f"last={last} cwp {s.calculate('cold_weather_payment', Y).tolist()}"]
    for n in NAMES:
        out.append(f"{n} {s.calculate(n, Y).tolist()}")
    raise AssertionError("\n".join(out))
