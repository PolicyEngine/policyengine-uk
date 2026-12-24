"""Council tax formulas in a traced simulation.

A traced simulation must give the same values as an untraced one, and the
parameter records each formula leaves must not grow with the number of
households.
"""

import pytest
from policyengine_core.tracers import tracing_parameter_node_at_instant

from policyengine_uk import Simulation

# Cores that trace reads of a parameter node's children (3.40.1 and 3.43.0)
# hand formulas this mapping. Older cores record none of these reads.
TRACES_CHILD_READS = hasattr(tracing_parameter_node_at_instant, "TracingChildren")

BAND_D = "gov.local_authorities.council_tax.band_d.amounts"
RATIOS = "gov.local_authorities.council_tax.band_ratios"
# One household in each nation. Belfast is a Northern Ireland district with no
# Band D amount, and band I is in the Welsh ratio table only.
HOUSEHOLDS = [
    ("SOUTH_EAST", "MAIDSTONE", "C"),
    ("NORTHERN_IRELAND", "BELFAST", "D"),
    ("WALES", "CARDIFF", "I"),
    ("SCOTLAND", "GLASGOW_CITY", "B"),
]
FORMULAS = [
    ("council_tax_band_d_amount", BAND_D),
    ("simulated_council_tax", RATIOS),
    ("council_tax_disabled_band_reduction", RATIOS),
]


def situation(repeats):
    rows = HOUSEHOLDS * repeats
    return {
        "people": {f"p{i}": {"age": {2026: 40}} for i in range(len(rows))},
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(len(rows))},
        "households": {
            f"h{i}": {
                "members": [f"p{i}"],
                "region": {2026: region},
                "local_authority": {2026: authority},
                "council_tax_band": {2026: band},
                "has_council_tax_disabled_band_reduction": {2026: True},
            }
            for i, (region, authority, band) in enumerate(rows)
        },
    }


def records(simulation, variable, prefix):
    """Count the parameter records the formula left on its trace nodes."""
    simulation.calculate(variable, 2026)
    nodes = [n for n in simulation.tracer.browse_trace() if n.name == variable]
    assert nodes
    return sum(
        1 for node in nodes for p in node.parameters if p.name.startswith(prefix)
    )


@pytest.mark.parametrize("variable", [variable for variable, _ in FORMULAS])
def test_traced_council_tax_matches_an_untraced_simulation(variable):
    traced = Simulation(situation=situation(3), trace=True)
    untraced = Simulation(situation=situation(3))
    values = traced.calculate(variable, 2026)
    assert list(values) == list(untraced.calculate(variable, 2026))
    assert values[0] > 0  # Maidstone
    assert values[1] == 0  # Belfast


@pytest.mark.parametrize("variable, prefix", FORMULAS)
def test_traced_council_tax_records_do_not_grow_with_households(variable, prefix):
    """Three times the households leave the same parameter records."""
    once = records(Simulation(situation=situation(1), trace=True), variable, prefix)
    thrice = records(Simulation(situation=situation(3), trace=True), variable, prefix)
    assert thrice == once
    if TRACES_CHILD_READS:
        # Equal counts must not come from recording nothing.
        assert once > 0
