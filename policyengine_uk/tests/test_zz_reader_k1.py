import pytest


def test_q():
    from policyengine_uk import Simulation

    out = []
    for year, region, name, amount in [(2026, "LONDON", "carers_allowance", 4495.40), (2026, "LONDON", "carers_allowance", 4500), (2026, "SCOTLAND", "carer_support_payment", 4500), (2024, "SCOTLAND", "carer_support_payment", 81.90 * 52), (2025, "SCOTLAND", "carer_support_payment", 83.30 * 52)]:
        sim = Simulation(situation={"people": {"p": {"age": {year: 45}, name + "_pre_overlap": {year: amount}, "war_widows_pension": {year: 3000}}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "region": {year: region}}}})
        out.append(f"REF {year} {region} {amount:.2f}: {float(sim.calculate(name, year)[0]):.2f}")
    pytest.fail("\n".join(out))
